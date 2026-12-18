#!/usr/bin/env python3
"""Retype a scanned Congressional Record page as a clean new PDF, without changing what it says.

The pages it works on are black-and-white scans (300 dpi, as slim.py leaves govinfo's pages: the working copy that
retype_chapter.py prep makes; since 2026-12-15 the chapter itself shows govinfo's own grey page) with a hidden text
layer from an old reading program, full of mistakes ("SHER~fAN"). This tool rebuilds a page from scratch in a clean font: the same page size, every line
where it stood, every word where it stood on its line, at the size it was printed. So two or three columns, tables of
names, headings, small print and indents all keep their places, and the new page can be read against the scan line for
line. The text itself is settled before anything is typeset, from three independent readings of every line, and checked
against the scan afterwards.

Steps (each reads and writes a work folder; run them in order):
  layout  <page.pdf> <work>   find the running head, rules, columns and every printed line (its baseline, letter size
                              and ends); write work/lines.json, work/layout.png (the page with every line boxed and named:
                              look at it) and strip pictures of the lines, 10 to a picture, for reading by eye
  ocr     <work>              read every line with tesseract (one line at a time, on a picture of only that line's marks)
                              and give govinfo's hidden words to their lines: work/ocr.json
          (then the reader writes work/mine.txt from the strip pictures alone: one line per line id, "<id>\t<text>",
           without looking at the machine readings; styles as {i:…} italic, {b:…} bold, {sc:…} small capitals)
  compare <work> [--full]     line up the three readings word by word and list every word that needs a close look in the
                              enlarged scan (see compare(): by default the lean rules; --full the first ones), and
                              every word a machine reading has where mine has none; also checks the reading for sense:
                              a comma before a new sentence, a period before a small letter, a paragraph that ends
                              with no stop, a speaker's name with no period, brackets and quotation marks that don't
                              pair up. Writes work/flags.json and contact sheets work/sheets/sheet_NN.png
          (then the reader settles each flagged word in work/decisions.txt: see decide())
  decide  <work>              work/decisions.txt into work/decisions.json (every decision with its basis) and
                              work/final.txt (mine.txt with the decided changes)
  build   <work> <out.pdf> [title]  typeset work/final.txt; then read the new PDF's own text back and check it is
                              exactly final.txt, line by line: work/build_report.json. Also work/plan.json: every
                              number needed to draw the page (a finished page is kept as its plan and its text)
  coverage <work> <new.pdf>   every word the reading programs found in the scan must have type over it in the new page,
                              and every word of the new page marks under it in the scan: work/coverage.json, sheets of
                              the lines with a gap (work/coverage/), and work/side.png (scan and new page side by side)
  draw    <plan.json> <out.pdf>  draw a page again from its plan: the same PDF, byte for byte, with the same fonts
  rules   <page.pdf> <work> [--dry]  find the page's rules again with the current tool and put them in
                              work/lines.json, changing nothing else there (for a page whose reading is done, which a
                              new layout could renumber); --dry only prints them, before and after
  proof   <work> <new.pdf> <out.pdf>  proof sheets: every scanned line with its retyped line right under it, at the same
                              size and place, to read against each other (also work/proof/proof_NN.png)
  machine <work>              work/machine.txt from tesseract's reading alone: for testing the layout and build on a page
                              nobody has read yet. Never publish a page built from it.

Every reading and decision is kept in the work folder, so anyone can trace any word back to the scan.
Needs: tesseract 5 (apt-get install -y tesseract-ocr) with the "best" English model (eng.traineddata from
github.com/tesseract-ocr/tessdata_best, in $TESSDATA_BEST or ../tessdata_best), poppler (pdfimages, pdftotext,
pdftoppm), Python with numpy, scipy, Pillow, reportlab, pyspellchecker, pikepdf; the Bitstream Charter fonts from the
xfonts-scalable package (/usr/share/fonts/X11/Type1/), or in ../fonts/ if that folder holds them.
A chapter's pages are handled by retype_chapter.py (README section 6).
"""
import csv, difflib, html, io, json, math, os, re, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_LABEL = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
TESSDATA = os.environ.get("TESSDATA_BEST", os.path.join(HERE, "..", "tessdata_best"))
# Sizes are chosen so the new letters stand as tall as the scan's: Charter's small letters are 0.482 of its size and its
# capitals 0.672. Set so, the 1884 test page's text comes out at 8 points and its running head at 13.75.
XH_RATIO = 0.47      # x-height / type size
CAP_RATIO = 0.70     # capital height / type size
SC_SCALE = 0.78      # small capitals ({sc:…}) are set as capitals at 78% of the line's size
NOTE = "Retyped for easier reading from the scanned page on govinfo.gov, which remains the official copy."


# ---------------------------------------------------------------- the scan
def page_picture(pdf, work):
    """The page's scan as an ink array (True = black), saved as work/scan.png; and pixels per point."""
    tmp = os.path.join(work, "img")
    subprocess.run(["pdfimages", "-f", "1", "-l", "1", "-png", pdf, tmp], check=True)
    pics = [f for f in os.listdir(work) if f.startswith("img-") and f.endswith(".png")]
    sizes = {f: Image.open(os.path.join(work, f)).size for f in pics}
    best = max(pics, key=lambda f: sizes[f][0] * sizes[f][1])
    im = Image.open(os.path.join(work, best))
    for f in pics: os.remove(os.path.join(work, f))
    if im.mode != "1": im = im.convert("L").point(lambda v: 255 if v >= 128 else 0).convert("1")
    im.save(os.path.join(work, "scan.png"))
    return ~np.array(im)


def view_picture(work, shape=None):
    """The picture to look at: govinfo's own grey scan (work/grey_src.png, kept by retype_chapter.py prep where
    govinfo's page is a grey picture), enlarged to the black-and-white scan's size as slim.py enlarges it, so every
    place on the page is at the same pixel; else the black-and-white scan. A uint8 array, 0 black to 255 white. The
    grey scan keeps marks the black-and-white one loses (a period, the lower loop of an 8)."""
    if shape is None: shape = np.array(Image.open(os.path.join(work, "scan.png"))).shape
    H, W = shape
    g = os.path.join(work, "grey_src.png")
    if os.path.exists(g):
        im = Image.open(g).convert("L")
        if im.size != (W, H): im = im.resize((W, H), Image.LANCZOS)
        return np.array(im)
    return np.where(np.array(Image.open(os.path.join(work, "scan.png"))), 255, 0).astype(np.uint8)


def mediabox(pdf):
    """The page's whole size in points: its media box, which govinfo's scan covers edge to edge. (Until 2026-12-15 this
    was pdfinfo's "Page size", which is the crop box: on most of govinfo's pages a few points smaller than the media
    box, so the scale came out up to 1.3% too large and the lines govinfo drew stood up to 16 pixels off the
    photograph's own: rec-16-2385's column rule 13 pixels right of the printed one, rec-16-426's 2.4 points.) A page
    whose scan is not drawn over the whole media box is reported, since the scale would be wrong there too."""
    import pikepdf
    with pikepdf.open(pdf) as doc:
        pg = doc.pages[0]
        x0, y0, x1, y1 = [float(v) for v in pg.MediaBox]
        cm = None
        for ops, op in pikepdf.parse_content_stream(pg):
            if str(op) == "cm": cm = [float(v) for v in ops]
            elif str(op) == "Do": break
    if cm and max(abs(cm[0] - (x1 - x0)), abs(cm[3] - (y1 - y0)), abs(cm[4] - x0), abs(cm[5] - y0), abs(cm[1]), abs(cm[2])) > 0.5:
        print(f"note: the scan is drawn at {cm}, not over the whole media box {[x0, y0, x1, y1]}: check the scale")
    return x1 - x0, y1 - y0


def png_bytes(ink):
    b = io.BytesIO(); Image.fromarray(~ink).save(b, "PNG"); return b.getvalue()


def tess_args(psm):
    a = ["tesseract", "stdin", "-", "--psm", str(psm), "--dpi", "300"]
    if os.path.exists(os.path.join(TESSDATA, "eng.traineddata")): a += ["--tessdata-dir", TESSDATA]
    return a


# ---------------------------------------------------------------- layout
def vector_rules(pdf, k, ky=None):
    """Straight lines govinfo drew over the scan (it took the printed rules out of the picture and redrew them):
    [dict(kind, box in pixels, width in points)]. The scanner's page edges and the thick black frame of the 1970s and
    1980s scans are left out. k: the picture's pixels per point across; ky: down (the same within 0.03% now that the
    page's size is its media box: the 0.6% by which rec-16-1217's page seemed taller than its picture, which a
    column rule's foot 20 pixels low had shown, was the crop box's, see mediabox)."""
    ky = ky or k
    import pikepdf
    doc = pikepdf.open(pdf); pg = doc.pages[0]
    pw, ph = float(pg.MediaBox[2]), float(pg.MediaBox[3])
    stack, m, lw, start, out = [], [1.0, 0, 0, 1.0, 0, 0], 1.0, None, []
    at = lambda x, y: (m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5])
    for ops, op in pikepdf.parse_content_stream(pg):
        o = str(op)
        if o == "BT": break
        if o == "q": stack.append((m[:], lw))
        elif o == "Q" and stack: m, lw = stack.pop()
        elif o == "cm":
            a = [float(v) for v in ops]
            m = [a[0] * m[0] + a[1] * m[2], a[0] * m[1] + a[1] * m[3], a[2] * m[0] + a[3] * m[2], a[2] * m[1] + a[3] * m[3],
                 a[4] * m[0] + a[5] * m[2] + m[4], a[4] * m[1] + a[5] * m[3] + m[5]]
        elif o == "w": lw = float(ops[0])
        elif o == "m": start = at(float(ops[0]), float(ops[1]))
        elif o == "l" and start is not None:
            end = at(float(ops[0]), float(ops[1])); (x0, y0), (x1, y1) = start, end; start = end
            w = lw * max(abs(m[0]), abs(m[3]))
            x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
            if w > 4 or x0 < 15 or y0 < 15 or x1 > pw - 15 or y1 > ph - 15: continue
            hw = max(1.5, w * k / 2)
            if y1 - y0 < 0.5 and x1 - x0 >= 20:
                out.append(dict(kind="h", box=[x0 * k, (ph - y0) * ky - hw, x1 * k, (ph - y0) * ky + hw], width_pt=w, src="govinfo"))
            elif x1 - x0 < 0.5 and y1 - y0 >= 20:
                out.append(dict(kind="v", box=[x0 * k - hw, (ph - y1) * ky, x0 * k + hw, (ph - y0) * ky], width_pt=w, src="govinfo"))
    for r in out: r["box"] = [int(round(v)) for v in r["box"]]
    return out


def image_rules(ink, k):
    """Printed rules still in the picture: long thin straight marks; pieces of one broken rule are joined."""
    hor = ndi.binary_opening(ink, np.ones((1, 81), bool))
    ver = ndi.binary_opening(ink, np.ones((61, 1), bool))
    found = []
    # a rule is thin along its whole length; a long one may lean a little (the page was photographed a hair askew:
    # rec-16-1217's column rule drifts 6 pixels over 2800, so its box is wider than the rule is thick)
    # a shorter thin straight piece of an up-and-down rule (at least the 61 pixels of the opening above) counts only as
    # part of a rule that is long enough by itself: rec-16-1217's column rule is broken 15 pixels below its top piece
    # (105 pixels long), and without that piece it was drawn starting 28 points below the head rule. Not across: on
    # rec-16-426 short pieces along the photograph's top edge chained two specks there into one "rule" wider than
    # 40% of the page, which layout took for the head rule
    for kind, mm, ok in (("h", hor, lambda w, h, t: w >= 120 and t <= 9 and h <= 9 + w / 150),
                         ("v", ver, lambda w, h, t: h >= 150 and t <= 9 and w <= 9 + h / 150)):
        lab = ndi.label(ndi.binary_dilation(mm, np.ones((3, 3), bool)))[0]
        for i, s in enumerate(ndi.find_objects(lab), 1):
            h, w = s[0].stop - s[0].start, s[1].stop - s[1].start
            part = lab[s] == i
            across = part.sum(1) if kind == "v" else part.sum(0)
            t = float(np.median(across[across > 0])) if across.any() else 0
            thin = kind == "v" and t <= 9 and w <= 9 + h / 150
            if thin or ok(w, h, t): found.append(dict(kind=kind, box=[s[1].start, s[0].start, s[1].stop - 1, s[0].stop - 1],
                                       long=bool(ok(w, h, t))))
    joined = []
    # pieces taken in order along their line, each joined to a rule on the same line whose nearer end is close enough
    # (before 2026-12-15 they were taken across the line and only a piece after a rule's far end was measured, so a
    # piece before its near end joined it however far away it stood)
    for r in sorted(found, key=lambda r: (r["kind"], r["box"][0] if r["kind"] == "h" else r["box"][1])):
        for q in joined:
            if q["kind"] != r["kind"]: continue
            a, b = q["box"], r["box"]
            if r["kind"] == "h" and abs((a[1] + a[3]) - (b[1] + b[3])) <= 8 and max(b[0] - a[2], a[0] - b[2]) <= 260:
                q["box"] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]; q["long"] |= r["long"]; break
            if r["kind"] == "v" and abs((a[0] + a[2]) - (b[0] + b[2])) <= 10 and max(b[1] - a[3], a[1] - b[3]) <= 400:
                q["box"] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]; q["long"] |= r["long"]; break
        else: joined.append(dict(r))
    joined = [{kk: vv for kk, vv in r.items() if kk != "long"} for r in joined if r["long"]]
    for r in joined:
        r["width_pt"] = round(((r["box"][3] - r["box"][1] + 1) if r["kind"] == "h" else (r["box"][2] - r["box"][0] + 1)) / k, 2)
        r["src"] = "scan"
    return joined


def extend_to_scan(rules, ink):
    """A rule govinfo drew short of the printed rule that is still in the picture (rec-16-1217: govinfo's head rule
    starts 635 pixels right of where the printed one starts, unbroken): its box is lengthened over the long thin marks
    of the picture lying along it, so the part govinfo left out is drawn too, and is not taken for type."""
    lab = ndi.label(ink, np.ones((3, 3), bool))[0]
    objs = ndi.find_objects(lab)
    for r in rules:
        v = r["kind"] == "v"; x0, y0, x1, y1 = r["box"]; pad = 8
        sub = lab[max(0, y0 - pad):y1 + pad + 1, max(0, x0 - pad):x1 + pad + 1]
        for i in np.unique(sub[sub > 0]):
            sl = objs[i - 1]
            h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
            along, across = (h, w) if v else (w, h)
            if along < 150 or across > 10 + along / 150: continue
            b = r["box"]
            r["box"] = ([b[0], min(b[1], sl[0].start), b[2], max(b[3], sl[0].stop - 1)] if v
                        else [min(b[0], sl[1].start), b[1], max(b[2], sl[1].stop - 1), b[3]])
    return rules


def reach_rules(rules, ink):
    """An up-and-down rule printed up to the rule across above it (a T, as a column rule meets the head rule): its top
    is raised to that rule when the picture has ink along the stretch between them in nearly every row, or a stem of
    the upright rule at least 20 rows long hangs from the rule across (the rest of the stretch faded in the
    photograph, as the pieces of a broken rule are joined across a gap). Where the two printed rules touch they are
    one mark, which is taken out with the rule across, so the upright one was found only from below the join (from
    2026-12-15: rec-16-397's column rule was drawn from 29 points under the head rule; its stem is 45 rows long)."""
    H = ink.shape[0]
    for r in rules:
        if r["kind"] != "v": continue
        x0, y0, x1, y1 = r["box"]
        xc = (x0 + x1) / 2
        above = [q for q in rules if q["kind"] == "h" and q["box"][0] - 4 <= xc <= q["box"][2] + 4 and q["box"][3] < y0
                 and y0 - q["box"][3] <= 400]
        if not above: continue
        q = max(above, key=lambda q: q["box"][3])
        top = int(q["box"][3]) + 1
        if top >= y0: continue
        band = ink[top:int(y0), max(0, int(x0) - 4):int(x1) + 5]
        if not band.size: continue
        rows = band.any(1)
        stem = int(np.argmin(rows)) if not rows.all() else len(rows)
        if rows.mean() >= 0.9 or stem >= 20: r["box"] = [x0, top, x1, y1]
    return rules


def find_rules(pdf, ink, k, ky):
    """The page's printed rules (govinfo's lines, lengthened over the picture's own rule where they stop short, and
    the rules found only in the picture, pieces joined), with the picture less govinfo's rules (ink1) and the rules
    found only in the picture (more), which layout also takes out of the type."""
    rules = extend_to_scan(vector_rules(pdf, k, ky), ink)
    ink1 = remove_rules(ink, rules)
    more = [r for r in image_rules(ink1, k)
            if not any(q["kind"] == r["kind"] and r["box"][0] >= q["box"][0] - 8 and r["box"][2] <= q["box"][2] + 8
                       and r["box"][1] >= q["box"][1] - 8 and r["box"][3] <= q["box"][3] + 8 for q in rules)]
    return reach_rules(join_rules(rules + more), ink), ink1, more


def redo_rules(pdf, work, write=True):
    """Only the rules of a page already laid out, found again with the current tool; the rest of lines.json is kept
    (a new layout could renumber the lines of a page whose reading is done). Returns (old, new)."""
    path = os.path.join(work, "lines.json")
    lay = json.load(open(path))
    raw = page_picture(pdf, work)
    H, W = raw.shape
    pw, ph = mediabox(pdf)
    new, _, _ = find_rules(pdf, drop_frame(raw), W / pw, H / ph)
    old = lay["rules"]
    if write:
        lay["rules"] = new
        json.dump(lay, open(path, "w"), indent=1)
    return old, new


def join_rules(rules):
    """A rule govinfo drew and a piece of the same rule found in the picture (the printed rule runs on where govinfo's
    stops, past a stretch too broken to find): one rule, where and as thick as govinfo drew it, as long as both."""
    out = []
    for r in sorted(rules, key=lambda r: (r["kind"], r.get("src") != "govinfo")):
        for q in out:
            if q["kind"] != r["kind"] or q.get("src") != "govinfo" or r.get("src") == "govinfo": continue
            a, b = q["box"], r["box"]
            if r["kind"] == "v" and abs((a[0] + a[2]) - (b[0] + b[2])) <= 12 and max(b[1] - a[3], a[1] - b[3]) <= 400:
                q["box"] = [a[0], min(a[1], b[1]), a[2], max(a[3], b[3])]; break
            if r["kind"] == "h" and abs((a[1] + a[3]) - (b[1] + b[3])) <= 8 and max(b[0] - a[2], a[0] - b[2]) <= 260:
                q["box"] = [min(a[0], b[0]), a[1], max(a[2], b[2]), a[3]]; break
        else: out.append(dict(r))
    return out


def settle_rules(rules, ink):
    """The rules to draw (from 2026-12-15). A piece of a printed rule that layout found in the picture joins the rule
    govinfo drew along the same line even when the page was photographed a little askew: its middle, followed along
    the stroke, is compared with govinfo's line at their nearest point, 15 pixels apart at most (join_rules compares
    the middles of the boxes, which a slant moves apart: on rec-16-397 the column rule's top piece stood 12 pixels
    left of govinfo's line and the head rule's left piece 5 pixels below it, and each was drawn as a second rule as
    thick as its slant made its box: 2.9 and 2.2 points). A piece that joins nothing is drawn along its middle, as
    thick as its stroke measures across (less the pixel the black-and-white picture adds to a thin line)."""
    gov = [dict(r, box=list(r["box"])) for r in rules if r["src"] == "govinfo"]
    alone = []
    for r in rules:
        if r["src"] == "govinfo": continue
        v = r["kind"] == "v"
        x0, y0, x1, y1 = r["box"]
        lo, hi = (y0, y1) if v else (x0, x1)
        mids, thick = [], []
        for t in range(lo, hi + 1, 8):
            seg = ink[t, max(0, x0 - 2):x1 + 3] if v else ink[max(0, y0 - 2):y1 + 3, t]
            base = max(0, x0 - 2) if v else max(0, y0 - 2)
            on = np.flatnonzero(np.diff(np.concatenate(([0], seg.astype(np.int8), [0]))))
            if len(on) < 2: continue
            k_ = int(np.argmax(on[1::2] - on[0::2]))
            s0, s1 = on[2 * k_], on[2 * k_ + 1]
            mids.append((t, base + (s0 + s1 - 1) / 2.0)); thick.append(s1 - s0)
        if len(mids) >= 3:
            a, b = np.polyfit([m[0] for m in mids], [m[1] for m in mids], 1)
            th = max(1.0, float(np.median(thick)) - 1)
        else:
            a, b = 0.0, ((x0 + x1) / 2.0 if v else (y0 + y1) / 2.0); th = None
        for q in gov:
            if q["kind"] != r["kind"]: continue
            qb = q["box"]; qlo, qhi = (qb[1], qb[3]) if v else (qb[0], qb[2])
            if max(lo - qhi, qlo - hi) > (400 if v else 260): continue
            t = hi if hi < qlo else lo if lo > qhi else (max(lo, qlo) + min(hi, qhi)) / 2.0
            if abs(a * t + b - ((qb[0] + qb[2]) / 2.0 if v else (qb[1] + qb[3]) / 2.0)) > 15: continue
            q["box"] = [qb[0], min(qb[1], y0), qb[2], max(qb[3], y1)] if v else [min(qb[0], x0), qb[1], max(qb[2], x1), qb[3]]
            break
        else:
            if th is None: alone.append(dict(r)); continue
            mid = a * (lo + hi) / 2.0 + b
            box = [mid - th / 2, y0, mid + th / 2, y1] if v else [x0, mid - th / 2, x1, mid + th / 2]
            alone.append(dict(r, box=[round(c, 1) for c in box], width_pt=None, stroke_px=th))
    return gov + alone


def remove_rules(ink, rules, share=0.6):
    """The picture without the rules' marks: marks lying mostly (60%) within 8 pixels of a rule and thin across it (a
    scan is often a little askew, so a rule's pieces wander off the straight line govinfo drew). A long piece of a
    rule on a tilted page spans more than 10 pixels across from end to end (Adjournment's rec-16-272: one mark 2,879
    pixels long and 12 across), so a mark at least 200 pixels long whose average thickness is at most 10 pixels counts
    as thin too: no letter is that long."""
    if not rules: return ink.copy()
    lab, n = ndi.label(ink, np.ones((3, 3), bool))
    total = np.bincount(lab.ravel(), minlength=n + 1)
    objs = ndi.find_objects(lab)
    gone = np.zeros(n + 1, bool)
    for r in rules:
        x0, y0, x1, y1 = r["box"]; pad = 8
        band = (slice(max(0, y0 - pad), y1 + pad + 1), slice(max(0, x0 - pad), x1 + pad + 1))
        sub = lab[band]
        inside = np.bincount(sub[sub > 0], minlength=n + 1)
        for i in np.flatnonzero(inside >= share * np.maximum(total, 1)):
            if i == 0: continue
            sl = objs[i - 1]; h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
            along, across = (h, w) if r["kind"] == "v" else (w, h)
            if across <= 10 or (along >= 200 and total[i] <= 10 * along): gone[i] = True
    return ink & ~gone[lab]


def drop_frame(ink):
    """Black scanner frames and edge shadows (the 1970s and 1980s scans have them): marks touching the picture's edge, or
    spanning most of it thinly."""
    H, W = ink.shape
    lab, n = ndi.label(ink, np.ones((3, 3), bool))
    bad = np.zeros(n + 1, bool)
    for i, s in enumerate(ndi.find_objects(lab), 1):
        y0, y1, x0, x1 = s[0].start, s[0].stop, s[1].start, s[1].stop
        if y0 <= 2 or x0 <= 2 or y1 >= H - 2 or x1 >= W - 2: bad[i] = True
        elif (x1 - x0) > 0.5 * W or (y1 - y0) > 0.5 * H: bad[i] = (lab[s] == i).sum() < 0.3 * (x1 - x0) * (y1 - y0)
    return ink & ~bad[lab]


def drop_margins(text, L, R, xh):
    """The page without the thin marks that lie wholly beside the type, more than three x-heights out from the outer
    columns' edges (L, R): the photograph's edges and specks in the margins. A line of type would otherwise take them
    in (from 2026-12-15: on rec-16-2385 a stroke 2 pixels wide along the photograph's right edge stretched the running
    head and a short line of the right column out to the page's edge). Only marks at most 4 pixels or 0.3 x-height
    thick go, so no letter can, even where the columns' edges were misjudged."""
    lab, n = ndi.label(text, np.ones((3, 3), bool))
    pad, thin = 3 * xh, max(4.0, 0.3 * xh)            # (4 pixels: rec-16-2397's edge, from 2026-12-15)
    bad = np.zeros(n + 1, bool)
    for i, s in enumerate(ndi.find_objects(lab), 1):
        if (s[1].start > R + pad or s[1].stop - 1 < L - pad) and \
           min(s[0].stop - s[0].start, s[1].stop - s[1].start) <= thin: bad[i] = True
    return text & ~bad[lab]


def despeckle(ink, area=10):
    lab, n = ndi.label(ink, np.ones((3, 3), bool))
    big = np.bincount(lab.ravel(), minlength=n + 1) >= area; big[0] = False
    return big[lab]


def typical_xheight(ink):
    """The most common height of the page's small marks: the x-height of the body type, in pixels."""
    lab, n = ndi.label(ink, np.ones((3, 3), bool))
    hs = [s[0].stop - s[0].start for s in ndi.find_objects(lab)
          if 6 <= s[0].stop - s[0].start <= 45 and 3 <= s[1].stop - s[1].start <= 45]
    if not hs: return 15.0
    c = np.bincount(hs); c = np.convolve(c, [1, 2, 1], "same")
    return float(np.argmax(c))


def runs_of(mask):
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def find_gutters(img, top, bottom, xh):
    """The gutters between the body's columns: [(x0, x1)]. A gutter is a strip, near where it would be for 3 (then 2)
    equal columns, that the body's type crosses in few rows (a title set across the columns may cross it)."""
    body = img[top:bottom]
    lab, n = ndi.label(body, np.ones((3, 3), bool))    # upright strokes as thin as a rule's are not type: pieces of
    thin, drop = max(4.0, 0.3 * xh), np.zeros(n + 1, bool)    # the photograph's edge (from 2026-12-15: on rec-16-2397
    for i, sl in enumerate(ndi.find_objects(lab), 1):  # they made the right column run to the page's edge)
        h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        drop[i] = w <= thin and h >= max(xh, 2.5 * w)
    body = body & ~drop[lab]
    rows = body.any(1)
    if rows.sum() < 10: return [], (0, img.shape[1])
    win = int(max(12, 0.9 * xh))
    cs = np.zeros((body.shape[0], body.shape[1] + 1), np.int32); np.cumsum(body, axis=1, out=cs[:, 1:])
    W = body.shape[1]; a = np.clip(np.arange(W) - win // 2, 0, W); b = np.clip(a + win, 0, W)
    cross = ((cs[rows][:, b] - cs[rows][:, a]) > 0).mean(0)
    xs = np.flatnonzero(cross > 0.05)
    L, R = int(xs[0]), int(xs[-1])
    found = []
    for n in (3, 2):
        gs, worst = [], 0.0
        for j in range(1, n):
            ex = L + (R - L) * j / n; lo, hi = int(ex - 0.08 * (R - L)), int(ex + 0.08 * (R - L))
            x = lo + int(np.argmin(cross[lo:hi]))
            if cross[x] > 0.35: break
            worst = max(worst, float(cross[x]))
            g0 = x
            while g0 > lo and cross[g0 - 1] <= cross[x] + 0.1: g0 -= 1
            g1 = x
            while g1 < hi and cross[g1 + 1] <= cross[x] + 0.1: g1 += 1
            gs.append((int(g0 - win // 2), int(g1 + win // 2)))
        else:
            widths = np.diff([L] + [(g0 + g1) / 2 for g0, g1 in gs] + [R])
            if widths.min() > 0.6 * (R - L) / n: found.append((worst, n, gs))
    # three columns only if their gutters are about as clean as the best two-column one: in a page of two columns
    # the type of each column can thin out near where a third would split it, but it never clears as the gutter does
    if found:
        best = min(w for w, n, gs in found)
        for w, n, gs in found:
            if w <= best + 0.1: return gs, (L, R)
    return [], (L, R)


def xy_cut(img, box, gutters, hmin, out, lab=None, objs=None):
    """Split the body into slabs: at a column gutter wherever no type crosses it, and at every blank band across a
    region; a slab is a stretch of one column (or of type set across columns) with no blank band in it. Thin upright
    bits inside a gutter (what is left of a column rule) do not count as crossing it."""
    if lab is None:
        lab, n = ndi.label(img, np.ones((3, 3), bool)); objs = ndi.find_objects(lab)
    x0, y0, x1, y1 = box
    sub = img[y0:y1, x0:x1]
    r, c = np.flatnonzero(sub.any(1)), np.flatnonzero(sub.any(0))
    if not len(r): return
    x0, x1, y0, y1 = x0 + int(c[0]), x0 + int(c[-1]) + 1, y0 + int(r[0]), y0 + int(r[-1]) + 1
    for j, (g0, g1) in enumerate(gutters):
        def junk(i):
            sl = objs[i - 1]; h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
            return w <= 7 and h >= 2.5 * w and sl[1].start >= g0 - 2 and sl[1].stop <= g1 + 3
        # the cut: down the gutter's middle, or else the nearest clear place in the gutter (from 2026-12-15: on
        # rec-16-426, with the column rule taken out where it is printed, the gutter reaches from the left column's
        # type to the right column's, and its middle falls on the rule, where a letter touching the rule kept it)
        gm = (g0 + g1) // 2
        if not (x0 < gm - 3 and gm + 4 < x1): continue
        for gc in sorted(range(max(g0 + 3, x0 + 4), min(g1 - 3, x1 - 4)), key=lambda x: (abs(x - gm), x)):
            hit = np.unique(lab[y0:y1, gc - 3:gc + 4]); hit = hit[hit > 0]
            if all(junk(i) for i in hit):
                rest = gutters[:j] + gutters[j + 1:]           # each side lies wholly on one side of this gutter
                xy_cut(img, (x0, y0, gc, y1), rest, hmin, out, lab, objs)
                xy_cut(img, (gc, y0, x1, y1), rest, hmin, out, lab, objs); return
    gaps = [(a, b) for a, b in runs_of(~img[y0:y1, x0:x1].any(1)) if b - a >= hmin]
    if gaps:
        edges = [0] + [int(v) for g in gaps for v in g] + [y1 - y0]
        for a, b in zip(edges[0::2], edges[1::2]): xy_cut(img, (x0, y0 + a, x1, y0 + b), gutters, hmin, out, lab, objs)
        return
    out.append([x0, y0, x1, y1])


def hocr_lines(img, x_off, y_off):
    """tesseract's lines in a slab: [dict(box, baseline, x_size)] in page pixels."""
    out = subprocess.run(tess_args(4) + ["-c", "tessedit_create_hocr=1"], input=png_bytes(img), capture_output=True,
                         check=True, env=dict(os.environ, OMP_THREAD_LIMIT="1")).stdout.decode()
    found = []
    for m in re.finditer(r"class='ocr_(?:line|caption|header|textfloat)' id='[^']*' title=\"bbox (\d+) (\d+) (\d+) (\d+);"
                         r" baseline ([-\d.]+) ([-\d.]+); x_size ([\d.]+)", out):
        x0, y0, x1, y1 = (int(v) for v in m.groups()[:4])
        slope, off, xs = (float(v) for v in m.groups()[4:])
        found.append(dict(box=[x0 + x_off, y0 + y_off, x1 + x_off, y1 + y_off],
                          baseline=y1 + off + slope * (x1 - x0) / 2 + y_off, x_size=xs))
    return found


def refine_baseline(ink, b, x0, x1, reach=5):
    """The row nearest b where the ink falls off most sharply going down: the bottom of the letters' bodies."""
    b = int(round(b)); o = max(0, b - 40)
    p = ndi.uniform_filter1d(ink[o:b + 30, x0:x1].sum(1).astype(float), 2)
    best, by = None, b
    for y in range(b - reach, b + reach + 1):
        i = y - o
        if 4 <= i < len(p) - 5:
            d = p[i - 3:i + 1].mean() - p[i + 1:i + 5].mean()
            if best is None or d > best: best, by = d, y
    return by


def letter_heights(ink, b, x0, x1, tol=3):
    """Heights of the marks standing on baseline b between x0 and x1: (median of the lower 60% = x-height, median of all
    = capital height), in pixels; (None, None) with fewer than 2 marks."""
    o = max(0, b - 90)
    lab, n = ndi.label(ink[o:b + 5, max(0, x0):x1], np.ones((3, 3), bool))
    hs = [s[0].stop - s[0].start for s in ndi.find_objects(lab)
          if abs(s[0].stop - 1 + o - b) <= tol and s[1].stop - s[1].start >= 3 and s[0].stop - s[0].start >= 5]
    if len(hs) < 2: return None, None
    hs = np.array(hs, float)
    return float(np.median(hs[hs <= np.percentile(hs, 60)])), float(np.median(hs))


def regularize(lines):
    """Type set solid sits on an even grid: within a column, runs of lines of one size whose spacing is steady are fitted
    to a straight line and each baseline moved to it if it is within 3 pixels (scanner wobble)."""
    lines = sorted(lines, key=lambda l: l["baseline"])
    for l in lines: l["baseline_fit"] = float(l["baseline"])
    i = 0
    while i < len(lines):
        j = i + 1
        while j < len(lines) and abs(lines[j]["xh"] - lines[i]["xh"]) <= 0.15 * lines[i]["xh"]: j += 1
        run = lines[i:j]
        if len(run) >= 4:
            d = np.diff([l["baseline"] for l in run]); pitch = np.median(d)
            cuts = [0] + [q + 1 for q, v in enumerate(d) if abs(v - pitch) > 0.25 * pitch] + [len(run)]
            for a, b in zip(cuts, cuts[1:]):
                seg = run[a:b]
                if len(seg) < 4: continue
                y = np.array([l["baseline"] for l in seg], float); x = np.arange(len(seg)); keep = np.ones(len(seg), bool)
                for _ in range(3):
                    s, c = np.polyfit(x[keep], y[keep], 1); r = y - (c + s * x); keep = np.abs(r) <= 3
                for l, xx, rr in zip(seg, x, r):
                    if abs(rr) <= 3: l["baseline_fit"] = float(c + s * xx)
        i = j


def owners(text, slab, ls):
    """Give every mark in a slab to the line whose letter bodies it sits nearest: (label array of the slab,
    {line index: [mark numbers]}, [(slice, mark number) of the doubtful ones]). A mark is doubtful when it is the size of
    a letter and stands wholly under its line's baseline, deeper than the line's descenders, or has its foot well above
    the line's small letters: it may belong to a row tesseract boxed together with the line and did not read."""
    x0, y0, x1, y1 = slab
    lab, n = ndi.label(text[y0:y1, x0:x1], np.ones((3, 3), bool))
    centers = np.array([l["baseline_fit"] - 0.5 * max(l["xh"], 6) for l in ls])
    got, doubt = {j: [] for j in range(len(ls))}, []
    for i, s in enumerate(ndi.find_objects(lab), 1):
        top, bot = y0 + s[0].start, y0 + s[0].stop - 1
        cy = (top + bot) / 2
        j = int(np.argmin(np.abs(centers - cy)))
        xh, b = max(ls[j]["xh"], 6), ls[j]["baseline_fit"]
        if abs(centers[j] - cy) >= 1.8 * xh + 6: continue
        got[j].append(i)
        if bot - top + 1 >= 0.6 * xh and ((top > b and bot > b + 0.9 * xh) or bot < b - 0.8 * xh): doubt.append((s, i))
    return lab, got, doubt


def line_pixels(text, slab, ls):
    """Each line's own marks in a slab: [bool mask of the slab] in the order of ls. The rows between two lines are split
    halfway between the upper line's baseline and the lower line's x-height; a mark lying mostly (85%) on one side goes
    whole to that line, and a mark reaching well into both (a descender touching the capital below it) is cut there."""
    x0, y0, x1, y1 = slab
    sub = text[y0:y1, x0:x1]
    order = sorted(range(len(ls)), key=lambda j: ls[j]["baseline_fit"])
    bounds = np.array([(ls[a]["baseline_fit"] + ls[b]["baseline_fit"] - max(ls[b]["xh"], 6)) / 2 - y0
                       for a, b in zip(order, order[1:])])
    terr = np.searchsorted(bounds, np.arange(sub.shape[0]), side="right")       # each row's line, in baseline order
    lab, n = ndi.label(sub, np.ones((3, 3), bool))
    whole = np.full(n + 1, -1)
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        rr = np.nonzero(lab[sl] == i)[0] + sl[0].start
        cnt = np.bincount(terr[rr], minlength=len(ls))
        if cnt.max() >= 0.85 * len(rr): whole[i] = int(np.argmax(cnt))
    w = whole[lab]
    split = (lab > 0) & (w < 0)
    owner = np.where(split, terr[:, None], w)
    masks = [None] * len(ls)
    for t, j in enumerate(order): masks[j] = (lab > 0) & (owner == t)
    return masks


def layout(pdf, work):
    os.makedirs(work, exist_ok=True)
    raw = page_picture(pdf, work)
    H, W = raw.shape
    pw, ph = mediabox(pdf)
    k = W / pw
    if abs(k - 300 / 72) > 0.1: print(f"note: {k:.3f} pixels per point, not the usual {300 / 72:.3f}")
    ink = drop_frame(raw)
    rules, ink1, more = find_rules(pdf, ink, k, H / ph)
    text = remove_rules(ink1, more)
    clean = despeckle(text)
    xh0 = typical_xheight(clean)
    rows = np.flatnonzero(clean.sum(1) > 0)
    # the running head: above a long rule near the top, else the first band of type if it is near the top and alone
    tops = sorted((r for r in rules if r["kind"] == "h" and 20 <= r["box"][1] < 0.2 * H and r["box"][2] - r["box"][0] > 0.4 * W),
                  key=lambda r: r["box"][1])
    head_box = None
    if tops and (rows < tops[0]["box"][1]).any():
        hr = rows[rows < tops[0]["box"][1]]; head_box = [0, int(hr[0]), W, int(tops[0]["box"][1])]
    else:
        gaps = [(a, b) for a, b in runs_of(~clean[rows[0]:].any(1)) if b - a >= max(8, 0.6 * xh0)]
        if gaps:
            end = rows[0] + gaps[0][0]
            band = clean[rows[0]:end]; xs = np.flatnonzero(band.any(0))
            if rows[0] < 0.1 * H and end - rows[0] < 5 * xh0 and xs[-1] - xs[0] > 0.5 * W: head_box = [0, int(rows[0]), W, int(end)]
    body_top = head_box[3] + 1 if head_box else int(rows[0])
    gutters, (L, R) = find_gutters(clean, body_top, H, xh0)
    text = drop_margins(text, L, R, xh0)
    clean = despeckle(text)
    Image.fromarray(~text).save(os.path.join(work, "text.png"))
    names = {0: ["C"], 1: ["L", "R"], 2: ["L", "M", "R"]}[len(gutters)]
    edges = [L] + [v for g in gutters for v in g] + [R]
    cols = {nm: (edges[2 * i], edges[2 * i + 1]) for i, nm in enumerate(names)}
    slabs = []
    xy_cut(clean, (0, body_top, W, H), gutters, max(5, int(0.3 * xh0)), slabs)

    def label(s):
        hit = [nm for nm, (c0, c1) in cols.items() if min(s[2], c1) - max(s[0], c0) > 0.3 * min(s[2] - s[0], c1 - c0)]
        if len(hit) == 1: return hit[0]
        if len(hit) > 1: return "W"
        return min(cols, key=lambda nm: abs((s[0] + s[2]) / 2 - sum(cols[nm]) / 2))
    regions = ([dict(box=head_box, label="H")] if head_box else []) + [dict(box=s, label=label(s)) for s in slabs]
    # lines: tesseract finds them in each slab; lines on one baseline (pieces of a table row) are joined
    from concurrent.futures import ThreadPoolExecutor
    def find(reg):
        x0, y0, x1, y1 = reg["box"]; pad = 10
        return hocr_lines(np.pad(text[y0:y1, x0:x1], pad), x0 - pad, y0 - pad)
    with ThreadPoolExecutor(4) as ex: found_all = list(ex.map(find, regions))
    lines = []
    for reg, found in zip(regions, found_all):
        x0, y0, x1, y1 = reg["box"]
        found = sorted((f for f in found if f["box"][3] - f["box"][1] >= 5), key=lambda f: f["baseline"])
        merged = []
        for f in found:
            if merged and abs(f["baseline"] - merged[-1]["baseline"]) <= 0.35 * max(f["x_size"], 12):
                q = merged[-1]; q["box"] = [min(q["box"][0], f["box"][0]), min(q["box"][1], f["box"][1]),
                                            max(q["box"][2], f["box"][2]), max(q["box"][3], f["box"][3])]
                q["x_size"] = max(q["x_size"], f["x_size"])
            else: merged.append(dict(f))
        for f in merged:
            b = refine_baseline(text, f["baseline"], max(x0, f["box"][0]), min(x1, f["box"][2]) + 1)
            xh, caph = letter_heights(text, b, max(x0, f["box"][0]), min(x1, f["box"][2]) + 1)
            if xh is None: xh, caph = 0.45 * f["x_size"], 0.66 * f["x_size"]
            lines.append(dict(col=reg["label"], region_box=reg["box"], baseline=b, xh=round(xh, 1), caph=round(caph, 1),
                              found_by="tesseract"))
    # marks that no line holds become lines of their own (tesseract skips a lone dash, a row of dots, a short line)
    for reg in regions:
        ls = [l for l in lines if l["region_box"] is reg["box"]]
        for l in ls: l["baseline_fit"] = float(l["baseline"])
        x0, y0, x1, y1 = reg["box"]
        lab, n = ndi.label(text[y0:y1, x0:x1], np.ones((3, 3), bool))
        taken = set()
        if ls:
            _, got, doubt = owners(text, reg["box"], ls)
            taken = {i for v in got.values() for i in v}
            # a whole row of doubtful letters is a row tesseract boxed together with a line and did not read (from
            # 2026-12-15: rec-16-1217's vote list lost two rows of names so); so is a word's worth of letters
            # standing close together on one line, at least three x-heights of ink across (from 2026-12-15: on
            # rec-16-2389 the last line of a paragraph, "proceed.", its letters run together into one mark, was boxed
            # with the line under it and left out); a few letters apart are only broken ones
            rows = []
            for s, i in sorted(doubt, key=lambda t: t[0][0].stop):
                if rows and abs(s[0].stop - 1 - rows[-1][0]) <= 0.6 * xh0: rows[-1][1].append((s, i))
                else: rows.append([s[0].stop - 1, [(s, i)]])
            for _, ms in rows:
                if len(ms) >= 8 and max(s[1].stop for s, _ in ms) - min(s[1].start for s, _ in ms) >= 0.3 * (x1 - x0):
                    taken -= {i for _, i in ms}; continue
                words = []
                for s, i in sorted(ms, key=lambda t: t[0][1].start):
                    if words and s[1].start - words[-1][0] <= 2 * xh0:
                        words[-1][0] = max(words[-1][0], s[1].stop); words[-1][1].append((s, i))
                    else: words.append([s[1].stop, [(s, i)]])
                for _, g in words:
                    if sum(s[1].stop - s[1].start for s, _ in g) >= 3 * xh0: taken -= {i for _, i in g}
        area = np.bincount(lab.ravel(), minlength=n + 1)
        left = [(s, i) for i, s in enumerate(ndi.find_objects(lab), 1) if i not in taken and area[i] >= 12]
        left.sort(key=lambda t: t[0][0].stop)
        groups = []
        for s, i in left:
            bot = y0 + s[0].stop - 1
            if groups and abs(bot - groups[-1][0]) <= 0.6 * xh0: groups[-1][1].append(s)
            else: groups.append([bot, [s]])
        for bot, ss in groups:
            tot = sum(area[i] for s_, i in left if s_ in ss)
            if tot < 60 or not any(s[0].stop - s[0].start >= 0.5 * xh0 or s[1].stop - s[1].start >= 2 * xh0 for s in ss): continue
            b = int(np.median([y0 + s[0].stop - 1 for s in ss]))
            gx0, gx1 = x0 + min(s[1].start for s in ss), x0 + max(s[1].stop for s in ss)
            # the bottom of the letters' bodies, as for tesseract's lines: the middle of the marks' feet is pulled
            # down by a descender among few marks (from 2026-12-15: rec-16-2389's "proceed.", whose other letters
            # run together into one mark, stood 3 pixels low)
            b = refine_baseline(text, b, gx0, gx1)
            xh, caph = letter_heights(text, b, gx0, gx1, tol=4)
            hs = [s[0].stop - s[0].start for s in ss]
            lines.append(dict(col=reg["label"], region_box=reg["box"], baseline=b, xh=round(xh or float(np.median(hs)), 1),
                              caph=round(caph or float(max(hs)), 1), found_by="marks no line held"))
    for nm in set(l["col"] for l in lines):
        regularize([l for l in lines if l["col"] == nm])
    # ids: H (or H1, H2 …) for the running head, then each column's lines down the page, then lines set across columns
    lines.sort(key=lambda l: (l["col"] != "H", l["col"], l["baseline_fit"], l["region_box"][0]))
    count = {}
    nh = sum(l["col"] == "H" for l in lines)
    for l in lines:
        c = l["col"]; count[c] = count.get(c, 0) + 1
        l["id"] = ("H" if nh == 1 else f"H{count[c]}") if c == "H" else f"{c}{count[c]:02d}"
    # each line's box: from the marks it holds (specks under 12 pixels left out)
    for reg in regions:
        ls = [l for l in lines if l["region_box"] is reg["box"]]
        if not ls: continue
        x0, y0 = reg["box"][0], reg["box"][1]
        for l, m in zip(ls, line_pixels(text, reg["box"], ls)):
            m = despeckle(m, 12) if m.sum() > 40 else m
            cc = np.flatnonzero(m.any(0))
            b = int(round(l["baseline_fit"])); up, down = int(round(2.05 * l["xh"])), int(round(0.8 * l["xh"]))
            if l["caph"] and l["caph"] > 1.5 * l["xh"]: up = max(up, int(round(1.25 * l["caph"])))
            l["box"] = [x0 + int(cc[0]), b - up, x0 + int(cc[-1]), b + down] if len(cc) else \
                       [reg["box"][0], b - up, reg["box"][2], b + down]
    order = ["H"] + names + ["W"]
    lines.sort(key=lambda l: (order.index(l["col"]), l["baseline_fit"], l["box"][0]))
    out = dict(pdf=os.path.abspath(pdf), page_pt=[pw, ph], px_per_pt=k, size_px=[W, H], columns=cols, column_names=names,
               gutters=gutters, regions=regions, rules=rules, lines=lines, xh_body=xh0,
               notes=[f"{sum(l['found_by'] != 'tesseract' for l in lines)} line(s) made from marks tesseract skipped"])
    for l in out["lines"]: l["region_box"] = list(l["region_box"])
    json.dump(out, open(os.path.join(work, "lines.json"), "w"), indent=1)
    strips(work, out, raw)
    overview(work, out, raw)
    per = {nm: sum(l["col"] == nm for l in lines) for nm in order}
    print(f"{len(names)} column(s) {names}; slabs {len(slabs)}; lines {per}; rules {len(rules)} "
          f"({sum(r['src'] == 'govinfo' for r in rules)} drawn by govinfo); {out['notes'][0]}")


def items_of(lay):
    """All the lines, in reading order: the running head, each column down the page, then lines set across columns."""
    return lay["lines"]


def overview(work, lay, raw, scale=0.5):
    """The page with every slab, rule and line boxed and named, to check at a glance that the lines were found."""
    im = Image.fromarray((~raw).astype(np.uint8) * 255).convert("RGB")
    d = ImageDraw.Draw(im); font = ImageFont.truetype(FONT_LABEL, 20)
    for r in lay["regions"]: d.rectangle(r["box"], outline=(170, 170, 255), width=2)
    for r in lay["rules"]: d.rectangle(r["box"], outline=(0, 170, 0), width=5)
    for l in items_of(lay):
        col = (210, 0, 0) if l["found_by"] == "tesseract" else (255, 120, 0)
        d.rectangle(l["box"], outline=col, width=2)
        d.text((l["box"][0] - 3, l["box"][1] + 2), l["id"], font=font, fill=(0, 90, 220), anchor="rt")
    im.resize((int(im.width * scale), int(im.height * scale))).save(os.path.join(work, "layout.png"))


def strips(work, lay, raw, per=10):
    """Pictures of the lines, `per` lines of one column to a picture, each labelled with its id, for reading by eye
    (from govinfo's grey scan where there is one: see view_picture)."""
    font = ImageFont.truetype(FONT_LABEL, 22)
    view = view_picture(work, raw.shape)
    d = os.path.join(work, "strips"); os.makedirs(d, exist_ok=True)
    for f in os.listdir(d): os.remove(os.path.join(d, f))
    groups, cur = [], []
    for l in lay["lines"]:
        if cur and (l["col"] != cur[-1]["col"] or len(cur) == per): groups.append(cur); cur = []
        cur.append(l)
    if cur: groups.append(cur)
    for gi, group in enumerate(groups):
        x0 = max(0, min(l["box"][0] for l in group) - 8); x1 = max(l["box"][2] for l in group) + 8
        pieces = [(l["id"], view[max(0, l["box"][1] - 3):l["box"][3] + 3, x0:x1]) for l in group]
        wmax = max(p.shape[1] for _, p in pieces) + 90
        sheet = Image.new("L", (wmax, sum(p.shape[0] + 10 for _, p in pieces)), 255); dr = ImageDraw.Draw(sheet); y = 0
        for lid, p in pieces:
            dr.text((4, y + max(0, p.shape[0] // 2 - 12)), lid, font=font, fill=0)
            sheet.paste(Image.fromarray(p), (90, y)); y += p.shape[0] + 10
        sheet.save(os.path.join(d, f"strip_{gi:02d}_{group[0]['id']}.png"))


# ---------------------------------------------------------------- ocr
def load_ink(work, name):
    return ~np.array(Image.open(os.path.join(work, name)))


def not_text(t):
    """A line the reader marked as holding no type: {omit: …}, a mark that is not print, or {rule: …}, a short printed
    rule (from 2026-12-15), which build draws as a rule (reader_rules). Neither is read, measured, set or checked as
    words; a rule is print, so it counts in the printed extent."""
    return t.startswith("{omit") or t.startswith("{rule")


def reader_rules(lay, final, ink):
    """Rules the reader marked (from 2026-12-15): a line read as {rule: …} is a short printed rule. On rec-18-2552 the
    short rules over "NOMINATIONS." and "CONFIRMATIONS." are 96 pixels long, shorter than image_rules takes a rule to
    be (120), and govinfo drew neither, so layout made each a line of its own. The long thin marks in the line's box,
    joined, become a rule found in the scan, which settle_rules draws along its middle as thick as it is printed."""
    out = []
    for l in items_of(lay):
        if not final.get(l["id"], "").startswith("{rule"): continue
        x0, y0, x1, y1 = l["box"]; pad = 6
        bx, by = max(0, x0 - pad), max(0, y0 - pad)
        sub = ink[by:y1 + pad + 1, bx:x1 + pad + 1]
        lab = ndi.label(sub, np.ones((3, 3), bool))[0]
        parts = []
        for sl in ndi.find_objects(lab):
            h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
            if w >= 20 and w >= 3 * h: parts.append([sl[1].start, sl[0].start, sl[1].stop - 1, sl[0].stop - 1])
        if not parts: sys.exit(f"{l['id']} is read as a rule, but its box holds no long thin mark")
        out.append(dict(kind="h", src="scan", box=[bx + min(q[0] for q in parts), by + min(q[1] for q in parts),
                                                   bx + max(q[2] for q in parts), by + max(q[3] for q in parts)]))
    return out


def line_masks(lay, text):
    """Each line's own marks (every mark in a slab goes to the line whose letter bodies it sits nearest), so a line's
    picture holds its own ascenders and descenders and none of its neighbours'. {id: (y0, x0, mask)}"""
    out, by = {}, {}
    for l in lay["lines"]: by.setdefault(tuple(l["region_box"]), []).append(l)
    for box, ls in by.items():
        for l, m in zip(ls, line_pixels(text, list(box), ls)):
            ys = np.flatnonzero(m.any(1))
            out[l["id"]] = (box[1] + int(ys[0]), box[0], m[ys[0]:ys[-1] + 1]) if len(ys) else (box[1], box[0], m[:0])
    return out


def tess_words(mask, pad=12):
    """tesseract's reading of one line picture: [(word, conf, (x0, y0, x1, y1))] in the picture's own pixels."""
    out = subprocess.run(tess_args(7) + ["-c", "tessedit_create_tsv=1"], input=png_bytes(np.pad(mask, pad)),
                         capture_output=True, check=True, env=dict(os.environ, OMP_THREAD_LIMIT="1")).stdout.decode()
    words = []
    for r in csv.DictReader(io.StringIO(out), delimiter="\t", quoting=csv.QUOTE_NONE):
        if r["level"] == "5" and r["text"].strip():
            x, y, w, h = (int(r[k_]) for k_ in ("left", "top", "width", "height"))
            words.append((r["text"], float(r["conf"]), (x - pad, y - pad, x + w - pad, y + h - pad)))
    return words


def gov_fit(words, lay, tess):
    """How govinfo's hidden text lies on the scan: x and y each scaled and shifted, fitted to the words that it and
    tesseract read alike (four letters or more, one such word near the other). On rec-16-397 the hidden text came out
    half a percent larger than the scan, 16 pixels low at the foot of the page, and its words had gone to the line
    below (until 2026-12-15 the scale came from the crop box, see mediabox; pdftotext still measures from the crop
    box's corner, so a shift remains). Returns (ax, bx, ay, by): x' = ax x + bx, y' = ay y + by."""
    L = {l["id"]: l for l in items_of(lay)}
    tw = [(key(t).lower(), b, lid) for lid, ws in tess.items() for t, c, b in ws if len(t) >= 4]
    px, py = [], []
    for w, (x0, y0, x1, y1) in words:
        if len(w) < 4 or not any(ch.isalpha() for ch in w): continue
        bl = y1 - 0.2 * (y1 - y0); kw = key(w).lower()
        c = [(b, lid) for t, b, lid in tw if t == kw and abs(b[0] - x0) < 60 and abs(b[3] - bl) < 150]
        if len(c) != 1: continue
        b, lid = c[0]
        px += [(x0, b[0]), (x1, b[2])]; py.append((bl, L[lid]["baseline_fit"]))
    def fit(pairs):
        if len(pairs) < 20: return 1.0, 0.0
        a = np.array(pairs, float); keep = np.ones(len(a), bool)
        for _ in range(3):
            m, c = np.polyfit(a[keep, 0], a[keep, 1], 1)
            r = np.abs(a[:, 1] - (m * a[:, 0] + c)); keep = r <= max(4.0, 3 * float(np.median(r[keep])))
        return float(m), float(c)
    ax, bx = fit(px); ay, by = fit(py)
    if not (0.97 < ax < 1.03 and 0.97 < ay < 1.03): return 1.0, 0.0, 1.0, 0.0
    return ax, bx, ay, by


def govinfo_words(pdf, lay, tess=None):
    """govinfo's hidden text, word by word with its box, given to the line it sits on. With tesseract's words (tess:
    {line id: [(word, conf, box)]}) the boxes are first moved onto the scan by gov_fit."""
    out = subprocess.run(["pdftotext", "-bbox", pdf, "-"], capture_output=True, text=True, check=True).stdout
    page1 = out.split("</page>")[0]
    k = lay["px_per_pt"]
    words = []
    for m in re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', page1):
        words.append((html.unescape(m.group(5)), tuple(float(v) * k for v in m.groups()[:4])))
    if tess:
        ax, bx, ay, by = gov_fit(words, lay, tess)
        words = [(w, (ax * x0 + bx, ay * y0 + by, ax * x1 + bx, ay * y1 + by)) for w, (x0, y0, x1, y1) in words]
    per = {l["id"]: [] for l in items_of(lay)}
    for w, (x0, y0, x1, y1) in words:
        cx = (x0 + x1) / 2
        bl = y1 - 0.2 * (y1 - y0)                      # the boxes run from the font's top to its bottom
        best = None
        for l in items_of(lay):
            rx0, ry0, rx1, ry1 = l["region_box"]
            if not (rx0 - 6 <= cx <= rx1 + 6 and ry0 - 20 <= bl <= ry1 + 20): continue
            dd = abs(l["baseline_fit"] - bl)
            if dd < max(20, 1.3 * max(l["xh"], 8)) and (best is None or dd < best[0]): best = (dd, l["id"])
        if best: per[best[1]].append((w, (x0, y0, x1, y1)))
    for v in per.values(): v.sort(key=lambda t: t[1][0])
    return per


def ocr(work):
    from concurrent.futures import ThreadPoolExecutor
    lay = json.load(open(os.path.join(work, "lines.json")))
    text = load_ink(work, "text.png")
    masks = line_masks(lay, text)
    def read(l):
        y0, x0, m = masks[l["id"]]
        return [(w, c, (b[0] + x0, b[1] + y0, b[2] + x0, b[3] + y0)) for w, c, b in tess_words(m)] if m.any() else []
    with ThreadPoolExecutor(4) as ex: tw = list(ex.map(read, items_of(lay)))
    gov = govinfo_words(lay["pdf"], lay, {l["id"]: t for l, t in zip(items_of(lay), tw)})
    res = {l["id"]: dict(tess=t, gov=gov[l["id"]]) for l, t in zip(items_of(lay), tw)}
    json.dump(res, open(os.path.join(work, "ocr.json"), "w"), indent=0)
    print(f"read {len(res)} lines; tesseract words {sum(len(v['tess']) for v in res.values())}, "
          f"govinfo words {sum(len(v['gov']) for v in res.values())}")


def machine(work):
    """work/machine.txt from tesseract's reading alone (layout tests only: never publish a page built from it)."""
    o = json.load(open(os.path.join(work, "ocr.json")))
    lay = json.load(open(os.path.join(work, "lines.json")))
    with open(os.path.join(work, "machine.txt"), "w", encoding="utf-8") as fh:
        for l in items_of(lay):
            t = " ".join(w[0] for w in o[l["id"]]["tess"]).replace("\t", " ").replace("{", "(").replace("}", ")")
            fh.write(f"{l['id']}\t{t or '?'}\n")


# ---------------------------------------------------------------- compare
MARKUP = re.compile(r"\{(sc|i|b|bi):([^}]*)\}")


def plain(text):
    """A line's text without the style markup."""
    return MARKUP.sub(lambda m: m.group(2), text)


def tokens(text):
    return plain(text).replace(" | ", " ").split()


def key(tok):
    """For comparing readings only: one kind of dash and of quote mark."""
    t = tok.replace("—", "-").replace("–", "-")
    for q in ("“", "”", "``", "''", "„"): t = t.replace(q, '"')
    for q in ("‘", "’", "`"): t = t.replace(q, "'")
    return t


def align(a, b):
    """For each token of a, the index of the token of b it lines up with (or None)."""
    sm = difflib.SequenceMatcher(None, [key(x) for x in a], [key(x) for x in b], autojunk=False)
    out = [None] * len(a)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal" or (op == "replace" and i2 - i1 == j2 - j1):
            for d in range(i2 - i1): out[i1 + d] = j1 + d
        elif op == "replace":                       # uneven: pair the first ones by position, as far as they go
            for d in range(min(i2 - i1, j2 - j1)): out[i1 + d] = j1 + d
    return out


def read_lines(path):
    out = {}
    for ln in open(path, encoding="utf-8"):
        if ln.strip():
            lid, text = ln.rstrip("\n").split("\t", 1); out[lid] = text
    return out


ABBREV = {"Mr.", "Mrs.", "Ms.", "Messrs.", "No.", "no.", "Nos.", "Dr.", "St.", "Jr.", "Sr.", "Co.", "vs.", "v.", "Sec.",
          "sec.", "Stat.", "U.S.", "S.", "H.R.", "H.", "Res.", "Con.", "J.", "pp.", "p.", "Rept.", "Doc.", "Cong.",
          "Rec.", "ch.", "Ch.", "art.", "Art.", "cl.", "par.", "vol.", "Vol.", "et", "al.", "etc.", "i.e.", "e.g.",
          "Jan.", "Feb.", "Mar.", "Apr.", "Aug.", "Sept.", "Oct.", "Nov.", "Dec.", "a.", "b.", "c.", "d."}
SPEAKER = re.compile(r"^(Mr\.|Mrs\.|Ms\.|Senator|The)$")


def sense_checks(lay, text_by_id):
    """Places where the reading, as read, does not make sense as printed English: each [(line id, token index, why)]."""
    order = [l for l in lay["lines"] if l["col"] != "H"]
    toks = []                                   # (line id, index, token, line object)
    for l in order:
        if not_text(text_by_id.get(l["id"], "")): continue
        for i, t in enumerate(tokens(text_by_id.get(l["id"], ""))): toks.append((l["id"], i, t, l))
    out = []
    starts = set()                              # lines that begin a paragraph: indented, after a line that stops short
    edge = {}
    for c in set(l["col"] for l in order):
        xs0 = [l["box"][0] for l in order if l["col"] == c]; xs1 = [l["box"][2] for l in order if l["col"] == c]
        edge[c] = (np.percentile(xs0, 25), np.percentile(xs1, 75))
    for a, b in zip(order, order[1:]):
        if b["col"] == a["col"] and b["box"][0] - edge[b["col"]][0] > 1.2 * b["xh"] and a["box"][2] < edge[a["col"]][1] - 2 * a["xh"]:
            starts.add(b["id"])
    for j, (lid, i, t, l) in enumerate(toks):
        nxt = toks[j + 1] if j + 1 < len(toks) else None
        nt = nxt[2].lstrip("“\"'(‘[") if nxt else ""
        if t.endswith(",") and nt[:1].isupper() and nt not in ("I",) and not nt[:2].isupper() and nxt and nxt[0] in starts:
            out.append((lid, i, "a comma, then a new paragraph"))
        if t.endswith(".") and t not in ABBREV and nt[:1].islower() and not re.fullmatch(r"[a-z]\.|[A-Z]\.", t):
            out.append((lid, i, "a period, then a small letter"))
        last_on_line = nxt is None or nxt[0] != lid
        if last_on_line and nxt is not None and nxt[0] in starts and not re.search(r"[.?!:—”\")\]—;-]$", t):
            out.append((lid, i, "the paragraph ends with no stop"))
        if i == 0 and SPEAKER.match(t) and lid in starts:          # Mr. SHERMAN.  The PRESIDING OFFICER.
            q, last = j + 1, None
            while q < len(toks) and toks[q][0] == lid and (re.fullmatch(r"[A-Z][A-Z'\-]+[.,:]?", toks[q][2])
                                                           or toks[q][2] in ("and", "Mr.", "Mrs.", "Ms.", "of", "pro", "tempore.", "tempore")):
                last = toks[q]; q += 1
            if last and not last[2].endswith((".", ":")): out.append((lid, last[1], "a speaker's name with no period"))
    # brackets and quotation marks, over the whole page
    depth = 0
    for lid, i, t, l in toks:
        depth += t.count("(") - t.count(")")
        if depth < 0: out.append((lid, i, "a closing bracket with no opening one")); depth = 0
    if depth > 0: out.append((toks[-1][0], toks[-1][1], f"{depth} bracket(s) never closed on this page"))
    return out


def compare(work, full=False):
    """Flags for a close look in the enlarged scan, and the sheets that show them. The lean rules (the default): a word
    is looked at unless my reading and govinfo's text agree on it exactly (two independent readings that agree: the
    double-keying standard) or all three readings agree; numbers and words I marked unsure are looked at unless all
    three agree; sense checks always. Words a machine reading has that my reading lacks are looked at too. full=True
    (`compare <work> --full`): every flag of the first version, double-keyed words included."""
    from spellchecker import SpellChecker
    sp = SpellChecker()
    lay = json.load(open(os.path.join(work, "lines.json")))
    o = json.load(open(os.path.join(work, "ocr.json")))
    mine = read_lines(os.path.join(work, "mine.txt"))
    ids = [l["id"] for l in items_of(lay)]
    missing = [i for i in ids if i not in mine]; extra = [i for i in mine if i not in ids]
    if missing or extra: sys.exit(f"mine.txt does not match the lines: missing {missing}, unknown {extra}")
    unsure = json.load(open(os.path.join(work, "mine_unsure.json"))) if os.path.exists(os.path.join(work, "mine_unsure.json")) else {}
    flags, stats = [], dict(words=0, all3=0, two=0, alone=0, double_keyed=0, missed=0, lean=not full)
    sense = {}
    for lid, i, why in sense_checks(lay, mine): sense.setdefault((lid, i), []).append(why)
    edge = lambda s_: (re.match(r"[^A-Za-z0-9]*", key(s_)).group(0), re.search(r"[^A-Za-z0-9]*$", key(s_)).group(0))
    only = lambda s_: re.sub(r"[^A-Za-z0-9]", "", s_)
    for lid in ids:
        if not_text(mine[lid]): continue                    # not print, or a rule: nothing to read
        toks = tokens(mine[lid])
        tt = [w[0] for w in o[lid]["tess"]]; gg = [w[0] for w in o[lid]["gov"]]
        at, ag = align(toks, tt), align(toks, gg)
        for i, t in enumerate(toks):
            T = tt[at[i]] if at[i] is not None else None
            G = gg[ag[i]] if ag[i] is not None else None
            st, sg = T is not None and key(T) == key(t), G is not None and key(G) == key(t)
            stats["words"] += 1
            agree = "all3" if st and sg else "two" if st or sg else "alone"
            stats[agree] += 1
            why = []
            if agree == "alone": why.append("neither machine reading agrees")
            if re.search(r"\d", t): why.append("number")
            parts = [p for p in re.split(r"[-—]", re.sub(r"[^A-Za-z\-—]", "", t)) if p]
            if agree != "all3" and any(p.lower() not in sp for p in parts): why.append("not in the word list")
            if t in unsure.get(lid, []): why.append("I was unsure")
            if agree != "all3" and any(X is not None and key(X) != key(t) and (edge(X) != edge(t) or only(X) == only(t))
                                       for X in (T, G)):
                why.append("the readings differ in punctuation")
            if agree == "two":
                dis = G if st else T
                if dis is not None:
                    a_, b_ = only(dis), only(t)
                    if a_ != b_ and a_.lower() == b_.lower(): why.append("the readings differ only in capital letters")
                    dl, ml = re.sub(r"[^a-z]", "", dis.lower()), re.sub(r"[^a-z]", "", t.lower())
                    if re.fullmatch(r"[A-Za-z.,;:?!'\"()\[\]\-—’“”]+", dis) and len(dl) >= 2 and dl != ml and dl in sp:
                        why.append("the other machine reading is a different word")
            why += [f"sense: {w}" for w in sense.get((lid, i), [])]
            if why and not full and not (agree == "alone" or (agree == "two" and not sg)
                                         or any(w_.startswith("sense:") for w_ in why)
                                         or (agree != "all3" and ("number" in why or "I was unsure" in why))):
                stats["double_keyed"] += 1; why = []          # mine and govinfo agree exactly (or all three do)
            if why:
                box = None
                if at[i] is not None: box = o[lid]["tess"][at[i]][2]
                elif ag[i] is not None: box = o[lid]["gov"][ag[i]][1]
                flags.append(dict(line=lid, n=i, mine=t, tess=T, gov=G, why=why, box=box))
        flags += missed_words(lid, toks, o[lid], at, ag, stats)
    json.dump(dict(stats=stats, flags=flags), open(os.path.join(work, "flags.json"), "w"), indent=1, ensure_ascii=False)
    print(stats, "close looks needed:", len(flags))
    sheets(work, lay, flags)


def missed_words(lid, toks, ol, at, ag, stats):
    """Words a machine reading has where my reading has none (the comparison above goes through my words only, so a
    word I skipped would not show there): govinfo's, any with a letter or digit; tesseract's, any read with some
    confidence (shorter than 3 letters or digits: with more); not a piece of my word just before or after it (a machine reading often splits a
    word). Each is a flag at the place it would go (n: the index of my next word)."""
    out = {}
    for src, ws, amap in (("govinfo", ol["gov"], ag), ("tesseract", ol["tess"], at)):
        used = {j for j in amap if j is not None}
        for j, w in enumerate(ws):
            if j in used: continue
            al = re.sub(r"[^A-Za-z0-9]", "", w[0])
            if src == "govinfo" and not al: continue
            if src == "tesseract" and (len(al) < 3 and w[1] < 70 or w[1] < 50): continue
            before = [i for i, m_ in enumerate(amap) if m_ is not None and m_ < j]
            n = before[-1] + 1 if before else 0
            near = [re.sub(r"[^A-Za-z0-9]", "", x).lower() for x in toks[max(n - 1, 0):n + 1]]
            if any(al.lower() in x and len(al) < len(x) for x in near): continue     # a piece of a word beside it
            box = w[1] if src == "govinfo" else w[2]
            f = out.setdefault((n, key(w[0])), dict(line=lid, n=n, mine=toks[n] if n < len(toks) else None, tess=None,
                                                    gov=None, why=[], box=box, missed=w[0]))
            f["gov" if src == "govinfo" else "tess"] = w[0]
            f["why"].append(f"{src} has a word here that my reading lacks")
    stats["missed"] += len(out)
    return list(out.values())


SHORT = {"neither machine reading agrees": "neither agrees", "the readings differ in punctuation": "punct.",
         "I was unsure": "unsure", "not in the word list": "not a word", "number": "number",
         "the other machine reading is a different word": "other is a word",
         "the readings differ only in capital letters": "capitals", "govinfo has a word here that my reading lacks": "govinfo",
         "tesseract has a word here that my reading lacks": "tesseract"}


def sheets(work, lay, flags, per=12, nums=None, out="sheets"):
    """Contact sheets: each flagged word in the scan (govinfo's grey scan where there is one), enlarged, with the three
    readings above it; as many to a row as fit."""
    view = view_picture(work)
    byid = {l["id"]: l for l in items_of(lay)}
    font = ImageFont.truetype(FONT_LABEL, 19)
    d = os.path.join(work, out); os.makedirs(d, exist_ok=True)
    for f in os.listdir(d): os.remove(os.path.join(d, f))
    Wd = 1120
    for n in range(0, len(flags), per):
        ents = []
        for j, f in enumerate(flags[n:n + per], n + 1):
            if nums: j = nums[j - 1]
            l = byid[f["line"]]; b = int(round(l["baseline_fit"])); xh = max(l["xh"], 8)
            if f["box"]: x0, x1 = int(f["box"][0]) - 45, int(f["box"][2]) + 45
            else: x0, x1 = l["box"][0], l["box"][2]
            y0, y1 = b - int(2.4 * xh), b + int(0.9 * xh)
            crop = view[max(0, y0):y1, max(0, x0):x1]
            im = Image.fromarray(crop).resize((crop.shape[1] * 2, crop.shape[0] * 2), Image.BICUBIC)
            why = ", ".join(SHORT.get(w, w) for w in f["why"])
            if f.get("missed"):
                l1 = f"#{j} {f['line']}  MISSED? ({why} has it)"
                l2 = f"{f['missed']!r} before my word {f['n']}: {f['mine']}"
            else:
                l1 = f"#{j} {f['line']}  ({why})"
                l2 = f"mine: {f['mine']}   tess: {f['tess']}   gov: {f['gov']}"
            w = max(im.width, font.getlength(l1), font.getlength(l2)) + 10
            e = Image.new("RGB", (int(min(w, Wd - 20)), im.height + 52), "white"); dr = ImageDraw.Draw(e)
            dr.text((0, 0), l1, font=font, fill=(160, 30, 0)); dr.text((0, 23), l2, font=font, fill=(30, 30, 140))
            e.paste(im, (0, 48)); ents.append(e)
        rows = [[]]                                       # in order, as many to a row as fit
        for e in ents:
            if rows[-1] and sum(x.width + 24 for x in rows[-1]) + e.width > Wd - 20: rows.append([])
            rows[-1].append(e)
        Hh = sum(max(e.height for e in r) + 14 for r in rows) + 10
        sheet = Image.new("RGB", (Wd, Hh), "white"); dr = ImageDraw.Draw(sheet); y = 6
        for r in rows:
            x = 10
            for e in r: sheet.paste(e, (x, y)); x += e.width + 24
            y += max(e.height for e in r) + 14
            dr.line([(10, y - 7), (Wd - 10, y - 7)], fill=(225, 225, 225), width=1)
        sheet.save(os.path.join(d, f"sheet_{n // per + 1:02d}.png"))


# ---------------------------------------------------------------- decide
KINDS = {   # what I write in decisions.txt: (the kind recorded, the basis given when I add no note)
    "seen": ("seen", "seen in the enlarged scan"),
    "gov": ("supplied_from_govinfo", "not visible in this black-and-white scan; govinfo's own text has it, and the sentence needs it"),
    "faint": ("faint", "faint in the scan; what shows agrees with this reading"),
    "damaged": ("damaged", None),
    "context": ("comma_or_period_by_context", "the mark is unclear in this scan (a comma that loses its tail looks like a dot): "
                "the sentence settles it, with govinfo's text"),
    "govextra": ("gov_extra_left_out", "govinfo's text has a mark here; the enlarged scan shows none and the sentence has no "
                 "place for one: left out"),
    "fix": ("changed_from_my_reading", "the enlarged scan shows my first reading was wrong here"),
    "add": ("added_missed_word", "the enlarged scan shows a word here that my first reading left out"),
}
NOT_THERE = "the enlarged scan shows no such word here: my reading stands"


def raw_tokens(raw):
    """A line's tokens (as tokens() gives them) with their places in the line as written, style marks and all:
    [(start, end, token)], and for each letter of the plain text, its place in the written line."""
    pos, i = [], 0
    for m in MARKUP.finditer(raw):
        pos += list(range(i, m.start())) + list(range(m.start(2), m.end(2))); i = m.end()
    pos += list(range(i, len(raw)))
    p = "".join(raw[k] for k in pos)
    assert p == plain(raw)
    q = p.replace(" | ", "   ")
    toks = [(m.start(), m.end(), m.group()) for m in re.finditer(r"\S+", q)]
    assert [t for _, _, t in toks] == tokens(raw), raw
    return toks, pos


def edit_line(raw, edits):
    """Apply edits {index: new text} (replace my word; '' takes it out) and inserts {index: text} (a word before my
    word at that index, or at the end) to one line as written, changing only the letters that differ, so style marks
    stay where they were. Raises ValueError where that cannot be done safely (then edit final.txt by hand)."""
    reps, ins = edits
    toks, pos = raw_tokens(raw)
    want = [t for _, _, t in toks]
    out = raw
    for i in sorted(set(reps) | set(ins), reverse=True):
        if i in reps and i < len(toks):
            s0, e0, old = toks[i]; new = reps[i]
            if new == "":
                r0, r1 = pos[s0], pos[e0 - 1] + 1
                if raw[r0:r1] != old: raise ValueError(f"word {i} ({old}) has a style mark: take it out by hand")
                if r0 > 0 and out[r0 - 1] == " ": r0 -= 1
                elif r1 < len(out) and out[r1] == " ": r1 += 1
                out = out[:r0] + out[r1:]
            else:
                a = len(os.path.commonprefix([old, new]))
                b = len(os.path.commonprefix([old[a:][::-1], new[a:][::-1]]))
                om, nm = (s0 + a, e0 - b), new[a:len(new) - b]
                if om[1] > om[0]:
                    r0, r1 = pos[om[0]], pos[om[1] - 1] + 1
                    if r1 - r0 != om[1] - om[0]: raise ValueError(f"word {i} ({old} to {new}) crosses a style mark: edit by hand")
                else:
                    r0 = r1 = pos[om[0] - 1] + 1 if om[0] > s0 else pos[om[0]]
                out = out[:r0] + nm + out[r1:]
        if i in ins:
            if i < len(toks):
                r0 = pos[toks[i][0]]
                while r0 > 0 and not out[r0 - 1].isspace(): r0 -= 1
                out = out[:r0] + ins[i] + " " + out[r0:]
            else:
                out = out.rstrip() + " " + ins[i]
    for i in sorted(set(reps) | set(ins), reverse=True):
        if i in reps and i < len(want):
            if reps[i] == "": del want[i]
            else: want[i:i + 1] = reps[i].split()
        if i in ins: want[i:i] = ins[i].split()
    if tokens(out) != want: raise ValueError(f"the edit gave {tokens(out)}, not {want}: edit by hand")
    return out


def decide(work):
    """decisions.txt, written after looking at every flag sheet, into decisions.json and final.txt. One line per
    flag that is not simply 'seen' as I read it, then 'rest seen':
        <flag number> <kind> [=<the word as it stands in the scan>] [-- <what was seen>]
        <first>-<last> <kind> [-- <what was seen>]          several flags alike
        <line>:<word number> fix|add =<text> [-- <note>]   a word with no flag: fix it, or add a word before it
        rest seen                                          every other flag: as I read it
    kinds: seen, gov, faint, damaged (a note is needed), context, govextra, fix (=new word), add (=word left out).
    '=(none)' takes my word out. A MISSED? flag is 'seen' when the scan has no such word, 'add' when it has."""
    lay = json.load(open(os.path.join(work, "lines.json")))
    fl = json.load(open(os.path.join(work, "flags.json")))["flags"]
    mine = read_lines(os.path.join(work, "mine.txt"))
    src = open(os.path.join(work, "decisions.txt"), encoding="utf-8").read()
    chosen, extras, rest, probs = {}, [], None, []
    for ln in src.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"): continue
        body, _, note = ln.partition(" -- ")
        parts = body.split(None, 2)
        if len(parts) < 2: probs.append(f"cannot read: {ln}"); continue
        ref, kind = parts[0], parts[1]
        val = parts[2] if len(parts) > 2 else None
        if val is not None and not val.startswith("="): probs.append(f"cannot read: {ln}"); continue
        val = None if val is None else ("" if val[1:] == "(none)" else val[1:])
        if kind not in KINDS: probs.append(f"unknown kind {kind}: {ln}"); continue
        if KINDS[kind][1] is None and not note: probs.append(f"{kind} needs a note (-- what was seen): {ln}"); continue
        if ref == "rest": rest = (kind, note); continue
        if ":" in ref:
            lid, _, wi = ref.partition(":")
            if lid not in mine or not wi.isdigit() or kind not in ("fix", "add") or val is None:
                probs.append(f"a word with no flag needs <line>:<word number> fix|add =<text>: {ln}"); continue
            extras.append((lid, int(wi), kind, val, note)); continue
        a, _, b = ref.partition("-")
        if not a.isdigit() or (b and not b.isdigit()): probs.append(f"cannot read: {ln}"); continue
        rng = range(int(a), int(b or a) + 1)
        if b and val is not None: probs.append(f"a range cannot carry =: {ln}"); continue
        for n in rng:
            if not 1 <= n <= len(fl): probs.append(f"there is no flag {n}"); continue
            if n in chosen: probs.append(f"flag {n} is decided twice"); continue
            chosen[n] = (kind, val, note)
    for n in range(1, len(fl) + 1):
        if n not in chosen:
            if rest: chosen[n] = (rest[0], None, rest[1])
            else: probs.append(f"flag {n} has no decision (and there is no 'rest' line)")
    if probs: sys.exit("decisions.txt:\n  " + "\n  ".join(probs))
    decs, edits = [], {}
    for n in range(1, len(fl) + 1):
        f = fl[n - 1]; kind, val, note = chosen[n]
        rec_kind, basis = KINDS[kind]
        if f.get("missed"):
            if kind not in ("seen", "add"): sys.exit(f"flag {n} (MISSED?) is 'seen' (no such word) or 'add': not {kind}")
            if kind == "seen":
                final, basis = (f["mine"] or ""), (note or NOT_THERE)
            else:
                final = f["missed"] if val is None else val
                edits.setdefault(f["line"], ({}, {}))[1][f["n"]] = final
                basis = note or basis
        else:
            final = f["mine"] if val is None else val
            if kind in ("fix", "add") and val is None: sys.exit(f"flag {n}: {kind} needs =<the word as it stands in the scan>")
            if kind == "add":
                edits.setdefault(f["line"], ({}, {}))[1][f["n"]] = final
            elif final != f["mine"]:
                edits.setdefault(f["line"], ({}, {}))[0][f["n"]] = final
            if note and basis and kind != "damaged": basis = basis + "; " + note
            elif note: basis = note if kind != "damaged" else "damaged in the scan: " + note
        decs.append(dict(n=n, line=f["line"], word=f["n"], mine=f["mine"], tess=f["tess"], gov=f["gov"],
                         why_looked=f["why"], final=final, basis=basis, kind=rec_kind))
    for lid, wi, kind, val, note in extras:
        toks = tokens(mine[lid])
        if kind == "fix" and wi >= len(toks): sys.exit(f"{lid}:{wi}: line {lid} has {len(toks)} words")
        if kind == "fix": edits.setdefault(lid, ({}, {}))[0][wi] = val
        else: edits.setdefault(lid, ({}, {}))[1][wi] = val
        rec_kind, basis = KINDS[kind]
        decs.append(dict(n=None, line=lid, word=wi, mine=toks[wi] if wi < len(toks) else None, tess=None, gov=None,
                         why_looked=["seen on a later look (no flag)"], final=val,
                         basis=(basis + "; " + note) if note else basis, kind=rec_kind))
    final = {}
    for l in items_of(lay):
        lid = l["id"]
        try: final[lid] = edit_line(mine[lid], edits[lid]) if lid in edits else mine[lid]
        except ValueError as e: sys.exit(f"{lid}: {e}")
    kinds = {}
    for x in decs: kinds[x["kind"]] = kinds.get(x["kind"], 0) + 1
    summary = dict(close_looks=len(decs), changed_from_first_reading=sum(1 for x in decs if x["final"] != (x["mine"] or "")),
                   by_kind=kinds)
    looked = ("govinfo's grey picture of the page" if os.path.exists(os.path.join(work, "grey_src.png"))
              else "the black-and-white scan")
    json.dump(dict(decisions=decs, summary=summary, looked_at=looked, made_by="retype.py decide, from decisions.txt",
                   decisions_txt=src),
              open(os.path.join(work, "decisions.json"), "w"), indent=1, ensure_ascii=False)
    with open(os.path.join(work, "final.txt"), "w", encoding="utf-8") as fh:
        for l in items_of(lay): fh.write(f"{l['id']}\t{final[l['id']]}\n")
    ch = [lid for lid in final if final[lid] != mine[lid]]
    print(f"{len(decs)} decisions ({', '.join(f'{k} {v}' for k, v in kinds.items())}); final.txt differs from mine.txt "
          f"on {len(ch)} line(s){': ' + ', '.join(ch) if ch else ''}")


# ---------------------------------------------------------------- build
FONT_DIR = os.path.join(HERE, "..", "fonts")
CHARTER = dict(regular="c0648bt_", bold="c0632bt_", italic="c0649bt_", bolditalic="c0633bt_")


def fonts():
    from reportlab.pdfbase import pdfmetrics
    names = {}
    for style, stem in CHARTER.items():
        d = FONT_DIR if os.path.exists(os.path.join(FONT_DIR, stem + ".pfb")) else "/usr/share/fonts/X11/Type1/"
        face = pdfmetrics.EmbeddedType1Face(os.path.join(d, stem + ".afm"), os.path.join(d, stem + ".pfb"))
        pdfmetrics.registerTypeFace(face)
        name = "Charter-" + style
        pdfmetrics.registerFont(pdfmetrics.Font(name, face.name, "WinAnsiEncoding"))
        names[style] = name
    # a character the Charter fonts cannot set (they hold the Windows Latin set only) is set in DejaVu Serif: from
    # 2026-12-15, for the minutes sign in "54° 40′" on rec-19-7210 (before, reportlab put a ZapfDingbats box there and
    # the text check stopped the build, so no page kept before then has such a character)
    for style, f in FALLBACK.items():
        path = next((os.path.join(d, f) for d in FALLBACK_DIRS if os.path.exists(os.path.join(d, f))), None)
        if path:
            from reportlab.pdfbase.ttfonts import TTFont
            pdfmetrics.registerFont(TTFont("Fallback-" + style, path))
            names["fallback-" + style] = "Fallback-" + style
    return names


FALLBACK = dict(regular="DejaVuSerif.ttf", bold="DejaVuSerif-Bold.ttf")
FALLBACK_DIRS = [os.path.join(HERE, "..", "fonts"), "/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/TTF",
                 "/usr/share/fonts/dejavu"]


def settable(ch):
    try:
        ch.encode("cp1252"); return True
    except UnicodeEncodeError:
        return False


def fall_back(out, F):
    """Runs split so that each character the Charter fonts cannot set is set in the fallback font of its weight."""
    res = []
    for t, f, z in out:
        if all(settable(ch) for ch in t): res.append((t, f, z)); continue
        fb = F.get("fallback-bold" if f in (F.get("bold"), F.get("bolditalic")) else "fallback-regular")
        if not fb: res.append((t, f, z)); continue        # no fallback font: the text check will stop the build
        cur, cf = "", None
        for ch in t:
            g = f if settable(ch) else fb
            if g != cf and cur: res.append((cur, cf, z)); cur = ""
            cur += ch; cf = g
        if cur: res.append((cur, cf, z))
    return res


def runs(token, size, F):
    """A token's pieces as (text, font, size): {sc:…} small capitals (written in capitals, set as capitals at 78% of the
    size; mark whole words only, {sc:CONGRESSIONAL}, because a size change inside a word makes text readers split it),
    {b:…} bold, {i:…} italic, {bi:…} bold italic. A word with small capitals is set wholly at the smaller size, its
    punctuation too ("{sc:VEST}]," as one word)."""
    if "{sc:" in token: size = size * SC_SCALE          # the whole word, its punctuation too, at one size
    out, pos = [], 0
    for m in MARKUP.finditer(token):
        if m.start() > pos: out.append((token[pos:m.start()], F["regular"], size))
        kind, txt = m.groups()
        out.append((txt, F[{"sc": "regular", "b": "bold", "i": "italic", "bi": "bolditalic"}[kind]], size))
        pos = m.end()
    if pos < len(token): out.append((token[pos:], F["regular"], size))
    return fall_back(out, F)


def width(rs):
    from reportlab.pdfbase.pdfmetrics import stringWidth
    return sum(stringWidth(t, f, z) for t, f, z in rs)


def draw_runs(c, x, y, rs, hscale=100, tc=0.0, space=False):
    tx = c.beginText(x, y); tx.setHorizScale(hscale)
    tx.setCharSpace(tc)                                  # always: letter spacing outlasts the text object it was set in
    for t, f, z in rs:
        tx.setFont(f, z); tx.textOut(t)
    if space and rs: tx.textOut(" ")                     # a real space after a word that has another after it on its
    c.drawText(tx)                                       # line (it has no ink, and the next word is placed on its own):
                                                         # so a reader of the PDF's text finds the space whatever the
                                                         # gap (from 2026-12-15: pypdf ran close-set words together)


def split_tokens(text):
    """A line's tokens with their markup kept (markup never spans a space: write {sc:Mr.} {sc:President})."""
    return [t for t in text.replace(" | ", " ").split() if t]


X_LETTERS = set("acemnorsuvwxzi")                       # small letters that stand on the line and reach the x-height
TALL = set("bdfhklt!?&%$0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ")    # marks that stand on the line and reach higher


def measure_size(img, b, x0, x1, txt, k):
    """The type size (points) a stretch of type was printed at, from the heights of the marks standing on its baseline;
    the text says how many of them are small letters, so a line of capitals is not mistaken for big type.
    Returns (size or None, how: "x" from small letters, "cap" from capitals, "sc" from small capitals, and how many)."""
    sc = "".join(m.group(2) for m in MARKUP.finditer(txt) if m.group(1) == "sc")
    p = MARKUP.sub(lambda m: "" if m.group(1) == "sc" else m.group(2), txt)
    nx, nt, ns = sum(ch in X_LETTERS for ch in p), sum(ch in TALL for ch in p), sum(ch.isalnum() for ch in sc)
    o = max(0, int(b) - 110)
    lab, n = ndi.label(img[o:int(b) + 5, max(0, int(x0)):int(x1)], np.ones((3, 3), bool))
    hs = sorted(s[0].stop - s[0].start for s in ndi.find_objects(lab)
                if abs(s[0].stop - 1 + o - b) <= 3 and s[0].stop - s[0].start >= 4
                and not (s[0].stop - s[0].start <= 6 and s[1].stop - s[1].start <= 6))
    if not hs: return None, ("none", 0)
    tot = max(nx + nt + ns, 1)
    if nx >= 3:
        low = hs[:max(2, int(round(0.8 * nx / tot * len(hs))))]
        return float(np.median(low)) / k / XH_RATIO, ("x", nx)
    if nt >= 2:
        high = hs[-max(1, int(round(0.8 * nt / tot * len(hs)))):]
        return float(np.median(high)) / k / CAP_RATIO, ("cap", nt)
    if ns >= 2: return float(np.median(hs)) / k / (CAP_RATIO * SC_SCALE), ("sc", ns)
    return None, ("none", 0)


def baseline_heights(img, b, x0, x1):
    """Heights of the marks standing on baseline b between x0 and x1 (dots and specks left out)."""
    o = max(0, int(b) - 110)
    lab, n = ndi.label(img[o:int(b) + 5, max(0, int(x0)):int(x1)], np.ones((3, 3), bool))
    return [s[0].stop - s[0].start for s in ndi.find_objects(lab)
            if abs(s[0].stop - 1 + o - b) <= 3 and s[0].stop - s[0].start >= 4
            and not (s[0].stop - s[0].start <= 6 and s[1].stop - s[1].start <= 6)]


def caps_size(img, g, final, k):
    """The type size (points) of a group of lines from the heights of their capitals and figures alone (the tallest
    marks standing on the baseline, as many as there are capitals and figures): for lines with too few small letters
    and too few words read to measure otherwise, such as a date line. None with fewer than four."""
    hs, nc = [], 0
    for l in g:
        p = MARKUP.sub(lambda m: "" if m.group(1) == "sc" else m.group(2), final[l["id"]])
        nc += sum(ch.isupper() or ch.isdigit() for ch in p)
        hs += baseline_heights(img, l["baseline_fit"], l["box"][0] - 2, l["box"][2] + 3)
    if nc < 4 or not hs: return None, ("none", 0)
    return float(np.median(sorted(hs)[-nc:])) / k / CAP_RATIO, ("capitals", nc)


def peak(hs):
    """The most common value of whole-pixel heights, refined by its neighbours: (value, how many). Where no height is
    found twice, the one with most others within a pixel of it, or with none such the middle one (from 2026-12-15: on
    rec-18-2552 the italic heading "Medical Department.", a group of its own, had four small letters 12, 14, 16 and
    17 pixels high; the first, a letter broken in the print, was taken, and the line was set at 6.25 points beside a
    body of 8.75)."""
    vals, cnts = np.unique(np.array(hs, int), return_counts=True)
    i = int(np.argmax(cnts))
    if cnts[i] == 1 and len(vals) > 1:
        win = [int(cnts[np.abs(vals - v) <= 1].sum()) for v in vals]
        if max(win) == 1: return float(np.median(vals)), 1
        i = int(np.argmax(win))
    near = np.abs(vals - vals[i]) <= 1
    return float((vals[near] * cnts[near]).sum() / cnts[near].sum()), int(cnts[near].sum())


def size_groups(lay, own, heads=(), wide=None, caps=None):
    """The lines in groups that are surely one size: runs of lines down a column that follow each other closely and
    whose small letters measure alike (within 20%; a line with too few small letters to measure, such as one mostly in
    capitals, stays with its paragraph). Leaded type puts a blank band under every line, so a slab can be a single
    line; a group gathers a whole paragraph again. own: {line id: size measured from that line alone, or None}.
    heads: lines of capitals measured apart from their neighbours (a heading, a date line): each a group of its own.
    wide: {line id: size measured from the widths of its words (width_size), or None}. From 2026-12-15 a line whose
    letters measure taller or shorter starts a new group only if its words measure wider or narrower too: a page that
    did not lie flat when it was photographed is stretched or squeezed up and down, which changes the heights of its
    letters but not their widths (on rec-16-390 a paragraph's last two lines came out a size bigger than its first five,
    and a quotation in small type in two sizes). And a blank a quarter wider than the spacing of the lines around it
    starts a group (the end of a quotation in small type, followed by a paragraph of the body). And (from 2026-12-15) a
    line whose words measure 12% narrower or wider than its group's starts a group if its letters measure shorter or
    taller too, by however little: on rec-16-426 a quoted resolution in small type measured only 6% and 12% shorter
    than the paragraph above it (its italics and the heading over it blur the heights) and had been set with it."""
    wide, caps = wide or {}, caps or {}
    out = []
    for c in dict.fromkeys(l["col"] for l in items_of(lay)):
        col = sorted((l for l in items_of(lay) if l["col"] == c), key=lambda l: l["baseline_fit"])
        gap = [None] + [col[i]["baseline_fit"] - col[i - 1]["baseline_fit"] for i in range(1, len(col))]
        cur = []
        for i, l in enumerate(col):
            if cur:
                prev = cur[-1]
                near = [g for g in (gap[i - 1] if i >= 2 else None, gap[i + 1] if i + 1 < len(col) else None) if g]
                wide_gap = gap[i] > 3.2 * max(l["xh"], prev["xh"], 6)
                apart = wide_gap or bool(near) and gap[i] > 1.25 * min(near)
                # a blank no wider than the spacing of the group's own lines (three or more), wider only than the
                # closer spacing of the lines under it: the line belongs to the group above or to the type below, as
                # its words or letters measure; a line too short to measure stays with its paragraph (from
                # 2026-12-15: on rec-16-2389 "15; as follows:", the last line of a paragraph, was set with the vote
                # list under it, in its small type; on rec-16-426 a proviso in small type starts so, and measures so)
                inner = [cur[j + 1]["baseline_fit"] - cur[j]["baseline_fit"] for j in range(len(cur) - 1)]
                if apart and not wide_gap and len(inner) >= 2 and gap[i] <= 1.25 * float(np.median(inner)):
                    below = col[i + 1:i + 4]            # the type below, up to the next blank wider than the spacing
                    for j in range(1, len(below)):      # under the line (from 2026-12-15: on rec-16-2397 a line of small
                        if gap[i + 1 + j] > 1.25 * gap[i + 1]:      # type was weighed against body type past that blank)
                            below = below[:j]; break

                    def nearer_below(m):                     # measured nearer the lines below than the group above?
                        v = m.get(l["id"])
                        a = [m[q["id"]] for q in cur if m.get(q["id"])]; b = [m[q["id"]] for q in below if m.get(q["id"])]
                        if not (v and a and b): return None
                        return abs(v / float(np.median(a)) - 1) > abs(v / float(np.median(b)) - 1)
                    d = nearer_below(wide)
                    apart = bool(d if d is not None else nearer_below(own))
                side = min(l["box"][2], prev["region_box"][2]) - max(l["box"][0], prev["region_box"][0]) <= 0
                known = [own[q["id"]] for q in cur if own.get(q["id"])]
                lv = own.get(l["id"]) or caps.get(l["id"])            # a line of capitals: as its capitals measure
                differs = bool(known and lv) and abs(lv / float(np.median(known)) - 1) > 0.15
                wk = [wide[q["id"]] for q in cur if wide.get(q["id"])]
                if differs and wk and wide.get(l["id"]):            # taller or shorter, and wider or narrower too?
                    differs = abs(wide[l["id"]] / float(np.median(wk)) - 1) > 0.06
                if not differs and len(wk) >= 2 and wide.get(l["id"]) and known and own.get(l["id"]):
                    r = wide[l["id"]] / float(np.median(wk)) - 1        # much narrower or wider, and its letters
                    h = own[l["id"]] / float(np.median(known)) - 1      # shorter or taller too, if by less than the
                    differs = abs(r) > 0.12 and abs(h) > 0.04 and r * h > 0     # 15% that heights alone need
                if apart or side or differs or l["id"] in heads or prev["id"] in heads: out.append(cur); cur = []
            cur.append(l)
        if cur: out.append(cur)
    return out


def width_size(toks, tess, k, F):
    """The type size (points) a line's words measure across: the widths tesseract found for the words it read as we did
    (of three letters or more), against their widths in Charter at one point. Steady where heights are not (see
    size_groups). Returns (size, or None with fewer than three such words; how many words)."""
    tt = [w[0] for w in tess]
    al = align([plain(t) for t in toks], tt)
    got = []                                                 # (width in the scan, width in Charter at one point)
    for i, j in enumerate(al):
        if j is None or len(plain(toks[i])) < 3 or key(plain(toks[i])) != key(tt[j]): continue
        c = width(runs(toks[i], 1.0, F))
        if c > 0: got.append(((tess[j][2][2] - tess[j][2][0]) / k, c))
    if len(got) >= 3:                                        # a word measuring far wider than the others is a box that
        m = float(np.median([w / c for w, c in got]))        # runs on over the next words, left out (from 2026-12-15: on
        got = [(w, c) for w, c in got if w / c <= 1.4 * m]   # rec-16-2397 tesseract's box for "that" ran on over "it
    n = len(got)                                             # will", and a line of small type measured as body type)
    return (sum(w for w, _ in got) / sum(c for _, c in got) if n >= 3 else None), n


def slab_size(img, ls, final, k):
    """The type size (points) of a slab's lines together: a paragraph is set in one size, and many lines measure
    steadier than one. From the commonest height of its small letters (marks no taller than 80% of the tall ones),
    or of its capitals when it has few small letters. None when there is too little to measure."""
    hs, nx, nt = [], 0, 0
    for l in ls:
        t = final.get(l["id"], "")
        if not_text(t): continue
        p = MARKUP.sub(lambda m: "" if m.group(1) == "sc" else m.group(2), t)
        nx += sum(ch in X_LETTERS for ch in p); nt += sum(ch in TALL for ch in p)
        hs += baseline_heights(img, l["baseline_fit"], l["box"][0] - 2, l["box"][2] + 3)
    if len(hs) < 6: return None, ("none", 0)
    hs = np.array(hs); top = np.percentile(hs, 90)
    if nx >= max(8, 0.25 * (nx + nt)):
        low = hs[hs <= 0.8 * top]
        if len(low) >= 4: return peak(low)[0] / k / XH_RATIO, ("x", nx)
    if nt >= 6 and nx < 0.25 * (nx + nt):                    # a line or heading in capitals
        return peak(hs[hs > 0.8 * top])[0] / k / CAP_RATIO, ("cap", nt)
    return None, ("none", 0)


def size_modes(vals, weights, tols):
    """The page's few type sizes: peaks of the measured sizes, weighted by letters. Each measurement goes to the
    nearest peak within its tolerance (a paragraph's x-height can measure a pixel off where the scan is darker or
    lighter, which is half a point), else stands alone, rounded to a quarter point. A size of running text measured
    surely (tolerance 1.0: by eight small letters or more, in a group of three lines or more) that stands alone is a
    size of the page too, and a measurement less sure goes to it if it is nearer than any peak (from 2026-12-15: on
    rec-18-2547 two messages in small type, 7 points beside a body of 8.25, made no peak of their own under the body's;
    the first, measured by its letters, stood alone at 7, and the second, sized as wide as the first, went to the
    body's peak and was set a size too big)."""
    grid = np.arange(3, 40, 0.05)
    hist = np.zeros_like(grid)
    for v, w in zip(vals, weights): hist += w * np.exp(-0.5 * ((grid - v) / 0.4) ** 2)
    peaks = [i for i in range(1, len(grid) - 1) if hist[i] >= hist[i - 1] and hist[i] > hist[i + 1]
             and hist[i] >= max(0.03 * hist.max(), 12)]
    # two peaks less than a point apart are one size measured unevenly (a pixel of x-height is half a point): keep the
    # bigger
    peaks = [grid[i] for i in peaks if not any(abs(grid[j] - grid[i]) < 1.0 and hist[j] > hist[i] for j in peaks)]
    sure = [v for v, t in zip(vals, tols) if t == 1.0 and not any(abs(p - v) <= t for p in peaks)]
    out = []
    for v, t in zip(vals, tols):
        near = [p for p in peaks if abs(p - v) <= t]
        if t > 1.0: near += [q for q in sure if abs(q - v) <= t]
        p = min(near, key=lambda p: abs(p - v)) if near else v
        out.append(round(p * 4) / 4)
    return out


def alike(a, b):
    """Whether two readings of one word share most of their letters, capitals aside ('Senste,' and 'Senate,' do; 'Mr.'
    and 'HALE]' do not)."""
    return difflib.SequenceMatcher(None, key(a).lower(), key(b).lower(), autojunk=False).ratio() >= 0.4


def letters_of(tok):
    """A word's letters and figures alone, in small letters: for matching a misread word."""
    return "".join(ch for ch in key(tok).lower() if ch.isalnum())


def tess_letters(tok):
    """letters_of for one of tesseract's words, which often reads a capital I as a bar or a bracket: alone ('|' for
    'I'), or run into the next word ('[ask' for 'I ask', '[should' for 'I should')."""
    t = key(tok).strip()
    if t in ("|", "[", "!"): return "i"
    if len(t) > 1 and t[0] in "|[" and t[1].islower(): return "i" + letters_of(t[1:])
    return letters_of(t)


def place_align(a, b):
    """Our words (a) against tesseract's (b), for placing them: [(i0, i1, j0, j1)], each a run where our a[i0:i1]
    stands where tesseract's b[j0:j1] does: one word for one; two of ours that tesseract ran together ('Mikrof' for
    'Miller of', 'fora' for 'for a'); or one of ours that it read as two ('Jar' 'kn,' for 'Jackson,'), or as a word
    and a mark it read apart ('**' 'Horatio' for '“HORATIO'). Chosen for the best likeness over the whole line (from
    2026-12-15), so a word the line has several times goes to its own place: matching the longest run of equal words
    first (align) had sent the first 'every' of 'on every ox, every horse, every hog' to the second one's place, where
    tesseract misread the first ('cvery'), and every word after it one place on (rec-16-397). Two words that tesseract
    ran together exactly ('Iam', 'shipat') count for more than one of them alone. Where two ways of matching are
    equally alike, the one whose words stand at the same share of the line in both readings wins (from 2026-12-15:
    on rec-17-7880 'on' had matched tesseract's 'fo' for 'toto', as alike as 'in' and its 'is', and 'in toto' was
    set in a sliver; each match now counts up to 0.01 more the nearer its place, by letters, is to tesseract's)."""
    A = [letters_of(x) for x in a]
    B = [letters_of(x) for x in b]; BI = [tess_letters(x) for x in b]

    def shares(ws):                                      # each word's start and end, as a share of the line's letters
        st, x = [], 0                                    # (a space counted as one)
        for w in ws: st.append(x); x += len(w) + 1
        tot = max(x - 1, 1)
        return [s / tot for s in st], [(s + len(w)) / tot for s, w in zip(st, ws)]
    sa, ea = shares(a); sb, eb = shares(b)

    def near(i, di, j, dj):                              # a tie-breaker, too small to outweigh any likeness
        return 0.01 * max(0.0, 1.0 - 4.0 * abs((sa[i] + ea[i + di - 1]) / 2 - (sb[j] + eb[j + dj - 1]) / 2))

    def like1(x, y):                                     # (our word of one or two letters: as many as tesseract's,
        if not x or not y: return None                   # and half of them: 'Pa.,' is 'Pe,', but 'S.' is not 'Jus',
        if x == y: return 1.0                            # tesseract's reading of 'JOHN' beside it)
        r = difflib.SequenceMatcher(None, x, y, autojunk=False).ratio()
        if len(x) <= 2: return r if len(x) == len(y) and r >= 0.5 else None
        return r if r >= 0.4 else None

    def like(x, ys, joined=False, need=0.0):
        if x and any(x == y for y in ys): return 1.1 if joined else 1.0
        v = [r for r in (like1(x, y) for y in ys) if r is not None and r >= need]
        return (max(v) - (0.05 if joined else 0.0)) if v else None
    def marks(x):                                        # the marks a word opens and closes with
        t = key(x)
        return re.match(r"[^A-Za-z0-9]*", t).group(0), re.search(r"[^A-Za-z0-9]*$", t).group(0)
    lead = [bool(key(x)) and not key(x)[0].isalnum() for x in a]     # our word opens or closes with a mark (a quote,
    tail = [bool(key(x)) and not key(x)[-1].isalnum() for x in a]    # a bracket) that tesseract may read apart
    n, m = len(a), len(b)
    best = {(0, 0): (0.0, None)}
    for i in range(n + 1):
        for j in range(m + 1):
            if (i, j) not in best: continue
            v = best[(i, j)][0]
            steps = [(1, 0, 0.0), (0, 1, 0.0)]
            if i < n and j < m:
                s = 1.1 if key(a[i]) == key(b[j]) else like(A[i], (B[j], BI[j]))
                if s: steps.append((1, 1, s))
            if i + 1 < n and j < m and A[i] and A[i + 1]:
                s = like(A[i] + A[i + 1], (B[j], BI[j]), True, 0.6)
                if s: steps.append((2, 1, s))
            if i + 2 < n and j < m and A[i] and A[i + 1] and A[i + 2]:          # three ('Idonot' for 'I do not')
                s = like(A[i] + A[i + 1] + A[i + 2], (B[j], BI[j]), True, 0.75)
                if s: steps.append((3, 1, s))
            if i < n and j + 1 < m and B[j] and B[j + 1]:
                s = like(A[i], (B[j] + B[j + 1], BI[j] + BI[j + 1]), True, 0.6)
                if s: steps.append((1, 2, s))
            elif i < n and j + 1 < m and (lead[i] and not B[j] and B[j + 1] and len(marks(a[i])[0]) > len(marks(b[j + 1])[0])
                                           or tail[i] and B[j] and not B[j + 1] and len(marks(a[i])[1]) > len(marks(b[j])[1])
                                           or A[i] and not B[j] and B[j + 1] and len(A[i]) > len(B[j + 1]) and A[i].endswith(B[j + 1])
                                           or A[i] and B[j] and not B[j + 1] and len(A[i]) > len(B[j]) and A[i].startswith(B[j])):
                # a mark tesseract read apart from the word, which ours has and its word lacks (from 2026-12-15: not
                # when its word already has that mark: on rec-18-2552 'O’Kane,' had taken tesseract's 'Kane,' and the
                # '»' it read for the 'a' after it); or a mark-only reading of letters ours has and its word lacks
                # ('()'' 'Kane,' for 'O’Kane,': the word had been set from 'Kane,', with a hole where 'O’' stands)
                s = like(A[i], (B[j] or B[j + 1], BI[j] or BI[j + 1]))
                if s: steps.append((1, 2, s + 0.02))
            for di, dj, s in steps:
                at = (i + di, j + dj)
                if di and dj and at[0] <= n and at[1] <= m: s += near(i, di, j, dj)
                if at[0] <= n and at[1] <= m and (at not in best or v + s > best[at][0] + 1e-9): best[at] = (v + s, (i, j))
    out, at = [], (n, m)
    while best[at][1] is not None:
        i, j = best[at][1]
        if at[0] > i and at[1] > j: out.append((i, at[0], j, at[1]))
        at = (i, j)
    return out[::-1]


def ink_words(ink, b, xh, lo, hi, lens):
    """Where m words that tesseract ran together stand, from the scan's own ink between their placed neighbours (lo,
    hi), along the line's small letters, less any mark reaching to a neighbour's box (a letter may stand a few
    pixels outside tesseract's box for it): the ink's extent, cut at its m - 1 widest gaps, if those are clearly wider
    than the gaps between letters (by 2 pixels and by half) and each word has room for its letters (a fifth of an
    x-height each). None if not."""
    m = len(lens)
    y0, y1 = int(round(b - xh)), int(round(b + 0.25 * xh)) + 1
    x0, x1 = int(math.floor(lo)) + 1, int(math.ceil(hi))
    if x1 - x0 < 4 * m or y0 < 0: return None
    pad = 24
    a0 = max(0, x0 - pad)
    lab, n = ndi.label(ink[y0:y1, a0:x1 + pad], np.ones((3, 3), bool))
    keep = np.zeros(n + 1, bool)
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        keep[i] = a0 + sl[1].start >= x0 and a0 + sl[1].stop <= x1
    on = np.flatnonzero(keep[lab][:, x0 - a0:x1 - a0].any(0))
    if len(on) < 2: return None
    gaps = [(int(on[q + 1] - on[q] - 1), q) for q in range(len(on) - 1) if on[q + 1] - on[q] > 1]
    gaps.sort(reverse=True)
    if len(gaps) < m - 1: return None
    cut, rest = gaps[:m - 1], gaps[m - 1:]
    if m > 1 and rest and not (cut[-1][0] >= rest[0][0] + 2 and cut[-1][0] >= 1.5 * rest[0][0]): return None
    edges = sorted(q for _, q in cut)
    out, start = [], 0
    for q in edges + [len(on) - 1]:
        out.append((float(x0 + on[start]), float(x0 + on[q] + 1))); start = q + 1
    return out if all(bx[1] - bx[0] >= max(3.0, 0.2 * xh * n) for bx, n in zip(out, lens)) else None


def along(ink, b, xh, box):
    """Whether the scan has ink in box along the line's small letters (True if there is no scan to look at)."""
    if ink is None or b is None or not xh: return True
    y0, y1 = max(0, int(round(b - xh))), int(round(b + 0.25 * xh)) + 1
    return bool(ink[y0:y1, max(0, int(box[0])):int(box[2]) + 1].any())


def snap_gaps(ink, b, xh, xs, firm):
    """A first or last letter that tesseract left out of a word's box (from 2026-12-15: on rec-16-2389 the G of
    'GEORGE.' stood in two pieces and the box began at the E, so the name was set 28 pixels right of its place, apart
    from its 'Mr.'): in a gap wider than an x-height between two words placed from their boxes (firm), the scan's
    ink along the small letters that stands as close to one of them as letters stand (0.4 x-height) joins it, if it
    reaches a letter's width (0.4 x-height) past the box; not if the two reach each other (no gap is left to be a
    space)."""
    if ink is None or b is None or not xh: return xs
    y0, y1 = int(round(b - xh)), int(round(b + 0.25 * xh)) + 1
    if y0 < 0: return xs
    near = max(4.0, 0.4 * xh)
    xs = list(xs)
    for i in range(1, len(xs)):
        if not (i - 1 in firm and i in firm and xs[i - 1] and xs[i]): continue
        a1, b0 = xs[i - 1][1], xs[i][0]
        if b0 - a1 < xh: continue
        g0, g1 = int(math.ceil(a1)), int(math.floor(b0))
        on = np.flatnonzero(ink[y0:y1, g0:g1].any(0))
        if not len(on): continue
        left, right = g0, g1                            # the gap's ends as the words' letters reach into it
        for q in on:
            if q + g0 - left <= near: left = q + g0 + 1
            else: break
        for q in on[::-1]:
            if right - (q + g0 + 1) <= near: right = q + g0
            else: break
        if right - left < 0.3 * xh: continue
        if left - a1 >= 0.4 * xh: xs[i - 1] = (xs[i - 1][0], float(left))    # a letter's worth, not a serif or a
        if b0 - right >= 0.4 * xh: xs[i] = (float(right), xs[i][1])          # speck (rec-16-1217: a T's serif had
                                                                             # narrowed a sentence's wide space)
    return xs


def word_boxes(toks, tess, line_box, ink=None, b=None, xh=None):
    """Where each of the line's words stands on the scan (x0, x1 in pixels): from tesseract's boxes where its words line
    up with ours (a misread word too, where its box fits between its neighbours: tesseract's box may poke a few pixels
    past the line's); words still without a place share the ink tesseract found between their neighbours (one
    misread word may cover two of ours: 'Millctrof' for 'Miller of'), else the space between them, by their length.
    Before 2026-12-15 a misread word at either end of a line, or one tesseract ran together with the next, lost its
    place, and a table's cell slid next to the one before it (Adjournment's rec-16-272, the names of a vote). Since
    then a word takes a misread word's place only if the two share most of their letters: where tesseract split a word
    ('{' 'Mr.' for '[Mr.'), the next word had taken the place of 'Mr.' ('HALE]' on rec-16-390). And the words are
    lined up by place_align (from 2026-12-15): two of ours that tesseract ran together share its box by their length,
    and one of ours that it read as two takes both boxes (rec-16-397's vote, where 'Lamar.' had stood next to
    'Jackson,' and 'of N. Y.,' had spread to the next name)."""
    tess = [(w[0], w[1], list(w[2])) for w in tess]
    for q in range(len(tess) - 1):                      # a box that runs on over the next word's (tesseract's box for
        b0, nx = tess[q][2], tess[q + 1][2][0]          # 'aconference' took in 'is useless,' on rec-16-390): cut
        if b0[0] < nx < b0[2]: b0[2] = max(b0[0] + 4, nx - 6)     # where the next word begins (from 2026-12-15)
    tt = [w[0] for w in tess]
    runs_ = place_align([plain(t) for t in toks], tt)
    xs = [None] * len(toks)
    used = set()
    for i0, i1, j0, j1 in runs_:
        if i1 - i0 == 1 and j1 - j0 == 1 and key(plain(toks[i0])) == key(tt[j0]):
            xs[i0] = (tess[j0][2][0], tess[j0][2][2]); used.add(j0)
    for i0, i1, j0, j1 in sorted(runs_, key=lambda r: r[1] - r[0] > 1):    # misread words still sit where tesseract
        # saw them; words of ours that it ran together are placed after the rest, between neighbours already placed
        if any(xs[i] is not None for i in range(i0, i1)): continue
        js = list(range(j0, j1))
        if len(js) == 2 and sum(1 for j in js if letters_of(tt[j])) == 1 and (
                tess[j0 + 1][2][0] - tess[j0][2][2] > 30
                or not all(along(ink, b, xh, tess[j][2]) for j in js if not letters_of(tt[j]))):
            js = [j for j in js if letters_of(tt[j])]    # a mark of no letters is part of our word only beside it, and
                                                         # only if it stands along the line (from 2026-12-15: on
                                                         # rec-16-272 a speck above the line after 'COCKRELL' had
                                                         # been taken for its period, and closed the wide space after)
        x0, x1 = min(tess[j][2][0] for j in js), max(tess[j][2][2] for j in js)
        edge = max(6, xh or 0)                          # past the line's ends, a word may run on by an x-height (from
        lo = max([xs[q][1] for q in range(i0) if xs[q]] or [line_box[0] - edge])    # 2026-12-15: the line's box
        hi = min([xs[q][0] for q in range(i1, len(toks)) if xs[q]] or [line_box[2] + edge])    # on rec-16-2389
        if not (lo < x0 and x1 < hi): continue          # left out the period of 'Wilson.' at the end of a vote row)
        ours = [plain(toks[i]) for i in range(i0, i1)]
        if i1 - i0 == 1 and j1 - j0 == 1:
            if abs(len(ours[0]) - len(tt[j0])) > 2 or not alike(ours[0], tt[j0]): continue
            xs[i0] = (x0, x1)
        elif i1 - i0 == 1: xs[i0] = (x0, x1)            # one of ours that tesseract read as two
        else:                                           # two or three of ours that it ran together: where the
            got = None                                  # scan's ink between their placed neighbours stands in as many
            if ink is not None and (i0 == 0 or xs[i0 - 1]) and (i1 == len(toks) or xs[i1]):   # pieces, if those take
                got = ink_words(ink, b, xh, lo, hi, [len(o) for o in ours])    # in tesseract's box (from 2026-12-15:
                if got and not (got[0][0] <= x0 + 3 and got[-1][1] >= x1 - 3): got = None    # on rec-16-2389 its box
            if got:                                     # for '21.1806,' covered only '21,', and '1866,' was set
                for q, bx in zip(range(i0, i1), got): xs[q] = bx      # squeezed into a sixth of its place)
            else:                                       # else its box, by their length
                lens = [len(o) for o in ours]; x = x0
                w = max(x1 - x0 - 6.0 * (len(ours) - 1), 2.0 * len(ours))
                for q, ln in zip(range(i0, i1), lens):
                    ww = w * ln / max(sum(lens), 1); xs[q] = (x, x + ww); x += ww + 6.0
        used.update(js)
    for i, t in enumerate(toks):                        # an opening quote or bracket that tesseract read as a word of
        if xs[i] is None or plain(t)[:1] not in "“‘\"'([": continue      # its own and that no word took: part of the
        lo = xs[i - 1][1] if i > 0 and xs[i - 1] else line_box[0] - 1   # word after it (from 2026-12-15: on
        for q in sorted(set(range(len(tess))) - used, key=lambda q: -tess[q][2][0]):    # rec-16-2397 "“ten;”" began
            bx = tess[q][2]                             # after its quote, and the space before it came out too wide)
            if (not letters_of(tt[q]) and lo < bx[0] and bx[2] <= xs[i][0] and xs[i][0] - bx[2] <= max(10, xh or 0)
                    and (ink is None or along(ink, b, xh, bx))):
                xs[i] = (bx[0], xs[i][1]); used.add(q); break
    xs = snap_gaps(ink, b, xh, xs, {q for q in range(len(xs)) if xs[q] is not None})
    i = 0
    while i < len(toks):
        if xs[i] is not None: i += 1; continue
        j = i
        while j < len(toks) and xs[j] is None: j += 1
        a = xs[i - 1][1] + 6 if i > 0 else line_box[0]
        b = xs[j][0] - 6 if j < len(toks) else line_box[2]
        ink = [tess[q][2] for q in range(len(tess)) if q not in used
               and tess[q][2][2] > a and tess[q][2][0] < b and tess[q][2][2] > tess[q][2][0]]
        if len(ink) == j - i and b - a >= 4.0 * (j - i):   # as many words as marks tesseract found there: one each
            for q, bx in zip(range(i, j), sorted(ink, key=lambda bx: bx[0])):         # (from 2026-12-15: a vote's
                xs[q] = (max(a, bx[0]), min(b, bx[2]))     # 'Pa.,' 'Hill,' had shared both cells by their length)
            i = j; continue
        if ink:                                         # the words tesseract saw there, read differently: their extent
            a2, b2 = max(a, min(bx[0] for bx in ink)), min(b, max(bx[2] for bx in ink))     # (within the gap)
            if b2 - a2 >= 4.0 * (j - i): a, b = a2, b2
        lens = [len(plain(t)) for t in toks[i:j]]
        gap = 6.0; span = max(b - a - gap * (j - i - 1), 4.0 * (j - i))
        x = a
        for q, ln in zip(range(i, j), lens):
            w = span * ln / max(sum(lens), 1); xs[q] = (x, x + w); x += w + gap
        i = j
    return xs


ABBREV = {"Mr", "Mrs", "Messrs", "Dr", "St", "No", "Nos", "vs", "Jr", "Sr", "Esq", "Gen", "Col", "Capt", "Rev", "Hon",
          "Sec", "Secs", "Stat", "Vol", "Cong", "Sess", "ib", "id", "viz", "etc"}


def titled(tok):
    """Whether a word is an initial or a title ending in its period ('J.', 'Mr.'), which a name follows."""
    t = plain(tok).rstrip("”’\"')]}")
    if not t.endswith("."): return False
    core = t[:-1].lstrip("“‘\"'([{")
    return len(core) == 1 and core.isalpha() or core in ABBREV


def pieces_of(xs, xh, toks=None):
    """The line's words in pieces, split at gaps wider than 2.5 x-heights (a running head's parts, a table's cells), and
    at a gap a whole x-height wider than the line's usual space (the wide space the Record left after a sentence, a
    vote's cells), so the words after it start where they start on the scan instead of being spaced evenly across the
    line (from 2026-12-15; before, a word after such a space could stand 40 pixels left of its place). Not after an
    initial or a title (from 2026-12-15: rec-15-6170's 'William J. Hess;' had stood apart as 'William J.   Hess;')."""
    gaps = [xs[i][0] - xs[i - 1][1] for i in range(1, len(xs))]
    inner = [g for g in gaps if g <= 2.5 * xh]         # the usual space, from the gaps that are not a table's (from
    usual = float(np.median(inner)) if inner else 0.0  # 2026-12-15: in rec-16-2389's vote the gaps between its cells
    out, cur = [], [0]                                 # had made 'Cameron of Wis., Ingalls,' one piece, spaced evenly)
    for i in range(1, len(xs)):
        g = gaps[i - 1]
        if g > 2.5 * xh or (len(inner) >= 3 and g > usual + xh and (toks is None or not titled(toks[i - 1]))):
            out.append(cur); cur = [i]
        else: cur.append(i)
    return out + [cur]


def widen_small_type(plan, sizes, heads, k, F):
    """How much wider to draw each size of small type (from 2026-12-15). The Record's small type is a wider face for
    its height than Charter: set at the size its letters' heights give (which its close-set lines also call for), its
    words came out 5 to 20 per cent narrower than printed, and its justified lines were spaced at 1.4 to 3.2 times a
    word space where the body's are about 1 (on the ten Adjournment pages first kept; rec-17-3957: 2.35). So each size
    smaller than the body's is drawn wider, by what makes its lines' spaces those of the body's lines (a whole word space
    at least): the median over its pieces of six words or more, between 1 and 1.25, for a size with three such pieces or
    more. A line with less room is widened only so far as leaves it whole word spaces (build). The letters' heights, and
    so every line's place, are unchanged. Returns {size: factor}."""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    chars, rows = {}, []
    for p, z in zip(plan, sizes):
        chars[z] = chars.get(z, 0) + p["chars"]
        n = len(p["toks"]) - 1
        if (n < 5 or p["line"]["col"] == "H" or p["line"]["id"] in heads
                or not any(ch.islower() for t in p["toks"] for ch in plain(t))): continue
        W = sum(width(runs(t, z, F)) for t in p["toks"])
        if W > 0: rows.append((z, (p["x1"] - p["x0"]) / k, W, n, stringWidth(" ", F["regular"], z)))
    if not chars: return {}
    body = max(chars, key=chars.get)
    rb = [(T - W) / n / s for z, T, W, n, s in rows if z == body]
    if len(rb) < 5: return {}
    rb = min(1.3, max(1.0, float(np.median(rb))))            # the body's spaces, as a share of a word space, but
                                                             # never under a whole space (rec-16-2385's body is set
                                                             # close, at 0.79: its small type had come out run together)
    out = {}
    for z in chars:
        if z >= 0.95 * body: continue
        e = [(T - n * s * rb) / W for zz, T, W, n, s in rows if zz == z]
        if len(e) >= 3: out[z] = round(min(1.25, max(1.0, float(np.median(e)))), 3)
    return out


def build(work, out_pdf, title=None):
    from reportlab.pdfbase.pdfmetrics import stringWidth
    lay = json.load(open(os.path.join(work, "lines.json")))
    o = json.load(open(os.path.join(work, "ocr.json")))
    final = read_lines(os.path.join(work, "final.txt"))
    missing = [l["id"] for l in items_of(lay) if l["id"] not in final]
    if missing: sys.exit(f"final.txt has no text for {missing}")
    text = load_ink(work, "text.png")
    k = lay["px_per_pt"]; pw, ph = lay["page_pt"]
    F = fonts()
    own_size, cap_size = {}, {}
    for l in items_of(lay):
        t = final[l["id"]]
        if not_text(t): continue
        v, how = measure_size(text, l["baseline_fit"], l["box"][0] - 2, l["box"][2] + 3, t, k)
        own_size[l["id"]] = v if (v and how[0] == "x" and how[1] >= 8) else None
        if v and how[0] == "cap" and how[1] >= 6: cap_size[l["id"]] = v
    heads = set()                                            # a line of capitals in a bigger or smaller size than the
    for c in dict.fromkeys(l["col"] for l in items_of(lay)):     # lines around it: a heading, a date line
        col = sorted((l for l in items_of(lay) if l["col"] == c), key=lambda l: l["baseline_fit"])
        for i, l in enumerate(col):
            if l["id"] not in cap_size: continue
            near = [own_size[q["id"]] for q in col[max(0, i - 5):i + 6] if own_size.get(q["id"])]
            if near and abs(cap_size[l["id"]] / float(np.median(near)) - 1) > 0.15: heads.add(l["id"])
    alone = set(heads)                                       # a heading in small capitals: a group of its own (from
    for l in items_of(lay):                                  # 2026-12-15), sized as the type nearest it, so its
        ws = [t for t in split_tokens(final[l["id"]]) if any(ch.isalpha() for ch in plain(t))]     # capitals do not
        if ws and all("{sc:" in t for t in ws): alone.add(l["id"])            # pass for the small letters of the next
    wide = {l["id"]: width_size(split_tokens(final[l["id"]]), o[l["id"]]["tess"], k, F)[0]           # paragraph
            for l in items_of(lay) if not not_text(final[l["id"]])}
    # to group the lines, a line whose words tesseract read too few of as we did is measured across from govinfo's
    # words (from 2026-12-15: rec-16-2389's "tion is hereby appropriated.", its letters run together, measured by
    # their heights the size of the body type, and the last line of a quotation in small type was set in it)
    across = {lid: v if v else width_size(split_tokens(final[lid]), [[w[0], 0, w[1]] for w in o[lid]["gov"]], k, F)[0]
              for lid, v in wide.items()}
    groups = size_groups(lay, own_size, alone, across, cap_size)
    graw = [slab_size(text, g, final, k) for g in groups]
    known = [(r[0], len(g)) for r, g in zip(graw, groups) if r[0]]
    if known:                                                # a line or two measuring far off the page's main size
        main = float(np.median(np.repeat([v for v, _ in known], [n for _, n in known])))   # is a mismeasure
        graw = [(None, ("none", 0)) if (r[0] and len(g) < 3 and g[0]["col"] != "H"        # (the running head is
                                         and not 0.6 * main <= r[0] <= 1.6 * main) else r   # in bigger type)
                for r, g in zip(graw, groups)]
    gw = []                                                  # each group's size measured across (width_size)
    for g in groups:
        v = [wide[l["id"]] for l in g if wide.get(l["id"])]
        gw.append((float(np.median(v)), len(v)) if v else (None, 0))
    ref = [q for q in range(len(groups)) if graw[q][0] and gw[q][1] >= 5 and groups[q][0]["col"] != "H"]
    for gi, g in enumerate(groups):                          # a group whose words measure as wide as a bigger group's
        if gw[gi][0] is None or g[0]["col"] == "H" or any(l["id"] in heads for l in g): continue     # is in its type,
        like = [q for q in ref if q != gi and gw[q][1] > gw[gi][1] and abs(gw[gi][0] / gw[q][0] - 1) <= 0.05]
        if like:                                             # whatever its letters' heights say (from 2026-12-15: a
            q = max(like, key=lambda q: gw[q][1])            # paragraph the photograph squeezed measured a size small)
            graw[gi] = (graw[q][0], ("as wide", gw[gi][1]))
    # Too few small letters to measure, but words that measure across: that size (from 2026-12-15: rec-16-397's date
    # line under the House's heading had come out the size of the paragraph below it).
    for gi, g in enumerate(groups):
        if (graw[gi][0] is None and gw[gi][0] is not None and g[0]["col"] != "H"
                and (not known or 0.6 * main <= gw[gi][0] <= 1.6 * main)):
            graw[gi] = (gw[gi][0], ("wide", gw[gi][1]))
    # Too few small letters and too few words read for either, but capitals and figures enough: by their heights, and
    # set at that size (from 2026-12-15: rec-16-2397's date line, "MONDAY, March 2, 1885.", its words misread, had come
    # out the size of the paragraph below it). Not a line already measured by its capitals and set apart as a heading:
    # rec-15-6170's "July 7, 1884.", the last line of a paragraph in small type, stays the size of the type nearest it.
    for gi, g in enumerate(groups):
        if graw[gi][0] is None and g[0]["col"] != "H" and not any(l["id"] in heads for l in g):
            v = caps_size(text, [l for l in g if not not_text(final[l["id"]])], final, k)
            if v[0] and (not known or 0.6 * main <= v[0] <= 1.6 * main): graw[gi] = v
    for gi, g in enumerate(groups):                          # too little to measure at all: as the nearest group in
        if graw[gi][0] is None:                              # its column
            same = [q for q in range(len(groups)) if graw[q][0] is not None and groups[q][0]["col"] == g[0]["col"]] or \
                   [q for q in range(len(groups)) if graw[q][0] is not None]
            if same:
                q = min(same, key=lambda q: abs(groups[q][0]["baseline_fit"] - g[0]["baseline_fit"]))
                graw[gi] = (graw[q][0], ("as nearby", 0))
    slab_raw = {l["id"]: graw[gi] for gi, g in enumerate(groups) for l in g}
    gsize = {l["id"]: len(g) for g in groups for l in g}
    plan = []
    for l in items_of(lay):
        t = final[l["id"]]
        if not_text(t): continue                             # a mark that is not print (a reader's tick): left out;
                                                             # a rule the reader marked is drawn as a rule
        toks = split_tokens(t)
        if not toks: continue
        xs = word_boxes(toks, o[l["id"]]["tess"], l["box"], text, l["baseline_fit"], max(l["xh"], 6))
        groups = pieces_of(xs, max(l["xh"], 6), toks)
        line_raw, line_how = slab_raw[l["id"]]            # its group's size (size_groups puts a line of another
        if line_raw is None: line_raw, line_how = l["xh"] / k / XH_RATIO, ("guess", 0)     # size in a group of its own)
        wide = l["col"] == "H"                       # the running head's parts are in different sizes; a table's cells not
        for g in groups:
            ptoks = [toks[i] for i in g]
            p = dict(line=l, toks=ptoks, x0=xs[g[0]][0], x1=xs[g[-1]][1], b=l["baseline_fit"], raw=line_raw,
                     how=line_how, chars=len(plain(" ".join(ptoks))), many=gsize[l["id"]] >= 3)
            if wide and len(groups) > 1:                     # the parts of a running head: each its own size
                bb = refine_baseline(text, l["baseline_fit"], int(p["x0"]), int(p["x1"]) + 1, reach=8)
                raw, how = measure_size(text, bb, p["x0"] - 2, p["x1"] + 3, " ".join(ptoks), k)
                if not raw:                                  # a page number in bigger type stands lower than the
                    bb = refine_baseline(text, l["baseline_fit"], int(p["x0"]), int(p["x1"]) + 1,     # title (rec-16-426)
                                         reach=max(8, int(0.8 * l["xh"])))
                    raw, how = measure_size(text, bb, p["x0"] - 2, p["x1"] + 3, " ".join(ptoks), k)
                if raw: p["raw"], p["how"], p["b"] = raw, how, bb
            plan.append(p)
        for a, b in zip([p for p in plan if p["line"] is l], [p for p in plan if p["line"] is l][1:]): a["next_x0"] = b["x0"]
    sizes = size_modes([p["raw"] for p in plan], [p["chars"] for p in plan],
                       [0.5 if p["line"]["col"] == "H" or p["line"]["id"] in heads or p["how"][0] == "capitals"
                        else 1.0 if p["how"][0] == "x" and p["how"][1] >= 8 and p["many"] else 2.0 for p in plan])
    expand = widen_small_type(plan, sizes, heads, k, F)
    pieces = []                                              # everything draw() needs, and nothing it must measure
    report = dict(pieces=len(plan), sizes={}, condensed=[], squeezed=[], overlaps=[],
                  widened={str(z): round(100 * e, 1) for z, e in sorted(expand.items())})
    for p, size in zip(plan, sizes):
        report["sizes"][str(size)] = report["sizes"].get(str(size), 0) + p["chars"]
        l = p["line"]; y = ph - p["b"] / k
        rs = [runs(t, size, F) for t in p["toks"]]
        ws = [width(r) for r in rs]
        s = stringWidth(" ", F["regular"], size)
        x0, T = p["x0"] / k, (p["x1"] - p["x0"]) / k
        right = max(l["region_box"][2], (lay.get("columns") or {}).get(l["col"], (0, 0))[1])   # a line alone in its
        limit = (p["next_x0"] / k - 0.6 * s) if "next_x0" in p else (right + 6) / k    # slab (a paragraph's last
                                                                                      # word) may run to the column's edge
        n = len(rs) - 1; W = sum(ws); hs = 100.0; tc = 0.0
        glyphs = [len(plain(t)) for t in p["toks"]]
        caps = not any(ch.islower() for t in p["toks"] for ch in plain(t)) and sum(glyphs) >= 4
        if caps and W + n * s < 0.97 * T:                    # capitals spaced out on the scan: space the letters too,
            tc = min(0.045 * size, (T - W - n * s) / max(sum(glyphs) - 1, 1))    # (not so much that words fall apart)
            W += tc * sum(glyphs)
        ex = 1.0 if (caps or l["col"] == "H" or l["id"] in heads) else expand.get(size, 1.0)   # small type: widened
        hs = 100.0 * ex                                      # (see widen_small_type)
        if n == 0:
            room = limit - x0
            if W * ex > room:
                hs = max(75.0, 100 * room / W)
                if hs < 100: report["condensed"].append([l["id"], p["toks"][0], round(hs)])
            sp = 0.0
        else:
            sp = (T - W * ex) / n
            if ex > 1 and sp < s:                            # widened more than this line has room for: only so far
                ex = max(1.0, (T - n * s) / W)               # as leaves it whole word spaces
                hs = 100.0 * ex; sp = (T - W * ex) / n
            right = (lay.get("columns") or {}).get(l["col"], l["region_box"][::2])[1]
            full = n >= 5 and p["x1"] <= right + 4        # a line of many words that ends inside its column: justified,
            if sp > (6 if full else 4) * s: sp = s        # even in small type whose face is narrower than Charter's
                                                          # (rec-16-426's nonpareil); else not a justified stretch:
                                                          # normal spaces (a word placed at a speck past the column)
            elif sp < (0.75 if caps else 0.5) * s:        # capitals keep a whole space (from 2026-12-15: the running
                sp = (1.0 if caps else 0.5) * s           # head had read 'CONGRESSIONALRECORD'; on rec-18-2547 it had
                                                          # kept just over half a space, and read so; the pages kept
                                                          # before had 0.86 to 0.95 of one, which reads as a space)
                hs = max(75.0, 100 * (T - n * sp) / W)
                if hs < 100: report["squeezed"].append([l["id"], " ".join(p["toks"])[:40], round(hs)])
        pc = dict(id=l["id"], x=round(x0, 3), y=round(y, 3), z=size, hs=round(hs, 3), tc=round(tc, 4), sp=round(sp, 3),
                  t=p["toks"])
        end = pc["x"] + sum((width(r) + pc["tc"] * g) * pc["hs"] / 100 for r, g in zip(rs, glyphs)) + n * pc["sp"]
        if end > limit + 0.5: report["overlaps"].append([l["id"], " ".join(p["toks"])[:40], round(end - limit, 1)])
        pieces.append(pc)
    bottom = ph - max(l["box"][3] for l in items_of(lay)) / k
    printed = [l["box"] for l in items_of(lay) if not final[l["id"]].startswith("{omit")]
    ax0, ax1 = min(b[0] for b in printed) - 40, max(b[2] for b in printed) + 40
    ay0, ay1 = min(b[1] for b in printed) - 30, max(b[3] for b in printed) + 30
    Wp, Hp = lay["size_px"]
    drawn = [r for r in lay["rules"] if r["src"] == "govinfo"            # a line found in the scan outside the print (an
             or (r["box"][0] >= ax0 and r["box"][2] <= ax1               # edge of the page or of the photograph, from
                 and r["box"][1] >= ay0 and r["box"][3] <= ay1           # 2026-12-15: rec-16-397) is not drawn, nor one
                 and r["box"][0] >= 12 and r["box"][1] >= 12             # hugging the picture's edge (rec-16-1217: the
                 and r["box"][2] < Wp - 12 and r["box"][3] < Hp - 12)]  # columns ran to it, so the print's own extent)
    scan_ink = load_ink(work, "scan.png")
    drawn = settle_rules(drawn + reader_rules(lay, final, scan_ink), scan_ink)
    doc = dict(v=1, page=[pw, ph], title=title or "Retyped page", note_y=round(max(10, min(bottom - 18, 24)), 3),
               pieces=pieces,
               rules=[[r["kind"]] + [round(v / k, 3) for v in r["box"]] + [round(max(0.4, r.get("width_pt") or (r["stroke_px"] / k if r.get("stroke_px") else 0.5)), 3)]
                      for r in drawn],
               check=dict(px_per_pt=k, page_pt=[pw, ph],
                          lines=[dict(id=l["id"], col=l["col"], region_box=l["region_box"], baseline_fit=l["baseline_fit"],
                                      xh=l["xh"]) for l in items_of(lay)]))
    json.dump(doc, open(os.path.join(work, "plan.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    draw(doc, out_pdf)
    report["text_check"] = check_text(out_pdf, doc["check"], final)
    json.dump(report, open(os.path.join(work, "build_report.json"), "w"), indent=1, ensure_ascii=False)
    rep = dict(report)
    for kk in ("condensed", "squeezed", "overlaps"): rep[kk] = f"{len(report[kk])}: {report[kk][:4]}"
    print(json.dumps(rep, indent=1, ensure_ascii=False))
    return report


def draw(doc, out_pdf):
    """Draw a page from its plan (work/plan.json, made by build): every piece of type at its place, size, width and
    spacing, the rules, and the note at the foot. The plan holds every number, so the same plan always makes the same
    PDF, byte for byte, with the same fonts and reportlab (a finished page is kept as its plan and its text)."""
    from reportlab.pdfgen import canvas
    F = fonts(); pw, ph = doc["page"]
    c = canvas.Canvas(out_pdf, pagesize=(pw, ph), pageCompression=1, invariant=1)
    c.setTitle(doc["title"]); c.setSubject(NOTE); c.setCreator("retype.py")
    ps = doc["pieces"]
    for i, p in enumerate(ps):
        x = p["x"]
        more = i + 1 < len(ps) and ps[i + 1]["id"] == p["id"]          # another piece follows on the same line
        for j, t in enumerate(p["t"]):
            rs = runs(t, p["z"], F)
            draw_runs(c, x, p["y"], rs, p["hs"], p["tc"], space=j + 1 < len(p["t"]) or more)
            x += (width(rs) + p["tc"] * len(plain(t))) * p["hs"] / 100 + p["sp"]
    for kind, x0, y0, x1, y1, wd in doc["rules"]:
        c.setLineWidth(wd)
        if kind == "h": yy = ph - (y0 + y1) / 2; c.line(x0, yy, x1, yy)
        else: xx = (x0 + x1) / 2; c.line(xx, ph - y0, xx, ph - y1)
    c.setFont("Helvetica", 6.5); c.setFillGray(0.45)
    c.drawCentredString(pw / 2, doc["note_y"], NOTE)
    c.showPage(); c.save()


def check_text(pdf, lay, final):
    """Read the new PDF's own text back (pdftotext, word by word with positions) and compare every line with
    final.txt, exactly, punctuation and capitals included."""
    out = subprocess.run(["pdftotext", "-bbox", pdf, "-"], capture_output=True, text=True, check=True).stdout
    k = lay["px_per_pt"]; ph = lay["page_pt"][1]
    words = [(float(a), float(b), float(c_), float(d), html.unescape(w)) for a, b, c_, d, w in
             re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', out)]
    note = NOTE.split()
    got, stray = {}, []
    for x0, y0, x1, y1, w in words:
        cx = (x0 + x1) / 2; bl = y1 - 0.22 * (y1 - y0)
        best = None
        for l in items_of(lay):
            rx0, ry0, rx1, ry1 = l["region_box"]
            if not (rx0 / k - 3 <= cx <= rx1 / k + 3): continue
            d = abs(l["baseline_fit"] / k - bl)
            if d < max(2.5, 0.5 * l["xh"] / k) and (best is None or d < best[0]): best = (d, l["id"])
        if best: got.setdefault(best[1], []).append((x0, w))
        elif not (w in note and y0 > ph - 40): stray.append(w)
    bad = []
    for l in items_of(lay):
        t = final[l["id"]]
        want = [] if not_text(t) else tokens(t)
        have = [w for _, w in sorted(got.get(l["id"], []))]
        if have != want: bad.append(dict(line=l["id"], want=" ".join(want), got=" ".join(have)))
    return dict(lines_checked=len(items_of(lay)), lines_different=len(bad), different=bad[:20], words_on_no_line=stray[:20])


# ---------------------------------------------------------------- proof
def proof(work, new_pdf, out_pdf, per=14):
    """Proof sheets: every line of the scan with the same line of the retyped page right under it, both at the same
    size and position, so the two can be read against each other line by line. Also saved as pictures."""
    lay = json.load(open(os.path.join(work, "lines.json")))
    W, H = lay["size_px"]
    pre = os.path.join(work, "new300")
    subprocess.run(["pdftoppm", "-r", str(round(lay["px_per_pt"] * 72, 3)), "-gray", "-png", "-singlefile",
                    new_pdf, pre], check=True)
    g = np.array(Image.open(pre + ".png").convert("L"))      # at the build's own scale, cut or padded, never stretched
    new = np.full((H, W), 255, np.uint8)                     # (as in coverage)
    new[:min(H, g.shape[0]), :min(W, g.shape[1])] = g[:H, :W]
    scan = view_picture(work, (H, W))
    font = ImageFont.truetype(FONT_LABEL, 22); small = ImageFont.truetype(FONT_LABEL, 17)
    d = os.path.join(work, "proof"); os.makedirs(d, exist_ok=True)
    for f in os.listdir(d): os.remove(os.path.join(d, f))
    items = items_of(lay)
    pages = []
    for n in range(0, len(items), per):
        rows = []
        for l in items[n:n + per]:
            x0, _, x1, _ = l["region_box"]
            if l["col"] == "H" or l["col"] == "W": x0, x1 = l["box"][0] - 20, l["box"][2] + 20
            b = int(round(l["baseline_fit"])); xh = max(l["xh"], 8)
            hgt = max(l["caph"] or 0, 1.45 * xh)
            y0, y1 = b - int(hgt + 0.25 * xh) - 2, b + int(0.55 * xh) + 2
            rows.append((l["id"], scan[max(0, y0):y1, max(0, x0):x1], new[max(0, y0):y1, max(0, x0):x1]))
        wmax = max(r[1].shape[1] for r in rows) + 110
        sheet = Image.new("RGB", (wmax, sum(r[1].shape[0] * 2 + 22 for r in rows) + 40), "white")
        dr = ImageDraw.Draw(sheet)
        dr.text((10, 8), "Each pair: the scan (grey label) above, the retyped line (blue label) below", font=small, fill=(90, 90, 90))
        y = 40
        for lid, a, b in rows:
            dr.text((8, y + a.shape[0] // 2 - 12), lid, font=font, fill=(120, 120, 120))
            sheet.paste(Image.fromarray(a).convert("RGB"), (100, y)); y += a.shape[0]
            dr.text((8, y + b.shape[0] // 2 - 12), "new", font=small, fill=(30, 80, 200))
            sheet.paste(Image.fromarray(b).convert("RGB"), (100, y)); y += b.shape[0] + 22
            dr.line([(100, y - 11), (wmax - 10, y - 11)], fill=(215, 215, 215), width=1)
        fn = os.path.join(d, f"proof_{n // per + 1:02d}.png"); sheet.save(fn); pages.append(fn)
    imgs = [Image.open(p_).convert("RGB") for p_ in pages]
    imgs[0].save(out_pdf, save_all=True, append_images=imgs[1:], resolution=200)
    print(f"{len(pages)} proof pages: {out_pdf}")


# ---------------------------------------------------------------- coverage
def dilate1(a, r):
    """A row of True/False widened by r on each side."""
    if r <= 0 or not a.any(): return a.copy()
    c = np.concatenate([[0], np.cumsum(a.astype(np.int32))])
    i = np.arange(len(a))
    return (c[np.minimum(i + r + 1, len(a))] - c[np.maximum(i - r, 0)]) > 0


def words_by_line(pdf, lay):
    """The new page's words (pdftotext, with their boxes in the scan's pixels), given to the lines they stand on."""
    out = subprocess.run(["pdftotext", "-bbox", pdf, "-"], capture_output=True, text=True, check=True).stdout
    k = lay["px_per_pt"]
    got = {}
    for a_, b_, c_, d_, w in re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', out):
        x0, y0, x1, y1 = float(a_), float(b_), float(c_), float(d_)
        cx = (x0 + x1) / 2; bl = y1 - 0.22 * (y1 - y0)
        best = None
        for l in items_of(lay):
            rx0, ry0, rx1, ry1 = l["region_box"]
            if not (rx0 / k - 3 <= cx <= rx1 / k + 3): continue
            d = abs(l["baseline_fit"] / k - bl)
            if d < max(2.5, 0.5 * l["xh"] / k) and (best is None or d < best[0]): best = (d, l["id"])
        if best: got.setdefault(best[1], []).append((html.unescape(w), (int(x0 * k), int(math.ceil(x1 * k)))))
    return got


def coverage(work, new_pdf, per=12):
    """After build: every line of the scan against the same line of the new page, mark by mark, by machine. Where the
    scan's line has marks with no type over them, a word may be missing from the new page; where the new page has
    type with nothing under it in the scan, a word may be extra or out of place. This shows a word left out even
    where all the readings agreed (as when I skip a word and the comparison has nothing to flag). Writes coverage.json,
    coverage/sheet_NN.png (the lines with a gap: scan above, new page below, the gap marked in red) and side.png (the
    scan and the new page side by side, small, to see the whole layout at once)."""
    lay = json.load(open(os.path.join(work, "lines.json")))
    W, H = lay["size_px"]
    pre = os.path.join(work, "new300")
    subprocess.run(["pdftoppm", "-r", str(round(lay["px_per_pt"] * 72, 3)), "-gray", "-png", "-singlefile",
                    new_pdf, pre], check=True)
    # the new page drawn at the scale the build used for both directions (px_per_pt), then cut or padded to the
    # scan's size, never stretched: govinfo's page box is not always the scan's shape (p. 1217 of vol. 16 is 0.6%
    # taller), and squeezing the drawing to fit moved the lines near the foot of the page off their places
    g = np.array(Image.open(pre + ".png").convert("L"))
    newg = np.full((H, W), 255, np.uint8)
    hh, ww = min(H, g.shape[0]), min(W, g.shape[1])
    newg[:hh, :ww] = g[:hh, :ww]
    new = newg < 150
    text = load_ink(work, "text.png")
    masks = line_masks(lay, text)
    final = read_lines(os.path.join(work, "final.txt"))
    o = json.load(open(os.path.join(work, "ocr.json")))
    new_words = words_by_line(new_pdf, lay)
    gaps, checked = [], 0
    for l in items_of(lay):
        if not_text(final.get(l["id"], "")): continue
        checked += 1
        y0, x0, m = masks[l["id"]]
        b = int(round(l["baseline_fit"])); xh = max(l["xh"], 8)
        top, bot = b - int(1.3 * xh), b + int(0.15 * xh)
        sc = np.zeros(W, bool)
        r0, r1 = max(top - y0, 0), min(bot - y0, m.shape[0])
        if r1 > r0 and m.shape[1]: sc[x0:x0 + m.shape[1]] = m[r0:r1].any(0)
        rx0, _, rx1, _ = l["region_box"]
        nw = np.zeros(W, bool)
        nw[max(rx0, 0):rx1] = new[max(top, 0):bot, max(rx0, 0):rx1].any(0)
        # word by word, by the words the reading programs found in the scan (their boxes; a run of capitals set
        # wide apart is still one word), and by the words of the new page (pdftotext's boxes): a word with little
        # or nothing over it (or under it) is a gap. Words of one letter are left to the readings: the build sets
        # them where they fall between their neighbours, so they can stand a little off the scan's; one I left out
        # is a flag when a reading program has it, and one I added is a flag because neither has it
        near_new, near_scan = dilate1(nw, max(2, int(0.3 * xh))), dilate1(sc, max(2, int(0.3 * xh)))
        seen = []
        for src, w, bx in ([("tesseract", w_[0], w_[2]) for w_ in o[l["id"]]["tess"] if w_[1] >= 30]
                           + [("govinfo", w_[0], w_[1]) for w_ in o[l["id"]]["gov"]]):
            g0, g1 = int(bx[0]), int(math.ceil(bx[2]))
            if g1 - g0 < 0.5 * xh or len(re.sub(r"[^A-Za-z0-9]", "", w)) < 2: continue
            if any(min(g1, s1) - max(g0, s0) > 0.5 * (g1 - g0) for s0, s1 in seen): continue
            ink = sc[g0:g1]
            if ink.sum() < 2: continue
            seen.append((g0, g1))
            share = float((ink & near_new[g0:g1]).sum()) / float(ink.sum())
            if share < 0.3:
                gaps.append(dict(line=l["id"], kind="scan word with little or no type over it", word=w, read_by=src,
                                 x0=g0, x1=g1, covered=round(share, 2)))
        for w, (g0, g1) in new_words.get(l["id"], []):
            ink = nw[g0:g1]
            if g1 - g0 < 0.5 * xh or ink.sum() < 2 or len(re.sub(r"[^A-Za-z0-9]", "", w)) < 2: continue
            share = float((ink & near_scan[g0:g1]).sum()) / float(ink.sum())
            if share < 0.3:
                gaps.append(dict(line=l["id"], kind="new word with little or nothing under it in the scan", word=w,
                                 x0=g0, x1=g1, covered=round(share, 2)))
    rep = dict(lines_checked=checked, gaps=len(gaps), lines_with_gaps=sorted({g["line"] for g in gaps}), list=gaps)
    json.dump(rep, open(os.path.join(work, "coverage.json"), "w"), indent=1)
    # the sheets: each line with a gap, the scan above and the new page below, the gaps underlined in red
    scan = view_picture(work, (H, W))
    d = os.path.join(work, "coverage"); os.makedirs(d, exist_ok=True)
    for f in os.listdir(d): os.remove(os.path.join(d, f))
    byid = {l["id"]: l for l in items_of(lay)}
    font = ImageFont.truetype(FONT_LABEL, 20)
    gl = rep["lines_with_gaps"]
    for n in range(0, len(gl), per):
        rows = []
        for lid in gl[n:n + per]:
            l = byid[lid]; x0, _, x1, _ = l["region_box"]
            if l["col"] in ("H", "W"): x0, x1 = l["box"][0] - 20, l["box"][2] + 20
            b = int(round(l["baseline_fit"])); xh = max(l["xh"], 8)
            y0, y1 = b - int(max(l["caph"] or 0, 1.45 * xh) + 0.25 * xh) - 2, b + int(0.55 * xh) + 2
            a = Image.fromarray(scan[max(0, y0):y1, max(0, x0):x1]).convert("RGB")
            c = Image.fromarray(newg[max(0, y0):y1, max(0, x0):x1]).convert("RGB")
            rows.append((lid, a, c, [g for g in gaps if g["line"] == lid], max(0, x0)))
        wmax = max(r_[1].width for r_ in rows) + 110
        sheet = Image.new("RGB", (wmax, sum(r_[1].height * 2 + 34 for r_ in rows) + 10), "white")
        dr = ImageDraw.Draw(sheet); y = 6
        for lid, a, c, gs, ox in rows:
            dr.text((6, y + a.height // 2 - 12), lid, font=font, fill=(120, 120, 120))
            sheet.paste(a, (100, y)); y += a.height
            dr.text((6, y + c.height // 2 - 12), "new", font=font, fill=(30, 80, 200))
            sheet.paste(c, (100, y)); y += c.height + 4
            for g in gs:
                col = (210, 0, 0) if g["kind"].startswith("scan") else (0, 140, 0)     # red: scan word; green: new word
                dr.rectangle([100 + g["x0"] - ox, y, 100 + g["x1"] - ox, y + 5], fill=col)
            y += 30
        sheet.save(os.path.join(d, f"sheet_{n // per + 1:02d}.png"))
    # side by side, small: the whole layout
    sw = 820
    sa = Image.fromarray(scan).convert("L").resize((sw, round(H * sw / W)), Image.LANCZOS)
    sb = Image.fromarray(newg).resize((sw, round(H * sw / W)), Image.LANCZOS)
    side = Image.new("L", (2 * sw + 30, sa.height + 30), 255)
    ImageDraw.Draw(side).text((10, 4), "the scan", font=font, fill=90)
    ImageDraw.Draw(side).text((sw + 40, 4), "the retyped page", font=font, fill=90)
    side.paste(sa, (0, 30)); side.paste(sb, (sw + 30, 30)); side.save(os.path.join(work, "side.png"))
    print(f"coverage: {checked} lines checked, {len(gaps)} gap(s)"
          + (f" on {', '.join(gl)}: look at {d}/" if gaps else "") + f"; the whole page side by side: {work}/side.png")
    return rep


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "layout": layout(sys.argv[2], sys.argv[3])
    elif cmd == "rules":
        o_, n_ = redo_rules(sys.argv[2], sys.argv[3], write="--dry" not in sys.argv[4:])
        print("before:", *[(r["kind"], r["src"], r["box"]) for r in o_], sep="\n  ")
        print("after:", *[(r["kind"], r["src"], r["box"]) for r in n_], sep="\n  ")
    elif cmd == "ocr": ocr(sys.argv[2])
    elif cmd == "machine": machine(sys.argv[2])
    elif cmd == "compare": compare(sys.argv[2], full="--full" in sys.argv[3:])
    elif cmd == "decide": decide(sys.argv[2])
    elif cmd == "strips": strips(sys.argv[2], json.load(open(os.path.join(sys.argv[2], "lines.json"))),
                                 load_ink(sys.argv[2], "scan.png"))
    elif cmd == "coverage": coverage(sys.argv[2], sys.argv[3])
    elif cmd == "build": build(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
    elif cmd == "proof": proof(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == "draw": draw(json.load(open(sys.argv[2], encoding="utf-8")), sys.argv[3])
    else: sys.exit(__doc__)
