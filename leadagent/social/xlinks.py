"""Kostenloser Weg für X: fertige Suchlinks für die normale X-Suche im Browser.

Kein automatischer Abruf (X verbietet Scraping, die API ist kostenpflichtig). Ihr klickt die Links mit eurem
eigenen Account durch, kopiert passende Posts in die Import-CSV und gebt sie mit `social import` an Agent 3.
"""

from __future__ import annotations

import csv
import html
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

IMPORT_COLUMNS = ["url", "text", "platform", "author", "created_at"]


def search_url(query: str, since: datetime) -> str:
    q = f"{query} lang:es -filter:retweets since:{since.strftime('%Y-%m-%d')}"
    return f"https://x.com/search?q={quote(q)}&src=typed_query&f=live"


def write_links_page(queries: list[str], hours: float, out_dir: Path) -> tuple[Path, Path]:
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    out_dir.mkdir(parents=True, exist_ok=True)
    template = out_dir / "x_import.csv"
    if not template.exists():
        with template.open("w", newline="", encoding="utf-8-sig") as fh:
            csv.writer(fh, delimiter=";").writerow(IMPORT_COLUMNS)
    items = "\n".join(
        f'<li><a href="{html.escape(search_url(q, since))}" target="_blank" rel="noopener noreferrer">'
        f'Suche {i} öffnen ↗</a><code>{html.escape(q)}</code></li>' for i, q in enumerate(queries, 1))
    page = out_dir / "x_suche.html"
    page.write_text(f"""<!doctype html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>X-Suche Buscadores</title>
<style>
  :root {{ --bg:#f5f6f8; --panel:#fff; --ink:#1c2230; --muted:#667085; --line:#e4e7ec; --focus:#2563eb; --chip:#eef1f5; }}
  @media (prefers-color-scheme: dark) {{ :root {{ --bg:#12151b; --panel:#1a1f27; --ink:#e6e9ef; --muted:#98a2b3;
    --line:#2a313c; --focus:#7aa2ff; --chip:#252c36; }} }}
  body {{ margin:0; background:var(--bg); color:var(--ink); font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif; }}
  main {{ max-width:820px; margin:0 auto; padding:24px 16px 40px; }}
  h1 {{ font-size:20px; margin:0 0 4px; }} .sub {{ color:var(--muted); margin:0 0 18px; }}
  ol.steps {{ background:var(--panel); border:1px solid var(--line); border-radius:12px; padding:14px 14px 14px 36px; }}
  ul.links {{ list-style:none; padding:0; display:grid; gap:10px; }}
  ul.links li {{ background:var(--panel); border:1px solid var(--line); border-radius:12px; padding:12px 14px;
    display:flex; flex-direction:column; gap:6px; }}
  a {{ color:var(--focus); font-weight:600; text-decoration:none; }} a:hover {{ text-decoration:underline; }}
  code {{ background:var(--chip); border-radius:6px; padding:4px 7px; font-size:12.5px; overflow-wrap:anywhere; }}
</style></head><body><main>
<h1>X-Suche: Anfragen der letzten {hours:.0f} Stunden</h1>
<p class="sub">Seit {since.strftime('%d.%m.%Y')} · nur Spanisch · ohne Retweets · sortiert nach „Neueste“</p>
<ol class="steps">
  <li>Link öffnen (bei X eingeloggt). Die Suche läuft mit eurem Account, kostenlos.</li>
  <li>Passt ein Post (jemand fragt nach einer Leistung), in <code>{html.escape(str(template))}</code> eine Zeile
      ergänzen: <code>url;text;platform;author;created_at</code>, z. B.
      <code>https://x.com/name/status/123;Busco diseñador web para mi bar en Cádiz;x;name;</code></li>
  <li><code>python -m leadagent social import {html.escape(str(template))}</code>, dann
      <code>python -m leadagent social score</code> und <code>social report --hours {hours:.0f}</code>.</li>
</ol>
<ul class="links">
{items}
</ul>
</main></body></html>""", encoding="utf-8")
    return page, template
