# Compliance-Regeln für den Lead-Agent

> Kurzfassung der Regeln, die das Tool technisch durchsetzt, und der Regeln, an die **wir** uns beim
> Kontaktieren halten. Das ist keine Rechtsberatung. Bitte vor dem Skalieren einmal mit einem
> spanischen Abogado oder DPO abstimmen.

## 1. Welche Daten wir sammeln

| Erlaubt (Firmendaten, öffentlich) | Nicht erlaubt / wird nicht gespeichert |
|---|---|
| Firmenname, Geschäftsadresse, Geschäftstelefon(e), WhatsApp-Business-Nummer, Website, Branche | private Telefonnummern, private Adressen |
| **allgemeine** Firmen-E-Mails (info@, citas@, recepcion@, firmenname@gmail.com) | persönliche E-Mails (maria.garcia@…, dpo.juan@…): werden schon beim Audit verworfen |
| Kontaktseite, Buchungslink, Firmenprofile auf Facebook/Instagram/LinkedIn | private Social-Media-Profile von Personen |
| Google-Rating, Anzahl Reviews, Öffnungszeiten, Place-ID | Inhalte einzelner Reviews, Namen von Rezensenten |
| technische Website-Merkmale (HTML, Screenshots der Startseite) | |
| ob ein NIF/CIF im Aviso Legal steht (nur ja/nein) | den NIF/CIF-Wert selbst |
| Namen der Cookies, die eine Seite setzt | Cookie-**Werte** |
| | Namen von Mitarbeitenden, Ärzt:innen, Anwält:innen usw. |

**Einzelunternehmer (autónomos):** Bei ihnen sind auch „Firmendaten“ personenbezogene Daten im Sinne
des RGPD. Das Tool markiert vermutliche Einzelunternehmer mit `likely_sole_trader = 1` (im Dashboard:
„evtl. autónomo“). Bei diesen Leads gilt besondere Sorgfalt (siehe Abschnitt 3).

## 2. Rechtsgrundlage

- **Berechtigtes Interesse** (Art. 6.1.f RGPD): Erstkontakt B2B mit öffentlich zugänglichen
  Firmendaten, um eine konkrete, zur Firma passende Dienstleistung anzubieten.
- Jeder Lead bekommt in der DB das Feld `legal_basis_note` (Text in `config/agency.yaml`).
- **Interessenabwägung (LIA), kurz:**
  - *Interesse:* B2B-Akquise, legitim.
  - *Erforderlichkeit:* nur Firmendaten, keine Profilbildung über Personen.
  - *Abwägung:* Die Daten sind öffentlich und betreffen die geschäftliche Tätigkeit. Ein Kontakt per
    Telefon, Post oder Besuch ist erwartbar. Ein einfacher Widerspruch ist jederzeit möglich.
- **Informationspflicht (Art. 14 RGPD):** Beim ersten Kontakt sagen wir, woher die Daten stammen
  (Google und die eigene Website) und dass die Firma widersprechen kann. Der Satz steht bereits im
  Fuß jedes Mini-Audits.

## 3. Kontaktkanäle

| Kanal | Regel |
|---|---|
| **E-Mail / SMS / WhatsApp** | ❌ **Kein Erstkontakt.** LSSI Art. 21 verbietet kommerzielle elektronische Nachrichten ohne vorherige Einwilligung, und zwar auch B2B. Die AEPD verhängt dafür regelmäßig Bußgelder. Das Tool **versendet keine E-Mails**. Die gespeicherten Firmen-E-Mails sind in CSV und Dashboard als „nur mit Einwilligung“ markiert. Erst wenn die Firma zugestimmt hat (z. B. am Telefon: „¿Le envío el informe por email?“ → „Sí“), `mark <id> --email-consent` setzen. Erst danach akzeptiert das Tool `--channel email`. |
| **Telefon** | ✅ an die Geschäftsnummer, freundlich, kurz, mit Möglichkeit zum Widerspruch. Bei `likely_sole_trader = 1` gilt: Seit 2023 (Art. 66.1.b Ley 11/2022 General de Telecomunicaciones) sind Werbeanrufe an natürliche Personen nur mit Einwilligung oder anderer Rechtsgrundlage zulässig. Deshalb vorher die **Lista Robinson** prüfen und im Zweifel Post oder einen Besuch wählen. |
| **Persönlicher Besuch** | ✅ ideal: Mini-Audit ausgedruckt mitbringen. |
| **Post** | ✅ Mini-Audit (PDF) als persönlicher Brief an die Firma. |
| **LinkedIn** | ✅ manuell, an die Firmenseite oder an die Inhaberin bzw. den Inhaber mit Bezug zur Firma. Keine automatisierten Nachrichten. |

Den Kanal pro Lead dokumentieren:

```
python -m leadagent mark 12 --channel phone --note "Llamada 27/11, interesada, volver a llamar en enero"
```

`--channel email` wird ohne vorher gesetzte Einwilligung abgelehnt:

```
python -m leadagent mark 12 --email-consent --channel email --note "Aceptó recibir el informe por email (llamada 27/11)"
```

## 4. Widerspruch / Opt-out

```
python -m leadagent mark 12 --opt-out --note "No desea contacto"
```

- Der Lead taucht danach in keinem Report, CSV oder Audit mehr auf.
- Ein späteres `discover` legt ihn **nicht** neu an: Die Dedupe über Place-ID, Domain und Telefon
  findet den gesperrten Datensatz.
- Der Datensatz bleibt nur als **Sperrliste** erhalten (Name, Telefon, Domain, Datum). Ohne ihn
  könnten wir den Widerspruch nicht beachten.

## 5. Crawling-Regeln (technisch erzwungen)

- **robots.txt** wird vor jedem eigenen Abruf geprüft (`leadagent/net/http.py`).
  - Ist die robots.txt nicht erreichbar oder liefert einen 5xx-Fehler, gilt die Website als gesperrt.
  - Gesperrte Websites werden nicht auditiert; Status `skipped_robots`.
- **Eigener User-Agent** (`USER_AGENT` in `.env`) mit Link zu einer Seite, die den Bot erklärt.
- **Maximal 1 Request pro Sekunde und Domain** für alle eigenen Abrufe und Seitenaufrufe.
  Niedrigere Werte in `.env` werden auf 1,0 s angehoben. Beim Rendern lädt der Browser die
  Bilder, CSS und JS der Seite wie ein normaler Besucher.
- **Wenige Requests pro Website:** Startseite (Desktop + Mobil), robots.txt, bis zu 4 Unterseiten
  (Kontakt, Aviso Legal, Privacidad, Cookies) und maximal 15 HEAD-Requests für die Linkprüfung.
- **Keine Interaktion:** Wir senden keine Formulare ab, loggen uns nicht ein und klicken keine
  Cookie-Banner an.
- **PageSpeed Insights:** Diese Messung führt Google selbst über die offizielle API aus.

## 6. Google Places API

- Nur die **offizielle API**, kein Scraping von Google Maps.
- Laut den Nutzungsbedingungen der Google Maps Platform dürfen **Place-IDs dauerhaft** gespeichert
  werden; andere Places-Inhalte nur eingeschränkt. Deshalb:
  - Jedes Places-Feld hat `places_fetched_at`.
  - `python -m leadagent refresh --older-than-days 30` aktualisiert veraltete Einträge.
  - Leads nur intern nutzen, nicht veröffentlichen oder weiterverkaufen.
- Werden Places-Daten irgendwo angezeigt, die Google-Attribution beachten.

## 7. OpenStreetMap (`discover --source osm`)

- Daten © OpenStreetMap-Mitwirkende, Lizenz **ODbL**. Bei Weitergabe der Daten die Quelle nennen;
  im Dashboard steht der Hinweis.
- Nominatim (Geokodierung): max. 1 Request/s, eigener User-Agent, nur eine Abfrage pro Suche.
- Overpass: eine Abfrage pro Branche. Bei Fehlern rotiert das Tool über mehrere öffentliche
  Server, mit Pausen dazwischen.
- OSM enthält keine Bewertungen. Can Pay ist deshalb „vorläufig“; der Hinweis steht in der
  Segment-Begründung. Mit Places-Key lassen sich die Daten später anreichern.

## 8. Aufbewahrung

- Leads ohne Interesse nach spätestens **12 Monaten** löschen (außer Sperrliste).
- Screenshots und Snapshots (`data/`) sind interne Arbeitsdaten. Sie landen nicht im Git-Repo
  (`.gitignore`) und werden nicht weitergegeben.
- `.env` mit den API-Keys niemals committen.

## 9. Agent 3 „Buscadores“ (Social Media)

Agent 3 verarbeitet Posts von **natürlichen Personen**: Handle, Post-Text, Zeitpunkt. Das sind
personenbezogene Daten im Sinne der RGPD. Deshalb gelten strengere Regeln als bei Firmendaten.

**Rechtsgrundlage:** berechtigtes Interesse (Art. 6.1.f RGPD), und nur in einem engen Fall: Die Person fragt
**öffentlich selbst** nach einer Leistung, die wir anbieten. Eine Antwort darauf ist erwartbar, so funktionieren
diese Threads. Ohne eine solche Anfrage gibt es keinen Lead: Ohne erkennbare Anfrage, erkennbares Problem oder
Neueröffnung sortiert das Tool den Post aus.

**Was das Tool technisch durchsetzt:**
- **Nur offizielle APIs** (Reddit OAuth, X API v2, Instagram Graph API). Kein Scraping, keine Logins mit
  Personenkonten.
- **Datenminimierung:**
  - Gespeichert werden nur der Post selbst, das Handle (nötig für die Antwort) und bei X die Ortsangabe aus
    dem Profil.
  - Keine weiteren Posts der Person, keine Follower, keine Profilbildung.
  - Gelöschte und NSFW-Posts von Reddit werden verworfen.
- **Kein automatisches Posten:**
  - Das Tool antwortet, kommentiert und schreibt keine DMs selbst.
  - Die X-Automatisierungsregeln verbieten automatisierte, unaufgeforderte Antworten und Erwähnungen.
  - Auf Reddit gelten zusätzlich die Regeln jedes Subreddits.
- **Aufbewahrung:**
  - `social run` und `social purge` löschen Posts ohne laufenden Kontakt nach `retention_days` (30 Tage).
  - Posts mit Status `replied`, `dm`, `talking` oder `won` bleiben, bis der Kontakt erledigt ist; danach auf
    `lost` oder `ignored` setzen.
- **Widerspruch:** `social mark <id> --opt-out`
  - löscht alle Posts der Person und sperrt sie für künftige Scans;
  - die Sperrliste speichert nur einen Hash aus Plattform und Handle, nicht das Handle selbst.

**Woran wir uns beim Antworten halten:**

| Kanal | Regel |
|---|---|
| **Öffentliche Antwort im Thread** | ✅ Erst helfen (konkreter Tipp), dann kurz das Angebot. Immer offenlegen, dass wir eine Agentur sind (steht im Entwurf). Eine Antwort pro Post, kein Nachhaken. |
| **Subreddits ohne Eigenwerbung** | Nur der Tipp, kein Angebot. Angebot erst, wenn die Person nachfragt. `allow_offers` in `social.yaml` pro Subreddit nach Lektüre der Regeln pflegen. |
| **DM / Privatnachricht** | ❌ **Nicht ungefragt.** Eine werbliche DM ist eine kommerzielle elektronische Nachricht (LSSI Art. 21) und verstößt ohne Einwilligung auch gegen die Plattformregeln. ✅ Nur wenn die Person ausdrücklich darum bittet („mandadme un privado“, „DMs open“). Nur dann erzeugt das Tool einen DM-Entwurf, und `mark --status dm` warnt sonst. |
| **Erste Nachricht** | Sagen, woher wir den Kontakt haben (Link zum Post), und dass die Person jederzeit Nein sagen kann (Art. 14 RGPD). Steht im DM-Entwurf. |
| **Andere Kanäle** | Keine Recherche nach Telefon oder E-Mail der Person. Gibt sie selbst eine Firmen-Website an, darf Agent 1 die Firma wie gewohnt prüfen (Firmendaten, siehe Abschnitt 1–3). |

**Claude (optional):** Wenn `SOCIAL_LLM=claude` gesetzt ist, gehen Post-Text, Community, Zeitpunkt und
Profil-Ort zur Einstufung an die Anthropic API. Handle und URL werden nicht übergeben. Das vor dem Einsatz im
Verarbeitungsverzeichnis (Auftragsverarbeiter) vermerken.
