"""Turn located Record citations into cutting jobs (one PDF per citation; identical citations share a file)."""
import json, sys, datetime, os
sys.path.insert(0, os.path.dirname(__file__))
import locate_all as L


def spec(pages):
    """[(printed...)] -> '566-568_570'"""
    out, run = [], []
    for p in pages:
        if run and p == run[-1] + 1: run.append(p)
        else:
            if run: out.append(run)
            run = [p]
    if run: out.append(run)
    return "_".join(str(r[0]) if len(r) == 1 else "%d-%d" % (r[0], r[-1]) for r in out)


def build(loc, fixes):
    jobs, refjob = {}, {}
    for key, r in loc.items():
        fx = fixes.get(key, {})
        if fx.get("daily"): continue
        pieces = r["pieces"]
        if fx.get("dates") or fx.get("pages"):
            rr = dict(r)
            if fx.get("dates"): rr["dates"] = fx["dates"]
            if fx.get("pages"): rr["pages"] = [dict(pfx=None, first=a, last=b) for a, b in fx["pages"]]
            pieces, probs = L.locate_ref(rr)
            if probs: print("still missing", key, probs)
        if not pieces: continue
        pages = []
        for pc in pieces:
            for printed in range(pc["first"], pc["last"] + 1):
                pages.append(dict(url=pc["pdf"], gfirst=pc["gfirst"], glast=pc["glast"], printed=printed,
                                  title=pc["title"], date=pc["date"], volume=pc["volume"], part=pc["part"], gid=pc["id"]))
        jk = json.dumps([(p["url"], p["printed"]) for p in pages])
        if jk not in jobs:
            fname = "rec/%s_p%s.pdf" % (pages[0]["date"], spec([p["printed"] for p in pages]))
            jobs[jk] = dict(key=jk, file=fname, pages=pages)
            if fx.get("nofile"): jobs[jk]["nofile"] = True     # page not in govinfo's scan: keep the day's details, cut nothing
        refjob[key] = jk
    return list(jobs.values()), refjob


if __name__ == "__main__":
    loc = json.load(open(sys.argv[1]))
    fixes = json.load(open(sys.argv[2])).get("cite_fixes", {})
    jobs, refjob = build(loc, fixes)
    names = [j["file"] for j in jobs]
    assert len(names) == len(set(names)), "file name clash"
    json.dump(jobs, open(sys.argv[3], "w"), indent=0)
    json.dump(refjob, open(sys.argv[4], "w"), indent=0)
    print(len(jobs), "jobs for", len(refjob), "citations;", sum(len(j["pages"]) for j in jobs), "pages")
