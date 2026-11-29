// Render all reel 2-5 screen states to tex/ (1206x2622).
const { chromium } = require('playwright');
const path = require('path');
const ids = [
  'r2_floor_empty', 'r2_floor_t1', 'r2_floor_full', 'r2_room2', 'r2_terrace', 'r2_noshow',
  ...[0, 104, 236, 331, 389, 407, 412].map((n) => 'r2_resv:' + n),
  ...[0, .15, .3, .45, .6, .75, .9, 1].map((k) => 'r3_today:' + k), 'r3_chart',
  ...[0, .2, .4, .6, .8, 1].map((k) => 'r3_summary:' + k), ...[0, .2, .4, .6, .8, 1].map((k) => 'r3_result:' + k),
  'r4_scan', ...[0, .33, .66, 1].map((k) => 'r4_finance:' + k), ...[21, 16, 11, 6, 2, 0].map((n) => 'r4_closings:' + n), ...[0, 2, 4, 6, 8].map((n) => 'r4_payroll:' + n),
  ...[0, 1, 2, 3, 4, 5, 6, 7].map((n) => 'r5_plan:' + n), 'r5_sick:sick', 'r5_sick:elena', ...[0, 1, 2, 3, 4].map((n) => 'r5_pin:' + n), 'r5_working',
  ...[0, .2, .4, .6, .8, 1].map((k) => 'r5_hours:' + k), ...[0, 1, 2, 3, 4, 5].map((n) => 'r5_entries:' + n),
];
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1206, height: 2622 } });
  for (const id of ids) {
    await p.goto('file://' + path.resolve(__dirname, 'screens_more.html') + '#' + id);
    await p.reload(); await p.waitForFunction(() => window.__ready); await p.evaluate(() => document.fonts.ready);
    await p.screenshot({ path: path.resolve(__dirname, '../tex/s_' + id.replace(':', '_') + '.png') });
  }
  await b.close();
  console.log(ids.length, 'screens');
})();
