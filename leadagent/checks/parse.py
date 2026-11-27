"""HTML einmal parsen und alles bereitstellen, was Checks und Signale brauchen."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from leadagent.discovery.dedupe import normalize_domain
from leadagent.util import norm


@dataclass
class Link:
    href: str      # absolut
    text: str      # normalisiert (klein, ohne Akzente)
    raw_href: str


LEGAL_PATTERNS = {
    "aviso": re.compile(r"aviso[\s_-]*legal|nota[\s_-]*legal|legal[\s_-]*notice|informacion[\s_-]*legal|"
                        r"terminos[\s_-]*legales|condiciones[\s_-]*(legales|de[\s_-]*uso|generales)|"
                        r"terminos[\s_-]*y[\s_-]*condiciones|^legal$|/legal/?$"),
    "privacy": re.compile(r"privacidad|privacy|proteccion[\s_-]*de[\s_-]*datos|rgpd|gdpr|lopd"),
    "cookies": re.compile(r"cookie"),
    "contact": re.compile(r"contact|^donde estamos|localizacion|como llegar"),
}


# Externe Anbieter, bei denen Firmen ihre Rechtstexte hosten (sonst zählen nur eigene Seiten)
LEGAL_PROVIDERS = ("iubenda.com", "termly.io", "cookiebot.com", "legalinfo.es", "aviso-legal.info")


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html or "", "html.parser")


def _visible_text(html: str) -> str:
    s = _soup(html)
    for t in s(["script", "style", "noscript", "template"]):
        t.decompose()
    return " ".join(s.get_text(" ", strip=True).split())


class ParsedSite:
    def __init__(self, home_html: str, base_url: str, extra_pages: dict[str, str] | None = None):
        self.base_url = base_url
        self.domain = normalize_domain(base_url)
        self.home_html = home_html or ""
        self.home = _soup(self.home_html)
        self.extra_pages = {k: v for k, v in (extra_pages or {}).items() if v}
        self.pages = [self.home] + [_soup(h) for h in self.extra_pages.values()]
        self.text_home = _visible_text(self.home_html)
        self.text_all = " ".join([self.text_home] + [_visible_text(h) for h in self.extra_pages.values()])
        self.text_all_norm = norm(self.text_all)
        self.html_all_lower = (self.home_html + " ".join(self.extra_pages.values())).lower()

        self.home_links = self._links(self.home)
        self.links: list[Link] = []
        for p in self.pages:
            self.links.extend(self._links(p))
        self.script_srcs = [urljoin(base_url, s.get("src")) for p in self.pages for s in p.find_all("script", src=True)]
        self.inline_scripts = " ".join(s.get_text() for p in self.pages for s in p.find_all("script", src=False))
        self.iframe_srcs = [i.get("src") or i.get("data-src") or "" for p in self.pages for i in p.find_all("iframe")]

    def _links(self, soup: BeautifulSoup) -> list[Link]:
        out = []
        for a in soup.find_all("a", href=True):
            raw = a["href"].strip()
            text = norm(a.get_text(" ", strip=True) or a.get("title") or a.get("aria-label") or "")
            out.append(Link(href=urljoin(self.base_url, raw), text=text, raw_href=raw))
        return out

    # --- Hilfen ---------------------------------------------------------------
    def is_internal(self, url: str) -> bool:
        return normalize_domain(url) == self.domain

    def internal_links(self, home_only: bool = True) -> list[str]:
        seen, out = set(), []
        for link in (self.home_links if home_only else self.links):
            raw = link.raw_href.lower()
            if raw.startswith(("mailto:", "tel:", "javascript:", "#", "whatsapp:", "sms:")):
                continue
            url = link.href.split("#")[0]
            if not url.startswith("http") or not self.is_internal(url) or url in seen:
                continue
            seen.add(url)
            out.append(url)
        return out

    def find_legal_link(self, kind: str) -> str | None:
        """Erster Link (Startseite), dessen Text oder Pfad zum Muster passt."""
        pattern = LEGAL_PATTERNS[kind]
        for link in self.home_links:
            path = norm(urlsplit(link.href).path.replace("-", " ").replace("_", " "))
            if pattern.search(link.text) or pattern.search(path):
                if link.raw_href.lower().startswith(("mailto:", "tel:", "javascript:", "#")):
                    continue
                host = (urlsplit(link.href).hostname or "").lower()
                if not self.is_internal(link.href) and (kind == "contact" or not any(host.endswith(h) for h in LEGAL_PROVIDERS)):
                    continue
                return link.href
        return None

    def all_srcs(self) -> list[str]:
        return self.script_srcs + self.iframe_srcs + [l.href for l in self.links]
