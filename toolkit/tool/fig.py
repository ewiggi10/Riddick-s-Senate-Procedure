"""Cut a chapter's charts (pictures) out of its scan, for the reading page.

Usage: fig.py <prefix> <site folder> [dpi]
Reads riddick/<prefix>.pdf (the chapter's part from govinfo) and the "figures" of tool/fixes/<prefix>.json's config:
  {book page: {"y": [top, bottom], "x": [left, right] (optional), "src": "fig/chart-1.png", "alt": ..., "caption": ...}}
Each page is drawn at <dpi> (default 220) in grey; the picture is the box around the dark pixels between top and
bottom (points from the top of the page), with a small margin. Saved as an 8-bit grey PNG at <site>/<src>.
The chapter's first book page comes from riddick/chapter_pages.json (config "part", else the part whose first page
has the chapter's first page number in riddick/<prefix>_doc.json).
"""
import json, os, subprocess, sys, tempfile
from PIL import Image

T = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(T, "..", "riddick")
P, SITE = sys.argv[1], sys.argv[2].rstrip("/")
DPI = int(sys.argv[3]) if len(sys.argv) > 3 else 220
cfg = json.load(open(os.path.join(T, "fixes", f"{P}.json"))).get("config", {})
doc = json.load(open(os.path.join(R, f"{P}_doc.json")))
first_pb = next(t["pb"] for b in doc["doc"] for t in b["toks"] if t.get("pb"))
for page, f in sorted(cfg.get("figures", {}).items(), key=lambda kv: int(kv[0])):
    idx = int(page) - first_pb + 1                      # 1-based page of the part's PDF
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(["pdftoppm", "-f", str(idx), "-l", str(idx), "-r", str(DPI), "-gray", "-png",
                        os.path.join(R, f"{P}.pdf"), os.path.join(td, "p")], check=True)
        im = Image.open(os.path.join(td, os.listdir(td)[0])).convert("L")
    k = DPI / 72.0
    y0, y1 = int(f["y"][0] * k), int(f["y"][1] * k)
    xa, xb = (int(f["x"][0] * k), int(f["x"][1] * k)) if f.get("x") else (0, im.width)   # "x": [left, right], to leave out a sideways running head (Congressional Budget p. 605)
    band = im.crop((xa, y0, xb, min(y1, im.height)))
    dark = band.point(lambda v: 255 if v < 160 else 0)
    box = dark.getbbox()
    if not box: sys.exit(f"p. {page}: nothing dark in the figure's band")
    m = int(10 * k)                                     # 10 points of margin
    x0, yy0, x1, yy1 = box
    x0 += xa; x1 += xa
    crop = im.crop((max(xa, x0 - m), y0 + max(0, yy0 - m), min(xb, x1 + m), y0 + min(band.height, yy1 + m)))
    crop = crop.point(lambda v: 255 if v > 235 else v)  # clean the paper's grey to white
    out = os.path.join(SITE, f["src"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    crop.save(out, optimize=True)
    print(page, f["src"], crop.size, os.path.getsize(out) // 1024, "KB")
