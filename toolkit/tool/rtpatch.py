#!/usr/bin/env python3
"""Give a chapter page published before retyped pages existed (2026-12-15) the retyped-page code, without rebuilding it.

The four chapters published before then were built from the template as it was (Unanimous Consent, Adjournment,
Amendments, Amendments Between Houses). Rebuilding one needs its whole build folder; patching its index.html does not.
rtpatch.json holds the 17 changes that turned that template into the current one (made by `make` from the two
templates): each is the old lines, the new lines and two lines of context on either side. `apply` makes each change
only where its old lines, with the least context that makes them unique, occur exactly once in the page; if any
change cannot be placed, it writes nothing and says which. Adjournment was patched this way on 2026-12-15 (all 17
placed; the page then differed from the current template only by the build's own substitutions, as before).

Usage (from $W/tool):
  rtpatch.py apply <index.html> [<out.html>]     patch a chapter page read from its artifact (in place unless <out>)
  rtpatch.py check <index.html>                  say which changes would be placed, already there, or not placeable
  rtpatch.py make  <old template> <new template> write rtpatch.json from two templates
Then run `retype_chapter.py repack <prefix> <folder>` and publish index.html, data.json and rtp/* in patch mode.
Test first (pwtest_rt.js on a copy with lib/, the rec file of a retyped citation and rtp/).
"""
import difflib, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
HUNKS = os.path.join(HERE, 'rtpatch.json')
CTX = 2


def make(old_path, new_path):
    a = open(old_path, encoding='utf-8').read().split('\n')
    b = open(new_path, encoding='utf-8').read().split('\n')
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == 'equal':
            continue
        out.append(dict(before=a[max(0, i1 - CTX):i1], old=a[i1:i2], new=b[j1:j2], after=a[i2:i2 + CTX],
                        new_before=b[max(0, j1 - CTX):j1], new_after=b[j2:j2 + CTX]))
    json.dump(dict(made_from=[os.path.basename(old_path), os.path.basename(new_path)], hunks=out),
              open(HUNKS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'{len(out)} changes written to {HUNKS}')


def contexts(h):
    nb, na = len(h['before']), len(h['after'])
    seq = [(0, 0)] if h['old'] else []
    seq += [(1, 0), (0, 1), (1, 1), (2, 1), (1, 2), (2, 2)]
    return [(k, m) for k, m in seq if k <= nb and m <= na and (k + m > 0 or h['old'])]


def place(text, h):
    """('place', old, new) | ('done', None, None) | ('none', None, None). 'done' (the new lines already there, with
    the new template's lines around them) is tested first: an old line can be part of its new line (a line that only
    gains an ending), and an insertion's context is still there after it is made."""
    nb = len(h['before'])
    if text.count('\n'.join(h['new_before'] + h['new'] + h['new_after'])) == 1:
        return 'done', None, None
    for k, m in contexts(h):
        pre, post = h['before'][nb - k:], h['after'][:m]
        old = '\n'.join(pre + h['old'] + post)
        new = '\n'.join(pre + h['new'] + post)
        if text.count(old) == 1 and text.count(new) == 0:
            return 'place', old, new
    return 'none', None, None


def run(page, out=None, write=True):
    text = open(page, encoding='utf-8').read()
    hunks = json.load(open(HUNKS, encoding='utf-8'))['hunks']
    report, todo = [], []
    for n, h in enumerate(hunks, 1):
        what, old, new = place(text, h)
        first = (h['old'] or h['new'])[0].strip()[:70]
        report.append((n, what, first))
        if what == 'place':
            todo.append((old, new))
    bad = [r for r in report if r[1] == 'none']
    for n, what, first in report:
        print(f'{n:2d} {dict(place="placed", done="already there", none="CANNOT PLACE")[what]:14s} {first}')
    if bad:
        print(f'{len(bad)} change(s) cannot be placed: nothing written. Look at the page around them and patch by hand.')
        return False
    if not write:
        return True
    for old, new in todo:              # each old block occurs exactly once, and the blocks do not overlap
        assert text.count(old) == 1
        text = text.replace(old, new)
    open(out or page, 'w', encoding='utf-8').write(text)
    print(f'{len(todo)} placed, {len(report) - len(todo)} already there: wrote {out or page}')
    return True


if __name__ == '__main__':
    if len(sys.argv) >= 4 and sys.argv[1] == 'make':
        make(sys.argv[2], sys.argv[3])
    elif len(sys.argv) in (3, 4) and sys.argv[1] == 'apply':
        sys.exit(0 if run(sys.argv[2], sys.argv[3] if len(sys.argv) == 4 else None) else 1)
    elif len(sys.argv) == 3 and sys.argv[1] == 'check':
        sys.exit(0 if run(sys.argv[2], write=False) else 1)
    else:
        print(__doc__)
        sys.exit(2)
