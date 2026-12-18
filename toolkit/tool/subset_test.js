// Cut each shared-file citation's pages with pdf-lib, as the page's Save PDF does; and, for each citation that shows
// retyped Record pages ("rt"), put its pages together as shown (retyped copies where there are some), as Save PDF does.
// Usage: node subset_test.js <site folder> [output folder]
const fs = require('fs'), path = require('path');
if (!process.argv[2]) { console.error('Usage: node subset_test.js <site folder> [output folder]'); process.exit(2); }
const PUB = path.join(process.argv[2], 'pub');
const OUT = process.argv[3] || path.join(__dirname, '..', 'subsets');
fs.mkdirSync(OUT, { recursive: true });
const PDFLib = require(path.join(PUB, 'lib', 'pdf-lib.min.js'));
(async () => {
  const recs = JSON.parse(fs.readFileSync(path.join(PUB, 'data.json'), 'utf8'));
  const cites = recs.filter(r => r.type === 'cite' && r.file && r.pg);
  const cache = new Map(); let ok = 0, bad = 0;
  const list = [];
  for (const c of cites) {
    try {
      if (!cache.has(c.file)) cache.set(c.file, await PDFLib.PDFDocument.load(fs.readFileSync(path.join(PUB, c.file))));
      const src = cache.get(c.file), doc = await PDFLib.PDFDocument.create();
      for (const p of await doc.copyPages(src, c.pg)) doc.addPage(p);
      const bytes = await doc.save();
      const back = await PDFLib.PDFDocument.load(bytes);
      if (back.getPageCount() !== c.pg.length || c.pg.length !== c.cap.length) throw new Error('page count');
      const name = c.id.replace(/[^\w.-]/g, '_') + '.pdf';
      fs.writeFileSync(path.join(OUT, name), bytes);
      list.push({ id: c.id, out: name });
      ok++;
    } catch (e) { bad++; console.log('FAIL', c.id, c.file, e.message); }
  }
  for (const c of recs.filter(r => r.type === 'cite' && r.file && r.rt)) {
    try {
      const idx = c.pg || c.cap.map((_, i) => i);
      const doc = await PDFLib.PDFDocument.create();
      for (const [i, p] of idx.entries()) {
        const [f, q] = c.rt[i] ? c.rt[i] : [c.file, p];
        if (!cache.has(f)) cache.set(f, await PDFLib.PDFDocument.load(fs.readFileSync(path.join(PUB, f))));
        const [pg] = await doc.copyPages(cache.get(f), [q]);
        doc.addPage(pg);
      }
      const bytes = await doc.save();
      if ((await PDFLib.PDFDocument.load(bytes)).getPageCount() !== c.cap.length) throw new Error('page count');
      const name = c.id.replace(/[^\w.-]/g, '_') + '-retyped.pdf';
      fs.writeFileSync(path.join(OUT, name), bytes);
      list.push({ id: c.id, out: name, retyped: c.rt.filter(Boolean).length });
      ok++;
    } catch (e) { bad++; console.log('FAIL retyped', c.id, e.message); }
  }
  fs.writeFileSync(path.join(OUT, 'list.json'), JSON.stringify(list));
  console.log('subsets ok', ok, 'failed', bad);
})();
