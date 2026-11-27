"""Can Pay Score (0..100): gewichtete öffentliche Signale, Gewichte aus scoring.yaml."""

from __future__ import annotations

from leadagent.util import interp

# Signale, die nur mit eigener Website bekannt sind (Bonus-Signale)
WEBSITE_SIGNALS = ("ad_budget", "booking_tool", "social_media", "hiring")


def signal_values(biz: dict, site_signals: dict | None, industry: dict, city: dict | None,
                  hours: tuple[float | None, bool], cfg: dict, revenue: float | None = None) -> dict:
    """Rohdaten -> Signale je 0..1 (None = unbekannt)."""
    reviews_known = biz.get("review_count") is not None   # OSM-Quelle: keine Bewertungen bekannt
    reviews = biz.get("review_count") or 0
    rating = biz.get("rating")
    v: dict[str, float | None] = {}
    v["reviews"] = interp(cfg["reviews_curve"], reviews) if reviews_known else None
    if rating is None or reviews == 0:
        v["rating"] = None
    else:
        damp = min(1.0, reviews / max(1, cfg["rating_min_reviews"]))
        v["rating"] = interp(cfg["rating_curve"], rating) * damp
    v["industry_value"] = float(industry.get("customer_value", 0.5))
    multi = (biz.get("locations_count") or 1) >= 2 or bool(site_signals and site_signals.get("multi_location_text"))
    v["multi_location"] = 1.0 if multi else 0.0
    weekly, saturday = hours
    if weekly is None:
        v["full_time"] = None
    else:
        v["full_time"] = min(1.0, interp(cfg["weekly_hours_curve"], weekly) + (cfg["saturday_bonus"] if saturday else 0))
    if city:
        v["location"] = float(cfg["city_tier_values"].get(city.get("tier"), cfg["city_unknown_value"]))
    else:
        v["location"] = float(cfg["city_unknown_value"])
    if site_signals is None:
        for k in WEBSITE_SIGNALS:
            v[k] = None
    else:
        ads = site_signals.get("ads") or []
        av = cfg["ad_signal_values"]
        ad = 0.0
        if "google_ads" in ads:
            ad = max(ad, av["google_ads"])
        if "meta_pixel" in ads:
            ad = max(ad, av["meta_pixel"])
        if "tag_manager" in ads:
            ad = max(ad, av["tag_manager_only"])
        v["ad_budget"] = ad
        v["booking_tool"] = 1.0 if site_signals.get("booking_tools") else 0.0
        v["social_media"] = min(1.0, len(site_signals.get("social") or []) / max(1, cfg["social_full_at"]))
        v["hiring"] = 1.0 if site_signals.get("hiring") else 0.0
    v["revenue"] = revenue
    return v


def can_pay_score(values: dict, weights: dict, bonus: dict | None = None,
                  priors: dict | None = None) -> tuple[float, float]:
    """(score 0..100, confidence 0..1).

    Kern-Signale werden auf die bekannten Gewichte normiert; Bonus-Signale (Website) addieren
    Punkte, wenn vorhanden. Confidence = Anteil der bekannten Kern- und Bonus-Gewichte.
    """
    bonus = bonus or {}
    priors = priors or {}
    known_w = sum(w for k, w in weights.items() if w and values.get(k) is not None)
    if known_w == 0:
        return 0.0, 0.0
    # Unbekannte Signale mit neutraler Annahme fließen in den Score ein, nicht in die Confidence
    eff = {k: (values[k] if values.get(k) is not None else priors.get(k)) for k in weights}
    eff_w = sum(w for k, w in weights.items() if w and eff.get(k) is not None)
    core = 100 * sum(w * eff[k] for k, w in weights.items() if w and eff.get(k) is not None) / eff_w
    extra = sum(w * values[k] for k, w in bonus.items() if w and values.get(k) is not None)
    all_w = sum(w for w in list(weights.values()) + list(bonus.values()) if w)
    known_all = known_w + sum(w for k, w in bonus.items() if w and values.get(k) is not None)
    return round(min(100.0, core + extra), 1), round(known_all / all_w, 2)
