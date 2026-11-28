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
  social/                Agent 3: Reddit/X/Instagram, Einstufung, Verkaufspfad, Antwortentwürfe, Claude (optional)
config/                  scoring.yaml · industries.yaml · cities.yaml · findings_es.yaml · agency.yaml · social.yaml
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

## Agent 3 „Buscadores“: Anfragen auf Social Media

Agent 1 und 2 suchen Firmen und prüfen ihre Website. Agent 3 dreht es um: Er sucht Firmen und Privatpersonen, die **öffentlich
nach genau unseren Leistungen fragen**, z. B. „busco diseñador web para mi clínica“, „¿me recomendáis una
agencia SEO?“ oder „me han hackeado la web“. Er schaut auf Reddit, X und Instagram. Wer schon fragt, ist
kaufbereit. Deshalb plant der Agent zu jedem Lead gleich einen **Verkaufspfad**: Einstieg ist das, wonach
gefragt wurde, danach kommen die Upsells.

```bash
python -m leadagent social demo                  # Probelauf ohne Keys -> data/demo/social/
python -m leadagent social run                   # scan -> score -> report (täglich laufen lassen)
python -m leadagent social run --source reddit --days 3
python -m leadagent social run --hours 72        # nur Anfragen der letzten 72 Stunden (Scan + Liste)
python -m leadagent social top --n 10            # beste offene Leads mit Antwortentwurf
python -m leadagent social mark 12 --status replied --note "contestado en r/valencia"
python -m leadagent social mark 12 --opt-out     # Person sperren, ihre Posts löschen
python -m leadagent social import gefunden.csv   # von Hand gefundene Posts (Facebook-Gruppen, Foren …)
python -m leadagent social purge                 # Posts ohne Kontakt nach 30 Tagen löschen
```

Einzelschritte: `social scan [--hours N]`, `social score [--rescore] [--llm]`, `social report [--all] [--hours N]`,
`social top [--hours N]`, `social status`.

**Quellen** (nur offizielle APIs, Zugangsdaten in `.env`, siehe `.env.example`):

| Quelle | Zugang | Hinweis |
|---|---|---|
| Reddit | App vom Typ „script“ (kostenlos) | Suche pro Subreddit + global, max. 100 Requests/Minute |
| X | API v2 *recent search* (kostenpflichtig) | nur die letzten 7 Tage; Queries und Seiten in `social.yaml` klein halten |
| X (kostenlos, von Hand) | eigener X-Account im Browser | `social x-links --hours 72` erzeugt fertige Suchlinks (Spanisch, neueste zuerst) und eine Import-CSV; passende Posts eintragen, dann `social import` |
| Instagram | Graph API, Business-/Creator-Konto + Meta-App | Hashtag-Suche, max. 30 Hashtags pro 7 Tage (das Tool zählt mit), nur Beiträge der letzten 24 h |
| Bluesky | keiner nötig (öffentliche Such-API) | kostenlos; ohne Login nur die erste Ergebnisseite (100 Treffer) pro Suche |
| Import | CSV/JSON mit `url;text[;platform;author]` | für alles ohne API: Facebook-Gruppen, LinkedIn, Foren |

Ohne Zugangsdaten wird die jeweilige Quelle übersprungen, der Rest läuft weiter.

**Einstufung** (`config/social.yaml`, alle Wörter und Punkte anpassbar):
- **Leistung:** Web nueva, Rediseño, Tienda online und die Upsells aus `upsells.yaml` (SEO, Google Ads,
  Reservas, Chatbot, Reseñas, RGPD, Multidioma, Mantenimiento)
- **Kaufabsicht:** Anfrage („busco“) > Bitte um Empfehlung oder Preis > geschildertes Problem > Neueröffnung
- **Plus:** Unternehmer:in, erkannte Branche, Budget genannt, Spanien-Bezug, Einladung zur DM, eigene Website
  verlinkt (dann lässt sie sich mit Agent 1 auditieren)
- **Aussortiert:** Freelancer, die sich selbst anbieten; Jobsuche; Gratis-Anfragen; Lateinamerika; kein
  Spanien-Bezug bei englischen Posts; keine unserer Leistungen; älter als 30 Tage
- **Privatpersonen** (Hochzeit, Verein, persönliche Website) bleiben Leads und werden im Score-Text markiert.
- **Alter:** Der Score sinkt mit dem Alter des Posts (nach 3 Tagen ×0,85, nach 7 Tagen ×0,6).
- **Segmente:** 🔥 CALIENTE ab 70 (heute antworten), ✅ TIBIO ab 50 (diese Woche), sonst DESCARTADO mit Begründung

**Verkaufspfad (Upscale):**
- Wer nach dem **Hauptprodukt** fragt (Website, Shop, Relaunch), bekommt danach die passenden Upsells für
  Monat 2–3. Online-Termine gibt es z. B. nur in Branchen, in denen Buchungen zählen.
- Wer nur nach einer **Zusatzleistung** fragt (SEO, Ads, Wartung), bekommt als zweiten Schritt das Website-Abo
  bzw. den Relaunch, weil SEO und Ads auf einer schwachen Website verpuffen.
- Pro Lead zeigt das Dashboard den geschätzten Monatswert, wenn der ganze Pfad verkauft wird.

**Antwortentwürfe** (Spanisch): erst ein konkreter Tipp zur Frage, dann ein kurzes Angebot und der offene
Hinweis, dass wir eine Agentur sind. Erlaubt ein Subreddit keine Eigenwerbung (`allow_offers: false`), enthält
der Entwurf nur den Tipp. Einen DM-Entwurf gibt es nur, wenn die Person ausdrücklich um Nachrichten bittet.
**Gepostet wird immer von Hand** – das Tool schreibt nichts auf die Plattformen.

**Optional mit Claude** (`SOCIAL_LLM=claude`, `pip install -e ".[llm]"`, `ANTHROPIC_API_KEY`):
- Posts ab `SOCIAL_LLM_MIN_SCORE` prüft Claude ein zweites Mal: Ist das wirklich eine Kaufanfrage oder Ironie,
  eine Umfrage, ein verkappter Freelancer?
- Claude schreibt außerdem einen natürlicheren Antwortentwurf.
- Der Score ist dann der Mittelwert aus Regel-Score und Claude-Score.
- Klar aussortierte Posts gehen nicht an Claude, das spart Kosten.
- Standardmodell ist `claude-opus-5-5` mit Effort `low`. Lehnt das Modell ab, springt serverseitig ein Ersatzmodell
  ein (`fallbacks: "default"`). Fällt die API aus, gilt nur der Regel-Score.

**Ergebnisse** unter `data/social/`: `social.db` (SQLite), `social_leads.csv`, `reports/social_dashboard.html`.
Das Dashboard ist filterbar nach Segment, Plattform, Leistung und Status. Jeder Entwurf hat einen
Kopieren-Button und einen Link zum Post.

> ⚖️ Hier geht es um Posts von **Privatpersonen**. Bitte vorher Abschnitt 9 in
> [COMPLIANCE.md](COMPLIANCE.md) lesen.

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
