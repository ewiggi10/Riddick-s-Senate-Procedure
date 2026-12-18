"""Which citations use each cut PDF, with the pages cut and the footnote's text: for reviewing a page that looks wrong.

Usage: who_cites.py <prefix> <site folder> <file under the site, e.g. rec/1986-02-05_p1704-1705.pdf> ...
Reads <site>/data.json (as build_chapter.py writes it, before packing) and riddick/<prefix>_jobs.json, _refjob.json, _doc.json.
"""
import json, os, sys
R = os.path.join(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")), "riddick")

if __name__ == "__main__":
    if len(sys.argv) < 4: sys.exit(__doc__)
    P, SITE, files = sys.argv[1], sys.argv[2], sys.argv[3:]
    data = json.load(open(os.path.join(SITE, "data.json")))
    jobs = {j["key"]: j for j in json.load(open(os.path.join(R, f"{P}_jobs.json")))}
    refjob = json.load(open(os.path.join(R, f"{P}_refjob.json")))
    doc = json.load(open(os.path.join(R, f"{P}_doc.json")))
    fntext = {str(f["n"]): f["text"] for f in doc["fns"]}
    for f in files:
        for c in data:
            if c.get("type") == "cite" and c.get("file") == f:
                cid = c["id"]; n = cid.split(".")[0]
                print("==", f, cid, c.get("h"), "|", c.get("sub"))
                jk = refjob.get(cid)
                if jk:
                    for p in jobs[jk]["pages"]:
                        print("   page", p.get("printed"), p.get("title"), p.get("date"), "g", p.get("gfirst"), p.get("glast"))
                print("   fn", n, ":", fntext.get(n, "")[:500])
