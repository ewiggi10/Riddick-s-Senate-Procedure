"""Review helper: footnotes cut from the scan and stacked in one PNG, to read them against the text.
fncrop.py <prefix> <out.png> n [n ...] [--dpi 150]"""
import json, os, re, subprocess, sys, tempfile
from PIL import Image, ImageDraw
import chapter
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick")
args = sys.argv[1:]
dpi = 150
if "--dpi" in args:
    i = args.index("--dpi"); dpi = int(args[i + 1]); del args[i:i + 2]
P, out, nums = args[0], args[1], [int(a) for a in args[2:]]
d = json.load(open(os.path.join(R, P + "_doc.json")))
fns = {f["n"]: f for f in d["fns"]}
first = next(t["pb"] for b in d["doc"] for t in b["toks"] if t.get("pb"))
pages = chapter.load_words(os.path.join(R, P + "_bbox.html"))
k = dpi / 72
cache = {}

def page_img(bookp):
    if bookp not in cache:
        i = bookp - first + 1
        with tempfile.TemporaryDirectory() as td:
            subprocess.run(["pdftoppm", "-f", str(i), "-l", str(i), "-r", str(dpi), "-gray", "-png",
                            os.path.join(R, P + ".pdf"), td + "/p"], check=True)
            cache[bookp] = Image.open(os.path.join(td, os.listdir(td)[0])).copy()
    return cache[bookp]

def fn_lines(bookp):
    ls = [l for l in chapter.lines_of(pages[bookp - first]) if l["k"] == "fn"]
    return [l for l in ls if "SENATE PROCEDURE" not in l["text"] and l["c"] > 160]   # not the page's running head

def starts(l, num):
    t = l["ws"][0]["t"]
    return t == num or (t.startswith(num) and not t[len(num):len(num) + 1].isdigit())

pieces = []
for n in nums:
    f = fns[n]; p = f["page"]
    ls = fn_lines(p)
    num = f.get("ocrnum") or str(n)
    i0 = next((i for i, l in enumerate(ls) if starts(l, num)), None)
    if i0 is None: i0 = next((i for i, l in enumerate(ls) if starts(l, str(n))), 0)
    nxt = fns.get(n + 1)
    i1 = len(ls)
    if nxt and nxt["page"] == p:
        nn = nxt.get("ocrnum") or str(n + 1)
        i1 = next((i for i, l in enumerate(ls) if i > i0 and starts(l, nn)), min(i0 + 4, len(ls)))
    top = min(w["y"] for w in ls[i0]["ws"]) - 2
    bot = max(w["y1"] for l in ls[i0:i1] for w in l["ws"]) + 2
    im = page_img(p).crop((int(140 * k), int(top * k), int(480 * k), int(bot * k)))
    pieces.append((f"fn {n}  (p. {p})", im))

W = max(im.width for _, im in pieces)
H = sum(im.height + 22 for _, im in pieces)
sheet = Image.new("L", (W, H), 255)
dr = ImageDraw.Draw(sheet)
y = 0
for label, im in pieces:
    dr.text((4, y + 4), label, fill=0)
    sheet.paste(im, (0, y + 18)); y += im.height + 22
sheet.save(out)
print(out, sheet.size)
