"""Discovery über die offizielle Google Places API (New) – kein Scraping von Google Maps."""

from __future__ import annotations

import logging
import time
from typing import Protocol

import httpx

from leadagent.config import AppConfig
from leadagent.db import DB, now_iso
from leadagent.discovery.dedupe import (
    address_key, classify_website, likely_sole_trader, normalize_domain, normalize_phone,
)

log = logging.getLogger(__name__)

PLACE_FIELDS = [
    "id", "displayName", "formattedAddress", "addressComponents", "nationalPhoneNumber",
    "internationalPhoneNumber", "websiteUri", "rating", "userRatingCount", "primaryType",
    "types", "regularOpeningHours", "businessStatus", "googleMapsUri",
]
MAX_PAGES_PER_QUERY = 3  # Text Search liefert max. 60 Ergebnisse (3 x 20)


class PlacesError(RuntimeError):
    pass


class PlacesBackend(Protocol):
    def search_text(self, query: str, page_token: str | None = None) -> dict: ...
    def get_details(self, place_id: str) -> dict: ...


class PlacesClient:
    BASE = "https://places.googleapis.com/v1"

    def __init__(self, api_key: str, timeout: float = 20.0, client: httpx.Client | None = None):
        if not api_key:
            raise PlacesError("GOOGLE_PLACES_API_KEY fehlt (siehe .env.example)")
        self.api_key = api_key
        self.client = client or httpx.Client(timeout=timeout)

    def _post(self, path: str, body: dict, field_mask: str) -> dict:
        headers = {"X-Goog-Api-Key": self.api_key, "X-Goog-FieldMask": field_mask}
        for attempt in range(4):
            r = self.client.post(f"{self.BASE}{path}", json=body, headers=headers)
            if r.status_code in (429, 500, 502, 503) and attempt < 3:
                time.sleep(2 ** attempt)
                continue
            if r.status_code >= 400:
                raise PlacesError(f"Places API {r.status_code}: {r.text[:300]}")
            return r.json()
        raise PlacesError("Places API: zu viele Wiederholungen")  # pragma: no cover

    def search_text(self, query: str, page_token: str | None = None) -> dict:
        body = {"textQuery": query, "languageCode": "es", "regionCode": "ES", "pageSize": 20}
        if page_token:
            body["pageToken"] = page_token
        mask = ",".join(f"places.{f}" for f in PLACE_FIELDS) + ",nextPageToken"
        return self._post("/places:searchText", body, mask)

    def get_details(self, place_id: str) -> dict:
        headers = {"X-Goog-Api-Key": self.api_key, "X-Goog-FieldMask": ",".join(PLACE_FIELDS)}
        r = self.client.get(f"{self.BASE}/places/{place_id}", headers=headers,
                            params={"languageCode": "es", "regionCode": "ES"})
        if r.status_code >= 400:
            raise PlacesError(f"Places Details {r.status_code}: {r.text[:300]}")
        return r.json()


def parse_place(p: dict) -> dict:
    """Places-JSON -> Datensatz (nur Firmendaten)."""
    comps = p.get("addressComponents") or []

    def comp(kind: str) -> str | None:
        for c in comps:
            if kind in c.get("types", []):
                return c.get("longText") or c.get("shortText")
        return None

    website = p.get("websiteUri")
    phone = p.get("nationalPhoneNumber") or p.get("internationalPhoneNumber")
    name = (p.get("displayName") or {}).get("text")
    kind = classify_website(website)
    return {
        "place_id": p.get("id"),
        "place_ids": [p.get("id")],
        "name": name,
        "address": p.get("formattedAddress"),
        "city": comp("locality") or comp("administrative_area_level_2"),
        "postal_code": comp("postal_code"),
        "phone": phone,
        "phone_e164": normalize_phone(p.get("internationalPhoneNumber") or phone),
        "website": website,
        "domain": normalize_domain(website) if kind == "own" else None,
        "website_kind": kind,
        "rating": p.get("rating"),
        "review_count": p.get("userRatingCount") or 0,
        "primary_type": p.get("primaryType"),
        "types": p.get("types") or [],
        "opening_hours": p.get("regularOpeningHours"),
        "business_status": p.get("businessStatus"),
        "maps_url": p.get("googleMapsUri"),
        "likely_sole_trader": int(likely_sole_trader(name)),
        "places_fetched_at": now_iso(),
    }


def upsert_with_dedupe(db: DB, rec: dict, branche: str, stadt: str, legal_note: str) -> tuple[int, str]:
    """Speichert einen Place-Datensatz. Rückgabe: (id, 'new' | 'updated' | 'merged_location' | 'merged_duplicate')."""
    existing = db.find_by_place_id(rec["place_id"])
    if existing:
        fields = {k: v for k, v in rec.items() if k not in ("place_ids", "place_id", "domain", "website_kind")}
        db.update_business(existing["id"], fields)
        return existing["id"], "updated"

    match, how = None, None
    if rec.get("domain") and rec["website_kind"] == "own":
        match, how = db.find_by_domain(rec["domain"]), "domain"
    if match is None and rec.get("phone_e164"):
        match, how = db.find_by_phone(rec["phone_e164"]), "phone"

    if match:
        place_ids = list(dict.fromkeys((match.get("place_ids") or []) + [rec["place_id"]]))
        other_address = address_key(match.get("address")) != address_key(rec.get("address"))
        fields: dict = {"place_ids": place_ids}
        status = "merged_duplicate"
        if other_address:  # gleiche Domain/Telefon, andere Adresse -> weiterer Standort
            fields["locations_count"] = (match.get("locations_count") or 1) + 1
            status = "merged_location"
        if (rec.get("review_count") or 0) > (match.get("review_count") or 0):
            fields.update(rating=rec.get("rating"), review_count=rec.get("review_count"))
        db.update_business(match["id"], fields)
        log.debug("Dublette (%s) zusammengeführt: %s -> #%s", how, rec.get("name"), match["id"])
        return match["id"], status

    new = {**rec, "branche": branche, "stadt": stadt, "legal_basis_note": legal_note,
           "audit_status": "pending" if rec["website_kind"] == "own" else "not_needed"}
    return db.insert_business(new), "new"


def build_queries(branche: str, stadt: str, districts: list[str], limit: int) -> list[str]:
    queries = [f"{branche} en {stadt}"]
    if limit > 20 * MAX_PAGES_PER_QUERY:
        queries += [f"{branche} en {d}, {stadt}" for d in districts]
    return queries


def discover(db: DB, cfg: AppConfig, backend: PlacesBackend, branche: str, stadt: str,
             limit: int, page_delay: float = 1.0) -> dict:
    """Findet bis zu ``limit`` Firmen für Branche+Stadt. Resume-fähig über discovery_queries."""
    stats = {"new": 0, "updated": 0, "merged_location": 0, "merged_duplicate": 0, "skipped_closed": 0}
    legal_note = " ".join(str(cfg.agency.get("legal_basis_note", "")).split())
    total = db.count_search(branche, stadt)
    if total >= limit:
        log.info("Bereits %s Firmen für '%s' in %s gespeichert (Limit %s) – nichts zu tun.",
                 total, branche, stadt, limit)
        return stats

    for query in build_queries(branche, stadt, cfg.districts(stadt), limit):
        q = db.get_query(query)
        if q and q["done"]:
            continue
        db.upsert_query(query, branche, stadt)
        q = db.get_query(query)
        token, pages = q["next_page_token"], q["pages_fetched"]
        while pages < MAX_PAGES_PER_QUERY and total < limit:
            log.info("Places-Suche: '%s' (Seite %s)", query, pages + 1)
            try:
                res = backend.search_text(query, token)
            except PlacesError as e:
                if token:  # abgelaufener Page-Token beim Resume -> Query neu starten
                    log.warning("Page-Token ungültig, starte Suche neu: %s", e)
                    token, pages = None, 0
                    db.upsert_query(query, branche, stadt, next_page_token=None, pages_fetched=0)
                    continue
                raise
            for p in res.get("places", []):
                if p.get("businessStatus") in ("CLOSED_PERMANENTLY", "CLOSED_TEMPORARILY"):
                    stats["skipped_closed"] += 1
                    continue
                _, status = upsert_with_dedupe(db, parse_place(p), branche, stadt, legal_note)
                stats[status] += 1
                if status == "new":
                    total += 1
                    if total >= limit:
                        break
            token = res.get("nextPageToken")
            pages += 1
            db.upsert_query(query, branche, stadt, next_page_token=token, pages_fetched=pages,
                            done=int(not token or pages >= MAX_PAGES_PER_QUERY))
            if not token:
                break
            if total < limit:
                time.sleep(page_delay)
        if total >= limit:
            break
    log.info("Discovery fertig: %s", stats)
    return stats


def refresh_places(db: DB, backend: PlacesBackend, older_than_days: int) -> int:
    """Aktualisiert Places-Felder, die älter als ``older_than_days`` sind (Google-Caching-Regeln)."""
    from datetime import datetime, timedelta, timezone

    cutoff = (datetime.now(timezone.utc) - timedelta(days=older_than_days)).isoformat()
    rows = db.query("opt_out=0 AND (places_fetched_at IS NULL OR places_fetched_at < ?)", [cutoff])
    n = 0
    for biz in rows:
        try:
            rec = parse_place(backend.get_details(biz["place_id"]))
        except PlacesError as e:
            log.warning("Refresh fehlgeschlagen für #%s: %s", biz["id"], e)
            continue
        fields = {k: v for k, v in rec.items() if k not in ("place_ids", "place_id", "domain", "website_kind")}
        db.update_business(biz["id"], fields)
        n += 1
    return n
