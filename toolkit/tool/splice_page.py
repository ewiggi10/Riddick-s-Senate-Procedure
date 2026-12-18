"""Put a page from another scan of Riddick's into a chapter's word-box file, in place of a bad page.

govinfo's scan of the book (GPO-RIDDICK-1992) prints p. 141 a second time where p. 131 belongs (part 8,
Amendments Between Houses), and p. 131 itself is missing. The same book is in govinfo's Serial Set
(SERIALSET-13963_00_00-002-0028-0000, Serial No. 13963, S. Doc. 101-28), scanned and OCRed separately; its pages
are at book page + 23. This tool:
  - cuts the chapter's pages from the Serial Set copy (riddick/ss/<prefix>_ss.pdf) and reads their word boxes,
  - fits, on every other page of the chapter, how the Serial Set's coordinates map onto govinfo's (about
    x' = 0.94 x + 120, y' = 0.94 y + 114) and what type size each Serial Set word height stands for,
  - writes the bad page's words from the Serial Set copy, moved and resized that way, into riddick/<prefix>_bbox.html
    (the original is kept as <prefix>_bbox_orig.html).
The Serial Set's OCR glues footnote markers to words ("made.35") and misreads a few ("3®" for 39); fix those with
"word_fixes" ({page: {word: replacement}}) in the chapter's fixes file under config.splice.

Usage: splice_page.py <prefix> <first book page> <bad book page> [...]
"""
import json, os, re, subprocess, sys, statistics, collections, shutil
sys.path.insert(0, os.path.dirname(__file__))
from chapter import load_words, cls
from cutrange import open_remote, cut

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick")
SS_URL = "https://www.govinfo.gov/content/pkg/SERIALSET-13963_00_00-002-0028-0000/pdf/SERIALSET-13963_00_00-002-0028-0000.pdf"
SS_OFFSET = 23          # Serial Set page index (0-based) = book page + 23
# book pages that govinfo's GPO-RIDDICK scan lacks, and what it has in their place (found by pagecheck.py, whole book)
GPO_BAD = {131: "the scan of the chapter \u201cAmendments Between Houses\u201d repeats p. 141 in its place"}
# book pages that govinfo's GPO-RIDDICK scan has but that are hard to read there, where the Serial Set copy is clear:
# cross-references (xrefs.py) take them from the Serial Set copy too, and the page says why (owner's rule: a cleaner
# scan first, before any retyping). Found by the readability check (LEGIBILITY.md), seen by eye in both copies.
GPO_HARD = {185: "govinfo's own scan of p. 185 is hard to read: type drops out along its right edge, taking digits of the page numbers and dates in footnote 190 with it"}
# a representative govinfo word height for each type size the classifier knows (chapter.cls)
REP = {"title": 15.0, "head": 11.3, "body": 10.5, "small": 8.9, "intro": 7.5, "fn": 7.1, "mark": 6.0, "fnnum": 4.1}


def norm(t): return re.sub(r"[^A-Za-z0-9]", "", t).lower()


def ss_pages(prefix, first, last):
    os.makedirs(os.path.join(R, "ss"), exist_ok=True)
    pdf = os.path.join(R, "ss", "%s_ss.pdf" % prefix)
    if not os.path.exists(pdf):
        rf, rd = open_remote(SS_URL)
        open(pdf, "wb").write(cut(rd, list(range(first + SS_OFFSET, last + SS_OFFSET + 1))))
    bbox = os.path.join(R, "ss", "%s_ss_bbox.html" % prefix)
    subprocess.run(["pdftotext", "-bbox", pdf, bbox], check=True)
    return pdf, bbox


def ss_page(page):
    """One book page cut from the Serial Set copy, as a PDF file (cached in riddick/ss/p<page>.pdf); for GPO_BAD pages."""
    os.makedirs(os.path.join(R, "ss"), exist_ok=True)
    f = os.path.join(R, "ss", "p%d.pdf" % page)
    if not os.path.exists(f):
        rf, rd = open_remote(SS_URL)
        data = cut(rd, [page + SS_OFFSET])
        open(f + ".tmp", "wb").write(data); os.replace(f + ".tmp", f)
    return f


def fit(A, B, skip):
    """Linear maps x, y (Serial Set -> govinfo) and a height table, from words found once on both versions of a page."""
    xs, ys, hmap = [], [], collections.defaultdict(list)
    for i in range(min(len(A), len(B))):
        if i in skip: continue
        ca = collections.Counter(norm(w["t"]) for w in A[i]); cb = collections.Counter(norm(w["t"]) for w in B[i])
        da = {norm(w["t"]): w for w in A[i] if ca[norm(w["t"])] == 1 and len(norm(w["t"])) >= 3}
        for w in B[i]:
            k = norm(w["t"])
            if cb[k] == 1 and k in da:
                a = da[k]
                if len(k) >= 4: xs.append((w["x"], a["x"], w["x1"], a["x1"])); ys.append((w["y"], a["y"], w["y1"], a["y1"]))
                hmap[round(w["h"])].append(cls(a["h"]))
    import numpy as np
    bx = np.polyfit([p[0] for p in xs] + [p[2] for p in xs], [p[1] for p in xs] + [p[3] for p in xs], 1)
    by = np.polyfit([p[0] for p in ys] + [p[2] for p in ys], [p[1] for p in ys] + [p[3] for p in ys], 1)
    table = {h: collections.Counter(v).most_common(1)[0][0] for h, v in hmap.items()}
    return bx, by, table, {h: dict(collections.Counter(v)) for h, v in hmap.items()}


def page_html(ws):
    out = ['  <page width="612.000000" height="792.000000">']
    for w in ws:
        t = w["t"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
        out.append('    <word xMin="%.6f" yMin="%.6f" xMax="%.6f" yMax="%.6f">%s</word>' % (w["x"], w["y"], w["x1"], w["y1"], t))
    out.append("  </page>")
    return "\n".join(out)


def main(prefix, first, bad_pages):
    fx = json.load(open(os.path.join(os.path.dirname(__file__), "fixes", prefix + ".json")))
    sp = fx.get("config", {}).get("splice", {})
    word_fixes = {int(k): v for k, v in sp.get("word_fixes", {}).items()}
    sizes = {int(k): v for k, v in sp.get("sizes", {}).items()}     # {page: {word text: type size}} to override
    path = os.path.join(R, "%s_bbox.html" % prefix)
    orig = os.path.join(R, "%s_bbox_orig.html" % prefix)
    if not os.path.exists(orig): shutil.copy(path, orig)
    html = open(orig).read()
    A = load_words(orig)
    last = first + len(A) - 1
    _, bbox = ss_pages(prefix, first, last)
    B = load_words(bbox)
    skip = {p - first for p in bad_pages}
    bx, by, table, counts = fit(A, B, skip)
    print("x' = %.4f x + %.1f   y' = %.4f y + %.1f" % (bx[0], bx[1], by[0], by[1]))
    print("Serial Set height -> type size:", {h: table[h] for h in sorted(table)}, counts)
    pages = re.findall(r"  <page width=\"[\d.]+\" height=\"[\d.]+\">.*?</page>", html, re.S)
    for p in bad_pages:
        i = p - first
        ws = []
        for w in B[i]:
            t = word_fixes.get(p, {}).get(w["t"], w["t"])
            k = sizes.get(p, {}).get(w["t"]) or table.get(round(w["h"])) or cls(w["h"] * 0.89)
            x0, x1 = bx[0] * w["x"] + bx[1], bx[0] * w["x1"] + bx[1]
            # keep the word's own vertical centre; give it the height of its type size
            c = by[0] * (w["y"] + w["y1"]) / 2 + by[1]; h = REP[k]
            ws.append(dict(x=x0, x1=x1, y=c - h / 2, y1=c + h / 2, t=t))
        html = html.replace(pages[i], page_html(ws), 1)
        print("page %d: %d words from the Serial Set copy" % (p, len(ws)))
    open(path, "w").write(html)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), [int(x) for x in sys.argv[3:]])
