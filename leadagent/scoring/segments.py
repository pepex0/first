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
                website_kind: str, cfg: dict, catalog: dict | None = None) -> list[str]:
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
    return sorted(_branch_packages(tags, biz, industry.get("key"), catalog or {}))


def _branch_packages(tags: set[str], biz: dict, industry_key: str | None, catalog: dict) -> set[str]:
    """Branchen-Pakete aus upsells.yaml (auto_for / auto_min_locations) ergänzen und
    die generischen Pakete entfernen, die sie ersetzen (replaces)."""
    out = set(tags)
    locations = biz.get("locations_count") or 1
    for key, pkg in catalog.items():
        if industry_key and industry_key in (pkg.get("auto_for") or []):
            out.add(key)
        elif (pkg.get("auto_min_locations") and locations >= pkg["auto_min_locations"]
              and industry_key in (pkg.get("auto_industries") or [])):
            out.add(key)
    for key in list(out):
        repl = (catalog.get(key) or {}).get("replaces")
        if repl:
            out.discard(repl)
    return out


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
