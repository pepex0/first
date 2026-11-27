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
