// Screenshots of the published page at desktop and phone size, for a look by eye.
// Usage: node pwtest_pub.js <site folder> [shots folder]   (serve <site>/pub on 127.0.0.1:8792 first)
const { chromium, devices } = require('playwright');
const fs = require('fs'), path = require('path');
const SITE = process.argv[2];
if (!SITE) { console.error('Usage: node ' + path.basename(__filename) + ' <site folder>'); process.exit(2); }
const OUT = (process.argv[3] || path.join(__dirname, '..', 'shots')) + '/';
const RECS = JSON.parse(fs.readFileSync(path.join(SITE, 'pub', 'data.json'), 'utf8'));
const SECS = RECS.filter(r => r.type === 'sec'), FNS = RECS.filter(r => r.type === 'fn'), CITES = RECS.filter(r => r.type === 'cite');
if (!FNS.length) { console.log('skip: the chapter has no footnotes (Business): pwtest4 and pwtest3 cover its one rule citation'); process.exit(0); }
const withFn = new Set(FNS.map(f => f.sec));
const pool0 = SECS.filter(s => s.lvl !== 'intro' && withFn.has(s.id));
const pool = pool0.length ? pool0 : SECS.filter(s => withFn.has(s.id));   // Brief Sessions: only the opening text has footnotes
const T1 = pool[Math.floor(pool.length / 2)], T3 = pool[Math.floor(pool.length * 3 / 4)];
const BIG = FNS.slice().sort((a, b) => b.parts.filter(p => p.c).length - a.parts.filter(p => p.c).length)[0];
const LAWCITE = CITES.find(c => ['rule', 'const', 'usc', 'stat', 'cba'].includes(c.k));
(async () => {
  const browser = await chromium.launch();
  const errs = [];
  // desktop
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') errs.push('console ' + m.type() + ': ' + m.text()); });
  page.on('pageerror', e => errs.push('pageerror: ' + e.message));
  await page.goto('http://127.0.0.1:' + (process.env.RPORT || 8792) + '/index.html#' + RECS.find(r => r.type === 'sec').id);
  await page.waitForSelector('#loadstate[hidden]', { state: 'attached', timeout: 20000 });
  await page.waitForTimeout(2500);
  await page.screenshot({ path: OUT + 'd1.png' });
  const info = await page.evaluate(() => ({ canv: [...document.querySelectorAll('#viewer canvas')].map(c => c.width + 'x' + c.height), h2: document.querySelector('#viewer h2')?.textContent, pstate: document.querySelector('#pstate')?.textContent }));
  console.log('desktop first', JSON.stringify(info));
  // the footnote with the most citations
  await page.click(`.cl[data-fn="${BIG.n}"]`);
  await page.waitForTimeout(2500);
  await page.screenshot({ path: OUT + 'd2.png' });
  console.log('fn' + BIG.n, await page.evaluate(() => document.querySelector('#viewer').innerText.slice(0, 600)));
  // toc click
  await page.click('#tab-home'); await page.waitForTimeout(300);
  await page.click(`#toclist a[data-id="${T1.id}"]`);
  await page.waitForTimeout(800);
  console.log('hash', await page.evaluate(() => location.hash + ' current=' + document.querySelector('#tp').textContent));
  await page.screenshot({ path: OUT + 'd3.png' });
  // law mention
  await page.click('#tab-read'); await page.waitForTimeout(300);
  const law = await page.$('.law');
  if (law) { await law.scrollIntoViewIfNeeded(); await law.click(); await page.waitForTimeout(2000); console.log('law', await page.evaluate(() => document.querySelector('#viewer').innerText.slice(0, 400))); await page.screenshot({ path: OUT + 'd4.png' }); }
  // search
  await page.click('#tab-home'); await page.waitForTimeout(300);
  await page.fill('#q', 'quorum');
  await page.waitForTimeout(600);
  console.log('search', await page.evaluate(() => document.querySelector('#results .rc')?.textContent));
  await page.screenshot({ path: OUT + 'd5.png' });
  await page.fill('#q', '');
  // index
  await page.click('#tab-index');
  await page.waitForTimeout(800);
  await page.screenshot({ path: OUT + 'd6.png' });
  if (LAWCITE) { await page.click(`.ixc[data-c="${LAWCITE.id}"]`); await page.waitForTimeout(2500); }
  await page.screenshot({ path: OUT + 'd7.png' });
  console.log('index rows', await page.evaluate(() => document.querySelectorAll('#ixview tbody tr').length));
  // cross-reference to another chapter
  await page.click('#tab-read');
  await page.waitForTimeout(500);
  const xr = await page.$('.xref.ext');
  if (xr) { await xr.scrollIntoViewIfNeeded(); await xr.click(); await page.waitForTimeout(3000);
    console.log('xref', await page.evaluate(() => document.querySelector('#viewer').innerText.slice(0, 300)));
    await page.screenshot({ path: OUT + 'd8.png' }); }
  // cross-reference inside the chapter + back
  const ix = await page.$('a.xref');
  if (ix) { await ix.scrollIntoViewIfNeeded(); await ix.click(); await page.waitForTimeout(800);
    console.log('after internal', await page.evaluate(() => location.hash + ' back=' + document.querySelector('#back').textContent + ' hidden=' + document.querySelector('#back').hidden));
    await page.screenshot({ path: OUT + 'd9.png' });
    await page.click('#back'); await page.waitForTimeout(600);
    await page.screenshot({ path: OUT + 'd10.png' }); }
  await ctx.close();
  // phone
  const pctx = await browser.newContext({ ...devices['iPhone 13'] });
  const pp = await pctx.newPage();
  pp.on('pageerror', e => errs.push('phone pageerror: ' + e.message));
  pp.on('console', m => { if (m.type() === 'error') errs.push('phone console: ' + m.text()); });
  await pp.goto('http://127.0.0.1:' + (process.env.RPORT || 8792) + '/index.html#' + RECS.find(r => r.type === 'sec').id);
  await pp.waitForSelector('#loadstate[hidden]', { state: 'attached', timeout: 20000 });
  await pp.screenshot({ path: OUT + 'p1.png' });
  await pp.click(`.cl[data-fn="${FNS[Math.min(2, FNS.length - 1)].n}"]`);
  await pp.waitForTimeout(3000);
  await pp.screenshot({ path: OUT + 'p2.png' });
  await pp.click('#close'); await pp.waitForTimeout(400);
  await pp.click('#tab-home'); await pp.waitForTimeout(500);
  await pp.screenshot({ path: OUT + 'p3.png' });
  await pp.click(`#toclist a[data-id="${T3.id}"]`); await pp.waitForTimeout(800);
  await pp.screenshot({ path: OUT + 'p4.png' });
  await pp.click('#tab-index'); await pp.waitForTimeout(800);
  await pp.screenshot({ path: OUT + 'p5.png' });
  await pctx.close();
  await browser.close();
  console.log('ERRORS:\n' + errs.join('\n'));
})();
