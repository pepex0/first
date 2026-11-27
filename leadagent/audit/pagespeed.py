"""PageSpeed Insights API (Lighthouse) – mobil + desktop."""

from __future__ import annotations

import asyncio
import logging
from typing import Protocol

import httpx

log = logging.getLogger(__name__)

PSI_URL = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
CATEGORIES = ["performance", "seo", "accessibility", "best-practices"]


class PSIBackend(Protocol):
    async def run(self, url: str, strategy: str) -> dict | None: ...


def parse_psi(data: dict) -> dict:
    """Rohes PSI-JSON -> kompakte Kennzahlen (Scores 0..100, CWV)."""
    lh = data.get("lighthouseResult", {})
    cats = lh.get("categories", {})
    audits = lh.get("audits", {})

    def score(key: str) -> int | None:
        s = cats.get(key, {}).get("score")
        return None if s is None else round(s * 100)

    def num(key: str) -> float | None:
        return audits.get(key, {}).get("numericValue")

    field = data.get("loadingExperience", {}).get("metrics", {})

    def field_p(key: str) -> float | None:
        return field.get(key, {}).get("percentile")

    return {
        "performance": score("performance"),
        "seo": score("seo"),
        "accessibility": score("accessibility"),
        "best_practices": score("best-practices"),
        "lcp_ms": num("largest-contentful-paint"),
        "cls": num("cumulative-layout-shift"),
        "tbt_ms": num("total-blocking-time"),
        "fcp_ms": num("first-contentful-paint"),
        "field_lcp_ms": field_p("LARGEST_CONTENTFUL_PAINT_MS"),
        "field_inp_ms": field_p("INTERACTION_TO_NEXT_PAINT"),
        "field_cls": field_p("CUMULATIVE_LAYOUT_SHIFT_SCORE"),
    }


class PageSpeedClient:
    def __init__(self, api_key: str, concurrency: int = 4, timeout: float = 120.0):
        self.api_key = api_key
        self.sem = asyncio.Semaphore(concurrency)
        self.client = httpx.AsyncClient(timeout=timeout)

    async def run(self, url: str, strategy: str) -> dict | None:
        params: list[tuple[str, str]] = [("url", url), ("strategy", strategy), ("locale", "es")]
        params += [("category", c) for c in CATEGORIES]
        headers = {"X-Goog-Api-Key": self.api_key} if self.api_key else {}
        async with self.sem:
            for attempt in range(3):
                try:
                    r = await self.client.get(PSI_URL, params=params, headers=headers)
                except httpx.HTTPError as e:
                    log.warning("PSI %s (%s) Netzwerkfehler: %s", url, strategy, e)
                    await asyncio.sleep(5 * (attempt + 1))
                    continue
                if r.status_code == 200:
                    return parse_psi(r.json())
                if r.status_code in (429, 500, 502, 503) and attempt < 2:
                    await asyncio.sleep(10 * (attempt + 1))
                    continue
                log.warning("PSI %s (%s) HTTP %s: %s", url, strategy, r.status_code, r.text[:200])
                return None
        return None

    async def aclose(self) -> None:
        await self.client.aclose()


async def run_both(backend: PSIBackend | None, url: str) -> dict:
    if backend is None:
        return {"mobile": None, "desktop": None}
    mobile, desktop = await asyncio.gather(backend.run(url, "mobile"), backend.run(url, "desktop"))
    return {"mobile": mobile, "desktop": desktop}
