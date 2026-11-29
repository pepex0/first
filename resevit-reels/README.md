# Resev.it motion graphic reels 1–5

Built from the storyboard doc "Resev.it – Motion Graphic Reels: Storyboards 1–5" and the app screenshots.
Motion graphics only (no sketch panel). 1080 × 1920, 30 fps, H.264 + AAC, loudness -14 LUFS.

| Reel | File | Length |
|------|------|--------|
| 1 · Your phone never stops ringing | renders/resevit-reel1.mp4 | 22 s |
| 2 · Table booked in 3 seconds | renders/resevit-reel2.mp4 | 20 s |
| 3 · The Chef's View | renders/resevit-reel3.mp4 | 23 s |
| 4 · Bookkeeping? Done. | renders/resevit-reel4.mp4 | 22 s |
| 5 · Shifts without the chaos | renders/resevit-reel5.mp4 | 21 s |

## Rebuild
```bash
npm install
./build.sh 3 0      # reel number, music key
```
- `reels/reelN.html`: one page per reel; `window.__seek(t)` renders any frame deterministically.
- `render.mjs`: Playwright frame capture → ffmpeg.
- `audio.py`: synthesized SFX + 115 BPM bed (no samples), mixed on the cue list each reel exports.
- `lib/`: shared styles, timeline engine, UI parts, end card, recreated logo.
