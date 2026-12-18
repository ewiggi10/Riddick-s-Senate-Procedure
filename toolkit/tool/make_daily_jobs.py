"""Cutting jobs for the daily-edition citations (and the Record pages standing in for post-1946 Senate Journal
citations), using the permanent-edition pages that daily_direct.py matched by their wording.

Usage: make_daily_jobs.py <prefix>
Reads riddick/<prefix>_daily_final.json and riddick/<prefix>_jobs.json (the ordinary Record jobs);
writes riddick/<prefix>_jobs_daily.json and riddick/<prefix>_refjob_daily.json.
Each piece carries its own day file (a Senate or a House part of the day), so one citation can hold both.
"""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_jobs import spec

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick")
P = sys.argv[1]
fin = json.load(open(os.path.join(R, f"{P}_daily_final.json")))
old = json.load(open(os.path.join(R, f"{P}_jobs.json")))
old_by_key = {j["key"]: j for j in old}
jobs, refjob = {}, {}
for key, r in fin.items():
    if not r["pieces"]:
        print("no pages for", key); continue
    pages = []
    for pc in r["pieces"]:
        for printed in range(pc["first"], pc["last"] + 1):
            if any(p["printed"] == printed and p["url"] == pc["pdf"] for p in pages): continue
            pages.append(dict(url=pc["pdf"], gfirst=pc["gfirst"], glast=pc["glast"], printed=printed,
                              title=pc["gtitle"], date=pc["gdate"], volume=pc["volume"], part=pc["part"], gid=pc["gid"]))
    pages.sort(key=lambda p: p["printed"])      # the bound volume's order (a day's Senate pages come before its House pages)
    jk = json.dumps([(p["url"], p["printed"]) for p in pages])
    if jk in old_by_key:                        # the very same pages are already cut for an ordinary citation
        refjob[key] = jk; continue
    if jk not in jobs:
        fname = "rec/%s_p%s.pdf" % (pages[0]["date"], spec(sorted({p["printed"] for p in pages})))
        same = [j for j in old if j["file"] == fname]
        if same:                                 # same day and pages as an ordinary citation's file: share it
            refjob[key] = same[0]["key"]; continue
        jobs[jk] = dict(key=jk, file=fname, pages=pages)
    refjob[key] = jk
names = [j["file"] for j in jobs.values()]
assert len(names) == len(set(names)), "file name clash"
json.dump(list(jobs.values()), open(os.path.join(R, f"{P}_jobs_daily.json"), "w"), indent=0)
json.dump(refjob, open(os.path.join(R, f"{P}_refjob_daily.json"), "w"), indent=0)
print(len(jobs), "jobs for", len(refjob), "citations;", sum(len(j["pages"]) for j in jobs.values()), "pages")
