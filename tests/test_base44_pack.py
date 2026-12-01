"""Base44-Paket: Priorität, Befunde, Website-Auslesen, Prompt und E-Mails (ohne Netzwerk)."""

from leadagent.export.base44_pack import _menu_items, base44_prompt, emails, findings, parse_page, priority

ROW = {"Name": "Sha Wynwood", "Phone": "+1 (305) 204-0694", "Website URL": "https://www.shawynwood.com/",
       "Email": "info@shawynwood.com", "Address": "97 Northwest 25th Street, Miami, FL 33127", "City": "Miami",
       "Google Maps Link": "https://www.google.com/maps/search/?api=1&query=Sha", "Category": "Mediterranean",
       "Reservation Tool": "none"}

HTML = """<html><head><title>Sha Wynwood | Mediterranean</title>
<meta name="description" content="Modern Mediterranean kitchen in the heart of Wynwood.">
<meta property="og:image" content="/img/hero.jpg"></head><body>
<img src="/img/logo.png" alt="Sha logo"><img src="/img/hummus.jpg" alt="Hummus"><img src="/i/icon.svg">
<h1>Welcome to Sha</h1><a href="/menu">Menu</a><a href="/files/menu.pdf">Drinks menu</a>
<a href="https://instagram.com/shawynwood">IG</a>
<p>Sha is a family-run Mediterranean kitchen bringing the flavors of Tel Aviv to Wynwood since 2017.</p>
<p>Mon - Thu 12:00pm - 10:00pm</p><footer>© 2019 Sha Wynwood</footer></body></html>"""


def test_priority_buckets():
    assert priority(ROW)[0] == "A"
    assert priority({**ROW, "Reservation Tool": "OpenTable, Resy"})[0] == "B"
    assert priority({**ROW, "Name": "Tampa Pizza Delivery"})[0] == "C"
    assert priority({**ROW, "Name": "Joe's Stone Crabs"})[0] == "C"


def test_parse_page_and_menu_items():
    p = parse_page(HTML, "https://www.shawynwood.com/")
    assert p["og_image"] == "https://www.shawynwood.com/img/hero.jpg"
    assert p["logo"] == "https://www.shawynwood.com/img/logo.png"
    assert [i["url"] for i in p["images"]] == ["https://www.shawynwood.com/img/hummus.jpg"]
    assert any("Tel Aviv" in x for x in p["paras"])
    items = _menu_items(["Starters", "Hummus Masabacha", "$14", "Lamb Kebab $28", "Pita"])
    assert items == ["Hummus Masabacha – $14", "Lamb Kebab $28"]


def test_findings_prompt_and_emails():
    facts = {"reachable": True, "https": True, "menu_pdf": "https://x/menu.pdf", "copyright_year": 2019,
             "hours": ["Mon - Thu 12:00pm - 10:00pm"], "menu_items": ["Hummus – $14"],
             "images": [{"url": "https://www.shawynwood.com/img/hummus.jpg", "alt": "Hummus"}],
             "about": ["Family-run since 2017."], "socials": ["https://instagram.com/shawynwood"]}
    ids = [f["id"] for f in findings(ROW, facts)]
    assert ids[:2] == ["no_booking", "menu_pdf"] and "old" in ids
    # Reservierungs-Link vorhanden (z. B. Formular/Telefon) → keine Behauptung "kann nicht online buchen"
    assert "no_booking" not in [f["id"] for f in findings(ROW, {**facts, "booking_links": ["https://x/reservations"]})]
    p = base44_prompt(ROW, facts, {"brand": "#1d4e89"})
    assert "No login" in p and "Concept preview prepared for Sha Wynwood" in p
    assert "Hummus – $14" in p and "#1d4e89" in p and "powered by Resev.it" in p
    assert "img/hummus.jpg" in p and "Mon - Thu" in p
    m = emails(ROW, findings(ROW, facts))
    assert m["to"] == "info@shawynwood.com" and "{{DEMO_LINK}}" in m["first"]
    assert "book a table" in m["first"] and "reply \"no\"" in m["first"] and "{{YOUR_POSTAL_ADDRESS}}" in m["first"]
    tool = emails({**ROW, "Reservation Tool": "OpenTable"}, findings({**ROW, "Reservation Tool": "OpenTable"}, facts))
    assert "OpenTable bills per cover" in tool["first"]
