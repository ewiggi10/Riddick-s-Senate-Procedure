"""Review helper: the chapter's text as assembled, one block per paragraph, with [n] footnote markers and <p.N> page
breaks, then the footnotes. Usage: dumpdoc.py <prefix> [out file]"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from assemble import text_of
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick")
d = json.load(open(os.path.join(R, sys.argv[1] + "_doc.json")))
out = []
for bi, b in enumerate(d["doc"]):
    toks = []
    for t in b["toks"]:
        if t.get("pb"): toks.append(dict(t="<p.%d>" % t["pb"]))
        elif "mark" in t: toks.append(dict(t="[%d]" % t["mark"]))
        elif t.get("t"): toks.append(dict(t=t["t"]))
    kind = b["type"] + ("/" + b.get("lvl", "") if b.get("lvl") else "") + ("/" + b.get("style", "") if b.get("style") else "")
    out.append("%d %s: %s" % (bi, kind, text_of(toks)))
out.append("")
for f in d["fns"]:
    out.append("fn %d (p.%d): %s" % (f["n"], f["page"], f["text"]))
s = "\n".join(out)
if len(sys.argv) > 2: open(sys.argv[2], "w").write(s)
else: print(s)
