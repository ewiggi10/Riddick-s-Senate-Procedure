"""Collect (date, daily S-page) pairs from every chapter of Riddick's, to calibrate daily -> bound page mapping."""
import glob, json, re, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from cites import parse_dates
txt = ""
for f in sorted(glob.glob(sys.argv[1] + "/*.txt")):
    txt += "\n" + open(f, errors="replace").read()
t = re.sub(r"\s+", " ", txt)
# OCR tolerances for digits
NUM = r"[0-9lIOoSsB]{1,3}(?:[,.]?[0-9lIOo]{3})?"
pat = re.compile(r"((?:Jan|Feb|Mar|Apr|May|June|July|Aug|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}(?:(?:,| and)\s+(?:(?:Jan|Feb|Mar|Apr|May|June|July|Aug|Sept|Oct|Nov|Dec)[a-z]*\.?\s+)?\d{1,2})*,\s+19[89]\d),\s+(\d{2,3})\s?-\s?(\d)\s?,\s+Record,\s+pp?\.\s+S\s?-?\s?(\d{1,2}[,.]?\d{0,3})")
out = []
for m in pat.finditer(t):
    try:
        ds = parse_dates(m.group(1))
    except Exception:
        continue
    if len(ds) != 1: continue
    pg = int(re.sub(r"\D", "", m.group(4)))
    out.append(dict(date=list(ds[0]), sess="%s-%s" % (m.group(2), m.group(3)), s=pg, text=m.group(0)))
print(len(out), "samples")
from collections import Counter
print(Counter(o["sess"] for o in out))
json.dump(out, open(sys.argv[2], "w"), indent=0)
