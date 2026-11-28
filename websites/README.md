# Kunden-Websites

Statische, schnelle Websites für Leads aus dem Lead-Agent (`liste leads 1` in Google Drive,
Design-Systeme aus `config/design_systems.yaml`).

```bash
pip install jinja2 pyyaml pillow
python websites/build.py yoreparo        # -> websites/yoreparo/dist/  (einfach index.html öffnen)
```

| Ordner | Inhalt |
|---|---|
| `<slug>/site.yaml` | Firmendaten, Leistungen, Projekte, Bewertungen, FAQ, Design-Tokens |
| `<slug>/templates/` | Seiten (`*.html.j2`), Bausteine (`_*.j2`) |
| `<slug>/static/` | CSS, JS, optimierte Bilder (WebP) |
| `<slug>/dist/` | fertige Website zum Hochladen |
| `<slug>/MEDIA-PROMPTS.md` | Prompts für Gemini/Flow + offene Punkte vor dem Livegang |
| `tools/optimize_images.py` | Bilder → WebP in 480 px / 1200 px |

Kein Framework, kein Build-Tool außer Python. Formulare senden per WhatsApp oder E-Mail (kein
Server nötig). Karte und andere externe Inhalte laden erst nach Cookie-Zustimmung.

## Websites
- **yoreparo** – YoReparo! (Reformas, Valencia) · Lead Nr. 1, Segment A · Lighthouse mobil:
  Performance 98 · Barrierefreiheit 100 · Best Practices 100 · LCP 2,0 s
