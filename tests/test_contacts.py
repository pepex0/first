"""Kontaktdaten: nur Firmen-Kontaktwege, keine persönlichen E-Mail-Adressen."""

import pytest

from leadagent.checks.parse import ParsedSite
from leadagent.signals.contacts import extract_contacts, is_business_email

BASE = "https://clinicaruzafa.es/"


@pytest.mark.parametrize("email, expected", [
    ("info@clinicaruzafa.es", True),
    ("citas@clinicaruzafa.es", True),
    ("recepcion2@clinicaruzafa.es", True),
    ("clinicaruzafa@gmail.com", True),          # entspricht Domain
    ("maria.garcia@clinicaruzafa.es", False),   # persönlich
    ("jlopez@gmail.com", False),
    ("info@example.com", False),
    ("logo@2x.png", False),
])
def test_is_business_email(email, expected):
    assert is_business_email(email, "clinicaruzafa.es", "Clínica Dental Ruzafa") is expected


def test_extract_contacts_from_html():
    html = """
    <a href="tel:+34 963 98 76 54">Llamar</a>
    <a href="https://wa.me/34600112233">WhatsApp</a>
    <a href="mailto:info@clinicaruzafa.es?subject=Hola">Email</a>
    <p>Escríbenos a citas@clinicaruzafa.es o a la doctora ana.perez@clinicaruzafa.es. Fijo: 961 11 22 33</p>
    <a href="https://www.facebook.com/clinicaruzafa">FB</a>
    <a href="https://www.facebook.com/sharer/sharer.php?u=x">Compartir</a>
    <a href="https://www.instagram.com/clinicaruzafa/">IG</a>
    <a href="https://www.doctoralia.es/clinicas/ruzafa">Pide cita</a>
    """
    c = extract_contacts(ParsedSite(html, BASE), "Clínica Dental Ruzafa", ["dpo.juan@clinicaruzafa.es"], BASE + "contacto")
    assert c["phones"] == ["+34963987654", "+34961112233"]
    assert c["whatsapp"] == "+34600112233"
    assert c["emails"] == ["info@clinicaruzafa.es", "citas@clinicaruzafa.es"]
    assert c["social"] == {"facebook": "https://www.facebook.com/clinicaruzafa",
                           "instagram": "https://www.instagram.com/clinicaruzafa/"}
    assert c["booking_url"].startswith("https://www.doctoralia.es")
    assert c["contact_page"] == BASE + "contacto"


def test_whatsapp_api_link():
    c = extract_contacts(ParsedSite('<a href="https://api.whatsapp.com/send?phone=34600112233&text=hola">wa</a>', BASE))
    assert c["whatsapp"] == "+34600112233"


@pytest.mark.parametrize("text, expected", [
    ("Tel. 96 155 11 11", ["+34961551111"]),
    ("Llámanos al 963 12 34 56 o 600-11-22-33", ["+34963123456", "+34600112233"]),
    ("Precio 1.234.567,89 € y 0,9444444444", []),
])
def test_phone_formats_in_text(text, expected):
    assert extract_contacts(ParsedSite(f"<p>{text}</p>", BASE))["phones"] == expected


def test_viewport_initial_scale_counts_as_mobile(cfg):
    from leadagent.checks.site_checks import CheckContext, check_mobile
    ctx = CheckContext(thresholds={}, industry={}, city=None)
    ok = ParsedSite('<meta name="viewport" content="initial-scale=1, maximum-scale=5">', BASE)
    assert check_mobile({}, ok, ctx) == []
    bad = ParsedSite('<meta name="viewport" content="user-scalable=no">', BASE)
    assert check_mobile({}, bad, ctx) == [("no_viewport", "")]


def test_whatsapp_without_country_code():
    c = extract_contacts(ParsedSite('<a href="https://wa.me/613910335">wa</a>', BASE))
    assert c["whatsapp"] == "+34613910335"


def test_facebook_profile_id_kept():
    c = extract_contacts(ParsedSite('<a href="https://www.facebook.com/profile.php?id=1000123">fb</a>', BASE))
    assert c["social"]["facebook"] == "https://www.facebook.com/profile.php?id=1000123"


def test_foreign_role_email_rejected():
    assert is_business_email("info@tuclinicadelpie.com", "tuclinicadelpie.com", "Clinica del Pie")
    assert not is_business_email("info@reyeslasanta.com", "tuclinicadelpie.com", "Clinica del Pie")
    assert is_business_email("administracion@clinicadentalhortanord.es", "clinicahortanord.es", "Clínica dental Horta Nord")


def test_plus_double_zero_phone():
    from leadagent.discovery.dedupe import normalize_phone
    assert normalize_phone("+0034639661254") == "+34639661254"
