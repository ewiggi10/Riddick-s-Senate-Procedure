import sys, re, json, os
sys.path.insert(0, os.path.dirname(__file__))
import daily_map as dm
from daily_search import page_text
from concurrent.futures import ThreadPoolExecutor
VOL = {"1987": "133", "1988": "134", "1989": "135", "1990": "136", "1980": "126"}
def grep(day, pat, w=200, lo=None, hi=None, maxhits=12):
    t = dm.TAB[VOL[day[:4]]][day]
    lo = lo or t["f"]; hi = hi or t["l"]
    pages = list(range(lo, hi + 1))
    with ThreadPoolExecutor(1) as ex:   # one reader per file
        texts = list(ex.map(lambda b: " ".join(page_text(t["pdf"], b - t["f"])), pages))
    n = 0
    for b, txt in zip(pages, texts):
        for m in re.finditer(pat, txt):
            a = max(0, m.start() - w); print(b, "...", txt[a:m.end() + w]); print(); n += 1
            if n >= maxhits: return
if __name__ == "__main__":
    grep(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 200)
