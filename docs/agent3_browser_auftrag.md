# Auftrag: Leads aus Reddit und X (letzte 72 Stunden) mit Claude in Chrome

Diese Datei ist für eine Claude-Sitzung **auf dem eigenen Computer** (Claude-Desktop-App mit der Erweiterung
**Claude in Chrome**). Dort sind Reddit und X im Chrome bereits eingeloggt. Die Cloud-Sitzung kommt an diesen
Browser nicht heran, deshalb läuft dieser Schritt lokal.

## Ziel

Eine Liste von Leuten (Firmen **und** Privatpersonen) in **Spanien**, die in den **letzten 72 Stunden** auf
Reddit oder X öffentlich nach einer unserer Leistungen gefragt haben. Am Ende bewertet Agent 3 („Buscadores“)
die Posts, plant den Verkaufspfad und schreibt spanische Antwortentwürfe.

Unsere Leistungen: Website (neu oder Relaunch), Online-Shop, Local SEO, Google Ads, Online-Reservierungen,
WhatsApp/Chatbot, Google-Bewertungen, Rechtstexte/Cookies (RGPD), mehrsprachige Website, Wartung/Hacking-Hilfe.

## 1. Projekt vorbereiten

Im Projektordner `first` (Repository `pepex0/first`):

```bash
git fetch origin claude/festive-planck-xe9hrm
```
```bash
git checkout claude/festive-planck-xe9hrm
```
```bash
pip install -e ".[dev]"
```
```bash
python -m leadagent social x-links --hours 72
```

Der letzte Befehl erzeugt `data/social/reports/x_suche.html` (10 fertige X-Suchlinks: Spanisch, ohne Retweets,
seit vor 3 Tagen, neueste zuerst) und die leere Import-Datei `data/social/reports/x_import.csv`.

## 2. Im Chrome suchen (nur lesen)

Mit Claude in Chrome in einem **neuen Tab** arbeiten:

**X:** jeden Link aus `data/social/reports/x_suche.html` öffnen und die Ergebnisse bis zu Posts lesen, die
älter als 72 Stunden sind (höchstens ca. 3× scrollen pro Suche).

**Reddit:** diese Suchen öffnen (sortiert nach „neu“, letzte Woche; nur Posts der letzten 72 Stunden zählen):

- [busco diseñador web](https://www.reddit.com/search/?q=busco%20dise%C3%B1ador%20web&sort=new&t=week)
- [necesito página web](https://www.reddit.com/search/?q=necesito%20p%C3%A1gina%20web&sort=new&t=week)
- [recomendáis diseñador web](https://www.reddit.com/search/?q=recomend%C3%A1is%20dise%C3%B1ador%20web&sort=new&t=week)
- [tienda online negocio](https://www.reddit.com/search/?q=tienda%20online%20negocio&sort=new&t=week)
- [agencia seo recomendación](https://www.reddit.com/search/?q=agencia%20seo%20recomendaci%C3%B3n&sort=new&t=week)
- [google ads negocio](https://www.reddit.com/search/?q=google%20ads%20negocio&sort=new&t=week)
- [presupuesto página web](https://www.reddit.com/search/?q=presupuesto%20p%C3%A1gina%20web&sort=new&t=week)
- [web para mi negocio](https://www.reddit.com/search/?q=web%20para%20mi%20negocio&sort=new&t=week)
- [r/spain](https://www.reddit.com/r/spain/search/?q=web%20OR%20p%C3%A1gina%20OR%20seo%20OR%20tienda%20online&restrict_sr=1&sort=new&t=week)
- [r/askspain](https://www.reddit.com/r/askspain/search/?q=web%20OR%20p%C3%A1gina%20OR%20seo%20OR%20tienda%20online&restrict_sr=1&sort=new&t=week)
- [r/esconversacion](https://www.reddit.com/r/esconversacion/search/?q=web%20OR%20p%C3%A1gina%20OR%20seo%20OR%20tienda%20online&restrict_sr=1&sort=new&t=week)
- [r/emprendedores](https://www.reddit.com/r/emprendedores/search/?q=web%20OR%20p%C3%A1gina%20OR%20seo%20OR%20tienda%20online&restrict_sr=1&sort=new&t=week)
- [r/valencia](https://www.reddit.com/r/valencia/search/?q=web%20OR%20p%C3%A1gina%20OR%20seo%20OR%20tienda%20online&restrict_sr=1&sort=new&t=week)
- [r/madrid](https://www.reddit.com/r/madrid/search/?q=web%20OR%20p%C3%A1gina%20OR%20seo%20OR%20tienda%20online&restrict_sr=1&sort=new&t=week)
- [r/barcelona](https://www.reddit.com/r/barcelona/search/?q=web%20OR%20p%C3%A1gina%20OR%20seo%20OR%20tienda%20online&restrict_sr=1&sort=new&t=week)
- [r/malaga](https://www.reddit.com/r/malaga/search/?q=web%20OR%20p%C3%A1gina%20OR%20seo%20OR%20tienda%20online&restrict_sr=1&sort=new&t=week)
- [r/sevilla](https://www.reddit.com/r/sevilla/search/?q=web%20OR%20p%C3%A1gina%20OR%20seo%20OR%20tienda%20online&restrict_sr=1&sort=new&t=week)
- [r/goingtospain](https://www.reddit.com/r/goingtospain/search/?q=web%20OR%20p%C3%A1gina%20OR%20seo%20OR%20tienda%20online&restrict_sr=1&sort=new&t=week)

### Was ein Treffer ist

Übernehmen, wenn **alles** zutrifft:
- Die Person (Firma oder Privatperson) **will selbst** eine der Leistungen oben einkaufen, bittet um eine
  Empfehlung/einen Preis oder schildert ein Problem, das wir lösen (z. B. „me han hackeado la web“, „no salgo
  en Google“, „no tengo web y abro en enero“).
- **Spanien**-Bezug oder zumindest kein anderes Land erkennbar (Lateinamerika: Pesos, CDMX, Bogotá … → weg).
- Gepostet in den **letzten 72 Stunden**.

Nicht übernehmen: Freelancer/Agenturen, die sich anbieten; Jobsuche und Stellenanzeigen; Gratis-Anfragen
(„a cambio de visibilidad“); Leute, die es nur selbst lernen wollen; Nachrichten und Werbung.

Im Zweifel übernehmen – Agent 3 sortiert danach noch einmal aus.

### Eintragen

Pro Treffer eine Zeile in `data/social/reports/x_import.csv` (Semikolon-getrennt, Kopfzeile steht schon):

```
url;text;platform;author;created_at
https://x.com/name/status/123;Busco diseñador web para mi bar en Cádiz, ¿me recomendáis a alguien?;x;name;2026-11-28T10:00:00Z
https://www.reddit.com/r/valencia/comments/abc/...;Titel. Text des Posts;reddit;nutzername;2026-11-28T09:00:00Z
```

- `text`: Titel und Text so wie im Post (Semikolons im Text durch Kommas ersetzen, Zeilenumbrüche durch Leerzeichen).
- `created_at`: Zeitpunkt des Posts, so genau wie sichtbar (ISO-Format, UTC); unbekannt → leer lassen.
- Nur diese Felder notieren: keine Profile durchsuchen, keine weiteren Posts der Person, keine Kontaktdaten.

## 3. Bewerten und Liste erzeugen

```bash
python -m leadagent social import data/social/reports/x_import.csv
```
```bash
python -m leadagent social score
```
```bash
python -m leadagent social report --hours 72
```
```bash
python -m leadagent social top --n 20 --hours 72
```

Ergebnis: `data/social/reports/social_dashboard.html` (Liste mit Score, Verkaufspfad, Antwortentwurf und
Kopieren-Button) und `data/social/social_leads.csv`. Das Dashboard öffnen und eine kurze Zusammenfassung geben:
Anzahl Leads, die besten 5 mit Link, gefragter Leistung und Verkaufspfad.

## Regeln (wichtig)

- **Nur lesen.** Nichts posten, kommentieren, liken, folgen und keine DMs schreiben. Antworten schicken wir von
  Hand.
- **Normales Tempo** wie ein Mensch: ein Tab, Seiten nacheinander, keine Massenabrufe.
- **Nichts umgehen.** Bei Captcha, Login-Abfrage, Rate-Limit oder Sperrhinweis: anhalten und Bescheid geben.
- Daten nur für die Antwort auf die konkrete Anfrage verwenden (siehe `COMPLIANCE.md`, Abschnitt 9).
- Die selbst geöffneten Tabs am Ende schließen.
