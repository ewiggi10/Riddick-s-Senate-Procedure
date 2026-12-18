"""Retyped pages inside a chapter page: which Record page each shown page is, and packing the retyped copies.

A citation shows one or more scanned pages (its captions, in order: "Record page 1642"). A Record page that has been
retyped (retype.py, retype_chapter.py) is kept as <rtp folder>/rec-<volume>-<page>.pdf. pack.py (and
retype_chapter.py repack, for a chapter already published) puts every retyped page that the chapter shows into a few
shared files, rtp/rt-NN.pdf, and gives each citation that shows one an "rt" list beside its captions: for each page it
shows, [pack, page index] of the retyped copy, or null where that page is not retyped (yet). The chapter page shows the
retyped copy where there is one, with a button to show the scan instead; Save PDF saves the pages as shown.
"""
import json, os, re
from pypdf import PdfReader, PdfWriter

RT_MAX_PAGES = 16       # about 0.45 MB a pack: the fonts (about 70 KB) once, then about 23 KB a page


def vol_of(c):
    m = re.search(r'vol\. (\d+)', c.get('sub', ''))
    return int(m.group(1)) if m else None


def page_keys(c):
    """For each page a citation shows (its captions, in order): the Record page's key, 'rec-<volume>-<page>', or None
    for a page that is not a Record page (Journal, rules, Riddick's own pages)."""
    caps = c.get('cap') or []
    if not (c.get('file') or '').startswith('rec/'):
        return [None] * len(caps)
    v = vol_of(c)
    out = []
    for cap in caps:
        nums = re.findall(r'\bpage ([A-Z]?\d+)\b', cap)
        out.append(f'rec-{v}-{nums[0]}' if v and len(nums) == 1 else None)
    return out


def sort_key(k):
    _, v, p = k.split('-', 2)
    return (int(v), re.sub(r'\d', '', p), int(re.sub(r'\D', '', p)))


def shown_keys(recs):
    """Every Record page key the chapter's citations show, in volume and page order."""
    return sorted({k for r in recs if r.get('type') == 'cite' for k in page_keys(r) if k}, key=sort_key)


def available(rtp_dir):
    return {f[:-4] for f in os.listdir(rtp_dir) if f.endswith('.pdf')} if os.path.isdir(rtp_dir) else set()


def count_packs(recs, rtp_dir, max_pages=RT_MAX_PAGES):
    """How many rt-NN.pdf files packing will make (pack.py keeps room for them under the file limit)."""
    n = len(set(shown_keys(recs)) & available(rtp_dir))
    return -(-n // max_pages)


def pack_retyped(recs, rtp_dir, out_dir, max_pages=RT_MAX_PAGES):
    """Pack the retyped pages that the citations show into out_dir/rtp/rt-NN.pdf (fonts stored once a pack), set
    each citation's "rt" (dropping any old one), and check every packed page's text against its own retyped file."""
    have = available(rtp_dir)
    used = [k for k in shown_keys(recs) if k in have]
    packs = [used[i:i + max_pages] for i in range(0, len(used), max_pages)]
    where = {}
    for n, ks in enumerate(packs, 1):
        name = f'rtp/rt-{n:02d}.pdf'
        w = PdfWriter()
        for k in ks:
            src = PdfReader(os.path.join(rtp_dir, k + '.pdf'))
            assert len(src.pages) == 1, k
            w.add_page(src.pages[0])
        w.compress_identical_objects(remove_duplicates=True, remove_unreferenced=True)
        os.makedirs(os.path.join(out_dir, 'rtp'), exist_ok=True)
        with open(os.path.join(out_dir, name), 'wb') as fh:
            w.write(fh)
        for i, k in enumerate(ks):
            where[k] = [name, i]
    for c in recs:
        if c.get('type') != 'cite':
            continue
        c.pop('rt', None)
        rt = [where.get(k) if k else None for k in page_keys(c)]
        if any(rt):
            c['rt'] = rt
    bad = []
    for n, ks in enumerate(packs, 1):
        r = PdfReader(os.path.join(out_dir, f'rtp/rt-{n:02d}.pdf'))
        if len(r.pages) != len(ks):
            bad.append(f'rt-{n:02d}: {len(r.pages)} pages for {len(ks)}')
            continue
        for i, k in enumerate(ks):
            a = PdfReader(os.path.join(rtp_dir, k + '.pdf')).pages[0].extract_text() or ''
            if not a.strip() or (r.pages[i].extract_text() or '') != a:
                bad.append(f'rt-{n:02d} page {i}: {k}')
    return dict(pages=len(used), packs=len(packs), cites=sum(1 for c in recs if c.get('rt')),
                not_shown=sorted(have - set(used), key=sort_key), bad=bad)


def write_data(recs, path):
    """data.json as pack.py writes it: a list, one record per line."""
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write('[\n' + ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in recs) + '\n]\n')
