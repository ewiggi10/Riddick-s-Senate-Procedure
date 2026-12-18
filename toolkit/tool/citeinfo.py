"""Review helper: for citation keys, show the footnote, the sentence it supports, the cited day's Senate pages and where the page was found.
citeinfo.py <chapter> <key> [<key> ...]"""
import json, sys, os, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import locate_all as L
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick")
ch = sys.argv[1]
d = json.load(open(f"{R}/{ch}_doc.json")); loc = json.load(open(f"{R}/{ch}_loc.json"))
fns = {f["n"]: f for f in d["fns"]}
ctx = {}
for b in d["doc"]:
    toks = b.get("toks", [])
    for j, t in enumerate(toks):
        if t.get("mark"): ctx.setdefault(t["mark"], " ".join(x.get("t", "") for x in toks[max(0, j - 45):j]))
for key in sys.argv[2:]:
    n = int(key.split(".")[0]); v = loc.get(key)
    print(f"=== {key}: {v['label'] if v else '?'}")
    print("  text: …" + ctx.get(n, "?")[-300:])
    if not v: continue
    for dt in v["dates"]:
        day = datetime.date(*dt); hits = []
        for vol in L.candidate_volumes(day.year):
            for p in L.parts_of(vol):
                for g in L.day_granules(p["pkg"]):
                    if g["date"] == day: hits.append(f"{g['title']} pp. {g['f']}-{g['l']}")
        print(f"  cited day {day}: " + ("; ".join(hits) or "no Record for that day"))
    for pc in v["pieces"]: print(f"  found: {pc['title']} (pp. {pc['gfirst']}-{pc['glast']}), pages {pc['first']}-{pc['last']}")
