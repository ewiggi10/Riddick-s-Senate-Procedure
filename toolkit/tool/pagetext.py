"""Review helper: the scanned text of one bound-Record page, found by date and page.  pagetext.py <YYYY-MM-DD> <page> [regex]
Prints the page's text (or only the lines matching regex, with neighbours)."""
import datetime, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import locate_all as L, gi
d = datetime.date.fromisoformat(sys.argv[1]); page = int(sys.argv[2]); rx = sys.argv[3] if len(sys.argv) > 3 else None
g = L.find_page([d], page)
if not g: sys.exit(f"page {page} not found near {d}")
path = gi.fetch(g["pdf"], binary=True)
i = page - g["gfirst"] + 1
t = subprocess.run(["pdftotext", "-f", str(i), "-l", str(i), "-layout", path, "-"], capture_output=True, text=True).stdout
print(f"== {g['title']} (vol {g['volume']}, pp. {g['gfirst']}-{g['glast']}), page {page}")
lines = [l for l in t.splitlines() if l.strip()]
if not rx:
    print("\n".join(lines))
else:
    for k, l in enumerate(lines):
        if re.search(rx, l, re.I): print("\n".join(lines[max(0, k - 2):k + 3])); print("--")
