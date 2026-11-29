// Labels (transparent) and paper textures (opaque) for the 3D props of reels 2-5.
const { chromium } = require('playwright');
const path = require('path');
const I = {
  cal: '<rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
  euro: '<path d="M4 10h12"/><path d="M4 14h9"/><path d="M19 6a7.7 7.7 0 0 0-5.2-2A7.9 7.9 0 0 0 6 12c0 4.4 3.5 8 7.8 8 2 0 3.8-.8 5.2-2"/>',
  users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/>',
  trend: '<polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>',
  scan: '<path d="M3 7V5a2 2 0 0 1 2-2h2"/><path d="M17 3h2a2 2 0 0 1 2 2v2"/><path d="M21 17v2a2 2 0 0 1-2 2h-2"/><path d="M7 21H5a2 2 0 0 1-2-2v-2"/><line x1="7" y1="12" x2="17" y2="12"/>',
  clock: '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
};
const ic = (n, s, c) => `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">${I[n]}</svg>`;
const box = (n, c, s = 190) => `<div style="width:${s}px;height:${s}px;border-radius:${s * .28}px;background:${c}22;border:4px solid ${c}66;display:grid;place-items:center;flex:none">${ic(n, s * .55, c)}</div>`;
const row = (inner) => `<div style="display:flex;align-items:center;gap:56px;padding:0 100px;height:100%">${inner}</div>`;
const kpi = (icn, c, label, value) => row(`${box(icn, c)}<div><div style="font-size:70px;color:#aab;font-weight:600">${label}</div><div style="font-size:150px;font-weight:900;letter-spacing:-4px;color:${c === '#F5F5F7' ? '#fff' : c}">${value}</div></div>`);
const big = (t, c = '#fff', s = 300) => `<div style="height:100%;display:grid;place-items:center;font-size:${s}px;font-weight:900;letter-spacing:-8px;color:${c}">${t}</div>`;
const L = {};
// reel 2
L.card_r2_resv = [2040, 700, row(`${box('cal', '#F26B2A')}<div style="flex:1"><div style="font-size:110px;font-weight:800;letter-spacing:-2px">Meyer family</div><div style="font-size:70px;color:#e7c3ae;margin-top:6px">4 guests · Sat 8:00 PM</div></div><div style="padding:24px 54px;border-radius:999px;border:5px solid #F26B2A;color:#F26B2A;font-size:70px;font-weight:800">New</div>`)];
for (const v of ['0.5', '1.0', '1.5', '2.0', '2.5', '3.0']) L['lbl_sec_' + v] = [1600, 600, row(`${box('clock', '#F26B2A', 220)}<div style="font-size:230px;font-weight:900;letter-spacing:-6px">${v}<span style="font-size:120px;color:#e7c3ae"> sec</span></div>`)];
for (const v of [0, 15, 30, 45, 60, 75, 86]) L['lbl_occ_' + v] = [1200, 600, big(v + '%', '#fff', 340)];
L.lbl_occ_cap = [1200, 300, big('Occupancy tonight', '#aab', 110)];
L.card_r2_412 = [2040, 700, row(`${box('cal', '#F26B2A')}<div><div style="font-size:200px;font-weight:900;letter-spacing:-6px;color:#F26B2A">412</div><div style="font-size:72px;color:#aab">reservations this month</div></div>`)];
L.lbl_noshow = [1400, 700, `<div style="height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center"><div style="font-size:330px;font-weight:900;letter-spacing:-10px;color:#3DD68C">1.8%</div><div style="font-size:100px;color:#aab">no-shows</div></div>`];
for (const [k, t] of [['t04', '0/4P'], ['t44', '4/4P'], ['t06', '0/6P'], ['t66', '6/6P']]) L['lbl_' + k] = [800, 400, big(t, k[1] === k[2] && k !== 't06' ? '#3DD68C' : '#C7D0FF', 220)];
// reel 3
L.card_r3_rev = [2040, 700, kpi('euro', '#F26B2A', 'Revenue today', '€3,420')];
L.card_r3_guests = [2040, 700, kpi('users', '#3DD68C', 'Guests today', '118')];
L.card_r3_occ = [2040, 700, kpi('trend', '#F5C451', 'Occupancy', '86%')];
L.card_r3_staff = [2040, 700, kpi('euro', '#8B6CFF', 'Staff costs', '€812')];
L.card_r3_total = [2040, 700, kpi('euro', '#F26B2A', 'Total revenue · Nov', '€68,450')];
L.card_r3_tips = [2040, 700, kpi('euro', '#3DD68C', 'Tips · €29.63 per guest', '€2,940')];
L.card_r3_result = [2040, 700, kpi('trend', '#3DD68C', 'Result (income – expenses)', '€48,650')];
L.lbl_month = [1400, 700, `<div style="height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center"><div style="font-size:330px;font-weight:900;letter-spacing:-10px;color:#F5C451">81%</div><div style="font-size:100px;color:#aab">occupancy · November</div></div>`];
// reel 4
L.card_r4_data = [2040, 900, `<div style="box-sizing:border-box;padding:70px 100px;height:100%;display:flex;flex-direction:column;justify-content:center;gap:30px">
  <div style="display:flex;align-items:center;gap:40px;font-size:80px;font-weight:800">${box('scan', '#F26B2A', 150)} Scanned by AI <span style="margin-left:auto;font-size:60px;color:#F26B2A">1.2 s</span></div>
  ${[['Supplier', 'Fresh Market Calpe'], ['Date', '26 Nov 2026'], ['Total', '€1,284.50']].map(([a, b], i) => `<div style="display:flex;justify-content:space-between;font-size:76px;border-top:3px solid #333;padding-top:24px"><span style="color:#aab">${a}</span><b style="${i === 2 ? 'color:#F26B2A;font-size:96px' : ''}">${b}</b></div>`).join('')}</div>`];
L.lbl_warn = [2400, 520, row(`<svg width="200" height="200" viewBox="0 0 24 24" fill="none" stroke="#1d1500" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg><div style="font-size:150px;font-weight:900;color:#1d1500;letter-spacing:-3px">21 missing closings</div>`)];
L.lbl_ok = [2400, 520, row(`<svg width="200" height="200" viewBox="0 0 24 24" fill="none" stroke="#04210f" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg><div style="font-size:150px;font-weight:900;color:#04210f;letter-spacing:-3px">All days closed</div>`)];
L.lbl_folder = [1600, 500, big('Ready for the accountant', '#fff', 120)];
const paper = (title, lines, total) => `<div style="box-sizing:border-box;width:100%;height:100%;background:#F6F3EC;color:#1b1b1b;padding:80px 90px;font-family:Inter">
  <div style="display:flex;justify-content:space-between;align-items:flex-start"><div style="font-size:84px;font-weight:900">${title[0]}</div><div style="font-size:54px;font-weight:900;letter-spacing:6px;color:#999">${title[1]}</div></div>
  <div style="font-size:44px;color:#777;margin-top:10px">${title[2]}</div>
  <div style="margin-top:70px">${lines.map(([a, b]) => `<div style="display:flex;justify-content:space-between;font-size:52px;padding:26px 0;border-bottom:3px solid #e2ddd2"><span>${a}</span><span>${b}</span></div>`).join('')}</div>
  <div style="display:flex;justify-content:space-between;align-items:center;margin-top:70px"><span style="font-size:60px;font-weight:800">Total</span><span style="font-size:110px;font-weight:900">${total}</span></div></div>`;
L.paper_invoice = [1320, 1760, paper(['Fresh Market Calpe', 'INVOICE', 'No. 2026-1147 · 26 Nov 2026'], [['Tomatoes, 40 kg', '€96.00'], ['Olive oil, 30 l', '€312.00'], ['Seafood mix, 25 kg', '€562.50'], ['Lemons, herbs, greens', '€197.25'], ['VAT', '€116.75']], '€1,284.50'), true];
L.paper_receipt = [1320, 1760, paper(['Bodega Norte', 'RECEIPT', '24 Nov 2026'], [['Rioja, 24 bottles', '€384.00'], ['Cava, 12 bottles', '€168.00'], ['Water, 96', '€90.00']], '€642.00'), true];
L.paper_payslip = [1320, 1760, paper(['Payslip', 'NOV 2026', 'El Santo · Employee'], [['Hours', '160.0 h'], ['Rate', '€12.50'], ['Gross', '€2,000.00'], ['Tips', '€184.30']], '€1,684.20'), true];
L.paper_delivery = [1320, 1760, paper(['Panadería Sol', 'DELIVERY', '23 Nov 2026'], [['Bread rolls, 300', '€54.00'], ['Baguettes, 60', '€42.40']], '€96.40'), true];
// reel 5
L.sticky_a = [1000, 1000, `<div style="box-sizing:border-box;width:100%;height:100%;background:#FFE680;padding:90px;font-size:130px;font-weight:800;color:#3a3000;line-height:1.15">Marco<br>Sat late??</div>`, true];
L.sticky_b = [1000, 1000, `<div style="box-sizing:border-box;width:100%;height:100%;background:#FFB3C7;padding:90px;font-size:130px;font-weight:800;color:#4a0018;line-height:1.15">Sofia sick?<br>call her!</div>`, true];
L.lbl_bubble_a = [2000, 560, big('Who can cover Saturday??', '#fff', 120)];
L.lbl_bubble_b = [2000, 560, big('Not me, sorry 🙁'.replace(' 🙁', ''), '#fff', 120)];
L.lbl_bubble_c = [2000, 560, big('Which Excel is the new one?', '#fff', 110)];
for (const d of [1, 2, 3, 4]) L['lbl_d' + d] = [600, 600, big(String(d), '#fff', 420)];
for (const h of [0, 40, 80, 120, 160]) L['lbl_h_' + h] = [2000, 500, big(`${h}h <span style="color:#aab;font-size:150px">/ 160h</span>`, '#fff', 230)];
L.card_r5_labor = [2040, 700, kpi('euro', '#F5C451', 'Labor costs today', '€443.75')];
L.card_r5_elena = [2040, 600, row(`<div style="width:170px;height:170px;border-radius:50%;background:#FF9A5C;display:grid;place-items:center;font-size:90px;font-weight:900;color:#111;flex:none">E</div><div><div style="font-size:110px;font-weight:800">Elena covers</div><div style="font-size:70px;color:#aab">Sat 5 Dec · 17–1</div></div>`)];
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  for (const [n, [w, h, html, opaque]] of Object.entries(L)) {
    await p.setViewportSize({ width: w, height: h });
    await p.setContent(`<html><body style="margin:0;width:${w}px;height:${h}px;background:transparent;font-family:Inter;color:#fff;overflow:hidden">${html}</body></html>`);
    await p.evaluate(() => document.fonts.ready);
    await p.screenshot({ path: path.resolve(__dirname, `../tex/${n}.png`), omitBackground: !opaque });
  }
  await b.close();
  console.log(Object.keys(L).length, 'labels');
})();
