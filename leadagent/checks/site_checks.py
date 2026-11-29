"""Website-Checks. Jede Funktion ist rein: (Snapshot, ParsedSite, Kontext) -> Liste von (mangel_id, evidenz).

Gewicht und spanische Erklärung kommen aus config/findings_es.yaml.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Callable, Iterable

from leadagent.checks.parse import ParsedSite
from leadagent.util import norm

Hit = tuple[str, str]  # (finding_id, evidence)


@dataclass
class CheckContext:
    thresholds: dict
    industry: dict
    city: dict | None
    current_year: int = field(default_factory=lambda: date.today().year)


# ----------------------------------------------------------------------------
# Muster
# ----------------------------------------------------------------------------
BOOKING_HOSTS = (
    "doctoralia", "calendly.com", "bookitit", "thefork", "eltenedor", "booksy.com", "treatwell",
    "simplybook", "reservio", "covermanager", "setmore", "acuityscheduling", "youcanbook.me",
    "cita-previa", "citaprevia", "gesden", "clinic-cloud", "cliniccloud", "flowww", "koibox",
    "restoo", "tablein", "mews.com", "cloudbeds", "booking-engine", "bookingengine", "sirvoy",
    "webhotelier", "synxis", "avirato", "neobookings", "hotetec", "ulyses", "zenchef", "dentalink",
    "agendapro", "timify", "zcal", "cal.com", "tucitaonline", "reservaentuweb",
)
BOOKING_TEXT = re.compile(
    r"(pide|pedir|solicita|solicitar|reserva|reservar|agenda|concierta|concertar)\s+(tu\s+|su\s+|una\s+)?"
    r"(cita|mesa|hora|habitacion|visita|clase)\s*(online|on-line|ahora|aqui)?|reserva(s)?\s+online|cita\s+online"
)
# Klare Handlungsaufforderung (ein reiner Menüpunkt "Contacto" zählt nicht)
STRONG_CTA = re.compile(
    r"pide|pedir|solicita|reserva|presupuesto|llamanos|llama ya|llama ahora|escribenos|contacta con|"
    r"contacta ahora|contactar ahora|consulta gratis|primera visita|valoracion gratuita|agenda tu|"
    r"cita previa|book now|hablamos|te llamamos|quiero informacion"
)
CTA_TEXT = re.compile(r"cita|contact|reserv|presupuesto|llam|consulta|agenda|book")
MENU_TEXT = re.compile(r"(?<![a-z])(carta|cartas|menu|menus|menu del dia|our menu|food menu|la carta|nuestra carta|"
                       r"tapas|platos|degustacion|brunch|carta de vinos)(?![a-z])")
BUTTON_CLASS = re.compile(r"btn|button|cta|boton", re.I)
WHATSAPP = re.compile(r"wa\.me/|api\.whatsapp\.com|web\.whatsapp\.com|whatsapp://|joinchat|wa-chat|whatsapp-button|click-to-chat")
MAP = re.compile(r"google\.[a-z.]+/maps|maps\.google\.|maps\.googleapis\.com|openstreetmap\.org|api\.mapbox\.com|leaflet")
LOCAL_BUSINESS_TYPES = {
    "localbusiness", "dentist", "medicalbusiness", "medicalclinic", "physician", "legalservice",
    "attorney", "realestateagent", "restaurant", "foodestablishment", "hotel", "lodgingbusiness",
    "autorepair", "automotivebusiness", "homeandconstructionbusiness", "generalcontractor",
    "accountingservice", "professionalservice", "educationalorganization", "healthandbeautybusiness",
    "beautysalon", "dayspa", "physiotherapy", "organization", "store", "healthclub",
}
TRACKING_COOKIES = re.compile(r"^(_ga|_gid|_gat|_gcl_|_fbp|_fbc|_hj|_clck|_clsk|_uet|__utm|ide$|_tt_|_pin_|_scid|muid$)", re.I)
GENERIC_TITLES = {"inicio", "home", "index", "pagina principal", "bienvenido", "bienvenidos", "untitled", "mi sitio", "my site", "just another wordpress site"}
LANG_SWITCH = re.compile(r"(?<![a-z])(english|deutsch|francais|italiano|nederlands|русский|english version)(?![a-z])")
LANG_PATH = re.compile(r"/(en|de|fr|it|nl|ru)(/|$|-[a-z]{2}/)|[?&](lang|language)=(en|de|fr)")
TRANSLATE_TOOLS = re.compile(r"gtranslate|weglot|translatepress|wpml|polylang|google_translate_element|conveythis")


def _year_hits(text: str) -> list[int]:
    years = []
    for m in re.finditer(r"(?:©|&copy;|\(c\)|copyright)\s*(?:[^\d]{0,30}?)((?:19|20)\d{2})(?:\s*[-–/]\s*((?:19|20)\d{2}))?", text, re.I):
        years.extend(int(y) for y in m.groups() if y)
    return years


# ----------------------------------------------------------------------------
# Sicherheit & Vertrauen
# ----------------------------------------------------------------------------
def check_https(snap: dict, site: ParsedSite, ctx: CheckContext) -> list[Hit]:
    h = snap.get("https") or {}
    if h.get("ssl_valid") is False:
        return [("ssl_invalid", h.get("ssl_error") or "")]
    if h.get("final_is_https") is False:
        return [("no_https", snap.get("final_url", ""))]
    return []


def check_copyright(snap: dict, site: ParsedSite, ctx: CheckContext) -> list[Hit]:
    footer = site.home.find("footer")
    text = footer.get_text(" ", strip=True) if footer else site.text_home[-3000:]
    years = _year_hits(text) or _year_hits(site.text_home)
    if not years:
        return []
    plausible = [y for y in years if y <= ctx.current_year + 1]
    if not plausible:
        return []
    newest = max(plausible)
    if newest <= ctx.current_year - int(ctx.thresholds["copyright_outdated_years"]):
        return [("outdated_copyright", str(newest))]
    return []


FREE_HOSTS = ("wixsite.com", "wordpress.com", "blogspot.com", "blogspot.es", "webnode.es", "webnode.com",
              "jimdosite.com", "jimdofree.com", "site123.me", "weebly.com", "godaddysites.com", "mozello.com",
              "strikingly.com", "wix.com", "negocio.site", "ueniweb.com", "webador.es", "squarespace.com")


SPAM = re.compile(r"\b(viagra|cialis|tadalafil|sildenafil|levitra|casino online|apuestas online|replica watches|"
                  r"payday loan|pr[eé]stamos? r[aá]pidos? sin|comprar seguidores|porn|xxx|escort)\b")


def check_seo_spam(snap: dict, site: ParsedSite, ctx: CheckContext) -> list[Hit]:
    hits = sorted({m.group(1) for l in site.home_links for m in [SPAM.search(l.text + " " + l.href.lower())] if m})
    return [("seo_spam", ", ".join(hits[:3]))] if hits else []


def check_free_subdomain(snap: dict, site: ParsedSite, ctx: CheckContext) -> list[Hit]:
    host = (site.domain or "").split(":")[0]
    for h in FREE_HOSTS:
        if host == h or host.endswith("." + h):
            return [("free_subdomain", host)]
    return []


def check_broken_links(snap: dict, site: ParsedSite, ctx: CheckContext) -> list[Hit]:
    bl = snap.get("broken_links") or {}
    broken = bl.get("broken") or []
    if broken:
        return [("broken_links", f"{len(broken)} de {bl.get('checked', '?')} revisados")]
    return []


# ----------------------------------------------------------------------------
# Mobil & Performance
# ----------------------------------------------------------------------------
def check_mobile(snap: dict, site: ParsedSite, ctx: CheckContext) -> list[Hit]:
    hits: list[Hit] = []
    vp = site.home.find("meta", attrs={"name": re.compile("^viewport$", re.I)})
    content = (vp.get("content") or "").lower().replace(" ", "") if vp else ""
    if not vp or not ("width=device-width" in content or "initial-scale=1" in content):
        hits.append(("no_viewport", ""))
    m = snap.get("mobile") or {}
    if m and not hits and m.get("scrollWidth", 0) > m.get("innerWidth", 0) + 10:
        hits.append(("horizontal_scroll", f"{m['scrollWidth']}px > {m['innerWidth']}px"))
    return hits


def check_psi(snap: dict, site: ParsedSite, ctx: CheckContext) -> list[Hit]:
    t = ctx.thresholds
    psi = snap.get("psi") or {}
    mob, desk = psi.get("mobile") or {}, psi.get("desktop") or {}
    hits: list[Hit] = []
    perf = mob.get("performance")
    if perf is not None:
        if perf < t["psi_mobile_slow"]:
            hits.append(("psi_mobile_slow", f"{perf}/100"))
        elif perf < t["psi_mobile_mediocre"]:
            hits.append(("psi_mobile_mediocre", f"{perf}/100"))
    if desk.get("performance") is not None and desk["performance"] < t["psi_desktop_slow"]:
        hits.append(("psi_desktop_slow", f"{desk['performance']}/100"))
    seo = mob.get("seo") if mob.get("seo") is not None else desk.get("seo")
    if seo is not None and seo < t["psi_seo_low"]:
        hits.append(("psi_seo_low", str(seo)))
    acc = mob.get("accessibility") if mob.get("accessibility") is not None else desk.get("accessibility")
    if acc is not None and acc < t["psi_accessibility_low"]:
        hits.append(("psi_accessibility_low", str(acc)))
    return hits


def check_weight(snap: dict, site: ParsedSite, ctx: CheckContext) -> list[Hit]:
    res = snap.get("resources") or []
    if not res:
        return []
    hits: list[Hit] = []
    total = sum(r.get("size") or 0 for r in res)
    if total > ctx.thresholds["page_weight_mb"] * 1024 * 1024:
        hits.append(("heavy_page", f"{total / 1024 / 1024:.1f} MB"))
    limit = ctx.thresholds["image_kb"] * 1024
    heavy = [r for r in res if r.get("type") == "image" and (r.get("size") or 0) > limit]
    if len(heavy) >= ctx.thresholds["heavy_images_min_count"]:
        biggest = max(r["size"] for r in heavy) / 1024
        hits.append(("unoptimized_images", f"{len(heavy)} imágenes de más de {ctx.thresholds['image_kb']} KB, la mayor {biggest:.0f} KB"))
    return hits


# ----------------------------------------------------------------------------
# Veraltete Technik
# ----------------------------------------------------------------------------
def _version_tuple(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def check_tech(snap: dict, site: ParsedSite, ctx: CheckContext) -> list[Hit]:
    hits: list[Hit] = []
    t = ctx.thresholds
    # jQuery
    versions = []
    for src in site.script_srcs:
        m = re.search(r"jquery[.-]?(\d+\.\d+(?:\.\d+)?)(?:\.min|\.slim)?\.js", src, re.I) or \
            re.search(r"/jquery/(\d+\.\d+(?:\.\d+)?)/", src, re.I) or \
            re.search(r"jquery(?:\.min)?\.js\?ver=(\d+\.\d+(?:\.\d+)?)", src, re.I)
        if m:
            versions.append(m.group(1))
    m = re.search(r"jquery\s+v?(\d+\.\d+\.\d+)", site.inline_scripts, re.I)
    if m:
        versions.append(m.group(1))
    if versions:
        oldest = min(versions, key=_version_tuple)
        if _version_tuple(oldest)[0] < int(t["jquery_min_major"]):
            hits.append(("old_jquery", f"jQuery {oldest}"))
    # Flash
    html = site.html_all_lower
    if ".swf" in html or "application/x-shockwave-flash" in html:
        hits.append(("flash", ""))
    # Tabellenlayout: verschachtelte Tabellen oder Tabelle umschließt den Großteil des Inhalts
    tables = site.home.find_all("table")
    if tables:
        nested = any(tbl.find("table") for tbl in tables)
        body_len = len(site.text_home) or 1
        biggest = max(len(tbl.get_text(" ", strip=True)) for tbl in tables)
        if nested or (biggest / body_len > 0.6 and body_len > 300):
            hits.append(("table_layout", ""))
    # CMS-Version im Generator-Tag
    gen = site.home.find("meta", attrs={"name": re.compile("^generator$", re.I)})
    gen_text = (gen.get("content") or "") if gen else ""
    for cms, min_v in (t.get("cms_min_versions") or {}).items():
        m = re.search(rf"{cms}!?\s*(\d+(?:\.\d+)?)", gen_text, re.I)
        if m and float(m.group(1)) < float(min_v):
            hits.append(("old_cms", f"{gen_text.strip()[:40]}"))
            break
    return hits


# ----------------------------------------------------------------------------
# Conversion
# ----------------------------------------------------------------------------
def has_booking(site: ParsedSite) -> bool:
    srcs = " ".join(site.all_srcs()).lower()
    if any(h in srcs for h in BOOKING_HOSTS):
        return True
    return any(BOOKING_TEXT.search(l.text) for l in site.links) or bool(
        site.home.find("input", attrs={"type": re.compile("^(date|datetime-local)$")}))


def check_conversion(snap: dict, site: ParsedSite, ctx: CheckContext) -> list[Hit]:
    hits: list[Hit] = []
    if not any(l.raw_href.lower().startswith("tel:") for l in site.links):
        hits.append(("no_click_to_call", ""))
    srcs = " ".join(site.all_srcs()).lower()
    if not (WHATSAPP.search(srcs) or WHATSAPP.search(site.html_all_lower)):
        hits.append(("no_whatsapp", ""))
    if ctx.industry.get("booking_relevant") and not has_booking(site):
        hits.append(("no_booking", ""))
    # CTA: Button oder Link mit Handlungsaufforderung auf der Startseite
    def is_cta(el) -> bool:
        text = norm(el.get_text(" ", strip=True))
        if not text or (el.get("href") or "").lower().startswith("mailto:"):
            return False
        if STRONG_CTA.search(text):
            return True
        classes = " ".join(el.get("class") or [])
        return bool(CTA_TEXT.search(text) and (el.name == "button" or BUTTON_CLASS.search(classes)))

    ctas = [el for el in site.home.find_all(["a", "button"]) if is_cta(el)]
    if not ctas:
        hits.append(("no_clear_cta", ""))
    # Kontaktformular (Startseite oder Kontaktseite), Suchformulare ausgenommen
    forms_ok = False
    for p in site.pages:
        for f in p.find_all("form"):
            if f.find("textarea") or f.find("input", attrs={"type": re.compile("^(email|tel)$", re.I)}):
                forms_ok = True
                break
        if forms_ok:
            break
    if not forms_ok and "wpcf7" not in site.html_all_lower and "hs-form" not in site.html_all_lower:
        hits.append(("no_contact_form", ""))
    if not MAP.search(" ".join(site.iframe_srcs + site.script_srcs).lower()) and not MAP.search(site.html_all_lower):
        hits.append(("no_map", ""))
    return hits


def check_menu(snap: dict, site: ParsedSite, ctx: CheckContext) -> list[Hit]:
    """Gastronomie: Speisekarte fehlt oder ist nur als PDF/Bild verlinkt."""
    if not ctx.industry.get("menu_relevant"):
        return []
    def is_menu(l) -> bool:
        raw = l.raw_href.strip().lower()
        if raw in ("", "#") or raw.startswith(("javascript:", "tel:", "mailto:")):  # z. B. Hamburger-Button "Menú"
            return False
        return bool(MENU_TEXT.search(norm(l.text)) or MENU_TEXT.search(norm(re.sub(r"[-_/.#]", " ", raw))))

    menu_links = [l for l in site.links if is_menu(l)]
    pdf_links = [l for l in menu_links if re.search(r"\.(pdf|jpe?g|png)(\?|$)", l.raw_href.lower())]
    html_links = [l for l in menu_links if l not in pdf_links]
    # Karte direkt auf der Startseite (mehrere Preise in Euro)
    prices_on_home = len(re.findall(r"\d{1,3}(?:[.,]\d{2})?\s?€|€\s?\d{1,3}", site.home.get_text(" ", strip=True)))
    if html_links or prices_on_home >= 6:
        return []
    if pdf_links:
        return [("menu_pdf_only", pdf_links[0].raw_href[:120])]
    return [("no_menu", "")]


# ----------------------------------------------------------------------------
# SEO
# ----------------------------------------------------------------------------
def _jsonld_types(site: ParsedSite) -> set[str]:
    types: set[str] = set()

    def walk(node):
        if isinstance(node, dict):
            t = node.get("@type")
            for x in (t if isinstance(t, list) else [t]):
                if isinstance(x, str):
                    types.add(x.lower())
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    for p in site.pages[:1]:
        for s in p.find_all("script", attrs={"type": re.compile("ld\\+json", re.I)}):
            try:
                walk(json.loads(s.get_text() or "{}"))
            except ValueError:
                continue
        for el in p.find_all(attrs={"itemtype": True}):
            types.add(el["itemtype"].rstrip("/").split("/")[-1].lower())
    return types


def check_seo(snap: dict, site: ParsedSite, ctx: CheckContext) -> list[Hit]:
    hits: list[Hit] = []
    title = (site.home.title.get_text(strip=True) if site.home.title else "").strip()
    if len(title) < 10 or norm(title) in GENERIC_TITLES:
        hits.append(("missing_title", f"«{title}»" if title else "sin título"))
    md = site.home.find("meta", attrs={"name": re.compile("^description$", re.I)})
    if not md or len((md.get("content") or "").strip()) < 30:
        hits.append(("missing_meta_description", ""))
    h1 = [h for h in site.home.find_all("h1") if h.get_text(strip=True)]
    if not h1:
        hits.append(("missing_h1", ""))
    types = _jsonld_types(site)
    if not any(t in LOCAL_BUSINESS_TYPES or t.endswith("business") for t in types):
        hits.append(("no_schema_localbusiness", ""))
    return hits


# ----------------------------------------------------------------------------
# Rechtliches (LSSI / RGPD)
# ----------------------------------------------------------------------------
def check_legal(snap: dict, site: ParsedSite, ctx: CheckContext) -> list[Hit]:
    hits: list[Hit] = []
    legal = snap.get("legal") or {}

    def present(kind: str) -> bool:
        e = legal.get(kind)
        return bool(e and e.get("ok"))

    pages = [e for e in legal.values() if e and e.get("ok")]

    def covered(flag: str) -> bool:  # Inhalt steht auf einer anderen (kombinierten) Rechtsseite
        return any(e.get(flag) for e in pages)

    if not (present("aviso") or covered("mentions_aviso")):
        hits.append(("no_aviso_legal", ""))
    elif not any(e.get("has_tax_id") for e in pages) and not any(e.get("status") == "robots" for e in pages) \
            and any(e.get("has_tax_id") is False for e in pages):
        hits.append(("aviso_legal_incomplete", ""))
    if not (present("privacy") or covered("mentions_privacy")):
        hits.append(("no_privacy_policy", ""))
    privacy_covers_cookies = bool(legal.get("privacy") and legal["privacy"].get("mentions_cookies"))
    if not present("cookies") and not privacy_covers_cookies and not covered("mentions_cookie_policy"):
        hits.append(("no_cookie_policy", ""))
    banner = snap.get("banner") or {}
    if not banner.get("visible") and not banner.get("vendors"):
        hits.append(("no_cookie_banner", ""))
    tracking = sorted({c["name"] for c in (snap.get("cookies") or []) if TRACKING_COOKIES.search(c["name"])})
    if tracking:
        hits.append(("cookies_before_consent", ", ".join(tracking[:4])))
    return hits


# ----------------------------------------------------------------------------
# Mehrsprachigkeit
# ----------------------------------------------------------------------------
def is_multilingual(site: ParsedSite) -> bool:
    if site.home.find("link", attrs={"hreflang": True, "rel": "alternate"}):
        langs = {l.get("hreflang", "").lower()[:2] for l in site.home.find_all("link", attrs={"hreflang": True})}
        if langs - {"es", "x-", "ca", "va", "eu", "gl", ""}:
            return True
    if TRANSLATE_TOOLS.search(site.html_all_lower):
        return True
    for l in site.home_links:
        if LANG_SWITCH.search(l.text) or (site.is_internal(l.href) and LANG_PATH.search(l.href.lower())):
            return True
        if l.text in ("en", "de", "fr", "eng"):
            return True
    return False


def check_i18n(snap: dict, site: ParsedSite, ctx: CheckContext) -> list[Hit]:
    if ctx.city and ctx.city.get("tourist") and not is_multilingual(site):
        return [("spanish_only_tourist", "")]
    return []


ALL_CHECKS: list[Callable[[dict, ParsedSite, CheckContext], list[Hit]]] = [
    check_https, check_seo_spam, check_free_subdomain, check_mobile, check_psi, check_weight, check_tech, check_copyright,
    check_broken_links, check_conversion, check_menu, check_seo, check_legal, check_i18n,
]


def run_checks(snap: dict, site: ParsedSite, ctx: CheckContext,
               checks: Iterable[Callable] = ALL_CHECKS) -> list[Hit]:
    hits: list[Hit] = []
    for check in checks:
        hits.extend(check(snap, site, ctx))
    # Duplikate (gleiche ID) entfernen, erste Evidenz behalten
    seen, out = set(), []
    for fid, ev in hits:
        if fid not in seen:
            seen.add(fid)
            out.append((fid, ev))
    return out
