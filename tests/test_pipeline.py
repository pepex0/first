"""Score-Stufe als Ganzes (ohne Browser): Snapshot -> Lead-Bewertung, Hooks, Reports."""

import json

from leadagent.config import Settings
from leadagent.db import DB
from leadagent.report.build import write_csv, write_dashboard
from leadagent.report.hooks import conversation_hook
from leadagent.scoring.pipeline import score_business


def base_biz(**kw):
    biz = {"id": 1, "name": "Clínica Dental Sonrisa Turia", "branche": "clínica dental", "stadt": "Valencia",
           "website": "http://sonrisa.example/", "website_kind": "own", "rating": 4.7, "review_count": 213,
           "locations_count": 1, "primary_type": "dentist", "types": ["dentist"],
           "opening_hours": {"periods": [{"open": {"day": d, "hour": 9, "minute": 0}, "close": {"day": d, "hour": 20, "minute": 0}} for d in range(1, 7)]}}
    biz.update(kw)
    return biz


def snapshot(site_html):
    return {
        "robots_allowed": True, "final_url": "http://sonrisa.example/", "home_html": site_html("sonrisa"),
        "pages": {"contact": {"html": site_html("sonrisa", "contacto.html")}},
        "https": {"final_is_https": False, "https_reachable": False, "ssl_valid": None},
        "legal": {"aviso": {"ok": True, "has_tax_id": False, "status": 200},
                  "privacy": {"ok": True, "mentions_cookies": False, "status": 200}, "cookies": None},
        "banner": {"visible": False, "vendors": []}, "cookies": [{"name": "_ga", "domain": "x"}],
        "mobile": {"scrollWidth": 390, "innerWidth": 390},
        "psi": {"mobile": {"performance": 58, "seo": 83, "accessibility": 78}, "desktop": {"performance": 81}},
        "resources": [], "broken_links": {"checked": 5, "broken": [{"url": "x", "status": 404}]},
    }


def test_score_business_typical_a_lead(cfg, site_html):
    res = score_business(base_biz(), snapshot(site_html), cfg)
    assert res["segment"] == "A", res["segment_reason"]
    assert res["can_pay"] >= 90 and 40 <= res["weakness"] <= 85
    assert {"legal_compliance", "booking", "multilingual"} <= set(res["upsell_tags"])
    assert "No seguro" in res["hook_es"]
    assert res["can_pay_signals"]["industry"] == "clinica_dental"


def test_score_business_sin_web(cfg, monkeypatch):
    monkeypatch.setitem(cfg.scoring["exclude"], "require_email", False)
    monkeypatch.setitem(cfg.scoring["exclude"], "require_phone", False)
    res = score_business(base_biz(website=None, website_kind="none"), None, cfg)
    assert res["segment"] == "SIN_WEB" and res["weakness"] is None and res["findings"] == []
    assert "no he encontrado una web propia" in res["hook_es"]
    assert "informe" not in res["hook_es"]  # für sin-web gibt es kein Mini-Audit


def test_score_business_robots_blocked_is_not_audited(cfg):
    res = score_business(base_biz(), {"robots_allowed": False}, cfg)
    assert res["segment"] == "DESCARTADO" and "no auditada" in res["segment_reason"]
    assert "revisar su web" not in res["hook_es"]


def test_hook_is_short_and_polite():
    f = [{"hook_es": "no se puede llamar con un toque"}]
    hook = conversation_hook({"name": "X", "rating": 4.9, "review_count": 120}, f,
                             {"client_noun": "pacientes"}, "own")
    assert hook.count(". ") + 1 <= 4
    assert "4,9 estrellas" in hook and "sin compromiso" in hook


def test_reports_write_csv_and_dashboard(tmp_path, cfg, site_html):
    biz = base_biz()
    biz.update(score_business(biz, snapshot(site_html), cfg))
    biz["name"] = "Evil </script><b>x</b>"
    write_csv([biz], tmp_path / "leads.csv")
    text = (tmp_path / "leads.csv").read_text(encoding="utf-8-sig")
    assert text.splitlines()[0].startswith("id;segment;opportunity")
    write_dashboard([biz], tmp_path / "dashboard.html")
    html = (tmp_path / "dashboard.html").read_text(encoding="utf-8")
    payload = html.split('<script id="data" type="application/json">')[1].split("</script>")[0]
    assert json.loads(payload.replace("<\\/", "</"))[0]["segment"] == "A"


def test_db_migration_adds_missing_columns(tmp_path):
    import sqlite3
    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE businesses (id INTEGER PRIMARY KEY, name TEXT)")
    con.commit(); con.close()
    db = DB(path)
    cols = {r["name"] for r in db.conn.execute("PRAGMA table_info(businesses)")}
    assert {"opt_out", "contact_channel", "legal_basis_note", "segment"} <= cols


def test_score_business_collects_contacts(cfg, site_html):
    snap = snapshot(site_html)
    snap["legal"]["aviso"]["emails"] = ["info@sonrisaturia.example"]
    res = score_business(base_biz(phone_e164="+34963123456", name="Clínica Dental Sonrisa Turia"), snap, cfg)
    assert res["contact_phones"][0] == "+34963123456"
    assert "info@sonrisaturia.example" in res["contact_emails"]
    assert set(res["social_links"]) == {"facebook", "instagram"}


def test_sin_web_dropped_when_email_required(cfg):
    res = score_business(base_biz(website=None, website_kind="none", phone_e164="+34963123456"), None, cfg)
    assert res["segment"] == "DESCARTADO" and res["segment_reason"] == "sin email de empresa"


def test_social_only_business_keeps_profile_link(cfg):
    res = score_business(base_biz(website="https://www.facebook.com/x", website_kind="social"), None, cfg)
    assert res["social_links"] == {"facebook": "https://www.facebook.com/x"}


def test_chains_and_org_subpages_are_excluded(cfg, site_html):
    res = score_business(base_biz(website="https://www.adeslasdental.es/", domain="adeslasdental.es"), snapshot(site_html), cfg)
    assert res["segment"] == "DESCARTADO" and "cadena" in res["segment_reason"]
    res = score_business(base_biz(website="https://odsolidaria.org/clinicas/valencia/", domain="odsolidaria.org"), snapshot(site_html), cfg)
    assert res["segment"] == "DESCARTADO"
    res = score_business(base_biz(website="https://www.otra-org.es/centros/valencia/", domain="otra-org.es"), snapshot(site_html), cfg)
    assert "subpágina" in res["segment_reason"]
    res = score_business(base_biz(website="https://dentistasgrau.com/contacto", domain="dentistasgrau.com"), snapshot(site_html), cfg)
    assert res["segment"] == "A"


def test_free_subdomain_finding(cfg):
    from leadagent.checks.parse import ParsedSite
    from leadagent.checks.site_checks import CheckContext, check_free_subdomain
    ctx = CheckContext(thresholds={}, industry={}, city=None)
    assert check_free_subdomain({}, ParsedSite("", "https://moltoabogados.wixsite.com/x"), ctx) == [("free_subdomain", "moltoabogados.wixsite.com")]
    assert check_free_subdomain({}, ParsedSite("", "https://bufete.es/"), ctx) == []


def test_excluded_industry_and_required_contacts(cfg, site_html):
    snap = snapshot(site_html)
    snap["legal"]["aviso"]["emails"] = ["info@sonrisaturia.example"]
    ok = score_business(base_biz(phone_e164="+34963123456"), snap, cfg)
    assert ok["segment"] == "A"
    lawyer = score_business(base_biz(branche="abogados", phone_e164="+34963123456"), snap, cfg)
    assert lawyer["segment"] == "DESCARTADO" and "sector excluido" in lawyer["segment_reason"]
    snap_no_mail = snapshot(site_html)
    snap_no_mail["home_html"] = snap_no_mail["home_html"].replace("info@sonrisaturia.example", "")
    snap_no_mail["pages"]["contact"]["html"] = ""
    res = score_business(base_biz(phone_e164="+34963123456"), snap_no_mail, cfg)
    assert res["segment"] == "DESCARTADO" and res["segment_reason"] == "sin email de empresa"


def test_legacy_hunter_profile(site_html):
    from leadagent.config import PROJECT_ROOT, AppConfig
    cfg2 = AppConfig(PROJECT_ROOT / "config", "sin_web_obsoletas")
    assert cfg2.scoring["lead_segments"] == ["OBSOLETA", "SIN_WEB"]
    assert cfg2.scoring["exclude"]["industries"] == ["abogados"]  # Basis bleibt erhalten
    # Ohne Website: Telefon UND Firmen-E-Mail (z. B. aus OSM) nötig
    res = score_business(base_biz(website=None, website_kind="none", phone_e164="+34963123456",
                                  source_email="info@sonrisaturia.es"), None, cfg2)
    assert res["segment"] == "SIN_WEB", res["segment_reason"]
    res = score_business(base_biz(website=None, website_kind="none", phone_e164="+34963123456"), None, cfg2)
    assert res["segment_reason"] == "sin email de empresa"
    # Ohne Telefon -> raus
    res = score_business(base_biz(website=None, website_kind="none"), None, cfg2)
    assert res["segment"] == "DESCARTADO"
    # Mittelmäßige Website (Sonrisa) ist für Agent 2 nicht alt genug
    res = score_business(base_biz(phone_e164="+34963123456"), snapshot(site_html), cfg2)
    assert res["segment"] in ("OBSOLETA", "DESCARTADO")


def test_legacy_hunter_obsolete_site(site_html):
    from leadagent.config import PROJECT_ROOT, AppConfig
    cfg2 = AppConfig(PROJECT_ROOT / "config", "sin_web_obsoletas")
    snap = snapshot(site_html)
    snap["home_html"] = site_html("ruzafa")
    snap["legal"]["aviso"] = {"ok": True, "status": 200, "has_tax_id": True, "emails": ["info@ruzafa.es"]}
    res = score_business(base_biz(phone_e164="+34963123456"), snap, cfg2)
    assert res["segment"] == "OBSOLETA", res["segment_reason"]
    assert "flash" in res["segment_reason"] or "no_viewport" in res["segment_reason"]


def test_chain_detected_by_name_and_unverified_sin_web(cfg):
    from leadagent.config import PROJECT_ROOT, AppConfig
    cfg2 = AppConfig(PROJECT_ROOT / "config", "sin_web_obsoletas")
    dentix = base_biz(name="Dentix", website=None, website_kind="none", phone_e164="+34965000000")
    assert "cadena" in score_business(dentix, None, cfg2)["segment_reason"]
    osm = base_biz(name="Clínica Dental Sol", website=None, website_kind="none", phone_e164="+34965000000", source="osm")
    assert "comprobar si tiene web" in score_business(osm, None, cfg2)["segment_reason"]
    osm["notes"] = "web-check"
    osm["source_email"] = "info@clinicadentalsol.es"
    assert score_business(osm, None, cfg2)["segment"] == "SIN_WEB"


def test_upsell_start_and_design_types(cfg):
    from leadagent.report.dossier import choose_design_type, classify_old_design, upsell_plan
    plan = upsell_plan(["legal_compliance", "booking", "seo", "google_ads", "reviews_management"], cfg,
                       {"no_cookie_banner", "no_booking"}, {"ads": []}, {"tier": 1})
    assert [o["key"] for o in plan["start"]] == ["legal_compliance", "booking"]
    assert all(o["key"] not in ("legal_compliance", "booking") for o in plan["month2"] + plan["month3"])
    plan = upsell_plan(["google_ads", "seo"], cfg, set(), {"ads": ["google_ads"]}, None)
    assert [o["key"] for o in plan["start"]] == ["google_ads"]
    assert choose_design_type(cfg, "reformas", {"can_pay": 60})["key"] == "obra_solida"
    assert choose_design_type(cfg, "clinica_dental", {"can_pay": 90})["key"] == "clinica_premium"
    assert classify_old_design("own", [{"id": "no_viewport"}], None)[0].startswith("Nur Desktop")
    assert classify_old_design("none", [], None)[0] == "Keine Website"
