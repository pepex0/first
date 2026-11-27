"""Website-Checks gegen HTML-Fixtures (die Demo-Websites) – ohne Netzwerk und Browser."""

from leadagent.audit.runner import has_tax_id
from leadagent.checks.parse import ParsedSite
from leadagent.checks.site_checks import (
    CheckContext, check_conversion, check_copyright, check_https, check_i18n, check_legal, check_mobile,
    check_psi, check_seo, check_tech, check_weight, run_checks,
)
from leadagent.signals.hours import weekly_hours
from leadagent.signals.website import extract_site_signals

BASE = "http://clinica.example/"


def ctx(cfg, booking=True, tourist=True, year=2026):
    return CheckContext(thresholds=cfg.scoring["weakness"]["thresholds"],
                        industry={"booking_relevant": booking}, city={"tourist": tourist}, current_year=year)


def ids(hits):
    return {h[0] for h in hits}


def good_snapshot():
    return {
        "https": {"final_is_https": True, "ssl_valid": True},
        "legal": {"aviso": {"ok": True, "has_tax_id": True, "status": 200},
                  "privacy": {"ok": True, "mentions_cookies": False, "status": 200},
                  "cookies": {"ok": True, "status": 200}},
        "banner": {"visible": True, "vendors": []},
        "cookies": [{"name": "PHPSESSID", "domain": "clinica.example"}],
        "mobile": {"scrollWidth": 390, "innerWidth": 390},
        "psi": {"mobile": {"performance": 90, "seo": 95, "accessibility": 90}, "desktop": {"performance": 95}},
        "resources": [{"type": "image", "size": 100_000}],
        "broken_links": {"checked": 5, "broken": []},
    }


def test_good_site_has_almost_no_findings(cfg, site_html):
    site = ParsedSite(site_html("dentalplus"), BASE)
    hits = run_checks(good_snapshot(), site, ctx(cfg))
    assert ids(hits) == set(), hits


def test_mediocre_site(cfg, site_html):
    site = ParsedSite(site_html("sonrisa"), BASE, {"contact": site_html("sonrisa", "contacto.html")})
    found = ids(run_checks(good_snapshot(), site, ctx(cfg)))
    assert {"no_click_to_call", "no_whatsapp", "no_booking", "no_clear_cta", "no_contact_form",
            "no_map", "missing_meta_description", "no_schema_localbusiness", "outdated_copyright",
            "old_jquery", "spanish_only_tourist"} <= found
    assert "no_viewport" not in found and "missing_h1" not in found and "missing_title" not in found


def test_outdated_site_tech(cfg, site_html):
    site = ParsedSite(site_html("ruzafa"), BASE)
    found = ids(check_tech({}, site, ctx(cfg)))
    assert {"flash", "table_layout", "old_cms"} <= found
    assert ids(check_mobile({}, site, ctx(cfg))) == {"no_viewport"}
    assert ("missing_title", "«Inicio»") in check_seo({}, site, ctx(cfg))


def test_copyright_years(cfg):
    c = ctx(cfg, year=2026)
    assert check_copyright({}, ParsedSite("<footer>© 2021 Foo</footer>", BASE), c) == [("outdated_copyright", "2021")]
    assert check_copyright({}, ParsedSite("<footer>© 2015-2022 Foo</footer>", BASE), c) == []
    assert check_copyright({}, ParsedSite("<footer>Copyright 2025</footer>", BASE), c) == []
    assert check_copyright({}, ParsedSite("<p>sin año</p>", BASE), c) == []


def test_https_checks(cfg):
    site = ParsedSite("<html></html>", BASE)
    assert ids(check_https({"https": {"final_is_https": False, "ssl_valid": None}}, site, ctx(cfg))) == {"no_https"}
    assert ids(check_https({"https": {"final_is_https": False, "ssl_valid": False}}, site, ctx(cfg))) == {"ssl_invalid"}
    assert check_https({"https": {"final_is_https": True, "ssl_valid": True}}, site, ctx(cfg)) == []


def test_horizontal_scroll(cfg):
    site = ParsedSite('<meta name="viewport" content="width=device-width">', BASE)
    assert ids(check_mobile({"mobile": {"scrollWidth": 700, "innerWidth": 390}}, site, ctx(cfg))) == {"horizontal_scroll"}


def test_psi_thresholds(cfg):
    site = ParsedSite("", BASE)
    snap = {"psi": {"mobile": {"performance": 40, "seo": 70, "accessibility": 60}, "desktop": {"performance": 45}}}
    assert ids(check_psi(snap, site, ctx(cfg))) == {"psi_mobile_slow", "psi_desktop_slow", "psi_seo_low", "psi_accessibility_low"}
    snap = {"psi": {"mobile": {"performance": 65}, "desktop": None}}
    assert ids(check_psi(snap, site, ctx(cfg))) == {"psi_mobile_mediocre"}
    assert check_psi({"psi": {"mobile": None, "desktop": None}}, site, ctx(cfg)) == []


def test_page_weight(cfg):
    site = ParsedSite("", BASE)
    res = [{"type": "image", "size": 2_000_000}, {"type": "image", "size": 1_500_000}, {"type": "script", "size": 1_000_000}]
    assert ids(check_weight({"resources": res}, site, ctx(cfg))) == {"heavy_page", "unoptimized_images"}


def test_legal_checks(cfg):
    site = ParsedSite("", BASE)
    snap = {"legal": {"aviso": None, "privacy": None, "cookies": None}, "banner": {"visible": False, "vendors": []},
            "cookies": [{"name": "_ga", "domain": "x"}, {"name": "_fbp", "domain": "x"}]}
    hits = check_legal(snap, site, ctx(cfg))
    assert ids(hits) == {"no_aviso_legal", "no_privacy_policy", "no_cookie_policy", "no_cookie_banner", "cookies_before_consent"}
    assert ("cookies_before_consent", "_fbp, _ga") in hits
    snap = {"legal": {"aviso": {"ok": True, "has_tax_id": False, "status": 200},
                      "privacy": {"ok": True, "mentions_cookies": True}, "cookies": None},
            "banner": {"visible": False, "vendors": ["cookiebot/cookieconsent"]}, "cookies": []}
    assert ids(check_legal(snap, site, ctx(cfg))) == {"aviso_legal_incomplete"}


def test_legal_page_404_counts_as_missing(cfg):
    snap = {"legal": {"aviso": {"ok": False, "status": 404}, "privacy": {"ok": True}, "cookies": {"ok": True}},
            "banner": {"visible": True}}
    assert "no_aviso_legal" in ids(check_legal(snap, ParsedSite("", BASE), ctx(cfg)))


def test_booking_only_for_relevant_industries(cfg, site_html):
    site = ParsedSite(site_html("sonrisa"), BASE)
    assert "no_booking" in ids(check_conversion({}, site, ctx(cfg, booking=True)))
    assert "no_booking" not in ids(check_conversion({}, site, ctx(cfg, booking=False)))


def test_plain_contact_menu_is_not_a_cta(cfg):
    site = ParsedSite('<a href="/contacto">Contacto</a><a href="tel:+34600">Llamar</a>', BASE)
    assert "no_clear_cta" in ids(check_conversion({}, site, ctx(cfg)))
    site = ParsedSite('<a class="btn" href="/contacto">Contacto</a>', BASE)
    assert "no_clear_cta" not in ids(check_conversion({}, site, ctx(cfg)))
    site = ParsedSite('<a href="/cita">Pide cita</a>', BASE)
    assert "no_clear_cta" not in ids(check_conversion({}, site, ctx(cfg)))


def test_multilingual_only_flagged_in_tourist_areas(cfg, site_html):
    site = ParsedSite(site_html("sonrisa"), BASE)
    assert ids(check_i18n({}, site, ctx(cfg, tourist=True))) == {"spanish_only_tourist"}
    assert check_i18n({}, site, ctx(cfg, tourist=False)) == []
    assert check_i18n({}, ParsedSite(site_html("dentalplus"), BASE), ctx(cfg, tourist=True)) == []


def test_parsed_site_legal_links(site_html):
    site = ParsedSite(site_html("sonrisa"), BASE)
    assert site.find_legal_link("aviso") == BASE + "aviso-legal.html"
    assert site.find_legal_link("privacy") == BASE + "privacidad.html"
    assert site.find_legal_link("cookies") is None
    assert site.find_legal_link("contact") == BASE + "contacto.html"
    assert BASE + "equipo.html" in site.internal_links()
    assert all(not u.startswith(("tel:", "mailto:")) for u in site.internal_links())


def test_site_signals(site_html):
    s = extract_site_signals(ParsedSite(site_html("sonrisa"), BASE))
    assert s["ads"] == ["google_ads"] and s["social"] == ["facebook", "instagram"] and s["hiring"]
    s = extract_site_signals(ParsedSite(site_html("clinicamar"), BASE))
    assert "meta_pixel" in s["ads"] and s["multi_location_text"]
    s = extract_site_signals(ParsedSite(site_html("dentalplus"), BASE))
    assert s["booking_tools"] == ["doctoralia"]


def test_tax_id_detection():
    assert has_tax_id("Titular: Foo S.L., CIF B-98.765.432, Valencia")
    assert has_tax_id("NIF: 12345678Z")
    assert has_tax_id("NIE X1234567L")
    assert not has_tax_id("Teléfono 963 12 34 56, CP 46006")


def test_weekly_hours():
    split_shift = {"periods": [
        *[{"open": {"day": d, "hour": 9, "minute": 0}, "close": {"day": d, "hour": 14, "minute": 0}} for d in range(1, 6)],
        *[{"open": {"day": d, "hour": 16, "minute": 0}, "close": {"day": d, "hour": 20, "minute": 0}} for d in range(1, 6)],
    ]}
    assert weekly_hours(split_shift) == (45.0, False)
    overnight = {"periods": [{"open": {"day": 6, "hour": 20, "minute": 0}, "close": {"day": 0, "hour": 2, "minute": 0}}]}
    assert weekly_hours(overnight) == (6.0, True)
    assert weekly_hours({"periods": [{"open": {"day": 0, "hour": 0, "minute": 0}}]}) == (168.0, True)
    assert weekly_hours(None) == (None, False)


def test_legal_combined_pages(cfg):
    site = ParsedSite("", BASE)
    snap = {"legal": {"aviso": None,
                      "privacy": {"ok": True, "status": 200, "has_tax_id": True, "mentions_aviso": True,
                                  "mentions_privacy": True, "mentions_cookie_policy": True},
                      "cookies": None},
            "banner": {"visible": True}}
    assert check_legal(snap, site, ctx(cfg)) == []


def test_legal_links_must_be_own_pages():
    html = '<a href="https://wordpress.org/plugins/gdpr-cookie-compliance/">GDPR Cookie</a>' \
           '<a href="/terminos-legales">Términos legales</a><a href="/lopd/">LOPD</a>'
    s = ParsedSite(html, BASE)
    assert s.find_legal_link("cookies") is None
    assert s.find_legal_link("aviso") == BASE + "terminos-legales"
    assert s.find_legal_link("privacy") == BASE + "lopd/"


def test_seo_spam_detected(cfg):
    from leadagent.checks.site_checks import check_seo_spam
    s = ParsedSite('<a href="/x">Comprar tadalafil sin receta</a><a href="/y">Implantes</a>', BASE)
    assert check_seo_spam({}, s, ctx(cfg)) == [("seo_spam", "tadalafil")]
    assert check_seo_spam({}, ParsedSite('<a href="/y">Implantes</a>', BASE), ctx(cfg)) == []
