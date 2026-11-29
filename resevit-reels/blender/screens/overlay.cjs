// 2D caption / end-card overlays (transparent PNG) composited over the Blender renders.
const { chromium } = require('playwright');
const path = require('path');
const out = process.argv[2] || path.resolve(__dirname, '../../check/sf');
const W = +(process.argv[3] || 1080), H = W * 16 / 9, s = W / 1080;
const css = `body{margin:0;width:${W}px;height:${H}px;background:transparent;font-family:Inter;color:#F4F4F6;-webkit-font-smoothing:antialiased}
.cap{position:absolute;left:${80 * s}px;right:${80 * s}px;top:${372 * s}px;text-align:center;font-weight:800;font-size:${70 * s}px;line-height:1.1;letter-spacing:${-1.5 * s}px;text-shadow:0 ${6 * s}px ${40 * s}px rgba(0,0,0,.7)}
.cap.hook{font-size:${104 * s}px;letter-spacing:${-3 * s}px;line-height:1.02}
em{font-style:normal;color:#F07A3F}
.brand{position:absolute;left:${90 * s}px;top:${262 * s}px;display:flex;align-items:center;gap:${16 * s}px;font-size:${36 * s}px;font-weight:800}
.mk{width:${58 * s}px;height:${58 * s}px;border-radius:${16 * s}px;display:grid;place-items:center;background:linear-gradient(160deg,#26262b,#0c0c0e);border:${2 * s}px solid rgba(255,255,255,.14)}
.end{position:absolute;left:0;right:0;top:${1130 * s}px;display:flex;flex-direction:column;align-items:center;gap:${40 * s}px}
.end .w{font-size:${132 * s}px;font-weight:900;letter-spacing:${-4 * s}px}
.end .t{font-size:${62 * s}px;font-weight:700;letter-spacing:${-1.5 * s}px;color:#e9e9ee}
.end .p{margin-top:${30 * s}px;padding:${26 * s}px ${70 * s}px;border-radius:999px;background:#F07A3F;font-size:${54 * s}px;font-weight:800;box-shadow:0 ${20 * s}px ${60 * s}px rgba(240,122,63,.5)}`;
const R = `<svg width="${38 * s}" height="${38 * s}" viewBox="0 0 100 100" fill="none" stroke="#fff" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"><path d="M14 22 H58 a18 18 0 0 1 0 36 H36"/><path d="M30 22 V84"/><path d="M52 58 L74 84"/></svg>`;
const ov = {
  ov1: `<div class="brand"><div class="mk">${R}</div>Resev.it</div><div class="cap hook">Bookings from <em>5 channels?</em></div>`,
  ov2: `<div class="cap">Every channel. <em>One place.</em></div>`,
  ov3: `<div class="cap">The AI <em>answers the phone.</em></div>`,
  ov4: `<div class="end"><div class="w">Resev.it</div><div class="t">Your restaurant. One app.</div><div class="p">resev.it</div></div>`,
};
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: W, height: H } });
  for (const [n, h] of Object.entries(ov)) {
    await p.setContent(`<html><head><style>${css}</style></head><body>${h}</body></html>`);
    await p.evaluate(() => document.fonts.ready);
    await p.screenshot({ path: path.join(out, n + '.png'), omitBackground: true });
  }
  await b.close();
})();
