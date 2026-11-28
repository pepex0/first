"""Pipeline von Agent 3: scan -> score -> report."""

from __future__ import annotations

import csv
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable

from leadagent.config import AppConfig, Settings
from leadagent.db import now_iso
from leadagent.social.classify import classify
from leadagent.social.offer import drafts, path_value, upsell_path
from leadagent.social.store import SocialDB

log = logging.getLogger(__name__)
_OWN_WEB = re.compile(r"\b(mi|nuestra|tenemos|tengo) (pagina )?web\b|\bla web de (mi|nuestr)")
HARD_REJECTS = ("bietet selbst an", "Werbung", "sucht Arbeit", "Stellenanzeige", "will es gratis", "anderer Markt", "nicht Spanisch")


def social_db(settings: Settings) -> SocialDB:
    return SocialDB(settings.social_dir / "social.db")


def has_website(post: dict, services: list[str]) -> bool:
    """Hat die Person schon eine Website? (verlinkt, Wartung/Relaunch gefragt oder "mi web …")"""
    from leadagent.social.classify import post_text

    if post.get("website") or {"maintenance_plus", "rediseno"} & set(services):
        return True
    text = post_text(post)
    return bool(_OWN_WEB.search(text)) and "no tengo web" not in text and "no tenemos" not in text


# --- scan ------------------------------------------------------------------------------
def store_posts(db: SocialDB, posts: Iterable[dict]) -> dict:
    stats = {"new": 0, "known": 0, "blocked": 0}
    for p in posts:
        stats[db.upsert_post(p)] += 1
    return stats


def scan(db: SocialDB, cfg: AppConfig, settings: Settings, sources: list[str], days: int = 7) -> dict:
    from leadagent.social import sources as src

    out: dict = {}
    for name in sources:
        try:
            if name == "reddit":
                client = src.RedditClient(settings.reddit_client_id, settings.reddit_client_secret,
                                          settings.reddit_user_agent)
                gen = src.scan_reddit(client, cfg.social, days)
            elif name == "x":
                client = src.XClient(settings.x_bearer_token)
                gen = src.scan_x(client, cfg.social, days)
            elif name == "bluesky":
                client = src.BlueskyClient(settings.user_agent)
                gen = src.scan_bluesky(client, cfg.social, days)
            elif name == "instagram":
                client = src.InstagramClient(settings.instagram_access_token, settings.instagram_user_id,
                                             settings.instagram_graph_version)
                gen = src.scan_instagram(client, cfg.social, db, days)
            else:
                out[name] = "unbekannte Quelle"
                continue
        except src.SourceError as e:
            log.warning("%s: %s", name, e)
            out[name] = f"übersprungen: {e}"
            continue
        try:
            out[name] = store_posts(db, gen)
        finally:
            client.close()
        log.info("Scan %s: %s", name, out[name])
    return out


# --- score -------------------------------------------------------------------------------
def score_post(post: dict, cfg: AppConfig, llm=None, llm_min_score: float = 30.0,
               now: datetime | None = None) -> dict:
    r = classify(post, cfg, now)
    fields = {"score": r["score"], "segment": r["segment"], "reason": r["reason"], "intent": r["intent"],
              "services": r["services"], "signals": r["signals"], "industry": r["industry"], "llm_used": 0,
              "llm_summary": None}
    hard = r["rejected"] and r["rejected"].startswith(HARD_REJECTS)
    if llm is not None and not hard and r["score"] >= llm_min_score:
        ai = llm.classify(post)
        if ai is not None:
            fields["llm_used"] = 1
            fields["llm_summary"] = ai.get("reason_de")
            if not ai.get("is_lead") or ai.get("in_spain") == "no":
                fields.update(segment="DESCARTADO", reason=f"Claude: {ai.get('reason_de')} | Regeln: {r['reason']}")
            else:
                score = round((r["score"] + float(ai.get("lead_score", 0))) / 2, 1)
                seg = cfg.social.get("scoring", {}).get("segments", {"CALIENTE": 70, "TIBIO": 50})
                fields["score"] = score
                fields["segment"] = ("CALIENTE" if score >= seg.get("CALIENTE", 70)
                                     else "TIBIO" if score >= seg.get("TIBIO", 50) else "DESCARTADO")
                fields["services"] = ai.get("services") or r["services"]
                if ai.get("intent") and ai["intent"] != "none":
                    fields["intent"] = ai["intent"]
                fields["reason"] = f"Claude ({ai.get('lead_score')}): {ai.get('reason_de')} | Regeln: {r['reason']}"
                fields["_ai_reply"] = (ai.get("reply_es") or "").strip() or None

    if fields["segment"] != "DESCARTADO" and fields["services"]:
        path = upsell_path(cfg, fields["services"], fields["industry"], has_website(post, fields["services"]))
        lo, hi = path_value(path)
        reply, dm = drafts(post, {**r, **fields}, cfg)
        fields.update(upsell_path=path, value_min=lo, value_max=hi, reply_es=fields.pop("_ai_reply", None) or reply,
                      dm_es=dm)
    else:
        fields.pop("_ai_reply", None)
        fields.update(upsell_path=[], value_min=None, value_max=None, reply_es=None, dm_es=None)
    return fields


def run_scoring(db: SocialDB, cfg: AppConfig, settings: Settings, rescore: bool = False,
                use_llm: bool | None = None) -> dict:
    llm = None
    if use_llm if use_llm is not None else settings.social_llm.lower() == "claude":
        from leadagent.social.llm import ClaudeClassifier
        llm = ClaudeClassifier(cfg, settings.social_llm_model, settings.social_llm_effort)
    where = "1=1" if rescore else "score_status='pending'"
    stats: dict = {"scored": 0, "llm": 0}
    for post in db.query(where):
        fields = score_post(post, cfg, llm, settings.social_llm_min_score)
        db.update_post(post["id"], {**fields, "score_status": "done", "scored_at": now_iso()})
        stats["scored"] += 1
        stats["llm"] += fields["llm_used"]
        stats[fields["segment"]] = stats.get(fields["segment"], 0) + 1
    log.info("Social-Scoring: %s", stats)
    return stats


# --- report --------------------------------------------------------------------------------
CSV_COLUMNS = ["id", "segment", "score", "platform", "community", "created_at", "url", "author", "author_url",
               "title", "text", "services", "intent", "industry", "website", "upsell_path", "value_min",
               "value_max", "reply_es", "dm_es", "contact_status", "notes", "reason"]


def write_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_COLUMNS, delimiter=";", extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({**r, "services": ", ".join(r.get("services") or []),
                        "upsell_path": " → ".join(f"{s['name']} ({s['price']})" for s in r.get("upsell_path") or [])})


def write_dashboard(rows: list[dict], cfg: AppConfig, path: Path) -> None:
    from leadagent.report.build import _env

    labels = {k: v.get("label_es", k) for k, v in (cfg.social.get("services") or {}).items()}
    items = [{k: r.get(k) for k in ("id", "segment", "score", "platform", "community", "created_at", "url",
                                    "author", "author_url", "title", "text", "services", "intent", "industry",
                                    "website", "upsell_path", "value_min", "value_max", "reply_es", "dm_es",
                                    "contact_status", "notes", "reason", "llm_used", "allow_offers")}
             for r in rows]
    html = _env().get_template("social_dashboard.html.j2").render(
        generated=datetime.now().strftime("%d.%m.%Y %H:%M"), total=len(items),
        retention=cfg.social.get("retention_days", 30),
        posts_json=json.dumps(items, ensure_ascii=False).replace("</", "<\\/"),
        labels_json=json.dumps(labels, ensure_ascii=False).replace("</", "<\\/"),
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")


def since_clause(hours: float | None) -> tuple[str, list]:
    """Filter auf Posts, die höchstens N Stunden alt sind."""
    if not hours:
        return "", []
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).replace(microsecond=0).isoformat()
    # Importierte Posts ohne Datum (z. B. aus der X-Suche) stammen aus einer Suche mit Zeitfilter -> behalten
    return " AND (created_at >= ? OR created_at IS NULL)", [cutoff]


def run_report(db: SocialDB, cfg: AppConfig, settings: Settings, include_discarded: bool = False,
               hours: float | None = None) -> dict:
    order = "CASE segment WHEN 'CALIENTE' THEN 0 WHEN 'TIBIO' THEN 1 ELSE 2 END, score DESC"
    age, age_params = since_clause(hours)
    where = "score_status='done'" + age + ("" if include_discarded else " AND segment != 'DESCARTADO'")
    rows = db.query(where, age_params, order=order)
    out_dir = settings.social_dir
    csv_path = out_dir / "social_leads.csv"
    write_csv([r for r in rows if r["segment"] != "DESCARTADO"], csv_path)
    dash = out_dir / "reports" / "social_dashboard.html"
    write_dashboard(db.query("score_status='done'" + age, age_params, order=order), cfg, dash)
    return {"csv": str(csv_path), "dashboard": str(dash),
            "leads": sum(1 for r in rows if r["segment"] != "DESCARTADO")}
