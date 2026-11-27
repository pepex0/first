"""Demo-/Smoke-Lauf ohne API-Keys.

- Places-Antworten kommen aus demo/places.json
- PageSpeed-Werte aus demo/psi.json
- Die Websites werden lokal unter http://127.0.0.1:<port>/ ausgeliefert (demo/sites/*)
- Daten landen in data/demo/ (getrennt von echten Leads)
"""

from __future__ import annotations

import functools
import json
import logging
import threading
from contextlib import contextmanager
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from leadagent.config import AppConfig, Settings, setup_logging
from leadagent.db import DB

DEMO_DIR = Path(__file__).parent
SITES_DIR = DEMO_DIR / "sites"
log = logging.getLogger(__name__)


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):  # keine Zugriffslogs in der Konsole
        pass


@contextmanager
def serve_sites(sites_dir: Path = SITES_DIR):
    """Startet pro Beispiel-Website einen lokalen HTTP-Server. Liefert {name: base_url}."""
    servers, urls = [], {}
    for site in sorted(p for p in sites_dir.iterdir() if p.is_dir()):
        handler = functools.partial(_QuietHandler, directory=str(site))
        srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        servers.append(srv)
        urls[site.name] = f"http://127.0.0.1:{srv.server_address[1]}/"
    try:
        yield urls
    finally:
        for srv in servers:
            srv.shutdown()
            srv.server_close()


class FixturePlaces:
    """Ersetzt die Places API: liefert die Demo-Firmen in Seiten zu je 5."""

    def __init__(self, site_urls: dict[str, str], page_size: int = 5):
        raw = (DEMO_DIR / "places.json").read_text(encoding="utf-8")
        for name, url in site_urls.items():
            raw = raw.replace("{site:%s}" % name, url)
        self.places = json.loads(raw)["places"]
        self.page_size = page_size

    def search_text(self, query: str, page_token: str | None = None) -> dict:
        start = int(page_token or 0)
        chunk = self.places[start:start + self.page_size]
        res = {"places": chunk}
        if start + self.page_size < len(self.places):
            res["nextPageToken"] = str(start + self.page_size)
        return res

    def get_details(self, place_id: str) -> dict:
        return next(p for p in self.places if p["id"] == place_id)


class FixturePSI:
    def __init__(self, site_urls: dict[str, str]):
        data = json.loads((DEMO_DIR / "psi.json").read_text(encoding="utf-8"))
        self.by_url = {url: data.get(name, {}) for name, url in site_urls.items()}

    async def run(self, url: str, strategy: str) -> dict | None:
        for base, values in self.by_url.items():
            if url.startswith(base):
                return values.get(strategy)
        return None


def run_demo(pdf: bool = True, data_dir: Path | None = None, branche: str = "clínica dental",
             stadt: str = "Valencia") -> dict:
    from leadagent.cli import do_audit, do_discover
    from leadagent.report.build import run_report
    from leadagent.scoring.pipeline import run_scoring

    settings = Settings(data_dir=data_dir or Path("data/demo"), request_interval_seconds=1.0)
    setup_logging(settings)
    cfg = AppConfig(settings.config_dir)
    db_file = settings.db_path
    if db_file.exists():  # Demo immer frisch
        for suffix in ("", "-wal", "-shm"):
            Path(str(db_file) + suffix).unlink(missing_ok=True)
    db = DB(db_file)
    with serve_sites() as urls:
        log.info("Demo-Websites: %s", urls)
        do_discover(settings, cfg, db, branche, stadt, limit=25, backend=FixturePlaces(urls))
        do_audit(settings, cfg, db, branche, stadt, psi=FixturePSI(urls))
    run_scoring(db, cfg, settings, branche, stadt)
    res = run_report(db, cfg, settings, None, branche, stadt, pdf=pdf)
    db.close()
    return res
