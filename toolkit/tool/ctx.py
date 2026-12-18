"""Review helper: the scanned text around a phrase on one bound-Record page (columns in reading order).  ctx.py <YYYY-MM-DD> <page> <regex> [before] [after]"""
import sys, re, subprocess, datetime, os, signal
signal.signal(signal.SIGPIPE, signal.SIG_DFL)      # quiet when piped into head
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import locate_all as L, gi
d = datetime.date.fromisoformat(sys.argv[1]); page = int(sys.argv[2]); rx = re.compile(sys.argv[3], re.I)
b = int(sys.argv[4]) if len(sys.argv) > 4 else 600; a = int(sys.argv[5]) if len(sys.argv) > 5 else 600
g = L.find_page([d], page)
path = gi.fetch(g["pdf"], binary=True); i = page - g["gfirst"] + 1
t = subprocess.run(["pdftotext", "-f", str(i), "-l", str(i), path, "-"], capture_output=True, text=True).stdout
t = re.sub(r"\s+", " ", re.sub(r"-\n", "", t))
last = -10**9
for m in rx.finditer(t):
    if m.start() < last + a: continue
    last = m.start()
    print(f"p. {page}: …{t[max(0, m.start() - b):m.end() + a]}…\n")
