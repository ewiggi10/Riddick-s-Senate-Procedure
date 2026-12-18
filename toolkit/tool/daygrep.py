"""Review helper: search one day's bound-Record pages for a phrase.  daygrep.py <YYYY-MM-DD> <any page of that day> <regex> [max hits]
Prints each matching page with a short snippet (Senate pages first, as locate_all chooses them)."""
import datetime, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import locate_all as L, gi
d = datetime.date.fromisoformat(sys.argv[1]); page = int(sys.argv[2]); rx = re.compile(sys.argv[3], re.I)
mx = int(sys.argv[4]) if len(sys.argv) > 4 else 8
g = L.find_page([d], page)
if not g: sys.exit("no such day/page")
path = gi.fetch(g["pdf"], binary=True)
print(f"== {g['title']} pp. {g['gfirst']}-{g['glast']}")
hits = 0
for i in range(1, g["glast"] - g["gfirst"] + 2):
    t = subprocess.run(["pdftotext", "-f", str(i), "-l", str(i), path, "-"], capture_output=True, text=True).stdout
    t = re.sub(r"\s+", " ", re.sub(r"-\n", "", t))
    for m in rx.finditer(t):
        print(f"p. {g['gfirst'] + i - 1}: …{t[max(0, m.start() - 110):m.end() + 110]}…")
        hits += 1
        if hits >= mx: sys.exit()
