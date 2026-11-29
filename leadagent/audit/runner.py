"""Audit-Stufe: sammelt pro Website einen Snapshot (Rohdaten). Die Bewertung passiert erst in `score`.

So können Gewichte und Checks angepasst werden, ohne erneut zu crawlen.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import httpx
from playwright.async_api import Error as PlaywrightError

from leadagent.audit.browser import BrowserAuditor
from leadagent.audit.pagespeed import PSIBackend, run_both
from leadagent.checks.parse import ParsedSite, _visible_text
from leadagent.config import AppConfig, Settings
from leadagent.db import DB, now_iso, search_filter
from leadagent.net.http import Fetcher, RobotsUnavailable
from leadagent.signals.contacts import collect_page_emails, is_business_email
from leadagent.util import slugify

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 3

TAX_ID_RE = re.compile(
    r"(?<![A-Z0-9])([A-HJ-NP-SUVW][\s-]?\d{7}[\s-]?[0-9A-J]|\d{8}[\s-]?[A-Z]|[XYZ][\s-]?\d{7}[\s-]?[A-Z])(?![A-Z0-9])"
)


def has_tax_id(text: str) -> bool:
    """Enthält der Text eine NIF/CIF/NIE? (Der Wert selbst wird nie gespeichert.)"""
    t = re.sub(r"(?<=\d)\.(?=\d)", "", text.upper())
    return bool(TAX_ID_RE.search(t))


def legal_mentions(text: str) -> dict:
    """Deckt eine Rechtsseite auch andere Pflichtinhalte ab? (kombinierte Seiten sind üblich)"""
    t = text.lower()
    return {
        "mentions_aviso": bool(re.search(r"aviso legal|ley 34/2002|lssi|datos identificativos|titular del (sitio|dominio|web)", t)),
        "mentions_privacy": bool(re.search(r"protecci[oó]n de datos|rgpd|2016/679|responsable del tratamiento", t)),
        "mentions_cookie_policy": bool(re.search(r"pol[ií]tica de cookies|uso de cookies|qu[eé] son las cookies", t)),
    }


def _swap_scheme(url: str, scheme: str) -> str:
    p = urlsplit(url)
    return urlunsplit((scheme, p.netloc, p.path or "/", p.query, ""))


async def check_tls(fetcher: Fetcher, url: str) -> dict:
    """Prüft, ob die Domain per HTTPS mit gültigem Zertifikat erreichbar ist."""
    https_url = _swap_scheme(url, "https")
    https_url = urlunsplit(urlsplit(https_url)._replace(path="/", query=""))
    await fetcher.limiter.wait(https_url)
    try:
        await fetcher.client.head(https_url)
        return {"https_reachable": True, "ssl_valid": True, "ssl_error": None}
    except httpx.ConnectError as e:
        msg = str(e)
        # Nur echte Zertifikatsprobleme zählen als "ungültig". WRONG_VERSION_NUMBER o. Ä. heißt:
        # auf Port 443 spricht gar kein TLS -> schlicht kein HTTPS.
        if re.search(r"CERTIFICATE|HOSTNAME|EXPIRED|SELF.SIGNED", msg.upper()):
            return {"https_reachable": True, "ssl_valid": False, "ssl_error": msg[:200]}
        return {"https_reachable": False, "ssl_valid": None, "ssl_error": msg[:200]}
    except httpx.HTTPError as e:
        return {"https_reachable": False, "ssl_valid": None, "ssl_error": str(e)[:200]}


async def fetch_page(fetcher: Fetcher, url: str) -> dict:
    try:
        r = await fetcher.request(url)
    except (httpx.HTTPError, RobotsUnavailable) as e:
        return {"url": url, "status": None, "error": str(e)[:200], "html": ""}
    if r is None:
        return {"url": url, "status": "robots", "html": ""}
    ctype = r.headers.get("content-type", "")
    html = r.text if "html" in ctype or not ctype else ""
    return {"url": str(r.url), "status": r.status_code, "html": html}


async def check_links(fetcher: Fetcher, urls: list[str]) -> dict:
    broken = []
    checked = 0
    for url in urls:
        try:
            r = await fetcher.request(url, "HEAD")
            if r is not None and r.status_code in (403, 405, 501):
                r = await fetcher.request(url, "GET")
        except RobotsUnavailable:
            continue  # Unterseite gerade nicht erreichbar -> nicht als kaputter Link werten
        except httpx.HTTPError:
            broken.append({"url": url, "status": "error"})
            checked += 1
            continue
        if r is None:
            continue
        checked += 1
        if r.status_code >= 400:
            broken.append({"url": url, "status": r.status_code})
    return {"checked": checked, "broken": broken}


class AuditRunner:
    def __init__(self, db: DB, cfg: AppConfig, settings: Settings, psi: PSIBackend | None):
        self.db = db
        self.cfg = cfg
        self.settings = settings
        self.psi = psi
        self.fetcher = Fetcher(settings.user_agent, settings.request_interval_seconds,
                               settings.request_timeout_seconds)

    async def audit_one(self, biz: dict, browser: BrowserAuditor) -> dict:
        url = biz["website"]
        if not url.startswith(("http://", "https://")):
            url = "http://" + url
        slug = f"{biz['id']}-{slugify(biz.get('name') or biz.get('domain') or 'web', 40)}"
        snap: dict = {"business_id": biz["id"], "url": url, "errors": [], "audited_at": now_iso()}

        if not await self.fetcher.robots.allowed(url):
            snap["robots_allowed"] = False
            return snap
        snap["robots_allowed"] = True

        psi_task = asyncio.create_task(run_both(self.psi, url))
        try:
            snap["https"] = await check_tls(self.fetcher, url)
            try:
                cap = await browser.capture(url, self.settings.screenshots_dir, slug)
            except PlaywrightError as first_err:
                alt = _swap_scheme(url, "http" if url.startswith("https") else "https")
                log.info("%s lädt nicht (%s), versuche %s", url, str(first_err)[:80], alt)
                try:
                    cap = await browser.capture(alt, self.settings.screenshots_dir, slug)
                except PlaywrightError as e:
                    snap["unreachable"] = True
                    snap["errors"].append(str(e)[:300])
                    return snap
            snap.update(
                final_url=cap["final_url"], status=cap["status"], home_html=cap["html"],
                cookies=cap["cookies"], banner=cap["banner"], resources=cap["resources"],
                mobile=cap["mobile"],
                headers={k: v for k, v in cap["headers"].items()
                         if k in ("server", "x-powered-by", "content-type", "x-generator")},
                screenshots={"desktop": cap.get("screenshot_desktop"), "mobile": cap.get("screenshot_mobile")},
            )
            snap["https"]["final_is_https"] = cap["final_url"].startswith("https://")
            if cap["status"] and cap["status"] >= 400:
                snap["errors"].append(f"Startseite HTTP {cap['status']}")

            parsed = ParsedSite(cap["html"], cap["final_url"])
            snap["pages"], snap["legal"] = {}, {}
            for kind in ("contact", "aviso", "privacy", "cookies"):
                link = parsed.find_legal_link(kind)
                if not link:
                    snap["legal"][kind] = None
                    continue
                page = await fetch_page(self.fetcher, link)
                if kind == "contact":
                    snap["pages"]["contact"] = page
                text = _visible_text(page["html"]) if page["html"] else ""
                snap["legal"][kind] = {
                    "url": page["url"], "status": page["status"],
                    "ok": page["status"] == "robots" or (isinstance(page["status"], int) and page["status"] < 400),
                    "has_tax_id": has_tax_id(text),
                    "mentions_cookies": ("cookie" in text.lower()) if kind == "privacy" else None,
                    **legal_mentions(text),
                    "text_len": len(text),
                    # Nur allgemeine Firmenadressen behalten – persönliche werden gar nicht gespeichert
                    "emails": [e for e in collect_page_emails(page["html"])
                               if is_business_email(e, parsed.domain, biz.get("name"))],
                }
            max_links = int(self.cfg.scoring["weakness"]["thresholds"]["broken_links_max_checked"])
            snap["broken_links"] = await check_links(self.fetcher, parsed.internal_links()[:max_links])
        finally:
            snap["psi"] = await psi_task
        return snap

    def _cache_path(self, domain: str | None) -> Path | None:
        if not domain:
            return None
        safe = re.sub(r"[^a-z0-9.-]", "_", domain.lower())
        return self.settings.cache_dir / "snapshots" / f"{safe}.json"

    def cached_snapshot(self, biz: dict) -> dict | None:
        """Frischer Snapshot derselben Domain (auch von einem anderen Agenten) -> kein erneuter Besuch."""
        from datetime import datetime, timedelta, timezone

        path = self._cache_path(biz.get("domain"))
        if not path or not path.exists():
            return None
        try:
            snap = json.loads(path.read_text(encoding="utf-8"))
            age = datetime.now(timezone.utc) - datetime.fromisoformat(snap["audited_at"])
        except (OSError, ValueError, KeyError):
            return None
        if age > timedelta(days=self.settings.snapshot_cache_days) or snap.get("unreachable"):
            return None
        return {**snap, "business_id": biz["id"], "from_cache": True}

    def _save_snapshot(self, biz_id: int, snap: dict, domain: str | None = None) -> Path:
        path = self.settings.snapshots_dir / f"{biz_id}.json"
        # Kaputte Emojis (einzelne Surrogate) aus fremdem HTML würden das Schreiben abbrechen
        text = json.dumps(snap, ensure_ascii=False).encode("utf-8", "replace").decode("utf-8")
        path.write_text(text, encoding="utf-8")
        cache = self._cache_path(domain)
        if cache and not snap.get("from_cache") and snap.get("robots_allowed", True) and not snap.get("unreachable"):
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(text, encoding="utf-8")
        return path

    async def _run_one(self, biz: dict, browser: BrowserAuditor, sem: asyncio.Semaphore) -> str:
        async with sem:
            snap = None if getattr(self, "force", False) else self.cached_snapshot(biz)
            if snap:
                log.info("Audit #%s %s: aus Cache übernommen", biz["id"], biz["name"])
            else:
                log.info("Audit #%s %s (%s)", biz["id"], biz["name"], biz["website"])
            try:
                snap = snap or await self.audit_one(biz, browser)
            except Exception as e:  # ein kaputter Lead darf den Lauf nicht abbrechen
                log.exception("Audit #%s fehlgeschlagen", biz["id"])
                self.db.update_business(biz["id"], {
                    "audit_status": "error", "audit_error": str(e)[:500],
                    "audit_attempts": (biz.get("audit_attempts") or 0) + 1,
                })
                return "error"
            path = self._save_snapshot(biz["id"], snap, biz.get("domain"))
            fields = {"snapshot_path": str(path), "audited_at": snap["audited_at"],
                      "audit_attempts": (biz.get("audit_attempts") or 0) + 1, "audit_error": None,
                      "score_status": "pending"}
            if not snap.get("robots_allowed", True):
                fields["audit_status"] = "skipped_robots"
            elif snap.get("unreachable"):
                fields.update(audit_status="done", website_kind="broken",
                              audit_error="; ".join(snap["errors"])[:500])
            else:
                fields.update(audit_status="done",
                              screenshot_desktop=(snap.get("screenshots") or {}).get("desktop"),
                              screenshot_mobile=(snap.get("screenshots") or {}).get("mobile"))
            self.db.update_business(biz["id"], fields)
            return fields["audit_status"]

    def pending(self, branche: str | None, stadt: str | None, force: bool,
                segments: list[str] | None = None) -> list[dict]:
        where, params = search_filter(branche, stadt)
        if segments:
            where += f" AND segment IN ({','.join('?' * len(segments))})"
            params += segments
        where += " AND website_kind IN ('own','broken') AND website IS NOT NULL"
        if not force:
            where += " AND (audit_status='pending' OR (audit_status='error' AND audit_attempts < ?))"
            params.append(MAX_ATTEMPTS)
        rows = self.db.query(where, params)
        focus = self.cfg.scoring.get("focus_industries") or []
        if focus:  # nur Fokus-Branchen auditieren
            rows = [r for r in rows if self.cfg.industry_key(r.get("branche"), r.get("primary_type"), r.get("types")) in focus]
        return rows

    async def run(self, branche: str | None = None, stadt: str | None = None, force: bool = False,
                  limit: int | None = None, segments: list[str] | None = None) -> dict:
        self.force = force
        todo = self.pending(branche, stadt, force, segments)
        if limit:
            todo = todo[:limit]
        stats: dict[str, int] = {}
        if not todo:
            log.info("Keine offenen Audits.")
            return stats
        if self.psi is None:
            log.warning("PageSpeed ist deaktiviert oder ohne Key – PSI-Checks entfallen.")
        sem = asyncio.Semaphore(max(1, self.settings.audit_concurrency))
        try:
            async with BrowserAuditor(self.settings.user_agent, self.fetcher.limiter,
                                      self.settings.chromium_executable_path) as browser:
                results = await asyncio.gather(*(self._run_one(b, browser, sem) for b in todo))
        finally:
            await self.fetcher.aclose()
        for r in results:
            stats[r] = stats.get(r, 0) + 1
        log.info("Audit fertig: %s", stats)
        return stats
