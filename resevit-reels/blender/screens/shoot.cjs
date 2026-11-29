// Render each screen to a PNG at native display resolution (1206x2622).
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1206, height: 2622 }, deviceScaleFactor: 1 });
  for (const s of ['lock', 'logo', 'inbox', 'assistant', 'calendar', 'lock0', 'lock1', 'lock2', 'lock3', 'lock4', 'lock5', 'lock6']) {
    await p.goto('file://' + path.resolve(__dirname, 'screens.html') + '#' + s);
    await p.reload(); await p.waitForFunction(() => window.__ready); await p.evaluate(() => document.fonts.ready);
    await p.screenshot({ path: path.resolve(__dirname, '../tex/screen_' + s + '.png') });
  }
  await b.close();
})();
