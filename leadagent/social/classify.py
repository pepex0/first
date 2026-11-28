"""Regelbasierte Einstufung eines Posts (reine Funktionen, keine Netzwerkzugriffe).

Ergebnis pro Post: welche Leistungen gefragt sind, wie stark die Kaufabsicht ist, ob die Person
Unternehmer:in in Spanien ist, Budget-Hinweise, harte Ausschlüsse – und daraus Score + Segment.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from functools import lru_cache

from leadagent.config import AppConfig
from leadagent.util import interp, norm

INTENT_ORDER = ("request", "recommendation", "pain", "opening")
INTENT_DE = {"request": "Anfrage", "recommendation": "Bittet um Empfehlung/Preis", "pain": "Problem geschildert",
             "opening": "Neueröffnung", "none": "keine Anfrage"}

_ES_WORDS = re.compile(r"\b(que|para|una|por|con|los|las|del|pero|como|tengo|necesito|busco|alguien|mi)\b")
_EN_WORDS = re.compile(r"\b(the|and|for|with|my|need|looking|someone|anyone|our|we|you|is|are)\b")
_AMOUNT = re.compile(
    r"(?:(\d{1,3}(?:[.\s]\d{3})+|\d+)(?:[,.]\d{1,2})?\s*(?:€|eur\b|euros?\b|k\s*(?:€|eur|euros?)))"
    r"|(?:€\s*(\d{1,3}(?:[.,]\d{3})+|\d+))")
_MONTHLY = re.compile(r"^\s*(?:/|al|a la|por|cada|per|a)?\s*(?:mes|mensual|month|mo)\b")


@lru_cache(maxsize=4096)
def _rx(keyword: str, prefix: bool = False) -> re.Pattern:
    kw = re.escape(norm(keyword)).replace(r"\ ", r"\s+")
    return re.compile(rf"(?<![a-z0-9]){kw}" + ("" if prefix else r"(?![a-z0-9])"))


def find(text: str, keywords: list[str] | None, prefix: bool = False) -> list[str]:
    """Alle Keywords, die im (bereits normalisierten) Text vorkommen – an Wortgrenzen."""
    return [k for k in (keywords or []) if _rx(str(k), prefix).search(text)]


def post_text(post: dict) -> str:
    return norm(" ".join(p for p in (post.get("title"), post.get("text")) if p))


def looks_spanish(text: str, lang: str | None = None) -> bool:
    if lang:
        return lang.lower().startswith("es") or lang.lower().startswith("ca")
    return len(_ES_WORDS.findall(text)) >= len(_EN_WORDS.findall(text))


def amounts_eur(raw_text: str) -> list[tuple[float, bool]]:
    """Genannte Euro-Beträge im Originaltext -> [(betrag, monatlich?)]."""
    out = []
    for m in _AMOUNT.finditer(raw_text.lower()):
        digits = m.group(1) or m.group(2) or ""
        val = float(re.sub(r"[.\s,]", "", digits) or 0)
        if re.search(r"k\s*(€|eur)", m.group(0)):
            val *= 1000
        monthly = bool(_MONTHLY.match(raw_text.lower()[m.end():m.end() + 12]))
        if val > 0:
            out.append((val, monthly))
    return out


def hours_old(created_at: str | None, now: datetime | None = None) -> float | None:
    if not created_at:
        return None
    try:
        created = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    except ValueError:
        return None
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    return max(((now or datetime.now(timezone.utc)) - created).total_seconds() / 3600, 0.0)


def detect_services(text: str, social: dict, upsells: dict) -> list[str]:
    """Erkannte Leistungen, sortiert: Kernprodukte zuerst, dann Upsells nach Priorität."""
    found = [k for k, s in (social.get("services") or {}).items() if find(text, s.get("keywords"))]
    core_order = list((social.get("core_offers") or {}).keys())

    def rank(k: str) -> tuple:
        if k in core_order:
            return (0, core_order.index(k))
        return (1, (upsells.get(k) or {}).get("priority", 99))
    # Spezifischer schlägt allgemein: Shop bzw. Relaunch statt "irgendeine Web" (beide matchen oft "web")
    if "web_nueva" in found and {"rediseno", "ecommerce"} & set(found):
        found.remove("web_nueva")
    return sorted(found, key=rank)


def detect_industry(text: str, cfg: AppConfig) -> str | None:
    for key, ind in cfg.industries.items():
        if key != "default" and find(text, ind.get("aliases"), prefix=True):
            return key
    return None


def classify(post: dict, cfg: AppConfig, now: datetime | None = None) -> dict:
    social = cfg.social
    sig_cfg = social.get("signals", {})
    sc = social.get("scoring", {})
    pts = sc.get("points", {})
    raw = " ".join(p for p in (post.get("title"), post.get("text")) if p)
    text = norm(raw)

    signals = {name: find(text, kws) for name, kws in sig_cfg.items()}
    services = detect_services(text, social, cfg.upsells)
    industry = detect_industry(text, cfg)
    intent = next((i for i in INTENT_ORDER if signals.get(i)), "none")

    # --- Markt -----------------------------------------------------------------
    market = social.get("market", {})
    loc_text = text + " " + norm(post.get("author_location"))
    spain_hits = find(loc_text, list(market.get("spain_markers", [])) + list(cfg.cities.keys()))
    handle = (post.get("author") or "").lower()
    suffix = next((x for x in market.get("spain_handle_suffixes", []) if handle.endswith(x)), None)
    if suffix:
        spain_hits.append(f"Handle {suffix}")
    community = norm(post.get("community")).lstrip("#")
    if community and community in [norm(c) for c in market.get("spain_communities", [])]:
        spain_hits.append(f"r/{community}")
    foreign_hits = find(loc_text, market.get("foreign_markers"))
    spanish = looks_spanish(text, post.get("lang"))

    # --- Budget ----------------------------------------------------------------
    amounts = amounts_eur(raw)
    budget = None
    if amounts:
        total = max(v * (12 if monthly else 1) for v, monthly in amounts)
        budget = "ok" if total >= sc.get("budget_ok_eur", 300) else "low" if total < sc.get("budget_low_eur", 150) else None

    # --- Punkte ----------------------------------------------------------------
    score, parts = 0.0, []

    def add(key: str, label: str, factor: float = 1.0) -> None:
        nonlocal score
        p = float(pts.get(key, 0)) * factor
        if p:
            score += p
            parts.append(f"{label} ({p:+.0f})")

    if intent != "none":
        add(intent, f"{INTENT_DE[intent]} „{signals[intent][0]}“")
    if services:
        add("first_service", "Leistung: " + ", ".join(services))
        extra = min(len(services) - 1, int(pts.get("extra_service_max", 10) // max(pts.get("extra_service", 5), 1)))
        if extra > 0:
            add("extra_service", f"+{extra} weitere Leistung(en)", extra)
    if signals.get("private_person") and not signals.get("business_owner"):
        parts.append(f"Privatperson („{signals['private_person'][0]}“)")
    if signals.get("business_owner"):
        add("business_owner", "Unternehmer:in")
    if industry:
        add("industry_match", f"Branche {industry}")
    if budget == "ok" or (not amounts and signals.get("budget_words")):
        add("budget_ok", "Budget genannt")
    elif budget == "low":
        add("budget_low", "Budget sehr klein")
    if signals.get("free"):
        add("free", "will es gratis")
    if spain_hits:
        add("spain", f"Spanien ({spain_hits[0]})")
    if signals.get("dm_invite"):
        add("dm_invite", "lädt zu DMs ein")
    if signals.get("diy"):
        add("diy", "will es selbst machen")
    if signals.get("employee_hiring"):
        add("employee_hiring", "sucht Angestellte")
    if post.get("website"):
        add("website_mentioned", "eigene Website verlinkt")

    age = hours_old(post.get("created_at"), now)
    recency = interp(sc.get("recency_curve", [[0, 1.0]]), age) if age is not None else 0.8
    final = max(0.0, min(100.0, score * recency))

    # --- Ausschlüsse & Segment ---------------------------------------------------
    reject = None
    if signals.get("offering"):
        reject = f"bietet selbst an („{signals['offering'][0]}“)"
    elif signals.get("offering_weak") and intent not in ("request", "recommendation"):
        reject = f"Werbung („{signals['offering_weak'][0]}“)"
    elif signals.get("free"):
        reject = f"will es gratis („{signals['free'][0]}“)"
    elif signals.get("job_posting"):
        reject = f"Stellenanzeige („{signals['job_posting'][0]}“)"
    elif signals.get("job_seeker"):
        reject = f"sucht Arbeit („{signals['job_seeker'][0]}“)"
    elif foreign_hits and not spain_hits:
        reject = f"anderer Markt ({foreign_hits[0]})"
    elif not spanish and not spain_hits:
        reject = "nicht Spanisch und kein Spanien-Bezug"
    elif sc.get("require_service", True) and not services:
        reject = "keine unserer Leistungen erkennbar"
    elif sc.get("require_intent", True) and intent == "none":
        reject = "keine Anfrage, kein Problem, keine Eröffnung"
    elif age is not None and recency <= 0:
        reject = f"zu alt ({age / 24:.0f} Tage)"

    seg_cfg = sc.get("segments", {"CALIENTE": 70, "TIBIO": 50})
    if reject:
        segment = "DESCARTADO"
    elif final >= seg_cfg.get("CALIENTE", 70):
        segment = "CALIENTE"
    elif final >= seg_cfg.get("TIBIO", 50):
        segment = "TIBIO"
    else:
        segment = "DESCARTADO"
        reject = f"Score {final:.0f} unter {seg_cfg.get('TIBIO', 50)}"

    age_txt = "Alter unbekannt" if age is None else f"{age:.0f} h alt" if age < 48 else f"{age / 24:.0f} Tage alt"
    reason = (f"Aussortiert: {reject}. " if reject else "") + " · ".join(parts) + f" · {age_txt} (×{recency:.2f})"
    return {
        "score": round(final, 1), "segment": segment, "reason": reason, "intent": intent,
        "services": services, "industry": industry,
        "signals": {k: v for k, v in {**signals, "spain": spain_hits, "foreign": foreign_hits}.items() if v},
        "budget": budget, "amounts": amounts, "age_hours": age, "rejected": reject,
    }
