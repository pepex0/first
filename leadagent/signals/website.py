"""Zahlungsfähigkeits-Signale aus der Website (Werbebudget, Buchungstools, Social, Jobs, Filialen)."""

from __future__ import annotations

import re

from leadagent.checks.parse import ParsedSite
from leadagent.checks.site_checks import BOOKING_HOSTS

GOOGLE_ADS = re.compile(r"googleadservices\.com|googleads\.g\.doubleclick\.net|gtag\(\s*['\"]config['\"]\s*,\s*['\"]aw-|['\"]aw-\d{6,}")
META_PIXEL = re.compile(r"connect\.facebook\.net/[^\"']*/fbevents\.js|fbq\(\s*['\"]init")
TAG_MANAGER = re.compile(r"googletagmanager\.com/gtm\.js|gtm-[a-z0-9]{4,}")
SOCIAL = {
    "facebook": re.compile(r"facebook\.com/(?!sharer|share|dialog|plugins|tr\b)"),
    "instagram": re.compile(r"instagram\.com/(?!p/|explore)"),
    "linkedin": re.compile(r"linkedin\.com/(company|in|school)/"),
    "tiktok": re.compile(r"tiktok\.com/@"),
    "youtube": re.compile(r"youtube\.com/(channel|c/|@|user)"),
    "x": re.compile(r"(twitter|x)\.com/(?!intent|share|home)[a-z0-9_]+"),
}
HIRING = re.compile(r"trabaja con nosotros|unete a (nuestro|el) equipo|ofertas de empleo|bolsa de (trabajo|empleo)|we.?re hiring|buscamos (personal|profesionales)")
HIRING_LINK = re.compile(r"^(empleo|trabajo|careers|empleo y talento)$")
MULTI_LOCATION = re.compile(r"nuestr[oa]s (clinicas|centros|sedes|oficinas|tiendas|talleres|restaurantes|hoteles|academias|delegaciones)")
STREET_PC = re.compile(r"(?:c/|calle|avda\.?|avenida|plaza|pl\.|carrer|paseo|pg\.|poligono)[^|]{0,80}?\b((?:0[1-9]|[1-4]\d|5[0-2])\d{3})\b", re.I)


def extract_site_signals(site: ParsedSite) -> dict:
    html = site.html_all_lower + " " + site.inline_scripts.lower()
    srcs = " ".join(site.all_srcs()).lower()
    hay = html + " " + srcs
    ads = []
    if GOOGLE_ADS.search(hay):
        ads.append("google_ads")
    if META_PIXEL.search(hay):
        ads.append("meta_pixel")
    if TAG_MANAGER.search(hay):
        ads.append("tag_manager")
    booking = sorted({h for h in BOOKING_HOSTS if h in srcs})
    social = sorted({name for name, rx in SOCIAL.items() if any(rx.search(l.href.lower()) for l in site.links)})
    link_texts = " ".join(l.text for l in site.links)
    hiring = bool(HIRING.search(link_texts) or HIRING.search(site.text_all_norm)
                  or any(HIRING_LINK.search(l.text) for l in site.links))
    postal_codes = {m.group(1) for m in STREET_PC.finditer(site.text_all)}
    multi = bool(MULTI_LOCATION.search(site.text_all_norm)) or len(postal_codes) >= 2
    return {
        "ads": ads,
        "booking_tools": booking,
        "social": social,
        "hiring": hiring,
        "multi_location_text": multi,
    }
