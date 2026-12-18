"""Statutes at Large: which laws/resolutions govinfo has on a given page (Appropriations, 2026-12-16).

Usage: stat_lookup.py VOL PAGE [VOL PAGE ...]   prints, for each page, every granule whose pages cover it:
granule id, its first and last page, its title, its date and Congress/session. Metadata is cached in $W/cache/statmods/.
Used to fill law.STAT_AUTO (see law.py) for a chapter that cites many Statutes pages."""
import os, re, sys, json, urllib.request
W = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
C = os.path.join(W, "cache", "statmods"); os.makedirs(C, exist_ok=True)

def mods(vol):
    p = os.path.join(C, f"{vol}.xml")
    if not os.path.exists(p):
        req = urllib.request.Request(f"https://www.govinfo.gov/metadata/pkg/STATUTE-{vol}/mods.xml", headers={"User-Agent": "Mozilla/5.0"})
        open(p, "wb").write(urllib.request.urlopen(req, timeout=300).read())
    return open(p, encoding="utf-8").read()

_idx = {}
def granules(vol):
    if vol in _idx: return _idx[vol]
    s = mods(vol); out = []
    for m in re.finditer(r'<relatedItem type="constituent" ID="id-(STATUTE-[^"]+)".*?</relatedItem>\s*</relatedItem>', s, re.S):
        b = m.group(0)
        t = re.search(r"<title>(.*?)</title>", b, re.S)
        st = re.search(r"<start>(\d+)</start>", b); en = re.search(r"<end>(\d+)</end>", b)
        if not (st and en): continue
        d = re.search(r"<granuleDate>(.*?)</granuleDate>", b)
        cg = re.search(r"<congress[^>]*>(\d+)</congress>", b); se = re.search(r"<session[^>]*>(\d+)</session>", b)
        cls = re.search(r"<granuleClass>(.*?)</granuleClass>", b)
        pl = re.search(r'<identifier type="public law citation">(.*?)</identifier>', b)
        out.append(dict(id=m.group(1), first=int(st.group(1)), last=int(en.group(1)), title=re.sub(r"\s+", " ", t.group(1)).strip() if t else "",
                        date=d.group(1) if d else "", congress=cg.group(1) if cg else "", session=se.group(1) if se else "",
                        cls=cls.group(1) if cls else "", pl=pl.group(1) if pl else ""))
    _idx[vol] = out
    return out

def on_page(vol, page):
    return [g for g in granules(str(vol)) if g["first"] <= int(page) <= g["last"]]

if __name__ == "__main__":
    a = sys.argv[1:]
    for v, p in zip(a[::2], a[1::2]):
        print(f"== {v} Stat. {p}")
        for g in on_page(v, p): print("  ", json.dumps(g))
