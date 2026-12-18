"""Estimate which permanent-edition (bound) page holds a daily-edition S page.

Model: within a session, daily S page = x + c(x), where x counts the Senate's bound pages from the start of the session
(1 = the first Senate page) and c(x) is a slowly drifting offset (the daily edition runs a few percent shorter).
Every dated S-page citation elsewhere in Riddick's gives an interval constraint (we know the day, not the spot in the day).
For each target we fit c locally, c(x) = c0 + b (x - x_ref), over the samples near the target's date, and report the range
of bound pages consistent with all of them."""
import json, datetime, sys
import numpy as np

import os
_R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick")
sd = json.load(open(os.path.join(_R, "senate_days.json"))); samples = json.load(open(os.path.join(_R, "daily_samples.json")))
YEAR_VOL = {1980: "126", 1987: "133", 1988: "134", 1989: "135", 1990: "136"}

def table(v):
    cb, t = 0, {}
    for d in sd[v]:
        n = d["l"] - d["f"] + 1
        t[d["date"]] = dict(CB=cb, n=n, f=d["f"], l=d["l"], pdf=d["pdf"], id=d["id"])
        cb += n
    return t
TAB = {v: table(v) for v in sd}

def sample_rows(year):
    t = TAB[YEAR_VOL[year]]; rows = {}
    for o in samples:
        if o["date"][0] != year: continue
        k = datetime.date(*o["date"]).isoformat()
        if k in t: rows[(k, o["s"])] = (datetime.date(*o["date"]), o["s"], t[k]["CB"], t[k]["n"])
    return list(rows.values())

def feasible(rows, x_ref, bs):
    """For each slope b, the interval of c0 allowed by every row (None if empty)."""
    out = {}
    for b in bs:
        lo, hi = -1e9, 1e9
        for (_, s, CB, n) in rows:
            l = s - (1 + b) * (CB + n) + b * x_ref
            h = s - (1 + b) * (CB + 1) + b * x_ref
            lo, hi = max(lo, l), min(hi, h)
        out[b] = (lo, hi) if lo <= hi else None
    return out

def drop_outliers(rows, x_ref, bs):
    rows = list(rows)
    while rows:
        f = feasible(rows, x_ref, bs)
        if any(v for v in f.values()): return rows
        # remove the row whose removal leaves the widest feasible set
        best = None
        for i in range(len(rows)):
            r2 = rows[:i] + rows[i + 1:]
            f2 = feasible(r2, x_ref, bs)
            w = max([(v[1] - v[0]) for v in f2.values() if v] or [-1])
            if best is None or w > best[0]: best = (w, i)
        rows.pop(best[1])
    return rows

def estimate(date, s, window=40):
    year = date.year; v = YEAR_VOL[year]; t = TAB[v]
    k = date.isoformat()
    if k not in t: return dict(error="no Senate day granule for %s" % k)
    T = t[k]; x_ref = T["CB"] + 1
    rows = [r for r in sample_rows(year) if abs((r[0] - date).days) <= window]
    bs = np.linspace(-0.045, -0.01, 71)
    kept = drop_outliers(rows, x_ref, bs)
    dropped = [r for r in rows if r not in kept]
    f = feasible(kept, x_ref, bs)
    Bs = []
    for b, iv in f.items():
        if not iv: continue
        for c0 in (iv[0], iv[1]):
            x = (s - c0 + b * x_ref) / (1 + b)
            Bs.append(T["f"] + (x - x_ref))
    if not Bs: return dict(error="no consistent fit")
    lo, hi = min(Bs), max(Bs)
    return dict(lo=lo, hi=hi, day_first=T["f"], day_last=T["l"], n_samples=len(kept), dropped=[(str(r[0]), r[1]) for r in dropped],
                pdf=T["pdf"], id=T["id"])

if __name__ == "__main__":
    targets = json.load(open(sys.argv[1]))
    for tg in targets:
        d = datetime.date(*tg["dates"][0])
        if d.year not in YEAR_VOL: print(tg["key"], "no volume table for", d.year); continue
        for pr in tg["pages"]:
            e = estimate(d, pr["first"])
            if "error" in e: print(tg["key"], tg["label"], e["error"]); continue
            print("%-6s %-45s S%-6d -> bound %.1f..%.1f (width %.1f)  day %d-%d  samples %d dropped %s" % (
                tg["key"], tg["label"][:45], pr["first"], e["lo"], e["hi"], e["hi"] - e["lo"], e["day_first"], e["day_last"], e["n_samples"], e["dropped"]))
