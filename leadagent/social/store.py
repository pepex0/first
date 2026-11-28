"""SQLite-Speicher für Agent 3. Eine Zeile pro Post (Plattform + Post-ID), Sperrliste für Opt-outs."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

from leadagent.db import now_iso

POST_COLUMNS: dict[str, str] = {
    "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
    "platform": "TEXT NOT NULL",               # reddit | x | instagram | manual
    "post_id": "TEXT NOT NULL",
    "url": "TEXT",
    "author": "TEXT",                          # Handle (ohne @ / u/), bei Instagram-Hashtags nicht verfügbar
    "author_url": "TEXT",
    "author_location": "TEXT",                 # Ortsangabe im Profil (nur X liefert sie mit)
    "community": "TEXT",                       # Subreddit, Hashtag, Gruppe
    "title": "TEXT",
    "text": "TEXT",
    "lang": "TEXT",
    "created_at": "TEXT",                      # Zeitpunkt des Posts (UTC, ISO)
    "fetched_at": "TEXT",
    "query": "TEXT",                           # Suchbegriff/Hashtag, mit dem gefunden
    "website": "TEXT",                         # im Post verlinkte eigene Website der Person (falls vorhanden)
    "allow_offers": "INTEGER DEFAULT 1",       # Community erlaubt Angebote in Antworten
    # --- Score ---
    "score_status": "TEXT DEFAULT 'pending'",
    "score": "REAL",
    "segment": "TEXT",                         # CALIENTE | TIBIO | DESCARTADO
    "reason": "TEXT",
    "intent": "TEXT",                          # request | recommendation | pain | opening | none
    "services": "TEXT",                        # JSON [key, ...] in Reihenfolge der Priorität
    "signals": "TEXT",                         # JSON {signal: [treffer, ...]}
    "industry": "TEXT",
    "upsell_path": "TEXT",                     # JSON [{step, key, name, price, pitch_es}, ...]
    "value_min": "REAL",                       # geschätzter Monatswert des Pfads (€)
    "value_max": "REAL",
    "reply_es": "TEXT",                        # Entwurf für eine öffentliche Antwort
    "dm_es": "TEXT",                           # Entwurf für eine DM (nur wenn ausdrücklich eingeladen)
    "llm_used": "INTEGER DEFAULT 0",
    "llm_summary": "TEXT",
    "scored_at": "TEXT",
    # --- Kontakt ---
    "contact_status": "TEXT DEFAULT 'new'",    # new | replied | dm | talking | won | lost | ignored
    "contacted_at": "TEXT",
    "notes": "TEXT",
}
JSON_COLUMNS = {"services", "signals", "upsell_path"}
CONTACT_STATUSES = ("new", "replied", "dm", "talking", "won", "lost", "ignored")


def author_hash(platform: str, author: str | None) -> str | None:
    """Pseudonymer Schlüssel für die Sperrliste – das Handle selbst wird nach Opt-out nicht behalten."""
    if not author:
        return None
    return hashlib.sha256(f"{platform}:{author.strip().lstrip('@').lower()}".encode()).hexdigest()


class SocialDB:
    def __init__(self, path: Path | str):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, timeout=30)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self._migrate()

    def _migrate(self) -> None:
        cols = ",\n  ".join(f"{k} {v}" for k, v in POST_COLUMNS.items())
        self.conn.execute(f"CREATE TABLE IF NOT EXISTS posts (\n  {cols},\n  UNIQUE(platform, post_id)\n)")
        existing = {r["name"] for r in self.conn.execute("PRAGMA table_info(posts)")}
        for name, decl in POST_COLUMNS.items():
            if name not in existing:
                self.conn.execute(f"ALTER TABLE posts ADD COLUMN {name} {decl.replace(' NOT NULL', '')}")
        self.conn.executescript(
            """
            CREATE INDEX IF NOT EXISTS ix_posts_segment ON posts(segment);
            CREATE TABLE IF NOT EXISTS blocklist (
              author_hash TEXT PRIMARY KEY,
              platform TEXT,
              created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS ig_hashtags (
              hashtag TEXT PRIMARY KEY,
              hashtag_id TEXT,
              first_queried_at TEXT,
              last_queried_at TEXT
            );
            """
        )
        self.conn.commit()

    # --- Helpers --------------------------------------------------------------
    @staticmethod
    def _encode(rec: dict) -> dict:
        return {k: (json.dumps(v, ensure_ascii=False) if k in JSON_COLUMNS and v is not None
                    and not isinstance(v, str) else v) for k, v in rec.items()}

    @staticmethod
    def decode(row: sqlite3.Row | None) -> dict | None:
        if row is None:
            return None
        d = dict(row)
        for k in JSON_COLUMNS:
            if d.get(k):
                try:
                    d[k] = json.loads(d[k])
                except (TypeError, ValueError):
                    pass
        return d

    # --- Posts ------------------------------------------------------------------
    def is_blocked(self, platform: str, author: str | None) -> bool:
        h = author_hash(platform, author)
        return bool(h) and self.conn.execute("SELECT 1 FROM blocklist WHERE author_hash=?", (h,)).fetchone() is not None

    def upsert_post(self, rec: dict) -> str:
        """Neuen Post speichern. Rückgabe: new | known | blocked."""
        if self.is_blocked(rec["platform"], rec.get("author")):
            return "blocked"
        row = self.conn.execute("SELECT id FROM posts WHERE platform=? AND post_id=?",
                                (rec["platform"], rec["post_id"])).fetchone()
        if row:
            return "known"
        rec = self._encode({**rec, "fetched_at": rec.get("fetched_at") or now_iso()})
        keys = [k for k in rec if k in POST_COLUMNS and k != "id"]
        self.conn.execute(f"INSERT INTO posts ({','.join(keys)}) VALUES ({','.join('?' * len(keys))})",
                          [rec[k] for k in keys])
        self.conn.commit()
        return "new"

    def update_post(self, post_id: int, fields: dict) -> None:
        fields = self._encode(fields)
        keys = [k for k in fields if k in POST_COLUMNS and k != "id"]
        if keys:
            self.conn.execute(f"UPDATE posts SET {', '.join(f'{k}=?' for k in keys)} WHERE id=?",
                              [fields[k] for k in keys] + [post_id])
            self.conn.commit()

    def get(self, post_id: int) -> dict | None:
        return self.decode(self.conn.execute("SELECT * FROM posts WHERE id=?", (post_id,)).fetchone())

    def query(self, where: str = "1=1", params: Iterable[Any] = (), order: str = "id") -> list[dict]:
        rows = self.conn.execute(f"SELECT * FROM posts WHERE {where} ORDER BY {order}", tuple(params))
        return [self.decode(r) for r in rows]

    # --- Opt-out / Aufbewahrung ---------------------------------------------------
    def opt_out(self, post_id: int) -> dict | None:
        """Autor:in dauerhaft sperren und alle Posts dieser Person löschen."""
        post = self.get(post_id)
        if not post:
            return None
        h = author_hash(post["platform"], post.get("author"))
        if h:
            self.conn.execute("INSERT OR IGNORE INTO blocklist (author_hash, platform, created_at) VALUES (?,?,?)",
                              (h, post["platform"], now_iso()))
            self.conn.execute("DELETE FROM posts WHERE platform=? AND lower(author)=?",
                              (post["platform"], post["author"].strip().lstrip("@").lower()))
        self.conn.execute("DELETE FROM posts WHERE id=?", (post_id,))
        self.conn.commit()
        return post

    def purge(self, older_than_days: int) -> int:
        """Posts ohne laufenden Kontakt löschen, die älter als N Tage sind (nach Abrufdatum)."""
        cutoff = (datetime.now(timezone.utc) - timedelta(days=older_than_days)).replace(microsecond=0).isoformat()
        cur = self.conn.execute(
            "DELETE FROM posts WHERE fetched_at < ? AND contact_status IN ('new', 'ignored', 'lost')", (cutoff,))
        self.conn.commit()
        return cur.rowcount

    # --- Instagram-Hashtag-Budget (max. 30 verschiedene Hashtags / 7 Tage) ----------
    def ig_hashtag(self, tag: str) -> dict | None:
        row = self.conn.execute("SELECT * FROM ig_hashtags WHERE hashtag=?", (tag,)).fetchone()
        return dict(row) if row else None

    def ig_hashtags_used_since(self, since_iso: str) -> set[str]:
        return {r["hashtag"] for r in
                self.conn.execute("SELECT hashtag FROM ig_hashtags WHERE first_queried_at >= ?", (since_iso,))}

    def ig_record(self, tag: str, hashtag_id: str) -> None:
        now = now_iso()
        prev = self.ig_hashtag(tag)
        week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).replace(microsecond=0).isoformat()
        first = prev["first_queried_at"] if prev and prev["first_queried_at"] >= week_ago else now
        self.conn.execute(
            "INSERT INTO ig_hashtags (hashtag, hashtag_id, first_queried_at, last_queried_at) VALUES (?,?,?,?) "
            "ON CONFLICT(hashtag) DO UPDATE SET hashtag_id=excluded.hashtag_id, "
            "first_queried_at=excluded.first_queried_at, last_queried_at=excluded.last_queried_at",
            (tag, hashtag_id, first, now))
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()
