"""Upsell-Pfad und Antwortentwürfe für einen eingestuften Post."""

from __future__ import annotations

import re

from leadagent.config import AppConfig

MAX_STEPS = 4


def price_range(price: str | None) -> tuple[float, float]:
    """'80–300 €/Monat' -> (80, 300); '100–250 €/Monat + Werbebudget' -> (100, 250)."""
    nums = [float(n) for n in re.findall(r"\d+(?:[.,]\d+)?", (price or "").split("+")[0].replace(",", "."))]
    if not nums:
        return 0.0, 0.0
    return nums[0], nums[1] if len(nums) > 1 else nums[0]


def _step(cfg: AppConfig, key: str, why_de: str) -> dict | None:
    core = (cfg.social.get("core_offers") or {}).get(key)
    item = core or cfg.upsells.get(key)
    if not item:
        return None
    return {"key": key, "name": item.get("name"), "price": item.get("price"), "pitch_es": item.get("pitch_es"),
            "what": item.get("what"), "month": 1 if core else item.get("month", 2), "why_de": why_de}


def upsell_path(cfg: AppConfig, services: list[str], industry: str | None, has_website: bool) -> list[dict]:
    """Einstieg = das, wonach gefragt wurde. Danach hochverkaufen:
    - Kernprodukt gefragt -> passende Upsells für Monat 2–3
    - nur Zusatzleistung gefragt (z. B. SEO) -> Website-Abo als Upgrade, dann weitere Upsells
    """
    core_keys = list((cfg.social.get("core_offers") or {}).keys())
    asked_core = [s for s in services if s in core_keys]
    asked_up = [s for s in services if s not in core_keys and s in cfg.upsells]
    ind = cfg.industries.get(industry or "default") or cfg.industries.get("default", {})

    path: list[dict] = []
    if asked_core:
        path.append(_step(cfg, asked_core[0], "angefragt"))
        path += [_step(cfg, k, "ebenfalls angefragt") for k in asked_up]
    elif asked_up:
        path.append(_step(cfg, asked_up[0], "angefragt (Einstieg)"))
        upgrade = "rediseno" if has_website else "web_nueva"
        path.append(_step(cfg, upgrade, "Upgrade: " + (
            "bestehende Website prüfen (Agent 1 audit) – eine langsame/alte Website bremst SEO, Ads und Buchungen"
            if has_website else
            "SEO/Ads wirken nur mit schneller, mobiler Website – falls keine oder eine alte da ist: Website im Abo")))
        path += [_step(cfg, k, "ebenfalls angefragt") for k in asked_up[1:]]

    # Empfehlungen für Monat 2–3, passend zur Branche
    def relevant(key: str) -> bool:
        if key == "booking":
            return bool(ind.get("booking_relevant"))
        if key == "multilingual":
            return bool(ind.get("international")) and industry is not None
        return True

    taken = {s["key"] for s in path if s}
    recs = sorted((k for k in cfg.upsells if k not in taken and relevant(k)),
                  key=lambda k: cfg.upsells[k].get("priority", 99))
    for k in recs:
        if len([s for s in path if s]) >= MAX_STEPS:
            break
        path.append(_step(cfg, k, f"Monat {cfg.upsells[k].get('month', 2)}: passt zu "
                                  f"{ind.get('label', 'der Branche') if industry else 'fast jedem Betrieb'}"))
    path = [s for s in path if s][:MAX_STEPS]
    for i, s in enumerate(path, 1):
        s["step"] = i
    return path


def path_value(path: list[dict]) -> tuple[float, float]:
    lo = hi = 0.0
    for s in path:
        a, b = price_range(s.get("price"))
        lo, hi = lo + a, hi + b
    return lo, hi


def _first_sentence(text: str, limit: int) -> str:
    s = re.split(r"(?<=[.!?])\s", text.strip(), maxsplit=1)[0]
    if len(s) > limit:
        s = s[:limit - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return s


def drafts(post: dict, result: dict, cfg: AppConfig) -> tuple[str | None, str | None]:
    """(öffentliche Antwort, DM) auf Spanisch. DM nur, wenn die Person ausdrücklich dazu einlädt."""
    services = result.get("services") or []
    if result.get("segment") == "DESCARTADO" or not services:
        return None, None
    rep = cfg.social.get("replies", {})
    svc_cfg = cfg.social.get("services", {})
    primary = services[0]
    label = svc_cfg.get(primary, {}).get("label_es", primary)
    agency = cfg.agency.get("name", "nuestra agencia")
    tip = rep.get("tips", {}).get(primary, "")
    offer = rep.get("offer", "").format(offer=label)
    disclosure = rep.get("disclosure", "").format(agency=agency)
    platform = post.get("platform")
    tpl = rep.get("templates", {})
    values = {
        "hola": "¡Hola!", "tip": tip, "offer": offer, "disclosure": disclosure, "url": post.get("url") or "",
        "tip_short": _first_sentence(tip, 150), "offer_short": f"Nos dedicamos a {label}, si quieres te paso propuesta.",
        "service_label": label, "agency": agency,
    }
    if platform == "reddit":
        key = "reddit" if post.get("allow_offers") else "reddit_no_offer"
    elif platform in ("x", "instagram"):
        key = platform
    else:
        key = "reddit"
    reply = tpl.get(key, "{tip}").format(**values).strip()
    if platform == "x" and len(reply) > 280:
        values["tip_short"] = _first_sentence(tip, max(40, 150 - (len(reply) - 280)))
        reply = tpl.get("x", "{tip_short}").format(**values).strip()[:280]
    dm = None
    if (result.get("signals") or {}).get("dm_invite"):
        dm = tpl.get("dm", "").format(**values).strip() or None
    return reply, dm
