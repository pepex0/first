// White glyph PNGs (transparent) for the 3D channel tiles + logo, 1024 px.
const { chromium } = require('playwright');
const path = require('path');
const P = {
  phone: '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z"/>',
  wa: '<path d="M3 21l1.65-4.5A8.5 8.5 0 1 1 8 20.1L3 21z"/><path d="M9 9.5c.5 2 2.5 4 4.5 4.5l1-1.2 1.8.8c-.3 1-1 1.6-2 1.6-3 0-6-3-6-6 0-1 .6-1.7 1.6-2l.8 1.8L9 9.5z" fill="#fff" stroke="none"/>',
  ig: '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="#fff"/>',
  ms: '<path d="M12 2.5C6.5 2.5 2.5 6.5 2.5 11.5c0 2.8 1.3 5.2 3.4 6.8V22l3.3-1.8c.9.3 1.8.4 2.8.4 5.5 0 9.5-4 9.5-9.1S17.5 2.5 12 2.5z"/><path d="M6.5 14l3.5-3.7 2.5 2 4.5-3.5-3.5 3.7-2.5-2z" fill="#fff"/>',
  mail: '<rect x="2" y="4" width="20" height="16" rx="2"/><polyline points="22 6 12 13 2 6"/>',
  check: '<polyline points="20 6 9 17 4 12"/>',
  logo: null,
};
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1024, height: 1024 } });
  for (const [n, g] of Object.entries(P)) {
    const svg = n === 'logo'
      ? '<svg width="760" height="760" viewBox="0 0 100 100" fill="none" stroke="#fff" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"><path d="M14 22 H58 a18 18 0 0 1 0 36 H36"/><path d="M30 22 V84"/><path d="M52 58 L74 84"/></svg>'
      : `<svg width="600" height="600" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${g}</svg>`;
    await p.setContent(`<html><body style="margin:0;width:1024px;height:1024px;display:grid;place-items:center;background:transparent">${svg}</body></html>`);
    await p.screenshot({ path: path.resolve(__dirname, `../tex/glyph_${n}.png`), omitBackground: true });
  }
  // badge numbers (white on transparent)
  for (const v of [0, 3, 12, 27, 41]) {
    await p.setContent(`<html><body style="margin:0;width:1024px;height:1024px;display:grid;place-items:center;background:transparent;font-family:Inter;font-weight:800;color:#fff;font-size:${v > 9 ? 520 : 620}px;letter-spacing:-20px">${v}</body></html>`);
    await p.screenshot({ path: path.resolve(__dirname, `../tex/badge_${v}.png`), omitBackground: true });
  }
  await b.close();
})();
