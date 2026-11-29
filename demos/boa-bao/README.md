# Demo: Boa-Bao Barcelona

Testseite für Lead 1 aus dem Gastro-Dossier (29.11.2026). Reines HTML/CSS/JS, eine Datei, kein Build.

```bash
./fetch_assets.sh          # Fotos von boabao.es laden und als WebP umrechnen (nicht im Git)
python3 -m http.server     # dann http://localhost:8000 öffnen
```

## Was drin ist
- **Hero als Scroll-Reise aus echten Fotos:** Fassade am Letamendi → durch die Tür (Lichtblitz) → Kamera sinkt durch die zwei Etagen → Landung auf dem Pad Thai mit «Reservar mesa». Glut-Partikel und weiche Übergänge.
- **Signatur-Element: Pasaporte.** Stempel-Visa pro Region (aus ihrem eigenen Cocktail-«Passport»), Flugroute Lisboa → Oporto → Barcelona mit Schwalbe (Bordalo-Pinheiro-Golondrinas).
- **Interaktion:** «Sella tu pasaporte» gedrückt halten → Menú Lotus (Gruppen, 47 €) wird freigestempelt.
- Carta in HTML mit echten Preisen aus `BB_Green-Menu_2026_ES`, Cócteles, Bewertungen, Galerie, Delivery, Reservierungsformular (Demo-Erfolgsmeldung, später resev.it), feste Handy-Leiste Llamar · WhatsApp · Reservar, RGPD-Cookie-Banner, Links zu Aviso legal / Privacidad / Cookies.

## Vor einem echten Einsatz prüfen
- Google-Bewertung (4,5 / über 4.000) stammt aus öffentlichen Aggregatoren, im Google-Profil bestätigen.
- Alérgenos pro Gericht fehlen in ihrer PDF-Carta, mit der Küche ergänzen.
- Aviso legal braucht NIF/CIF und Firmenname.

## Upgrade: echtes Scroll-Video (Google Flow / Veo)
1. Startbild = `assets/hero-padthai.webp` oder neues Bild in Gemini:
   «Overhead cinematic shot, dark wooden table in a 1920s Southeast Asian cantina, warm wicker lantern light from above, steam, a jade-green ceramic bowl in the lower third, deep shadows, rich amber and lacquer-red tones, 16:9, no text, no logos, no lettering anywhere.»
2. Flow «Frames to Video», Endbild = Pad Thai im Bowl. Prompt:
   «Slow vertical crane-down from glowing wicker lanterns through drifting steam, descending onto the table until the bowl of pad thai rests centered in the lower half of the frame. One continuous move, no cuts, steam keeps rising, chopsticks lift noodles gently at the end. No text, no logos.»
3. MP4 schicken, dann umkodieren (`ffmpeg -i in.mp4 -an -c:v libx264 -g 4 -crf 22 -movflags +faststart hero.mp4`) und als Scrub-Video in die Bühne einbauen.
