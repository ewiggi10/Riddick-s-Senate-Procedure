"""Helpers for fetching govinfo bound Congressional Record metadata (cached)."""
import json, os, re, subprocess, urllib.parse, hashlib
BASE = os.path.join(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")), "cache")
os.makedirs(BASE, exist_ok=True)

def fetch(url, binary=False):
    key = hashlib.sha1(url.encode()).hexdigest()
    path = os.path.join(BASE, key)
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        for attempt in range(4):
            tmp = path + ".tmp%d" % os.getpid()      # one temporary name per process: searches run side by side (Congressional Budget, 2026-12-16)
            r = subprocess.run(["curl", "-sS", "-L", "--fail", "-o", tmp, url], capture_output=True, text=True)
            if r.returncode == 0:
                os.replace(tmp, path); break
        else:
            raise RuntimeError(f"fetch failed {url}: {r.stderr}")
    if binary:
        return path
    return open(path, encoding="utf-8", errors="replace").read()

_root = None
def volumes():
    global _root
    if _root is None:
        d = json.loads(fetch("https://www.govinfo.gov/wssearch/rb/crecb?fetchChildrenOnly=0"))
        _root = {}
        for n in d["childNodes"]:
            nv = n["nodeValue"]
            m = re.search(r"\(Volume (\d+)\)", nv["displayValue"])
            if m:
                _root[int(m.group(1))] = nv
    return _root

def parts(vol):
    nv = volumes()[vol]
    if nv["collectionCode"] != "GPO":
        raise ValueError("modern volume not handled in test")
    url = "https://www.govinfo.gov/wssearch/rb/gpo/" + urllib.parse.quote(nv["browsePath"]) + "?fetchChildrenOnly=1&offset=0&pageSize=500"
    d = json.loads(fetch(url))
    return [c["nodeValue"] for c in d["childNodes"]]

def part_mods(pkg):
    return fetch(f"https://www.govinfo.gov/metadata/pkg/{pkg}/mods.xml")

def granules(pkg):
    """Return list of dicts: id, title, first, last, cls, pdf"""
    s = part_mods(pkg)
    out = []
    for chunk in s.split('<relatedItem type="constituent"')[1:]:
        gid = re.search(r"<accessId>([^<]+)</accessId>", chunk).group(1)
        title = re.search(r"<title>([^<]*)</title>", chunk).group(1)
        pr = re.search(r'<printPageRange first="([^"]*)" last="([^"]*)"', chunk)
        cls = re.search(r'<field name="CRECBgranuleClass">([^<]*)</field>', chunk)
        pdf = re.search(r'displayLabel="PDF rendition">([^<]+)<', chunk)
        out.append(dict(id=gid, title=title, first=pr.group(1) if pr else None, last=pr.group(2) if pr else None,
                        cls=cls.group(1) if cls else None, pdf=pdf.group(1) if pdf else None))
    return out
