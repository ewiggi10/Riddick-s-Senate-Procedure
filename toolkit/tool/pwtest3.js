// Shared-file citations: pages shown, Save PDF output, citations with no PDF, and the index count.
// Retyped Record pages ("rt"): shown by default with their captions marked, saved as shown ("-retyped" in the name);
// "Show original scan" switches to the scans (and Save PDF saves those), and the choice is remembered.
// Usage: node pwtest3.js <site folder>   (serve <site>/pub on 127.0.0.1:8792 first)
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const SITE = process.argv[2];
if (!SITE) { console.error('Usage: node ' + path.basename(__filename) + ' <site folder>'); process.exit(2); }
const BASE = 'http://127.0.0.1:' + (process.env.RPORT || 8792) + '/index.html';
(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  await ctx.addInitScript(() => {
    window.__saved = [];
    window.claude = {
      use: async name => name === 'downloads' ? {
        save: async ({ filename, data }) => { window.__saved.push({ filename, data }); return { status: 'saved' }; }
      } : null
    };
  });
  const page = await ctx.newPage();
  const errors = [];
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('pageerror', e => errors.push(String(e)));
  await page.goto(BASE + '#' + JSON.parse(fs.readFileSync(path.join(SITE, 'pub', 'data.json'), 'utf8')).find(r => r.type === 'sec').id);
  await page.waitForSelector('#loadstate[hidden]', { state: 'attached', timeout: 30000 });

  // pick test citations: each kind of citation that uses a shared file, plus one whose pages are out of order
  const RECS = JSON.parse(fs.readFileSync(path.join(SITE, 'pub', 'data.json'), 'utf8'));
  const CITES = new Map(RECS.filter(r => r.type === 'cite').map(r => [r.id, r]));
  if (!CITES.size) { console.log('skip: the chapter cites nothing (Commissions and Committees), so there is no PDF to save; pwtest4 checks the empty index'); process.exit(0); }
  const all = [...CITES.values()].filter(c => c.pg);
  const ids = [];
  const take = f => { const c = all.find(f); if (c && !ids.includes(c.id)) ids.push(c.id); };
  take(c => c.k === 'rec' && c.pg.some((p, i) => i && p < c.pg[i - 1]));
  take(c => c.k === 'rec');
  for (const k of ['daily', 'jrn', 'rid', 'rule', 'cba', 'const', 'usc', 'stat']) take(c => c.k === k);
  take(c => c.k === 'jrn' && c.file.startsWith('rec/'));          // a Journal citation shown as the Record's pages
  take(c => c.rt && c.pg && c.rt.some(Boolean));                  // retyped pages: one with a page list, one without
  { const c = [...CITES.values()].find(c => c.rt && c.file && !c.pg && c.rt.some(Boolean) && c.by.length); if (c && !ids.includes(c.id)) ids.push(c.id); }
  const picks = ids.map(id => { const c = CITES.get(id); return { id, file: c.file, pg: c.pg, cap: c.cap, save: c.save, by: c.by, rt: c.rt }; });
  console.log('testing', picks.map(p => `${p.id} → ${p.file} [${p.pg}]`).join('\n        '));

  const open = async t => {
    const fn = t.by.find(b => typeof b === 'number');
    if (fn !== undefined) {
      await page.click(`#text .cl[data-fn="${fn}"]`);
      await page.waitForSelector(`#viewer button.ref[data-c="${t.id}"]`);
      await page.click(`#viewer button.ref[data-c="${t.id}"]`);
    } else {
      const b = t.by[0];
      const sel = String(b).startsWith('x') ? `#text button.xref[data-x="${b}"][data-c="${t.id}"]` : `#text button.law[data-x="${b}"]`;
      await page.click(sel);
      if (await page.$(`#viewer button.ref[data-c="${t.id}"]`)) await page.click(`#viewer button.ref[data-c="${t.id}"]`);
    }
  };
  // what a citation should show: [file, page] for each of its pages, the retyped copy where there is one (unless scans)
  const shownAs = (t, scans) => (t.pg || t.cap.map((_, i) => i)).map((p, i) => !scans && t.rt && t.rt[i] ? [t.rt[i][0], t.rt[i][1], true] : [t.file, p, false]);
  const wantCaps = (t, scans) => scans || !t.rt ? t.cap : t.cap.map((c, i) => c + (t.rt[i] ? ' · retyped from the scan' : ' · original scan (not retyped yet)'));
  const check = async (t, scans) => {
    const w = shownAs(t, scans);
    await page.waitForFunction(n => document.querySelectorAll('#pages figure').length === n && document.querySelector('#pstate').hidden, t.cap.length, { timeout: 20000 });
    const caps = await page.$$eval('#pages figcaption', fs => fs.map(f => f.textContent));
    if (JSON.stringify(caps) !== JSON.stringify(wantCaps(t, scans))) throw new Error(`${t.id}: captions ${JSON.stringify(caps)}`);
    await page.waitForFunction(() => { const c = document.querySelector('#pages canvas'); return c && c.width > 0; }, null, { timeout: 20000 });
    // the shown pages are the cited ones: compare the text of each shown page with the pack page it should be
    const shown = await page.evaluate(async w => {
      const docs = {};
      for (const [f] of w) if (!docs[f]) docs[f] = await pdfjsLib.getDocument({ data: new Uint8Array(await (await fetch(JSON.parse((document.getElementById('blobs') || {}).textContent || '{}')[f] || f)).arrayBuffer()), isEvalSupported: false }).promise;
      const txt = async ([f, i]) => (await (await docs[f].getPage(i + 1)).getTextContent()).items.map(x => x.str).join('').slice(0, 200);
      const sheets = [...document.querySelectorAll('#pages .sheet')].map(s => [+s.dataset.p, s.dataset.rt === '1']);
      return { sheets, want: await Promise.all(w.map(txt)) };
    }, w);
    if (JSON.stringify(shown.sheets) !== JSON.stringify(w.map(x => [x[1], x[2]]))) throw new Error(`${t.id}: sheets ${JSON.stringify(shown.sheets)}`);
    // Save PDF
    await page.waitForSelector('#save:not([hidden])');
    const before = await page.evaluate(() => window.__saved.length);
    await page.click('#save');
    await page.waitForFunction(n => window.__saved.length > n, before, { timeout: 20000 });
    const saved = await page.evaluate(async () => {
      const s = window.__saved[window.__saved.length - 1];
      const doc = await pdfjsLib.getDocument({ data: new Uint8Array(await s.data.arrayBuffer()), isEvalSupported: false }).promise;
      const texts = [];
      for (let i = 1; i <= doc.numPages; i++) texts.push((await (await doc.getPage(i)).getTextContent()).items.map(x => x.str).join('').slice(0, 200));
      return { filename: s.filename, n: doc.numPages, texts, said: document.querySelector('#said').textContent };
    });
    const name = w.some(x => x[2]) ? t.save.replace(/\.pdf$/, '-retyped.pdf') : t.save;
    if (saved.filename !== name) throw new Error(`${t.id}: saved as ${saved.filename}`);
    if (saved.n !== t.cap.length) throw new Error(`${t.id}: saved ${saved.n} pages`);
    if (JSON.stringify(saved.texts) !== JSON.stringify(shown.want)) throw new Error(`${t.id}: saved pages differ from the shown pages`);
    console.log(`ok ${t.id}${scans ? ' (original scans)' : ''}: ${caps.length} page(s) shown${w.some(x => x[2]) ? ` (${w.filter(x => x[2]).length} retyped)` : ''} and saved as ${saved.filename} · ${saved.said}`);
  };
  for (const t of picks) {
    await open(t);
    await check(t, false);
    if (t.rt) {                                                 // switch to the scans and back; the choice is remembered
      const note = await page.$$eval('#viewer .infonote', ns => ns.map(n => n.textContent).find(x => /retyped for easier reading/.test(x)));
      if (!note) throw new Error(`${t.id}: no note about the retyped page`);
      if ((await page.textContent('#rtmode')) !== 'Show original scan') throw new Error(`${t.id}: switch reads ${await page.textContent('#rtmode')}`);
      await page.click('#rtmode');
      if (await page.evaluate(() => document.activeElement && document.activeElement.id) !== 'rtmode') throw new Error('focus left the switch');
      await check(t, true);
      if (!/^Show retyped page/.test(await page.textContent('#rtmode'))) throw new Error(`${t.id}: switch reads ${await page.textContent('#rtmode')}`);
      if (await page.evaluate(() => localStorage.getItem('riddick-scan')) !== '1') throw new Error('the choice of scans was not remembered');
      await page.click('#rtmode');
      await check(t, false);
      if (t.pg === undefined) {                                 // a whole-file citation saves its own file as it is, in scans
        await page.click('#rtmode');
        await check(t, true);
        const same = await page.evaluate(async f => {
          const s = window.__saved[window.__saved.length - 1];
          const a = new Uint8Array(await s.data.arrayBuffer()), b = new Uint8Array(await (await fetch(JSON.parse((document.getElementById('blobs') || {}).textContent || '{}')[f] || f)).arrayBuffer());
          return a.length === b.length && a.every((x, i) => x === b[i]);
        }, t.file);
        if (!same) throw new Error(`${t.id}: the scan's whole file was not saved as it is`);
        await page.click('#rtmode');
        await check(t, false);
        console.log(`ok ${t.id}: with the scans shown, Save PDF gives the file itself, byte for byte`);
      }
    }
  }

  // a citation with its own whole file still saves the file as is (one of each kind)
  for (const k of ['rec', 'daily', 'jrn', 'rule', 'const', 'usc', 'stat', 'cba', 'rid']) {
    const wc = [...CITES.values()].find(c => c.k === k && c.file && !c.pg && !c.fp && !c.rt && c.by.length);
    if (!wc) continue;
    await open({ id: wc.id, by: wc.by });
    await page.waitForSelector('#save:not([hidden])', { timeout: 20000 });
    const nb = await page.evaluate(() => window.__saved.length);
    await page.click('#save');
    await page.waitForFunction(n => window.__saved.length > n, nb);
    const same = await page.evaluate(async f => {
      const s = window.__saved[window.__saved.length - 1];
      const a = new Uint8Array(await s.data.arrayBuffer()), b = new Uint8Array(await (await fetch(JSON.parse((document.getElementById('blobs') || {}).textContent || '{}')[f] || f)).arrayBuffer());
      return { same: a.length === b.length && a.every((x, i) => x === b[i]), name: s.filename };
    }, wc.file);
    console.log(`whole-file ${k} citation ${wc.id} saved as ${same.name}, byte-identical to ${wc.file}: ${same.same}`);
    if (!same.same || same.name !== wc.save) throw new Error('whole-file save differs: ' + wc.id);
  }

  // a citation too long for one file (pack.py cut it into parts, "fp"): Save PDF joins the parts' pages, each unchanged
  for (const fc of [...CITES.values()].filter(c => c.fp && c.by.length).slice(0, 1)) {
    await open({ id: fc.id, by: fc.by });
    await page.waitForSelector('#save:not([hidden])', { timeout: 60000 });
    const nb = await page.evaluate(() => window.__saved.length);
    await page.click('#save');
    await page.waitForFunction(n => window.__saved.length > n, nb, { timeout: 120000 });
    const b64 = await page.evaluate(async () => { const s = window.__saved[window.__saved.length - 1]; const a = new Uint8Array(await s.data.arrayBuffer()); let t = ''; for (let i = 0; i < a.length; i += 32768) t += String.fromCharCode(...a.subarray(i, i + 32768)); return [s.filename, btoa(t)]; });
    const tmp = require('os').tmpdir() + '/fp-save.pdf'; fs.writeFileSync(tmp, Buffer.from(b64[1], 'base64'));
    const parts = [...new Set(fc.fp.map(x => x[0]))].map(f => path.join(SITE, 'pub', f));
    const r = require('child_process').execFileSync('python3', ['-c', `
import sys, json
from pypdf import PdfReader
import os, re
s = PdfReader(sys.argv[1]); fp = json.loads(sys.argv[2]); site = sys.argv[3]
m = re.search(r'<script id="blobs"[^>]*>(.*?)</script>', open(site + '/index.html').read(), re.S)
bm = json.loads(m.group(1)) if m else {}
loc = lambda f: site + '/' + f if os.path.exists(site + '/' + f) else site + bm[f]
rd = {}
bad = [j for j, (f, i) in enumerate(fp) if (rd.setdefault(f, PdfReader(loc(f))).pages[i].extract_text() or '') != (s.pages[j].extract_text() or '')]
print(len(s.pages), len(fp), len(bad))`, tmp, JSON.stringify(fc.fp), path.join(SITE, 'pub')]).toString().trim().split(' ').map(Number);
    console.log(`split citation ${fc.id} (${parts.length} parts) saved as ${b64[0]}: ${r[0]} pages of ${r[1]}, ${r[2]} differing`);
    if (r[0] !== r[1] || r[2] || b64[0] !== fc.save) throw new Error('split-file save differs: ' + fc.id);
  }

  // a citation whose pages are not online: its notes and Copy citation, but no PDF, Save or Enlarge
  for (const c of [...CITES.values()].filter(c => !c.file && c.by.some(b => typeof b === 'number')).slice(0, 3)) {
    await page.click(`#text .cl[data-fn="${c.by.find(b => typeof b === 'number')}"]`);
    await page.click(`#viewer button.ref[data-c="${c.id}"]`).catch(() => {});
    await page.waitForTimeout(400);
    const st = await page.evaluate(() => ({ save: !!document.querySelector('#save'), zoom: !!document.querySelector('#zoom'), pages: !!document.querySelector('#pages'),
      copy: !!document.querySelector('#copy'), h: document.querySelector('#viewer h2')?.textContent, warn: document.querySelectorAll('#viewer .note.w, #viewer .warn').length }));
    if (st.save || st.zoom || st.pages || !st.copy) throw new Error(`${c.id}: no-PDF citation shows ${JSON.stringify(st)}`);
    await page.click('#copy'); await page.waitForTimeout(200);
    console.log(`ok ${c.id} (no PDF): heading "${st.h}", Copy citation → ${await page.textContent('#said')}`);
  }

  // index view: one row per distinct set of cited pages
  await page.click('#tab-index');
  await page.waitForSelector('#ixview tbody tr');
  const rows = await page.$$eval('#ixview tbody tr', r => r.length);
  const want = new Set([...CITES.values()].map(c => c.ix.g + '|' + (c.file ? c.file + '#' + (c.pg ? c.pg.join(',') : '') : c.id))).size;
  console.log('index rows', rows, 'expected', want);
  if (rows !== want) throw new Error('index rows ' + rows);
  const libLoads = await page.evaluate(() => performance.getEntriesByType('resource').filter(e => e.name.includes('pdf-lib')).length);
  console.log('pdf-lib loaded', libLoads, 'time(s)');
  console.log('console errors', errors.length ? errors : 'none');
  await browser.close();
})().catch(e => { console.error('TEST FAILED', e.message); process.exit(1); });
