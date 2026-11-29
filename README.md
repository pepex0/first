# Lead-Agent „Webs Mejorables“

CLI-Tool, das spanische KMU findet, die **genug Budget** für eine Website im Monatsabo
(ca. 80–300 €/Monat) haben und eine **spürbar, aber nicht katastrophal schlechte Website**.
Pro Lead entstehen ein Score, ein Segment, Upsell-Tags, ein spanischer Gesprächsaufhänger und für
A/B-Leads ein einseitiges **Mini-Audit (HTML + PDF)** als Türöffner.

> ⚖️ Vor dem ersten Einsatz bitte **[COMPLIANCE.md](COMPLIANCE.md)** lesen. Das Tool versendet keine
> E-Mails. Der Erstkontakt läuft per Telefon, Besuch, Post oder LinkedIn.

## Installation

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
playwright install chromium
cp .env.example .env   # Keys eintragen
```

Benötigte Keys (Google Cloud Console, jeweils API aktivieren):

| Variable | API |
|---|---|
| `GOOGLE_PLACES_API_KEY` | Places API (New) |
| `PAGESPEED_API_KEY` | PageSpeed Insights API |

**Ohne Google-Keys** geht es auch:
- **Firmensuche:** `--source osm` sucht über OpenStreetMap (kostenlos, ODbL). Dort fehlen die
  Google-Bewertungen, der Can Pay ist also weniger sicher.
- **Performance:** Ist Lighthouse lokal installiert (`npm i -g lighthouse`), misst das Tool damit
  statt mit PageSpeed Insights (`PSI_BACKEND=auto|api|lighthouse`, `LIGHTHOUSE_CMD`).
- Ohne beides entfallen nur die Performance-Checks (alternativ `--no-psi`).

```bash
python -m leadagent run-all --source osm --branche "clínica dental" --stadt "Valencia" --radius-km 15 --only-with-website --limit 80
```
Eigene Agenturdaten und den Vorschlagssatz trägst du in `config/agency.yaml` ein.

## Probelauf ohne Keys

```bash
python -m leadagent demo
```

Der Demo-Modus startet lokale Beispiel-Websites (`leadagent/demo/sites/`) und nutzt
Fixture-Daten statt Google. Er durchläuft die komplette Pipeline inklusive Chromium, Screenshots
und PDF. Die Ergebnisse landen in `data/demo/`. Weil die Demo-Seiten lokal ohne HTTPS laufen,
bekommen alle den Mangel „kein HTTPS“.

## Benutzung

```bash
python -m leadagent discover --branche "clínica dental" --stadt "Valencia" --limit 50
python -m leadagent audit
python -m leadagent score
python -m leadagent report --segment A
python -m leadagent run-all --branche "inmobiliaria" --stadt "Málaga" --limit 100
```

Weitere Befehle:

```bash
python -m leadagent status                     # Stand der Pipeline und Segmente
python -m leadagent mark 12 --channel phone --note "volver a llamar en enero"
python -m leadagent mark 12 --opt-out          # dauerhaft ausschließen
python -m leadagent mark 12 --email-consent    # Firma hat E-Mail-Kontakt erlaubt (LSSI Art. 21)
python -m leadagent refresh --older-than-days 30   # Places-Daten auffrischen
python -m leadagent audit --force --no-psi     # Websites neu auditieren
```

`audit`, `score` und `report` akzeptieren optional `--branche` und `--stadt` als Filter.

**Ergebnisse** (alles unter `data/`, nicht im Git):

| Datei | Inhalt |
|---|---|
| `data/leads.db` | SQLite, ein Datensatz pro Firma |
| `data/leads.csv` | Semikolon-getrennt, UTF-8 mit BOM (öffnet direkt in Excel), inkl. Kontaktdaten: alle Telefonnummern, WhatsApp, Firmen-E-Mail (nur mit Einwilligung nutzen), Kontaktseite, Buchungslink, Facebook/Instagram/LinkedIn, Google-Maps-Link |
| `data/reports/dashboard.html` | sortier- und filterbar, mit Screenshot-Thumbnails |
| `data/reports/audits/*.html/.pdf` | Mini-Audits auf Spanisch, eine A4-Seite |
| `data/screenshots/`, `data/snapshots/` | Rohdaten des Audits |
| `data/logs/leadagent.log` | Log |

**Resume:** Jede Stufe merkt sich ihren Status pro Firma. Nach einem Abbruch denselben Befehl
erneut starten, Erledigtes wird übersprungen. Auch die Places-Suche setzt an der gespeicherten
Seite fort. Fehlgeschlagene Audits werden bis zu dreimal erneut versucht.

## Pipeline

```
discover ──> audit ──────────────> score ─────────────────────> report
Places API   Playwright + httpx     Checks + Signale (rein)       CSV · Dashboard · Mini-Audit
Dedupe       PageSpeed Insights     Can Pay · Weakness · Segment
             -> Snapshot (JSON)     Upsell · Gesprächsaufhänger
```

Das Audit speichert nur **Rohdaten**: HTML, Cookies, Ressourcen, PSI und Screenshots. Bewertet wird
erst in `score`. Nach Änderungen an Gewichten oder Checks reicht deshalb `score` + `report`, ohne
erneutes Crawlen.

```
leadagent/
  cli.py                 Befehle
  config.py  db.py       .env/YAML, SQLite inkl. Auto-Migration
  net/http.py            Rate-Limiter, robots.txt, User-Agent
  discovery/             Places-Client, Dedupe (Domain + Telefon), Filialen-Erkennung
  audit/                 Browser (Playwright), PageSpeed, Audit-Runner
  checks/                HTML-Parsing + alle Website-Checks (reine Funktionen)
  signals/               Website-Signale (Ads-Pixel, Buchungstools, Social, Jobs), Öffnungszeiten, eInforma-Stub
  scoring/               Can Pay, Weakness, Opportunity, Segmente, Upsell
  report/                CSV, Dashboard, Mini-Audit, Gesprächsaufhänger
config/                  scoring.yaml · industries.yaml · cities.yaml · findings_es.yaml · agency.yaml
```

## Scoring

Alle Gewichte und Schwellen stehen in `config/scoring.yaml`.

### Can Pay (0–100)

**Kern-Signale** werden gewichtet und auf die Gewichte der *bekannten* Signale normiert:
- Reviews (80+ = starkes Signal)
- Rating ≥ 4,0, gedämpft bei wenigen Reviews
- Kundenwert der Branche
- mehrere Standorte (gleiche Domain oder Telefon an anderer Adresse, oder „nuestras clínicas“ bzw.
  mehrere Adressen auf der Website)
- Wochenstunden und Samstag
- Stadt-Tier

**Bonus-Signale** von der Website addieren Punkte, wenn sie vorhanden sind:
- Google-Ads-/Meta-Pixel
- Buchungstool (Doctoralia, Calendly, TheFork …)
- Social-Media-Links
- „trabaja con nosotros“

Fehlen sie, kostet das nichts. Sonst würden genau die schwachen Websites, die wir suchen,
systematisch abgewertet.

### Weakness (0–100)

Jeder Mangel aus `config/findings_es.yaml` hat ein Gewicht und laientaugliche spanische Texte.
Der Score ist `100 · (1 − e^(−Summe/60))`. Viele Kleinmängel treiben ihn so nicht sofort auf 100,
die Reihenfolge bleibt erhalten.

Die Checks decken ab:
- **Sicherheit:** HTTPS/SSL
- **Mobil:** Viewport, horizontales Scrollen
- **PageSpeed:** Performance, SEO, Accessibility
- **Technik:** veralteter Copyright-Hinweis, jQuery < 3, Flash, Tabellenlayout, alte
  WordPress-/Joomla-/Drupal-Version, Seitengewicht, Bilder, kaputte Links
- **Kontakt & Buchung:** Click-to-Call, WhatsApp, Online-Buchung (nur in relevanten Branchen),
  CTA, Formular, Karte
- **SEO:** Title, Meta-Description, H1, LocalBusiness-Schema
- **Rechtliches:** Aviso Legal (inklusive NIF/CIF), Privacidad, Cookies-Policy, Cookie-Banner,
  Tracking-Cookies vor Einwilligung
- **Sprache:** nur Spanisch in Touristengebieten

### Opportunity und Segmente

- **Opportunity:** `Can Pay × fit(Weakness)`. `fit` steigt von 25 bis 45 an, ist zwischen 45 und 75
  maximal und fällt bei katastrophalen Websites leicht ab.
- **Segmente:**

| Segment | Regel |
|---|---|
| 🔥 A | Can Pay ≥ 70 und Weakness 40–85 |
| ✅ B | Can Pay ≥ 70 und Weakness 30–39 oder 86–95, **oder** Can Pay 60–69 und Weakness 35–90 |
| 🆕 SIN_WEB | keine eigene Website (keine, nur Social/Verzeichnis, oder die Website lädt nicht) und Can Pay ≥ 60 |
| ❌ DESCARTADO | Website schon gut (Weakness < 30), kaum Zahlungssignale (< 60), nicht auditierbar (robots.txt) oder außerhalb jedes Fensters, jeweils mit Begründung |

- **Upsell-Tags:** `seo`, `google_ads`, `booking`, `multilingual`, `legal_compliance`,
  `reviews_management`, `whatsapp_chatbot`, `maintenance_plus`.

## Agent 4: Gastronomie Barcelona & Madrid (mit resev.it)

Profil `gastro_bcn_mad` (`config/profiles/gastro_bcn_mad.yaml`):

- **Nur Gastronomen:** Restaurants (`restaurante`) sowie Bars, Tapas-Bars und Cafeterías (`bar_cafeteria`).
  Fast-Food- und Gastro-Ketten (Goiko, 100 Montaditos, VIPS, Starbucks …) werden per Name/Domain aussortiert.
- **Nur Barcelona und Madrid** (`only_cities`). Die OSM-Suche ohne `--radius-km` bleibt in der Stadtgrenze.
- **resev.it im ersten Monat:** Jeder Lead bekommt die Upscaling-App resev.it fest ins Paket des ersten Monats
  (`config/upsells.yaml`, `month1_bundle: true`). Sie belegt keinen der zwei „ab Start“-Plätze, steht im Dossier
  unter „Monat 1 / ab Start“ und wird im Gesprächsaufhänger erwähnt (`hook_offer_es`).
- **Gastro-Mängel:** „Carta fehlt“ (`no_menu`) und „Carta nur als PDF“ (`menu_pdf_only`), dazu Reservierung,
  Mehrsprachigkeit (beide Städte touristisch) und die üblichen Checks.
- Can-Pay-Schwellen sind etwas niedriger als bei Kliniken (A ab 62), weil Gastronomie-Kundenwerte kleiner sind.
- Design-Typen „Mesa Viva“ (89–149 €/Monat) und „Mesa Premium“ (159–279 €/Monat).

```bash
export PROFILE=gastro_bcn_mad DATA_DIR=data/agent4
python -m leadagent discover --source osm --branche "restaurante" --stadt "Barcelona" --limit 150 --only-with-website
python -m leadagent discover --source osm --branche "restaurante" --stadt "Madrid" --limit 150 --only-with-website
python -m leadagent discover --source osm --branche "bar de tapas" --stadt "Barcelona" --limit 60 --only-with-website
python -m leadagent audit && python -m leadagent score && python -m leadagent report
python -m leadagent dossier --n 20
```

Ist ein Overpass-Server langsam oder gesperrt, `OVERPASS_URL` auf einen anderen Spiegel setzen
(z. B. `https://maps.mail.ru/osm/tools/overpass/api/interpreter`); er wird dann zuerst versucht.

## Tests

```bash
pytest                    # inkl. End-to-End-Demo mit Chromium (wird übersprungen, wenn keiner da ist)
pytest -m "not browser"   # nur schnelle Tests
```

Findet Playwright keinen Browser, `CHROMIUM_EXECUTABLE_PATH` in `.env` setzen.

## Bekannte Grenzen

- **Nur mit Fixtures getestet:** Gegen die echten Google-APIs lief das Tool noch nicht. Die
  Request-Formate folgen der Dokumentation von Places API (New) und PSI v5. Beim ersten echten
  Lauf `--limit 5` nehmen und das Log prüfen.
- **Heuristiken:**
  - Die Erkennung von Cookie-Bannern, CTAs und Einzelunternehmern liefert Hinweise, keine Gewissheit.
  - Websites, die ihren Inhalt erst nach Interaktion laden, können zu viele Mängel bekommen.
- **Places-Limit:** maximal 60 Treffer pro Suchanfrage. Für `--limit` > 60 wird zusätzlich nach
  Stadtteilen aus `config/cities.yaml` gesucht.
- **eInforma/Axesor:** nur als Platzhalter angelegt (`leadagent/signals/einforma.py`).
