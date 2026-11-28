"""OpenStreetMap-Discovery: Parsing, Öffnungszeiten, fehlende Bewertungen."""

from leadagent.db import DB
from leadagent.discovery.osm import discover_osm, parse_opening_hours, parse_osm_element
from leadagent.scoring.pipeline import score_business
from leadagent.signals.hours import weekly_hours


def test_opening_hours_split_shift_and_saturday():
    oh = parse_opening_hours("Mo-Fr 09:00-14:00,16:00-20:00; Sa 10:00-14:00")
    assert weekly_hours(oh) == (49.0, True)


def test_opening_hours_variants():
    assert weekly_hours(parse_opening_hours("24/7")) == (168.0, True)
    assert weekly_hours(parse_opening_hours("Mo,We,Fr 10:00-13:00")) == (9.0, False)
    assert weekly_hours(parse_opening_hours("Mo-Fr 09:00-14:00; PH off")) == (25.0, False)
    assert parse_opening_hours("by appointment") is None
    assert parse_opening_hours(None) is None


def test_parse_osm_element():
    e = {"type": "node", "id": 42, "tags": {
        "amenity": "dentist", "name": "Clínica Dental Ejemplo", "website": "www.ejemplo.es",
        "phone": "+34 963 11 22 33;+34 600 00 00 00", "addr:street": "Carrer de Colón",
        "addr:housenumber": "5", "addr:postcode": "46004", "addr:city": "València",
        "opening_hours": "Mo-Fr 09:00-20:00"}}
    r = parse_osm_element(e, "Valencia")
    assert r["place_id"] == "osm:node/42" and r["source"] == "osm"
    assert r["website"] == "http://www.ejemplo.es" and r["domain"] == "ejemplo.es" and r["website_kind"] == "own"
    assert r["phone_e164"] == "+34963112233"
    assert r["address"] == "Carrer de Colón 5, 46004 València"
    assert r["primary_type"] == "dentist" and r["review_count"] is None
    assert parse_osm_element({"type": "node", "id": 1, "tags": {"amenity": "dentist"}}, "X") is None


class FakeOSM:
    def __init__(self, elements):
        self.elements = elements

    def geocode(self, stadt):
        return {"area_id": 1, "lat": 0, "lon": 0, "name": stadt}

    def query(self, selectors, area, radius_km=None, only_with_website=False):
        return self.elements


def test_discover_osm_websites_first_and_limit(cfg):
    els = [{"type": "node", "id": i, "tags": {"amenity": "dentist", "name": f"Dental {i}",
            **({"website": f"https://d{i}.es"} if i % 2 else {})}} for i in range(6)]
    db = DB(":memory:")
    stats = discover_osm(db, cfg, FakeOSM(els), "clínica dental", "Valencia", limit=3)
    assert stats["new"] == 3
    assert all(r["website_kind"] == "own" for r in db.query())


def test_osm_lead_without_reviews(cfg):
    biz = {"id": 1, "name": "X", "branche": "clínica dental", "stadt": "Valencia", "website": None,
           "website_kind": "none", "rating": None, "review_count": None, "primary_type": "dentist"}
    res = score_business(biz, None, cfg)
    assert res["can_pay_signals"]["values"]["reviews"] is None
    assert res["segment"] == "DESCARTADO" and "datos insuficientes" in res["segment_reason"]


def test_osm_email_tag():
    e = {"type": "node", "id": 7, "tags": {"amenity": "dentist", "name": "Clínica Dental Sol", "email": "info@clinicasol.es"}}
    assert parse_osm_element(e, "Valencia")["source_email"] == "info@clinicasol.es"
    e["tags"]["email"] = "juan.perez@gmail.com"
    assert parse_osm_element(e, "Valencia")["source_email"] is None


def test_candidate_domains_and_evidence():
    from leadagent.discovery.verify import candidate_domains, evidence
    c = candidate_domains("Clínica Carrasquer")
    assert "clinicacarrasquer.es" in c and "carrasquer.es" in c
    page = "<title>Clínica Carrasquer · Dentistas</title><p>Llámanos 963 72 02 06</p>"
    assert evidence(page, "Clínica Carrasquer", "+34963720206") == "phone"
    assert evidence("<title>Clínica Carrasquer</title>", "Clínica Carrasquer", None) is None  # Ort fehlt
    assert evidence("<title>Clínica Carrasquer</title><p>Valencia</p>", "Clínica Carrasquer", None, ["Valencia"]) == "name_and_place"
    assert evidence("<title>Este dominio está en venta</title><p>dominio en venta</p>", "Clínica Carrasquer", None) is None
    assert evidence("<title>Otra empresa</title>", "Clínica Carrasquer", "+34963720206") is None


def test_nail_studios_excluded(cfg):
    biz = {"id": 1, "name": "Rosa Angel Nail Bar", "branche": "clínica estética", "stadt": "Valencia",
           "website": None, "website_kind": "none", "rating": None, "review_count": None, "phone_e164": "+34961956344"}
    res = score_business(biz, None, cfg)
    assert res["segment"] == "DESCARTADO" and "fuera de objetivo" in res["segment_reason"]


def test_osm_email_generic_domain_rejected():
    e = {"type": "node", "id": 8, "tags": {"amenity": "dentist", "name": "Clínica Dental Nerea Fulgueiras", "email": "info@clinicadental.com"}}
    assert parse_osm_element(e, "Valencia")["source_email"] is None
    e["tags"]["email"] = "info@clinicafulgueiras.es"
    assert parse_osm_element(e, "Valencia")["source_email"] == "info@clinicafulgueiras.es"
