"""Review helper: which day's proceedings hold a bound-Record page.  pagefind.py <year>[,<year>...] <page> [<page> ...]
Searches every day of the given years (all their volumes and parts), so a misprinted date can be checked."""
import datetime, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import locate_all as L
years = [int(y) for y in sys.argv[1].split(",")]
for page in map(int, sys.argv[2:]):
    for y in years:
        hits = []
        for v in L.candidate_volumes(y):
            for p in L.parts_of(v):
                for g in L.day_granules(p["pkg"]):
                    if g["f"] <= page <= g["l"] and g["date"].year == y:
                        hits.append(f"vol {v}: {g['title']} (pp. {g['f']}-{g['l']})")
        print(page, y, "->", "; ".join(hits) or "not in that year's volumes")
