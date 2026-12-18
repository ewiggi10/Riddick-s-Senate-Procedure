"""Review helper: where a chapter's footnote numbering drifts from the numbers printed in the scan.
Usage: fncheck.py <prefix>   (reads riddick/<prefix>_doc.json)"""
import json, re, sys, os
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick")
d = json.load(open(os.path.join(R, sys.argv[1] + "_doc.json")))
def clean(s): return re.sub(r'\D', '', s.translate(str.maketrans("lILi]Oo", "1111100")).replace('B', '8').replace('S', '5'))
prev = None
for f in d['fns']:
    o = clean(f['ocrnum']); n = f['n']
    off = (int(o) - n) if o else None
    if off not in (prev, None) or (off is None and not f.get('fixed')):
        print(n, f['page'], repr(f['ocrnum']), 'offset', off, '|', f.get('ocr', f['text'])[:80])
    if off is not None: prev = off
print('footnotes', len(d['fns']))
