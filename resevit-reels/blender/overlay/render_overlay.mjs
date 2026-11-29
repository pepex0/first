// Render the overlay as 2160x3840 PNG frames with alpha -> VP9 alpha webm, plus the SFX cue list.
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright');
import fs from 'node:fs'; import path from 'node:path'; import { spawn } from 'node:child_process';
const here = path.dirname(new URL(import.meta.url).pathname);
const htmlFile = path.join(here, process.argv[2] || 'overlay.html');
const out = path.join(here, process.argv[3] || 'build'); fs.mkdirSync(path.join(out, 'frames'), { recursive: true });
const b = await chromium.launch();
const total = +(process.argv[4] || 660), W = 4;
let dur, sfx;
await Promise.all(Array.from({ length: W }, async (_, w) => {
  const p = await b.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 2 });
  await p.goto('file://' + htmlFile);
  await p.waitForFunction(() => window.__ready === true); await p.evaluate(() => document.fonts.ready);
  if (w === 0) { dur = await p.evaluate(() => window.__duration); sfx = await p.evaluate(() => window.__sfx); }
  for (let f = w; f < total; f += W) {
    await p.evaluate((t) => window.__seek(t), f / 30);
    await p.screenshot({ path: path.join(out, 'frames', `o_${String(f + 1).padStart(4, '0')}.png`), omitBackground: true });
  }
}));
await b.close();
fs.writeFileSync(path.join(out, 'sfx.json'), JSON.stringify({ duration: dur, sfx }, null, 1));
await new Promise((r) => spawn('ffmpeg', ['-y', '-loglevel', 'error', '-framerate', '30', '-i', path.join(out, 'frames', 'o_%04d.png'),
  '-c:v', 'libvpx-vp9', '-pix_fmt', 'yuva420p', '-b:v', '0', '-crf', '24', '-row-mt', '1', '-auto-alt-ref', '0', path.join(out, 'overlay_4k.webm')], { stdio: 'inherit' }).on('close', r));
console.log('overlay done');
