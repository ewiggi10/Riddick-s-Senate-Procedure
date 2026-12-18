import json, sys, os, re
sys.path.insert(0, os.path.dirname(__file__))
from daily_search import page_text, terms
res = json.load(open(sys.argv[1])); clauses = json.load(open(sys.argv[2]))
which = sys.argv[3].split(",") if len(sys.argv) > 3 else None
ntop = int(sys.argv[4]) if len(sys.argv) > 4 else 2
for k, v in res.items():
    if "error" in v: continue
    n = v["keys"][0].split(".")[0]
    if which and n not in which: continue
    q = set(terms(clauses[n]["clause"]))
    print("#####", k, v["keys"], "| RIDDICK:", clauses[n]["clause"][:300])
    for B, sc in v["best"][:ntop]:
        L = page_text(v["pdf"], B - v["day"][0])
        best = (0, 0)
        for i in range(len(L)):
            w = " ".join(L[i:i + 8]).lower()
            hits = len(q & set(terms(w))) + 2 * len(re.findall(r"presiding officer|the chair", w))
            if hits > best[0]: best = (hits, i)
        i = best[1]
        print("  -- bound p.%d (score %s) header: %s" % (B, sc, L[0][:70]))
        print("     " + " / ".join(L[max(1, i - 3): i + 14])[:1300])
