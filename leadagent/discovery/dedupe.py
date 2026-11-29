"""Normalisierung von Domain/Telefon, Website-Klassifikation und Dubletten-Abgleich."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from leadagent.util import norm

# Einträge, die keine eigene Website sind
SOCIAL_HOSTS = (
    "facebook.com", "fb.com", "instagram.com", "linkedin.com", "tiktok.com", "twitter.com",
    "x.com", "youtube.com", "linktr.ee", "wa.me", "whatsapp.com", "pinterest.com",
)
DIRECTORY_HOSTS = (
    "doctoralia.es", "doctoralia.com", "topdoctors.es", "paginasamarillas.es", "habitissimo.es",
    "tripadvisor.es", "tripadvisor.com", "thefork.es", "eltenedor.es", "booking.com",
    "idealista.com", "fotocasa.es", "treatwell.es", "booksy.com", "google.com", "business.site",
    "sites.google.com", "goo.gl", "g.page", "yelp.es", "cylex.es", "infobel.com", "abogados365.com",
)


def normalize_domain(url: str | None) -> str | None:
    """'https://WWW.Ejemplo.es/contacto' -> 'ejemplo.es' (Port bleibt erhalten)."""
    if not url:
        return None
    url = url.strip()
    if re.match(r"^(mailto|tel|javascript|whatsapp|sms|data|callto|fax):", url, re.I):
        return None
    if "://" not in url:
        url = "http://" + url
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower().rstrip(".")
        port = parts.port
    except ValueError:
        return None
    if not host:
        return None
    if host.startswith("www."):
        host = host[4:]
    if port and port not in (80, 443):
        host = f"{host}:{port}"
    return host


def _host_matches(host: str, suffixes: tuple[str, ...]) -> bool:
    h = host.split(":")[0]
    return any(h == s or h.endswith("." + s) for s in suffixes)


def classify_website(url: str | None) -> str:
    """own | social | directory | none"""
    domain = normalize_domain(url)
    if not domain:
        return "none"
    if _host_matches(domain, SOCIAL_HOSTS):
        return "social"
    if _host_matches(domain, DIRECTORY_HOSTS):
        return "directory"
    return "own"


def normalize_phone(phone: str | None) -> str | None:
    """Spanische Nummern nach E.164 (+34XXXXXXXXX). Andere internationale bleiben +<digits>."""
    if not phone:
        return None
    raw = phone.strip()
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return None
    if raw.startswith("+"):
        if digits.startswith("00"):  # "+0034..." -> "+34..."
            digits = digits[2:]
        return "+" + digits
    if digits.startswith("0034"):
        digits = digits[4:]
    elif digits.startswith("34") and len(digits) == 11:
        digits = digits[2:]
    if len(digits) == 9 and digits[0] in "6789":
        return "+34" + digits
    return "+" + digits if len(digits) > 9 else None


def address_key(address: str | None) -> str:
    """Grober Vergleichsschlüssel für Adressen (Straße + Nummer)."""
    a = norm(address)
    a = re.sub(r"\b(calle|c/|avenida|avda\.?|av\.?|plaza|pl\.?|carrer)\b", "", a)
    a = re.sub(r"[^a-z0-9 ]", " ", a)
    return " ".join(a.split()[:4])


ENTITY_MARKERS = re.compile(
    r"\b(s\.?l\.?u?|s\.?a\.?|s\.?l\.?p\.?|s\.?c\.?|cb|c\.b\.|clinicas?|centros?|grupo|asociados|"
    r"hotel(es)?|hostal|restaurantes?|inmobiliarias?|academias?|talleres?|gestorias?|asesorias?|despachos?|"
    r"bufetes?|instituto|policlinicas?|dental(es)?|odontologic[oa]s?|estudios?|abogados|consulting|"
    r"servicios|reformas|construcciones|auto(s)?|motor|inmuebles|propiedades)\b"
)


def likely_sole_trader(name: str | None) -> bool:
    """Heuristik: Name ohne Firmen-/Einrichtungsbegriff -> evtl. Einzelunternehmer (autónomo).

    Bei Einzelunternehmern sind auch Firmendaten personenbezogen (DSGVO) -> mehr Sorgfalt.
    """
    n = norm(name)
    if not n:
        return False
    return ENTITY_MARKERS.search(n) is None
