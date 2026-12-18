"""Review helper: the text between the markers before and after each given footnote number.
Usage: markctx.py <prefix> n [n ...]"""
import json, sys, os
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick")
d = json.load(open(os.path.join(R, sys.argv[1] + "_doc.json")))
stream = []
for bi, b in enumerate(d["doc"]):
    for t in b["toks"]:
        if t.get("pb"): stream.append(("pb", t["pb"]))
        elif "mark" in t: stream.append(("mark", t["mark"]))
        elif t.get("t"): stream.append(("w", t["t"]))
    stream.append(("w", "¶"))
pos = {v: i for i, (k, v) in enumerate(stream) if k == "mark"}
for n in map(int, sys.argv[2:]):
    a = max([pos[m] for m in pos if m < n], default=0)
    b = min([pos[m] for m in pos if m > n], default=len(stream))
    seg = stream[a:b + 1]
    print(n, ":", " ".join(f"[{v}]" if k == "mark" else f"<p{v}>" if k == "pb" else v for k, v in seg)[-700:])
    print()
