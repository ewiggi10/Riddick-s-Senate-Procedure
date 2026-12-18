import json, re, datetime, sys
import gi
MONTHS = {m:i for i,m in enumerate(["January","February","March","April","May","June","July","August","September","October","November","December"],1)}
def pdate(s):
    m = re.match(r"(\w+) (\d+), (\d{4})", s.strip())
    return datetime.date(int(m.group(3)), MONTHS[m.group(1)], int(m.group(2)))

# volume by year: volumes whose parts cover the date. Use volume list year labels near the citation year.
def candidate_volumes(d):
    vs = []
    for v, nv in gi.volumes().items():
        m = re.search(r"^(\d{4})", nv["displayValue"])
        if m and abs(int(m.group(1)) - d.year) <= 1:
            vs.append(v)
    return sorted(vs)

def locate(c):
    d = datetime.date(c["year"], c["month"], c["day"])
    notes = []
    for v in candidate_volumes(d):
        if gi.volumes()[v]["collectionCode"] != "GPO":
            continue
        for p in gi.parts(v):
            m = re.search(r"\((\w+ \d+, \d{4}) to (\w+ \d+, \d{4})\)", p["title"])
            if not m: continue
            a, b = pdate(m.group(1)), pdate(m.group(2))
            if not (a <= d <= b):
                continue
            gs = gi.granules(p["packageid"])
            datestr = f'{d.strftime("%B")} {d.day}, {d.year}'
            cands = [g for g in gs if g["first"] and g["first"].isdigit() and g["last"] and g["last"].isdigit()
                     and int(g["first"]) <= c["first"] <= int(g["last"])]
            senate = [g for g in cands if g["title"].startswith("Senate") and datestr in g["title"]]
            issue = [g for g in cands if g["title"] == datestr]
            pick = (senate or issue)
            if not pick:
                notes.append((p["packageid"], [(g["id"], g["title"], g["first"], g["last"]) for g in gs if datestr in g["title"]]))
                continue
            return dict(volume=v, part=p["packageid"], part_title=p["title"], granule=pick[0],
                        all_cands=[(g["id"], g["title"], g["first"], g["last"]) for g in cands], notes=notes)
    if notes:
        print("    no page match; same-day granules:", notes)
    return None

if __name__ == "__main__":
    cites = json.load(open(sys.argv[1]))
    seen = {}
    for c in cites:
        k = (c["year"], c["month"], c["day"], c["first"], c["last"])
        if k in seen: continue
        r = locate(c); seen[k] = r
        print(f'{c["year"]}-{c["month"]:02d}-{c["day"]:02d} p.{c["first"]}-{c["last"]}:',
              (r["part"], r["granule"]["id"] if r["granule"] else None, r["granule"]["title"] if r["granule"] else None,
               r["granule"]["first"] if r["granule"] else None, r["granule"]["last"] if r["granule"] else None) if r else None)
    json.dump({f"{k[0]}-{k[1]:02d}-{k[2]:02d}|{k[3]}|{k[4]}": v for k, v in seen.items()}, open(sys.argv[2], "w"), indent=1)
