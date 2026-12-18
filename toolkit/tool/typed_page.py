"""Put a page typed from the picture into a chapter's word list, for a page whose scan has no usable text layer
(Committee on Aging p. 336: govinfo's text there is a garbled title and heading, and no body text at all).

Usage:  python3 typed_page.py <prefix> <first book page> <typed.json>
typed.json: {"page": book page, "lines": [[left, right, top, height, "text"], ...]}, positions in points from the top
left of the scan (read off the picture: e.g. tesseract's line boxes at 300 dpi times 72/300), height the type size the
tools expect for the line's kind (chapter.py's cls(): title 15.5, heading 11.2, body 10.2, small/quoted 8.46,
opening text 8.0). Each line's words are spread over [left, right] in proportion to their length.
The page's words are replaced, except the VerDate line at the foot (dropped by chapter.py anyway). The original
word list is kept as riddick/<prefix>_bbox_orig.html (once). Run before run_text.sh, and again after changing typed.json.
"""
import json, os, re, shutil, sys, html
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick")
P, FIRST, TJ = sys.argv[1], int(sys.argv[2]), sys.argv[3]
bb = os.path.join(R, P + "_bbox.html"); orig = os.path.join(R, P + "_bbox_orig.html")
if not os.path.exists(orig): shutil.copy(bb, orig)
t = json.load(open(TJ)); k = t["page"] - FIRST
src = open(orig).read()
pages = list(re.finditer(r"(<page width=\"[\d.]+\" height=\"[\d.]+\">)(.*?)(</page>)", src, re.S))
m = pages[k]
keep = [w.group(0) for w in re.finditer(r'<word xMin="[\d.]+" yMin="([\d.]+)"[^>]*>.*?</word>', m.group(2)) if float(w.group(1)) >= 740]
out = []
for x0, x1, top, h, text in t["lines"]:
    ws = text.split(); tot = sum(len(w) for w in ws) + len(ws) - 1; x = x0; per = (x1 - x0) / max(tot, 1)
    for w in ws:
        e = x + per * len(w)
        out.append(f'<word xMin="{x:.6f}" yMin="{top:.6f}" xMax="{e:.6f}" yMax="{top + h:.6f}">{html.escape(w, quote=False)}</word>')
        x = e + per
body = "\n" + "\n".join(out + keep) + "\n"
new = src[:m.start(2)] + body + src[m.end(2):]
open(bb, "w").write(new)
print(f"p. {t['page']}: {len(out)} typed words in {len(t['lines'])} lines; original kept in {orig}")
