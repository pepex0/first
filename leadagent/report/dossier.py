"""Lead-Dossier: was die Website hat / was fehlt, altes vs. neues Design-System, Verkaufsargumente,
Gerüst der neuen Website und Upsell-Plan für Monat 2–3."""

from __future__ import annotations

import asyncio
import colorsys
import json
import logging
from pathlib import Path

from leadagent.config import AppConfig, Settings
from leadagent.design.extract import extract_design, hex_to_rgb
from leadagent.report.build_prompt import build_prompt, slug
from leadagent.scoring.pipeline import load_snapshot
from leadagent.scoring.weakness import build_findings, top_findings
from leadagent.util import norm

log = logging.getLogger(__name__)

# Merkmal (deutsch) -> Mängel-IDs, deren Vorhandensein "fehlt" bedeutet
FEATURES: list[tuple[str, list[str], str | None]] = [
    ("HTTPS / Sicherheitszertifikat", ["no_https", "ssl_invalid"], None),
    ("Eigene Domain", ["free_subdomain"], None),
    ("Mobil-optimiert", ["no_viewport", "horizontal_scroll"], None),
    ("Schnell auf dem Handy", ["psi_mobile_slow", "psi_mobile_mediocre"], "psi"),
    ("Klick-zum-Anrufen", ["no_click_to_call"], None),
    ("WhatsApp-Button", ["no_whatsapp"], None),
    ("Online-Termin / Reservierung", ["no_booking"], "booking"),
    ("Klarer Call-to-Action", ["no_clear_cta"], None),
    ("Kontaktformular", ["no_contact_form"], None),
    ("Karte / Anfahrt", ["no_map"], None),
    ("SEO-Grundlagen (Titel, Beschreibung, H1)", ["missing_title", "missing_meta_description", "missing_h1", "psi_seo_low"], None),
    ("Unternehmensdaten für Google (Schema)", ["no_schema_localbusiness"], None),
    ("Aviso Legal (LSSI)", ["no_aviso_legal", "aviso_legal_incomplete"], None),
    ("Datenschutzerklärung", ["no_privacy_policy"], None),
    ("Cookie-Richtlinie", ["no_cookie_policy"], None),
    ("Cookie-Banner RGPD-konform", ["no_cookie_banner", "cookies_before_consent"], None),
    ("Mehrsprachig", ["spanish_only_tourist"], "tourist"),
    ("Technisch aktuell & gepflegt", ["outdated_copyright", "old_cms", "old_jquery", "flash", "table_layout", "broken_links"], None),
    ("Sauber (kein Spam / Hack)", ["seo_spam"], None),
]
GENERIC_NAV = {"inicio", "home", "contacto", "contact", "blog", "noticias", "nosotros", "quienes somos", "sobre nosotros",
               "aviso legal", "privacidad", "cookies", "politica de privacidad", "politica de cookies", "en", "es", "de",
               "fr", "english", "espanol", "castellano", "valencia", "valenciano", "menu", "cerrar", "pide cita",
               "cita previa", "reservar", "reserva", "llamar", "whatsapp", "facebook", "instagram", "linkedin",
               "equipo", "el equipo", "nuestro equipo", "clinica", "la clinica", "tienda", "faq", "preguntas frecuentes"}


# --- Farbe ------------------------------------------------------------------
def _lum(h: str) -> float:
    def ch(c: float) -> float:
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = hex_to_rgb(h)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return round((la + 0.05) / (lb + 0.05), 2)


def _hls_hex(h: float, l: float, s: float) -> str:
    r, g, b = colorsys.hls_to_rgb(h, max(0, min(1, l)), max(0, min(1, s)))
    return "#{:02x}{:02x}{:02x}".format(round(r * 255), round(g * 255), round(b * 255))


def accessible_primary(hex_color: str, min_ratio: float = 4.5) -> str:
    """Markenfarbe so weit abdunkeln, bis weißer Text darauf WCAG AA erreicht."""
    r, g, b = (x / 255 for x in hex_to_rgb(hex_color))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    cur = hex_color
    while contrast(cur, "#ffffff") < min_ratio and l > 0.05:
        l -= 0.02
        cur = _hls_hex(h, l, s)
    return cur


OLD_TYPES = {
    "retro": ("Retro (vor 2012)", "Flash oder Tabellenlayout – technisch aus einer anderen Zeit"),
    "desktop_only": ("Nur Desktop (ca. 2010–2016)", "nicht für Handys gebaut, wird dort winzig angezeigt"),
    "builder": ("Baukasten-Website", "Wix, Duda, Jimdo & Co. oder Gratis-Adresse – wenig individuell, schwer erweiterbar"),
    "wp_template": ("WordPress-Theme von der Stange", "Standard-Theme mit Page-Builder, wirkt austauschbar und ist oft langsam"),
    "heavy_modern": ("Modern, aber schwer", "zeitgemäßes Aussehen, aber langsam und mit Lücken bei Kontakt und Recht"),
    "custom": ("Individuell, gealtert", "eigene Website, aber erkennbar in die Jahre gekommen"),
    "none": ("Keine Website", "nur Telefon, Social Media oder Verzeichniseintrag"),
}


def classify_old_design(kind: str, findings: list[dict], old: dict | None) -> tuple[str, str]:
    ids = {f["id"] for f in findings}
    builder = " ".join((old or {}).get("builder") or []).lower()
    if kind != "own":
        key = "none"
    elif ids & {"flash", "table_layout"}:
        key = "retro"
    elif "no_viewport" in ids:
        key = "desktop_only"
    elif "free_subdomain" in ids or any(b in builder for b in ("wix", "duda", "jimdo", "webnode", "squarespace", "hostinger")):
        key = "builder"
    elif "wordpress" in builder and any(b in builder for b in ("elementor", "divi", "astra", "wpbakery", "avada", "oxygen")):
        key = "wp_template"
    elif ids & {"psi_mobile_slow", "heavy_page", "unoptimized_images"}:
        key = "heavy_modern"
    else:
        key = "custom"
    return OLD_TYPES[key]


def choose_design_type(cfg: AppConfig, industry_key: str, biz: dict) -> dict | None:
    dt = cfg.design_types or {}
    types = dt.get("types") or {}
    premium = (biz.get("can_pay") or 0) >= dt.get("premium_min", 101) or (biz.get("locations_count") or 1) >= 2
    fitting = [dict(key=k, **v) for k, v in types.items() if industry_key in v.get("for", [])]
    if not fitting:
        return None
    pick = [t for t in fitting if bool(t.get("premium")) == premium] or fitting
    return pick[0]


def new_design_system(old: dict | None, ds: dict, industry_label: str, dtype: dict | None = None) -> dict:
    if dtype:  # Design-Typ überschreibt Stil, Schriften, Akzent und Radius der Branchen-Vorgabe
        ds = {**ds, "style": dtype["style"], "fonts": dtype["fonts"], "accent": dtype["accent"], "radius": dtype["radius"]}
    brand_src = (old or {}).get("brand")
    kept = bool(brand_src)
    base = brand_src or ds["default_primary"]
    r0, g0, b0 = (x / 255 for x in hex_to_rgb(base))
    h, l0, s = colorsys.rgb_to_hls(r0, g0, b0)
    ink = _hls_hex(h, 0.13, min(s, 0.25))
    # Helle Markenfarben (Gelb, Gold, Beige) behalten und dunkle Schrift darauf setzen,
    # statt sie bis zur Unkenntlichkeit abzudunkeln.
    if l0 > 0.45 and contrast(base, "#ffffff") < 4.5 and contrast(base, ink) >= 4.5:
        primary, on_primary = base, ink
    else:
        primary, on_primary = accessible_primary(base), "#ffffff"
    tokens = {
        "primary": primary,
        "on-primary": on_primary,
        "primary-soft": _hls_hex(h, 0.94, min(s, 0.45)),
        "ink": ink,
        "muted": _hls_hex(h, 0.42, min(s, 0.12)),
        "surface": _hls_hex(h, 0.985, min(s, 0.3)),
        "accent": accessible_primary(ds["accent"], 3.0),
    }
    return {
        "style": ds["style"],
        "fonts": {"headings": ds["fonts"][0], "body": ds["fonts"][1]},
        "radius": ds["radius"],
        "tokens": tokens,
        "brand_source": brand_src,
        "brand_kept": kept,
        "contrast_on_primary": contrast(primary, on_primary),
        "rationale": (
            (f"Markenfarbe {brand_src} bleibt unverändert (Wiedererkennung), mit dunkler Schrift darauf "
             f"(Kontrast {contrast(primary, on_primary)}:1)." if primary == brand_src else
             f"Markenfarbe {brand_src} bleibt (Wiedererkennung), angepasst auf {primary} für lesbaren weißen Text "
             f"(Kontrast {contrast(primary, on_primary)}:1).")
            if kept else f"Keine klare Markenfarbe auf der alten Website – Branchenfarbe für {industry_label}."),
        "components": ds["components"],
    }


# --- Inhalte ------------------------------------------------------------------
def features(findings: list[dict], industry: dict, city: dict | None, has_psi: bool) -> tuple[list[str], list[dict]]:
    ids = {f["id"]: f for f in findings}
    has, missing = [], []
    for label, neg, cond in FEATURES:
        if cond == "psi" and not has_psi:
            continue
        if cond == "booking" and not industry.get("booking_relevant"):
            continue
        if cond == "tourist" and not (city and city.get("tourist")):
            continue
        hit = [ids[i] for i in neg if i in ids]
        if hit:
            missing.append({"label": label, "detail": "; ".join(f["title_es"] for f in hit)})
        else:
            has.append(label)
    return has, missing


NAV_NOISE = ("saltar al contenido", "skip to", "opens in new window", "facebook", "instagram", "twitter",
             "linkedin", "youtube", "tiktok", "whatsapp", "buscar", "search", "mas informacion", "leer mas",
             "saber mas", "ver mas", "consulta aqui", "envianos", "enviar", "llamar", "llamanos", "pide cita",
             "reserva", "porfolio", "portfolio", "empleo", "trabaja con", "nuestros valores", "nuestra clinica",
             "especialidades", "profesionales", "servicios", "tratamientos", "quiero vender", "comparo", "login",
             "acceso", "carrito", "mi cuenta", "seguros", "precios", "tarifas", "galeria", "opiniones",
             "horario", "contactar", "estamos aqui", "cita online", "equipo", "asi somos", "especialistas en",
             "cercana", "bienestar", "nuestros inmuebles")


def services_from_site(old: dict | None, name: str = "", limit: int = 8) -> list[str]:
    """Konkrete Leistungen aus Menü/Überschriften der alten Website (Navigationsreste herausgefiltert)."""
    out: list[str] = []
    name_n = norm(name)
    for t in (old or {}).get("nav", []) + [h for h in (old or {}).get("headings", []) if len(h.split()) <= 4]:
        n = norm(t).strip(" ·|>-")
        if (not n or n in GENERIC_NAV or len(n) < 4 or len(n) > 40 or any(ch.isdigit() for ch in n[:3])
                or "?" in t or "¿" in t or any(x in n for x in NAV_NOISE)
                or (name_n and (n in name_n or name_n in n))):
            continue
        label = t.title() if t.isupper() else t
        if label.lower() not in (o.lower() for o in out):
            out.append(label)
        if len(out) >= limit:
            break
    return out


def skeleton(ds: dict, biz: dict, upsell_tags: list[str], old: dict | None) -> dict:
    city = biz.get("city") or biz.get("stadt") or ""
    home = [s.replace("%CIUDAD%", city) for s in ds["home"]]
    pages = list(ds["pages"])
    lang = ds.get("lang", "es")
    if "multilingual" in upsell_tags:
        pages.append("Versión EN (y DE/FR según clientela)" if lang == "es" else "Spanish version (Versión en español)")
    return {"pages": pages, "home": home, "services_found": services_from_site(old, biz.get("name") or ""),
            "lang": lang, "mobile_bar": ds.get("mobile_bar") or ["Llamar", "WhatsApp"]}


def pitch_points(biz: dict, findings: list[dict], extras: dict) -> list[dict]:
    points = []
    for f in top_findings(findings, 4):
        points.append({"problem": f["title_es"], "why": f["cost_es"], "fix": f.get("fix_es", "")})
    return points


def upsell_plan(tags: list[str], cfg: AppConfig, finding_ids: set[str] | None = None,
                site_signals: dict | None = None, city: dict | None = None) -> dict:
    """Ab Start (durch konkrete Mängel/Signale begründet), dann Monat 2 und Monat 3."""
    finding_ids = finding_ids or set()
    offers = [dict(key=t, **cfg.upsells[t]) for t in tags if t in cfg.upsells]
    offers.sort(key=lambda o: o["priority"])
    start = []
    for o in offers:
        hit = set(o.get("start_when") or []) & finding_ids or ({"start_always"} if o.get("start_always") else set())
        if o.get("start_tier_max") and not (city and city.get("tier", 9) <= o["start_tier_max"]):
            hit = set()
        sig = o.get("start_when_signal")
        if sig and sig in ((site_signals or {}).get("ads") or []):
            hit = {sig}
        if hit:
            start.append({**o, "why": o.get("start_why", "")})
    start = start[:2]
    rest = [o for o in offers if o["key"] not in {s["key"] for s in start}]
    m2 = [o for o in rest if o["month"] <= 2][:2]
    rest = [o for o in rest if o not in m2]
    m3 = rest[:2]
    return {"start": start, "month2": m2, "month3": m3, "later": rest[2:]}


SIN_WEB_PITCH = [
    {"problem": "Sin web propia, sus clientes no le encuentran en Google",
     "why": "Hoy la mayoría compara en Google antes de llamar; quien no aparece, no entra en la lista.",
     "fix": "Web profesional con su dominio propio, optimizada para búsquedas en su zona."},
    {"problem": "Un perfil en redes o en un directorio no es suyo",
     "why": "Las plataformas cambian sus reglas y ponen a la competencia al lado de su ficha.",
     "fix": "Una web propia donde usted controla la información, los precios y las fotos."},
    {"problem": "Sin forma de pedir cita o presupuesto fuera de horario",
     "why": "Las consultas de noche y fin de semana se van a quien sí permite contactar online.",
     "fix": "Botón de llamada, WhatsApp y formulario de contacto desde el primer día."},
]
SIN_WEB_PITCH_EN = [
    {"problem": "No website of their own – guests searching Google for dinner nearby can't find them",
     "why": "People compare restaurants on Google and Maps before they book; whoever isn't there isn't on the shortlist.",
     "fix": "A fast, professional website on their own domain, built for local search (cuisine + neighborhood)."},
    {"problem": "Reservations only by phone, and nobody picks up during the dinner rush",
     "why": "Late-night and weekend bookings go to the place that lets you book online in two taps.",
     "fix": "«Reserve a Table» on every page (Resev.it) plus an AI phone host that answers and books 24/7."},
    {"problem": "Instagram or a directory listing isn't theirs",
     "why": "Platforms change the rules, charge per cover or per order and show competitors right next to them.",
     "fix": "Their own menu, photos and takeout ordering – no commission to OpenTable, Resy or delivery apps."},
]
KIND_LABEL = {"none": "keine Website", "social": "nur Social-Media-Profil", "directory": "nur Verzeichniseintrag",
              "broken": "Website lädt nicht"}


def build_dossier_entry(biz: dict, cfg: AppConfig, old: dict | None) -> dict:
    snap = load_snapshot(biz.get("snapshot_path")) or {}
    industry = cfg.industry(biz.get("branche"), biz.get("primary_type"), biz.get("types"))
    city = cfg.city(biz.get("stadt")) or cfg.city(biz.get("city"))
    findings = biz.get("findings") or []
    if findings and "fix_es" not in findings[0]:  # ältere Bewertungen: Texte neu aus dem Katalog
        findings = build_findings([(f["id"], f.get("evidence", "")) for f in findings], cfg.findings)
    has_psi = bool((snap.get("psi") or {}).get("mobile"))
    kind = biz.get("website_kind") or "none"
    if kind == "own":
        has, missing = features(findings, industry, city, has_psi)
    else:
        has = ["Telefon öffentlich gelistet"] if biz.get("contact_phones") else []
        if biz.get("opening_hours"):
            has.append("Öffnungszeiten öffentlich gelistet")
        missing = [{"label": "Eigene Website", "detail": KIND_LABEL.get(kind, kind)},
                   {"label": "Online-Kontakt / Termin", "detail": "nur telefonisch oder persönlich erreichbar"},
                   {"label": "Sichtbarkeit bei Google", "detail": "keine eigene Seite, die in der Suche erscheinen kann"}]
    site = (biz.get("can_pay_signals") or {}).get("site") or {}
    if site.get("ads"):
        has.append("Werbe-Tracking aktiv (" + ", ".join(site["ads"]) + ") – investiert bereits in Marketing")
    if site.get("booking_tools"):
        has.append("Buchungstool: " + ", ".join(site["booking_tools"]))
    if biz.get("social_links"):
        has.append("Social Media: " + ", ".join(sorted(biz["social_links"])))
    ds = cfg.design_systems.get(industry["key"]) or cfg.design_systems["default"]
    dtype = choose_design_type(cfg, industry["key"], biz)
    old_type = classify_old_design(kind, findings, old)
    psi = (snap.get("psi") or {}).get("mobile") or {}
    return {
        "id": biz["id"], "name": biz["name"], "segment": biz["segment"], "industry": industry["label"],
        "city": biz.get("city") or biz.get("stadt"), "address": biz.get("address"),
        "website": biz.get("website"), "domain": biz.get("domain") or KIND_LABEL.get(biz.get("website_kind") or "none"),
        "phones": biz.get("contact_phones") or [], "emails": biz.get("contact_emails") or [],
        "whatsapp": biz.get("contact_whatsapp"), "social": biz.get("social_links") or {},
        "can_pay": biz.get("can_pay"), "weakness": biz.get("weakness"), "opportunity": biz.get("opportunity"),
        "psi_mobile": psi.get("performance"), "lcp_ms": psi.get("lcp_ms"),
        "has": has, "missing": missing,
        "old_design": old, "new_design": new_design_system(old, ds, industry["label"], dtype),
        "old_type": {"name": old_type[0], "why": old_type[1]},
        "design_type": dtype,
        "pitch": pitch_points(biz, findings, site) if kind == "own" else
                 (SIN_WEB_PITCH_EN if ds.get("lang") == "en" else SIN_WEB_PITCH),
        "hook_es": biz.get("hook_es"), "website_kind": kind,
        "skeleton": skeleton(ds, biz, biz.get("upsell_tags") or [], old),
        "upsell": upsell_plan(biz.get("upsell_tags") or [], cfg, {f["id"] for f in findings}, site, city),
        "industry_key": industry["key"], "rating": biz.get("rating"), "review_count": biz.get("review_count"),
        "booking_tools": site.get("booking_tools") or [], "opening_hours": biz.get("opening_hours"),
        "screenshot_desktop": biz.get("screenshot_desktop"), "screenshot_mobile": biz.get("screenshot_mobile"),
    }


async def collect_old_designs(rows: list[dict], settings: Settings) -> dict[int, dict | None]:
    from playwright.async_api import async_playwright

    from leadagent.net.http import Fetcher, RobotsUnavailable

    fetcher = Fetcher(settings.user_agent, settings.request_interval_seconds, settings.request_timeout_seconds)
    out: dict[int, dict | None] = {}
    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(executable_path=settings.chromium_executable_path or None)
            sem = asyncio.Semaphore(3)

            async def one(b: dict):
                async with sem:
                    url = (load_snapshot(b.get("snapshot_path")) or {}).get("final_url") or b["website"]
                    try:
                        out[b["id"]] = await extract_design(browser, url, settings.user_agent,
                                                            fetcher.limiter, fetcher.robots)
                    except RobotsUnavailable:
                        out[b["id"]] = None
                    log.info("Design ausgelesen: %s", b["name"])

            await asyncio.gather(*(one(b) for b in rows))
            await browser.close()
    finally:
        await fetcher.aclose()
    return out


def write_build_prompts(entries: list[dict], out_dir: Path) -> list[Path]:
    """Ein Bau-Prompt pro Lead als Markdown (zum Einfügen in Base44, Lovable, v0 …)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for e in entries:
        if not e.get("build_prompt"):
            continue
        p = out_dir / f"{e['id']}-{slug(e['name'])}.md"
        p.write_text(e["build_prompt"], encoding="utf-8")
        paths.append(p)
    return paths


def write_dossier_json(entries: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    slim = [{k: v for k, v in e.items() if not k.startswith("screenshot") and k != "shot"} for e in entries]
    path.write_text(json.dumps(slim, ensure_ascii=False, indent=1), encoding="utf-8")


CTA = {"clinica_dental": ("Pide tu cita", "Cita"), "clinica_estetica": ("Reserva tu valoración", "Reservar"),
       "fisioterapia": ("Reserva tu sesión", "Reservar"), "inmobiliaria": ("Valora tu vivienda gratis", "Valorar"),
       "gestoria": ("Pide presupuesto", "Presupuesto"), "reformas": ("Pide presupuesto gratis", "Presupuesto"),
       "taller": ("Pide cita para tu coche", "Cita"), "hotel": ("Reserva directa", "Reservar"),
       "academia": ("Clase de prueba gratis", "Prueba"), "restaurante": ("Reserve a Table", "Reserve")}
HERO = {"clinica_dental": "Tu dentista en {c}", "clinica_estetica": "Medicina estética en {c}",
        "fisioterapia": "Fisioterapia en {c}", "inmobiliaria": "Tu inmobiliaria en {c}",
        "gestoria": "Tu asesoría en {c}", "reformas": "Reformas en {c}", "taller": "Tu taller en {c}",
        "hotel": "Tu hotel en {c}", "academia": "Aprende en {c}", "restaurante": "Your table in {c}"}


def render_dossier(entries: list[dict], cfg: AppConfig, path: Path, embed_screens: bool = True) -> Path:
    from datetime import date
    from urllib.parse import quote_plus

    from leadagent.report.build import _data_uri, _env

    fonts = sorted({f for e in entries for f in e["new_design"]["fonts"].values()})
    fam = "&".join(f"family={quote_plus(f)}:wght@400;600;700" for f in fonts)
    for e in entries:
        key = cfg.industry_key(e["industry"]) if e["industry"] else "default"
        key = next((k for k, v in cfg.industries.items() if v.get("label") == e["industry"]), key)
        city = (e.get("city") or "").split(",")[0]
        e["skeleton"]["home_title"] = HERO.get(key, "{c}").format(c=city or "tu ciudad")
        e["skeleton"]["cta"], e["skeleton"]["cta_short"] = CTA.get(key, ("Contacta", "Contacto"))
        e["build_prompt"] = build_prompt(e)
        e["shot"] = _data_uri(e.get("screenshot_desktop")) if embed_screens else None
    if cfg.scoring.get("segments", {}).get("mode") == "legacy_hunter":
        headline = f"Top {len(entries)} Leads: ohne Website oder mit stark veralteter Website"
        legend = [("OBSOLETA", "Website extrem veraltet"), ("SIN_WEB", "keine eigene Website")]
        excl = "Ausgeschlossen: Anwaltskanzleien und Firmen ohne Telefonnummer."
    else:
        headline = f"Top {len(entries)} Leads: Websites mit Budget und Verbesserungsbedarf"
        legend = [("A", "Can Pay ≥ 70, Schwäche 40–85"), ("B", "knapp darunter")]
        excl = "Ausgeschlossen: Anwaltskanzleien und Firmen ohne Telefon und Firmen-E-Mail."
    counts: dict[str, int] = {}
    for e in entries:
        if e.get("design_type"):
            counts[e["design_type"]["key"]] = counts.get(e["design_type"]["key"], 0) + 1
    dts = []
    for k, t in ((cfg.design_types or {}).get("types") or {}).items():
        labels = ", ".join(cfg.industries.get(i, {}).get("label", i) for i in t.get("for", []))
        dts.append({**t, "key": k, "for_labels": labels, "count": counts.get(k, 0)})
    html = _env().get_template("dossier.html.j2").render(
        design_types=dts,
        entries=entries, generated=date.today().strftime("%d.%m.%Y"),
        headline=headline, legend=legend, exclusion_note=excl,
        page_title="Lead-Dossier Agent 2" if cfg.profile else "Lead-Dossier Webs Mejorables",
        specimen_fonts_url=f"https://fonts.googleapis.com/css2?{fam}&display=swap",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    return path
