"""Contact sheet of page-header strips for pages whose printed number was not confirmed automatically."""
import json, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont

res = json.load(open(sys.argv[1])); site = sys.argv[2]; out = sys.argv[3]
items = []
for r in res:
    for i, p in enumerate(r.get("pages", [])):
        if not p["header_ok"] or (p["chamber"] in ("House", "Extensions") and not os.environ.get("SHEET_ONLY_BAD")):
            items.append((r["file"], i, p))
print(len(items), "pages to look at")
font = ImageFont.load_default()
strips = []
with tempfile.TemporaryDirectory() as td:
    for n, (f, i, p) in enumerate(items):
        base = os.path.join(td, "s%d" % n)
        subprocess.run(["pdftoppm", "-r", "80", "-f", str(i + 1), "-l", str(i + 1), "-png", "-singlefile", os.path.join(site, f), base], check=True)
        im = Image.open(base + ".png").convert("L")
        im = im.crop((0, 0, im.width, int(im.height * float(os.environ.get("SHEET_CROP", "0.075")))))  # SHEET_CROP=0.11 when the head sits lower (Conferences)
        lab = Image.new("L", (im.width, 16), 255)
        ImageDraw.Draw(lab).text((4, 2), "#%d  %s  page %d of file  want %d  chamber=%s  ok=%s" % (n, f, i + 1, p["printed"], p["chamber"], p["header_ok"]), fill=0, font=font)
        s = Image.new("L", (im.width, im.height + 16), 255); s.paste(lab, (0, 0)); s.paste(im, (0, 16))
        strips.append(s)
per = int(os.environ.get("SHEET_PER", "12"))
for k in range(0, len(strips), per):
    grp = strips[k:k + per]
    W = max(s.width for s in grp); H = sum(s.height + 4 for s in grp)
    sheet = Image.new("L", (W, H), 128); y = 0
    for s in grp: sheet.paste(s, (0, y)); y += s.height + 4
    sheet.save(os.path.join(out, "sheet%02d.png" % (k // per)))
json.dump([(f, i, p) for f, i, p in items], open(os.path.join(out, "items.json"), "w"))
