# pair.py <page dir> <out.png> <first id> <last id> [x0-x1]: the scan's lines over the retyped page's, same place
import sys, json
from PIL import Image
d, out, a, z = sys.argv[1:5]
L = json.load(open(d + '/lines.json'))['lines']; ids = [l['id'] for l in L]
sel = L[ids.index(a):ids.index(z) + 1]
x0 = min(l['box'][0] for l in sel) - 20; x1 = max(l['box'][2] for l in sel) + 20
if len(sys.argv) > 5: x0, x1 = map(int, sys.argv[5].split('-'))
y0 = min(l['box'][1] for l in sel) - 8; y1 = max(l['box'][3] for l in sel) + 8
s = Image.open(d + '/scan.png').convert('L').crop((x0, y0, x1, y1))
n = Image.open(d + '/new300.png').convert('L').crop((x0, y0, x1, y1))
im = Image.new('L', (x1 - x0, 2 * (y1 - y0) + 10), 255); im.paste(s, (0, 0)); im.paste(n, (0, y1 - y0 + 10))
im.save(out)
