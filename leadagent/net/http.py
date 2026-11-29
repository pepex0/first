"""HTTP-Zugriff auf Firmenwebsites: eigener User-Agent, robots.txt, max. 1 Request/s pro Domain."""

from __future__ import annotations

import asyncio
import logging
import time
from collections import defaultdict
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from leadagent.discovery.dedupe import normalize_domain

log = logging.getLogger(__name__)


class DomainRateLimiter:
    """Erzwingt einen Mindestabstand zwischen Requests an dieselbe Domain."""

    def __init__(self, interval: float = 1.0):
        self.interval = interval
        self._locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._last: dict[str, float] = {}

    async def wait(self, url_or_domain: str) -> None:
        domain = normalize_domain(url_or_domain) or url_or_domain
        async with self._locks[domain]:
            delay = self._last.get(domain, 0.0) + self.interval - time.monotonic()
            if delay > 0:
                await asyncio.sleep(delay)
            self._last[domain] = time.monotonic()


class RobotsUnavailable(RuntimeError):
    """robots.txt (und damit vermutlich die ganze Website) gerade nicht erreichbar -> später erneut versuchen."""


class RobotsCache:
    """robots.txt pro Origin. 4xx = alles erlaubt, 5xx = nichts erlaubt (konservativ).
    Netzwerkfehler -> RobotsUnavailable (nicht als "gesperrt" werten, später erneut versuchen)."""

    def __init__(self, client: httpx.AsyncClient, limiter: DomainRateLimiter, user_agent: str):
        self.client = client
        self.limiter = limiter
        self.user_agent = user_agent
        self._cache: dict[str, RobotFileParser | bool] = {}
        self._locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    @staticmethod
    def _origin(url: str) -> str:
        p = urlsplit(url)
        return f"{p.scheme}://{p.netloc}"

    async def allowed(self, url: str) -> bool:
        origin = self._origin(url)
        async with self._locks[origin]:
            if origin not in self._cache:
                self._cache[origin] = await self._load(origin)
        entry = self._cache[origin]
        if entry is None:
            del self._cache[origin]
            raise RobotsUnavailable(f"robots.txt von {origin} nicht erreichbar")
        if isinstance(entry, bool):
            return entry
        return entry.can_fetch(self.user_agent, url)

    async def _load(self, origin: str) -> RobotFileParser | bool | None:
        r = None
        candidates = [origin]
        if origin.startswith("http://"):  # manche Netze erlauben nur HTTPS; gleicher Host
            candidates.append("https://" + origin[len("http://"):])
        for base in candidates:
            for attempt in range(2):
                await self.limiter.wait(origin)
                try:
                    r = await self.client.get(f"{base}/robots.txt")
                    break
                except httpx.ConnectError as e:
                    if "CERTIFICATE" in str(e).upper() or "SSL" in str(e).upper():
                        # Kaputtes Zertifikat: robots.txt trotzdem lesen (nur lesen, kein Inhalt verschickt)
                        try:
                            async with httpx.AsyncClient(verify=False, timeout=self.client.timeout,
                                                         headers=self.client.headers, follow_redirects=True) as ic:
                                r = await ic.get(f"{base}/robots.txt")
                            break
                        except httpx.HTTPError:
                            pass
                    log.info("robots.txt nicht erreichbar (%s): %s", base, e)
                    if "Name or service not known" in str(e):
                        break  # DNS: zweiter Versuch sinnlos, nächste Variante
                    await asyncio.sleep(2)
                except httpx.HTTPError as e:
                    log.info("robots.txt nicht erreichbar (%s): %s", base, e)
                    await asyncio.sleep(2)
            if r is not None:
                break
        if r is None:
            return None
        if r.status_code >= 500:
            return False
        if r.status_code >= 400:
            return True
        rp = RobotFileParser()
        rp.parse(r.text.splitlines())
        return rp


class Fetcher:
    """Höfliche HTTP-Requests: Rate-Limit + robots.txt + ehrlicher User-Agent."""

    def __init__(self, user_agent: str, interval: float = 1.0, timeout: float = 20.0):
        self.user_agent = user_agent
        self.limiter = DomainRateLimiter(interval)
        self.client = httpx.AsyncClient(
            headers={"User-Agent": user_agent, "Accept-Language": "es-ES,es;q=0.9"},
            follow_redirects=True,
            timeout=timeout,
        )
        self.robots = RobotsCache(self.client, self.limiter, user_agent)

    async def request(self, url: str, method: str = "GET") -> httpx.Response | None:
        """None, wenn robots.txt den Abruf verbietet. Netzwerkfehler werden weitergereicht."""
        if not await self.robots.allowed(url):
            log.debug("robots.txt verbietet %s", url)
            return None
        await self.limiter.wait(url)
        try:
            return await self.client.request(method, url)
        except httpx.ConnectError:
            if url.startswith("http://"):  # nur-HTTPS-Netz: gleiche URL per HTTPS versuchen
                return await self.client.request(method, "https://" + url[len("http://"):])
            raise

    async def aclose(self) -> None:
        await self.client.aclose()
