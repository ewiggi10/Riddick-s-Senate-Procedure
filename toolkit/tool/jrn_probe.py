"""Journal helper (Appropriations): list every page of a Senate Journal volume whose header reads a given number, with its
running head and the day headings on it.  jrn_probe.py <results.json> <key> [printed ...]
Uses the volume of that key's result (or of any result in the same session, given as SESS like 72-1 instead of a key)."""
import json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gi, journal
res = json.load(open(sys.argv[1])); key = sys.argv[2]
if key in res: url = res[key]["pdf"]
else: url = next(v["pdf"] for v in res.values() if v.get("file", "").startswith("jrn/%s_" % key))
path = gi.fetch(url, binary=True)
cache = path + ".txt"
if not os.path.exists(cache): subprocess.run(["pdftotext", "-layout", path, cache])
pages = open(cache, errors="replace").read().split("\f")
want = [int(x) for x in sys.argv[3:]] or [p["printed"] for p in res[key]["pages"]]
DAY = re.compile(r"(MONDAY|TUESDAY|WEDNESDAY|THURSDAY|FRIDAY|SATURDAY|SUNDAY),? ([A-Z]+\.? ?\d{1,2})")
for w in want:
    hits = [i for i, t in enumerate(pages) if journal.header_num(t) == w]
    print("== page", w, "-> idx", hits, "of", len(pages))
    for i in hits:
        first = [l.strip() for l in pages[i].splitlines() if l.strip()][:1]
        print("   idx %d: %s | days: %s" % (i, re.sub(r"\s+", " ", first[0])[:90] if first else "", DAY.findall(pages[i])[:4]))
