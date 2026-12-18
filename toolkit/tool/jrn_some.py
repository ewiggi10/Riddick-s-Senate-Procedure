"""Re-run journal.run for some Journal cites only (after cite_fixes changed their sess or dates) and merge into the results.
Usage: jrn_some.py <doc.json> <site> <results.json> <fixes.json> KEY [KEY ...]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import journal
from cites import footnote_refs
d = json.load(open(sys.argv[1])); site = sys.argv[2]; res = json.load(open(sys.argv[3]))
cfix = json.load(open(sys.argv[4])).get("cite_fixes", {}); want = set(sys.argv[5:]); refs = {}
for f in d["fns"]:
    _, rs = footnote_refs(f["n"], f["text"], f.get("days", ()))
    for k, r in enumerate(rs):
        key = "%d.%d" % (f["n"], k)
        if r and r["kind"] == "journal" and key in want:
            fx = cfix.get(key, {})
            if fx.get("sess"): r = dict(r, sess=fx["sess"])
            if fx.get("dates"): r = dict(r, dates=fx["dates"])
            if fx.get("pages"): r = dict(r, pages=[dict(pfx=None, first=a, last=b) for a, b in fx["pages"]])
            refs[key] = r
out = journal.run(refs, site)
res.update(out); json.dump(res, open(sys.argv[3], "w"), indent=1)
for k, v in out.items(): print(k, json.dumps(v)[:300])
