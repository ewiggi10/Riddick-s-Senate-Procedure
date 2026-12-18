"""Legibility check, last step (LEGIBILITY.md): gather the ratings into riddick/<prefix>_legibility.json, and add the
Record pages rated C or D to riddick/<prefix>_retype_show.txt (the pages the chapter shows retyped; retype_chapter.py repack).

Usage, from $W/tool:  python3 legib_collect.py <prefix> <out> [review.json]
  <out>/manifest.json     from legib_pages.py: every page the chapter shows, its kind, and whether it is to be checked.
  <out>/results/*.jsonl   the ratings of the pages checked, one line a page: {"key", "rating" (A, B, B?, C or D), "why",
                          "where"}.
  review.json             the main session's own ratings after looking again: {key: {"rating": ..., "why": ...}}. They
                          replace a helper's. Settle every "B?" there.
Pages not checked are written as rated "default" (a grey or colour scan: legible by default, the owner's rule of
2026-12-15) or "text" (typeset text, not a scan). Writes nothing until every page to check is rated exactly once A, B, C
or D. Keys already in the show list stay in it.
"""
import datetime, glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rtpack

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RID = os.path.join(W, 'riddick')
SCALE = {'A': 'clear', 'B': 'readable: some broken or faint letters, every word can be made out',
         'C': 'hard: words take real effort or guessing', 'D': 'very hard',
         'default': "not checked: a grey or colour scan, legible by default (the owner's rule of 2026-12-15)",
         'text': 'not checked: typeset text, not a scan'}


def main(prefix, out, review=None):
    man = json.load(open(os.path.join(out, 'manifest.json')))
    got = {}
    for f in sorted(glob.glob(os.path.join(out, 'results', '*.jsonl'))):
        for ln in open(f, encoding='utf-8'):
            if ln.strip():
                r = json.loads(ln); got.setdefault(r['key'], []).append(r)
    rev = json.load(open(review, encoding='utf-8')) if review else {}
    problems, pages = [], {}
    for k, v in man.items():                            # the chapter's order
        if v is None: problems.append(f'{k}: not found in the site folder'); continue
        base = dict(kind=v['kind'], file=v['file'], index=v['index'])
        if not v.get('check'):
            if k in got or k in rev: problems.append(f'{k}: rated, but not one of the pages to check')
            pages[k] = dict(base, rating='default' if v['kind'] == 'tone' else 'text'); continue
        rs = got.get(k, [])
        if len(rs) != 1 and k not in rev: problems.append(f'{k}: rated {len(rs)} times'); continue
        r = dict(rs[0]) if rs else {}
        if k in rev: r.update(rev[k], reviewed=True)
        if r.get('rating') not in ('A', 'B', 'C', 'D'):
            problems.append(f'{k}: rating {r.get("rating")!r}: settle it in review.json'); continue
        pages[k] = dict(base, **{x: r[x] for x in ('rating', 'why', 'where', 'reviewed') if x in r})
    extra = sorted(set(got) - set(man))
    if extra: problems.append('rated but not one of the chapter\'s pages: ' + ' '.join(extra))
    if problems:
        print('\n'.join(problems)); sys.exit('nothing written')
    doc = dict(chapter=prefix, checked=datetime.date.today().isoformat(),
               how="the owner's rule of 2026-12-15: grey and colour scans are legible by default and not checked; each "
                   "black-and-white scan looked at whole and in close-ups (150 dpi, as the reader sees it) by LEGIBILITY.md; "
                   "pages rated B?, C or D, and samples of the rest, looked at again by the main session",
               scale=SCALE, retype='C and D only', pages=pages)
    json.dump(doc, open(os.path.join(RID, f'{prefix}_legibility.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    hard = [k for k, v in pages.items() if v['rating'] in ('C', 'D')]
    hard_rec = [k for k in hard if re.match(r'rec-\d+-', k)]
    sp = os.path.join(RID, f'{prefix}_retype_show.txt')
    old = [l.strip() for l in open(sp, encoding='utf-8')] if os.path.exists(sp) else []
    have = [l for l in old if l and not l.startswith('#')]
    head = [l for l in old if l.startswith('#')] or [
        "# Record pages of this chapter that get a retyped copy on the chapter page: those hard to read in govinfo's own",
        f'# scan (rated C or D in riddick/{prefix}_legibility.json), and any the owner asks for. One key per line.']
    keys = sorted(set(have) | set(hard_rec), key=rtpack.sort_key)
    open(sp, 'w', encoding='utf-8').write('\n'.join(head + keys) + '\n')
    n = {}
    for v in pages.values(): n[v['rating']] = n.get(v['rating'], 0) + 1
    print(f'{len(pages)} pages: ' + ', '.join(f'{n[g]} {g}' for g in SCALE if g in n)
          + f'; {sum("reviewed" in v for v in pages.values())} looked at again')
    print(f'show list: {len(keys)} keys ({len(set(hard_rec) - set(have))} added): ' + ' '.join(keys))
    other = [k for k in hard if k not in hard_rec]
    if other:
        print('HARD TO READ, not Record pages (retyping is built for Record pages only): look for a cleaner copy '
              "(Riddick's pages: the Serial Set's scan, README section 2), else tell the owner: " + ' '.join(other))


if __name__ == '__main__':
    if len(sys.argv) < 3: sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
