#!/usr/bin/env python3
"""Pack the chapter's cut PDFs into fewer shared files.

An artifact version may hold at most 512 files, and a chapter can have more cut
PDFs than that (Unanimous Consent Agreements had 621). Record pages are packed one
file per day (or, when a chapter cites more days than the limit allows, a few
consecutive days per file), and Journal, rules, Budget Act and Riddick's cross-reference pages
into a few small files; other law pages (Constitution, U.S. Code, Statutes) keep
their own files. Each citation keeps
its own page list ("pg", 0-based, in the citation's order) into its shared file,
so the viewer shows, and Save PDF saves, only the cited pages.

An artifact version may also hold at most 256 MiB in all (Amendments' packs came to 262 MiB),
so the packs in rec/, rid/ and jrn/ are slimmed without changing any page (packslim.py:
each page's text-layer pieces joined into one, tighter compression); every page is checked
unchanged. The report ends with the total in MiB and says TOO BIG if it is over the limit.

Retyped Record pages (retype_chapter.py; README section 6), kept in <site>/rtp/<key>.pdf, are packed into
rtp/rt-NN.pdf, and each citation showing one gets an "rt" list beside its captions (rtpack.py).

Usage:  pack.py <site folder>
Input:  the site folder as build_chapter.py leaves it (index.html, data.json, lib/ with
        pdf.min.js, pdf.worker.min.js and pdf-lib.min.js, cut PDFs)
Output: <site>/pub/ (exactly what gets published)
"""
import collections, json, logging, os, re, shutil, sys
from pypdf import PdfReader, PdfWriter
import packslim                       # lossless size reduction (needs pikepdf)
import rtpack                         # retyped Record pages

logging.getLogger('pypdf').setLevel(logging.ERROR)
SITE = sys.argv[1].rstrip('/')
OUT = os.path.join(SITE, 'pub')
RTP = os.path.join(SITE, 'rtp')       # retyped pages, one file each (retype_chapter.py keep or restore)
JRN_MAX_PAGES = 6     # about 0.75 MB a Journal pack
RID_MAX_PAGES = 16    # about 0.8 MB a Riddick's pack

recs = json.load(open(os.path.join(SITE, 'data.json'), encoding='utf-8'))
cites = [r for r in recs if r.get('type') == 'cite' and r.get('file')]
files = sorted({c['file'] for c in cites})
by_file = collections.defaultdict(list)
for c in cites:
    by_file[c['file']].append(c)

readers = {f: PdfReader(os.path.join(SITE, f)) for f in files}


def expand(spec):
    out = []
    for seg in spec.split('_'):
        if '-' in seg:
            a, b = map(int, seg.split('-'))
            assert b >= a, spec
            out += range(a, b + 1)
        else:
            out.append(int(seg))
    return out


def vol_of(f):
    vols = set()
    for c in by_file[f]:
        m = re.search(r'vol\. (\d+)', c.get('sub', ''))
        assert m, (f, c['id'])
        vols.add(int(m.group(1)))
    assert len(vols) == 1, (f, vols)
    return vols.pop()


def keys_of(f):
    d, name = f.split('/')
    stem = name[:-4]
    if d == 'rec':
        _, spec = stem.split('_p', 1)
        v = vol_of(f)
        return [('rec', v, p) for p in expand(spec)]
    if d == 'jrn':
        sess, spec = stem.split('_p', 1)
        cong, s = map(int, sess.split('-'))
        return [('jrn', cong, s, p) for p in expand(spec)]
    if d == 'rid':
        return [('rid', p) for p in expand(stem[1:])]
    if d == 'law':
        return [('law', stem, i) for i in range(len(readers[f].pages))]
    raise ValueError(f)


KEYS = {}
problems = []
for f in files:
    ks = KEYS[f] = keys_of(f)
    n = len(readers[f].pages)
    if len(ks) != n:
        problems.append(f'{f}: name gives {len(ks)} pages, file has {n}')
    for c in by_file[f]:
        if len(c['cap']) != n:
            problems.append(f'{f}: cite {c["id"]} has {len(c["cap"])} captions for {n} pages')
        if f.startswith(('rec/', 'jrn/', 'rid/')):
            for cap, k in zip(c['cap'], ks):
                nums = [int(x) for x in re.findall(r'\d+', cap)]
                if nums and k[-1] not in nums:
                    problems.append(f'{f}: caption {cap!r} does not match page {k[-1]}')
if problems:
    print('\n'.join(problems))
    sys.exit('stopped: file names, page counts and captions disagree')

# ---------- groups ----------
groups = collections.OrderedDict()   # pack path -> list of member files

def roman(r):
    v = dict(I=1, V=5, X=10, L=50, C=100)
    return sum(-v[a] if v[a] < v.get(b, 0) else v[a] for a, b in zip(r, r[1:] + ' '))


rules = sorted([f for f in files if f.startswith('law/rule-')], key=lambda f: roman(f[len('law/rule-'):-4]))
cba = [f for f in files if f.startswith('law/cba-')]
if rules: groups['law/rules.pdf'] = rules
if cba: groups['law/budget-act.pdf'] = cba
for f in files:          # Constitution, U.S. Code and Statutes at Large pages keep their own files
    if f.startswith('law/') and f not in rules and f not in cba:
        groups[f] = [f]


def chunk(members, max_pages):
    """Consecutive files, in order, into packs of at most max_pages distinct pages."""
    packs, cur, cur_keys = [], [], set()
    for f in members:
        new = cur_keys | set(KEYS[f])
        if cur and len(new) > max_pages and len(new) > len(cur_keys):   # a file inside the pack never starts a new one
            packs.append(cur)
            cur, new = [], set(KEYS[f])
        cur.append(f)
        cur_keys = new
    if cur:
        packs.append(cur)
    return packs


jrn = sorted([f for f in files if f.startswith('jrn/')], key=lambda f: min(KEYS[f]))
for pk in chunk(jrn, JRN_MAX_PAGES):
    a, b = min(k for f in pk for k in KEYS[f]), max(k for f in pk for k in KEYS[f])
    name = f'jrn/{a[1]}-{a[2]}_{b[1]}-{b[2]}.pdf'
    if name in groups:   # two packs from one session (Appropriations): name them by their first and last pages too
        name = f'jrn/{a[1]}-{a[2]}-p{a[3]}_{b[1]}-{b[2]}-p{b[3]}.pdf'
    assert name not in groups, name
    groups[name] = pk

rid = sorted([f for f in files if f.startswith('rid/')], key=lambda f: (min(KEYS[f]), max(KEYS[f])))
for pk in chunk(rid, RID_MAX_PAGES):
    ps = sorted(k[1] for f in pk for k in KEYS[f])
    groups[f'rid/p{ps[0]}-{ps[-1]}.pdf'] = pk

# Record pages: one file per day, as long as the whole chapter stays under the 512-file limit. A chapter with more
# cited days than that (Amendments: about 1000) packs consecutive days together: the smallest number of pages per
# pack that fits, never splitting a day. A pack of several days is named rec/<first day>_<last day>.pdf.
FILE_LIMIT = 500                     # leave a little room under 512
FIG_DIR = os.path.join(SITE, 'fig')
figs = sorted(os.listdir(FIG_DIR)) if os.path.isdir(FIG_DIR) else []
RT_PACKS = rtpack.count_packs(recs, RTP)
fixed = 2 + 3 + len(figs) + RT_PACKS  # index.html, data.json, lib/*.js, fig/*, rtp/rt-NN.pdf
days = collections.OrderedDict()
for f in sorted([f for f in files if f.startswith('rec/')], key=lambda f: (f[4:14], min(KEYS[f]))):
    days.setdefault(f[4:14], []).append(f)


def day_packs(max_pages):
    packs, cur, cur_keys = [], [], set()
    for day, members in days.items():
        ks = {k for f in members for k in KEYS[f]}
        if cur and len(cur_keys | ks) > max_pages:
            packs.append(cur); cur, cur_keys = [], set()
        cur.append(day); cur_keys |= ks
    if cur: packs.append(cur)
    return packs


room = FILE_LIMIT - fixed - len(groups)
if len(days) <= room:
    rec_packs = [[d] for d in days]
    REC_MAX_PAGES = None
else:
    REC_MAX_PAGES = next(n for n in range(2, 1000) if len(day_packs(n)) <= room)
    rec_packs = day_packs(REC_MAX_PAGES)
    print(f'{len(days)} days of Record pages: packed into {len(rec_packs)} files of at most {REC_MAX_PAGES} pages (a longer day keeps its own file)')
rec_groups = collections.OrderedDict()
for ds in rec_packs:
    name = f'rec/{ds[0]}.pdf' if len(ds) == 1 else f'rec/{ds[0]}_{ds[-1]}.pdf'
    rec_groups[name] = [f for d in ds for f in days[d]]
groups = collections.OrderedDict(list(rec_groups.items()) + list(groups.items()))

grouped = [f for m in groups.values() for f in m]
assert sorted(grouped) == files and len(grouped) == len(set(grouped)), 'every file in exactly one pack'

# ---------- build ----------
if os.path.exists(OUT):
    shutil.rmtree(OUT)
os.makedirs(OUT)
pack_of, order_of = {}, {}
for pack, members in groups.items():
    os.makedirs(os.path.dirname(os.path.join(OUT, pack)), exist_ok=True)
    if len(members) == 1:
        order = list(KEYS[members[0]])                  # keep the file's own order
        shutil.copyfile(os.path.join(SITE, members[0]), os.path.join(OUT, pack))
    else:
        src = {}
        for f in members:
            for i, k in enumerate(KEYS[f]):
                src.setdefault(k, (f, i))
        if pack.startswith('law/'):
            order = [k for f in members for k in KEYS[f]]
        else:
            order = sorted(src)
        w = PdfWriter()
        for k in order:
            f, i = src[k]
            w.add_page(readers[f].pages[i])
        with open(os.path.join(OUT, pack), 'wb') as fh:
            w.write(fh)
    order_of[pack] = order
    for f in members:
        pack_of[f] = pack

# ---------- slim the packs without changing any page (each page checked; see packslim.py) ----------
packslim.slim_tree(OUT)

# ---------- rewrite citations ----------
orig_of = {}
for c in cites:
    f = c['file']
    pack = pack_of[f]
    idx = {k: i for i, k in enumerate(order_of[pack])}
    pg = [idx[k] for k in KEYS[f]]
    orig_of[c['id']] = f
    c['file'] = pack
    if pg != list(range(len(order_of[pack]))):
        c['pg'] = pg
    else:
        c.pop('pg', None)

# ---------- a pack over 30 MiB (stored files take at most 32 MiB each) is cut into parts, pages unchanged ----------
# Appropriations: Riddick's "Nov. 9, 1979, Record, pp. 31891-992" is 100 pages, 37 MiB. Its citations then list each
# shown page as [part file, page] ("fp"); the page shows and saves them in order as one.
PART_LIMIT = 30 * 2**20
split_of = {}
for pack in list(groups):
    full = os.path.join(OUT, pack)
    if os.path.getsize(full) <= PART_LIMIT: continue
    rd = PdfReader(full); n = len(rd.pages)
    k = -(-os.path.getsize(full) // PART_LIMIT)
    while True:
        bounds = [round(n * j / k) for j in range(k + 1)]
        parts = []
        for j in range(k):
            name = pack[:-4] + f'-part{j + 1}.pdf'
            w = PdfWriter()
            for i in range(bounds[j], bounds[j + 1]): w.add_page(rd.pages[i])
            with open(os.path.join(OUT, name), 'wb') as fh: w.write(fh)
            parts.append(name)
        if all(os.path.getsize(os.path.join(OUT, q)) <= 32 * 2**20 for q in parts): break
        for q in parts: os.remove(os.path.join(OUT, q))
        k += 1
    os.remove(full)
    split_of[pack] = [(parts[j], i - bounds[j]) for j in range(k) for i in range(bounds[j], bounds[j + 1])]
    print(f'{pack}: {n} pages, cut into {k} files of at most {max(os.path.getsize(os.path.join(OUT, q)) for q in parts) / 2**20:.1f} MiB')
for c in cites:
    if c['file'] in split_of:
        whole = split_of[c['file']]
        c['fp'] = [list(whole[i]) for i in (c.get('pg') or range(len(whole)))]
        c['file'] = c['fp'][0][0]
        c.pop('pg', None)

# ---------- retyped Record pages: packed, and each citation that shows one gets its "rt" list ----------
rt = rtpack.pack_retyped(recs, RTP, OUT)
assert rt['packs'] == RT_PACKS, rt
print(f"retyped pages: {rt['pages']} in {rt['packs']} file(s) under rtp/, shown by {rt['cites']} citations · "
      f"packed pages that differ from their own file: {len(rt['bad'])}"
      + (f" · kept but shown by no citation: {' '.join(rt['not_shown'])}" if rt['not_shown'] else ''))
if rt['bad']:
    sys.exit('stopped: ' + '; '.join(rt['bad']))
rtpack.write_data(recs, os.path.join(OUT, 'data.json'))
shutil.copyfile(os.path.join(SITE, 'index.html'), os.path.join(OUT, 'index.html'))
os.makedirs(os.path.join(OUT, 'lib'))
for n in ('pdf.min.js', 'pdf.worker.min.js', 'pdf-lib.min.js'):
    shutil.copyfile(os.path.join(SITE, 'lib', n), os.path.join(OUT, 'lib', n))
if figs:                             # charts printed in the chapter (Amendments)
    os.makedirs(os.path.join(OUT, 'fig'))
    for n in figs:
        shutil.copyfile(os.path.join(FIG_DIR, n), os.path.join(OUT, 'fig', n))

# ---------- check every citation's pages against its original cut ----------
packed = {p: PdfReader(os.path.join(OUT, p)) for p in groups if p not in split_of}
bad = 0
seen = set()
for c in cites:
    f = orig_of[c['id']]
    if f in seen:
        continue
    seen.add(f)
    if c.get('fp'):
        where = [(PdfReader(os.path.join(OUT, q)) if q not in packed else packed[q], i) for q, i in c['fp']]
        packed.update({q: r for (q, _), (r, _) in zip(c['fp'], where)})
    else:
        pg = c.get('pg') or list(range(len(packed[c['file']].pages)))
        where = [(packed[c['file']], i) for i in pg]
    if len(where) != len(readers[f].pages):
        bad += 1; print('page count differs', c['id'], f); continue
    for j, (rdr, i) in enumerate(where):
        a = readers[f].pages[j].extract_text() or ''
        b = rdr.pages[i].extract_text() or ''
        if a != b:
            bad += 1; print('text differs', c['id'], f, 'page', j); break
print('originals checked', len(seen), 'of', len(files), '· mismatches', bad)

entries = sorted(os.path.relpath(os.path.join(dp, n), OUT) for dp, _, ns in os.walk(OUT) for n in ns)
sizes = {e: os.path.getsize(os.path.join(OUT, e)) for e in entries}
kinds = collections.Counter(e.split('/')[0] if '/' in e else 'top' for e in entries)
print('files to publish', len(entries), dict(kinds))
print('total MB %.1f' % (sum(sizes.values()) / 1e6))
LIMIT = 256 * 2**20                  # the most one artifact version may hold
print('total MiB %.1f of the %d MiB one artifact version may hold' % (sum(sizes.values()) / 2**20, LIMIT // 2**20))
if sum(sizes.values()) > LIMIT:
    print('TOO BIG to publish: over by %.1f MiB' % ((sum(sizes.values()) - LIMIT) / 2**20))
big = sorted(sizes.items(), key=lambda kv: -kv[1])[:5]
print('largest', [(k, round(v / 1e6, 2)) for k, v in big])
for d in ('jrn', 'law', 'rid'):
    print(d, [(p, len(order_of[p]), round(sizes[p] / 1e6, 2)) for p in groups if p.startswith(d + '/') and p in sizes])
print('citations with a page list', sum('pg' in c for c in cites), 'of', len(cites))
json.dump({p: m for p, m in groups.items()}, open(os.path.join(SITE, 'pack_groups.json'), 'w'), indent=0)
print('kept a list of what went into each pack in', os.path.join(SITE, 'pack_groups.json'))
