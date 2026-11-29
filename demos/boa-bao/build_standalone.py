"""Baut eine einzelne HTML-Datei mit allen Bildern eingebettet (zum Öffnen per Doppelklick)."""
import base64, pathlib, re, sys
here = pathlib.Path(__file__).parent
html = (here / "index.html").read_text(encoding="utf-8")
def inline(m):
    p = here / m.group(1)
    if not p.exists():
        sys.exit(f"fehlt: {p} (erst ./fetch_assets.sh ausführen)")
    return "data:image/webp;base64," + base64.b64encode(p.read_bytes()).decode()
out = re.sub(r"(assets/[\w-]+\.webp)", inline, html)
dist = here / "dist"; dist.mkdir(exist_ok=True)
target = dist / "boabao-demo.html"
target.write_text(out, encoding="utf-8")
print(target, round(target.stat().st_size / 1e6, 2), "MB")
