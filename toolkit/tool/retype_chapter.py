#!/usr/bin/env python3
"""Retyped pages for a chapter: the Record pages it shows, getting each one ready to read, and keeping finished ones.

A retyped page is a new, clean copy of a scanned Congressional Record page, made by retype.py from the scan with the
reading protocol in README section 6: never from machine readings alone. The chapter page shows the retyped copy where
there is one, with a button to switch to the scan; Save PDF saves what is shown (pack.py, rtpack.py).

Each finished page is kept in this toolkit, so no later session has to redo it: riddick/<prefix>_retype_NN.json (files
of at most about 3 MB, so one read_file call gets each). For each page it holds the final text, the reader's own first
reading, every close-look decision, and the drawing plan from which `restore` draws the same PDF again, byte for byte
(sha256 checked; if the fonts or reportlab ever differ, the new PDF's text is checked word for word instead).

Usage (from $W/tool). <site> is a folder holding the chapter's data.json: the build folder $SITE, or, for a chapter
already published, a folder holding the data.json read from its artifact.
  retype_chapter.py list    <prefix> <site>           every Record page the chapter shows: kept, under way (how far) or
                                                      not started, with the citations that show it; from the build
                                                      folder's cut pages, how garbled govinfo's hidden text is
  retype_chapter.py prep    <prefix> <site> <key> …   cut each page (from the site's cut files, or else from govinfo by
                                                      the chapter's cut results) into riddick/<prefix>_retype/<key>/,
                                                      then retype.py layout and ocr there
  retype_chapter.py grey    <prefix> <site> <key> …   pages prepared before the grey pictures were kept: fetch it, and
                                                      make the strips again from it
  retype_chapter.py check   <prefix> <key>            after the reader's mine.txt: retype.py compare (flags and sheets)
  retype_chapter.py decide  <prefix> <key>            after decisions.txt: retype.py decide (decisions.json, final.txt);
                                                      every flag must be decided and every change from mine.txt must
                                                      have a decision
  retype_chapter.py build   <prefix> <site> <key> [proof]
                                                      build the PDF, check its text word for word, then the coverage
                                                      check and the side-by-side picture (and, with 'proof', the
                                                      line-by-line proof sheets as well)
  retype_chapter.py keep    <prefix> <site> <key> "<what you looked at and found>"
                                                      keep the page in the toolkit and copy it to <site>/rtp/<key>.pdf
  retype_chapter.py restore <prefix> <site>           draw every kept page again into <site>/rtp/ (checked)
  retype_chapter.py repack  <prefix> <folder>         a chapter already published: <folder>/data.json (read from its
                                                      artifact) gets every kept page, packed into <folder>/rtp/, ready
                                                      for a patch publish of data.json and rtp/
A key is 'rec-<volume>-<page>': rec-15-1642 is vol. 15, p. 1642. `list` prints them.
"""
import base64, datetime, difflib, glob, gzip, hashlib, io, json, os, re, shutil, subprocess, sys
from pypdf import PdfReader, PdfWriter
import rtpack

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.normpath(os.path.join(HERE, '..'))
RID = os.path.join(W, 'riddick')
RETYPE = os.path.join(HERE, 'retype.py')
STORE_MAX = 3_000_000            # bytes a kept-pages file may grow to (read_file returns at most 4 MiB a call)


def run(*args):
    r = subprocess.run([sys.executable, RETYPE] + [str(a) for a in args])
    if r.returncode: sys.exit(f'stopped: retype.py {args[0]} failed')


def load_recs(site):
    return json.load(open(os.path.join(site, 'data.json'), encoding='utf-8'))


def cites_by_key(recs):
    out = {}
    for c in recs:
        if c.get('type') == 'cite':
            for i, k in enumerate(rtpack.page_keys(c)):
                if k: out.setdefault(k, []).append((c, i))
    return out


def work_dir(prefix, key):
    return os.path.join(RID, f'{prefix}_retype', key)


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def read_lines_text(text):
    out = {}
    for ln in text.splitlines():
        if ln.strip():
            lid, t = ln.split('\t', 1); out[lid] = t
    return out


def title_of(key):
    _, v, p = key.split('-', 2)
    return f'Congressional Record, vol. {v}, page {p} (retyped from the scan on govinfo.gov)'


# ---------------------------------------------------------------- kept pages
def store_files(prefix):
    return sorted(glob.glob(os.path.join(RID, f'{prefix}_retype_[0-9][0-9].json')))


def load_store(prefix):
    """{key: (file, record)} for every kept page of the chapter."""
    out = {}
    for f in store_files(prefix):
        for k, r in json.load(open(f, encoding='utf-8'))['pages'].items():
            out[k] = (f, r)
    return out


def save_record(prefix, key, rec):
    kept = load_store(prefix)
    if key in kept:
        f = kept[key][0]
    else:
        fs = store_files(prefix)
        size = len(json.dumps(rec, ensure_ascii=False).encode())
        f = fs[-1] if fs and os.path.getsize(fs[-1]) + size < STORE_MAX else os.path.join(RID, f'{prefix}_retype_{len(fs) + 1:02d}.json')
    d = json.load(open(f, encoding='utf-8')) if os.path.exists(f) else dict(
        about='Retyped Record pages of this chapter, kept by retype_chapter.py keep: for each page its final text, '
              'and in "blob" (base64 of gzipped JSON) the reader\'s first reading, every close-look decision and the '
              'drawing plan. retype_chapter.py restore draws them again.', prefix=prefix, pages={})
    d['pages'][key] = rec
    d['pages'] = dict(sorted(d['pages'].items(), key=lambda kv: rtpack.sort_key(kv[0])))
    tmp = f + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(d, fh, ensure_ascii=False, indent=0)
    os.replace(tmp, f)
    return f


def unpack(rec):
    return json.loads(gzip.decompress(base64.b64decode(rec['blob'])).decode('utf-8'))


# ---------------------------------------------------------------- the scanned page
def page_source(prefix, site, key, recs):
    """The scanned page as a one-page PDF (bytes), and where it came from."""
    hits = cites_by_key(recs).get(key)
    if not hits: sys.exit(f'{key}: no citation in {site}/data.json shows this page')
    for c, i in hits:                                   # the site's own files: the build folder, or a published pub/
        f = os.path.join(site, c['file'])
        if not os.path.exists(f): continue
        r = PdfReader(f)
        idx = c['pg'][i] if c.get('pg') else i
        if not c.get('pg') and len(r.pages) != len(c['cap']): continue
        w = PdfWriter(); w.add_page(r.pages[idx]); b = io.BytesIO(); w.write(b)
        from slim import slim                           # the chapter now shows govinfo's own page; the retyping works
        return slim(b.getvalue())[0], dict(file=c['file'], index=idx)   # on the black-and-white copy, as before
    g = govinfo_page(prefix, key, hits)                 # else govinfo, by the chapter's cut results
    if not g: sys.exit(f'{key}: not in the site folder and not in riddick/{prefix}_cut_results*.json')
    url, idx = g
    from cutrange import open_remote, cut
    from slim import slim                               # the black-and-white working copy, as the site branch above
    _, rd = open_remote(url)
    return slim(cut(rd, [idx]))[0], dict(url=url, index=idx)


def govinfo_page(prefix, key, hits):
    """(govinfo PDF url, page index) of a Record page, from the chapter's cut results; or None."""
    _, v, p = key.split('-', 2)
    dates = set()                                       # the day's date: in the cut file's name and the citation
    for c, _ in hits:                                   # (not govinfo's volume year: December 1884 is filed as 1885)
        for t in (c.get('d'), c.get('save'), c.get('file'), (c.get('ix') or {}).get('sort')):
            dates |= set(re.findall(r'(1[789]\d\d|20\d\d)-?(\d\d)-?(\d\d)', t or ''))
    dates = {'-'.join(t) for t in dates}
    for f in sorted(glob.glob(os.path.join(RID, f'{prefix}_cut_results*.json'))):
        for res in json.load(open(f)):
            if not res.get('file', '').startswith('rec/'): continue
            m = re.search(r'(\d{4}-\d\d-\d\d)', res['file'])
            if not (m and m.group(1) in dates): continue
            for (url, printed), pg in zip(json.loads(res['key']), res['pages']):
                if str(printed) == p and (not re.search(r'-v\d+-', url) or f'-v{v}-' in url):
                    return url, pg['idx']
    return None


def grey_source(prefix, key, recs):
    """govinfo's own picture of the page when it is a grey one (the older volumes: 150 dpi grey pictures, which slim.py
    turns into the black-and-white pages the chapter shows): PNG bytes, else None. It keeps marks the black-and-white
    picture loses, so the reading strips and close-look sheets are made from it (retype.view_picture)."""
    import tempfile
    from PIL import Image
    g = govinfo_page(prefix, key, cites_by_key(recs).get(key) or [])
    if not g: return None
    from cutrange import open_remote, cut
    _, rd = open_remote(g[0])
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, 'p.pdf'); open(f, 'wb').write(cut(rd, [g[1]]))
        subprocess.run(['pdfimages', '-f', '1', '-l', '1', '-png', f, os.path.join(td, 'i')], check=True)
        pics = sorted(glob.glob(os.path.join(td, 'i-*.png')), key=lambda q: -(Image.open(q).size[0] * Image.open(q).size[1]))
        if not pics: return None
        im = Image.open(pics[0])
        if im.mode == '1' or im.size[0] >= 2000: return None     # already black and white, or not enlarged by slim.py
        b = io.BytesIO(); im.convert('L').save(b, 'PNG'); return b.getvalue()


def garble(pdf_bytes):
    """How garbled govinfo's hidden text of the page is: the share of its words of 3 letters or more that are not
    English words (a rough guide to how hard the scan is to read)."""
    try:
        from spellchecker import SpellChecker
    except ImportError:
        return None
    t = PdfReader(io.BytesIO(pdf_bytes)).pages[0].extract_text() or ''
    ws = [w.lower() for w in re.findall(r"[A-Za-z]{3,}", t)]
    if not ws: return 1.0
    sp = garble.sp = getattr(garble, 'sp', None) or SpellChecker()
    return len(sp.unknown(ws)) / len(ws) if ws else None


# ---------------------------------------------------------------- commands
STEPS = [('built: look at the side-by-side and any coverage gaps, then keep', 'build_report.json'),
         ('decided: build', 'final.txt'), ('checked: write decisions.txt, then decide', 'flags.json'), ('read: check', 'mine.txt'), ('ready to read', 'ocr.json'),
         ('cut: prep again', 'page.pdf')]


def state(prefix, key, kept):
    if key in kept: return 'kept'
    d = work_dir(prefix, key)
    for name, f in STEPS:
        if os.path.exists(os.path.join(d, f)): return name
    return 'not started'


def cmd_list(prefix, site):
    recs = load_recs(site)
    by = cites_by_key(recs)
    kept = load_store(prefix)
    rows = []
    for k in sorted(by, key=rtpack.sort_key):
        g = None
        for c, i in by[k]:
            f = os.path.join(site, c['file'])
            if os.path.exists(f) and not c.get('pg'):
                r = PdfReader(f)
                if len(r.pages) == len(c['cap']):
                    w = PdfWriter(); w.add_page(r.pages[i]); b = io.BytesIO(); w.write(b); g = garble(b.getvalue())
                    break
        rows.append((k, state(prefix, k, kept), g, sorted({c['id'] for c, _ in by[k]})))
    for k, st, g, ids in rows:
        print(f'{k:16} {st:42} {"" if g is None else f"garbled {g:4.0%}":13} cited by {", ".join(ids)}')
    n = len(rows); nk = sum(st == 'kept' for _, st, _, _ in rows)
    print(f'\n{n} Record pages shown · {nk} kept · {sum(st not in ("kept", "not started") for _, st, _, _ in rows)} under way'
          f' · {sum(st == "not started" for _, st, _, _ in rows)} not started')
    todo = sorted([r for r in rows if r[1] == 'not started' and r[2] is not None], key=lambda r: -r[2])
    if todo:
        print('worst first (most garbled hidden text):', ' '.join(r[0] for r in todo[:20]))
    extra = sorted(set(kept) - set(by), key=rtpack.sort_key)
    if extra: print('kept but shown by no citation now:', ' '.join(extra))


def cmd_prep(prefix, site, keys):
    recs = load_recs(site)
    for key in keys:
        d = work_dir(prefix, key)
        os.makedirs(d, exist_ok=True)
        pdf, src = page_source(prefix, site, key, recs)
        open(os.path.join(d, 'page.pdf'), 'wb').write(pdf)
        json.dump(src, open(os.path.join(d, 'source.json'), 'w'))
        grey = grey_source(prefix, key, recs)
        if grey: open(os.path.join(d, 'grey_src.png'), 'wb').write(grey)
        run('layout', os.path.join(d, 'page.pdf'), d)
        run('ocr', d)
        lay = json.load(open(os.path.join(d, 'lines.json')))
        strips = sorted(os.listdir(os.path.join(d, 'strips')))
        print(f'{key}: {len(lay["lines"])} lines in {len(lay.get("column_names") or [])} columns; look at {d}/layout.png, '
              f'then read the {len(strips)} strip pictures in {d}/strips/ and write {d}/mine.txt')


def cmd_grey(prefix, site, keys):
    """For pages prepared before the grey pictures were kept: fetch govinfo's grey picture and make the strips again."""
    recs = load_recs(site)
    for key in keys:
        d = work_dir(prefix, key)
        grey = grey_source(prefix, key, recs)
        if not grey: print(f'{key}: govinfo\'s picture is not a grey one'); continue
        open(os.path.join(d, 'grey_src.png'), 'wb').write(grey)
        run('strips', d)
        print(f'{key}: grey picture kept; strips made again')


def cmd_check(prefix, key):
    d = work_dir(prefix, key)
    if not os.path.exists(os.path.join(d, 'mine.txt')): sys.exit(f'{key}: no mine.txt yet')
    run('compare', d)
    print(f'look at every sheet in {d}/sheets/, write {d}/decisions.txt, then: decide {prefix} {key}')


def cmd_decide(prefix, key):
    d = work_dir(prefix, key)
    for f in ('flags.json', 'decisions.txt'):
        if not os.path.exists(os.path.join(d, f)): sys.exit(f'{key}: no {f} yet')
    run('decide', d)
    probs, _, _ = completeness(d)
    if probs: print('\n'.join(probs)); sys.exit(f'{key}: settle these first')
    print(f'{key}: every flag decided; next: build {prefix} <site> {key}')


def completeness(d):
    """Every flag decided; every way final.txt differs from the reader's first reading has a decision."""
    sys.path.insert(0, HERE)
    from retype import read_lines, tokens
    probs = []
    flags = json.load(open(os.path.join(d, 'flags.json')))['flags']
    dj = json.load(open(os.path.join(d, 'decisions.json')))
    decs = dj['decisions'] if isinstance(dj, dict) else dj
    decided = {(x['line'], x['word']) for x in decs}
    for f in flags:
        if (f['line'], f['n']) not in decided:
            probs.append(f"flag {f['line']} word {f['n']} ({f['mine']}) has no decision")
    for x in decs:
        if not x.get('final') and x.get('final') != '' or not x.get('basis'):
            probs.append(f"decision {x.get('n')} ({x['line']} word {x['word']}) lacks its final word or its basis")
    mine, final = read_lines(os.path.join(d, 'mine.txt')), read_lines(os.path.join(d, 'final.txt'))
    lines = {x['line'] for x in decs}
    for lid, t in final.items():
        if lid not in mine:
            probs.append(f'{lid}: in final.txt, not in mine.txt'); continue
        a, b = tokens(mine[lid]), tokens(t)
        if a == b:
            if mine[lid] != t and lid not in lines: probs.append(f'{lid}: style marks differ from mine.txt with no decision')
            continue
        on = {x['word'] for x in decs if x['line'] == lid}
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if op == 'equal': continue
            if not (on & set(range(i1, max(i2, i1 + 1))) or on & set(range(j1, max(j2, j1 + 1)))):
                probs.append(f'{lid}: "{" ".join(a[i1:i2])}" became "{" ".join(b[j1:j2])}" with no decision')
    missing = [lid for lid in mine if lid not in final]
    if missing: probs.append(f'final.txt lacks {missing}')
    return probs, decs, dj


def cmd_build(prefix, site, key, proof=False):
    d = work_dir(prefix, key)
    for f in ('lines.json', 'ocr.json', 'mine.txt', 'flags.json', 'decisions.json', 'final.txt'):
        if not os.path.exists(os.path.join(d, f)): sys.exit(f'{key}: no {f} yet')
    probs, _, _ = completeness(d)
    if probs:
        print('\n'.join(probs)); sys.exit(f'{key}: settle these first')
    run('build', d, os.path.join(d, 'retyped.pdf'), title_of(key))
    rep = json.load(open(os.path.join(d, 'build_report.json')))['text_check']
    if rep['lines_different'] or rep['words_on_no_line']:
        sys.exit(f'{key}: the new PDF\'s text is not final.txt ({rep["lines_different"]} lines differ): fix before going on')
    run('coverage', d, os.path.join(d, 'retyped.pdf'))
    if proof: run('proof', d, os.path.join(d, 'retyped.pdf'), os.path.join(d, 'proof.pdf'))
    cov = json.load(open(os.path.join(d, 'coverage.json')))
    print(f'{key}: built and its text checked; coverage: {cov["gaps"]} gap(s). Look at {d}/side.png'
          + (f' and every picture in {d}/coverage/ (settle each gap: a word left out goes back through decisions.txt)' if cov['gaps'] else '')
          + f', then: keep {prefix} <site> {key} "<what you looked at and found>"')


def cmd_keep(prefix, site, key, proofread):
    sys.path.insert(0, HERE)
    import retype
    d = work_dir(prefix, key)
    pdf = os.path.join(d, 'retyped.pdf')
    for f in ('retyped.pdf', 'plan.json', 'build_report.json', 'coverage.json', 'side.png', 'source.json'):
        if not os.path.exists(os.path.join(d, f)): sys.exit(f'{key}: no {f}: run build first')
    if os.path.getmtime(os.path.join(d, 'coverage.json')) < os.path.getmtime(pdf): sys.exit(f'{key}: the coverage check is older than the page')
    probs, decs, dj = completeness(d)
    if probs: print('\n'.join(probs)); sys.exit('settle these first')
    rep = json.load(open(os.path.join(d, 'build_report.json')))
    if rep['text_check']['lines_different']: sys.exit('the text check failed')
    plan = json.load(open(os.path.join(d, 'plan.json'), encoding='utf-8'))
    tmp = os.path.join(d, 'redrawn.pdf')
    retype.draw(plan, tmp)
    if sha(tmp) != sha(pdf): sys.exit(f'{key}: drawing the plan again does not give the same PDF')
    os.remove(tmp)
    if not proofread.strip(): sys.exit('say what you looked at (the side-by-side, each coverage gap) and what you found')
    cov = json.load(open(os.path.join(d, 'coverage.json')))
    kinds = {}
    for x in decs: kinds[x.get('kind', '?')] = kinds.get(x.get('kind', '?'), 0) + 1
    mine = open(os.path.join(d, 'mine.txt'), encoding='utf-8').read()
    final = open(os.path.join(d, 'final.txt'), encoding='utf-8').read()
    unsure = os.path.join(d, 'mine_unsure.json')
    blob = dict(plan=plan, mine=mine, decisions=dj, unsure=json.load(open(unsure)) if os.path.exists(unsure) else {})
    fl = json.load(open(os.path.join(d, 'flags.json')))
    import reportlab
    rec = dict(title=title_of(key), kept=datetime.date.today().isoformat(), source=json.load(open(os.path.join(d, 'source.json'))),
               readings=fl['stats'], close_looks=len(decs), decisions_by_kind=kinds,
               changed_from_first_reading=sum(1 for x in decs if x.get('final') != (x.get('mine') or '')),
               proofread=proofread.strip(), coverage=dict(lines_checked=cov['lines_checked'], gaps=cov['list']),
               build=dict(sizes=rep['sizes'], condensed=rep['condensed'], squeezed=rep['squeezed'],
                                                       overlaps=rep['overlaps']),
               sha256=sha(pdf), bytes=os.path.getsize(pdf),
               tools=dict(reportlab=reportlab.Version, fonts=font_sums()),
               final=final, blob=base64.b64encode(gzip.compress(json.dumps(blob, ensure_ascii=False).encode('utf-8'), 9, mtime=0)).decode())
    f = save_record(prefix, key, rec)
    if site and site != '-':
        os.makedirs(os.path.join(site, 'rtp'), exist_ok=True)
        shutil.copyfile(pdf, os.path.join(site, 'rtp', key + '.pdf'))
    print(f'{key}: kept in {os.path.relpath(f, W)}' + (f' and copied to {site}/rtp/{key}.pdf' if site and site != '-' else ''))


def font_sums():
    sys.path.insert(0, HERE)
    import retype
    out = {}
    for style, stem in retype.CHARTER.items():
        dd = retype.FONT_DIR if os.path.exists(os.path.join(retype.FONT_DIR, stem + '.pfb')) else '/usr/share/fonts/X11/Type1/'
        out[stem] = sha(os.path.join(dd, stem + '.pfb'))[:16]
    for style, f in retype.FALLBACK.items():                # the font for characters Charter cannot set (2026-12-15)
        path = next((os.path.join(d, f) for d in retype.FALLBACK_DIRS if os.path.exists(os.path.join(d, f))), None)
        if path: out[f] = sha(path)[:16]
    return out


def restore(prefix, out_dir, keys=None):
    """Draw every kept page (or those named) into out_dir/<key>.pdf and check each."""
    sys.path.insert(0, HERE)
    import retype
    os.makedirs(out_dir, exist_ok=True)
    done, other = 0, []
    for key, (f, rec) in load_store(prefix).items():
        if keys and key not in keys: continue
        b = unpack(rec)
        out = os.path.join(out_dir, key + '.pdf')
        retype.draw(b['plan'], out)
        if sha(out) != rec['sha256']:              # other fonts or reportlab: check the words instead
            chk = retype.check_text(out, b['plan']['check'], read_lines_text(rec['final']))
            if chk['lines_different'] or chk['words_on_no_line']:
                os.remove(out); sys.exit(f'{key}: drawn again, its text differs from what was kept: {chk["different"][:3]}')
            other.append(key)
        done += 1
    print(f'{done} kept pages drawn into {out_dir}' + (f'; {len(other)} with different bytes (fonts or reportlab differ), '
                                                      f'their text checked word for word: {" ".join(other)}' if other else ', each identical to the kept one'))
    return done


def cmd_repack(prefix, folder):
    recs = load_recs(folder)
    src = os.path.join(RID, f'{prefix}_retype', '_restored')
    if os.path.exists(src): shutil.rmtree(src)
    restore(prefix, src)
    show = os.path.join(RID, f'{prefix}_retype_show.txt')
    if os.path.exists(show):        # the owner's rule (2026-12-15): a retyped copy is shown only for a page that is hard to
        keep = {l.split()[0] for l in open(show) if l.strip() and not l.startswith('#')}   # read in govinfo's own scan
        hidden = sorted(f[:-4] for f in os.listdir(src) if f.endswith('.pdf') and f[:-4] not in keep)
        for k in hidden: os.remove(os.path.join(src, k + '.pdf'))
        print(f'{len(hidden)} kept pages not shown (readable in the original scan; still kept in the store):', ' '.join(hidden))
    if os.path.exists(os.path.join(folder, 'rtp')): shutil.rmtree(os.path.join(folder, 'rtp'))
    res = rtpack.pack_retyped(recs, src, folder)
    rtpack.write_data(recs, os.path.join(folder, 'data.json'))
    print(json.dumps(res))
    if res['bad']: sys.exit('stopped: packed pages differ from the kept ones')
    ix = os.path.join(folder, 'index.html')
    if os.path.exists(ix) and 'rtmode' not in open(ix, encoding='utf-8').read():
        print('WARNING: this index.html was built before retyped pages: it will not show them. Rebuild it from the current template.')
    print(f'publish (patch mode) {folder}/data.json and every file in {folder}/rtp/ under the same paths')


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) >= 3 and a[0] == 'list': cmd_list(a[1], a[2])
    elif len(a) >= 4 and a[0] == 'prep': cmd_prep(a[1], a[2], a[3:])
    elif len(a) == 3 and a[0] == 'check': cmd_check(a[1], a[2])
    elif len(a) >= 4 and a[0] == 'grey': cmd_grey(a[1], a[2], a[3:])
    elif len(a) == 3 and a[0] == 'decide': cmd_decide(a[1], a[2])
    elif len(a) in (4, 5) and a[0] == 'build': cmd_build(a[1], a[2], a[3], proof=a[4:] == ['proof'])
    elif len(a) == 5 and a[0] == 'keep': cmd_keep(a[1], a[2], a[3], a[4])
    elif len(a) == 3 and a[0] == 'restore': restore(a[1], os.path.join(a[2], 'rtp'))
    elif len(a) == 3 and a[0] == 'repack': cmd_repack(a[1], a[2])
    else: sys.exit(__doc__)
