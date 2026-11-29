"""Agent 4 (Profil gastro_bcn_mad): Gastronomen in Barcelona und Madrid, resev.it im ersten Monat."""

import pytest

from leadagent.checks.parse import ParsedSite
from leadagent.checks.site_checks import CheckContext, check_menu
from leadagent.config import PROJECT_ROOT, AppConfig
from leadagent.report.dossier import choose_design_type, upsell_plan
from leadagent.scoring.pipeline import score_business


@pytest.fixture(scope="module")
def gcfg() -> AppConfig:
    return AppConfig(PROJECT_ROOT / "config", "gastro_bcn_mad")


def gastro_biz(**kw):
    biz = {"id": 7, "name": "Taberna La Esquina", "branche": "restaurante", "stadt": "Madrid", "city": "Madrid",
           "website": None, "website_kind": "none", "rating": 4.6, "review_count": 320, "locations_count": 1,
           "primary_type": "restaurant", "types": ["restaurant"], "phone_e164": "+34915000000",
           "source_email": "hola@tabernalaesquina.es",
           "opening_hours": {"periods": [{"open": {"day": d, "hour": 12, "minute": 0},
                                          "close": {"day": d, "hour": 23, "minute": 30}} for d in range(0, 7)]}}
    biz.update(kw)
    return biz


def test_profile_loads(gcfg):
    assert gcfg.scoring["focus_industries"] == ["restaurante", "bar_cafeteria"]
    assert gcfg.scoring["only_cities"] == ["barcelona", "madrid"]
    assert gcfg.scoring["exclude"]["industries"] == ["abogados"]  # Basis bleibt erhalten
    assert gcfg.industry_key("bar de tapas") == "bar_cafeteria"
    assert gcfg.industry_key("restaurante") == "restaurante"


def test_gastro_lead_gets_resevit_in_month1(gcfg):
    res = score_business(gastro_biz(), None, gcfg)
    assert res["segment"] == "SIN_WEB", res["segment_reason"]
    assert "resevit" in res["upsell_tags"]
    assert "resev.it" in res["hook_es"]
    plan = upsell_plan(res["upsell_tags"], gcfg, set(), None, gcfg.city("Madrid"), "restaurante")
    assert plan["start"][0]["key"] == "resevit"
    assert all(o["key"] != "resevit" for o in plan["month2"] + plan["month3"] + plan["later"])


def test_month1_bundle_does_not_take_start_slots(gcfg):
    plan = upsell_plan(["resevit", "legal_compliance", "booking", "seo"], gcfg, {"no_cookie_banner", "no_booking"},
                       {"ads": []}, {"tier": 1}, "restaurante")
    # resev.it ersetzt das separate Buchungstool
    assert [o["key"] for o in plan["start"]] == ["resevit", "legal_compliance"]
    assert all(o["key"] != "booking" for o in plan["month2"] + plan["month3"] + plan["later"])
    # Nicht-Gastronomie bekommt resev.it nicht
    plan = upsell_plan(["resevit", "seo"], gcfg, set(), None, None, "reformas")
    assert all(o["key"] != "resevit" for o in plan["start"] + plan["month2"] + plan["month3"])


def test_only_barcelona_and_madrid(gcfg):
    res = score_business(gastro_biz(stadt="Valencia", city="Valencia"), None, gcfg)
    assert res["segment"] == "DESCARTADO" and "ciudades objetivo" in res["segment_reason"]
    res = score_business(gastro_biz(stadt="Barcelona", city="Barcelona"), None, gcfg)
    assert res["segment"] == "SIN_WEB", res["segment_reason"]


def test_only_gastro_and_no_chains(gcfg):
    res = score_business(gastro_biz(name="Clínica Dental Sol", branche="clínica dental", primary_type="dentist",
                                    types=["dentist"]), None, gcfg)
    assert "fuera del foco" in res["segment_reason"]
    res = score_business(gastro_biz(name="Goiko Chamberí"), None, gcfg)
    assert res["segment"] == "DESCARTADO"
    res = score_business(gastro_biz(name="100 Montaditos", branche="bar de tapas", primary_type="bar", types=["bar"]),
                         None, gcfg)
    assert res["segment"] == "DESCARTADO"


def test_design_type_gastro(gcfg):
    assert choose_design_type(gcfg, "restaurante", {"can_pay": 60})["key"] == "mesa_viva"
    assert choose_design_type(gcfg, "bar_cafeteria", {"can_pay": 90})["key"] == "mesa_premium"


def _menu_hits(html: str, industry: dict) -> list:
    site = ParsedSite(html, "https://rest.example/")
    return check_menu({}, site, CheckContext(thresholds={}, industry=industry, city=None))


def test_menu_check(gcfg):
    ind = gcfg.industry("restaurante")
    assert _menu_hits('<a href="/">Inicio</a><a href="#">Menú</a>', ind) == [("no_menu", "")]
    assert _menu_hits('<a href="/docs/carta-2019.pdf">Ver carta</a>', ind)[0][0] == "menu_pdf_only"
    assert _menu_hits('<a href="/carta/">Nuestra carta</a>', ind) == []
    assert _menu_hits('<a href="/files/menu.pdf">PDF</a><a href="/la-carta">Carta</a>', ind) == []
    # Andere Branchen: kein Speisekarten-Check
    assert _menu_hits("<p>hola</p>", gcfg.industry("reformas")) == []


def test_deep_url_on_own_domain_is_not_a_subpage(gcfg):
    from leadagent.scoring.pipeline import exclusion_reason
    own = gastro_biz(name="7 Portes", website="https://7portes.com/catala/index2.php", domain="7portes.com",
                     website_kind="own")
    assert exclusion_reason(own, gcfg) is None
    hotel = gastro_biz(name="Abba mia", website="https://www.abbahoteles.com/es/destinos/abba-sants/restaurante.html",
                       domain="abbahoteles.com", website_kind="own")
    assert "subpágina" in exclusion_reason(hotel, gcfg)


def test_suburbs_and_groups_excluded(gcfg):
    from leadagent.scoring.pipeline import exclusion_reason
    pozuelo = gastro_biz(address="Avenida de Europa 27, 28223 Madrid")
    assert "código postal 28223" in exclusion_reason(pozuelo, gcfg)
    assert exclusion_reason(gastro_biz(address="Calle Mayor 1, 28013 Madrid"), gcfg) is None
    assert exclusion_reason(gastro_biz(stadt="Barcelona", city="Barcelona", postal_code="08007"), gcfg) is None
    grupo = gastro_biz(name="Bodega La Puntual", website="https://grupovarela.es/bodega-la-puntual-barcelona/",
                       domain="grupovarela.es", website_kind="own", stadt="Barcelona", city="Barcelona")
    assert "grupo" in exclusion_reason(grupo, gcfg)
