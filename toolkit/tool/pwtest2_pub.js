// Dark-mode screenshots of each kind of citation, Copy citation, search, Enlarge and the index filter.
// Usage: node pwtest2_pub.js <site folder> [shots folder]   (serve <site>/pub on 127.0.0.1:8792 first)
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const SITE = process.argv[2];
if (!SITE) { console.error('Usage: node ' + path.basename(__filename) + ' <site folder>'); process.exit(2); }
const OUT = (process.argv[3] || path.join(__dirname, '..', 'shots')) + '/';
const RECS = JSON.parse(fs.readFileSync(path.join(SITE, 'pub', 'data.json'), 'utf8'));
const SECS = RECS.filter(r => r.type === 'sec'), FNS = RECS.filter(r => r.type === 'fn');
if (!FNS.length) { console.log('skip: the chapter has no footnotes (Business): pwtest4 and pwtest3 cover its one rule citation'); process.exit(0); }
const CITES = new Map(RECS.filter(r => r.type === 'cite').map(r => [r.id, r]));
const kindsOf = f => f.parts.filter(p => p.c).map(p => CITES.get(p.c)?.k);
const fnWith = test => FNS.find(test);
const cases = [
  [fnWith(f => kindsOf(f).includes('jrn')), 'e2_journal'],
  [fnWith(f => kindsOf(f).includes('daily')), 'e3_daily'],
  [fnWith(f => f.parts.some(p => p.ibid)), 'e4_ibid'],
  [fnWith(f => kindsOf(f).some(k => ['rule', 'const', 'usc', 'stat', 'cba'].includes(k))), 'e5_law'],
  [fnWith(f => f.parts.some(p => p.sec)), 'e6_internal'],
  [fnWith(f => f.parts.some(p => p.c && !CITES.get(p.c)?.file)), 'e14_nofile'],
].filter(c => c[0]);
const formSec = (() => { const s = fs.readFileSync(path.join(SITE, 'pub', 'index.html'), 'utf8'); const i = s.indexOf('class="form'); if (i < 0) return null; const j = s.lastIndexOf('<section', i); return s.slice(j).match(/id="([^"]+)"/)[1]; })();
const START = formSec || SECS[Math.floor(SECS.length / 2)].id;
const YEAR = [...CITES.values()].find(c => c.k === 'rec').d.slice(0, 4);
const T2 = SECS[Math.floor(SECS.length / 4)];
(async () => {
  const browser = await chromium.launch();
  const errs = [];
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 860 }, deviceScaleFactor: 1, colorScheme: 'dark' });
  const page = await ctx.newPage();
  page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') errs.push('console ' + m.type() + ': ' + m.text()); });
  page.on('pageerror', e => errs.push('pageerror: ' + e.message));
  await page.goto('http://127.0.0.1:' + (process.env.RPORT || 8792) + '/index.html#' + START);
  await page.waitForSelector('#loadstate[hidden]', { state: 'attached', timeout: 20000 });
  await page.waitForTimeout(1500);
  await page.screenshot({ path: OUT + 'e1_start_dark.png' });
  for (const [f, shot] of cases) {
    const el = await page.$('.cl[data-fn="' + f.n + '"]');
    await el.scrollIntoViewIfNeeded();
    await el.click();
    await page.waitForTimeout(2500);
    await page.screenshot({ path: OUT + shot + '.png' });
    const t = await page.evaluate(() => document.querySelector('#viewer').innerText);
    console.log(f.n, shot, '|', t.slice(0, 500).replace(/\n+/g, ' / '));
  }
  const ibf = fnWith(f => f.parts.some(p => p.ibid));
  if (ibf) { const ib = await page.$(`.cl[data-fn="${ibf.n}"]`); await ib.scrollIntoViewIfNeeded(); await ib.click(); await page.waitForTimeout(800);
    console.log('ibid refs', (await page.$$('#viewer .ibid .ref')).length); }
  const f1 = await page.$(`.cl[data-fn="${RECS.find(r => r.type === 'fn' && r.parts.some(p => p.c)).n}"]`); await f1.scrollIntoViewIfNeeded(); await f1.click(); await page.waitForTimeout(1500);
  await page.click('#copy'); await page.waitForTimeout(300);
  console.log('copy said:', await page.evaluate(() => document.querySelector('#said').textContent));
  await page.click('#tab-home'); await page.waitForTimeout(300);
  // a word the chapter's text has: "quorum" for most chapters, else another common one
  let firstRes = null;
  for (const q of ['quorum', 'conferees', 'adjourn', 'consent', 'senate', 'debate', 'agreement', 'bill']) {
    await page.fill('#q', q); await page.waitForTimeout(700);
    firstRes = await page.$('#results li button');
    if (firstRes) { console.log('search word:', q); break; }
  }
  await page.screenshot({ path: OUT + 'e7_search.png' });
  await firstRes.click(); await page.waitForTimeout(800);
  await page.screenshot({ path: OUT + 'e8_searchjump.png' });
  if (await page.$('#zoom')) { await page.click('#zoom'); await page.waitForTimeout(1500); await page.screenshot({ path: OUT + 'e9_zoom.png' }); }
  await page.click('#tab-index'); await page.waitForTimeout(600);
  await page.fill('#ixq', YEAR); await page.waitForTimeout(400);
  console.log(`index rows visible for ${YEAR}:`, await page.evaluate(() => [...document.querySelectorAll('#ixview tbody tr')].filter(t => !t.hidden).length));
  await page.screenshot({ path: OUT + 'e10_index_dark.png' });
  const fl = await page.$('#ixview tbody tr:not([hidden]) .by a'); const fnum = await fl.textContent(); await fl.click(); await page.waitForTimeout(1500);
  console.log('index fn link', fnum, '->', await page.evaluate(() => location.hash + ' view=' + document.body.dataset.view));
  await page.screenshot({ path: OUT + 'e11_fromindex.png' });
  await ctx.close();
  const c2 = await browser.newContext({ viewport: { width: 1000, height: 800 }, deviceScaleFactor: 1 });
  const p2 = await c2.newPage(); p2.on('pageerror', e => errs.push('mid pageerror: ' + e.message));
  await p2.goto('http://127.0.0.1:' + (process.env.RPORT || 8792) + '/index.html'); await p2.waitForSelector('#loadstate[hidden]', { state: 'attached', timeout: 20000 });
  await p2.waitForTimeout(1500); await p2.screenshot({ path: OUT + 'e12_mid.png' });
  await p2.click(`#toclist a[data-id="${T2.id}"]`); await p2.waitForTimeout(500); await p2.screenshot({ path: OUT + 'e13_mid_toc.png' });
  await c2.close();
  await browser.close();
  console.log('ERRORS:\n' + errs.join('\n'));
})();
