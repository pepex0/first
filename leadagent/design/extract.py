"""Altes Design-System einer Website auslesen: Farben, Schriften, Buttons, Navigation, Baukasten/Theme."""

from __future__ import annotations

import colorsys
import re
from collections import defaultdict

from playwright.async_api import Browser, Error as PlaywrightError

from leadagent.net.http import DomainRateLimiter, RobotsCache

DESIGN_JS = r"""
() => {
  const vis = el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && s.opacity !== '0'; };
  const bg = {}, fg = {};
  const add = (m, c, w) => { if (!c || c === 'rgba(0, 0, 0, 0)' || c === 'transparent') return; m[c] = (m[c] || 0) + w; };
  const els = Array.from(document.querySelectorAll('body, body *')).slice(0, 5000);
  for (const el of els) {
    if (!vis(el)) continue;
    const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    if (r.top > 4000) continue;
    add(bg, s.backgroundColor, Math.min(r.width * r.height, 1366 * 900));
    const ownText = Array.from(el.childNodes).some(n => n.nodeType === 3 && n.textContent.trim().length > 1);
    if (ownText) add(fg, s.color, Math.min((el.textContent || '').trim().length, 400) * parseFloat(s.fontSize || '14'));
  }
  const buttons = Array.from(document.querySelectorAll('a, button, input[type=submit]')).filter(vis).map(e => {
    const s = getComputedStyle(e); return {bg: s.backgroundColor, color: s.color, radius: s.borderRadius,
      text: (e.innerText || e.value || '').trim().slice(0, 40)};
  }).filter(b => b.bg !== 'rgba(0, 0, 0, 0)' && b.text).slice(0, 12);
  const font = sel => { const e = document.querySelector(sel); return e ? getComputedStyle(e).fontFamily : null; };
  const size = sel => { const e = document.querySelector(sel); return e ? getComputedStyle(e).fontSize : null; };
  const nav = Array.from(document.querySelectorAll('header a, nav a, [class*="menu"] a')).filter(vis)
    .map(a => (a.innerText || '').trim().replace(/\s+/g, ' ')).filter(t => t && t.length < 40);
  const heads = Array.from(document.querySelectorAll('h1, h2, h3')).filter(vis)
    .map(h => (h.innerText || '').trim().replace(/\s+/g, ' ')).filter(Boolean).slice(0, 20);
  return {bg, fg, buttons, fonts: {body: font('body'), h1: font('h1'), h2: font('h2'), button: font('a, button')},
          sizes: {body: size('body'), h1: size('h1')}, nav: Array.from(new Set(nav)).slice(0, 30), headings: heads};
}
"""


def rgb_to_hex(c: str) -> str | None:
    m = re.match(r"rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?\)", c or "")
    if not m:
        return None
    if m.group(4) is not None and float(m.group(4)) < 0.5:
        return None
    return "#{:02x}{:02x}{:02x}".format(*(int(m.group(i)) for i in (1, 2, 3)))


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def saturation(h: str) -> float:
    r, g, b = (x / 255 for x in hex_to_rgb(h))
    _, l, s = colorsys.rgb_to_hls(r, g, b)
    return 0.0 if l < 0.08 or l > 0.95 else s


def _bucket(h: str) -> str:
    r, g, b = hex_to_rgb(h)
    return "#{:02x}{:02x}{:02x}".format(*(min(255, round(x / 12) * 12) for x in (r, g, b)))


def summarize_colors(weights: dict[str, float], top: int = 6) -> list[tuple[str, float]]:
    merged: dict[str, float] = defaultdict(float)
    rep: dict[str, str] = {}
    for css, w in weights.items():
        hx = rgb_to_hex(css)
        if not hx:
            continue
        b = _bucket(hx)
        merged[b] += w
        rep.setdefault(b, hx)
    total = sum(merged.values()) or 1
    items = sorted(merged.items(), key=lambda kv: -kv[1])[:top]
    return [(rep[b], round(100 * w / total, 1)) for b, w in items]


def first_font(stack: str | None) -> str | None:
    if not stack:
        return None
    return stack.split(",")[0].strip().strip("\"'")


SYSTEM_FONTS = {"arial", "helvetica", "times new roman", "times", "verdana", "tahoma", "georgia", "sans-serif",
                "serif", "-apple-system", "system-ui", "segoe ui", "trebuchet ms"}


def detect_builder(html: str) -> list[str]:
    low = html.lower()
    out = []
    m = re.search(r"/wp-content/themes/([a-z0-9_-]+)/", low)
    if "wp-content" in low:
        out.append("WordPress" + (f" (Theme: {m.group(1)})" if m else ""))
    for needle, label in (("elementor", "Elementor"), ("et_pb_", "Divi"), ("wpbakery", "WPBakery"), ("vc_row", "WPBakery"),
                          ("wixstatic", "Wix"), ("static.parastorage", "Wix"), ("dmcdn", "Duda"), ("dm_", "Duda"),
                          ("jimdo", "Jimdo"), ("squarespace", "Squarespace"), ("webnode", "Webnode"),
                          ("joomla", "Joomla"), ("prestashop", "PrestaShop"), ("shopify", "Shopify"),
                          ("bootstrap", "Bootstrap"), ("avada", "Avada"), ("astra", "Astra"), ("oxygen", "Oxygen"),
                          ("bricks", "Bricks"), ("gutenberg", "Gutenberg"), ("hostinger", "Hostinger Builder")):
        if needle in low and label not in out:
            out.append(label)
    return out[:5]


def build_old_design(raw: dict, html: str) -> dict:
    bgs = summarize_colors(raw.get("bg", {}))
    fgs = summarize_colors(raw.get("fg", {}))
    btn_colors = [rgb_to_hex(b["bg"]) for b in raw.get("buttons", [])]
    btn_colors = [c for c in btn_colors if c]
    candidates = btn_colors + [c for c, _ in bgs] + [c for c, _ in fgs]
    brand = next((c for c in candidates if saturation(c) > 0.25), None)
    distinct_accents = {_bucket(c) for c in candidates if saturation(c) > 0.25}
    fonts = {k: first_font(v) for k, v in (raw.get("fonts") or {}).items()}
    radii = sorted({b.get("radius") for b in raw.get("buttons", []) if b.get("radius")})
    notes = []
    if fonts.get("body") and fonts["body"].lower() in SYSTEM_FONTS:
        notes.append("Systemschrift statt eigener Markenschrift")
    if len(distinct_accents) >= 4:
        notes.append(f"{len(distinct_accents)} verschiedene Akzentfarben – uneinheitlich")
    if not btn_colors:
        notes.append("keine erkennbaren Buttons / Call-to-Actions")
    if fonts.get("h1") and fonts.get("body") and fonts["h1"] == fonts["body"]:
        notes.append("Überschriften und Text in derselben Schrift")
    return {
        "backgrounds": bgs, "text_colors": fgs, "brand": brand,
        "button_colors": list(dict.fromkeys(btn_colors))[:4], "button_radius": radii[:3],
        "fonts": fonts, "sizes": raw.get("sizes") or {}, "builder": detect_builder(html),
        "nav": raw.get("nav") or [], "headings": raw.get("headings") or [], "notes": notes,
    }


async def extract_design(browser: Browser, url: str, user_agent: str, limiter: DomainRateLimiter,
                         robots: RobotsCache) -> dict | None:
    if not await robots.allowed(url):
        return None
    ctx = await browser.new_context(viewport={"width": 1366, "height": 900}, user_agent=user_agent,
                                    ignore_https_errors=True, locale="es-ES")
    try:
        page = await ctx.new_page()
        await limiter.wait(url)
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        try:
            await page.wait_for_load_state("load", timeout=15000)
        except PlaywrightError:
            pass
        await page.wait_for_timeout(1500)
        raw = await page.evaluate(DESIGN_JS)
        html = await page.content()
        return build_old_design(raw, html)
    except PlaywrightError:
        return None
    finally:
        await ctx.close()
