// Screenshots of a citation that shows a retyped Record page: the retyped page with its note and the switch, then the
// scan after "Show original scan"; on desktop (light and dark) and on a phone.
// Usage: node pwtest_rt.js <site folder> [shots folder]   (serve <site>/pub on 127.0.0.1:8792 first)
const { chromium, devices } = require('playwright');
const fs = require('fs'), path = require('path');
const SITE = process.argv[2];
if (!SITE) { console.error('Usage: node pwtest_rt.js <site folder> [shots folder]'); process.exit(2); }
const OUT = process.argv[3] || path.join(__dirname, '..', 'shots', 'rt');
fs.mkdirSync(OUT, { recursive: true });
const RECS = JSON.parse(fs.readFileSync(path.join(SITE, 'pub', 'data.json'), 'utf8'));
const c = RECS.find(r => r.type === 'cite' && r.rt && r.rt.some(Boolean) && r.by.some(b => typeof b === 'number'));
if (!c) { console.log('no citation shows a retyped page'); process.exit(0); }
const fn = c.by.find(b => typeof b === 'number');
(async () => {
  const browser = await chromium.launch();
  const runs = [['desktop', { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 }],
                ['dark', { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2, colorScheme: 'dark' }],
                ['phone', { ...devices['iPhone 13'] }]];
  const errors = [];
  for (const [name, opts] of runs) {
    const ctx = await browser.newContext(opts);
    const page = await ctx.newPage();
    page.on('pageerror', e => errors.push(String(e)));
    page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
    await page.goto('http://127.0.0.1:' + (process.env.RPORT || 8792) + '/index.html#introduction');
    await page.waitForSelector('#loadstate[hidden]', { state: 'attached', timeout: 30000 });
    await page.click(`#text .cl[data-fn="${fn}"]`);
    await page.click(`#viewer button.ref[data-c="${c.id}"]`);
    await page.waitForFunction(() => { const cv = document.querySelector('#pages canvas'); return cv && cv.width > 0; }, null, { timeout: 20000 });
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(OUT, `${name}_retyped.png`) });
    await page.click('#rtmode');
    await page.waitForFunction(() => { const cv = document.querySelector('#pages canvas'); return cv && cv.width > 0 && document.querySelector('#pstate').hidden; }, null, { timeout: 20000 });
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(OUT, `${name}_scan.png`) });
    const st = await page.evaluate(() => ({ btn: document.querySelector('#rtmode').textContent, cap: document.querySelector('#pages figcaption').textContent }));
    console.log(name, c.id, 'after the switch:', JSON.stringify(st));
    await page.click('#rtmode');                                    // leave it showing the retyped page
    await ctx.close();
  }
  console.log('errors', errors.length ? errors : 'none');
  await browser.close();
})().catch(e => { console.error('TEST FAILED', e.message); process.exit(1); });
