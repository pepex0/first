"""SQLite-Speicher. Ein Datensatz pro Firma; Status pro Pipeline-Stufe für Resume."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

# Spalten der Tabelle businesses: name -> SQL-Typ/Default.
# Neue Spalten hier ergänzen – sie werden bei bestehenden DBs automatisch angelegt.
BUSINESS_COLUMNS: dict[str, str] = {
    "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
    # --- Discovery (Google Places) ---
    "place_id": "TEXT UNIQUE",
    "place_ids": "TEXT DEFAULT '[]'",          # alle zusammengeführten Place-IDs (JSON)
    "name": "TEXT",
    "address": "TEXT",
    "city": "TEXT",
    "postal_code": "TEXT",
    "phone": "TEXT",
    "phone_e164": "TEXT",
    "website": "TEXT",
    "domain": "TEXT",
    "website_kind": "TEXT",                    # own | social | directory | none | broken
    "rating": "REAL",
    "review_count": "INTEGER",
    "primary_type": "TEXT",
    "types": "TEXT DEFAULT '[]'",
    "opening_hours": "TEXT",                   # JSON (regularOpeningHours)
    "business_status": "TEXT",
    "maps_url": "TEXT",
    "branche": "TEXT",                         # Suchbegriff, mit dem gefunden
    "stadt": "TEXT",                           # Suchstadt
    "locations_count": "INTEGER DEFAULT 1",
    "places_fetched_at": "TEXT",
    "source": "TEXT DEFAULT 'google_places'",  # google_places | osm
    "source_email": "TEXT",                    # in der Quelle (OSM) hinterlegte Firmen-E-Mail
    "created_at": "TEXT",
    # --- Audit ---
    "audit_status": "TEXT DEFAULT 'pending'",  # pending | done | error | skipped_robots | not_needed
    "audit_error": "TEXT",
    "audit_attempts": "INTEGER DEFAULT 0",
    "audited_at": "TEXT",
    "snapshot_path": "TEXT",
    "screenshot_mobile": "TEXT",
    "screenshot_desktop": "TEXT",
    # --- Score ---
    "score_status": "TEXT DEFAULT 'pending'",
    "can_pay": "REAL",
    "can_pay_confidence": "REAL",
    "can_pay_signals": "TEXT",
    "weakness": "REAL",
    "opportunity": "REAL",
    "segment": "TEXT",
    "segment_reason": "TEXT",
    "findings": "TEXT",
    "upsell_tags": "TEXT",
    "hook_es": "TEXT",
    "scored_at": "TEXT",
    "report_path": "TEXT",
    # --- Kontaktdaten der Firma (aus Website + Places) ---
    "contact_phones": "TEXT",                  # JSON, E.164
    "contact_emails": "TEXT",                  # JSON, nur allgemeine Firmenadressen (info@ …)
    "contact_whatsapp": "TEXT",
    "contact_page_url": "TEXT",
    "booking_url": "TEXT",
    "social_links": "TEXT",                    # JSON {netz: url}
    # --- Kontakt & Compliance ---
    "contact_channel": "TEXT",                 # phone | visit | post | linkedin | email (nur mit Einwilligung)
    "email_consent": "INTEGER DEFAULT 0",      # LSSI Art. 21: Einwilligung für E-Mails liegt vor
    "email_consent_at": "TEXT",
    "opt_out": "INTEGER DEFAULT 0",
    "opt_out_at": "TEXT",
    "legal_basis_note": "TEXT",
    "likely_sole_trader": "INTEGER DEFAULT 0",
    "notes": "TEXT",
}

JSON_COLUMNS = {"place_ids", "types", "opening_hours", "can_pay_signals", "findings", "upsell_tags",
                "contact_phones", "contact_emails", "social_links"}


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class DB:
    def __init__(self, path: Path | str):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, timeout=30)  # mehrere Agenten/Prozesse gleichzeitig
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self._migrate()

    # --- Schema -------------------------------------------------------------
    def _migrate(self) -> None:
        cols = ",\n  ".join(f"{k} {v}" for k, v in BUSINESS_COLUMNS.items())
        self.conn.execute(f"CREATE TABLE IF NOT EXISTS businesses (\n  {cols}\n)")
        existing = {r["name"] for r in self.conn.execute("PRAGMA table_info(businesses)")}
        for name, decl in BUSINESS_COLUMNS.items():
            if name not in existing:
                decl_alter = decl.replace(" UNIQUE", "")  # SQLite: kein UNIQUE per ALTER
                self.conn.execute(f"ALTER TABLE businesses ADD COLUMN {name} {decl_alter}")
        self.conn.executescript(
            """
            CREATE INDEX IF NOT EXISTS ix_biz_domain ON businesses(domain);
            CREATE INDEX IF NOT EXISTS ix_biz_phone ON businesses(phone_e164);
            CREATE INDEX IF NOT EXISTS ix_biz_search ON businesses(branche, stadt);
            CREATE TABLE IF NOT EXISTS discovery_queries (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              query TEXT UNIQUE,
              branche TEXT,
              stadt TEXT,
              next_page_token TEXT,
              pages_fetched INTEGER DEFAULT 0,
              done INTEGER DEFAULT 0,
              updated_at TEXT
            );
            """
        )
        self.conn.commit()

    # --- Helpers ------------------------------------------------------------
    @staticmethod
    def _encode(rec: dict) -> dict:
        out = {}
        for k, v in rec.items():
            if k in JSON_COLUMNS and v is not None and not isinstance(v, str):
                v = json.dumps(v, ensure_ascii=False)
            out[k] = v
        return out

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

    # --- Businesses -----------------------------------------------------------
    def insert_business(self, rec: dict) -> int:
        rec = self._encode({**rec, "created_at": rec.get("created_at") or now_iso()})
        keys = [k for k in rec if k in BUSINESS_COLUMNS and k != "id"]
        sql = f"INSERT INTO businesses ({','.join(keys)}) VALUES ({','.join('?' * len(keys))})"
        cur = self.conn.execute(sql, [rec[k] for k in keys])
        self.conn.commit()
        return int(cur.lastrowid)

    def update_business(self, biz_id: int, fields: dict) -> None:
        fields = self._encode(fields)
        keys = [k for k in fields if k in BUSINESS_COLUMNS and k != "id"]
        if not keys:
            return
        sql = f"UPDATE businesses SET {', '.join(f'{k}=?' for k in keys)} WHERE id=?"
        self.conn.execute(sql, [fields[k] for k in keys] + [biz_id])
        self.conn.commit()

    def get(self, biz_id: int) -> dict | None:
        return self.decode(self.conn.execute("SELECT * FROM businesses WHERE id=?", (biz_id,)).fetchone())

    def find_by_place_id(self, place_id: str) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM businesses WHERE place_id=? OR place_ids LIKE ?",
            (place_id, f'%"{place_id}"%'),
        ).fetchone()
        return self.decode(row)

    def find_by_domain(self, domain: str) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM businesses WHERE domain=? AND website_kind='own' ORDER BY id LIMIT 1", (domain,)
        ).fetchone()
        return self.decode(row)

    def find_by_phone(self, phone_e164: str) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM businesses WHERE phone_e164=? ORDER BY id LIMIT 1", (phone_e164,)
        ).fetchone()
        return self.decode(row)

    def query(self, where: str = "1=1", params: Iterable[Any] = (), order: str = "id") -> list[dict]:
        rows = self.conn.execute(f"SELECT * FROM businesses WHERE {where} ORDER BY {order}", tuple(params))
        return [self.decode(r) for r in rows]

    def count_search(self, branche: str, stadt: str) -> int:
        return int(self.conn.execute(
            "SELECT COUNT(*) FROM businesses WHERE branche=? AND stadt=?", (branche, stadt)
        ).fetchone()[0])

    # --- Discovery-Queries (Resume) --------------------------------------------
    def get_query(self, query: str) -> dict | None:
        row = self.conn.execute("SELECT * FROM discovery_queries WHERE query=?", (query,)).fetchone()
        return dict(row) if row else None

    def upsert_query(self, query: str, branche: str, stadt: str, **fields: Any) -> None:
        if self.get_query(query) is None:
            self.conn.execute(
                "INSERT INTO discovery_queries (query, branche, stadt, updated_at) VALUES (?,?,?,?)",
                (query, branche, stadt, now_iso()),
            )
        if fields:
            keys = list(fields)
            self.conn.execute(
                f"UPDATE discovery_queries SET {', '.join(f'{k}=?' for k in keys)}, updated_at=? WHERE query=?",
                [fields[k] for k in keys] + [now_iso(), query],
            )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()


def search_filter(branche: str | None = None, stadt: str | None = None,
                  include_opt_out: bool = False) -> tuple[str, list]:
    """WHERE-Klausel für optionale Filter nach Suche und Opt-out."""
    clauses, params = [], []
    if not include_opt_out:
        clauses.append("opt_out=0")
    if branche:
        clauses.append("branche=?")
        params.append(branche)
    if stadt:
        clauses.append("stadt=?")
        params.append(stadt)
    return (" AND ".join(clauses) or "1=1"), params
