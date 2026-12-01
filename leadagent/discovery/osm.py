"""Discovery über OpenStreetMap (Nominatim + Overpass) – Alternative ohne Google-API-Key.

Daten: © OpenStreetMap-Mitwirkende, Lizenz ODbL. Keine Google-Bewertungen verfügbar ->
Can Pay stützt sich auf Branche, Lage, Öffnungszeiten, Filialen und Website-Signale.
"""

from __future__ import annotations

import logging
import re
import time

import httpx

from leadagent.config import AppConfig
from leadagent.db import DB, now_iso
from leadagent.discovery.dedupe import classify_website, likely_sole_trader, normalize_domain, normalize_phone
from leadagent.discovery.places import upsert_with_dedupe

log = logging.getLogger(__name__)

NOMINATIM = "https://nominatim.openstreetmap.org/search"
OVERPASS_ENDPOINTS = [
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
# OSM-Tag -> Places-ähnlicher Typ (damit die Branchen-Erkennung greift)
TYPE_MAP = {
    "dentist": "dentist", "physiotherapist": "physiotherapist", "lawyer": "lawyer",
    "estate_agent": "real_estate_agency", "beauty": "beauty_salon", "accountant": "accounting",
    "tax_advisor": "accounting", "car_repair": "car_repair", "hotel": "hotel", "guest_house": "lodging",
    "restaurant": "restaurant", "language_school": "school", "driving_school": "driving_school",
    "builder": "general_contractor", "construction_company": "general_contractor", "clinic": "medical_clinic",
}
DAYS = {"mo": 1, "tu": 2, "we": 3, "th": 4, "fr": 5, "sa": 6, "su": 0}


class OSMError(RuntimeError):
    pass


def _expand_days(spec: str) -> list[int]:
    days: list[int] = []
    for part in spec.split(","):
        part = part.strip().lower()[:5]
        if "-" in part:
            a, b = part.split("-")[:2]
            if a[:2] not in DAYS or b[:2] not in DAYS:
                return []
            order = [1, 2, 3, 4, 5, 6, 0]
            i, j = order.index(DAYS[a[:2]]), order.index(DAYS[b[:2]])
            days += order[i:j + 1] if i <= j else order[i:] + order[:j + 1]
        elif part[:2] in DAYS:
            days.append(DAYS[part[:2]])
        else:
            return []
    return days


def parse_opening_hours(value: str | None) -> dict | None:
    """Einfache OSM-opening_hours ('Mo-Fr 09:00-14:00,16:00-20:00; Sa 10:00-13:00', '24/7')
    -> Places-Format {"periods": [...]}. Unbekannte Syntax -> None."""
    if not value:
        return None
    v = value.strip()
    if v == "24/7":
        return {"periods": [{"open": {"day": 0, "hour": 0, "minute": 0}}]}
    periods = []
    for rule in v.split(";"):
        rule = rule.strip()
        if not rule or re.search(r"\b(off|closed|PH|SH)\b", rule, re.I):
            continue
        m = re.match(r"^([A-Za-z,\- ]+?)\s+([\d:,\- ]+)$", rule)
        if not m:
            return None
        days = _expand_days(m.group(1).replace(" ", ""))
        if not days:
            return None
        for span in m.group(2).split(","):
            t = re.match(r"^\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*$", span)
            if not t:
                return None
            h1, m1, h2, m2 = map(int, t.groups())
            for d in days:
                close_day = d if (h2, m2) > (h1, m1) else (d + 1) % 7
                periods.append({"open": {"day": d, "hour": h1, "minute": m1},
                                "close": {"day": close_day, "hour": h2 % 24, "minute": m2}})
    return {"periods": periods} if periods else None


def is_chain(tags: dict, industry: dict | None = None) -> bool:
    """Kette/Franchise? OSM markiert Marken mit brand/brand:wikidata; dazu Namensliste aus industries.yaml."""
    if tags.get("brand:wikidata") or tags.get("brand"):
        return True
    from leadagent.util import norm as _norm

    name = re.sub(r"[^a-z0-9 ]", "", _norm(tags.get("name") or "").replace("'", "").replace("’", ""))
    for chain in (industry or {}).get("chain_names", []):
        c = re.sub(r"[^a-z0-9 ]", "", _norm(chain).replace("'", "").replace("’", ""))
        if c and re.search(rf"(^|\s){re.escape(c)}($|\s)", name):
            return True
    return False


def format_address(t: dict, city: str, country: str = "es") -> str:
    """Adresse aus addr:*-Tags; USA: '123 Main St, Miami, FL 33130', Spanien: 'Calle X 5, 46004 Ciudad'."""
    if country == "us":
        street = " ".join(x for x in [t.get("addr:housenumber"), t.get("addr:street")] if x)
        if t.get("addr:unit"):
            street += f" #{t['addr:unit']}" if street else ""
        tail = " ".join(x for x in [t.get("addr:state") or "FL", t.get("addr:postcode")] if x)
        return ", ".join(x for x in [street, city, tail] if x) if street else ""
    street = " ".join(x for x in [t.get("addr:street"), t.get("addr:housenumber")] if x)
    return ", ".join(x for x in [street, " ".join(x for x in [t.get("addr:postcode"), city] if x)] if x)


def parse_osm_element(e: dict, stadt: str, country: str = "es") -> dict | None:
    t = e.get("tags") or {}
    name = t.get("name") or t.get("brand")
    if not name:
        return None
    website = t.get("website") or t.get("contact:website") or t.get("url")
    if website and not website.startswith(("http://", "https://")):
        website = "http://" + website.strip()
    phone_raw = (t.get("phone") or t.get("contact:phone") or t.get("contact:mobile") or "").split(";")[0].strip()
    city = t.get("addr:city") or stadt
    address = format_address(t, city, country)
    osm_kind = next((t[k] for k in ("amenity", "healthcare", "office", "shop", "tourism", "craft") if t.get(k) in TYPE_MAP), None)
    ptype = TYPE_MAP.get(osm_kind or "", osm_kind)
    kind = classify_website(website)
    osm_id = f"osm:{e['type']}/{e['id']}"
    return {
        "place_id": osm_id,
        "place_ids": [osm_id],
        "name": name,
        "address": address or None,
        "city": city,
        "postal_code": t.get("addr:postcode"),
        "phone": phone_raw or None,
        "phone_e164": normalize_phone(phone_raw, country),
        "website": website,
        "domain": normalize_domain(website) if kind == "own" else None,
        "website_kind": kind,
        "rating": None,
        "review_count": None,          # in OSM nicht vorhanden -> Signal "unbekannt"
        "primary_type": ptype,
        "types": [ptype] if ptype else [],
        "opening_hours": parse_opening_hours(t.get("opening_hours")),
        "business_status": "OPERATIONAL",
        "maps_url": f"https://www.openstreetmap.org/{e['type']}/{e['id']}",
        "likely_sole_trader": int(likely_sole_trader(name)),
        "places_fetched_at": now_iso(),
        "source": "osm",
        "source_email": _osm_email(t, name, website),
    }


def _osm_email(tags: dict, name: str | None, website: str | None) -> str | None:
    from leadagent.signals.contacts import is_business_email

    e = (tags.get("email") or tags.get("contact:email") or "").split(";")[0].strip().lower()
    if not e or "@" not in e:
        return None
    from leadagent.discovery.verify import GENERIC
    from leadagent.util import norm as _norm

    dom = e.split("@")[1]
    label = dom.rsplit(".", 1)[0]
    name_tokens = {t for t in re.sub(r"[^a-z0-9 ]", " ", _norm(name or "")).split() if t not in GENERIC and len(t) >= 3}
    site_dom = normalize_domain(website)
    # Domain muss zur Firma passen (eigene Website-Domain oder Namensbestandteil) – Allerweltsdomains
    # wie clinicadental.com gehören meist jemand anderem.
    related = (site_dom and site_dom.split(":")[0].endswith(dom)) or any(t in label for t in name_tokens)
    from leadagent.signals.contacts import FREEMAIL
    if dom in FREEMAIL:
        related = any(t in e.split("@")[0] for t in name_tokens)
    if not related:
        return None
    return e if is_business_email(e, site_dom or dom, name) else None


class OSMClient:
    def __init__(self, user_agent: str, timeout: float = 120.0):
        self.client = httpx.Client(timeout=timeout, headers={"User-Agent": user_agent})

    def geocode(self, stadt: str, query: str | None = None) -> dict:
        """query: vollständige Suchanfrage (z. B. 'Miami, Florida, USA'); Standard '<Stadt>, España'."""
        r = self.client.get(NOMINATIM, params={"q": query or f"{stadt}, España", "format": "json", "limit": 5,
                                               "featuretype": "city"})
        r.raise_for_status()
        hits = [h for h in r.json() if h.get("osm_type") == "relation"]
        if not hits:
            raise OSMError(f"Stadt '{stadt}' nicht in OpenStreetMap gefunden")
        time.sleep(1.1)  # Nominatim-Nutzungsregeln: max. 1 Request/s
        h = hits[0]
        return {"area_id": 3600000000 + int(h["osm_id"]), "lat": float(h["lat"]), "lon": float(h["lon"]),
                "name": h.get("display_name", stadt)}

    def query(self, selectors: list[str], area: dict, radius_km: float | None = None,
              only_with_website: bool = False) -> list[dict]:
        web = '[~"^(website|contact:website|url)$"~"."]' if only_with_website else ""
        if radius_km:
            scope = f"(around:{int(radius_km * 1000)},{area['lat']},{area['lon']})"
            head = ""
        else:
            scope = "(area.a)"
            head = f"area({area['area_id']})->.a;"
        body = "".join(f"{s}{web}{scope};" for s in selectors)
        q = f"[out:json][timeout:90];{head}({body});out center tags;"
        last = None
        for attempt in range(8):
            ep = OVERPASS_ENDPOINTS[attempt % len(OVERPASS_ENDPOINTS)]
            try:
                r = self.client.post(ep, data={"data": q})
                if r.status_code == 200:
                    return r.json().get("elements", [])
                last = f"HTTP {r.status_code} von {ep}"
            except httpx.HTTPError as e:
                last = f"{type(e).__name__} bei {ep}"
            log.info("Overpass-Versuch %s fehlgeschlagen (%s), nächster Server …", attempt + 1, last)
            time.sleep(3 + attempt)
        raise OSMError(f"Overpass nicht erreichbar: {last}")


def discover_osm(db: DB, cfg: AppConfig, client: OSMClient, branche: str, stadt: str, limit: int,
                 radius_km: float | None = None, only_with_website: bool = False) -> dict:
    stats = {"new": 0, "updated": 0, "merged_location": 0, "merged_duplicate": 0, "skipped_no_name": 0}
    industry = cfg.industry(branche)
    selectors = industry.get("osm_selectors") or []
    if not selectors:
        raise OSMError(f"Für die Branche '{branche}' sind keine osm_selectors in industries.yaml hinterlegt")
    city_cfg = cfg.city(stadt) or {}
    country = str(city_cfg.get("country", "es")).lower()
    if city_cfg.get("center"):  # Stadtteile (Wynwood, Brickell …) direkt über Mittelpunkt + Umkreis
        lat, lon = city_cfg["center"]
        area = {"lat": float(lat), "lon": float(lon), "name": stadt}
        radius_km = radius_km or float(city_cfg.get("radius_km", 3))
    else:
        area = client.geocode(stadt, city_cfg["geocode"]) if city_cfg.get("geocode") else client.geocode(stadt)
    log.info("OSM-Suche: %s in %s%s", industry["label"], area["name"][:60],
             f" (Umkreis {radius_km} km)" if radius_km else "")
    elements = client.query(selectors, area, radius_km, only_with_website)
    records = [r for r in (parse_osm_element(e, stadt, country) for e in elements
                           if not is_chain(e.get("tags") or {}, industry)) if r]
    stats["skipped_no_name"] = len(elements) - len(records)
    # Firmen mit eigener Website zuerst (nur die lassen sich auditieren)
    records.sort(key=lambda r: (r["website_kind"] != "own", r["website_kind"] == "none", r["name"]))
    legal_note = " ".join(str(cfg.agency.get("legal_basis_note", "")).split())
    total = db.count_search(branche, stadt)
    for rec in records:
        if total >= limit:
            break
        _, status = upsert_with_dedupe(db, rec, branche, stadt, legal_note)
        stats[status] += 1
        if status == "new":
            total += 1
    log.info("OSM-Discovery fertig: %s (%s Treffer)", stats, len(records))
    return stats
