// Label textures for floating glass cards (transparent background).
const { chromium } = require('playwright');
const path = require('path');
const WA = '<svg width="120" height="120" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 21l1.65-4.5A8.5 8.5 0 1 1 8 20.1L3 21z"/></svg>';
const PH = '<svg width="110" height="110" viewBox="0 0 24 24" fill="none" stroke="#3DD68C" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z"/></svg>';
const CK = '<svg width="90" height="90" viewBox="0 0 24 24" fill="none" stroke="#0E0E10" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>';
const cards = {
  card_confirm: [2040, 760, `<div style="display:flex;align-items:center;gap:56px;padding:0 100px;height:100%">
    <div style="width:190px;height:190px;border-radius:52px;background:#25D366;display:grid;place-items:center;flex:none">${WA}</div>
    <div style="flex:1"><div style="font-size:104px;font-weight:800;letter-spacing:-2px;color:#fff">Meyer family · 4</div>
    <div style="font-size:66px;color:#aab;margin-top:8px">Saturday · 8:00 PM · Table 1</div></div>
    <div style="width:170px;height:170px;border-radius:50%;background:#3DD68C;display:grid;place-items:center;flex:none">${CK}</div></div>`],
  card_bubble: [2040, 840, `<div style="display:flex;align-items:center;gap:60px;padding:0 110px;height:100%">
    <div style="width:210px;height:210px;border-radius:58px;background:#25D366;display:grid;place-items:center;flex:none">${WA}</div>
    <div><div style="font-size:64px;color:#aab;font-weight:600">Meyer family · WhatsApp</div>
    <div style="font-size:118px;font-weight:800;line-height:1.08;letter-spacing:-2px;margin-top:14px;color:#fff">Hi, table for 4 on<br>Saturday 8 PM?</div></div></div>`],
  card_calllog: [2000, 600, `<div style="display:flex;align-items:center;gap:50px;padding:0 100px;height:100%">${PH}
    <div><div style="font-size:92px;font-weight:800;color:#fff">+34 699 ··· 218</div><div style="font-size:60px;color:#aab;margin-top:6px">Today 20:16 · 1:42</div></div>
    <div style="margin-left:auto;padding:26px 48px;border-radius:999px;border:5px solid rgba(61,214,140,.7);color:#3DD68C;font-size:64px;font-weight:800">Booking · 4</div></div>`],
};
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  for (const [n, [w, h, html]] of Object.entries(cards)) {
    await p.setViewportSize({ width: w, height: h });
    await p.setContent(`<html><body style="margin:0;width:${w}px;height:${h}px;background:transparent;font-family:Inter;color:#fff">${html}</body></html>`);
    await p.evaluate(() => document.fonts.ready);
    await p.screenshot({ path: path.resolve(__dirname, `../tex/${n}.png`), omitBackground: true });
  }
  await b.close();
})();
