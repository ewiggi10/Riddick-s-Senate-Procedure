// Contents page → topic → keep scrolling → back to contents → continue, plus search, index, widths and themes.
// Usage: node pwtest4.js <site folder> [shots folder]   (serve <site>/pub on 127.0.0.1:8792 first)
// Everything it checks is read from the chapter's own data.json, so it works for any chapter.
const { chromium, devices } = require('playwright');
const fs = require('fs'), path = require('path');
const SITE = process.argv[2];
if (!SITE) { console.error('Usage: node ' + path.basename(__filename) + ' <site folder>'); process.exit(2); }
const OUT = (process.argv[3] || path.join(__dirname, '..', 'shots')) + '/v4-';
const BASE = 'http://127.0.0.1:' + (process.env.RPORT || 8792) + '/index.html';
const RECS = JSON.parse(fs.readFileSync(path.join(SITE, 'pub', 'data.json'), 'utf8'));
const SECS = RECS.filter(r => r.type === 'sec'), FNS = RECS.filter(r => r.type === 'fn'), CITES = RECS.filter(r => r.type === 'cite');
// a topic whose first footnote cites a source (Concurrent Resolutions: fns 10-13 only point to other chapters, plain text,
// so the panel shows the footnote but no viewer); falls back to any topic with footnotes
const firstFn = {}; FNS.forEach(f => { if (!(f.sec in firstFn)) firstFn[f.sec] = f; });
const srcFirst = new Set(Object.values(firstFn).filter(f => f.parts.some(p => p.c)).map(f => f.sec));
const withFn = srcFirst.size ? srcFirst : new Set(FNS.map(f => f.sec));
const topics = SECS.filter(s => s.lvl !== 'intro' && s.lvl !== 'major' && withFn.has(s.id));
const pool0 = topics.length ? topics : SECS.filter(s => s.lvl !== 'intro' && withFn.has(s.id));
const pool1 = pool0.length ? pool0 : SECS.filter(s => withFn.has(s.id));   // Brief Sessions: only the opening text has footnotes
const pool2 = pool1.length ? pool1 : SECS.filter(s => s.lvl !== 'intro');   // Business: no footnotes at all
const pool = pool2.length ? pool2 : SECS;   // Commissions and Committees: one opening paragraph, no footnotes, no citations
const T1 = pool[Math.floor(pool.length / 2)], T3 = pool[Math.floor(pool.length * 3 / 4)];
// T2 must not be the first topic (Continue reading is not offered for the first)
const T2a = pool.length > 1 || pool[0].id !== SECS[0].id ? pool[Math.floor(pool.length / 4)] : (SECS[1] || pool[0]);
const T2 = T2a.id === SECS[0].id && SECS[1] ? SECS[1] : T2a;   // Business: few topics, the pick fell on the first
const full = s => s.full || s.title;
const ixKeys = new Set(CITES.map(c => c.ix.g + '|' + (c.file ? c.file + '#' + (c.pg ? c.pg.join(',') : '') : c.id)));
const LAWCITE = CITES.find(c => ['rule', 'const', 'usc', 'stat', 'cba'].includes(c.k));
const NOFN = FNS.length === 0;   // Business: no footnotes, only a rule named in the text
const JUMPFN = FNS.find(f => f.parts.some(p => p.sec));
// a word in some topic titles but not most, to test the contents filter
const words = new Map();
for (const s of SECS) for (const w of new Set(full(s).toLowerCase().match(/[a-z]{4,}/g) || [])) words.set(w, (words.get(w) || 0) + 1);
const FILTER = ([...words].filter(([, n]) => n >= 3 && n <= SECS.length - 3).sort((a, b) => Math.abs(a[1] - SECS.length / 3) - Math.abs(b[1] - SECS.length / 3))[0] || [null])[0];   // none in a chapter of very few topics
console.log(`chapter: ${SECS.length} topics; picks ${T1.id}, ${T2.id}, ${T3.id}; filter word "${FILTER}"; ${ixKeys.size} index rows`);

const fails = [], errs = [];
const ok = (cond, msg) => { console.log((cond ? 'ok   ' : 'FAIL ') + msg); if (!cond) fails.push(msg); };
const watch = (p, tag) => { p.on('console', m => { if (m.type() === 'error') errs.push(tag + ' console: ' + m.text()); }); p.on('pageerror', e => errs.push(tag + ' pageerror: ' + e.message)); };
// a plain mouse click: the test tool's own click scrolls sticky buttons into view first, which a person's click doesn't
const realClick = async (p, sel) => { const bb = await p.locator(sel).boundingBox(); await p.mouse.click(bb.x + bb.width / 2, bb.y + bb.height / 2); };
const noSideways = p => p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1);
(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage(); watch(page, 'desktop');
  await page.goto(BASE);
  await page.waitForSelector('#loadstate[hidden]', { state: 'attached', timeout: 30000 });
  const v = () => page.evaluate(() => document.body.dataset.view);
  const go = async (sel, want) => { if (sel.startsWith('#tab-')) await realClick(page, sel); else await page.click(sel); await page.waitForFunction(w => document.body.dataset.view === w, want, { timeout: 5000 }).catch(() => {}); await page.waitForTimeout(150); };
  ok(await v() === 'home', 'opens on the contents page');
  ok(await page.isVisible('#home h1') && !(await page.isVisible('#text')), 'contents shown, text hidden');
  ok(await page.$$eval('#toclist a[data-id]', a => a.length) === SECS.length, SECS.length + ' topics listed');
  if (await page.$('#toclist .hd')) {
    const want = SECS.filter(s => s.lvl === 'major').map(s => s.title).join(' | ');
    // a part of a chapter in two parts may open with a group for a main heading that starts in the other part: its heading links there, with no data-id
    ok(await page.$$eval('#toclist .grp:not(.opening)', g => g.filter(x => x.querySelector('li a[data-id]') === x.querySelector('li a')).map(x => x.getAttribute('aria-label')).join(' | ')) === want, 'grouped under the main headings: ' + want);
    ok(await page.$$eval('#toclist .grp:not(.opening)', g => g.every(x => x.querySelector('li').classList.contains('mj'))), 'each group starts with its main heading');
  } else {
    const letters = await page.$$eval('#toclist .grp:not(.opening) li:not(.sh) a[data-id]', a => new Set(a.map(x => x.textContent.trim()[0].toUpperCase())).size);
    ok(await page.$$eval('#toclist .grp h3', h => h.length) >= Math.min(4, letters), 'letter groups (' + letters + ' letters)');
  }
  ok(await page.isHidden('#cont') && (await page.textContent('#start')) === 'Start reading', 'first visit: Start reading, no Continue');
  ok(await noSideways(page), 'no sideways scroll at 1440');
  await page.screenshot({ path: OUT + 'home-1440.png' });

  // pick a topic
  await page.click(`#toclist a[data-id="${T1.id}"]`);
  await page.waitForFunction(() => document.body.dataset.view === 'read');
  await page.waitForTimeout(400);
  const top = await page.evaluate(id => document.getElementById(id).getBoundingClientRect().top, T1.id);
  // the chapter's first topic stands under the chapter's title, so with the page at its top it is lower down
  const atStart = T1.id === SECS[0].id && await page.evaluate(() => scrollY) === 0;
  // Daily Sessions: a short last topic near the end of a short page cannot be scrolled all the way up: the page is at its bottom
  const atBottom = top > 68 && await page.evaluate(() => scrollY > 0 && scrollY + innerHeight >= document.documentElement.scrollHeight - 2);
  ok(Math.abs(top - 68) < 4 || atStart || atBottom, 'topic lands at the top of the screen (' + Math.round(top) + 'px' + (atStart ? ', the first topic, page at its top' : '') + (atBottom ? ', page scrolled to its end' : '') + ')');
  ok((await page.textContent('#tp')) === full(T1), 'bar shows the topic: ' + (await page.textContent('#tp')));
  ok(await page.evaluate(() => location.hash) === '#' + T1.id, 'address is #' + T1.id);
  if (!NOFN) {
  await page.waitForSelector('#viewer h2');
  ok(await page.$eval('#text .cl[aria-pressed="true"]', el => el.closest('section').id) === T1.id, 'sources panel opens on the topic\'s first footnote');
  }
  await page.waitForTimeout(1200);
  await page.screenshot({ path: OUT + 'read-1440.png' });

  // keep scrolling into the next topics
  const tb = await page.locator('#text').boundingBox(); await page.mouse.move(tb.x + 200, 500);   // over the text, not the sources panel
  await page.mouse.wheel(0, 2600); await page.waitForTimeout(500);
  const tp2 = await page.textContent('#tp');
  const atEnd = await page.evaluate(() => scrollY + innerHeight >= document.documentElement.scrollHeight - 2);
  // a topic longer than the scroll (Committee on Ethics: Rule XXXVII runs five pages) is still being read
  const longTopic = tp2 === full(T1) && await page.evaluate(id => { const r = document.getElementById(id).getBoundingClientRect(); return r.bottom > innerHeight || (r.top < 68 && r.bottom > 108); }, T1.id);   // Privileged Business (2026-12-17): a 3,000 px opening topic still fills the top of the screen after the 2,600 px scroll, the next topic only half way down
  if (tp2 === full(T1) && atEnd && SECS.length < 6) console.log('skip the scroll-on check: the chapter is too short to scroll past this topic');
  // Galleries (2026-12-17): the pick fell on the chapter's last topic, so there is no later topic to scroll into
  else if (tp2 === full(T1) && atEnd && SECS[SECS.length - 1].id === T1.id) console.log('skip the scroll-on check: this is the last topic and the page is scrolled to its end');
  else if (longTopic) console.log('skip the scroll-on check: this topic is longer than the scroll (' + tp2 + ')');
  else ok(tp2 !== full(T1) && tp2.length > 0, 'scrolling on moves into later topics (' + tp2 + ')');
  const y = await page.evaluate(() => scrollY);

  // back to contents, and continue
  await go('#tab-home', 'home');
  ok(await v() === 'home', 'Contents button returns to the contents page');
  const curId = await page.$eval('#toclist a[aria-current="true"]', e => e.dataset.id);
  ok(full(SECS.find(s => s.id === curId)) === tp2, 'contents marks the topic being read (' + curId + ')');
  ok(await page.isVisible('#toclist a[aria-current="true"]'), 'that topic is on screen');
  ok((await page.textContent('#contv')) === tp2 && (await page.textContent('#start')) === 'Start from the beginning', 'Continue reading names it');
  await page.screenshot({ path: OUT + 'home-back-1440.png' });
  await page.click('#cont');
  await page.waitForFunction(() => document.body.dataset.view === 'read');
  ok(Math.abs(await page.evaluate(() => scrollY) - y) < 2, 'Continue returns to the exact spot');
  // browser back from contents also returns to the spot
  await go('#tab-home', 'home'); await page.goBack(); await page.waitForFunction(() => document.body.dataset.view === 'read'); await page.waitForTimeout(150);
  ok(await v() === 'read' && Math.abs(await page.evaluate(() => scrollY) - y) < 2, 'browser Back returns to the exact spot');
  // choosing the same topic again from contents goes to its top
  await go('#tab-home', 'home'); await go(`#toclist a[data-id="${T1.id}"]`, 'read');
  ok(Math.abs(await page.evaluate(id => document.getElementById(id).getBoundingClientRect().top, T1.id) - 68) < 4 || (T1.id === SECS[0].id && await page.evaluate(() => scrollY) === 0) || await page.evaluate(id => document.getElementById(id).getBoundingClientRect().top > 68 && scrollY > 0 && scrollY + innerHeight >= document.documentElement.scrollHeight - 2, T1.id), 'picking a topic again goes to its start');
  // Start from the beginning
  await go('#tab-home', 'home'); await go('#start', 'read');
  ok(await page.evaluate(() => scrollY) === 0 && (await page.textContent('#tp')) === full(SECS[0]), 'Start from the beginning goes to the top');
  // Read tab from contents
  await go('#tab-home', 'home'); await go('#tab-read', 'read');
  ok(await v() === 'read' && await page.evaluate(() => scrollY) === 0, 'Read button returns to the spot');

  // search on the contents page: two words from the text that are in no topic title
  await go('#tab-home', 'home');
  const phrase = await page.evaluate(() => {
    const titles = [...document.querySelectorAll('#toclist a')].map(a => (a.dataset.full + ' ' + a.textContent).toLowerCase());
    for (const p of document.querySelectorAll('#text p')) {
      const ws = p.textContent.toLowerCase().replace(/[^a-z ]/g, ' ').split(/\s+/).filter(w => w.length > 4);
      for (let i = 0; i + 1 < ws.length; i++) { const q = ws[i] + ' ' + ws[i + 1]; if (!titles.some(t => t.includes(ws[i]) || t.includes(ws[i + 1]))) return q; }
    }
  });
  await page.fill('#q', phrase); await page.waitForTimeout(500);
  ok(await page.isVisible('#results .rc'), `search for "${phrase}" shows results: ` + (await page.textContent('#results .rc')));
  ok(await page.isVisible('#nomatch'), `no topic title matches "${phrase}"`);
  await page.click('#results li button[data-p]');
  await page.waitForFunction(() => document.body.dataset.view === 'read'); await page.waitForTimeout(300);
  ok(await page.evaluate(() => { const e = document.querySelector('#text .flash'); if (!e) return false; const r = e.getBoundingClientRect(); return r.top > 60 && r.bottom < innerHeight; }), 'text result opens the passage, highlighted');
  await go('#tab-home', 'home');
  ok(await page.isVisible('#results li button'), 'results still there after going back');
  if (FILTER) {
  await page.fill('#q', FILTER); await page.waitForTimeout(500);
  const shownTopics = await page.$$eval('#toclist li:not([hidden])', l => l.length);
  ok(shownTopics >= 3 && shownTopics < SECS.length, `topic list filters by title for "${FILTER}" (${shownTopics} shown)`);
  } else console.log('skip the title filter check: no word is in 3 topic titles and not in nearly all');
  ok(await page.$$eval('#toclist li.sh:not([hidden])', subs => subs.every(li => { let p = li.previousElementSibling; while (p && p.classList.contains('sh')) p = p.previousElementSibling; return !p || !p.hidden; })), 'a matching subheading keeps its topic in view');
  ok(await page.$$eval('#toclist .grp:not([hidden])', gs => gs.every(g => !g.querySelector('li.mj') || !g.querySelector('li.mj').hidden)), 'a group with a match keeps its main heading in view');
  await page.screenshot({ path: OUT + 'home-filter-1440.png' });
  await page.fill('#q', 'journal'); await page.waitForTimeout(500);
  if (!(await page.$('#results li button[data-f]'))) { await page.fill('#q', 'record'); await page.waitForTimeout(500); }   // a chapter whose footnotes never cite the Journal
  if (!(await page.$('#results li button[data-f]')) && FNS.length) {   // nor the Record (Committee on Intelligence: one footnote, "Name changed …")
    const w = (FNS[0].parts || []).map(p => p.t).join(' ').replace(/[^A-Za-z ]/g, ' ').split(/\s+/).sort((a, b) => b.length - a.length)[0];
    if (w) { await page.fill('#q', w.toLowerCase()); await page.waitForTimeout(500); } }
  const fbtn = await page.$('#results li button[data-f]');
  if (fbtn) {
  const fnum = await fbtn.getAttribute('data-f'); await fbtn.click();
  await page.waitForFunction(() => document.body.dataset.view === 'read'); await page.waitForTimeout(500);
  ok((await page.textContent('#viewer .fnlabel')).includes('footnote ' + fnum), 'footnote result opens footnote ' + fnum);
  await go('#tab-home', 'home'); } else { ok(NOFN, 'no footnote results (the chapter has no footnotes)'); }
  await page.fill('#q', ''); await page.waitForTimeout(400);
  ok(await page.$$eval('#toclist li:not([hidden]) a[data-id]', l => l.length) === SECS.length && await page.isHidden('#results'), 'clearing the search restores the list');

  // citation index
  await go('#tab-index', 'index');
  if (!CITES.length) {   // Commissions and Committees: no citations at all
    await page.waitForSelector('#ixview h2');
    ok(await page.$$eval('#ixview tbody tr', r => r.length) === 0 && (await page.textContent('#ixview')).includes('cites no sources'), 'index says the chapter cites no sources');
  } else {
  await page.waitForSelector('#ixview tbody tr');
  ok(await page.$$eval('#ixview tbody tr', r => r.length) === ixKeys.size, `index has ${ixKeys.size} rows`);
  }
  if (LAWCITE) {
    await page.click(`.ixc[data-c="${LAWCITE.id}"]`); await page.waitForTimeout(1500);
    ok((await page.textContent('#viewer h2')).length > 0, 'index citation opens in the panel: ' + (await page.textContent('#viewer h2')));
  }
  await page.screenshot({ path: OUT + 'index-1440.png' });
  if (!NOFN) {
  const fl = await page.$('#ixview tbody tr .by a[data-fn]'); const fn2 = await fl.textContent(); await fl.click();
  await page.waitForFunction(() => document.body.dataset.view === 'read'); await page.waitForTimeout(500);
  ok((await page.textContent('#viewer .fnlabel')).includes('footnote ' + fn2) && await page.evaluate(n => { const r = document.querySelector(`.cl[data-fn="${n}"]`).getBoundingClientRect(); return r.top > 60 && r.bottom < innerHeight; }, fn2), 'index footnote link opens footnote ' + fn2 + ' in the text');
  }
  await go('#tab-index', 'index');
  const xl2 = await page.$('#ixview tbody tr .by a[data-x]');
  if (xl2) { const x = await xl2.getAttribute('data-x'); await xl2.click(); await page.waitForFunction(() => document.body.dataset.view === 'read'); await page.waitForTimeout(400);
    ok(await page.evaluate(x => { const r = document.querySelector(`#text [data-x="${x}"]`).getBoundingClientRect(); return r.top > 60 && r.bottom < innerHeight; }, x), 'index "text" link opens the mention ' + x); }

  // a cross-reference to another topic of this chapter, then the Back pill
  await go('#tab-home', 'home'); await go(`#toclist a[data-id="${SECS[0].id}"]`, 'read');
  const HASXREF = JUMPFN || await page.$('#text a.xref:not(.ext)');
  if (!HASXREF) {
    console.log('skip no jump inside the chapter (no footnote pointer or in-chapter cross-reference: Appeals)');
    await go('#tab-home', 'home'); await go(`#toclist a[data-id="${T2.id}"]`, 'read'); await page.waitForTimeout(800);   // leave the reader in a topic, as the jump would
  }
  else {
  if (JUMPFN) {
    const f = await page.$(`.cl[data-fn="${JUMPFN.n}"]`); await f.scrollIntoViewIfNeeded(); await f.click(); await page.waitForTimeout(400);
    await page.click('#viewer a.ref[data-jump]'); await page.waitForTimeout(500);
  } else {
    const a = await page.$('#text a.xref:not(.ext)'); await a.scrollIntoViewIfNeeded(); await a.click(); await page.waitForTimeout(500);
  }
  ok(await page.isVisible('#back'), 'jump inside the chapter shows ' + (await page.textContent('#back')));
  await go('#tab-home', 'home');
  ok(await page.isHidden('#back'), 'Back pill hidden on the contents page');
  await go('#tab-read', 'read'); await page.click('#back'); await page.waitForTimeout(400);
  ok(await page.evaluate(n => { const e = n ? document.querySelector(`.cl[data-fn="${n}"]`) : document.querySelector('#text a.xref:not(.ext)'); const r = e.getBoundingClientRect(); return r.top > 60 && r.bottom < innerHeight; }, JUMPFN ? JUMPFN.n : null), 'Back pill returns to where the jump started');
  }

  // a fresh visit remembers the last topic
  await go('#tab-home', 'home'); await go(`#toclist a[data-id="${T2.id}"]`, 'read'); await page.waitForTimeout(800);   // leave the reader past the first topic (Continue reading is not offered for the first)
  const p2 = await ctx.newPage(); watch(p2, 'revisit');
  await p2.goto(BASE); await p2.waitForSelector('#loadstate[hidden]', { state: 'attached' });
  if (SECS.length > 1) ok(await p2.isVisible('#cont') && (await p2.textContent('#contv')).length > 0, 'next visit offers Continue reading: ' + (await p2.textContent('#contv')));
  else console.log('skip Continue reading: the chapter is one section (Campaign Expenditures), and it is not offered for the first');
  ok(await p2.evaluate(() => scrollY) === 0, 'next visit starts at the top of the contents');
  await p2.close();
  await ctx.close();

  // ~700px beside a chat, light and dark
  for (const scheme of ['light', 'dark']) {
    const c = await browser.newContext({ viewport: { width: 700, height: 900 }, deviceScaleFactor: 1, colorScheme: scheme });
    const p = await c.newPage(); watch(p, '700 ' + scheme);
    await p.goto(BASE); await p.waitForSelector('#loadstate[hidden]', { state: 'attached' });
    ok(await noSideways(p), `no sideways scroll at 700 (${scheme}, contents)`);
    await p.screenshot({ path: OUT + `home-700-${scheme}.png` });
    await p.click(`#toclist a[data-id="${T2.id}"]`); await p.waitForFunction(() => document.body.dataset.view === 'read'); await p.waitForTimeout(300);
    ok(await noSideways(p), `no sideways scroll at 700 (${scheme}, reading)`);
    await p.screenshot({ path: OUT + `read-700-${scheme}.png` });
    await c.close();
  }
  // wide dark reading page
  { const c = await browser.newContext({ viewport: { width: 1280, height: 860 }, deviceScaleFactor: 1, colorScheme: 'dark' });
    const p = await c.newPage(); watch(p, 'dark');
    await p.goto(BASE + '#' + T3.id); await p.waitForSelector('#loadstate[hidden]', { state: 'attached' }); await p.waitForTimeout(1500);
    ok(await p.evaluate(() => document.body.dataset.view) === 'read', 'a link to a topic opens straight to the reading page');
    await p.screenshot({ path: OUT + 'read-1280-dark.png' });
    await c.close(); }

  // phone
  const pc = await browser.newContext({ ...devices['iPhone 13'] });
  const pp = await pc.newPage(); watch(pp, 'phone');
  await pp.goto(BASE); await pp.waitForSelector('#loadstate[hidden]', { state: 'attached' });
  ok(await noSideways(pp), 'no sideways scroll on a phone (contents)');
  ok(await pp.isHidden('.bt') && (await pp.textContent('#tab-index')).trim().endsWith('Index'), 'phone bar: three buttons');
  await pp.screenshot({ path: OUT + 'home-phone.png' });
  await pp.click(`#toclist a[data-id="${T3.id}"]`); await pp.waitForFunction(() => document.body.dataset.view === 'read'); await pp.waitForTimeout(300);
  ok(await noSideways(pp), 'no sideways scroll on a phone (reading)');
  if (CITES.length) {   // Commissions and Committees: nothing to tap, no sheet
  await pp.click(NOFN ? '#text button.law' : `#text section[id="${T3.id}"] .cl`); await pp.waitForTimeout(2500);   // Senate Legal Counsel: [id=…] (an id that starts with a digit, "4-advice-…", is not a valid #selector)
  ok(await pp.evaluate(() => document.querySelector('#viewer').classList.contains('open')), 'tapping a sentence opens the sources sheet');
  await pp.screenshot({ path: OUT + 'sheet-phone.png' });
  await pp.click('#close'); await pp.waitForTimeout(400);
  } else { ok(await pp.$$eval('#text .cl, #text button.law', x => x.length) === 0, 'phone: nothing in the text opens the sources sheet (no citations)'); await pp.screenshot({ path: OUT + 'read-phone.png' }); }
  await realClick(pp, '#tab-home'); await pp.waitForFunction(() => document.body.dataset.view === 'home'); await pp.waitForTimeout(200);
  ok(await pp.isVisible('#toclist a[aria-current="true"]'), 'phone: back on contents with the topic in view');
  await pp.screenshot({ path: OUT + 'home-back-phone.png' });
  await pc.close();

  await browser.close();
  console.log('\n' + (fails.length ? fails.length + ' FAILED' : 'all passed') + '\nERRORS:\n' + errs.join('\n'));
})();
