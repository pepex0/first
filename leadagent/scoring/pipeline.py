"""Score-Stufe: Snapshot -> Checks -> Signale -> Scores -> Segment -> Upsell -> Gesprächsaufhänger."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

from leadagent.checks.parse import ParsedSite
from leadagent.checks.site_checks import CheckContext, run_checks
from leadagent.config import AppConfig, Settings
from leadagent.db import DB, now_iso, search_filter
from leadagent.report.hooks import conversation_hook
from leadagent.scoring.can_pay import can_pay_score, signal_values
from leadagent.scoring.segments import hard_markers, opportunity_score, segment, segment_legacy, upsell_tags
from leadagent.scoring.weakness import build_findings, weakness_score
from leadagent.signals.contacts import extract_contacts
from leadagent.signals.einforma import RevenueProvider
from leadagent.signals.hours import weekly_hours
from leadagent.signals.website import extract_site_signals
from leadagent.util import norm

log = logging.getLogger(__name__)


def load_snapshot(path: str | None) -> dict | None:
    if not path or not Path(path).exists():
        return None
    return json.loads(Path(path).read_text(encoding="utf-8"))


def exclusion_reason(biz: dict, cfg: AppConfig) -> str | None:
    """Ketten/Franchises und Unterseiten größerer Organisationen sind keine Zielkunden."""
    from urllib.parse import urlsplit

    ex = cfg.scoring.get("exclude") or {}
    industry_key = cfg.industry_key(biz.get("branche"), biz.get("primary_type"), biz.get("types"))
    if industry_key in (ex.get("industries") or []):
        return f"sector excluido ({industry_key})"
    focus = cfg.scoring.get("focus_industries") or []
    if focus and industry_key not in focus:
        return f"fuera del foco actual ({industry_key})"
    only = [norm(c) for c in cfg.scoring.get("only_cities") or []]
    if only and not any(norm(biz.get(k) or "") in only for k in ("stadt", "city")):
        return f"fuera de las ciudades objetivo ({biz.get('city') or biz.get('stadt') or '?'})"
    if only:
        city_cfg = cfg.city(biz.get("stadt")) or cfg.city(biz.get("city")) or {}
        cp_rx, cp = city_cfg.get("postal_codes"), (biz.get("postal_code") or "").strip()
        if not cp:
            m = re.search(r"\b(\d{5})\b", biz.get("address") or "")
            cp = m.group(1) if m else ""
        if cp_rx and cp and not re.match(cp_rx, cp):
            return f"código postal {cp} fuera del municipio ({biz.get('stadt')})"
    pattern = cfg.industries.get(industry_key, {}).get("exclude_name")
    if pattern and re.search(pattern, norm(biz.get("name") or "")):
        return f"fuera de objetivo por nombre ({cfg.industries[industry_key].get('label', industry_key)})"
    url = biz.get("website") or ""
    domain = (biz.get("domain") or "").lower()
    name_c = re.sub(r"[^a-z0-9]", "", norm(biz.get("name") or ""))
    chain = next((c for c in ex.get("chain_domains", [])
                  if c in domain or (len(c.split(".")[0]) >= 5 and c.split(".")[0] in name_c)), None)
    if chain:
        return f"cadena o franquicia ({chain}): la web la gestiona la central"
    depth = len([p for p in urlsplit(url).path.split("/") if p])
    if biz.get("website_kind") == "own" and depth >= 1 and re.match(r"(www\.)?(grupo|group|gruppo)", domain):
        return f"pertenece a un grupo ({domain}): la web la gestiona el grupo"
    label = re.sub(r"[^a-z0-9]", "", domain.split(":")[0].removeprefix("www.").rsplit(".", 1)[0])
    own_domain = len(label) >= 4 and len(name_c) >= 4 and (label in name_c or name_c in label)
    if biz.get("website_kind") == "own" and depth > ex.get("max_path_depth", 99) and not own_domain:
        return f"la ficha apunta a una subpágina de otra organización ({domain})"
    return None


def score_business(biz: dict, snap: dict | None, cfg: AppConfig, revenue: RevenueProvider | None = None) -> dict:
    """Reine Bewertung eines Leads. Rückgabe: Felder für die DB."""
    sc = cfg.scoring
    industry = cfg.industry(biz.get("branche"), biz.get("primary_type"), biz.get("types"))
    city = cfg.city(biz.get("stadt")) or cfg.city(biz.get("city"))
    kind = biz.get("website_kind") or "none"
    audited = bool(snap and snap.get("robots_allowed", True) and not snap.get("unreachable") and snap.get("home_html"))

    site_signals, findings = None, []
    contacts = {"phones": [], "whatsapp": None, "emails": [], "contact_page": None, "booking_url": None, "social": {}}
    if kind == "own" and audited:
        site = ParsedSite(snap["home_html"], snap.get("final_url") or biz["website"],
                          {"contact": ((snap.get("pages") or {}).get("contact") or {}).get("html", "")})
        site_signals = extract_site_signals(site)
        legal = snap.get("legal") or {}
        extra = [e for entry in legal.values() if entry for e in entry.get("emails", [])]
        contacts = extract_contacts(site, biz.get("name"), extra, (legal.get("contact") or {}).get("url"))
        ctx = CheckContext(thresholds=sc["weakness"]["thresholds"], industry=industry, city=city)
        findings = build_findings(run_checks(snap, site, ctx), cfg.findings)

    if biz.get("source_email") and biz["source_email"] not in contacts["emails"]:
        contacts["emails"] = contacts["emails"] + [biz["source_email"]]  # öffentliche Firmen-E-Mail aus OSM
    rev = revenue.revenue_signal(biz) if revenue else None
    values = signal_values(biz, site_signals, industry, city, weekly_hours(biz.get("opening_hours")),
                           sc["can_pay"], rev)
    cp, conf = can_pay_score(values, sc["can_pay"]["weights"], sc["can_pay"].get("bonus"),
                             sc["can_pay"].get("unknown_priors"))
    weak = weakness_score(findings, sc["weakness"]["cap"], sc["weakness"].get("saturation", 0)) if (kind == "own" and audited) else None
    opp = opportunity_score(cp, weak, kind, sc["opportunity"])
    if sc["segments"].get("mode") == "legacy_hunter":
        from datetime import date
        marks = hard_markers(findings, sc.get("hard_markers", []), date.today().year)
        seg, reason = segment_legacy(cp, weak, kind, marks, sc["segments"], audited=audited, confidence=conf)
    else:
        seg, reason = segment(cp, weak, kind, sc["segments"], audited=audited, confidence=conf)
    excluded = exclusion_reason(biz, cfg)
    if (not excluded and kind == "none" and biz.get("source") == "osm" and sc.get("require_web_check")
            and "web-check" not in (biz.get("notes") or "")):
        excluded = "pendiente: comprobar si tiene web (verify-web)"
    ex = sc.get("exclude") or {}
    phones_found = [p for p in [biz.get("phone_e164")] + contacts["phones"] if p]
    if not excluded and seg != "DESCARTADO":  # bestehende Ausschlussgründe nicht überschreiben
        if ex.get("require_phone") and not phones_found:
            excluded = "sin teléfono de contacto"
        elif ex.get("require_email") and not contacts["emails"]:
            excluded = "sin email de empresa"
    if excluded:
        seg, reason = "DESCARTADO", excluded
    if biz.get("review_count") is None and seg != "DESCARTADO":
        reason += " · sin reseñas de Google (fuente OSM)"
    tags = upsell_tags(biz, findings, site_signals, industry, kind, sc["upsell"])
    if kind in ("social", "directory") and biz.get("website"):
        from leadagent.discovery.dedupe import normalize_domain
        contacts["social"] = {(normalize_domain(biz["website"]) or "web").split(".")[0]: biz["website"]}
    phones = [p for p in [biz.get("phone_e164")] + contacts["phones"] if p]
    return {
        "contact_phones": list(dict.fromkeys(phones)),
        "contact_emails": contacts["emails"],
        "contact_whatsapp": contacts["whatsapp"],
        "contact_page_url": contacts["contact_page"],
        "booking_url": contacts["booking_url"],
        "social_links": contacts["social"],
        "can_pay": cp,
        "can_pay_confidence": conf,
        "can_pay_signals": {"values": values, "site": site_signals, "industry": industry["key"]},
        "weakness": weak,
        "opportunity": opp,
        "segment": seg,
        "segment_reason": reason,
        "findings": findings,
        "upsell_tags": tags,
        "hook_es": conversation_hook(biz, findings, industry, kind, audited=audited,
                                     offer_es=" ".join(str(sc.get("hook_offer_es") or "").split())),
        "score_status": "done",
        "scored_at": now_iso(),
    }


def run_scoring(db: DB, cfg: AppConfig, settings: Settings, branche: str | None = None,
                stadt: str | None = None) -> dict:
    where, params = search_filter(branche, stadt)
    # Leads mit Website erst nach abgeschlossenem Audit bewerten
    where += " AND (website_kind NOT IN ('own') OR audit_status IN ('done','skipped_robots'))"
    revenue = RevenueProvider(settings.einforma_enabled, settings.einforma_api_key)
    stats: dict[str, int] = {}
    for biz in db.query(where, params):
        fields = score_business(biz, load_snapshot(biz.get("snapshot_path")), cfg, revenue)
        db.update_business(biz["id"], fields)
        stats[fields["segment"]] = stats.get(fields["segment"], 0) + 1
    pending = db.query("opt_out=0 AND website_kind='own' AND audit_status IN ('pending','error')")
    if pending:
        log.info("%s Leads warten noch auf das Audit und wurden nicht bewertet.", len(pending))
    log.info("Scoring fertig: %s", stats)
    return stats
