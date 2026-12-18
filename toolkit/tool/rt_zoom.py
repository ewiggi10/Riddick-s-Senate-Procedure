# zoom.py <page dir> <out.png> <line id>[:x0-x1 in 300-dpi px] ... : grey close-ups of lines, stacked, 3x the 150-dpi picture
import sys, json, os
from PIL import Image, ImageDraw
d, out = sys.argv[1], sys.argv[2]
lay = json.load(open(os.path.join(d, "lines.json")))
by = {l["id"]: l for l in lay["lines"]}
g = Image.open(os.path.join(d, "grey_src.png")).convert("L")
parts = []
for a in sys.argv[3:]:
    lid, _, rng = a.partition(":")
    l = by[lid]; x0, y0, x1, y1 = l["box"]
    if rng: x0, x1 = [int(v) for v in rng.split("-")]
    c = g.crop((x0 // 2 - 4, y0 // 2 - 4, x1 // 2 + 5, y1 // 2 + 5))
    c = c.resize((c.width * 3, c.height * 3), Image.LANCZOS)
    parts.append((lid, c))
W = max(c.width for _, c in parts) + 70
im = Image.new("L", (W, sum(c.height + 8 for _, c in parts)), 255)
y = 0
for lid, c in parts:
    ImageDraw.Draw(im).text((4, y + 4), lid, fill=0); im.paste(c, (70, y)); y += c.height + 8
im.save(out)
