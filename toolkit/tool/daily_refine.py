"""Predict bound pages for S-page citations from verified anchors (interpolating the drift), then rank nearby pages by text."""
import json, sys, os, re, math, datetime
sys.path.insert(0, os.path.dirname(__file__))
import daily_map as dm
from daily_search import page_text, terms

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick")
anch = json.load(open(os.path.join(R, "daily_anchors.json")))["verified"]
clauses = json.load(open(os.path.join(R, "daily_clauses.json")))
refs = json.load(open(os.path.join(R, "daily_refs.json")))
VOL = {"1987": "133", "1988": "134", "1989": "135", "1990": "136", "1980": "126"}

def anchor_pts(v):
    T = dm.TAB[v]; pts = []
    for k, (d, s, B) in anch.items():
        if VOL[d[:4]] != v: continue
        t = T[d]; x = t["CB"] + (B - t["f"]) + 1; pts.append((x, s - x))
    return sorted(set(pts))

def predict(d, s):
    v = VOL[d[:4]]; T = dm.TAB[v]; t = T[d]; pts = anchor_pts(v)
    if not pts: return None
    def c_at(x):
        before = [p for p in pts if p[0] <= x]; after = [p for p in pts if p[0] > x]
        if before and after:
            (x0, c0), (x1, c1) = before[-1], after[0]
            return c0 + (c1 - c0) * (x - x0) / (x1 - x0), min(x - x0, x1 - x)
        # extrapolate from the nearest anchor, with the slope taken over a long enough baseline
        (x0, c0) = before[-1] if before else after[0]
        far = [p for p in pts if abs(p[0] - x0) >= 1000]
        if far:
            x1, c1 = min(far, key=lambda p: abs(p[0] - x0))
            slope = (c1 - c0) / (x1 - x0)
        else:
            slope = -0.027
        return c0 + slope * (x - x0), abs(x - x0)
    x = s - pts[0][1]
    for _ in range(20):
        c, dist = c_at(x); x = s - c
    B = t["f"] + (x - t["CB"] - 1)
    return B, dist, t

def rank(key, d, s, half=None, show=2, lines=12):
    B, dist, t = predict(d, s)
    half = half or int(min(40, max(6, 4 + dist * 0.006)))
    lo, hi = max(t["f"], int(B) - half), min(t["l"], int(B) + half)
    n = key.split(".")[0]; q = set(terms(clauses[n]["clause"]))
    pages = {b: page_text(t["pdf"], b - t["f"]) for b in range(lo, hi + 1)}
    df = {}
    for b, L in pages.items():
        for w in set(terms(" ".join(L))): df[w] = df.get(w, 0) + 1
    N = len(pages); best = []
    for b, L in pages.items():
        for i in range(1, len(L)):
            w = " ".join(L[i:i + 10]).lower(); ts = set(terms(w))
            sc = sum(math.log((N + 1) / (1 + df.get(x, 0))) + 0.5 for x in q & ts) + 1.5 * len(re.findall(r"presiding officer|the chair|parliamentary inquiry|point of order", w))
            sc -= 0.15 * abs(b - B)
            best.append((sc, b, i))
    best.sort(reverse=True); seen = set(); out = []
    for sc, b, i in best:
        if any(b == sb and abs(i - si) < 10 for sb, si in seen): continue
        seen.add((b, i)); out.append((sc, b, i))
        if len(out) >= show: break
    print("#####", key, d, "S%d" % s, "predicted bound %.1f (nearest anchor %d pages away) window %d-%d" % (B, dist, lo, hi))
    print("   RIDDICK:", clauses[n]["clause"][:260])
    for sc, b, i in out:
        L = pages[b]
        print("   -- p.%d score %.1f: %s" % (b, sc, " / ".join(L[max(1, i - 2): i + lines])[:1100]))
    return B

if __name__ == "__main__":
    want = sys.argv[1].split(",")
    for r in refs:
        if r["key"] not in want: continue
        d = datetime.date(*r["dates"][0]).isoformat()
        for p in r["pages"]:
            rank(r["key"], d, p["first"])
