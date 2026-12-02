# Übergabe: Restaurant-Demos bauen (Florida, Resev.it)

Stand 2.12.2026. Diese Datei ist der Startpunkt für die Session, die die Demo-Websites baut.
Hintergrund und Vertriebsmodell: [restaurant-playbook.md](restaurant-playbook.md).

## Auftrag

Für die Restaurants mit wirklich veralteter Website je eine Demo-Website bauen. Claude designt und
baut sie selbst als statische Seite (HTML/CSS/JS), prüft sie per Screenshot gegen die aktuelle Seite
und liefert pro Restaurant einen Ordner und eine ZIP-Datei. Base44 wird dafür **nicht** genutzt.
Der Nutzer stellt die Seite per Netlify Drop online.

**Wichtig:** echte Inhalte der aktuellen Seite plus **Animationen und Motion**.

## Was wir gelernt haben (nicht wiederholen)

1. **Nur echte Redesign-Kandidaten bauen.** Die meisten Restaurants in Florida haben professionelle
   Seiten. Eine Demo neben einer guten Seite wirkt wie ein Rückschritt. Die Einordnung steht im
   Google Sheet „Florida Gastro Leads – Resev.it", Spalte U („Website Check").
2. **Originalbilder statt Vorschaubilder.** Wix: URL ohne den `/v1/...`-Teil.
   WordPress: `-1024x683` am Dateinamen entfernen. Squarespace: `?format=2500w`.
   Danach mit ffmpeg auf höchstens 1400 px Breite verkleinern (JPEG, q 4).
3. **Keine Platzhalter auf der Demo**, also keine „[Google review]"- oder „[Dish name]"-Felder.
   Nur zeigen, was echt ist. Was fehlt, lässt man weg.
4. **Nichts erfinden:** keine Preise, Bewertungen, Auszeichnungen oder Gerichte, die nicht auf
   der Seite des Restaurants stehen. Steht die Speisekarte nur als Bild da, das Bild ansehen und
   abschreiben.
5. **Hinweisbalken** ganz oben: „Concept preview prepared for {Name} by {{YOUR_NAME}} – not the
   restaurant's official website." Das Buchungsfenster speichert und sendet nichts.
6. Vor der Abgabe immer per Screenshot prüfen: Desktop 1366 px und Handy 390 px, kein horizontales
   Scrollen, keine Fehler in der Konsole.

## Vorlage

`demos/reference/kellys-landing/index.html` ist die erste fertige Demo. Was sie schon kann und was
alle Demos können sollen:
- feste Kopfzeile mit „Reserve a Table", Hero mit echten Fotos, Vertrauensleiste;
- Lieblingsgerichte mit Preis, Tagesangebote mit „today"-Markierung (wenn vorhanden);
- komplette Speisekarte als Text mit Reitern;
- Geschichte mit Unterschrift, Öffnungszeiten mit „Open now" in Florida-Zeit, Karte, FAQ aus echten
  Angaben;
- Buchungsfenster „powered by Resev.it", „Order Takeout", Handy-Leiste Call · Reserve · Menu;
- **Resev.it-Konfiguration** ganz oben im Script:
  `const RESEVIT = { bookingUrl, takeoutUrl, phone, phoneLabel }`. Leer bedeutet Vorschau,
  ausgefüllt bedeutet live (Buttons öffnen die Resev.it-Seiten, die Telefonlinks gehen an den
  KI-Assistenten).

**Noch zu ergänzen: Motion.** Gestaffelter Einstieg im Hero, langsamer Zoom auf das Hero-Foto,
Abschnitte blenden beim Scrollen ein (Inhalt muss ohne JavaScript sichtbar bleiben), hochzählende
Zahlen in der Vertrauensleiste, Kopfzeile schrumpft beim Scrollen, Hover-Effekte auf den
Gerichtskarten, weiche Übergänge bei den Menü-Reitern. `prefers-reduced-motion` beachten. Kein
schweres Framework.

**Jede Seite bekommt einen eigenen Look:** Farben aus der Marke des Restaurants, eigenes
Schriftpaar, eigener Hero-Aufbau. Gemeinsam bleibt nur das technische Gerüst, damit es nicht nach
Baukasten aussieht.

## Inhalte sammeln

`node tools/grab_site.js '[["slug","https://…"]]' <zielordner>` beachtet robots.txt und speichert
Text, Links und Bildliste von Startseite und Unterseiten (Speisekarte, About, Öffnungszeiten …) als
`pages.json`. Playwright und Chromium sind in der Cloud-Umgebung vorinstalliert.

## Restaurants (Spalte U = „VERALTET" oder „KEINE WEBSITE")

| Restaurant | Website | Einschätzung nach erster Durchsicht |
|---|---|---|
| Kelly's Landing (Fort Lauderdale) | kellyslanding.com | **fertig**, nur Motion ergänzen |
| El Cristo Cuban Restaurant (Little Havana) | elcristorestaurant.com | gut: seit 1972, Karte als Text, Catering, Happy Hour |
| Molly Malone's Irish Pub (Tampa) | mollymalonestampa.com | gut: Events, Geschichte, Öffnungszeiten, echte Gästestimmen; Karte nur als Bild |
| El Atlacatl (Miami) | elatlacatlmiami.com | Salvadorianisch, Full Bar, Happy Hour, 30+ Jahre; Karte nur als Bild; Seite auf Spanisch, also EN/ES überlegen |
| Pho 88 (Orlando) | pho88orlando.com | Familienbetrieb seit 2001, Öffnungszeiten; Karte fehlt im Text |
| Big Louie's Pizzeria – Italian Restaurant (Fort Lauderdale) | biglouies.com | seit 1986, noch prüfen |
| Mykonos Grill (Boca Raton) | mykonosgrillrestaurant.com | noch prüfen: Tischservice oder Theke? |
| New York New York (Tampa, Ybor City) | nynypizzeria.com/Ybor_City.html | Pizzeria, noch prüfen: Tischservice? |
| Azteca South Beach (Miami Beach) | aztecasouthbeach.com | aktuelle Seite ohne Gestaltung, starker Aufhänger |
| Peter Pan Diner (Oakland Park) | mypeterpandiner.com | Seite „under maintenance", kaum Inhalte (6–23 Uhr, Telefon, Adresse) |
| Portobello Ristorante (Miami) | keine Website | keine Inhalte und keine Fotos, nur bauen, wenn es Material gibt |
| ~~Jo Bistro~~ | jobistro.com | rauslassen: Theken-Konzept (Açaí, Wraps), Reservierung kein Hebel |
| ~~Trevi Pasta~~ | trevipasta.com | rauslassen: Pasta-Manufaktur/Großhandel, kein Restaurant |

8 Seiten konnten nicht geprüft werden (Spalte U „nicht geprüft"): Kanpai, Lemonica, MP Bodega,
Ocean's Ten, Darios Fort Lauderdale, Delaney's Tavern, Ponte, Boulon Brasserie. Bei Bedarf ansehen.

## Abgabe pro Restaurant

- Ordner `<slug>/` mit `index.html` und `img/`, dazu `<slug>.zip`. Unter `data/demos/` ablegen
  (nicht ins Git: Fotos der Restaurants). Dazu ein Vorher-Nachher-Bild.
- Dem Nutzer schicken und in seinem Browser öffnen, wenn ein Ordner per Remote Control freigegeben
  ist. Sonst ZIP schicken: entpacken und `index.html` doppelklicken, oder per app.netlify.com/drop
  online stellen.
