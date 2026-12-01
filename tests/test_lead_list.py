"""Lead-Liste Florida: US-Telefone, Ketten-/Hotelfilter, E-Mails, Reservierungstools, Dubletten."""

from leadagent.checks.parse import ParsedSite
from leadagent.discovery.dedupe import classify_website, format_phone, normalize_phone
from leadagent.discovery.osm import format_address, is_chain, parse_osm_element
from leadagent.export import lead_list as ll


def test_us_phone_normalization_and_format():
    for raw in ("(305) 555-0123", "305.555.0123", "+1 305-555-0123", "1-305-555-0123", "tel:+13055550123"):
        assert normalize_phone(raw, "us") == "+13055550123", raw
    assert normalize_phone("555-0123", "us") is None
    assert normalize_phone("+34 963 11 22 33", "us") == "+34963112233"
    assert format_phone("+13055550123") == "+1 (305) 555-0123"
    assert normalize_phone("963112233") == "+34963112233"  # Spanien bleibt Standard


def test_us_address_and_osm_element(cfg):
    t = {"amenity": "restaurant", "name": "Café Ejemplo", "addr:housenumber": "1200", "addr:street": "Brickell Ave",
         "addr:city": "Miami", "addr:postcode": "33131", "phone": "305 555 0123"}
    assert format_address(t, "Miami", "us") == "1200 Brickell Ave, Miami, FL 33131"
    r = parse_osm_element({"type": "node", "id": 7, "tags": t}, "Miami", "us")
    assert r["phone_e164"] == "+13055550123" and r["address"].startswith("1200 Brickell Ave")


def test_chain_and_hotel_filter(cfg):
    ind = cfg.industry("restaurante")
    assert is_chain({"name": "Chili's Grill & Bar"}, ind)
    assert is_chain({"name": "The Cheesecake Factory"}, ind)
    assert is_chain({"name": "Some Place", "brand:wikidata": "Q123"}, ind)
    assert not is_chain({"name": "Mariscos El Chili Verde"}, ind)
    assert ll.is_hotel({"name": "Lobby Bar"}, "https://www.marriott.com/miami", ind)
    assert ll.is_hotel({"name": "Grill at the Hotel Colonnade"}, None, ind)
    assert not ll.is_hotel({"name": "Joe's Stone Crab"}, "https://joesstonecrab.com", ind)
    e = {"type": "node", "id": 1, "tags": {"amenity": "restaurant", "name": "Olive Garden Italian Kitchen"}}
    assert ll.candidate_from_osm(e, "Miami", ind) is None


def test_candidate_category_and_maps_link(cfg):
    e = {"type": "way", "id": 9, "tags": {"amenity": "restaurant", "name": "La Mar", "cuisine": "peruvian;seafood",
                                          "website": "lamar.example", "phone": "+1 305-555-0100"}}
    c = ll.candidate_from_osm(e, "Miami", cfg.industry("restaurante"))
    assert c["category"] == "Peruvian, Seafood" and c["place_id"] == "osm:way/9" and c["domain"] == "lamar.example"
    assert ll.maps_link("La Mar", "", "Miami") == "https://www.google.com/maps/search/?api=1&query=La+Mar%2C+Miami%2C+FL"
    assert ll.maps_link("X", "", "Miami", "ChIJ123").endswith("place_id:ChIJ123")
    assert classify_website("https://www.opentable.com/r/la-mar") == "directory"


def test_email_filter():
    assert ll._clean_email("info@lamar.example", "lamar.example", "La Mar") == "info@lamar.example"
    assert ll._clean_email("reservations@lamar.example", "lamar.example", "La Mar") == "reservations@lamar.example"
    assert ll._clean_email("support@bentobox.com", "lamar.example", "La Mar") is None
    assert ll._clean_email("hello@agency.example", "lamar.example", "La Mar") is None
    assert ll._clean_email("maria77@gmail.com", "lamar.example", "La Mar") is None
    assert ll._clean_email("joesgrillmiami@gmail.com", None, "Joe's Grill") == "joesgrillmiami@gmail.com"


def test_reservation_tool_detection():
    html = '<a href="https://resy.com/cities/mia/la-mar">Reserve</a><script src="https://www.opentable.com/widget/reservation/loader"></script>'
    site = ParsedSite(html, "https://lamar.example/")
    srcs = " ".join(site.all_srcs()).lower()
    assert ll.reservation_tools(site.html_all_lower, srcs) == ["OpenTable", "Resy"]
    assert ll.reservation_tools("<p>call us</p>", "") == []


def test_select_dedupes_and_requires_phone():
    def c(name, phone, domain=None, area="A"):
        return {"name": name, "phone": phone, "domain": domain, "area": area, "website": None}
    cands = [c("Bar Uno", "+13055550001", "uno.example"), c("BAR UNO!", "+13055550002"),
             c("Dos", "+13055550001"), c("Tres", None), c("Cuatro", "+13055550004", "uno.example"),
             c("Cinco", "+13055550005", area="B")]
    names = [x["name"] for x in ll.select(cands, 10)]
    assert names == ["Bar Uno", "Cinco"]


def test_select_require_email():
    def c(name, email, phone=None):
        return {"name": name, "phone": phone, "domain": None, "area": "A", "website": None, "osm_email": None,
                "crawl": {"emails": [email] if email else []}, "address": "", "city": "Miami",
                "category": "Restaurant", "place_id": "osm:node/1"}
    rows = ll.select([c("Uno", "info@uno.example"), c("Dos", None, "+13055550002"), c("Tres", "hi@tres.example")],
                     10, require="email")
    assert [r["name"] for r in rows] == ["Uno", "Tres"]
    assert ll.to_row(rows[0])[1] == "" and ll.to_row(rows[0])[4] == "info@uno.example"
