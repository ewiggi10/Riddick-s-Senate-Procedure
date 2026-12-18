"""Find where each bound-Record citation lives on govinfo: volume, part, and day granule(s) covering the pages."""
import json, re, datetime, sys
import gi
from cites import footnote_refs

MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August",
                                       "September", "October", "November", "December"], 1)}
DATE_RE = re.compile(r"(January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2}), (\d{4})")


def pdate(s):
    m = DATE_RE.search(s)
    return datetime.date(int(m.group(3)), MONTHS[m.group(1)], int(m.group(2))) if m else None


_parts = {}
def parts_of(v):
    if v not in _parts:
        out = []
        for p in gi.parts(v):
            ds = DATE_RE.findall(p["title"])
            if len(ds) >= 2:
                a = datetime.date(int(ds[0][2]), MONTHS[ds[0][0]], int(ds[0][1]))
                b = datetime.date(int(ds[1][2]), MONTHS[ds[1][0]], int(ds[1][1]))
                out.append(dict(pkg=p["packageid"], title=p["title"], a=a, b=b))
        _parts[v] = out
    return _parts[v]


_gr = {}
def day_granules(pkg):
    """Granules that hold a day's proceedings (title carries a date), with numeric page ranges."""
    if pkg not in _gr:
        out = []
        for g in gi.granules(pkg):
            d = pdate(g["title"])
            if d and g["first"] and g["last"] and g["first"].isdigit() and g["last"].isdigit():
                out.append(dict(g, date=d, f=int(g["first"]), l=int(g["last"]),
                                senate=g["title"].startswith("Senate"), house=g["title"].startswith("House"),
                                issue=g["title"].strip() == "%s %d, %d" % (d.strftime("%B"), d.day, d.year)))
        _gr[pkg] = out
    return _gr[pkg]


def candidate_volumes(year):
    vs = []
    for v, nv in gi.volumes().items():
        m = re.search(r"\((\d{4})", nv["displayValue"]) or re.search(r"^(\d{4})", nv["displayValue"])
        if m and abs(int(m.group(1)) - year) <= 1 and nv["collectionCode"] == "GPO":
            vs.append(v)
    return sorted(vs)


def find_page(dates, page):
    """Return the best day granule holding `page`, preferring the Senate's proceedings on a cited date."""
    best = None
    for v in sorted({v for d in dates for v in candidate_volumes(d.year)}):
        for p in parts_of(v):
            if not any(p["a"] - datetime.timedelta(days=10) <= d <= p["b"] + datetime.timedelta(days=10) for d in dates):
                continue
            for g in day_granules(p["pkg"]):
                if not (g["f"] <= page <= g["l"]): continue
                gap = min(abs((g["date"] - d).days) for d in dates)
                if gap > 10: continue
                # rank: exact date first, then Senate over issue over House
                rank = (gap, 0 if g["senate"] else 1 if g["issue"] else 2 if not g["house"] else 3)
                if best is None or rank < best[0]:
                    best = (rank, dict(volume=v, part=p["pkg"], part_title=p["title"], id=g["id"], title=g["title"],
                                       date=g["date"].isoformat(), gfirst=g["f"], glast=g["l"], pdf=g["pdf"],
                                       senate=g["senate"], house=g["house"], gap=gap))
    return best[1] if best else None


def locate_ref(r):
    dates = [datetime.date(*d) for d in r["dates"]]
    if not dates and r.get("month"):          # "July 1950, 81-2, Record, p. 10378": any day of that month
        y, m = r["month"]
        d = datetime.date(y, m, 1)
        while d.month == m: dates.append(d); d += datetime.timedelta(days=1)
    if r.get("began"): dates.append(datetime.date(*r["began"]))     # "after midnight of the session that began on ..."
    pieces, problems = [], []
    for pr in r["pages"]:
        page, last = pr["first"], pr["last"]
        while page <= last:
            g = find_page(dates, page)
            if not g:
                problems.append("page %d not found near %s" % (page, ", ".join(d.isoformat() for d in dates)))
                page += 1; continue
            hi = min(last, g["glast"])
            pieces.append(dict(g, first=page, last=hi))
            page = hi + 1
    return pieces, problems


if __name__ == "__main__":
    d = json.load(open(sys.argv[1]))
    out, stats = {}, {"exact": 0, "near": 0, "house": 0, "missing": 0}
    for f in d["fns"]:
        _, refs = footnote_refs(f["n"], f["text"], f.get("days", ()))
        for k, r in enumerate(refs):
            if not r or r["kind"] != "record" or any(p["pfx"] for p in r["pages"]): continue
            key = "%d.%d" % (f["n"], k)
            pieces, problems = locate_ref(r)
            out[key] = dict(label=r["label"], dates=r["dates"], sess=r["sess"], pages=r["pages"], pieces=pieces, problems=problems)
            if problems: stats["missing"] += 1
            elif any(p["house"] for p in pieces): stats["house"] += 1
            elif any(p["gap"] for p in pieces): stats["near"] += 1
            else: stats["exact"] += 1
            if problems or any(p["gap"] or p["house"] for p in pieces):
                print(key, r["label"], "->", [(p["title"], p["first"], p["last"]) for p in pieces], problems)
    json.dump(out, open(sys.argv[2], "w"), indent=1)
    print(stats)
