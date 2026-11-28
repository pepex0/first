# YoReparo! – Fotos & Videos (Gemini / Google Flow)

Die Seite läuft bereits mit **echten Projektfotos** und den Leistungsbildern der alten Website.
Die Prompts unten sind **optionale Upgrades**. Fertige Dateien nach `static/img/` bzw.
`static/video/` legen und `python websites/build.py yoreparo` ausführen.
Bilder vorher optimieren: `python websites/tools/optimize_images.py ORDNER static/img name=datei.png`.

Stil für alles: Markenfarben Gelb `#f5cc00` + Schwarz, warmes Tageslicht, realistische spanische
Wohnung (Valencia), keine Gesichter in Nahaufnahme, keine Logos/Schrift im Bild.

## 1. Hero-Video (Google Flow / Veo) – höchste Wirkung
- **Datei:** `static/video/hero.mp4` · 1920×1080 · 8–10 s · Loop · ohne Ton · H.264, Ziel < 3 MB
- **Prompt:**
  > Cinematic slow dolly shot through a bright, freshly renovated apartment in Valencia, Spain.
  > Morning sunlight through large aluminium sliding doors onto a terrace with city view. Light oak
  > laminate floor, white walls, a modern bathroom with walk-in glass shower visible through a door.
  > In the foreground a yellow-and-black tool bag rests on the floor. Calm, clean, premium,
  > realistic, 35mm, shallow depth of field, no people, no text, seamless loop.
- Danach in `site.yaml` die Zeile `hero_video:` einkommentieren. Das Video liegt mit 22 % Deckkraft
  hinter dem dunklen Hero und lädt nicht bei „Bewegung reduzieren“.

## 2. Vorher/Nachher-Video für Social & Startseite (Google Flow)
- **Prompt:** Bild 1 = `static/img/cocina-antes.webp`, Bild 2 = `static/img/cocina-despues.webp`
  als Start-/Endframe:
  > Smooth timelapse-style transformation of the same kitchen from old dark wooden cabinets to a
  > modern white glossy kitchen with marble-effect countertop and LED ceiling panel. Same camera
  > angle, steady, realistic, 6 seconds.

## 3. Hochauflösendes Hero-Foto (Gemini / Imagen) – Ersatz für Social-Vorschau (og:image)
- **Datei:** `static/img/og-hero.webp` · 1200×630
- **Prompt:**
  > Photorealistic wide shot of a renovated Mediterranean apartment living room opening to a sunny
  > terrace through large black aluminium sliding doors, light wood floor, white walls, a yellow and
  > black professional tool bag on the floor in the corner, soft daylight, architectural photography.

## 4. Team-Foto (nur echt!)
Für „Sobre nosotros“ bringt ein **echtes** Foto von Sergio und dem Team vor der Tienda in
Av. Baleares 41 mehr als jedes KI-Bild. Beim Kundentermin fragen.

## Vor dem Livegang beim Kunden erfragen
- Razón social, CIF, Registerdaten → `site.yaml` → `business.legal` (Aviso legal / Privacidad)
- Öffnungszeiten (bisher nirgends angegeben, deshalb nicht auf der Seite)
- Google-Bewertungsnote und -anzahl (Badge im Hero möglich)
- genaue Koordinaten (`business.geo`) und Freigabe der Projektfotos
- `demo: false` setzen → noindex fällt weg, sitemap.xml wird erzeugt
