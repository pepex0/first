# Playbook: Restaurant-Websites mit Resev.it (Florida)

Dieses Playbook führt drei Quellen zusammen:
- unser bisheriges Webdesign-System aus dem Lead-Agenten,
- das Video „Cómo vender páginas web con IA a negocios por $3,000" (Ramiro Cubria, Oktober 2026),
- die Funktionen von Resev.it.

## 1. Das Geschäftsmodell in einem Satz

Die Website ist der Köder, sie ist gratis oder günstig. Verdient wird am **Monatsabo**: Resev.it plus Betreuung der Website. Das Video verkauft das Abo mit drei Mechanismen: Sprachagent, Chat-Agent und Google-Bewertungen. Resev.it bringt alle drei schon mit, dazu Reservierungen, Anzahlungen und Takeout.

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

## 2. Ablauf vom Lead bis zum Abschluss

1. **Leads suchen.** Der Lead-Agent sucht Restaurants und liefert ein Sheet mit Name, Telefon, Website ja/nein, Link, E-Mail, Adresse, Maps-Link, Küche, Rating, Anzahl Bewertungen, Place ID und vorhandenem Reservierungstool. Ketten und Fast Food sind ausgeschlossen.
2. **Prüfen, „Architekt"-Rolle.** `python -m leadagent dossier` erzeugt pro Lead:
   - was die Website hat und was ihr fehlt,
   - altes gegenüber neuem Design-System (die Markenfarbe bleibt),
   - Verkaufsargumente,
   - Website-Gerüst,
   - Abo-Plan,
   - einen **Bau-Prompt** (`data/reports/prompts/<id>-<name>.md`). Das entspricht Claudes Prompt im Video.
3. **Bauen, „Maurer"-Rolle.** Bau-Prompt in Base44, Lovable oder v0 einfügen, die Seite bauen lassen, auf der Gratis-Subdomain veröffentlichen. Das dauert etwa 10 Minuten. Fotos von Google Maps oder Instagram des Restaurants nur als Vorschau verwenden, im echten Projekt nur mit Erlaubnis.
4. **Anrufen statt mailen.** Fast niemand ruft an, genau deshalb funktioniert es. Die Demo-Seite gleich mitschicken (siehe Skript unten).
5. **Abschluss.** Website gratis oder für eine kleine Einrichtungsgebühr, dazu Resev.it Professional und die Betreuung als Monatsabo. Dann werden die Platzhalter im Bau-Prompt ersetzt:
   - `{{RESEVIT_BOOKING_URL}}`
   - `{{RESEVIT_TAKEOUT_URL}}`
   - `{{RESEVIT_AI_PHONE_NUMBER}}`
6. **Monat 2–3.** Anzahlungen, Unified Inbox, Takeout, Local SEO, Backoffice. Die Reihenfolge steht im Dossier unter „Upsell nach dem Launch".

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

## 5. Gesprächsleitfaden (Telefon, Englisch)

> Hi, is this the owner or manager? I'm {Name}, I build websites for restaurants here in {City}.
> I noticed {Aufhänger: you don't have a website / guests can only book by phone / you pay OpenTable per cover}.
> I went ahead and built you a new version, free, no strings attached. Can I text you the link?

Wenn der Inhaber Interesse zeigt:

> The site is yours. What actually makes you money is what's behind the "Reserve" button: guests book 24/7,
> an AI host picks up the phone when you're slammed, and no-shows put down a deposit. That's {Preis} a month,
> and one extra table on a Friday covers it.

Aufhänger nach Situation, aus der Spalte `Reservation Tool` des Sheets:

| Situation | Aufhänger |
|---|---|
| Keine Website | „Guests searching Google for {cuisine} in {area} can't find you." |
| Website ohne Online-Reservierung | „After 10 p.m. nobody can book a table with you, and they book next door." |
| OpenTable / Resy / SevenRooms | „You're paying per cover for guests who already know you. With your own booking page, that's $0 per cover." |
| Nur Instagram | „Your DMs are your reservation line. We put them in one inbox with an assistant that replies instantly." |

## 6. Regeln für die Kontaktaufnahme (USA/Florida)

- **Anrufe** an die Geschäftsnummer zu Geschäftszeiten sind der Hauptweg. Keine automatischen Anrufe und keine aufgezeichneten Ansagen.
- **SMS** erst, wenn der Inhaber am Telefon zugestimmt hat. Für automatische Nachrichten gelten in Florida der Florida Telephone Solicitation Act (FTSA) und der TCPA.
- **E-Mail** an Firmenadressen ist nach CAN-SPAM erlaubt, wenn sie einen echten Absender, eine Postadresse und eine Abmeldemöglichkeit enthält, und Abmeldungen sofort beachtet werden. Ein automatischer Massenversand ist **nicht** Teil des Lead-Agenten.
- Ist das unklar, vor dem Start kurz rechtlich prüfen lassen. Das hier ist keine Rechtsberatung.

## 7. Offene Punkte

- Englische Mini-Audits und Gesprächsaufhänger im Lead-Agenten. Die Texte in `findings_es.yaml` und `hooks.py` sind noch spanisch. Für US-Leads ohne Website sind die Dossier-Argumente schon englisch.
- Echte Resev.it-Preise in `config/upsells.yaml` eintragen (`price`). Im Moment steht dort nur der Tarifname.
- URL-Schema der öffentlichen Resev.it-Buchungsseite klären. Dann kann der Bau-Prompt den Link direkt einsetzen statt eines Platzhalters.
