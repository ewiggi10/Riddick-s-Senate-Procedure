"""Review helper: footnotes whose citations cites.py did not all find.  fncover.py <prefix>
Lists each footnote with citation-like text left outside every reference (a date, "Record", "Journal", a session,
a page), or with no reference at all, and every page range that runs backwards (e.g. "pp. 4269-65")."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cites
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick")
d = json.load(open(os.path.join(R, sys.argv[1] + "_doc.json")))
MON = r"(?:Jan|Feb|Mar|Apr|May|June|July|Aug|Sept|Oct|Nov|Dec)"
bad = 0
for f in d["fns"]:
    pieces, refs = cites.footnote_refs(f["n"], f["text"], f.get("days", ()))
    plain = "".join(p for p in pieces if isinstance(p, str))
    hits = re.findall(r"(?:Record|Journal|\bpp?\.\s*S?\s*\d|%s\.? ?\d{1,2},? ?\d{4}|Rule [IVXLC]+|Ibid|\d{2,3}-\d\b)" % MON, plain)
    back = [(k, p) for k, r in enumerate(refs) if r for p in r.get("pages", []) if p["last"] < p["first"]]
    if hits or back or not any(refs):
        bad += 1
        print(f"--- fn {f['n']} (p. {f.get('page')}) refs={sum(1 for r in refs if r)} leftover={hits} backwards={back}")
        print("   ", f["text"][:300])
print("footnotes to look at:", bad)
