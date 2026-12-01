"""Kontaktdaten der Firma aus der Website: Telefone, WhatsApp, allgemeine Firmen-E-Mails,
Kontaktseite, Buchungslink, Social-Media-Profile.

Compliance: Es werden nur *Firmen*-Kontaktwege gespeichert. E-Mail-Adressen nur, wenn sie
erkennbar eine allgemeine Firmenadresse sind (info@, citas@, …) oder dem Firmennamen bzw. der
Domain entsprechen. Persönliche Adressen (nombre.apellido@…) werden verworfen. E-Mails dürfen
nach LSSI Art. 21 erst nach vorheriger Einwilligung für Werbung genutzt werden.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, unquote, urlsplit

from leadagent.checks.parse import ParsedSite
from leadagent.checks.site_checks import BOOKING_HOSTS
from leadagent.discovery.dedupe import normalize_domain, normalize_phone
from leadagent.util import norm

EMAIL_RE = re.compile(r"[a-z0-9][a-z0-9._%+-]{0,63}@[a-z0-9.-]+\.[a-z]{2,}", re.I)
# 9 Ziffern, beginnend mit 6-9, beliebig mit Leerzeichen/Punkt/Bindestrich gruppiert (963 12 34 56, 96 155 11 11, 961551111)
PHONE_TEXT_RE = re.compile(r"(?<![\d+.,])(?:\+34[\s.-]?)?([6789](?:[ .-]?\d){8})(?![\d.,]?\d)")
ROLE_LOCAL_PARTS = {
    "info", "informacion", "contacto", "contact", "contacta", "hola", "hello", "admin", "administracion",
    "recepcion", "citas", "cita", "citaprevia", "clinica", "consulta", "consultas", "reservas", "reserva",
    "booking", "bookings", "oficina", "despacho", "secretaria", "comercial", "ventas", "atencion",
    "atencionalcliente", "clientes", "pacientes", "gestion", "general", "central", "presupuestos",
    "mail", "correo", "web", "hotel", "restaurante", "academia", "taller", "bufete", "inmobiliaria",
    "alquiler", "alquileres", "obras", "proyectos", "rrhh", "empleo", "facturacion", "dental", "office",
    # Englisch (USA)
    "reservations", "reservation", "events", "event", "privateevents", "catering", "inquiries", "inquiry",
    "manager", "management", "eat", "dine", "orders", "order", "team", "marketing", "press", "media",
    "hospitality", "kitchen", "chef", "service", "customerservice", "feedback", "careers", "jobs", "gm",
}
FREEMAIL = {"gmail.com", "hotmail.com", "hotmail.es", "outlook.com", "outlook.es", "yahoo.es", "yahoo.com",
            "icloud.com", "live.com", "telefonica.net", "gmx.es", "protonmail.com",
            "aol.com", "comcast.net", "bellsouth.net", "att.net", "me.com", "mac.com", "msn.com", "ymail.com",
            "verizon.net", "earthlink.net"}
IGNORE_EMAIL_DOMAINS = ("example.com", "sentry.io", "wixpress.com", "domain.com", "email.com", "tudominio.com")
SOCIAL = {
    "facebook": re.compile(r"facebook\.com/(?!sharer|share|dialog|plugins|tr\b|groups|profile\.php)[^/?#]+"),
    "instagram": re.compile(r"instagram\.com/(?!p/|explore|reel)[^/?#]+"),
    "linkedin": re.compile(r"linkedin\.com/(company|school)/[^/?#]+"),
    "tiktok": re.compile(r"tiktok\.com/@[^/?#]+"),
    "youtube": re.compile(r"youtube\.com/(channel/|c/|@|user/)[^/?#]+"),
    "x": re.compile(r"(?:twitter|x)\.com/(?!intent|share|home|search)[a-z0-9_]{2,}"),
}


def _compact(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", norm(s))


def is_business_email(email: str, site_domain: str | None, business_name: str | None) -> bool:
    """Allgemeine Firmenadresse? (Persönliche Adressen -> False)"""
    local, _, dom = email.lower().partition("@")
    if any(dom.endswith(d) for d in IGNORE_EMAIL_DOMAINS) or re.search(r"\.(png|jpe?g|gif|webp|svg)$", dom):
        return False
    base_local = re.sub(r"[\d._-]+$", "", local)
    label = _compact((site_domain or "").split(":")[0].rsplit(".", 1)[0])
    name = _compact(business_name or "")
    dom_label = _compact(dom.rsplit(".", 1)[0])
    site_host = (site_domain or "").split(":")[0].lower()
    # Gehört die Adress-Domain zur Firma? (eigene Domain, Freemail, oder Domain enthält Namen/Website-Label)
    own_domain = bool(site_host) and (site_host == dom or site_host.endswith("." + dom) or dom.endswith("." + site_host)
                                      or (label and (label in dom_label or dom_label in label)))
    name_domain = bool(name) and len(dom_label) >= 5 and (dom_label in name or name in dom_label)
    if base_local in ROLE_LOCAL_PARTS:
        # info@ einer FREMDEN Domain (Partner, andere Praxis) zählt nicht
        return own_domain or name_domain or dom in FREEMAIL or not site_host
    # Lokaler Teil entspricht Domain bzw. Firmennamen (z. B. clinicaruzafa@gmail.com)
    loc = _compact(local)
    if len(loc) >= 5 and ((label and (loc in label or label in loc)) or (name and loc in name)):
        return True
    return False


def _wa_number(digits: str) -> str | None:
    digits = re.sub(r"\D", "", digits)
    if len(digits) == 9:  # spanische Nummer ohne Ländervorwahl
        return normalize_phone(digits)
    return normalize_phone("+" + digits) if digits else None


def _phone_from_wa(url: str) -> str | None:
    p = urlsplit(url)
    if "wa.me" in p.netloc:
        return _wa_number(p.path.strip("/").split("/")[0])
    q = parse_qs(p.query)
    if "phone" in q:
        return _wa_number(q["phone"][0])
    return None


def extract_contacts(site: ParsedSite, business_name: str | None = None,
                     extra_emails: list[str] | None = None, contact_page: str | None = None) -> dict:
    phones: list[str] = []
    whatsapp = None
    emails_raw: list[str] = list(extra_emails or [])
    social: dict[str, str] = {}
    booking_url = None

    for link in site.links:
        raw = link.raw_href.strip()
        low = raw.lower()
        if low.startswith("tel:"):
            ph = normalize_phone(unquote(raw[4:]))
            if ph:
                phones.append(ph)
        elif low.startswith("mailto:"):
            emails_raw.append(unquote(raw[7:]).split("?")[0])
        elif "wa.me/" in low or "api.whatsapp.com/send" in low or "web.whatsapp.com/send" in low:
            whatsapp = whatsapp or _phone_from_wa(link.href)
        href_low = link.href.lower()
        for net, rx in SOCIAL.items():
            if net not in social and (rx.search(href_low) or (net == "facebook" and "facebook.com/profile.php?id=" in href_low)):
                social[net] = link.href if "profile.php" in href_low else link.href.split("?")[0]
        if booking_url is None and any(h in href_low for h in BOOKING_HOSTS):
            booking_url = link.href
    for src in site.iframe_srcs:
        if booking_url is None and any(h in src.lower() for h in BOOKING_HOSTS):
            booking_url = src

    emails_raw += EMAIL_RE.findall(site.text_all)
    for m in PHONE_TEXT_RE.finditer(site.text_all):
        ph = normalize_phone(m.group(1))
        if ph and len(ph) == 12:
            phones.append(ph)

    emails = []
    for e in emails_raw:
        e = e.strip().strip(".,;").lower()
        if EMAIL_RE.fullmatch(e) and e not in emails and is_business_email(e, site.domain, business_name):
            emails.append(e)

    return {
        "phones": list(dict.fromkeys(phones))[:5],
        "whatsapp": whatsapp,
        "emails": emails[:3],
        "contact_page": contact_page,
        "booking_url": booking_url,
        "social": social,
    }


def collect_page_emails(html: str) -> list[str]:
    """Für das Audit: E-Mail-Kandidaten einer Unterseite (gefiltert wird erst beim Scoring)."""
    return list(dict.fromkeys(e.lower() for e in EMAIL_RE.findall(html or "")))[:10]
