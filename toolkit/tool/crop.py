"""Review helper: a piece of a chapter's scan as a PNG.  crop.py <prefix> <book page> <top> <bottom> <out.png> [dpi]
(top and bottom in points from the top of the page; the chapter's first page from riddick/<prefix>_doc.json)"""
import json, os, subprocess, sys, tempfile
from PIL import Image
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick")
P, page, y0, y1, out = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
dpi = int(sys.argv[6]) if len(sys.argv) > 6 else 150
d = json.load(open(os.path.join(R, P + "_doc.json")))
first = next(t["pb"] for b in d["doc"] for t in b["toks"] if t.get("pb"))
i = page - first + 1
with tempfile.TemporaryDirectory() as td:
    subprocess.run(["pdftoppm", "-f", str(i), "-l", str(i), "-r", str(dpi), "-gray", "-png", os.path.join(R, P + ".pdf"), td + "/p"], check=True)
    im = Image.open(os.path.join(td, os.listdir(td)[0]))
k = dpi / 72
im.crop((int(140 * k), int(y0 * k), int(480 * k), int(y1 * k))).save(out)
