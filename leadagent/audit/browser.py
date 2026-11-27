"""Headless-Browser (Playwright): Startseite rendern, Screenshots, Netzwerk, Cookies, Cookie-Banner."""

from __future__ import annotations

import logging
from pathlib import Path

from playwright.async_api import Browser, Error as PlaywrightError, async_playwright

from leadagent.net.http import DomainRateLimiter

log = logging.getLogger(__name__)

DESKTOP = {"width": 1366, "height": 768}
MOBILE = {"width": 390, "height": 844}
MAX_RESOURCES = 200

# Läuft im Browser: sucht nach einem sichtbaren Cookie-Banner / bekannten Consent-Tools.
BANNER_JS = r"""
() => {
  const vendors = [];
  const g = window;
  if (g.Cookiebot || g.CookieConsent) vendors.push('cookiebot/cookieconsent');
  if (g.OneTrust || g.OptanonWrapper) vendors.push('onetrust');
  if (g.__tcfapi) vendors.push('tcf');
  if (g.Didomi) vendors.push('didomi');
  if (g.complianz || g.cmplz_banner) vendors.push('complianz');
  if (g.CookieYes || g.cookieyes) vendors.push('cookieyes');
  if (g._iub) vendors.push('iubenda');
  if (g.UC_UI || g.usercentrics) vendors.push('usercentrics');
  if (g.BorlabsCookie) vendors.push('borlabs');
  const re = /cookie|consent|gdpr|rgpd|cmp|cc-window|moove|cky-|cmplz/i;
  const txt = /(acept|rechaz|configur|consent|cookies)/i;
  let visible = false;
  for (const el of document.querySelectorAll('div,section,aside,dialog,form')) {
    const id = (el.id || '') + ' ' + (typeof el.className === 'string' ? el.className : '');
    if (!re.test(id)) continue;
    const r = el.getBoundingClientRect();
    const st = getComputedStyle(el);
    if (r.width > 100 && r.height > 30 && st.display !== 'none' && st.visibility !== 'hidden'
        && txt.test(el.innerText || '')) { visible = true; break; }
  }
  return {visible, vendors};
}
"""

SCROLL_JS = "() => ({scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth})"


class BrowserAuditor:
    def __init__(self, user_agent: str, limiter: DomainRateLimiter, executable_path: str = "",
                 nav_timeout_ms: int = 30000):
        self.user_agent = user_agent
        self.limiter = limiter
        self.executable_path = executable_path or None
        self.nav_timeout_ms = nav_timeout_ms
        self._pw = None
        self.browser: Browser | None = None

    async def __aenter__(self) -> "BrowserAuditor":
        self._pw = await async_playwright().start()
        self.browser = await self._pw.chromium.launch(executable_path=self.executable_path)
        return self

    async def __aexit__(self, *exc) -> None:
        if self.browser:
            await self.browser.close()
        if self._pw:
            await self._pw.stop()

    async def capture(self, url: str, shots_dir: Path, slug: str) -> dict:
        """Lädt die Seite desktop + mobil. Wirft PlaywrightError, wenn die Seite gar nicht lädt."""
        assert self.browser is not None
        shots_dir.mkdir(parents=True, exist_ok=True)
        out: dict = {}

        # --- Desktop: HTML, Netzwerk, Cookies, Banner --------------------------------
        ctx = await self.browser.new_context(
            viewport=DESKTOP, user_agent=self.user_agent, ignore_https_errors=True, locale="es-ES",
        )
        try:
            page = await ctx.new_page()
            responses = []
            page.on("response", lambda r: responses.append(r) if len(responses) < MAX_RESOURCES else None)
            await self.limiter.wait(url)
            resp = await page.goto(url, wait_until="domcontentloaded", timeout=self.nav_timeout_ms)
            await _settle(page)
            await page.wait_for_timeout(2000)  # Cookie-Banner / Tracking-Skripte nachladen lassen
            out["final_url"] = page.url
            out["status"] = resp.status if resp else None
            out["headers"] = (await resp.all_headers()) if resp else {}
            out["html"] = await page.content()
            # Nur Namen + Domain der Cookies, niemals Werte speichern.
            out["cookies"] = [{"name": c["name"], "domain": c.get("domain", "")} for c in await ctx.cookies()]
            out["banner"] = await page.evaluate(BANNER_JS)
            desktop_path = shots_dir / f"{slug}-desktop.jpg"
            await page.screenshot(path=str(desktop_path), type="jpeg", quality=70)
            out["screenshot_desktop"] = str(desktop_path)
            out["resources"] = await _resource_sizes(responses)
        finally:
            await ctx.close()

        # --- Mobil: Screenshot + horizontales Scrollen --------------------------------
        mctx = await self.browser.new_context(
            viewport=MOBILE, user_agent=self.user_agent + " Mobile", is_mobile=True, has_touch=True,
            device_scale_factor=2, ignore_https_errors=True, locale="es-ES",
        )
        try:
            mpage = await mctx.new_page()
            await self.limiter.wait(url)
            await mpage.goto(out["final_url"], wait_until="domcontentloaded", timeout=self.nav_timeout_ms)
            await _settle(mpage)
            await mpage.wait_for_timeout(1500)
            out["mobile"] = await mpage.evaluate(SCROLL_JS)
            mobile_path = shots_dir / f"{slug}-mobile.jpg"
            await mpage.screenshot(path=str(mobile_path), type="jpeg", quality=70)
            out["screenshot_mobile"] = str(mobile_path)
        except PlaywrightError as e:
            log.warning("Mobile-Ansicht fehlgeschlagen für %s: %s", url, e)
            out["mobile"] = None
        finally:
            await mctx.close()
        return out


async def _settle(page, timeout_ms: int = 15000) -> None:
    """Auf das load-Event warten, aber nicht an einzelnen hängenden Ressourcen scheitern."""
    try:
        await page.wait_for_load_state("load", timeout=timeout_ms)
    except PlaywrightError:
        pass


async def _resource_sizes(responses: list) -> list[dict]:
    items = []
    for r in responses:
        try:
            req = r.request
            size = None
            cl = (await r.all_headers()).get("content-length")
            if cl and cl.isdigit():
                size = int(cl)
            elif 200 <= r.status < 300 and req.resource_type in ("image", "script", "stylesheet", "document", "font", "media"):
                size = len(await r.body())
            items.append({"url": r.url, "type": req.resource_type, "status": r.status, "size": size or 0})
        except PlaywrightError:
            continue
    return items
