"""Prüft, ob eine Firma "ohne Website" (laut Quelle) nicht doch eine hat.

OpenStreetMap kennt oft keine Website, obwohl es eine gibt. Wir leiten aus dem Firmennamen
naheliegende Domains ab und rufen jeweils die Startseite einmal auf (robots.txt + Rate-Limit).
Treffer nur bei klarer Evidenz: Telefonnummer der Firma auf der Seite, oder der unverwechselbare
Namensteil im Seitentitel. Geparkte/zum Verkauf stehende Domains zählen nicht.
"""

from __future__ import annotations

import asyncio
import logging
import re

import httpx

from leadagent.checks.parse import _visible_text
from leadagent.db import DB
from leadagent.discovery.dedupe import normalize_domain
from leadagent.net.http import Fetcher, RobotsUnavailable
from leadagent.util import norm

log = logging.getLogger(__name__)

GENERIC = {"clinica", "clinicas", "dental", "dentales", "dentista", "dentistas", "centro", "de", "del", "la", "el",
           "y", "los", "las", "estetica", "belleza", "salud", "dr", "dra", "doctor", "doctora", "odontologia",
           "odontologica", "fisioterapia", "fisio", "inmobiliaria", "sl", "slp", "slu", "sa", "cb", "e", "i",
           "en", "valencia", "medicina", "medica", "policlinica", "estudio", "gabinete", "consulta", "taller",
           "hotel", "academia", "gestoria", "asesoria", "reformas", "and", "&"}
PARKED = re.compile(r"domain (is )?for sale|dominio (est[aá] )?en venta|this domain|buy this domain|parked|"
                    r"sedo|dan\.com|hostinger.*coming soon|under construction|en construcci[oó]n|"
                    r"cuenta suspendida|account suspended", re.I)
TLDS = (".es", ".com")


def candidate_domains(name: str, max_n: int = 8) -> list[str]:
    tokens = [t for t in re.sub(r"[^a-z0-9 ]", " ", norm(name)).split() if t]
    distinct = [t for t in tokens if t not in GENERIC]
    labels: list[str] = []
    for parts in (tokens, distinct, ["clinica"] + distinct, ["clinica", "dental"] + distinct):
        if not parts:
            continue
        for joined in ("".join(parts), "-".join(parts)):
            if 6 <= len(joined) <= 40 and joined not in labels:
                labels.append(joined)
    return [f"{lab}{tld}" for lab in labels for tld in TLDS][:max_n]


def evidence(html: str, name: str, phone_e164: str | None, places: list[str] | None = None) -> str | None:
    text = _visible_text(html)
    if PARKED.search(text[:3000]):
        return None
    digits = re.sub(r"\D", "", text)
    if phone_e164 and phone_e164[-9:] in digits:
        return "phone"
    title = norm(re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S).group(1)) if re.search(
        r"<title[^>]*>(.*?)</title>", html, re.I | re.S) else ""
    distinct = [t for t in re.sub(r"[^a-z0-9 ]", " ", norm(name)).split() if t not in GENERIC and len(t) >= 5]
    # Name allein ist zu schwach (gleichnamige Firmen in anderen Städten): Ort oder PLZ muss auch passen
    text_n = norm(text)
    local = any(p and norm(p) in text_n for p in (places or []))
    if distinct and all(t in title for t in distinct) and local:
        return "name_and_place"
    return None


async def find_website(fetcher: Fetcher, biz: dict) -> tuple[str, str] | None:
    for dom in candidate_domains(biz.get("name") or ""):
        for url in (f"https://www.{dom}/", f"https://{dom}/"):
            try:
                r = await fetcher.request(url)
            except (httpx.HTTPError, RobotsUnavailable):
                continue
            if r is None or r.status_code >= 400 or "html" not in r.headers.get("content-type", "html"):
                continue
            places = [biz.get("postal_code"), biz.get("city"), biz.get("stadt")]
            ev = evidence(r.text, biz.get("name") or "", biz.get("phone_e164"), [p for p in places if p])
            if ev:
                return str(r.url), ev
            break  # Domain existiert, gehört aber offenbar nicht zur Firma
    return None


async def verify_no_website(db: DB, user_agent: str, interval: float = 1.0, concurrency: int = 4) -> dict:
    # Nur Firmen mit Telefon – ohne Telefon sind sie ohnehin kein Lead
    rows = db.query("opt_out=0 AND website_kind='none' AND phone_e164 IS NOT NULL "
                    "AND (notes IS NULL OR notes NOT LIKE '%web-check%')")
    fetcher = Fetcher(user_agent, interval, 12.0)
    sem = asyncio.Semaphore(concurrency)
    stats = {"checked": 0, "found": 0}

    async def one(b: dict):
        async with sem:
            hit = await find_website(fetcher, b)
            stats["checked"] += 1
            note = ((b.get("notes") or "") + " web-check").strip()
            if hit:
                url, ev = hit
                stats["found"] += 1
                log.info("Website gefunden für %s: %s (%s)", b["name"], url, ev)
                db.update_business(b["id"], {"website": url, "domain": normalize_domain(url), "website_kind": "own",
                                             "audit_status": "pending", "score_status": "pending", "segment": None,
                                             "segment_reason": "Website gefunden, Audit ausstehend",
                                             "notes": note + f" (gefunden: {ev})"})
            else:
                db.update_business(b["id"], {"notes": note})

    try:
        await asyncio.gather(*(one(b) for b in rows))
    finally:
        await fetcher.aclose()
    return stats
