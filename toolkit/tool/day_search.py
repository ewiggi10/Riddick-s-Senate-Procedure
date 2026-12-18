"""Search one day's Senate ("S") or House ("H") proceedings in the permanent Record for a phrase, page by page.

Usage: day_search.py YYYY-MM-DD[,YYYY-MM-DD] S|H REGEX
Lists each page of the day's proceedings whose text matches REGEX (case ignored). Used to choose the phrases for
daily_phrases and jrn_search in a chapter's fixes file, before the citation has a key (daily_direct.py --show needs one).
"""
import datetime, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from daily_direct import day_granules, page_hits

if __name__ == "__main__":
    if len(sys.argv) != 4: sys.exit(__doc__)
    dates = [datetime.date.fromisoformat(x) for x in sys.argv[1].split(",")]
    for g in day_granules(dates, sys.argv[2]):
        print("==", g["title"], g["f"], g["l"])
        for h in page_hits(g, re.compile(sys.argv[3], re.I)): print("  p.", h[0], h[3], "|", h[2][:260])
