"""Demo von Agent 3 ohne API-Keys: Beispiel-Posts -> Scoring -> Dashboard (Daten in data/demo/social/)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from leadagent.config import AppConfig, Settings, setup_logging
from leadagent.social.pipeline import run_report, run_scoring, store_posts
from leadagent.social.sources import extract_website
from leadagent.social.store import SocialDB

DEMO_FILE = Path(__file__).parent / "demo_posts.json"
URLS = {"reddit": "https://www.reddit.com/r/{community}/comments/{pid}/demo/", "x": "https://x.com/{author}/status/{pid}",
        "instagram": "https://www.instagram.com/p/{pid}/"}


def demo_posts(now: datetime | None = None) -> list[dict]:
    now = now or datetime.now(timezone.utc)
    out = []
    for p in json.loads(DEMO_FILE.read_text(encoding="utf-8"))["posts"]:
        p = dict(p)
        created = now - timedelta(hours=p.pop("hours_ago"))
        p["created_at"] = created.replace(microsecond=0).isoformat()
        p["url"] = URLS[p["platform"]].format(community=(p.get("community") or "").lstrip("#"),
                                              pid=p["post_id"].removeprefix("t3_"), author=p.get("author") or "i")
        p.setdefault("allow_offers", 1)
        p["website"] = extract_website(p.get("text"))
        p["query"] = "demo"
        out.append(p)
    return out


def run_demo(data_dir: Path | None = None) -> dict:
    settings = Settings(data_dir=data_dir or Path("data/demo"), social_llm="off")
    setup_logging(settings)
    cfg = AppConfig(settings.config_dir)
    db_file = settings.social_dir / "social.db"
    for suffix in ("", "-wal", "-shm"):  # Demo immer frisch
        Path(str(db_file) + suffix).unlink(missing_ok=True)
    db = SocialDB(db_file)
    store_posts(db, demo_posts())
    stats = run_scoring(db, cfg, settings, use_llm=False)
    res = run_report(db, cfg, settings)
    db.close()
    return {**res, "stats": stats}
