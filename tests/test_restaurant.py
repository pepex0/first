"""Restaurants (Florida) mit Resev.it: Branchen-Pakete, Design-System und Bau-Prompt."""

from leadagent.report.build_prompt import build_prompt, slug
from leadagent.report.dossier import build_dossier_entry, choose_design_type, upsell_plan
from leadagent.scoring.segments import upsell_tags


def _tags(cfg, biz=None, findings=None, site=None):
    industry = cfg.industry("restaurante")
    return upsell_tags(biz or {"rating": 4.6, "review_count": 500}, findings or [], site or {"ads": [], "booking_tools": []},
                       industry, "own", cfg.scoring["upsell"], cfg.upsells)


def test_restaurant_gets_resevit_packages_and_replaces_generic(cfg):
    tags = _tags(cfg, findings=[{"id": "no_booking", "upsell": "booking"}, {"id": "no_whatsapp", "upsell": "whatsapp_chatbot"}])
    assert {"resevit_reservations", "resevit_voice_agent", "resevit_deposits", "resevit_inbox",
            "resevit_takeout", "resevit_operations"} <= set(tags)
    assert "booking" not in tags and "whatsapp_chatbot" not in tags
    assert "resevit_enterprise" not in tags
    assert "resevit_enterprise" in _tags(cfg, biz={"rating": 4.6, "review_count": 500, "locations_count": 3})


def test_other_industries_unchanged(cfg):
    industry = cfg.industry("clínica dental")
    tags = upsell_tags({"rating": 4.8, "review_count": 300}, [{"id": "no_booking", "upsell": "booking"}],
                       {"ads": [], "booking_tools": []}, industry, "own", cfg.scoring["upsell"], cfg.upsells)
    assert "booking" in tags and not any(t.startswith("resevit") for t in tags)


def test_restaurant_upsell_plan_and_design_type(cfg):
    plan = upsell_plan(_tags(cfg, findings=[{"id": "no_booking", "upsell": "booking"}]), cfg, {"no_booking"}, {"ads": []}, None)
    assert [o["key"] for o in plan["start"]] == ["resevit_reservations", "resevit_voice_agent"]
    assert all(o.get("pitch_en") for o in plan["start"])
    assert choose_design_type(cfg, "restaurante", {"can_pay": 50})["key"] == "mesa_local"
    assert choose_design_type(cfg, "restaurante", {"can_pay": 50, "locations_count": 2})["key"] == "mesa_premium"


def test_build_prompt_for_restaurant(cfg):
    biz = {"id": 7, "name": "Café Habana Brickell", "branche": "restaurante", "segment": "A", "city": "Miami",
           "website": "http://cafehabana.example/", "website_kind": "none", "rating": 4.5, "review_count": 812,
           "contact_phones": ["+13055550123"], "contact_emails": ["hola@cafehabana.example"],
           "upsell_tags": _tags(cfg), "findings": []}
    e = build_dossier_entry(biz, cfg, None)
    assert e["skeleton"]["lang"] == "en" and e["skeleton"]["mobile_bar"] == ["Call", "Reserve", "Order"]
    e["skeleton"].update(home_title="Your table in Miami", cta="Reserve a Table", cta_short="Reserve")
    p = build_prompt(e)
    assert "{{RESEVIT_BOOKING_URL}}" in p and "{{RESEVIT_TAKEOUT_URL}}" in p and "{{RESEVIT_AI_PHONE_NUMBER}}" in p
    assert "English (US)" in p and "WCAG 2.1 AA" in p and "Café Habana Brickell" in p
    assert "4.5 (812 reviews)" in p and "Aviso legal" not in p
    assert slug("Café Habana Brickell") == "cafe-habana-brickell"


def test_build_prompt_spanish_clinic_has_no_resevit(cfg):
    biz = {"id": 8, "name": "Clínica Dental Sol", "branche": "clínica dental", "segment": "A", "city": "Valencia",
           "website_kind": "none", "upsell_tags": ["booking"], "findings": []}
    e = build_dossier_entry(biz, cfg, None)
    e["skeleton"].update(home_title="Tu dentista en Valencia", cta="Pide tu cita", cta_short="Cita")
    p = build_prompt(e)
    assert "Resev.it" not in p and "Spanish (Spain)" in p and "Aviso legal" in p
