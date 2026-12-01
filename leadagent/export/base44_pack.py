"""Base44-Paket pro Restaurant-Lead (Free-Plan, keine API): Website auslesen (Texte, Fotos, Karte,
Öffnungszeiten, Markenfarbe), daraus einen vollständigen Ein-Schuss-Prompt für Base44 bauen und die
E-Mail-Sequenz (Erstmail + 2 Follow-ups) schreiben. Alles zum Kopieren – nichts wird automatisch versendet."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import date
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from leadagent.net.http import Fetcher
from leadagent.report.build_prompt import slug

log = logging.getLogger(__name__)

# --- Priorisierung --------------------------------------------------------------
# C = vorerst nicht anschreiben: Counter-/Lieferkonzepte (kein Tischservice → Reservierung kein Argument)
FAST_CASUAL = re.compile(r"delivery|salad|juice|bowl|gyro|burger|crepe|smoothie|poke|wings|chicken|taco(s)? plus",
                         re.I)
# Gruppen/Hotels/Ikonen mit eigener Marketingabteilung oder Kettenstruktur
SKIP_NAMES = {"joe's stone crabs", "barton g the restaurant", "juvia", "felice brickell", "adrift mare",
              "gianni’s at the villa", "gianni's at the villa", "lafayette miami", "oxford exchange",
              "pig floyds", "coop'd up", "havana 1957", "casa d'angelo", "farmer's table"}
TOOL_FEES = {
    "OpenTable": "OpenTable bills per cover for network bookings plus a monthly plan",
    "Resy": "Resy is a separate monthly subscription just for reservations",
    "SevenRooms": "SevenRooms is a separate (and pricey) platform just for reservations and guest data",
    "Yelp Reservations": "Yelp Reservations is a separate monthly fee",
    "Toast Tables": "Toast Tables is a separate add-on",
    "Eat App": "Eat App is a separate subscription",
}


def priority(row: dict) -> tuple[str, str]:
    name, cat = row["Name"].strip(), row.get("Category") or ""
    tools = [t.strip() for t in (row.get("Reservation Tool") or "none").split(",") if t.strip() and t.strip() != "none"]
    if name.lower() in SKIP_NAMES:
        return "C", "Gruppe/Ikone/Kette – kauft kaum über eine Kaltmail"
    if FAST_CASUAL.search(f"{name} {cat}"):
        return "C", "Counter-/Lieferkonzept – Tischreservierung ist kein Hebel"
    if not tools:
        return "A", "kein Online-Reservierungstool – Resev.it ist sofort ein Gewinn"
    return "B", f"nutzt {', '.join(tools)} – Argument: alles in einer App statt Extra-Plattform"


# --- Website auslesen -----------------------------------------------------------
DAY = r"(mon|tue|wed|thu|fri|sat|sun)[a-z]*"
HOURS_LINE = re.compile(rf"\b{DAY}\b.{{0,40}}\d{{1,2}}(:\d{{2}})?\s*(am|pm|a\.m\.|p\.m\.)", re.I)
BOOK_RX = re.compile(r"reserv|book (a|your|now)|book a table|booking|make a res|tock|opentable|resy|sevenrooms", re.I)
PRICE = re.compile(r"\$\s?\d{1,3}(\.\d{2})?")
IMG_BAD = re.compile(r"logo|icon|sprite|favicon|badge|pixel|placeholder|avatar|svg|tripadvisor|yelp|opentable|"
                     r"facebook|instagram|google|apple|android|gif$", re.I)


def _abs(base: str, u: str | None) -> str | None:
    if not u or u.startswith("data:"):
        return None
    return urljoin(base, u.strip())


def _clean(t: str) -> str:
    return re.sub(r"\s+", " ", t or "").strip()


def parse_page(html: str, base: str) -> dict:
    soup = BeautifulSoup(html or "", "html.parser")
    meta = lambda **kw: (soup.find("meta", attrs=kw) or {}).get("content")  # noqa: E731
    ld = []
    for s in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(s.string or "")
            ld += data if isinstance(data, list) else data.get("@graph", [data]) if isinstance(data, dict) else []
        except (ValueError, AttributeError):
            continue
    imgs = []
    for im in soup.find_all("img"):
        src = im.get("data-src") or im.get("src") or (im.get("srcset") or "").split(" ")[0]
        u = _abs(base, src)
        if u and not IMG_BAD.search(u) and re.search(r"\.(jpe?g|png|webp)(\?|$)", u, re.I):
            imgs.append({"url": u, "alt": _clean(im.get("alt") or "")})
    logo = next((_abs(base, im.get("src")) for im in soup.find_all("img")
                 if "logo" in ((im.get("src") or "") + " " + " ".join(im.get("class") or []) + (im.get("alt") or "")).lower()),
                None)
    for t in soup(["script", "style", "noscript", "svg"]):
        t.decompose()
    lines = [_clean(x) for x in soup.get_text("\n").split("\n")]
    lines = [x for x in lines if x]
    paras = [_clean(p.get_text(" ")) for p in soup.find_all("p")]
    links = [(_clean(a.get_text(" ")), _abs(base, a.get("href")) or "") for a in soup.find_all("a")]
    return {
        "title": _clean(soup.title.get_text()) if soup.title else "",
        "description": meta(name="description") or meta(property="og:description") or "",
        "og_image": _abs(base, meta(property="og:image")),
        "logo": logo,
        "headings": [_clean(h.get_text(" ")) for h in soup.find_all(["h1", "h2", "h3"])][:20],
        "paras": [p for p in paras if 60 <= len(p) <= 700][:12],
        "lines": lines,
        "links": links,
        "images": imgs,
        "ld": ld,
    }


def _menu_items(lines: list[str]) -> list[str]:
    """Zeilen, die nach Gericht + Preis aussehen (oder Gericht direkt vor einer Preiszeile)."""
    items = []
    for i, ln in enumerate(lines):
        if PRICE.search(ln) and len(ln) <= 90:
            name = ln if re.search(r"[A-Za-z]{3}", PRICE.sub("", ln)) else (lines[i - 1] if i else "")
            if name and 3 <= len(name) <= 90:
                entry = name if PRICE.search(name) else f"{name} – {PRICE.search(ln).group(0)}"
                if entry not in items:
                    items.append(entry)
        if len(items) >= 30:
            break
    return items


def _hours(pages: list[dict]) -> list[str]:
    for p in pages:
        for node in p["ld"]:
            oh = node.get("openingHours") if isinstance(node, dict) else None
            if oh:
                return oh if isinstance(oh, list) else [oh]
    out = []
    for p in pages:
        for ln in p["lines"]:
            if HOURS_LINE.search(ln) and len(ln) < 120 and ln not in out:
                out.append(ln)
    return out[:8]


async def crawl_restaurant(fetcher: Fetcher, url: str) -> dict:
    facts: dict = {"reachable": False, "url": url}
    try:
        r = await fetcher.request(url)
    except Exception as ex:  # noqa: BLE001
        log.info("nicht erreichbar %s: %s", url, ex)
        return facts
    if r is None or r.status_code >= 400 or "html" not in r.headers.get("content-type", "html"):
        return facts
    base = str(r.url)
    home = parse_page(r.text, base)
    facts.update(reachable=True, final_url=base, https=base.startswith("https://"))
    host = urlsplit(base).hostname
    want = {"menu": re.compile(r"\bmenus?\b|food|dinner|carta", re.I), "about": re.compile(r"about|story|chef|our", re.I)}
    targets: dict[str, str] = {}
    pdf_menu = None
    for text, href in home["links"]:
        for key, rx in want.items():
            if key in targets or not href or not (rx.search(text) or rx.search(urlsplit(href).path)):
                continue
            if key == "menu" and href.lower().split("?")[0].endswith(".pdf"):
                pdf_menu = href
                continue
            if urlsplit(href).hostname == host:
                targets[key] = href
    pages = [home]
    sub = {}
    for key, u in targets.items():
        try:
            rr = await fetcher.request(u)
        except Exception:  # noqa: BLE001
            continue
        if rr is not None and rr.status_code < 400 and "html" in rr.headers.get("content-type", "html"):
            sub[key] = parse_page(rr.text, str(rr.url))
            pages.append(sub[key])
    menu_src = sub.get("menu") or home
    socials = sorted({h for _, h in home["links"] if re.search(r"instagram\.com|facebook\.com|tiktok\.com", h or "")})
    booking_links = sorted({h for t, h in home["links"] + [l for p in sub.values() for l in p["links"]]
                            if h and (BOOK_RX.search(t or "") or BOOK_RX.search(urlsplit(h).path + urlsplit(h).netloc))})
    years = [int(y) for y in re.findall(r"(?:©|copyright)\s*(?:\d{4}\s*[-–]\s*)?(\d{4})", " ".join(home["lines"][-40:]), re.I)]
    imgs, seen = [], set()
    for p in [home] + list(sub.values()):
        for im in ([{"url": p["og_image"], "alt": "social share image"}] if p["og_image"] else []) + p["images"]:
            if im["url"] not in seen:
                seen.add(im["url"])
                imgs.append(im)
    about = (sub.get("about") or home)["paras"][:4]
    facts.update(
        title=home["title"], description=home["description"], logo=home["logo"],
        headings=[h for h in home["headings"] if len(h) < 90][:12],
        about=about, menu_items=_menu_items(menu_src["lines"]), menu_pdf=pdf_menu,
        menu_page=targets.get("menu"), hours=_hours(pages), socials=socials[:4], images=imgs[:10],
        copyright_year=max(years) if years else None, booking_links=booking_links[:5],
        has_schema=any(isinstance(n, dict) and "Restaurant" in str(n.get("@type")) for n in home["ld"]),
    )
    return facts


async def brand_colors(urls: list[str], user_agent: str, executable_path: str | None = None) -> dict[str, dict]:
    from playwright.async_api import async_playwright

    from leadagent.design.extract import extract_design
    from leadagent.net.http import DomainRateLimiter, RobotsCache
    import httpx

    out: dict[str, dict] = {}
    limiter = DomainRateLimiter(1.0)
    async with httpx.AsyncClient(headers={"User-Agent": user_agent}, follow_redirects=True, timeout=20) as client, \
            async_playwright() as pw:
        robots = RobotsCache(client, limiter, user_agent)
        browser = await pw.chromium.launch(executable_path=executable_path or None)
        sem = asyncio.Semaphore(4)

        async def one(u):
            async with sem:
                try:
                    d = await asyncio.wait_for(extract_design(browser, u, user_agent, limiter, robots), 60)
                except Exception:  # noqa: BLE001
                    d = None
                if d:
                    out[u] = {"brand": d.get("brand"), "fonts": d.get("fonts"), "notes": d.get("notes")}
        await asyncio.gather(*(one(u) for u in urls))
        await browser.close()
    return out


# --- Befunde & Texte --------------------------------------------------------------
def tools_of(row: dict) -> list[str]:
    return [t.strip() for t in (row.get("Reservation Tool") or "").split(",") if t.strip() and t.strip() != "none"]


def findings(row: dict, f: dict) -> list[dict]:
    """Konkrete, überprüfbare Punkte (englisch) – für E-Mail-Aufhänger und den Base44-Prompt."""
    out = []
    tools = tools_of(row)
    if not row.get("Website URL"):
        out.append({"id": "no_site", "hook": "you don't have a website of your own, so people searching Google for "
                                             f"{(row.get('Category') or 'food').split(',')[0].lower()} near "
                                             f"{row.get('City')} don't find you"})
    elif not f.get("reachable"):
        out.append({"id": "down", "hook": "your website didn't load when I tried it today"})
    if row.get("Website URL") and f.get("reachable") and not tools and not f.get("booking_links"):
        out.append({"id": "no_booking", "hook": "there's no way to book a table on your website – after hours, "
                                               "guests can only call or go somewhere else"})
    for t in tools:
        out.append({"id": "tool_fee", "hook": f"you take reservations through {t} – {TOOL_FEES.get(t, 'a separate platform')}"})
        break
    if f.get("menu_pdf"):
        out.append({"id": "menu_pdf", "hook": "your menu is a PDF – hard to read on a phone and invisible to Google"})
    if f.get("reachable") and not f.get("https"):
        out.append({"id": "no_https", "hook": "browsers show your site as \"Not secure\" (no HTTPS)"})
    yr = f.get("copyright_year")
    if yr and yr <= date.today().year - 3:
        out.append({"id": "old", "hook": f"the footer still says © {yr}, so it looks unmaintained"})
    return out


CUISINES = ["Cuban", "Italian", "Mexican", "Seafood", "Sushi", "Japanese", "Thai", "Vietnamese", "Greek",
            "Mediterranean", "Steakhouse", "French", "Spanish", "Peruvian", "Argentinian", "Colombian", "Venezuelan",
            "Caribbean", "Indian", "Chinese", "Korean", "Lebanese", "Brazilian", "Southern", "BBQ", "Pizza", "Brunch",
            "Café", "Bistro", "American"]


def guess_cuisine(name: str, f: dict) -> str:
    """Küche aus Name, Titel und Beschreibung der Website, wenn OSM nur «Restaurant» liefert."""
    text = " ".join([name, f.get("title") or "", f.get("description") or ""] + (f.get("headings") or [])[:6]).lower()
    hit = next((c for c in CUISINES if c.lower().rstrip("é") in text.replace("é", "e")), None)
    return hit or "restaurant"


def _bul(items) -> str:
    return "\n".join(f"- {x}" for x in items if x) or "- (not found – leave a clearly marked placeholder)"


def base44_prompt(row: dict, f: dict, design: dict | None, sender: str = "{{YOUR_NAME}}") -> str:
    name, city = row["Name"].strip(), row.get("City") or ""
    cat = (row.get("Category") or "Restaurant").replace("Restaurant", "").strip(", ") or guess_cuisine(name, f)
    brand = (design or {}).get("brand")
    imgs = f.get("images") or []
    premium = any(w in (name + cat).lower() for w in ("steak", "fine dining", "brasserie", "sushi", "omakase", "prime"))
    style = ("dark, elegant and editorial: deep charcoal background, brass/gold accent, Cormorant Garamond headings, "
             "Inter body, generous spacing, large photography" if premium else
             "warm, inviting and appetizing: cream/off-white background, deep brand color, amber accent, Fraunces "
             "headings, Inter body, rounded 12px corners, food photography front and center")
    parts = [
        f"Build a modern, mobile-first marketing website for the restaurant «{name}» in {city}, Florida "
        f"({cat}). This is a one-shot build: create the complete site in this single response.",
        "IMPORTANT SCOPE: public website only. No login, no user accounts, no admin dashboard, no payments. "
        "The only data entity is «Enquiry» (name, email, phone, date, party size, message, type: private event / "
        "catering / general) for the enquiry form.",
        f"Add a slim, dismissible top banner: «Concept preview prepared for {name} by {sender} – not the "
        "restaurant's official website.»",
        "## Real business facts (use exactly; never invent reviews, awards, prices or press)",
        _bul([f"Name: {name}", f"Cuisine: {cat}", f"Address: {row.get('Address') or city + ', FL'}",
              f"Phone: {row.get('Phone') or '(placeholder)'}", f"Email: {row.get('Email')}",
              f"Google Maps: {row.get('Google Maps Link')}",
              f"Current website: {row.get('Website URL') or 'none'}"]
             + [f"Social: {s}" for s in f.get("socials") or []]),
    ]
    if f.get("description") or f.get("about"):
        parts += ["## Their own words (rewrite into short, warm copy – keep the facts)",
                  _bul(([f.get("description")] if f.get("description") else []) + (f.get("about") or [])[:3])]
    if f.get("headings"):
        parts += ["## Headlines/sections on their current site (reuse what fits)", _bul(f["headings"][:10])]
    if f.get("menu_items"):
        parts += ["## Menu items with prices from their current site (build the Menu page from these; group into "
                  "sensible categories; add «Full menu & current prices: ask your server»)", _bul(f["menu_items"][:30])]
    else:
        parts += ["## Menu", "Menu items were not readable from their site. Create the menu page with 3 categories and "
                  "clearly marked placeholders like «[Dish name] – [price]» (no invented dishes)."]
    if f.get("hours"):
        parts += ["## Opening hours", _bul(f["hours"])]
    if imgs:
        parts += ["## Photos (their own images – use these URLs directly as <img> sources; hero = first suitable "
                  "food or dining-room photo)", _bul(f"{i['url']}" + (f" ({i['alt']})" if i.get("alt") else "")
                                                     for i in imgs[:8])]
    else:
        parts += ["## Photos", "No usable photos found. Use tasteful AI-generated food/ambience images that match "
                  f"{cat} cuisine and label them «sample photo»."]
    if f.get("logo"):
        parts.append(f"Logo: {f['logo']}")
    parts += [
        "## Design",
        _bul([f"Style: {style}",
              f"Primary brand color: {brand} (keep it – recognition; ensure 4.5:1 contrast for text on it)" if brand
              else "Primary color: derive a deep, appetizing tone that fits the cuisine",
              "Typography: large serif headlines, readable 17px body text",
              "No generic template look: asymmetric hero, real photos, short punchy copy in the owner's voice"]),
        "## Pages & sections",
        "Single long homepage with sticky header and anchor navigation (Menu · Reserve · Private Events · Visit), plus "
        "a separate Menu page:",
        "\n".join(f"{i}. {s}" for i, s in enumerate([
            f"Hero: best photo, headline that names the cuisine and neighborhood (e.g. «{cat.title()} in {city}»), "
            "primary button «Reserve a Table», secondary «View Menu», phone number",
            "Trust strip: «Family-owned» / years open / Google rating as placeholders [★ x.x · xxx reviews]",
            "Signature dishes: 3–6 cards with photo, name, short description, price (from the menu list)",
            "Our story: 2 short paragraphs from their own words + photo",
            "Ambience gallery (photos grid, lightbox)",
            "Reservations section with a booking widget (see below)",
            "Private events & catering with the Enquiry form",
            "Reviews: 3 placeholder cards «[Google review – name, ★★★★★]»",
            "Visit us: address, embedded Google map, opening hours with an «Open now / Closed» badge, parking note",
            "FAQ: parking, dress code, allergies/dietary, kids, groups of 8+, takeout",
            "Footer: address, phone, email, hours, socials, «Reserve a Table» button",
        ], 1)),
        "## Reservations (powered by Resev.it) – make this feel real",
        _bul(["Every «Reserve a Table» button opens a booking modal: date picker, time slots (from opening hours), "
              "party size 1–12, name, phone, email, special requests, «Confirm reservation» button.",
              "Under the button: small text «Reservations powered by Resev.it» and «Parties of 8+ may require a deposit.»",
              "On submit show a confirmation screen («You're booked! A confirmation is on its way.»). Do NOT store or "
              "send the data – this is a preview; leave a code comment where the real Resev.it booking link goes.",
              "Also add a floating «Order Takeout» button (opens a simple modal: «Online ordering coming soon – call "
              "us»), and a WhatsApp/Instagram «Message us» link if socials exist."]),
        "## Mobile",
        _bul(["Sticky bottom bar on phones: Call · Reserve · Menu (always visible)", "Tap targets ≥ 44px, no "
              "horizontal scrolling, fast loading (lazy-load images)"]),
        "## SEO & accessibility",
        _bul([f"Page title: «{name} – {cat.title()} in {city}, FL | Reserve a Table»",
              "Meta description with cuisine + neighborhood; one H1; alt text on every image",
              "Schema.org Restaurant JSON-LD (name, address, telephone, servesCuisine, acceptsReservations: true, menu "
              "URL, openingHours) – no fake ratings",
              "WCAG 2.1 AA: contrast, keyboard navigation, visible focus states, menu as real text (not images)"]),
    ]
    return "\n\n".join(p for p in parts if p) + "\n"


def emails(row: dict, fs: list[dict]) -> dict:
    name = row["Name"].strip()
    short = re.sub(r"\s*[-–(].*$", "", name)
    # "Website lädt nicht" kann an robots.txt/Netz auf unserer Seite liegen – nie als Behauptung in die Mail
    hooks = [x["hook"] for x in fs if x["id"] != "down"]
    top = hooks[0] if hooks else ("your website could be bringing in a lot more direct reservations"
                                  if row.get("Website URL") else "you don't have a website of your own yet")
    has_tool = any(x["id"] == "tool_fee" for x in fs)
    pitch = ("all of that (plus phone answering and takeout) in one app" if has_tool else
             "guests can book 24/7, and an AI host answers the phone when you're slammed")
    footer = ("\n\n—\n{{YOUR_NAME}}\n{{YOUR_BUSINESS_NAME}} · {{YOUR_POSTAL_ADDRESS}}\n"
              "If you'd rather not get emails from me, just reply \"no\" and I won't write again.")
    first = (f"Hi {short} team,\n\n"
             f"I was looking at {name} online and noticed that {top}.\n\n"
             f"So I built you a free concept of a new website – with your own menu, photos and a \"Reserve a Table\" "
             f"button on every page:\n\n{{{{DEMO_LINK}}}}\n\n"
             f"No strings attached. If you like it, I can make it your real site and connect it to Resev.it, so "
             f"{pitch}.\n\nWould you like me to walk you through it in 10 minutes?" + footer)
    second = (f"Hi again,\n\njust making sure this didn't get buried – the concept site for {short} is still live "
              f"here: {{{{DEMO_LINK}}}}\n\n"
              + (f"One more thing I noticed: {hooks[1]}.\n\n" if len(hooks) > 1 else "")
              + "Happy to adjust anything – colors, photos, menu. Worth a quick look?" + footer)
    third = (f"Hi {short} team,\n\nlast note from me. The preview stays online for another week: {{{{DEMO_LINK}}}}\n\n"
             "If timing is bad, no problem at all – just reply \"later\" and I'll check back in a few months."
             + footer)
    return {
        "to": row.get("Email"),
        "subject": f"I built a new website concept for {short}",
        "subject_followup": f"Re: I built a new website concept for {short}",
        "first": first, "followup_1": second, "followup_2": third,
    }


async def build_pack(rows: list[dict], user_agent: str, interval: float = 1.0, with_design: bool = True,
                     cache_file: Path | None = None, executable_path: str | None = None) -> list[dict]:
    cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file and cache_file.exists() else {}
    fetcher = Fetcher(user_agent, interval=interval)
    sem = asyncio.Semaphore(10)

    async def one(row):
        u = row.get("Website URL")
        if u and (u not in cache or (cache[u].get("reachable") and "booking_links" not in cache[u])):
            design = (cache.get(u) or {}).get("design")
            async with sem:
                cache[u] = await crawl_restaurant(fetcher, u)
            if design is not None:
                cache[u]["design"] = design

    try:
        await asyncio.gather(*(one(r) for r in rows))
    finally:
        await fetcher.aclose()
        _save(cache, cache_file)
    if with_design:
        todo = [r["Website URL"] for r in rows if r.get("Website URL") and "design" not in cache.get(r["Website URL"], {})
                and cache.get(r["Website URL"], {}).get("reachable")]
        if todo:
            try:
                got = await brand_colors(todo, user_agent, executable_path)
            except Exception as ex:  # noqa: BLE001 – ohne Browser geht es auch, nur ohne Markenfarbe
                log.warning("Markenfarben nicht ausgelesen: %s", ex)
                got = None
            if got is not None:
                for u in todo:
                    cache[u]["design"] = got.get(u)
                _save(cache, cache_file)
    pack = []
    for row in rows:
        f = cache.get(row.get("Website URL") or "", {}) if row.get("Website URL") else {}
        prio, why = priority(row)
        fs = findings(row, f)
        pack.append({
            "name": row["Name"].strip(), "slug": slug(row["Name"]), "city": row.get("City"),
            "category": row.get("Category"), "email": row.get("Email"), "phone": row.get("Phone"),
            "website": row.get("Website URL"), "maps": row.get("Google Maps Link"),
            "tools": tools_of(row), "priority": prio, "priority_why": why,
            "findings": [x["hook"] for x in fs],
            "scraped": {k: f.get(k) for k in ("reachable", "menu_items", "hours", "images", "menu_pdf")} if f else {},
            "brand": ((f.get("design") or {}).get("brand")) if f else None,
            "prompt": base44_prompt(row, f, f.get("design") if f else None),
            "emails": emails(row, fs),
        })
    order = {"A": 0, "B": 1, "C": 2}
    pack.sort(key=lambda p: (order[p["priority"]], -len(p["scraped"].get("menu_items") or []),
                             -len(p["scraped"].get("images") or [])))
    return pack


def _save(cache: dict, cache_file: Path | None) -> None:
    if cache_file:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps(cache), encoding="utf-8")


def rows_from_file(path: Path) -> list[dict]:
    """CSV (Kopfzeile wie im Google Sheet) oder JSON (Liste von Zeilen inkl. Kopf, wie die Sheets-API liefert)."""
    import csv

    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        data = data.get("values", data) if isinstance(data, dict) else data
        head, *body = data
        return [dict(zip(head, r + [""] * (len(head) - len(r)))) for r in body]
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def write_pack(pack: list[dict], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "prompts").mkdir(exist_ok=True)
    for p in pack:
        (out_dir / "prompts" / f"{p['priority']}-{p['slug']}.md").write_text(p["prompt"], encoding="utf-8")
    path = out_dir / "base44_pack.json"
    path.write_text(json.dumps(pack, ensure_ascii=False, indent=1), encoding="utf-8")
    return path
