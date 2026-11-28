"""Statische Kunden-Websites bauen.

    python websites/build.py yoreparo          # -> websites/yoreparo/dist/

Pro Website: site.yaml (Inhalte), templates/*.html.j2 (Seiten; _*.j2 = Bausteine), static/ (CSS, JS, Bilder).
Ergebnis ist reines HTML/CSS/JS ohne Framework – schnell auf dem Handy und überall hostbar.
"""
from __future__ import annotations

import shutil
import sys
from datetime import date
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup, escape
from PIL import Image

ROOT = Path(__file__).parent


def build(slug: str) -> Path:
    site_dir = ROOT / slug
    site = yaml.safe_load((site_dir / "site.yaml").read_text(encoding="utf-8"))
    dist = site_dir / "dist"
    if dist.exists():
        shutil.rmtree(dist)
    shutil.copytree(site_dir / "static", dist)
    img_dir = dist / "img"

    def img(name: str, alt: str = "", sizes: str = "100vw", cls: str = "", eager: bool = False) -> Markup:
        """<img> mit srcset (falls -sm vorhanden), festen Maßen gegen Layout-Sprünge und Lazy-Loading."""
        full = img_dir / f"{name}.webp"
        w, h = Image.open(full).size
        attrs = [f'src="img/{name}.webp"', f'width="{w}"', f'height="{h}"', f'alt="{escape(alt)}"']
        sm = img_dir / f"{name}-sm.webp"
        if sm.exists():
            attrs.append(f'srcset="img/{name}-sm.webp {Image.open(sm).width}w, img/{name}.webp {w}w"')
            attrs.append(f'sizes="{sizes}"')
        attrs.append('fetchpriority="high"' if eager else 'loading="lazy"')
        attrs.append('decoding="async"')
        if cls:
            attrs.append(f'class="{cls}"')
        return Markup(f"<img {' '.join(attrs)}>")

    services = {s["name"]: s for g in site["service_groups"] for s in g["items"]}
    env = Environment(loader=FileSystemLoader(site_dir / "templates"), undefined=StrictUndefined,
                      trim_blocks=True, lstrip_blocks=True, autoescape=True)
    env.globals.update(site=site, b=site["business"], img=img, services=services, year=date.today().year)

    pages = []
    for tpl in sorted((site_dir / "templates").glob("*.html.j2")):
        if tpl.name.startswith("_"):
            continue
        out = tpl.name.removesuffix(".j2")
        html = env.get_template(tpl.name).render(page=out)
        (dist / out).write_text(html, encoding="utf-8")
        pages.append(out)

    base = site["base_url"].rstrip("/")
    if site.get("demo"):
        (dist / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    else:
        (dist / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n", encoding="utf-8")
        urls = "".join(f"<url><loc>{base}/{'' if p == 'index.html' else p}</loc></url>" for p in pages)
        (dist / "sitemap.xml").write_text(
            f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
            encoding="utf-8")
    print(f"{slug}: {len(pages)} Seiten -> {dist}")
    return dist


if __name__ == "__main__":
    for s in sys.argv[1:] or ["yoreparo"]:
        build(s)
