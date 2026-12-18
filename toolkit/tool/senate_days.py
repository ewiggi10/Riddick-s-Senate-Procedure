"""Every Senate day granule (date, first and last bound page) for a bound Record volume."""
import json, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from locate_all import parts_of, day_granules
from concurrent.futures import ThreadPoolExecutor

def senate_days(v):
    ps = parts_of(v)
    with ThreadPoolExecutor(6) as ex:
        allg = list(ex.map(lambda p: day_granules(p["pkg"]), ps))
    out = []
    for p, gs in zip(ps, allg):
        for g in gs:
            if g["senate"]:
                out.append(dict(date=g["date"].isoformat(), f=g["f"], l=g["l"], id=g["id"], pdf=g["pdf"], part=p["pkg"], title=g["title"]))
    out.sort(key=lambda g: (g["f"]))
    return out

if __name__ == "__main__":
    res = {}
    for v in map(int, sys.argv[2:]):
        res[v] = senate_days(v)
        print(v, len(res[v]), "senate day granules;", res[v][0]["date"], "->", res[v][-1]["date"], flush=True)
    json.dump(res, open(sys.argv[1], "w"), indent=0)
