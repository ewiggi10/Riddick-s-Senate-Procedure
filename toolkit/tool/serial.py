"""Find Senate Journal volumes in govinfo's Serial Set collection."""
import json, re, subprocess, urllib.parse, sys, os
sys.path.insert(0, os.path.dirname(__file__))
import gi

def browse(path):
    u = "https://www.govinfo.gov/wssearch/rb/serialset/" + urllib.parse.quote(path, safe="/") + "?fetchChildrenOnly=1"
    return json.loads(gi.fetch(u))

_root = None
def congress_node(c):
    global _root
    if _root is None:
        _root = json.loads(gi.fetch("https://www.govinfo.gov/wssearch/rb/serialset?fetchChildrenOnly=0"))
    for n in _root["childNodes"]:
        nv = n["nodeValue"]
        if nv["browsePath"].startswith("%03d;" % c): return nv["browsePath"]

ORD = {"1st": 1, "2d": 2, "2nd": 2, "3d": 3, "3rd": 3, "4th": 4}
def senate_journals(c):
    node = congress_node(c)
    if node is None: return []          # govinfo's Serial Set starts with the 15th Congress (1817)
    d = browse(node)
    out = []
    for n in d["childNodes"]:
        nv = n["nodeValue"]
        # Only the display name counts. Serial No. 3724 ("House Journal", 55th Congress, 3d session) has a browse path
        # ending ";Senate Journal, 55th Congress, 3d session", but its scan is the House Journal: the Senate Journal for
        # that session (1898-99) is not on govinfo.gov.
        if "Senate Journal" not in nv["displayValue"]: continue
        try:
            sub = browse(nv["browsePath"])
        except RuntimeError:
            # Serial No. 1216 (39th Congress) has a browse path holding "#" and an escaped "\/": quote every "/" too (Conferences, 2026-12-16)
            try:
                sub = json.loads(gi.fetch("https://www.govinfo.gov/wssearch/rb/serialset/" + urllib.parse.quote(nv["browsePath"], safe="") + "?fetchChildrenOnly=1"))
            except RuntimeError:
                print("serial.py: cannot browse", nv["displayValue"], file=sys.stderr); continue
        for m in sub["childNodes"]:
            v = m["nodeValue"]
            if v.get("packageid", "").endswith("-001-0000-0000") or (v.get("glp") and v.get("packageid")):
                out.append(dict(path=nv["browsePath"], pkg=v["packageid"], title=v.get("title", ""), size=v.get("pdfsize"),
                                pdf="https://www.govinfo.gov/content/pkg/%s/pdf/%s.pdf" % (v["packageid"], v["packageid"])))
    return out

if __name__ == "__main__":
    for c in sorted(set(int(x) for x in sys.argv[1:])):
        js = senate_journals(c)
        if not js: print(c, "no Senate Journal in govinfo's Serial Set")
        for j in js:
            print(c, j["pkg"], "|", j["path"].split(";")[-1], "|", j["title"][:110], j["size"])
