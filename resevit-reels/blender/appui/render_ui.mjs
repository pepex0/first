// Render an app-UI page (1080x2313 css, 2x) to a high-quality movie for the Blender display texture.
// node render_ui.mjs reel1_ui.html out.mp4 660        |  node render_ui.mjs reel1_ui.html check.png --stills 1.5,3.5
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright');
import fs from 'node:fs'; import path from 'node:path'; import { spawn } from 'node:child_process';
const here = path.dirname(new URL(import.meta.url).pathname);
const [html, out, nArg] = process.argv.slice(2);
const stillsIdx = process.argv.indexOf('--stills');
const b = await chromium.launch();
const open = async (dsf) => { const p = await b.newPage({ viewport: { width: 1080, height: 2313 }, deviceScaleFactor: dsf });
  await p.goto('file://' + path.join(here, html)); await p.waitForFunction(() => window.__ready === true); await p.evaluate(() => document.fonts.ready); return p; };
if (stillsIdx > 0) {
  const p = await open(0.5);
  for (const t of process.argv[stillsIdx + 1].split(',').map(Number)) { await p.evaluate((t) => window.__seek(t), t); await p.screenshot({ path: out.replace('.png', `_${t}.png`) }); }
  await b.close(); process.exit(0);
}
const total = +nArg, W = 4, dir = path.join(here, 'frames_' + path.basename(html, '.html'));
fs.mkdirSync(dir, { recursive: true });
await Promise.all(Array.from({ length: W }, async (_, w) => {
  const p = await open(2);
  for (let f = w; f < total; f += W) { await p.evaluate((t) => window.__seek(t), f / 30); await p.screenshot({ path: path.join(dir, `u_${String(f + 1).padStart(4, '0')}.png`) }); }
}));
await b.close();
await new Promise((r) => spawn('ffmpeg', ['-y', '-loglevel', 'error', '-framerate', '30', '-i', path.join(dir, 'u_%04d.png'), '-c:v', 'libx264', '-preset', 'slow', '-crf', '12',
  '-pix_fmt', 'yuv444p', '-profile:v', 'high444', out], { stdio: 'inherit' }).on('close', r));
console.log('done', out);
