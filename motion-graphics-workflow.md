# Motion Graphics Workflow: Sketch → Animation Reels

Aus der Session „Animation framework für Apps“ (15.–17.11.2026) zusammengetragen.
Das Projekt selbst (Code, Renders, Skizzen) liegt auf deinem PC unter `C:\Claude Code\sketch-anim\`.

---

## 1. Format

- Vorbild: YouTube Short `youtube.com/shorts/CTCQa1hUqCU`, analysiert in 30 fps.
- Bild 9:16, 1080x1920, ca. 20–24 s.
- **Links:** Panel „Drawing“ mit einer Fineliner-Skizze.
- **Rechts:** Panel „✳ Opus 5.5“ mit der Animation (Panelgröße 492x876).
- Thema: Ein reales Objekt aus der Skizze verwandelt sich in eine App.
- Kein Schnitt: Szenen gehen durch Morph oder Transformation ineinander über.

## 2. Die 8 Regeln (vom User festgelegt)

1. **Nie Stillstand.** Es bewegt sich immer etwas: Kamera-Zoom, Push, Pan oder ein Objekt. Auch beim Claim gibt es kein Standbild.
2. **Durchgehende Transitions.** Jeder Übergang ist ein Morph, ein Carry oder ein Match. Im rechten Panel gibt es nie einen harten Schnitt.
3. **Fokus immer in der Bildmitte.** Die Kamera folgt dem Objekt, damit es zentriert bleibt.
4. **Blender für alles Aufwendige** (3D-Objekte, Partikel, Volumen, 3D-Phone). HyperFrames nur für UI und 2D.
5. **Premium-Oberflächen:** Glas, Glanz, Korn, weiche Schatten, Lichtreflexe. Flache Flächen wirken billig.
6. **Am Ende ein getippter CTA**, z. B. `Comment "MOTION" for the workflow`, Buchstabe für Buchstabe in der Mitte.
7. **Ein durchgehender Take** (ab Video 003): eine Blender-Szene, eine Kamera. Die App-UI läuft als animierte Textur auf dem Display.
8. **Reale Objekte 1:1.** Das iPhone hat Kamera-Plateau mit 3 Linsen, Blitz, LiDAR, Dynamic Island, Seitentasten, Antennenlinien und Titanrahmen. Nichts weglassen.

Weitere Vorgaben:
- Keine Musik, nur SFX. Es gab keine Musikquelle (kein HeyGen CLI, kein MusicGen).
- Kein Apple-Logo, keine fremden Marken.

**So wendest du sie an:** Jede Einstellung im Storyboard nennt Kamera- oder Objektbewegung, Fokuspunkt und Tool (Blender oder HyperFrames). Vor dem Render prüfst du jeden Übergang mit Snapshots davor und danach.

## 3. Tools

| Tool | Wofür | Details |
|------|-------|---------|
| **HyperFrames 0.9.50** | Display-UI, Rahmen, SFX, finaler Render | Immer `npx -y hyperframes@0.9.50`. Ohne Versionsangabe wurde die fehlende 0.9.51 gezogen. |
| **Blender 5.2** | Der 3D-Take | Headless: `blender.exe -b -P script.py -- args`. Cycles OptiX (RTX 3060), AgX, Motion Blur, DOF mit Track-To-Ziel. |
| **Edge headless** | Skizzen als PNG | SVG-Skizzen mit Wobble-Filter und der Schrift Caveat. |
| **ffmpeg** | Take kodieren, Lautheit | crf 14; loudnorm auf -14 LUFS |

HyperFrames-Vertrag:
- `class="clip"` mit `data-start` / `data-duration`
- `window.__timelines`
- Szenen in `<template>`
- Befehle: `check`, `snapshot`, `render` (`-q delivery`, `--format png-sequence`), `audio --json` (Peak/LUFS), `lint`

## 4. Pipeline pro Video (ab 003)

Nummer = nächste freie nach dem höchsten `video-0XX`.

1. **Storyboard:** `STORYBOARD-0XX.md` mit 6 Beats auf ca. 22 s, je mit Kamera-/Objektbewegung und Fokus.
2. **Skizzen:** `skizzen-0XX/scenes.mjs` + `build.mjs`, Struktur aus `skizzen-005/`.
   - 6 Fineliner-Skizzen, PNG via Edge headless.
   - Helfer: `t`, `note`, `arrow`, `curveArrow`, `phone`, `scribbleLine`, `flame`.
3. **Display-UI:** `screen-0XX/` als HyperFrames-Projekt mit 600x1286, Vorlage `screen-005/`.
   - App-UI und Kommentar-CTA werden als PNG-Sequenz gerendert:
     `npx -y hyperframes@0.9.50 render --format png-sequence`
4. **Blender-Take:** `blender-0XX/scene_0XX.py`.
   - Das iPhone kommt aus `blender-003/iphone.py` (`build_iphone`, `studio`).
   - 492x876, 30 fps, ca. 660 Frames.
   - Erst Testframes mit wenig Samples (alle ~60 Frames, Kontaktbogen), korrigieren, dann Final.
   - Einen Abschnitt neu rendern: `--range a,b`.
5. **Take kodieren:** `take.mp4` mit ffmpeg, crf 14.
6. **Rahmen:** `wrapper-0XX.mjs` (Vorlage `wrapper-005.mjs`), dann `node build-wrapper.mjs wrapper-0XX.mjs`.
   - Erzeugt `video-0XX/index.html` mit Labels, Skizzen-Clips, `<video id="take" src="assets/take.mp4" muted>`, SFX-`<audio>`-Tags, Korn und Glow.
7. **Prüfen:** `npx -y hyperframes@0.9.50 check` mit 0 Fehlern, dann Snapshots an jedem Beat ansehen.
8. **Render:** `npx -y hyperframes@0.9.50 render -q delivery`, dann Lautheit angleichen:
   ```
   -af "loudnorm=I=-14:TP=-1.5:LRA=11,volume=3.4dB,alimiter=limit=0.82:attack=1:release=50:level=false"
   ```
   Ziel -14 ±1 LUFS. Ergebnis: `video-0XX/renders/<name>-v1-final.mp4`.

**SFX-Timing:** Jeder Effekt startet bei `Ereignis + 1/30 − Peak`. Den Peak misst `hyperframes audio`.

## 5. Das 1:1-iPhone (`blender-003/iphone.py`)

- Maße: B 71,5 / H 149,6 / T 8,25 mm, Ecke 12 mm, Rand 1,55 mm, Squircle-Exponent 4,2.
- Funktionen:
  - `outline()`, `prism()`, `plane_outline()`, `cyl()`, `rbox()`
  - `principled(name, base, metallic, rough, coat, coat_rough, aniso, thin_film, ior)`
  - `add_micro_bump(m, scale, strength)`
  - `screen_material(path, sequence_frames, strength)`
  - `build_iphone(screen, sequence_frames, finish)`: Display zeigt nach −Y.
  - `studio(dark, key)`: Lichter Key, Strip, Rim, BackFill (110 W), Top.
- Teile:
  - Titanrahmen mit Anisotropie und Micro-Bump.
  - Frontglas, mattes Rückglas (`#7f7b75`).
  - Dynamic Island 20,5x6,2 mm mit Frontkamera.
  - Action-Button, Lautstärke, Seitentaste, Camera Control (Saphir).
  - Antennenbänder, USB-C, Lautsprecherlöcher.
  - Kamera-Plateau 38 mm.
  - 3 Linsen: Titanring, Tubus, beschichtetes Element (Thin Film 520), Saphir (IOR 1,76).
  - Blitz, LiDAR, Mikrofon. Kein Logo.

## 6. Die fertigen Videos (als Vorlagen)

| Nr | Name | Objekt → App | Kern-Idee |
|----|------|--------------|-----------|
| 001 | Streak | Flamme → Habit-Tracker | 19 s, noch geschnittene Szenen, 29 SFX |
| 002 | Nimbus | Wolke → Wetter | 24,8 s, Blender-Shots als Alpha-WebM, 31 SFX |
| 003 | Pulse | Vinyl → Musik-Player | Erster Single Take, 675 Frames. EQ-Balken in 3D synchron zur UI. |
| 004 | Lumen | Blende/Objektiv → Kamera | Irisblende (7 Lamellen) öffnet sich, Flug hindurch. Explodiertes Objektiv landet in der iPhone-Kamera. Auslöser-Lichtblitz, Fotokarten fliegen aus der Galerie. |
| 005 | Glow | Edison-Birne → Smart-Light | Birne bläst sich aus der Skizze auf, der Glühfaden wird zum einzigen Licht. Helligkeit und Kelvin laufen synchron zur App. 12 Party-Birnen, Kameraflug, Sleep. |

Ideen-Pool für neue Videos: Uhrwerk→Wecker, Kompass→Navi, Kaffeemaschine→Barista, Pflanze→Garten, Würfel→Spiele, Fahrradkette→Fitness, Sanduhr→Fokus-Timer, Sparschwein→Finanzen, Papierflieger→Mail, Schloss→Passwort, Globus→Reisen, Thermometer→Gesundheit.

## 7. Fehler und Lösungen (Gotchas)

**HyperFrames**
- Zeigt `HYPERFRAMES_BROWSER_PATH` auf ein fehlendes Chrome: `unset`, dann `npx hyperframes browser ensure`.
- Kein `tl.call` für Zustände, das ist nicht seek-sicher. Stattdessen `onUpdate`, `set` oder Opacity-Spans.
- Template-Literals in `querySelector` sind ein Lint-Fehler. Nimm `querySelectorAll` mit Index.
- Zwei Tweens auf derselben Property dürfen sich nicht überlappen.
- Ein Gradient-Text auf dem Parent ignoriert die Opacity der Spans. Lege den Gradient auf die Spans.

**Edge-Screenshots**
- Edge schreibt asynchron und hat eine Mindestbreite. Lösung: `body{position:relative}`, Fenster 600x900, warten, mit ffmpeg croppen.

**Blender**
- Lichter: `visible_camera=False`.
- Das Display spiegelte Softboxen als weiße Flächen. Display-Coat (0,12) und Specular (0,08) niedrig halten.
- Glas wirkt im Dunkeln schwarz. Dahinter braucht es einen leuchtenden Hintergrund oder Lichtringe.
- Metaball-Wolken verschmieren mit Motion Blur. Dort `ob.cycles.use_motion_blur=False`.
- Eine SSS-Wolke vor einem Halo bekommt einen matschigen Kern. Subsurface niedrig halten.
- Close-ups von Glühbirnen wirken schnell zu neon. Kamera weiter weg, Emission runter.
- Kamerapfade prüfen, damit die Kamera nicht hinter dem Objekt landet.
- Renderzeit: ca. 26 min für 675 Frames bei 48 Samples. Lieber Samples senken als den Take vereinfachen.

**Audio**
- loudnorm allein reichte nicht (-17,3 LUFS). Erst mit `volume=+3.4dB` und `alimiter=limit=0.82` kam -14,3 heraus.

**Umgebung (Windows-PC)**
- `python` fehlt, nimm `py` oder node.

## 8. Automatisierung: täglich 2 Reels

- Ein geplanter Task `daily-sketch-anim-reels` läuft täglich um 18:00 im Auto-Modus und führt `sketch-anim/DAILY-REELS.md` aus.
- **Fortsetzbar:** `daily/YYYY-MM-DD/STATUS.json` hält den Stand. Nach einem Abbruch (z. B. Token-Limit) macht der nächste Lauf dort weiter. Blender-Frames, die schon in `frames/` liegen, werden übersprungen.
- **Keine Wiederholung:** `IDEEN-LOG.md` listet alle Objekte und App-Themen.
- **Upload:** über Google Drive für Desktop. Der Task kopiert nach `G:\Meine Ablage\Sketch-Anim Reels\YYYY-MM-DD\` und prüft die Dateigröße. Getestet am 17.11. mit 11 MB.
  - Der Drive-Connector selbst schafft keine großen Binärdateien.
- **Bericht:** `daily/YYYY-MM-DD/BERICHT.md` mit Ideen, Pfaden, LUFS, Upload-Status und Schwächen.
