// Render a reel HTML page frame by frame with Playwright, pipe PNGs to ffmpeg.
// usage: node render.mjs reels/reel3.html out/reel3_video.mp4 [--stills 1,2.5,4] [--workers 4]
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright');
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
const src = path.resolve(args[0]);
const out = path.resolve(args[1]);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const stills = opt('--stills', null);
const workers = +opt('--workers', 4);
const scale = +opt('--scale', 1);
const VW = +opt('--w', 1080), VH = +opt('--h', 1920);   // viewport (css px); 1920x1080 for 16:9
fs.mkdirSync(path.dirname(out), { recursive: true });

// Force the compositor to finish every stage (raster included) before a frame is drawn: no half-rasterised
// tiles ("checkerboarding" = single-frame flicker) when several workers render big 3D scenes in parallel.
const browser = await chromium.launch({ args: ['--run-all-compositor-stages-before-draw', '--disable-checker-imaging', '--disable-partial-raster'] });
async function openPage() {
  const page = await browser.newPage({ viewport: { width: VW, height: VH }, deviceScaleFactor: scale });
  await page.goto('file://' + src);
  await page.waitForFunction(() => window.__ready === true);
  await page.evaluate(() => document.fonts.ready);
  return page;
}

const page0 = await openPage();
const duration = await page0.evaluate(() => window.__duration);
const sfx = await page0.evaluate(() => window.__sfx);
const vo = await page0.evaluate(() => window.__vo || null);

if (stills) {
  // contact sheet stills for checking
  const ts = stills === 'auto' ? Array.from({ length: Math.ceil(duration / 1) }, (_, i) => i + .5) : stills.split(',').map(Number);
  for (const t of ts) {
    await page0.evaluate((t) => window.__seek(t), t);
    await page0.screenshot({ path: out.replace(/\.\w+$/, '') + `_t${t.toFixed(2)}.png` });
  }
  await browser.close();
  process.exit(0);
}

fs.writeFileSync(out.replace(/\.mp4$/, '.sfx.json'), JSON.stringify({ duration, sfx, vo }, null, 1));
const total = Math.round(duration * 30);
const chunk = Math.ceil(total / workers);
const t0 = Date.now();
const parts = [];
await Promise.all(Array.from({ length: workers }, async (_, w) => {
  const a = w * chunk, b = Math.min(total, a + chunk);
  if (a >= b) return;
  const page = w === 0 ? page0 : await openPage();
  const part = out.replace(/\.mp4$/, `.part${w}.mp4`);
  parts[w] = part;
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', '30', '-c:v', 'png', '-i', '-',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '15', '-pix_fmt', 'yuv420p', '-r', '30', part], { stdio: ['pipe', 'inherit', 'inherit'] });
  for (let f = a; f < b; f++) {
    await page.evaluate((t) => window.__seek(t), f / 30);
    await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
    const buf = await page.screenshot({ type: 'png' });
    if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once('drain', r));
    if (w === 0 && f % 60 === 0) process.stdout.write(`frame ${f}/${b} ${((Date.now() - t0) / 1000).toFixed(0)}s\n`);
  }
  ff.stdin.end();
  await new Promise((r) => ff.on('close', r));
}));
await browser.close();
const list = out.replace(/\.mp4$/, '.parts.txt');
fs.writeFileSync(list, parts.filter(Boolean).map((p) => `file '${p}'`).join('\n'));
await new Promise((r) => spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', out], { stdio: 'inherit' }).on('close', r));
for (const p of parts.filter(Boolean)) fs.unlinkSync(p);
fs.unlinkSync(list);
console.log(`done ${out} (${total} frames, ${((Date.now() - t0) / 1000).toFixed(0)}s)`);
