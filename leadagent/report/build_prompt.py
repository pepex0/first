"""Bau-Prompt pro Lead: Claude als „Architekt" (Audit + Struktur), ein KI-Website-Builder
(Base44, Lovable, v0 …) als „Maurer". Der Prompt fasst Dossier, Design-System und – bei Restaurants –
die Resev.it-Anbindung so zusammen, dass er ohne Nacharbeit eingefügt werden kann."""

from __future__ import annotations

import re

from leadagent.util import norm

LANG_NAME = {"es": "Spanish (Spain)", "en": "English (US)"}

# Platzhalter, die nach dem Abschluss durch die echten Resev.it-Links ersetzt werden
RESEVIT_LINKS = {
    "booking": "{{RESEVIT_BOOKING_URL}}",
    "takeout": "{{RESEVIT_TAKEOUT_URL}}",
    "phone": "{{RESEVIT_AI_PHONE_NUMBER}}",
}


NO_SITE_EN = [
    "No own website: guests searching Google for dinner nearby never find it → a fast, professional site on its own domain.",
    "Only social media / directory listings: the platforms control the page and show competitors next to it → own site "
    "with its own menu, photos and prices.",
    "Reservations only by phone during opening hours: late-night and weekend bookings go to the competition → "
    "24/7 online booking plus an AI phone host.",
]


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", norm(name or "lead")).strip("-")[:60] or "lead"


def _bullets(items) -> str:
    return "\n".join(f"- {i}" for i in items if i) or "- (none found)"


def _resevit_block(e: dict) -> str:
    keys = {o["key"] for part in ("start", "month2", "month3", "later") for o in e["upsell"].get(part, [])}
    lines = [
        "## Reservations & app integration (Resev.it) – mandatory",
        f"- Every «Reserve» / «Book a Table» button opens the Resev.it public booking page: {RESEVIT_LINKS['booking']} "
        "(open in the same tab on mobile; on desktop a modal/iframe is fine).",
        "- Show the reservation button in the header, in the hero, in the sticky mobile bar and at the end of the page. "
        "Never more than one thumb-tap away.",
        f"- Phone links (tel:) use {RESEVIT_LINKS['phone']}. This is the AI phone host: it answers 24/7, answers questions "
        "about hours, menu, parking and allergens, and books tables.",
        "- Add a small note near the booking button: «Parties of 8+ and holidays may require a deposit.» "
        "(Resev.it handles deposits.)",
    ]
    if "resevit_takeout" in keys:
        lines.append(f"- «Order Takeout» buttons link to {RESEVIT_LINKS['takeout']} (own ordering, no app commission).")
    if "resevit_inbox" in keys:
        lines.append("- WhatsApp, Instagram and Facebook links go to the restaurant's own accounts; messages land in the "
                     "Resev.it unified inbox where the AI assistant replies. Add a floating «Message us» button.")
    lines.append("- Reviews section: real Google reviews only (placeholders until connected). Add a "
                     "«Leave us a review» link for the post-visit flow.")
    if e.get("booking_tools"):
        lines.append(f"- The current site uses {', '.join(e['booking_tools'])}. Replace it completely with Resev.it.")
    return "\n".join(lines)


def build_prompt(e: dict) -> str:
    sk, nd = e["skeleton"], e["new_design"]
    lang = sk.get("lang", "es")
    t = nd["tokens"]
    restaurant = e.get("industry_key") == "restaurante"
    facts = [
        f"Name: {e['name']}",
        f"Industry: {'Restaurant' if restaurant and lang == 'en' else e['industry']}",
        f"City: {e.get('city') or '–'}",
        f"Address: {e.get('address') or '–'}",
        f"Phone(s): {', '.join(e.get('phones') or []) or '–'}",
        f"Email: {', '.join(e.get('emails') or []) or '–'}",
        f"Current website: {e.get('website') or 'none'}",
    ]
    if e.get("rating"):
        facts.append(f"Google rating: {e['rating']} ({e.get('review_count') or 0} reviews)")
    if e.get("social"):
        facts.append("Social: " + ", ".join(f"{k}: {v}" for k, v in e["social"].items()))
    if e.get("opening_hours"):
        facts.append(f"Opening hours: {e['opening_hours']}")

    if lang == "en" and e.get("website_kind", "none") != "own":
        problems = NO_SITE_EN
    else:
        problems = [f"{m['label']}: {m['detail']}" for m in e.get("missing", [])]
        problems += [f"{p['problem']} → {p['fix']}" for p in e.get("pitch", []) if p.get("fix")]

    if lang == "en":
        legal = ("Privacy Policy and Accessibility Statement pages; meet WCAG 2.1 AA (ADA – restaurant sites in Florida "
                 "are frequent targets of accessibility lawsuits): alt text, contrast, keyboard navigation, no text in images.")
    else:
        legal = ("Aviso legal (LSSI), Política de privacidad y Política de cookies; banner de cookies RGPD con "
                 "rechazo igual de fácil que aceptar, sin cookies antes del consentimiento.")

    parts = [
        f"# Build a website for «{e['name']}»",
        "You are building a complete, production-ready, mobile-first website for a real local business. "
        f"Site language: {LANG_NAME.get(lang, lang)}. Goal: turn visitors into "
        + ("reservations and takeout orders." if restaurant else "calls, bookings and enquiries.")
        + " It must not look like a generic template.",
        "## Business facts (use exactly, do not invent anything else)",
        _bullets(facts),
        "## What is wrong with the current website (fix all of it)",
        _bullets(problems) + ("" if lang == "es" else
                              "\n(Audit notes may be in Spanish or German – write all site copy in English.)"),
        "## Design system",
        _bullets([
            f"Style: {nd['style']}",
            f"Fonts (Google Fonts): headings {nd['fonts']['headings']}, body {nd['fonts']['body']}",
            "Colors: " + ", ".join(f"{k} {v}" for k, v in t.items()),
            f"Border radius: {nd['radius']}px",
            "Components: " + ", ".join(nd.get("components") or []),
            nd.get("rationale", "") if lang == "es" else
            (f"Brand color {nd['brand_source']} taken from the current site (kept for recognition)." if nd.get("brand_kept") else ""),
        ]),
        "## Pages",
        _bullets(sk["pages"]),
        "## Home page sections, in this order",
        "\n".join(f"{i}. {s}" for i, s in enumerate(sk["home"], 1)),
        "## Conversion rules",
        _bullets([
            f"Hero headline idea: «{sk.get('home_title', '')}»; primary button «{sk.get('cta', '')}».",
            f"Sticky bottom bar on mobile with: {' · '.join(sk.get('mobile_bar') or [])}.",
            "Click-to-call everywhere a phone number appears; address links to Google Maps.",
            "Short, concrete copy in the voice of the owner; local references (neighborhood, landmarks).",
            ("Menu as real HTML text with prices and allergen icons (no PDF, no photos of the menu)."
             if restaurant else "Services as separate cards, each with its own call-to-action."),
            "Use clearly labelled photo placeholders like [PHOTO: signature dish close-up] – no stock photos of "
            "other businesses. Never invent reviews, prices, awards or press quotes – use placeholders.",
        ]),
    ]
    if sk.get("services_found"):
        parts += ["## Items found on the current site (reuse)", _bullets(sk["services_found"])]
    if restaurant:
        parts.append(_resevit_block(e))
    parts += [
        "## Technical",
        _bullets([
            "SEO: unique <title> and meta description per page with city + cuisine/service, one H1 per page.",
            "Schema.org JSON-LD: " + ("Restaurant (servesCuisine, acceptsReservations, menu, openingHours, "
                                      "priceRange, aggregateRating only if real)." if restaurant
                                      else "LocalBusiness with address, phone, openingHours."),
            "Fast on mobile: compressed images, lazy loading, no heavy sliders or autoplay video above the fold.",
            legal,
        ]),
    ]
    return "\n\n".join(p for p in parts if p) + "\n"
