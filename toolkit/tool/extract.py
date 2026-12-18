"""Pull Congressional Record citations out of Riddick footnote text."""
import re, json, sys
MONTHS = {"jan":1,"feb":2,"mar":3,"apr":4,"may":5,"june":6,"jun":6,"july":7,"jul":7,"aug":8,"sept":9,"sep":9,"oct":10,"nov":11,"dec":12}

def ocr_fix_numbers(s):
    # fix common OCR confusions inside digit runs: l/I -> 1, O/G -> 0 when adjacent to digits
    s = re.sub(r"(?<=[\d\-])[lI](?=[\d\-,])|(?<=[\s\-])[lI](?=\d)", "1", s)
    s = re.sub(r"(?<=\d)[OG](?=[\d\-])|(?<=[\d][\d])[OG]", "0", s)
    s = re.sub(r"(?<=\d)[OG](?=-)", "0", s)
    return s

CITE = re.compile(r"(Jan|Feb|Mar|Apr|May|June|July|Aug|Sept|Oct|Nov|Dec)\.?\s*(\d{1,2})\s*,\s*(\d{4})\s*,\s*(\d{2,3})\s*-\s*(\d)\s*,\s*Record\s*,\s*pp?\.?\s*(S\s*|H\s*)?(\d+)(?:\s*-\s*(\d+))?")

def expand_last(first, last):
    if not last: return first
    if len(last) < len(first):
        last = first[:len(first)-len(last)] + last
    return last

def parse(text):
    t = ocr_fix_numbers(text.replace("\n", " "))
    out = []
    for m in CITE.finditer(t):
        mon, day, yr, cong, sess, pfx, p1, p2 = m.groups()
        out.append(dict(raw=m.group(0), month=MONTHS[mon.lower()], day=int(day), year=int(yr), congress=int(cong),
                        session=int(sess), prefix=(pfx or "").strip(), first=int(p1), last=int(expand_last(p1, p2))))
    return out

if __name__ == "__main__":
    txt = open(sys.argv[1]).read()
    # footnotes for the section: between "156 Dec. 13" and "168 May 6"
    a = txt.index("156 Dec. 13, 1924"); b = txt.index("168 May 6")
    seg = txt[a:b]
    # split by footnote number at line start
    notes = re.split(r"\n\s*(?=1[56]\s?\d\s)", "\n" + seg)
    res = []
    for n in notes:
        n = n.strip()
        if not n: continue
        mnum = re.match(r"(1[56]\s?\d)\s", n)
        if not mnum or "VerDate" in n[:10]: continue
        num = int(mnum.group(1).replace(" ", ""))
        body = n.split("VerDate")[0]
        for c in parse(body):
            c["footnote"] = num
            res.append(c)
    json.dump(res, open(sys.argv[2], "w"), indent=1)
    for c in res:
        print(c["footnote"], f'{c["year"]}-{c["month"]:02d}-{c["day"]:02d}', f'{c["congress"]}-{c["session"]}', c["prefix"], c["first"], c["last"], "|", c["raw"])
    print(len(res), "citations")
