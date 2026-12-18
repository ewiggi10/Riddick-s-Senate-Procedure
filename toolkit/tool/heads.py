"""Read the running head of every page in the cut Record and Journal files (first lines of the text layer)."""
import json, subprocess, re, os, sys
from concurrent.futures import ThreadPoolExecutor
# Usage: heads.py <prefix> <site folder>   reads riddick/<prefix>_cut_results.json (and _daily, if any),
# writes riddick/<prefix>_heads.json
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick")
P = sys.argv[1]
S = sys.argv[2].rstrip("/") + "/"
cuts = []
for name in (f"{P}_cut_results.json", f"{P}_cut_results_daily.json"):
    if os.path.exists(os.path.join(R, name)): cuts += json.load(open(os.path.join(R, name)))
HOUSE = re.compile(r"H\W{0,2}[O0Q]\W{0,2}[UVJl]{1,2}\W{0,2}S\W{0,2}E", re.I)
SENATE = re.compile(r"S\W{0,2}E\W{0,2}N\W{0,2}A\W{0,2}[T'f]\W{0,2}E", re.I)
EXT = re.compile(r"EXTENSIONS", re.I)
def head(job):
    f, i = job
    t = subprocess.run(["pdftotext", "-layout", "-f", str(i + 1), "-l", str(i + 1), S + f, "-"], capture_output=True, text=True).stdout
    ls = [l.strip() for l in t.splitlines() if l.strip()]
    h = " ".join(ls[:2])
    m = re.search(r"RECORD\W{0,4}(.{0,14})", h, re.I)
    seg = m.group(1) if m else h[:80]
    kind = "House" if HOUSE.search(seg) else "Senate" if SENATE.search(seg) else "Extensions" if EXT.search(h) else None
    return f"{f}#{i}", dict(kind=kind, text=h[:120])
jobs = [(c["file"], i) for c in cuts for i in range(len(c["pages"]))]
with ThreadPoolExecutor(8) as ex: out = dict(ex.map(head, jobs))
json.dump(out, open(os.path.join(R, f"{P}_heads.json"), "w"), indent=0)
from collections import Counter
print(Counter(v["kind"] for v in out.values()))
for k, v in out.items():
    if v["kind"] != "Senate": print(k, v["kind"], "|", v["text"][:100])
