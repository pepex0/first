"""Discovery, Dedupe, Resume und Places-Client (gemockt)."""

import httpx
import pytest
import respx

from leadagent.db import DB
from leadagent.discovery.dedupe import classify_website, likely_sole_trader, normalize_domain, normalize_phone
from leadagent.discovery.places import PlacesClient, PlacesError, build_queries, discover, parse_place, upsert_with_dedupe


def place(pid, name="Clínica X", web=None, phone="963 12 34 56", addr="C/ Mayor 1, 46001 Valencia",
          rating=4.5, n=100, status="OPERATIONAL"):
    p = {"id": pid, "displayName": {"text": name}, "formattedAddress": addr, "nationalPhoneNumber": phone,
         "rating": rating, "userRatingCount": n, "businessStatus": status,
         "addressComponents": [{"longText": "Valencia", "types": ["locality"]}]}
    if web:
        p["websiteUri"] = web
    return p


class FakeBackend:
    def __init__(self, places, page_size=2):
        self.places, self.page_size, self.calls = places, page_size, []

    def search_text(self, query, page_token=None):
        self.calls.append((query, page_token))
        start = int(page_token or 0)
        res = {"places": self.places[start:start + self.page_size]}
        if start + self.page_size < len(self.places):
            res["nextPageToken"] = str(start + self.page_size)
        return res

    def get_details(self, place_id):
        return next(p for p in self.places if p["id"] == place_id)


@pytest.fixture
def db():
    d = DB(":memory:")
    yield d
    d.close()


@pytest.mark.parametrize("url, expected", [
    ("https://WWW.Ejemplo.es/contacto", "ejemplo.es"),
    ("ejemplo.es", "ejemplo.es"),
    ("http://127.0.0.1:8080/", "127.0.0.1:8080"),
    ("https://ejemplo.es:443/", "ejemplo.es"),
    ("tel:+34963334455", None),
    ("mailto:info@x.es", None),
    ("", None),
])
def test_normalize_domain(url, expected):
    assert normalize_domain(url) == expected


@pytest.mark.parametrize("phone, expected", [
    ("963 12 34 56", "+34963123456"),
    ("+34 963 12 34 56", "+34963123456"),
    ("0034 600 11 22 33", "+34600112233"),
    ("34600112233", "+34600112233"),
    ("123", None),
    (None, None),
])
def test_normalize_phone(phone, expected):
    assert normalize_phone(phone) == expected


def test_classify_website():
    assert classify_website("https://www.clinica.es") == "own"
    assert classify_website("https://m.facebook.com/clinica") == "social"
    assert classify_website("https://www.doctoralia.es/clinicas/x") == "directory"
    assert classify_website(None) == "none"


def test_sole_trader_heuristic():
    assert likely_sole_trader("Dr. Javier López")
    assert not likely_sole_trader("Clínicas Dentales Mar Azul")
    assert not likely_sole_trader("Gestoría Pérez SL")


def test_parse_place_keeps_only_company_fields():
    rec = parse_place(place("p1", web="https://www.clinica.es/", phone="963 12 34 56"))
    assert rec["domain"] == "clinica.es" and rec["website_kind"] == "own"
    assert rec["phone_e164"] == "+34963123456" and rec["city"] == "Valencia"
    rec = parse_place(place("p2", web="https://facebook.com/x"))
    assert rec["website_kind"] == "social" and rec["domain"] is None


def test_dedupe_same_domain_other_address_is_location(db):
    a = parse_place(place("p1", web="https://clinica.es", addr="C/ Mayor 1, Valencia", phone="963000001"))
    b = parse_place(place("p2", web="https://www.clinica.es/centro2", addr="Av. del Puerto 9, Valencia", phone="963000002", n=300))
    id1, s1 = upsert_with_dedupe(db, a, "dental", "Valencia", "note")
    id2, s2 = upsert_with_dedupe(db, b, "dental", "Valencia", "note")
    assert (s1, s2) == ("new", "merged_location") and id1 == id2
    row = db.get(id1)
    assert row["locations_count"] == 2 and row["place_ids"] == ["p1", "p2"] and row["review_count"] == 300


def test_dedupe_same_phone_same_address_is_duplicate(db):
    a = parse_place(place("p1", web="https://clinica.es"))
    b = parse_place(place("p2", name="Clinica X (2)"))
    upsert_with_dedupe(db, a, "dental", "Valencia", "")
    _, status = upsert_with_dedupe(db, b, "dental", "Valencia", "")
    assert status == "merged_duplicate"
    assert db.get(1)["locations_count"] == 1


def test_same_place_twice_is_update(db):
    upsert_with_dedupe(db, parse_place(place("p1", rating=4.0)), "dental", "Valencia", "")
    _, status = upsert_with_dedupe(db, parse_place(place("p1", rating=4.9)), "dental", "Valencia", "")
    assert status == "updated" and db.get(1)["rating"] == 4.9


def test_new_lead_gets_compliance_defaults(db):
    upsert_with_dedupe(db, parse_place(place("p1", web="https://a.es")), "dental", "Valencia", "Interés legítimo")
    row = db.get(1)
    assert row["opt_out"] == 0 and row["legal_basis_note"] == "Interés legítimo"
    assert row["audit_status"] == "pending"
    upsert_with_dedupe(db, parse_place(place("p2", phone="911111111")), "dental", "Valencia", "")
    assert db.get(2)["audit_status"] == "not_needed"


def test_discover_respects_limit_and_skips_closed(db, cfg):
    places = [place(f"p{i}", phone=f"96300000{i}", addr=f"C/ {i}") for i in range(6)]
    places.insert(1, place("closed", phone="960", status="CLOSED_PERMANENTLY"))
    stats = discover(db, cfg, FakeBackend(places), "dental", "Valencia", limit=4, page_delay=0)
    assert stats["new"] == 4 and stats["skipped_closed"] == 1
    assert db.count_search("dental", "Valencia") == 4


def test_discover_resumes_from_saved_page_token(db, cfg):
    places = [place(f"p{i}", phone=f"96300000{i}", addr=f"C/ {i}") for i in range(6)]
    backend = FakeBackend(places)
    discover(db, cfg, backend, "dental", "Valencia", limit=2, page_delay=0)
    assert backend.calls == [("dental en Valencia", None)]
    backend.calls.clear()
    discover(db, cfg, backend, "dental", "Valencia", limit=6, page_delay=0)
    assert backend.calls[0] == ("dental en Valencia", "2")  # macht dort weiter
    assert db.count_search("dental", "Valencia") == 6


def test_build_queries_uses_districts_above_60():
    assert build_queries("dental", "Valencia", ["Ruzafa"], 50) == ["dental en Valencia"]
    assert build_queries("dental", "Valencia", ["Ruzafa"], 100) == ["dental en Valencia", "dental en Ruzafa, Valencia"]


@respx.mock
def test_places_client_sends_key_and_field_mask():
    route = respx.post("https://places.googleapis.com/v1/places:searchText").mock(
        return_value=httpx.Response(200, json={"places": [place("p1")], "nextPageToken": "t"}))
    res = PlacesClient("KEY").search_text("dental en Valencia")
    req = route.calls.last.request
    assert req.headers["X-Goog-Api-Key"] == "KEY"
    assert "places.websiteUri" in req.headers["X-Goog-FieldMask"] and "nextPageToken" in req.headers["X-Goog-FieldMask"]
    assert res["nextPageToken"] == "t"


@respx.mock
def test_places_client_raises_on_error():
    respx.post("https://places.googleapis.com/v1/places:searchText").mock(return_value=httpx.Response(403, json={}))
    with pytest.raises(PlacesError):
        PlacesClient("KEY").search_text("x")


def test_places_client_requires_key():
    with pytest.raises(PlacesError):
        PlacesClient("")
