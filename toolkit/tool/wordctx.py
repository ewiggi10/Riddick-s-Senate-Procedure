"""Review helper: each place a token occurs in the chapter text, with its neighbours. wordctx.py <prefix> tok [tok ...]"""
import json, sys, os
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick")
d = json.load(open(os.path.join(R, sys.argv[1] + "_doc.json")))
want = set(sys.argv[2:])
page = None
for b in d["doc"]:
    ts = []
    for t in b["toks"]:
        if t.get("pb"): page = t["pb"]; continue
        ts.append((t.get("t") or ("[%s]" % t["mark"] if "mark" in t else ""), page))
    for i, (w, p) in enumerate(ts):
        if w in want:
            print(p, w, "|", " ".join(x for x, _ in ts[max(0, i - 7):i + 7]))
