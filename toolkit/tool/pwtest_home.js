// The links back to the home page: the "All chapters" button in the top bar (desktop, dark, phone), the book's name
// above the title, and the end-of-chapter block.
// Usage: node pwtest_home.js <site folder> [shots folder]   (serve <site>/pub on 127.0.0.1:8792 first)
const { chromium, devices } = require('playwright');
const fs = require('fs'), path = require('path');
if (!process.argv[2]) { console.error('Usage: node pwtest_home.js <site folder> [shots folder]'); process.exit(2); }
const HOME = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'riddick', 'home.json'), 'utf8')).home.url;
const URL = 'http://127.0.0.1:' + (process.env.RPORT || 8792) + '/index.html', name = path.basename(path.dirname(path.resolve(process.argv[2])));
const OUT = (process.argv[3] || path.join(__dirname, '..', 'shots')) + '/';
(async () => {
  const b = await chromium.launch(), errs = [], ok = (c, m) => console.log((c ? 'ok   ' : 'FAIL ') + m);
  const watch = p => { p.on('pageerror', e => errs.push(e.message)); p.on('console', m => { if (m.type() === 'error') errs.push(m.text()); }); };
  // desktop
  let p = await (await b.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 })).newPage(); watch(p);
  await p.goto(URL); await p.waitForTimeout(800);
  const hb = await p.$eval('.homebtn', a => ({ href: a.href, text: a.textContent.trim(), w: a.getBoundingClientRect().width, vis: !!a.offsetParent }));
  ok(hb.href === HOME && hb.text === 'All chapters' && hb.vis, `desktop bar button: "${hb.text}" -> ${hb.href}`);
  const src = await p.$$eval('.src a', as => as.map(a => a.href));
  ok(src.length === 2 && src.every(h => h === HOME), `book name links to home page (${src.length})`);
  await p.screenshot({ path: OUT + `hl-${name}-desk-contents.png`, clip: { x: 0, y: 0, width: 1440, height: 420 } });
  const last = await p.$$eval('#text section.sec', s => s[s.length - 1].id);
  await p.evaluate(id => { location.hash = id; }, last); await p.waitForTimeout(500);
  await p.evaluate(() => scrollTo(0, document.body.scrollHeight)); await p.waitForTimeout(500);
  const end = await p.$eval('.endnav', n => ({ vis: !!n.offsetParent, text: n.textContent, links: [...n.querySelectorAll('a')].map(a => a.getAttribute('href')) }));
  ok(end.vis && end.links.slice(-2)[0] === '#contents' && end.links.slice(-1)[0] === HOME, `end of chapter: "${end.text.slice(0, 70)}…" ${JSON.stringify(end.links)}`);
  await p.screenshot({ path: OUT + `hl-${name}-desk-end.png` });
  const bk = await p.$eval('#bk', e => e.textContent);
  ok(bk.length > 0, `bar still shows the chapter while reading: "${bk}"`);
  await p.click('.endnav a[href="#contents"]'); await p.waitForTimeout(500);
  ok(await p.evaluate(() => document.body.dataset.view) === 'home', 'Back to the contents opens the contents page');
  // index view: no end block
  await p.evaluate(() => { location.hash = 'index'; }); await p.waitForTimeout(500);
  ok(!(await p.$eval('.endnav', n => !!n.offsetParent)), 'end block hidden in the citation index');
  // dark
  p = await (await b.newContext({ viewport: { width: 1100, height: 700 }, deviceScaleFactor: 1, colorScheme: 'dark' })).newPage(); watch(p);
  await p.goto(URL); await p.waitForTimeout(600); await p.screenshot({ path: OUT + `hl-${name}-dark.png`, clip: { x: 0, y: 0, width: 1100, height: 300 } });
  // phone
  p = await (await b.newContext({ ...devices['iPhone 13'] })).newPage(); watch(p);
  await p.goto(URL); await p.waitForTimeout(600);
  const ph = await p.evaluate(() => { const a = document.querySelector('.homebtn'), r = a.getBoundingClientRect(), bar = document.querySelector('.bar .in');
    return { w: r.width, h: r.height, label: getComputedStyle(a.querySelector('.hl')).display, fits: bar.scrollWidth <= bar.clientWidth,
             tabs: [...document.querySelectorAll('.tabs button')].map(x => Math.round(x.getBoundingClientRect().width)) }; });
  ok(ph.w >= 44 && ph.h >= 44 && ph.label === 'none' && ph.fits, `phone: house button ${Math.round(ph.w)}x${Math.round(ph.h)}, label hidden, bar fits, tab widths ${ph.tabs}`);
  await p.screenshot({ path: OUT + `hl-${name}-phone.png`, clip: { x: 0, y: 0, width: 390, height: 300 } });
  console.log('errors:', errs.length ? errs : 'none'); await b.close();
})();
