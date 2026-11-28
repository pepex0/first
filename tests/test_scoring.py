"""Tests der Scoring-Logik: Can Pay, Weakness, Opportunity, Segmente, Upsell."""

import pytest

from leadagent.scoring.can_pay import WEBSITE_SIGNALS, can_pay_score, signal_values
from leadagent.scoring.segments import A, B, DISCARD, SIN_WEB, opportunity_score, segment, upsell_tags
from leadagent.scoring.weakness import build_findings, top_findings, weakness_score
from tests.conftest import make_finding

SEG = {
    "A": {"can_pay_min": 70, "weakness_min": 40, "weakness_max": 85},
    "B": {"near_can_pay_min": 60, "near_weakness_min": 35, "near_weakness_max": 90,
          "near_weakness_low": 30, "near_weakness_high": 95},
    "sin_web": {"can_pay_min": 60},
    "discard": {"weakness_below": 30, "can_pay_below": 60},
}
OPP = {"fit_curve": [[0, 0.0], [25, 0.0], [45, 1.0], [75, 1.0], [95, 0.6], [100, 0.5]], "sin_web_factor": 0.85}


# --------------------------------------------------------------------------- Can Pay
def test_can_pay_normalizes_over_known_signals_only():
    weights = {"a": 50, "b": 50}
    assert can_pay_score({"a": 1.0, "b": None}, weights) == (100.0, 0.5)
    assert can_pay_score({"a": 1.0, "b": 0.0}, weights) == (50.0, 1.0)


def test_can_pay_bonus_adds_but_absence_costs_nothing():
    weights, bonus = {"a": 10}, {"ads": 8, "jobs": 4}
    base, _ = can_pay_score({"a": 0.5, "ads": 0.0, "jobs": 0.0}, weights, bonus)
    with_bonus, _ = can_pay_score({"a": 0.5, "ads": 1.0, "jobs": 1.0}, weights, bonus)
    assert base == 50.0
    assert with_bonus == 62.0


def test_can_pay_capped_at_100_and_zero_without_signals():
    assert can_pay_score({"a": 1.0, "ads": 1.0}, {"a": 1}, {"ads": 50})[0] == 100.0
    assert can_pay_score({"a": None}, {"a": 1}) == (0.0, 0.0)


def test_signal_values_strong_business(cfg):
    c = cfg.scoring["can_pay"]
    biz = {"review_count": 213, "rating": 4.7, "locations_count": 2}
    site = {"ads": ["google_ads"], "booking_tools": ["doctoralia"], "social": ["facebook", "instagram"],
            "hiring": True, "multi_location_text": False}
    v = signal_values(biz, site, {"customer_value": 1.0}, {"tier": 1}, (52.0, True), c)
    assert v["reviews"] == 1.0 and v["rating"] == 1.0 and v["multi_location"] == 1.0
    assert v["full_time"] == 1.0 and v["location"] == 1.0
    assert v["ad_budget"] == 1.0 and v["booking_tool"] == 1.0 and v["social_media"] == 1.0
    score, conf = can_pay_score(v, c["weights"], c["bonus"])
    assert score == 100.0 and conf == 1.0


def test_signal_values_without_website_marks_site_signals_unknown(cfg):
    c = cfg.scoring["can_pay"]
    v = signal_values({"review_count": 90, "rating": 4.6}, None, {"customer_value": 1.0}, {"tier": 1}, (None, False), c)
    for k in WEBSITE_SIGNALS:
        assert v[k] is None
    assert v["full_time"] is None
    score, conf = can_pay_score(v, c["weights"], c["bonus"])
    assert 0 < conf < 1
    assert score > 70  # starke Reviews + Branche reichen auch ohne Website


def test_rating_damped_with_few_reviews(cfg):
    c = cfg.scoring["can_pay"]
    few = signal_values({"review_count": 2, "rating": 5.0}, None, {}, None, (None, False), c)
    many = signal_values({"review_count": 50, "rating": 5.0}, None, {}, None, (None, False), c)
    assert few["rating"] < many["rating"] == 1.0
    none = signal_values({"review_count": 0, "rating": None}, None, {}, None, (None, False), c)
    assert none["rating"] is None


def test_ad_signal_takes_strongest(cfg):
    c = cfg.scoring["can_pay"]
    site = {"ads": ["tag_manager", "meta_pixel"], "booking_tools": [], "social": [], "hiring": False}
    v = signal_values({}, site, {}, None, (None, False), c)
    assert v["ad_budget"] == c["ad_signal_values"]["meta_pixel"]


# --------------------------------------------------------------------------- Weakness
def test_weakness_linear_capped():
    fs = [make_finding("a", 60), make_finding("b", 70)]
    assert weakness_score(fs, cap=100) == 100.0
    assert weakness_score(fs[:1], cap=100) == 60.0
    assert weakness_score([], cap=100) == 0.0


def test_weakness_saturation_keeps_order_and_stays_below_cap():
    small = weakness_score([make_finding("a", 30)], 100, 60)
    mid = weakness_score([make_finding("a", 50)], 100, 60)
    big = weakness_score([make_finding("a", 150)], 100, 60)
    assert small == pytest.approx(39.3, abs=0.1)
    assert small < mid < big < 100


def test_build_findings_fills_spanish_text_and_evidence(cfg):
    fs = build_findings([("outdated_copyright", "2018"), ("no_click_to_call", "")], cfg.findings)
    by_id = {f["id"]: f for f in fs}
    assert "2018" in by_id["outdated_copyright"]["explain_es"]
    assert "{evidence}" not in by_id["outdated_copyright"]["hook_es"]
    assert fs[0]["id"] == "no_click_to_call"  # weight*sales_value 24 > 12


def test_every_catalog_entry_is_complete(cfg):
    required = {"weight", "category", "sales_value", "screenshot", "title_es", "explain_es", "cost_es", "hook_es"}
    for fid, meta in cfg.findings.items():
        assert required <= set(meta), fid
        assert meta["category"] in {"conversion", "seo", "legal", "tech", "trust", "mobile"}, fid


def test_top_findings_prefers_distinct_categories():
    fs = [make_finding("l1", 9, "legal", 3), make_finding("l2", 8, "legal", 3),
          make_finding("c1", 6, "conversion", 3), make_finding("s1", 2, "seo", 1)]
    assert [f["id"] for f in top_findings(fs, 3)] == ["l1", "c1", "s1"]
    assert [f["id"] for f in top_findings(fs[:2], 3)] == ["l1", "l2"]


# --------------------------------------------------------------------------- Opportunity
def test_opportunity_sweet_spot():
    assert opportunity_score(80, 60, "own", OPP) == 80.0       # Mitte des Fensters
    assert opportunity_score(80, 20, "own", OPP) == 0.0        # Web schon gut
    assert opportunity_score(80, 100, "own", OPP) == 40.0      # katastrophal -> gedämpft
    assert opportunity_score(80, 35, "own", OPP) == 40.0       # Rampe
    assert opportunity_score(80, None, "none", OPP) == 68.0    # sin web
    assert opportunity_score(80, None, "own", OPP) == 0.0      # nicht auditiert


# --------------------------------------------------------------------------- Segmente
@pytest.mark.parametrize("can_pay, weakness, expected", [
    (70, 40, A), (95, 85, A), (80, 60, A),
    (75, 35, B), (75, 90, B), (75, 95, B),          # Can Pay hoch, Weakness knapp außerhalb
    (65, 50, B), (60, 35, B), (69.9, 90, B),        # Can Pay knapp unter A
    (90, 29.9, DISCARD), (65, 20, DISCARD),         # Web schon gut
    (59.9, 60, DISCARD), (30, 70, DISCARD),         # kaum Zahlungssignale
    (75, 96, DISCARD), (65, 92, DISCARD),           # außerhalb jedes Fensters
])
def test_segment_boundaries(can_pay, weakness, expected):
    seg, reason = segment(can_pay, weakness, "own", SEG)
    assert seg == expected, reason
    assert reason


@pytest.mark.parametrize("kind", ["none", "social", "directory", "broken"])
def test_sin_web(kind):
    assert segment(60, None, kind, SEG)[0] == SIN_WEB
    assert segment(59, None, kind, SEG)[0] == DISCARD


def test_discard_reason_texts():
    assert "ya está bien" in segment(90, 10, "own", SEG)[1]
    assert "pocas señales" in segment(20, 60, "own", SEG)[1]
    assert "no auditada" in segment(90, None, "own", SEG, audited=False)[1]


# --------------------------------------------------------------------------- Upsell
UP = {"reviews_management_rating_below": 4.3, "reviews_management_reviews_below": 30}


def test_upsell_from_findings_and_rules():
    fs = [make_finding("no_aviso_legal", 8, "legal", upsell="legal_compliance"),
          make_finding("no_booking", 6, "conversion", upsell="booking"),
          make_finding("no_viewport", 15, "mobile", upsell=None)]
    tags = upsell_tags({"rating": 4.1, "review_count": 200}, fs, {"ads": [], "booking_tools": []},
                       {"customer_value": 1.0, "booking_relevant": True}, "own", UP)
    assert tags == ["booking", "google_ads", "legal_compliance", "reviews_management"]


def test_upsell_no_google_ads_if_already_advertising():
    tags = upsell_tags({"rating": 4.8, "review_count": 300}, [], {"ads": ["google_ads"]},
                       {"customer_value": 1.0}, "own", UP)
    assert "google_ads" not in tags and "reviews_management" not in tags


def test_upsell_sin_web():
    tags = upsell_tags({"rating": 4.8, "review_count": 300}, [], None,
                       {"customer_value": 0.5, "booking_relevant": True}, "none", UP)
    assert tags == ["booking", "seo"]


def test_unknown_priors_dampen_single_signal():
    w = {"reviews": 20, "industry": 15, "multi": 12}
    vals = {"reviews": None, "industry": 1.0, "multi": 1.0}
    assert can_pay_score(vals, w)[0] == 100.0
    damped, conf = can_pay_score(vals, w, priors={"reviews": 0.5})
    assert damped == round(100 * (10 + 15 + 12) / 47, 1)
    assert conf == round(27 / 47, 2)


AI_UP = {**UP, "voice_agent_customer_value_min": 0.8, "lead_nurture_customer_value_min": 0.8,
         "reactivation_reviews_min": 80, "social_automation_if_no_social": True}


def test_ai_upsells_high_value_without_social():
    ind = {"customer_value": 1.0, "referral_relevant": True, "reactivation_relevant": True}
    tags = upsell_tags({"rating": 4.8, "review_count": 213}, [], {"ads": ["google_ads"], "booking_tools": []},
                       ind, "own", AI_UP)
    assert {"referrals", "database_reactivation", "voice_agent", "social_automation"} <= set(tags)
    assert "lead_nurture" not in tags


def test_ai_upsells_with_social_and_booking_tool():
    ind = {"customer_value": 0.9, "referral_relevant": False, "reactivation_relevant": True}
    tags = upsell_tags({"rating": 4.8, "review_count": 20}, [], {"ads": ["google_ads"], "booking_tools": ["doctoralia"]},
                       ind, "own", AI_UP, social_links={"instagram": "https://instagram.com/x"})
    assert "lead_nurture" in tags
    assert not {"referrals", "database_reactivation", "voice_agent", "social_automation"} & set(tags)


def test_ai_upsells_off_without_thresholds():
    ind = {"customer_value": 1.0, "reactivation_relevant": True}
    tags = upsell_tags({"rating": 4.8, "review_count": 300}, [], {"ads": ["google_ads"]}, ind, "own", UP)
    assert not {"database_reactivation", "voice_agent", "social_automation", "lead_nurture"} & set(tags)


def test_ai_upsells_in_config(cfg):
    for key in ("referrals", "database_reactivation", "voice_agent", "social_automation", "lead_nurture"):
        offer = cfg.upsells[key]
        assert {"name", "what", "pitch_es", "price", "roi", "month", "priority"} <= set(offer)
    prios = [o["priority"] for o in cfg.upsells.values()]
    assert len(prios) == len(set(prios))
