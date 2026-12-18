"""rt_review.py <prefix> <key> [<key> ...]: what the main session needs to look over a page a helper checked.

Prints the build's text check and coverage, the decisions by kind, every decision line that is not plain `seen`
(with notes), any unsure word the decisions do not name, and proof_note.txt; then says whether `keep` may run.
"""
import json, os, re, sys

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def review(prefix, key):
    d = os.path.join(W, 'riddick', f'{prefix}_retype', key)
    need = ['mine.txt', 'flags.json', 'decisions.txt', 'decisions.json', 'final.txt', 'build_report.json', 'coverage.json',
            'side.png', 'retyped.pdf', 'proof_note.txt']
    miss = [f for f in need if not os.path.exists(os.path.join(d, f))]
    print(f'== {key}')
    if miss: print('  MISSING:', miss); return False
    ok = True
    rep = json.load(open(os.path.join(d, 'build_report.json')))['text_check']
    cov = json.load(open(os.path.join(d, 'coverage.json')))
    print(f"  text check: {rep['lines_different']} lines differ, {rep.get('words_on_no_line', 0)} words on no line; coverage gaps: {cov['gaps']}")
    if rep['lines_different'] or rep.get('words_on_no_line') or cov['gaps']: ok = False
    if os.path.getmtime(os.path.join(d, 'coverage.json')) < os.path.getmtime(os.path.join(d, 'retyped.pdf')): print('  coverage older than PDF'); ok = False
    if os.path.getmtime(os.path.join(d, 'mine.txt')) > os.path.getmtime(os.path.join(d, 'flags.json')): print('  mine.txt changed after check!'); ok = False
    fl = json.load(open(os.path.join(d, 'flags.json')))
    dj = json.load(open(os.path.join(d, 'decisions.json')))
    decs = dj['decisions'] if isinstance(dj, dict) else dj
    kinds = {}
    for x in decs: kinds[x.get('kind', '?')] = kinds.get(x.get('kind', '?'), 0) + 1
    print(f"  flags {len(fl['flags'])}; decisions {kinds}; stats {fl['stats']}")
    for l in open(os.path.join(d, 'decisions.txt'), encoding='utf-8'):
        l = l.rstrip('\n')
        if not l.strip() or l.startswith('#') or l.strip() == 'rest seen': continue
        if re.match(r'^\d+(-\d+)? seen\b', l) and not re.search(r'misprint|print error|kept as printed|printed so|=', l): continue
        print('  |', l[:400])
    un = os.path.join(d, 'mine_unsure.json')
    if os.path.exists(un):
        u = json.load(open(un))
        flagged = {(f['line'], f['mine']) for f in fl['flags']}
        lost = [(lid, w) for lid, ws in u.items() for w in ws if (lid, w) not in flagged]
        if lost: print('  unsure words with no flag (all three readings agreed):', lost)
    print('  proof note:', open(os.path.join(d, 'proof_note.txt'), encoding='utf-8').read().strip().replace('\n', ' '))
    print('  ->', 'ready to keep' if ok else 'NOT ready')
    return ok


if __name__ == '__main__':
    for k in sys.argv[2:]: review(sys.argv[1], k)
