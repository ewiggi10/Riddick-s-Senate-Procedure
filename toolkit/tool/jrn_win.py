"""Journal helper (Appropriations): read the running heads of a window of pages of a cited Journal volume.
jrn_win.py <results.json> <key> <first idx> <last idx>   (idx counted from 0)"""
import json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gi, journal
res = json.load(open(sys.argv[1])); path = gi.fetch(res[sys.argv[2]]["pdf"], binary=True)
a, b = int(sys.argv[3]), int(sys.argv[4])
t = subprocess.run(["pdftotext", "-layout", "-f", str(a + 1), "-l", str(b + 1), path, "-"], capture_output=True, text=True).stdout.split("\f")
DAY = re.compile(r"(?:MONDAY|TUESDAY|WEDNESDAY|THURSDAY|FRIDAY|SATURDAY|SUNDAY),? [A-Z]+\.? ?\d{1,2}")
for i, pg in enumerate(t[: b - a + 1]):
    first = next((l.strip() for l in pg.splitlines() if l.strip()), "")
    print("idx %d num %s | %s | %s" % (a + i, journal.header_num(pg), re.sub(r"\s+", " ", first)[:80], DAY.findall(pg)[:3]))
