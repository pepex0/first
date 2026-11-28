"""Opportunity Score, Segmentierung und Upsell-Tags."""

from __future__ import annotations

from leadagent.util import interp

A, B, SIN_WEB, DISCARD, OBSOLETA = "A", "B", "SIN_WEB", "DESCARTADO", "OBSOLETA"
NO_OWN_WEBSITE = ("none", "social", "directory", "broken")


def opportunity_score(can_pay: float, weakness: float | None, website_kind: str, cfg: dict) -> float:
    if website_kind in NO_OWN_WEBSITE:
        return round(can_pay * cfg["sin_web_factor"], 1)
    if weakness is None:
        return 0.0
    return round(can_pay * interp(cfg["fit_curve"], weakness), 1)


def segment(can_pay: float, weakness: float | None, website_kind: str, cfg: dict,
            audited: bool = True, confidence: float = 1.0) -> tuple[str, str]:
    """Rückgabe: (segment, begründung)."""
    a, b, sw, d = cfg["A"], cfg["B"], cfg["sin_web"], cfg["discard"]
    if confidence < cfg.get("min_confidence", 0):
        return DISCARD, f"datos insuficientes para estimar la capacidad de pago (confianza {confidence:.0%})"
    if website_kind in NO_OWN_WEBSITE:
        label = {"none": "sin web", "social": "solo redes sociales", "directory": "solo directorio",
                 "broken": "la web no carga"}[website_kind]
        if can_pay >= sw["can_pay_min"]:
            return SIN_WEB, f"{label}, Can Pay {can_pay:.0f}"
        return DISCARD, f"{label}, pocas señales de pago (Can Pay {can_pay:.0f})"
    if not audited or weakness is None:
        return DISCARD, "web no auditada (robots.txt o error)"
    if a["weakness_min"] <= weakness <= a["weakness_max"] and can_pay >= a["can_pay_min"]:
        return A, f"Can Pay {can_pay:.0f} ≥ {a['can_pay_min']}, Weakness {weakness:.0f} en rango"
    if can_pay >= a["can_pay_min"] and (
        b["near_weakness_low"] <= weakness < a["weakness_min"] or a["weakness_max"] < weakness <= b["near_weakness_high"]
    ):
        return B, f"Can Pay {can_pay:.0f} alto, Weakness {weakness:.0f} cerca del rango A"
    if b["near_can_pay_min"] <= can_pay < a["can_pay_min"] and b["near_weakness_min"] <= weakness <= b["near_weakness_max"]:
        return B, f"Can Pay {can_pay:.0f} cerca de A, Weakness {weakness:.0f}"
    if weakness < d["weakness_below"]:
        return DISCARD, f"la web ya está bien (Weakness {weakness:.0f})"
    if can_pay < d["can_pay_below"]:
        return DISCARD, f"pocas señales de pago (Can Pay {can_pay:.0f})"
    return DISCARD, f"fuera de rango (Can Pay {can_pay:.0f}, Weakness {weakness:.0f})"


def upsell_tags(biz: dict, findings: list[dict], site_signals: dict | None, industry: dict,
                website_kind: str, cfg: dict, social_links: dict | None = None) -> list[str]:
    tags = {f["upsell"] for f in findings if f.get("upsell")}
    has_site = website_kind not in NO_OWN_WEBSITE
    if not has_site:
        tags.add("seo")
        if industry.get("booking_relevant"):
            tags.add("booking")
    ads = (site_signals or {}).get("ads") or []
    if "google_ads" not in ads and industry.get("customer_value", 0) >= 0.7:
        tags.add("google_ads")
    if has_site and industry.get("booking_relevant") and not (site_signals or {}).get("booking_tools") \
            and any(f["id"] == "no_booking" for f in findings):
        tags.add("booking")
    rating, reviews = biz.get("rating"), biz.get("review_count") or 0
    if (rating is not None and rating < cfg["reviews_management_rating_below"]) or \
            reviews < cfg["reviews_management_reviews_below"]:
        tags.add("reviews_management")
    tags |= ai_upsell_tags(biz, site_signals, industry, website_kind, cfg, social_links)
    return sorted(tags)


def ai_upsell_tags(biz: dict, site_signals: dict | None, industry: dict, website_kind: str, cfg: dict,
                   social_links: dict | None = None) -> set[str]:
    """KI-Pakete aus upsells.yaml. Jede Regel ist nur aktiv, wenn ihr Schwellwert in cfg steht."""
    tags: set[str] = set()
    value = industry.get("customer_value", 0)
    site = site_signals or {}
    has_social = bool(social_links or site.get("social")) or website_kind == "social"
    if industry.get("referral_relevant"):
        tags.add("referrals")
    reviews_min = cfg.get("reactivation_reviews_min")
    if reviews_min is not None and industry.get("reactivation_relevant") and (biz.get("review_count") or 0) >= reviews_min:
        tags.add("database_reactivation")
    voice_min = cfg.get("voice_agent_customer_value_min")
    if voice_min is not None and value >= voice_min and not site.get("booking_tools"):
        tags.add("voice_agent")
    if cfg.get("social_automation_if_no_social") and not has_social:
        tags.add("social_automation")
    nurture_min = cfg.get("lead_nurture_customer_value_min")
    if nurture_min is not None and value >= nurture_min and has_social:
        tags.add("lead_nurture")
    return tags


def segment_legacy(can_pay: float, weakness: float | None, website_kind: str, hard_markers: list[str],
                   cfg: dict, audited: bool = True, confidence: float = 1.0) -> tuple[str, str]:
    """Agent 2: Firmen ohne Website oder mit extrem veralteter Website."""
    ob, sw = cfg["obsoleta"], cfg["sin_web"]
    if confidence < cfg.get("min_confidence", 0):
        return DISCARD, f"datos insuficientes (confianza {confidence:.0%})"
    if website_kind in NO_OWN_WEBSITE:
        label = {"none": "sin web", "social": "solo redes sociales", "directory": "solo directorio",
                 "broken": "la web no carga"}[website_kind]
        if can_pay >= sw["can_pay_min"]:
            return SIN_WEB, f"{label}, Can Pay {can_pay:.0f}"
        return DISCARD, f"{label}, pocas señales de pago (Can Pay {can_pay:.0f})"
    if not audited or weakness is None:
        return DISCARD, "web no auditada (robots.txt o error)"
    very_old = weakness >= ob["weakness_min"] or len(hard_markers) >= ob["hard_markers_min"]
    if not very_old:
        return DISCARD, f"la web no está suficientemente obsoleta (Weakness {weakness:.0f})"
    if can_pay < ob["can_pay_min"]:
        return DISCARD, f"web obsoleta, pero pocas señales de pago (Can Pay {can_pay:.0f})"
    marks = ", ".join(hard_markers[:4]) or "muchos fallos"
    return OBSOLETA, f"web muy anticuada ({marks}), Weakness {weakness:.0f}, Can Pay {can_pay:.0f}"


def hard_markers(findings: list[dict], wanted: list[str], current_year: int) -> list[str]:
    out = []
    for f in findings:
        if f["id"] == "outdated_copyright":
            if "outdated_copyright_2018" in wanted and f.get("evidence", "").isdigit() and int(f["evidence"]) <= 2018:
                out.append(f"copyright {f['evidence']}")
        elif f["id"] in wanted:
            out.append(f["id"])
    return out
