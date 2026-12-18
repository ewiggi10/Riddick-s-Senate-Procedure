"""manifest.py [new path …]: bring MANIFEST.txt up to date: every file it lists, plus the new paths given (relative to
$W), each with its sha256 and size again. Files no longer there are dropped and named. Run from anywhere.
"""
import hashlib, os, sys

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
m = os.path.join(W, 'MANIFEST.txt')
lines = open(m, encoding='utf-8').read().splitlines()
head = lines[0] if lines and lines[0].startswith('#') else '# sha256  bytes  path'
old = [l.split()[-1] for l in lines if l.strip() and not l.startswith('#')]
new = [p for p in sys.argv[1:] if p not in old]
for p in new:
    if not os.path.isfile(os.path.join(W, p)): sys.exit(f'no such file: {p}')
paths = sorted(set(old) | set(new))
gone = [p for p in paths if not os.path.isfile(os.path.join(W, p))]
out = [head]
for rel in paths:
    if rel in gone: continue
    b = open(os.path.join(W, rel), 'rb').read()
    out.append(f'{hashlib.sha256(b).hexdigest()}  {len(b):9d}  {rel}')
open(m, 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print(f'MANIFEST.txt: {len(out) - 1} files; added {new}; dropped (no longer there) {gone}')
