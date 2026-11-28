"""Quellen für Agent 3 – ausschließlich offizielle APIs, kein Scraping.

- Reddit:    OAuth "application only" (client_credentials), Suche in Subreddits + global
- X:         API v2 recent search (Bearer-Token, kostenpflichtig)
- Instagram: Graph API Hashtag-Suche (Business-/Creator-Konto, max. 30 Hashtags / 7 Tage)
- Bluesky:   öffentliche Such-API (api.bsky.app), kostenlos und ohne Login
- Import:    CSV/JSON mit Posts, die ihr von Hand gefunden habt (Facebook-Gruppen, Foren, LinkedIn …)

Jede Quelle liefert Dicts im Format von ``store.POST_COLUMNS`` (platform, post_id, url, author, …).
"""

from __future__ import annotations

import csv
import json
import logging
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

import httpx

from leadagent.discovery.dedupe import normalize_domain

log = logging.getLogger(__name__)


class SourceError(RuntimeError):
    """Konfigurations- oder API-Fehler einer Quelle (fehlender Key, 401, …)."""


_URL_RE = re.compile(r"https?://[^\s)\]>\"']+|www\.[^\s)\]>\"']+", re.I)
# Domains, die keine eigene Firmenwebsite sind
_NOT_OWN_SITE = ("reddit.com", "redd.it", "x.com", "twitter.com", "t.co", "instagram.com", "facebook.com",
                 "fb.com", "linkedin.com", "tiktok.com", "youtube.com", "youtu.be", "wa.me", "whatsapp.com",
                 "google.com", "goo.gl", "imgur.com", "bit.ly", "linktr.ee", "wikipedia.org")


def extract_website(text: str | None) -> str | None:
    """Erste verlinkte Website im Text, die keine Social-/Kurz-URL ist."""
    for m in _URL_RE.finditer(text or ""):
        url = m.group(0).rstrip(".,;:!?")
        if not url.lower().startswith("http"):
            url = "https://" + url
        dom = normalize_domain(url)
        if dom and not any(dom == d or dom.endswith("." + d) for d in _NOT_OWN_SITE):
            return url
    return None


def _iso(ts: float | str | None) -> str | None:
    if ts is None:
        return None
    if isinstance(ts, (int, float)):
        return datetime.fromtimestamp(ts, timezone.utc).replace(microsecond=0).isoformat()
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00")).astimezone(timezone.utc) \
            .replace(microsecond=0).isoformat()
    except ValueError:
        return None


def _since(days: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days)


# =============================================================================
# Reddit
# =============================================================================
class RedditClient:
    TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
    API = "https://oauth.reddit.com"

    def __init__(self, client_id: str, client_secret: str, user_agent: str, interval: float = 1.0,
                 transport: httpx.BaseTransport | None = None):
        if not client_id or not client_secret:
            raise SourceError("REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET fehlen (.env). App anlegen unter "
                              "https://www.reddit.com/prefs/apps (Typ 'script').")
        self.client_id, self.client_secret = client_id, client_secret
        self.interval = max(interval, 0.7)        # Reddit: max. 100 Requests/Minute
        self.http = httpx.Client(headers={"User-Agent": user_agent}, timeout=20, transport=transport)
        self._token: str | None = None
        self._last = 0.0

    def _auth(self) -> None:
        r = self.http.post(self.TOKEN_URL, data={"grant_type": "client_credentials"},
                           auth=(self.client_id, self.client_secret))
        if r.status_code != 200:
            raise SourceError(f"Reddit-Login fehlgeschlagen (HTTP {r.status_code}): {r.text[:200]}")
        self._token = r.json()["access_token"]

    def _get(self, path: str, params: dict) -> dict:
        if not self._token:
            self._auth()
        for attempt in range(3):
            wait = self._last + self.interval - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            r = self.http.get(self.API + path, params=params, headers={"Authorization": f"bearer {self._token}"})
            if r.status_code == 401 and attempt == 0:
                self._auth()
                continue
            if r.status_code == 429:
                time.sleep(float(r.headers.get("x-ratelimit-reset", 10)))
                continue
            if r.status_code >= 400:
                raise SourceError(f"Reddit {path}: HTTP {r.status_code}")
            remaining = float(r.headers.get("x-ratelimit-remaining", 100))
            if remaining < 2:
                time.sleep(float(r.headers.get("x-ratelimit-reset", 10)))
            return r.json()
        raise SourceError(f"Reddit {path}: zu viele Versuche")

    def search(self, query: str, subreddit: str | None = None, days: int = 7, limit: int = 100) -> list[dict]:
        t = "day" if days <= 1 else "week" if days <= 7 else "month"
        params = {"q": query, "sort": "new", "t": t, "limit": min(limit, 100), "type": "link", "raw_json": 1}
        path = "/search"
        if subreddit:
            path = f"/r/{subreddit}/search"
            params["restrict_sr"] = 1
        data = self._get(path, params)
        return [c["data"] for c in data.get("data", {}).get("children", []) if c.get("kind") == "t3"]

    def close(self) -> None:
        self.http.close()


def parse_reddit(d: dict, query: str, allow_offers: bool = True) -> dict | None:
    if d.get("over_18") or d.get("removed_by_category") or d.get("author") in (None, "[deleted]"):
        return None
    text = d.get("selftext") or ""
    title = d.get("title") or ""
    flair = (d.get("link_flair_text") or "").strip()
    if flair and flair.lower() not in title.lower():
        title = f"[{flair}] {title}"
    return {
        "platform": "reddit", "post_id": d["name"] if "name" in d else f"t3_{d['id']}",
        "url": "https://www.reddit.com" + d.get("permalink", ""),
        "author": d.get("author"), "author_url": f"https://www.reddit.com/user/{d.get('author')}",
        "community": (d.get("subreddit") or "").lower(),
        "title": title, "text": text,
        "lang": None, "created_at": _iso(d.get("created_utc")), "query": query,
        "website": extract_website(text), "allow_offers": int(allow_offers),
    }


def scan_reddit(client: RedditClient, cfg: dict, days: int = 7) -> Iterator[dict]:
    src = cfg.get("sources", {}).get("reddit", {})
    subs: dict = src.get("subreddits") or {}
    limit = int(src.get("limit_per_query", 100))
    since = _since(days)
    jobs: list[tuple[str, str | None]] = []
    for q in src.get("queries", []):
        if src.get("global_search", True):
            jobs.append((q, None))
        jobs.extend((q, s) for s in subs)
    seen: set[str] = set()
    for q, sub in jobs:
        try:
            items = client.search(q, sub, days, limit)
        except SourceError as e:
            log.warning("%s", e)
            continue
        for d in items:
            sub_name = (d.get("subreddit") or "").lower()
            allow = bool((subs.get(sub_name) or subs.get(d.get("subreddit") or "") or {}).get("allow_offers", False))
            rec = parse_reddit(d, q, allow)
            if not rec or rec["post_id"] in seen:
                continue
            created = datetime.fromisoformat(rec["created_at"]) if rec["created_at"] else None
            if created and created < since:
                continue
            seen.add(rec["post_id"])
            yield rec


# =============================================================================
# X (Twitter)
# =============================================================================
class XClient:
    API = "https://api.x.com/2/tweets/search/recent"

    def __init__(self, bearer_token: str, transport: httpx.BaseTransport | None = None):
        if not bearer_token:
            raise SourceError("X_BEARER_TOKEN fehlt (.env). Zugang über https://developer.x.com "
                              "(recent search ist kostenpflichtig).")
        self.http = httpx.Client(headers={"Authorization": f"Bearer {bearer_token}"}, timeout=20,
                                 transport=transport)

    def search(self, query: str, start_time: datetime, max_results: int = 100,
               next_token: str | None = None) -> dict:
        params = {
            "query": query, "max_results": max(10, min(max_results, 100)),
            "start_time": start_time.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "tweet.fields": "created_at,lang,author_id,conversation_id,entities",
            "expansions": "author_id", "user.fields": "username,name,location,url",
        }
        if next_token:
            params["next_token"] = next_token
        for _ in range(3):
            r = self.http.get(self.API, params=params)
            if r.status_code == 429:
                reset = float(r.headers.get("x-rate-limit-reset", time.time() + 60))
                time.sleep(min(max(reset - time.time(), 1), 900))
                continue
            if r.status_code in (401, 403):
                raise SourceError(f"X API: HTTP {r.status_code} – Token/Zugangsstufe prüfen ({r.text[:200]})")
            if r.status_code >= 400:
                raise SourceError(f"X API: HTTP {r.status_code}: {r.text[:200]}")
            return r.json()
        raise SourceError("X API: Rate-Limit")

    def close(self) -> None:
        self.http.close()


def parse_x(tweet: dict, users: dict[str, dict], query: str) -> dict:
    user = users.get(tweet.get("author_id") or "", {})
    handle = user.get("username")
    text = tweet.get("text") or ""
    expanded = " ".join(u.get("expanded_url", "") for u in (tweet.get("entities") or {}).get("urls", []))
    return {
        "platform": "x", "post_id": tweet["id"],
        "url": f"https://x.com/{handle or 'i'}/status/{tweet['id']}",
        "author": handle, "author_url": f"https://x.com/{handle}" if handle else None,
        "community": None, "title": None, "text": text, "lang": tweet.get("lang"),
        "created_at": _iso(tweet.get("created_at")), "query": query,
        "website": extract_website(expanded) or extract_website(text),
        "allow_offers": 1, "author_location": user.get("location"),
    }


def scan_x(client: XClient, cfg: dict, days: int = 7) -> Iterator[dict]:
    src = cfg.get("sources", {}).get("x", {})
    start = max(_since(min(days, 7)), datetime.now(timezone.utc) - timedelta(days=6, hours=23))
    for q in src.get("queries", []):
        token = None
        for _ in range(int(src.get("max_pages_per_query", 1))):
            try:
                data = client.search(q, start, int(src.get("max_results", 100)), token)
            except SourceError as e:
                log.warning("%s", e)
                break
            users = {u["id"]: u for u in (data.get("includes") or {}).get("users", [])}
            for t in data.get("data") or []:
                yield parse_x(t, users, q)
            token = (data.get("meta") or {}).get("next_token")
            if not token:
                break


# =============================================================================
# Bluesky (öffentliche AppView-API, ohne Login)
# =============================================================================
class BlueskyClient:
    API = "https://api.bsky.app/xrpc/app.bsky.feed.searchPosts"

    def __init__(self, user_agent: str, interval: float = 1.0, transport: httpx.BaseTransport | None = None):
        self.http = httpx.Client(headers={"User-Agent": user_agent}, timeout=20, transport=transport)
        self.interval = interval
        self._last = 0.0

    def search(self, query: str, since: datetime, limit: int = 100, cursor: str | None = None) -> dict:
        params = {"q": query, "since": since.strftime("%Y-%m-%dT%H:%M:%SZ"), "limit": min(limit, 100),
                  "sort": "latest"}
        if cursor:
            params["cursor"] = cursor
        for _ in range(3):
            wait = self._last + self.interval - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            r = self.http.get(self.API, params=params)
            if r.status_code == 429:
                time.sleep(min(float(r.headers.get("retry-after", 10)), 60))
                continue
            if r.status_code >= 400:
                raise SourceError(f"Bluesky: HTTP {r.status_code}")
            return r.json()
        raise SourceError("Bluesky: Rate-Limit")

    def close(self) -> None:
        self.http.close()


def parse_bluesky(p: dict, query: str) -> dict | None:
    rec = p.get("record") or {}
    uri = p.get("uri") or ""
    handle = (p.get("author") or {}).get("handle")
    if not uri or not handle or rec.get("reply"):          # Antworten in fremden Threads überspringen
        return None
    rkey = uri.rsplit("/", 1)[-1]
    text = rec.get("text") or ""
    links = " ".join(f.get("uri", "") for facet in rec.get("facets") or [] for f in facet.get("features") or []
                     if f.get("$type", "").endswith("#link"))
    return {
        "platform": "bluesky", "post_id": uri, "url": f"https://bsky.app/profile/{handle}/post/{rkey}",
        "author": handle, "author_url": f"https://bsky.app/profile/{handle}", "community": None, "title": None,
        "text": text, "lang": (rec.get("langs") or [None])[0], "created_at": _iso(rec.get("createdAt")),
        "query": query, "website": extract_website(links) or extract_website(text), "allow_offers": 1,
    }


def scan_bluesky(client: BlueskyClient, cfg: dict, days: float = 3) -> Iterator[dict]:
    src = cfg.get("sources", {}).get("bluesky", {})
    since = datetime.now(timezone.utc) - timedelta(days=days)
    seen: set[str] = set()
    for q in src.get("queries", []):
        cursor = None
        for _ in range(int(src.get("max_pages_per_query", 1))):
            try:
                data = client.search(q, since, int(src.get("limit_per_query", 100)), cursor)
            except SourceError as e:
                log.warning("%s", e)
                break
            for p in data.get("posts") or []:
                rec = parse_bluesky(p, q)
                if rec and rec["post_id"] not in seen:
                    seen.add(rec["post_id"])
                    yield rec
            cursor = data.get("cursor")
            if not cursor:
                break


# =============================================================================
# Instagram (Graph API, Hashtag-Suche)
# =============================================================================
class InstagramClient:
    def __init__(self, access_token: str, ig_user_id: str, version: str = "v23.0",
                 transport: httpx.BaseTransport | None = None):
        if not access_token or not ig_user_id:
            raise SourceError("INSTAGRAM_ACCESS_TOKEN / INSTAGRAM_USER_ID fehlen (.env). Nötig: Instagram-"
                              "Business-/Creator-Konto, Meta-App mit 'Instagram Public Content Access'.")
        self.base = f"https://graph.facebook.com/{version}"
        self.token, self.user_id = access_token, ig_user_id
        self.http = httpx.Client(timeout=20, transport=transport)

    def _get(self, path: str, params: dict) -> dict:
        r = self.http.get(self.base + path, params={**params, "access_token": self.token})
        if r.status_code >= 400:
            try:
                msg = r.json().get("error", {}).get("message", "")
            except ValueError:
                msg = r.text[:200]
            raise SourceError(f"Instagram {path}: HTTP {r.status_code} {msg}")
        return r.json()

    def hashtag_id(self, tag: str) -> str | None:
        data = self._get("/ig_hashtag_search", {"user_id": self.user_id, "q": tag})
        items = data.get("data") or []
        return items[0]["id"] if items else None

    def recent_media(self, hashtag_id: str, limit: int = 50) -> list[dict]:
        data = self._get(f"/{hashtag_id}/recent_media", {
            "user_id": self.user_id, "limit": min(limit, 50),
            "fields": "id,caption,permalink,timestamp,media_type,comments_count,like_count"})
        return data.get("data") or []

    def close(self) -> None:
        self.http.close()


def parse_instagram(m: dict, tag: str) -> dict:
    caption = m.get("caption") or ""
    return {
        "platform": "instagram", "post_id": m["id"], "url": m.get("permalink"),
        # Die Hashtag-API liefert kein Handle; es steht auf der verlinkten Seite.
        "author": None, "author_url": None, "community": f"#{tag}", "title": None, "text": caption,
        "lang": None, "created_at": _iso(m.get("timestamp")), "query": f"#{tag}",
        "website": extract_website(caption), "allow_offers": 1,
    }


def scan_instagram(client: InstagramClient, cfg: dict, db, days: int = 1) -> Iterator[dict]:
    src = cfg.get("sources", {}).get("instagram", {})
    budget = int(src.get("weekly_hashtag_budget", 30))
    week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).replace(microsecond=0).isoformat()
    since = _since(max(days, 1))
    for raw in src.get("hashtags", []):
        tag = raw.lstrip("#").lower()
        used = db.ig_hashtags_used_since(week_ago)
        known = db.ig_hashtag(tag)
        if tag not in used and len(used) >= budget:
            log.warning("Instagram: Hashtag-Budget (%s / 7 Tage) erreicht – #%s übersprungen.", budget, tag)
            continue
        try:
            hid = known["hashtag_id"] if known and known.get("hashtag_id") else client.hashtag_id(tag)
            if not hid:
                continue
            db.ig_record(tag, hid)
            for m in client.recent_media(hid, int(src.get("limit_per_hashtag", 50))):
                rec = parse_instagram(m, tag)
                if rec["created_at"] and datetime.fromisoformat(rec["created_at"]) < since:
                    continue
                yield rec
        except SourceError as e:
            log.warning("%s", e)


# =============================================================================
# Import (von Hand gefundene Posts)
# =============================================================================
def load_import(path: Path) -> list[dict]:
    """CSV (; oder ,) oder JSON-Liste mit den Feldern url, text und optional platform, author, title,
    community, created_at. Die URL dient als Post-ID."""
    path = Path(path)
    if path.suffix.lower() == ".json":
        rows = json.loads(path.read_text(encoding="utf-8"))
    else:
        raw = path.read_text(encoding="utf-8-sig")
        dialect = csv.Sniffer().sniff(raw.splitlines()[0], delimiters=";,\t")
        rows = list(csv.DictReader(raw.splitlines(), dialect=dialect))
    out = []
    for r in rows:
        url, text = (r.get("url") or "").strip(), (r.get("text") or "").strip()
        if not url or not text:
            continue
        out.append({
            "platform": (r.get("platform") or "manual").strip().lower(), "post_id": url, "url": url,
            "author": (r.get("author") or "").strip().lstrip("@") or None, "author_url": None,
            "community": r.get("community") or None, "title": r.get("title") or None, "text": text,
            "lang": None, "created_at": _iso(r.get("created_at")) or None, "query": "import",
            "website": extract_website(text), "allow_offers": int(str(r.get("allow_offers", "1")) not in ("0", "false")),
        })
    return out
