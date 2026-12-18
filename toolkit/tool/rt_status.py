"""rt_status.py <prefix> <chapter version>: after a batch of retyped pages is published, bring the toolkit's notes up to date.

Retired 2026-12-15: the README lines it rewrote are gone (the plan to retype every Record page was dropped; see
LEGIBILITY.md). Update README.md by hand and MANIFEST.txt with manifest.py.

- README.md: the "Done so far" sentence (top of the file) and the "Next <Chapter> pages" line (end of section 6);
- MANIFEST.txt: every file's sha256 and size again, new files added (index.html and the list itself left out).
Pages are read from riddick/<prefix>_retype_NN.json and ordered by riddick/<prefix>_retype_order.txt.
"""
import glob, hashlib, json, os, re, sys

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAMES = {'adj': 'Adjournment', 'abh': 'Amendments Between Houses', 'amd': 'Amendments', 'uca': 'Unanimous Consent'}


def kept_keys(prefix):
    keys = set()
    for f in sorted(glob.glob(os.path.join(W, 'riddick', f'{prefix}_retype_[0-9]*.json'))):
        keys |= set(json.load(open(f, encoding='utf-8'))['pages'])
    return keys


def main(prefix, version):
    name = NAMES.get(prefix, prefix)
    order = [l.split('\t')[0] for l in open(os.path.join(W, 'riddick', f'{prefix}_retype_order.txt'), encoding='utf-8')
             if l.strip() and not l.startswith('#')]
    kept = kept_keys(prefix)
    n = len(kept & set(order))
    run = 0
    while run < len(order) and order[run] in kept: run += 1
    extra = [k for k in order[run:] if k in kept]
    done = (f'{name} {n} of {len(order)}: the first {run} pages of `riddick/{prefix}_retype_order.txt` (through {order[run - 1]})'
            if run else f'{name} {n} of {len(order)}')
    if extra: done += ', and ' + ', '.join(extra)
    done += f'; published, {name} version {version}'
    nxt = [k for k in order if k not in kept][:6]
    p = os.path.join(W, 'README.md')
    s = open(p, encoding='utf-8').read()
    s, k1 = re.subn(r'Done so far: .*?(?=\. The order, oldest first)', 'Done so far: ' + done, s, count=1, flags=re.S)
    s, k2 = re.subn(rf'- Next {name} pages: [^\n]*?then on down', f'- Next {name} pages: ' + ', '.join(nxt) + ', then on down', s, count=1)
    if not (k1 and k2): sys.exit(f'README: sentence found {k1}, next-pages line found {k2}: edit by hand')
    open(p, 'w', encoding='utf-8').write(s)
    m = os.path.join(W, 'MANIFEST.txt')
    head = open(m, encoding='utf-8').readline()
    paths = []
    for root, dirs, files in os.walk(W):
        dirs[:] = [d for d in dirs if not d.startswith('.') and d != '__pycache__' and not (root == os.path.join(W, 'riddick') and d.endswith('_retype'))]
        for f in files:
            rel = os.path.relpath(os.path.join(root, f), W)
            if rel in ('index.html', 'MANIFEST.txt') or f.endswith('.pyc'): continue
            paths.append(rel)
    old = {l.split()[-1] for l in open(m, encoding='utf-8') if not l.startswith('#')}
    paths = sorted(p for p in paths if p in old or re.match(r'(HELPERS\.md|tool/rt_\w+\.py|riddick/\w+_retype_\d+\.json)$', p))
    lines = [head.rstrip('\n')]
    for rel in paths:
        b = open(os.path.join(W, rel), 'rb').read()
        lines.append(f'{hashlib.sha256(b).hexdigest()}  {len(b):9d}  {rel}')
    open(m, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    new = sorted(set(paths) - old); gone = sorted(old - set(paths))
    print(f'README: {done}; next {nxt}')
    print(f'MANIFEST: {len(paths)} files; new {new}; no longer listed {gone}')


if __name__ == '__main__':
    main(*sys.argv[1:3])
