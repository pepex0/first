# Playbook: Restaurant-Websites mit Resev.it (Florida)

Dieses Playbook führt drei Quellen zusammen:
- unser bisheriges Webdesign-System aus dem Lead-Agenten,
- das Video „Cómo vender páginas web con IA a negocios por $3,000" (Ramiro Cubria, Oktober 2026),
- die Funktionen von Resev.it.

## 1. Das Geschäftsmodell in einem Satz

Die Website ist der Köder, sie ist gratis oder günstig. Statt anzurufen wie im Video schicken wir sie per E-Mail. Verdient wird am **Monatsabo**: Resev.it plus Betreuung der Website. Das Video verkauft das Abo mit drei Mechanismen: Sprachagent, Chat-Agent und Google-Bewertungen. Resev.it bringt alle drei schon mit, dazu Reservierungen, Anzahlungen und Takeout.

Dem Inhaber ist das Design egal. Ihn interessiert nur: **Bringt es mir Geld, oder spart es mir Geld?** Jedes Argument muss eine dieser beiden Fragen beantworten.

| Mechanismus im Video | Resev.it-Funktion | Bringt Geld / spart Geld |
|---|---|---|
| KI-Sprachagent nimmt Anrufe an | **AI Voice Agent** (Phone Assistant: Setup, Knowledge Base, Call Logs, Usage & Billing) | Keine verpasste Reservierung im Service, kein zusätzlicher Host nötig |
| Chat-Agent auf der Website | **AI Assistant** + **Unified Inbox** (WhatsApp, Instagram Direct, Facebook Messenger) | DMs werden sofort beantwortet, auch nachts |
| Google-Bewertungen automatisieren | **Reviews** | Bessere Position in Google Maps und damit Gäste ohne Werbekosten |
| (nicht im Video) | **Reservations & Calendar, Public Booking Page, Floor Plan** | Keine Provision pro Gast wie bei OpenTable oder Resy |
| (nicht im Video) | **Deposits** | Weniger No-Shows an Freitagen und Feiertagen |
| (nicht im Video) | **Takeout Orders** | Keine 15–30 % Provision an Liefer-Apps |
| (nicht im Video) | Staff & Shifts, Time Tracking, Payroll, Cash Register, Receipt Scanner & AI, Finance Dashboard, Procurement | Ein Werkzeug statt fünf |

### Resev.it-Tarife (laut Feature-Vergleich)

| | Starter | Professional | Enterprise |
|---|---|---|---|
| Reservierungen, Buchungsseite, Tischplan, Schichten, Zeiterfassung | ✓ | ✓ | ✓ |
| Anzahlungen, Payroll, Unified Inbox, WhatsApp/FB/IG, Kasse, Belegscanner, Finanzen, Takeout, AI Assistant, **AI Voice Agent** | – | ✓ | ✓ |
| Kiosk-Modus | – | – | ✓ |
| Mitarbeiter / Standorte | 3 / 1 | 15 / 1 | ∞ / ∞ |

**Faustregel:** Das Video-Modell braucht den Sprachagenten, also **Professional** als Standardangebot. Starter nur als Einstieg für sehr kleine Cafés. Enterprise ab zwei Standorten.

## 2. Ablauf vom Lead bis zum Abschluss (nur E-Mail, Base44 Free)

Wir rufen nicht an. Der ganze Vertrieb läuft per E-Mail. Base44 nutzen wir im kostenlosen Plan, deshalb gibt es
keine Verbindung zwischen Lead-Agent und Base44: Prompts werden von Hand kopiert.

1. **Leads suchen.** `python -m leadagent lead-list --stadt … --require email --count 100 --out …` liefert das
   Sheet: Name, Telefon, Website ja/nein, Link, **E-Mail (Pflicht)**, Adresse, Maps-Link, Küche, Place ID,
   Reservierungstool.
2. **Base44-Paket erzeugen.** `python -m leadagent base44-pack --input <sheet.csv> --out data/base44` liest jede
   Restaurant-Website höflich aus (robots.txt, 1 Anfrage/s) und schreibt pro Restaurant:
   - **Priorität**:
     - A: kein Reservierungstool.
     - B: nutzt OpenTable, Resy oder ein ähnliches Tool.
     - C: vorerst nicht anschreiben (Counter-/Lieferkonzept, Gruppe, Kette).
   - **Base44-Prompt** für einen Durchlauf: echte Texte, Speisekarte mit Preisen, Öffnungszeiten, Foto-URLs,
     Markenfarbe, Reservierungs-Modal „powered by Resev.it", Banner „Concept preview … not the official website".
   - **E-Mail-Sequenz** auf Englisch: Erstmail und zwei Follow-ups, mit einem Aufhänger, der auf der Website
     überprüft wurde.
3. **In Base44 bauen.** Prompt komplett einfügen und einmal abschicken. Im Free-Plan sind die Nachrichten pro Monat
   begrenzt, deshalb ist jeder Prompt so gebaut, dass die Seite in einem Durchlauf fertig wird. Danach nur noch
   gezielt nachbessern, wenn etwas wirklich kaputt ist. Seite veröffentlichen (Gratis-Subdomain reicht für die
   Demo), Link kopieren.
4. **E-Mail senden.** Im Paket den Demo-Link einsetzen, Betreff und Text kopieren und aus deinem eigenen Postfach
   senden. Im Sheet Status, Demo-Link und Datum eintragen.
5. **Nachfassen.** Follow-up 1 nach 3 Werktagen, Follow-up 2 nach 7 weiteren Tagen, dann Schluss.
   Abmeldungen („no") sofort im Sheet markieren und nie wieder anschreiben.
6. **Abschluss.** Website gratis oder für eine kleine Einrichtungsgebühr, dazu Resev.it Professional und die
   Betreuung als Monatsabo. Im echten Projekt das Reservierungs-Modal durch die echte Resev.it-Buchungsseite
   ersetzen, die Fotos nur mit Erlaubnis des Restaurants verwenden und den Vorschau-Banner entfernen.
7. **Monat 2–3.** Anzahlungen, Unified Inbox, Takeout, Local SEO, Backoffice (Reihenfolge wie im Dossier unter
   „Upsell nach dem Launch").

**Tempo:** Lieber 5–10 Demos pro Tag sauber bauen und anschreiben als 100 halbfertige. Mit A-Leads anfangen.

## 3. Wie Website und App zusammenarbeiten

```
Gast googelt «cuban restaurant brickell»
        │
        ▼
Website (Local SEO, Schema.org Restaurant, HTML-Speisekarte)
        │
        ├── «Reserve a Table» ─────► Resev.it Public Booking Page ─► Kalender + Tischplan
        │                                   (ab 8 Personen / Feiertag: Deposit)
        ├── Telefon (tel:) ────────► Resev.it AI Voice Agent ─────► bucht direkt in den Kalender
        ├── «Order Takeout» ───────► Resev.it Takeout Orders ─────► Kasse
        ├── WhatsApp / Instagram ──► Resev.it Unified Inbox + AI Assistant
        └── nach dem Besuch ───────► Resev.it Reviews ─► Google-Bewertung ─► besseres Maps-Ranking
```

Die Website ist also kein Schaufenster mehr. Sie ist **der Eingang zu Resev.it**. Ohne App ist sie für den Inhaber „nur Design". Mit App ist sie eine Maschine für Reservierungen.

## 4. Design-Regeln für Restaurant-Websites

Die Regeln sind in `config/design_systems.yaml` (`restaurante`) und `config/design_types.yaml` hinterlegt.

| Design-Typ | Für wen | Stil | Preisrahmen (Vorschlag) |
|---|---|---|---|
| **Mesa Local** | Nachbarschaftsrestaurant, Café, Taquería, Seafood-Shack | Warm, Fraunces + Inter, Akzent Amber | Website 0–500 $ + Resev.it + 99–199 $/Monat Betreuung |
| **Mesa Premium** | Fine Dining, Steakhouse, Rooftop, mehrere Standorte | Dunkel-elegant, Cormorant + Inter, Akzent Messing | Website 500–1.500 $ + Resev.it Pro/Enterprise + 199–399 $/Monat |

Was aus unserem bisherigen System übernommen wurde:
- Die **Markenfarbe der alten Seite bleibt**, nur der Kontrast wird angepasst.
- Eine feste **Leiste unten auf dem Handy**, für Restaurants mit Call · Reserve · Order.
- Click-to-Call, Karte, Öffnungszeiten, Schema.org.
- Keine erfundenen Bewertungen, Preise oder Auszeichnungen, sondern Platzhalter.

Was aus dem Video dazukommt, also das, was das Claude-Audit im Video bemängelt hat:
- Der Haupt-Button ist ein Button, kein Textlink, und steht im Header, im Hero, in der Leiste und am Ende der Seite.
- Region und Viertel stehen gleich in der Überschrift („Cuban kitchen in Brickell").
- Vertrauensleiste direkt unter dem Hero: Sterne, Anzahl Bewertungen, Presse, „seit …".
- Die Geschichte des Inhabers mit Foto statt eines leeren „About us".
- Eine zweite Kontaktmöglichkeit für Leute, die noch nicht buchen wollen: Private Events & Catering.
- FAQ mit den echten Fragen: Parken, Dresscode, Allergene, Kinder, Hunde, Gruppen.

Was speziell für Restaurants in den USA gilt:
- **Speisekarte als HTML**, kein PDF und kein Foto der Karte. Das ist besser für Google, das Handy und die Barrierefreiheit.
- **ADA / WCAG 2.1 AA**: Florida gehört zu den Bundesstaaten mit den meisten Klagen wegen nicht barrierefreier Websites. Deshalb immer Accessibility Statement, Alt-Texte, Kontrast und Tastaturbedienung.
- Rechtliche Seiten: Privacy Policy und Accessibility Statement. Das spanische Aviso legal und das RGPD-Cookie-Banner fallen weg.

## 5. E-Mail-Leitfaden (Englisch)

Die fertigen Texte pro Restaurant stehen im Base44-Paket. So sind sie aufgebaut:

- **Betreff:** „I built a new website concept for {Name}". Kurz, persönlich, kein Werbe-Wortlaut.
- **Erster Satz:** ein konkreter, überprüfter Aufhänger, zum Beispiel:
  - „there's no way to book a table on your website"
  - „your menu is a PDF"
  - „you take reservations through OpenTable – OpenTable bills per cover for network bookings"
- **Beweis:** der Link zur fertigen Demo. Das ist der Trick aus dem Video: Der Inhaber sieht fertige Arbeit statt
  eines Angebots.
- **Ein einziger nächster Schritt:** „Would you like me to walk you through it in 10 minutes?"
- **Fußzeile:** dein Name, Firmenname, Postadresse und der Satz zur Abmeldung (Pflicht nach CAN-SPAM).

Bei Antworten verkauft man das Abo, nicht die Website:

> The site is yours. What actually makes you money is what's behind the "Reserve" button: guests book 24/7,
> an AI host picks up the phone when you're slammed, and no-shows put down a deposit. That's {Preis} a month,
> and one extra table on a Friday covers it.

Aufhänger nach Situation, aus der Spalte `Reservation Tool` des Sheets:

| Situation | Aufhänger |
|---|---|
| Keine Website | „People searching Google for {cuisine} near {city} don't find you." |
| Website ohne Online-Reservierung | „After hours, guests can only call – or book next door." |
| OpenTable | „OpenTable bills per cover for network bookings plus a monthly plan." |
| Resy / SevenRooms / Yelp | „That's a separate monthly platform just for reservations – Resev.it does reservations, phone, inbox and takeout in one app." |

## 6. Regeln für E-Mails (USA/Florida, CAN-SPAM)

- Echter Absender und ein ehrlicher Betreff, keine „Re:"-Tricks bei der ersten Mail.
- Postadresse des Absenders in jeder Mail (ein Postfach bei einem Postdienst oder eine private Mailbox
  reichen).
- Eine einfache Abmeldung („reply \"no\"") anbieten und innerhalb von 10 Werktagen umsetzen. Am besten sofort im
  Sheet eintragen.
- Nur an Firmenadressen schreiben, die das Restaurant selbst veröffentlicht hat (so ist das Sheet gebaut). Einzeln
  aus dem eigenen Postfach senden, keine gekauften Listen, kein Massenversand-Tool am Anfang.
- **Zustellbarkeit:** neue Absender-Domain langsam aufwärmen (am Anfang 10–20 Mails pro Tag), SPF/DKIM/DMARC
  einrichten, nur ein Link pro Mail, keine Anhänge.
- **Demo-Seiten:** Der Banner „Concept preview … not the official website" bleibt drin, damit niemand die Demo
  für die echte Seite des Restaurants hält. Das Reservierungs-Modal speichert nichts.
- Im Zweifel kurz rechtlich prüfen lassen. Das hier ist keine Rechtsberatung.

## 7. Offene Punkte

- Englische Mini-Audits und Gesprächsaufhänger im Lead-Agenten. Die Texte in `findings_es.yaml` und `hooks.py` sind noch spanisch. Für US-Leads ohne Website sind die Dossier-Argumente schon englisch.
- Echte Resev.it-Preise in `config/upsells.yaml` eintragen (`price`). Im Moment steht dort nur der Tarifname.
- URL-Schema der öffentlichen Resev.it-Buchungsseite klären. Dann kann der Bau-Prompt den Link direkt einsetzen statt eines Platzhalters.
