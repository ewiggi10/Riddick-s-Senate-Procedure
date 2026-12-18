"""For each daily-edition S-page citation, read the OCR text of the likely bound pages and rank them against Riddick's sentence."""
import json, datetime, math, os, re, sys, threading
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(__file__))
import daily_map as dm
from textpages import page_words, page_lines

CACHE = os.path.join(os.path.dirname(__file__), "..", "cache", "ptext")
os.makedirs(CACHE, exist_ok=True)

def page_text(url, idx):
    key = re.sub(r"\W", "_", url.split("/")[-1]) + "_%d.json" % idx
    p = os.path.join(CACHE, key)
    if os.path.exists(p): return json.load(open(p))
    lines = page_lines(page_words(url, idx))
    json.dump(lines, open(p + ".tmp", "w")); os.replace(p + ".tmp", p)
    return lines

STOP = set("a an the of to on in is be by for and or not that which this it its as at any if such when are has have was were from with under been will may can other another their there one those these his her he she time".split())
def terms(s):
    return [w for w in re.findall(r"[a-z]+", s.lower()) if len(w) > 2 and w not in STOP]

def run(targets, clauses, margin=5):
    jobs = {}
    for tg in targets:
        d = datetime.date(*tg["dates"][0])
        if d.year not in dm.YEAR_VOL: continue
        for pr in tg["pages"]:
            jobs.setdefault((d, pr["first"]), []).append(tg["key"])
    out = {}
    def do(item):
        (d, s), keys = item
        e = dm.estimate(d, s)
        if "error" in e: return (d, s), dict(error=e["error"])
        lo = max(e["day_first"], int(math.floor(e["lo"])) - margin); hi = min(e["day_last"], int(math.ceil(e["hi"])) + margin)
        if e["hi"] - e["lo"] > 1e6: lo, hi = e["day_first"], e["day_last"]
        pages = {}
        for B in range(lo, hi + 1):
            pages[B] = page_text(e["pdf"], B - e["day_first"])
        n = int(keys[0].split(".")[0])
        q = terms(clauses[str(n)]["clause"])
        # idf over the window
        df = {}
        toks = {B: terms(" ".join(L)) for B, L in pages.items()}
        for B, ts in toks.items():
            for w in set(ts): df[w] = df.get(w, 0) + 1
        N = len(pages)
        scores = {}
        for B, ts in toks.items():
            tf = {}
            for w in ts: tf[w] = tf.get(w, 0) + 1
            scores[B] = sum(math.log(1 + tf.get(w, 0)) * math.log((N + 1) / (1 + df.get(w, 0))) for w in set(q))
        best = sorted(scores, key=lambda B: -scores[B])[:4]
        return (d, s), dict(keys=keys, est=(e["lo"], e["hi"]), window=(lo, hi), day=(e["day_first"], e["day_last"]), pdf=e["pdf"],
                            best=[(B, round(scores[B], 1)) for B in best])
    with ThreadPoolExecutor(6) as ex:
        for k, v in ex.map(do, jobs.items()):
            out["%s S%d" % (k[0].isoformat(), k[1])] = v
            print(k[0], "S%d" % k[1], v.get("keys"), "window", v.get("window"), "best", v.get("best"), v.get("error", ""), flush=True)
    return out

if __name__ == "__main__":
    targets = json.load(open(sys.argv[1])); clauses = json.load(open(sys.argv[2]))
    res = run(targets, clauses)
    json.dump(res, open(sys.argv[3], "w"), indent=1)
