"""Legibility check, step 1 (LEGIBILITY.md): sort every page a chapter shows by the kind of picture govinfo gives, and
draw the ones to check as their reader sees them (150 dpi, grey) so they can be rated by eye; split those into batches.

The owner's rule (2026-12-15): a scan in shades of grey or colour (govinfo's 8-bit JPEG or JPX pictures: the Record, the
Journal, the Statutes at Large) is legible by default and is not checked. Only black-and-white scans (1-bit pictures, such
as Riddick's own pages) are checked. Pages with no picture are typeset text (rules, U.S. Code, Constitution): nothing to check.

Usage, from $W/tool:  python3 legib_pages.py <prefix> <site> <out> [pages per batch, default 20] [--all]
  <site>  a folder holding the chapter's data.json and the files it names: the build's pub/, or files read from the
          chapter artifact.
  <out>   a new folder. Writes <out>/manifest.json (every page: key, file, page index, kind 'tone', 'bw' or 'text', and
          its picture as pdfimages lists it), <out>/pages/<key>.png for the pages to check, and <out>/batchNN.txt.
          A Record page's key is rec-<volume>-<page>; any other page's is <folder>_<file name>_<page number in file>.
  --all   draw and batch the grey and colour scans too (the full check, as Adjournment had).
"""
import io, json, os, subprocess, sys, threading
from concurrent.futures import ThreadPoolExecutor

from pypdf import PdfReader, PdfWriter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import retype_chapter as rc
import rtpack


def picture(pdf_path):
    """The page's main picture as pdfimages lists it (images under 100 pixels a side, govinfo's placeholders, ignored)."""
    rows = [r.split() for r in subprocess.run(['pdfimages', '-list', pdf_path], capture_output=True,
                                              text=True).stdout.splitlines()[2:]]
    rows = [f for f in rows if len(f) > 8 and int(f[3]) >= 100 and int(f[4]) >= 100]
    if not rows: return None
    f = max(rows, key=lambda f: int(f[3]) * int(f[4]))
    return dict(width=int(f[3]), height=int(f[4]), color=f[5], bpc=int(f[7]), enc=f[8], images=len(rows))


def kind_of(pic):
    if pic is None: return 'text'
    return 'bw' if pic['bpc'] == 1 else 'tone'


def pages_shown(recs):
    """[(key, file, index)] for every page the chapter shows, once each, in the chapter's order."""
    seen, out = set(), []
    for c in recs:
        if c.get('type') != 'cite' or not c.get('file') or not c.get('cap'): continue
        rkeys = rtpack.page_keys(c)
        for i in range(len(c['cap'])):
            idx = c['pg'][i] if c.get('pg') else i
            k = rkeys[i] if i < len(rkeys) and rkeys[i] else None
            if not k:
                d, n = os.path.split(c['file'])                # not rec-…: a Record key is only rec-<volume>-<page>
                k = f'{d}_{os.path.splitext(n)[0]}_{idx + 1}'.replace('/', '_')
            if k in seen: continue
            seen.add(k); out.append((k, c['file'], idx))
    return out


def main(prefix, site, out, per=20, everything=False):
    todo = pages_shown(rc.load_recs(site))
    os.makedirs(os.path.join(out, 'pages'), exist_ok=True)
    for d in ('zoom', 'results'): os.makedirs(os.path.join(out, d), exist_ok=True)
    local = threading.local()                           # a PdfReader is not safe to share between threads

    def one(item):
        k, f, idx = item
        path = os.path.join(site, f)
        if not os.path.exists(path): return k, None
        cache = local.__dict__.setdefault('readers', {})
        r = cache.get(f) or cache.setdefault(f, PdfReader(path))
        w = PdfWriter(); w.add_page(r.pages[idx]); b = io.BytesIO(); w.write(b)
        tmp = os.path.join(out, 'pages', k + '.pdf'); open(tmp, 'wb').write(b.getvalue())
        pic = picture(tmp); kind = kind_of(pic)
        if kind == 'bw' or (everything and kind == 'tone'):
            subprocess.run(['pdftoppm', '-r', '150', '-gray', '-png', '-singlefile', tmp,
                            os.path.join(out, 'pages', k)], check=True)
        os.remove(tmp)
        return k, dict(file=f, index=idx, kind=kind, picture=pic)

    with ThreadPoolExecutor(4) as ex:
        man = dict(ex.map(one, todo))
    for k, v in man.items():
        if v: v['check'] = v['kind'] == 'bw' or (everything and v['kind'] == 'tone')
    json.dump(man, open(os.path.join(out, 'manifest.json'), 'w'), indent=0)
    check = [k for k, _, _ in todo if man[k] and man[k]['check']]
    for n in range(0, len(check), per):
        open(os.path.join(out, f'batch{n // per + 1:02d}.txt'), 'w').write('\n'.join(check[n:n + per]) + '\n')
    count = {}
    for v in man.values():
        if v: count[v['kind']] = count.get(v['kind'], 0) + 1
    print(f'{len(todo)} pages shown: {count.get("tone", 0)} grey or colour scans (legible by default{", drawn too" if everything else ""}), '
          f'{count.get("bw", 0)} black-and-white scans, {count.get("text", 0)} typeset text')
    print(f'to check: {len(check)}, in {-(-len(check) // per)} batches of up to {per}: ' + ' '.join(check[:40])
          + (' …' if len(check) > 40 else ''))
    missing = [k for k, v in man.items() if not v]
    if missing: print('NOT FOUND in the site folder:', ' '.join(missing))


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != '--all']
    if len(args) < 3: sys.exit(__doc__)
    main(args[0], args[1], args[2], int(args[3]) if len(args) > 3 else 20, '--all' in sys.argv)
