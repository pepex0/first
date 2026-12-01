"""Lead-Liste für Google Sheets (z. B. Restaurants in Florida): Firmensuche über OpenStreetMap,
danach die eigene Website jeder Firma (robots.txt + Rate-Limit) nach Firmen-E-Mail, Telefon und
Reservierungstool durchsuchen.

Ohne Google-Places-Key gibt es keine Google-Bewertungen: Rating und Review Count bleiben leer.
"""

from __future__ import annotations

import asyncio
import csv
import logging
import re
from pathlib import Path
from urllib.parse import quote_plus, urljoin, urlsplit

from leadagent.checks.parse import ParsedSite
from leadagent.checks.site_checks import RESERVATION_TOOLS
from leadagent.config import AppConfig
from leadagent.discovery.dedupe import classify_website, format_phone, normalize_domain, normalize_phone
from leadagent.discovery.osm import OSMClient, format_address, is_chain
from leadagent.net.http import Fetcher
from leadagent.signals.contacts import EMAIL_RE, FREEMAIL, is_business_email
from leadagent.util import norm

log = logging.getLogger(__name__)

COLUMNS = ["Name", "Phone", "Has Website", "Website URL", "Email", "Address", "City", "Google Maps Link",
           "Category", "Google Rating", "Review Count", "Place ID", "Reservation Tool"]

# US-Nummern im Fließtext: (305) 555-0123, 305-555-0123, 305.555.0123, +1 305 555 0123
US_PHONE_TEXT = re.compile(r"(?<!\d)(?:\+?1[\s.-]?)?\(?([2-9]\d{2})\)?[\s.-]?([2-9]\d{2})[\s.-](\d{4})(?!\d)")
SUBPAGE_HINT = re.compile(r"contact|about|reserv|book|location|visit|find.?us|private.?event|catering", re.I)
# Plattformen/Agenturen, deren Adressen nicht der Firma gehören
FOREIGN_EMAIL_DOMAINS = ("opentable", "resy.com", "sevenrooms", "exploretock", "toasttab", "yelp", "wix",
                         "squarespace", "godaddy", "bentobox", "getbento", "popmenu", "spothopper", "doordash",
                         "ubereats", "grubhub", "chownow", "sentry", "cloudflare", "mailchimp", "shopify")

CUISINE_LABEL = {
    "bbq": "BBQ", "barbecue": "BBQ", "steak_house": "Steakhouse", "steakhouse": "Steakhouse",
    "seafood": "Seafood", "sushi": "Sushi", "pizza": "Pizza", "latin_american": "Latin American",
    "tex-mex": "Tex-Mex", "coffee_shop": "Café", "breakfast": "Breakfast", "brunch": "Brunch",
    "fine_dining": "Fine Dining", "regional": "Regional", "fusion": "Fusion", "middle_eastern": "Middle Eastern",
    "south_american": "South American", "new_american": "New American", "soul_food": "Soul Food",
}


def category(tags: dict) -> str:
    raw = tags.get("cuisine") or ""
    parts = [p.strip().lower() for p in re.split(r"[;,]", raw) if p.strip()]
    labels = [CUISINE_LABEL.get(p, p.replace("_", " ").title()) for p in parts[:3]]
    return ", ".join(dict.fromkeys(labels)) or "Restaurant"


def maps_link(name: str, address: str, city: str, place_id: str | None = None) -> str:
    if place_id and not place_id.startswith("osm:"):
        return f"https://www.google.com/maps/place/?q=place_id:{place_id}"
    q = ", ".join(x for x in [name, address or f"{city}, FL"] if x)
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(q)


def is_hotel(tags: dict, website: str | None, industry: dict) -> bool:
    if tags.get("tourism") in ("hotel", "motel", "resort", "guest_house") or tags.get("hotel"):
        return True
    hay = norm(tags.get("name") or "") + " " + (normalize_domain(website) or "")
    return any(re.search(rf"\b{re.escape(norm(m))}\b", hay) or (" " not in m and m in hay.split(" ")[-1])
               for m in industry.get("hotel_markers", []))


def reservation_tools(html_lower: str, srcs: str) -> list[str]:
    hay = html_lower + " " + srcs
    return sorted({label for host, label in RESERVATION_TOOLS.items() if host in hay})


def candidate_from_osm(e: dict, area_label: str, industry: dict) -> dict | None:
    t = e.get("tags") or {}
    name = (t.get("name") or "").strip()
    if not name or t.get("amenity") != "restaurant" or is_chain(t, industry):
        return None
    website = t.get("website") or t.get("contact:website") or t.get("url")
    if website and not website.startswith(("http://", "https://")):
        website = "http://" + website.strip()
    if is_hotel(t, website, industry):
        return None
    kind = classify_website(website)
    city = t.get("addr:city") or area_label
    city = city.title() if city.islower() else city
    city = re.sub(r"^Saint Petersburg$", "St. Petersburg", city)
    phones = [normalize_phone(p, "us") for p in
              re.split(r"[;,]", " ;".join(t.get(k, "") for k in ("phone", "contact:phone", "contact:mobile")))]
    email = (t.get("email") or t.get("contact:email") or "").split(";")[0].strip().lower()
    return {
        "name": name, "phone": next((p for p in phones if p), None), "website": website if kind == "own" else None,
        "domain": normalize_domain(website) if kind == "own" else None, "osm_email": email or None,
        "address": format_address(t, city, "us"), "city": city, "category": category(t),
        "place_id": f"osm:{e['type']}/{e['id']}", "tags": t, "area": area_label,
    }


def _clean_email(email: str, domain: str | None, name: str) -> str | None:
    e = email.strip().strip(".,;").lower()
    if not EMAIL_RE.fullmatch(e):
        return None
    local, _, dom = e.partition("@")
    if any(f in dom for f in FOREIGN_EMAIL_DOMAINS):
        return None
    name_c = re.sub(r"[^a-z0-9]", "", norm(name))
    if dom in FREEMAIL:
        # Freemail nur, wenn der lokale Teil eindeutig zum Restaurant gehört (z. B. joescafe@gmail.com)
        loc = re.sub(r"[^a-z0-9]", "", local)
        return e if len(loc) >= 5 and (loc in name_c or name_c[:8] in loc) else None
    site = (domain or "").split(":")[0]
    own = bool(site) and (dom == site or site.endswith("." + dom) or dom.endswith("." + site))
    if not own:
        dom_label = re.sub(r"[^a-z0-9]", "", dom.rsplit(".", 1)[0])
        own = len(dom_label) >= 5 and (dom_label in name_c or name_c in dom_label)
    if not own:
        return None
    return e if is_business_email(e, site or dom, name) else None


async def crawl_site(fetcher: Fetcher, cand: dict, max_subpages: int = 4) -> dict:
    """Startseite + bis zu drei Unterseiten (Kontakt, Reservierung, About)."""
    out = {"emails": [], "phones": [], "tools": [], "reachable": False}
    url = cand["website"]
    try:
        r = await fetcher.request(url)
    except Exception as ex:  # noqa: BLE001 – Website kaputt/unerreichbar: Lead bleibt, nur ohne Website-Daten
        log.info("Website nicht erreichbar %s: %s", url, ex)
        return out
    if r is None or r.status_code >= 400 or "html" not in r.headers.get("content-type", "html"):
        return out
    out["reachable"] = True
    base = str(r.url)
    pages = {base: r.text}
    home = ParsedSite(r.text, base)
    host = urlsplit(base).hostname
    subs = []
    for link in home.links:
        u = urljoin(base, link.href)
        if urlsplit(u).hostname == host and u not in pages and u not in subs and (
                SUBPAGE_HINT.search(link.text or "") or SUBPAGE_HINT.search(urlsplit(u).path)):
            subs.append(u)
    subs.sort(key=lambda u: 0 if re.search(r"contact", u, re.I) else 1)
    for u in subs[:max_subpages]:
        try:
            rr = await fetcher.request(u)
            if rr is not None and rr.status_code < 400:
                pages[u] = rr.text
        except Exception:  # noqa: BLE001
            continue
    site = ParsedSite(r.text, base, {u: h for u, h in pages.items() if u != base})
    srcs = " ".join(site.all_srcs()).lower() + " " + " ".join(l.href.lower() for l in site.links)
    out["tools"] = reservation_tools(site.html_all_lower, srcs)
    emails = [l.raw_href[7:].split("?")[0] for l in site.links if l.raw_href.lower().startswith("mailto:")]
    emails += EMAIL_RE.findall(site.text_all)
    out["emails"] = list(dict.fromkeys(x for x in (_clean_email(e, cand["domain"], cand["name"]) for e in emails) if x))
    phones = [normalize_phone(l.raw_href[4:], "us") for l in site.links if l.raw_href.lower().startswith("tel:")]
    phones += [normalize_phone("".join(m.groups()), "us") for m in US_PHONE_TEXT.finditer(site.text_all)]
    out["phones"] = list(dict.fromkeys(p for p in phones if p))
    return out


def _key_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", norm(name))


async def enrich(cands: list[dict], user_agent: str, interval: float, concurrency: int = 20,
                 cache_file: Path | None = None) -> None:
    """Websites crawlen; Ergebnisse optional pro URL zwischenspeichern (erneute Läufe crawlen nur Neues)."""
    import json

    cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file and cache_file.exists() else {}
    fetcher = Fetcher(user_agent, interval=interval)
    sem = asyncio.Semaphore(concurrency)

    async def one(c):
        if c["website"] in cache:
            c["crawl"] = cache[c["website"]]
            return
        async with sem:
            c["crawl"] = await crawl_site(fetcher, c) if c["website"] else None
        if c["crawl"] and c["crawl"]["reachable"]:
            cache[c["website"]] = c["crawl"]

    try:
        await asyncio.gather(*(one(c) for c in cands))
    finally:
        await fetcher.aclose()
        if cache_file:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(json.dumps(cache), encoding="utf-8")


def to_row(c: dict) -> list:
    crawl = c.get("crawl") or {}
    phone = c["phone"] or next(iter(crawl.get("phones") or []), None)
    email = email_of(c)
    tools = crawl.get("tools") or []
    return [c["name"], format_phone(phone), "Yes" if c["website"] else "No", c["website"] or "", email,
            c["address"], c["city"], maps_link(c["name"], c["address"], c["city"], c["place_id"]), c["category"],
            "", "", c["place_id"], ", ".join(tools) if tools else "none"]


def email_of(c: dict) -> str:
    crawl = c.get("crawl") or {}
    osm_email = _clean_email(c["osm_email"], c["domain"], c["name"]) if c.get("osm_email") else None
    return osm_email or next(iter(crawl.get("emails") or []), "")


def select(cands: list[dict], count: int, require: str = "phone") -> list[dict]:
    """Dubletten (Name, Telefon, Domain) entfernen, Zeilen ohne Pflicht-Kontakt (phone|email) verwerfen,
    Gebiete abwechselnd mischen."""
    seen: set[str] = set()
    by_area: dict[str, list[dict]] = {}
    for c in cands:
        crawl = c.get("crawl") or {}
        phone = c["phone"] or next(iter(crawl.get("phones") or []), None)
        if (require == "phone" and not phone) or (require == "email" and not email_of(c)):
            continue
        keys = {"n:" + _key_name(c["name"])} | ({"p:" + phone} if phone else set()) | (
            {"d:" + c["domain"]} if c["domain"] else set())
        if keys & seen:
            continue
        seen |= keys
        by_area.setdefault(c["area"], []).append(c)
    out: list[dict] = []
    while len(out) < count and any(by_area.values()):
        for lst in by_area.values():
            if lst and len(out) < count:
                out.append(lst.pop(0))
    return out


def fetch_candidates(cfg: AppConfig, client: OSMClient, branche: str, areas: list[str],
                     cache_dir: Path | None = None) -> list[dict]:
    """OSM-Treffer pro Gebiet (Ergebnis wird zwischengespeichert; fällt Overpass für ein Gebiet aus,
    geht es mit den übrigen weiter)."""
    import json

    from leadagent.discovery.osm import OSMError

    industry = cfg.industry(branche)
    cands: list[dict] = []
    for area in areas:
        city = cfg.city(area) or {}
        if not city.get("center"):
            raise ValueError(f"Für '{area}' fehlt center in cities.yaml")
        lat, lon = city["center"]
        cache = cache_dir / f"{re.sub(r'[^a-z0-9]+', '_', norm(area))}_{industry['key']}.json" if cache_dir else None
        if cache and cache.exists():
            elements = json.loads(cache.read_text(encoding="utf-8"))
        else:
            try:
                elements = client.query(industry["osm_selectors"], {"lat": lat, "lon": lon},
                                        float(city.get("radius_km", 3)))
            except OSMError as ex:
                log.warning("%s übersprungen: %s", area, ex)
                continue
            if cache:
                cache.parent.mkdir(parents=True, exist_ok=True)
                cache.write_text(json.dumps(elements), encoding="utf-8")
        label = area if area.lower() not in ("brickell", "wynwood") else "Miami"
        got = [c for c in (candidate_from_osm(e, label, industry) for e in elements) if c]
        for c in got:
            c["area"] = area
        log.info("%s: %s OSM-Treffer, %s unabhängige Restaurants", area, len(elements), len(got))
        cands += got
    return cands


def write_csv(rows: list[list], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        w.writerows(rows)
