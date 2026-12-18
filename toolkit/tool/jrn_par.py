"""journal.py in parallel (Appropriations, 2026-12-16: 432 Journal cites; one after another took about 3 minutes each).
Usage: jrn_par.py <doc.json> <site> <results.json> <fixes.json> [workers]
Splits the Journal cites by Congress and session (one volume each) and runs journal.run on each group in its own process;
the results are the same as journal.py's, merged into one file."""
import sys, os, json
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import journal
from cites import footnote_refs

def work(args):
    refs, site = args
    try: return journal.run(refs, site)
    except Exception as e: return {k: dict(error="worker failed: %r" % e) for k in refs}

if __name__ == "__main__":
    d = json.load(open(sys.argv[1])); site = sys.argv[2]
    cfix = json.load(open(sys.argv[4])).get("cite_fixes", {})
    nw = int(sys.argv[5]) if len(sys.argv) > 5 else 8
    groups = {}
    for f in d["fns"]:
        _, rs = footnote_refs(f["n"], f["text"], f.get("days", ()))
        for k, r in enumerate(rs):
            if r and r["kind"] == "journal":
                key = "%d.%d" % (f["n"], k); fx = cfix.get(key, {})
                if fx.get("sess"): r = dict(r, sess=fx["sess"])
                if fx.get("dates"): r = dict(r, dates=fx["dates"])
                groups.setdefault(r["sess"], {})[key] = r
    print(len(groups), "volumes,", sum(len(g) for g in groups.values()), "cites", flush=True)
    out = {}
    with Pool(nw) as p:
        for res in p.imap_unordered(work, [(g, site) for g in sorted(groups.values(), key=len, reverse=True)]):
            out.update(res)
            json.dump(out, open(sys.argv[3] + ".tmp", "w"), indent=1)
    json.dump(out, open(sys.argv[3], "w"), indent=1)
    print("done", len(out), flush=True)
