"""Riddick's own cross-references ("See ..." lines): clean the OCR, sort internal vs. other chapters, cut the pages.

Usage: xrefs.py <prefix> <site folder>    reads riddick/<prefix>_doc.json, writes riddick/<prefix>_xrefs.json and the
cut pages of other chapters under <site>/rid/. A reference is internal when all its pages are in this chapter;
'"Title," below' (no page) is internal too, found by its title.
"""
import io, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__))
from cites import text_refs, footnote_refs
from pypdf import PdfReader, PdfWriter
from slim import slim
from splice_page import GPO_BAD, GPO_HARD, ss_page

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick")
CH = {int(k): tuple(v) for k, v in json.load(open(os.path.join(R, "chapter_pages.json"))).items()}
FIRST, LAST = None, None      # this chapter's pages, set in main
# The owner (2026-12-15): "You don't need pdfs of Riddicks. When this project is done, we can link to other parts of the
# site itself instead of linking to pictures of Riddicks." So other chapters' pages are not cut (build_chapter.RID_PDFS).
CUT_OTHER_CHAPTERS = False
QT = re.compile(r'["“](?P<title>[^"”]+?),?["”]')

def fix_see(s):
    s = s.replace("AgreementOut", "Agreement—Out").replace("Under. Unanimous", "Under Unanimous")
    s = re.sub(r"pp\.\s*'?(\d{4})(\d{4})", r"pp. \1-\2", s)          # "pp. 13361337" -> "pp. 1336-1337"
    s = s.replace("pp.ll", "pp. 11").replace("See . '", 'See "')
    s = re.sub(r'"([^"]+)"', lambda m: '"' + re.sub(r"(?<=[a-z,.])(?<!\bCo)-(?=[A-Z])(?!(?:Thirds|Fifths|Fourths|Halves)\b)", "—", m.group(1)) + '"', s)   # dashes in titles
    return s

def fix_head(s):
    return re.sub(r"(?<=[a-z])(?<!\bCo)-(?=[A-Z])(?!(?:Thirds|Fifths|Fourths|Halves)\b)", "—", s)

def chapter_of(page):
    out = [k for k, (a, b) in CH.items() if a <= page <= b]
    return out

def page_number_ok(data, page):
    t = subprocess.run(["pdftotext", "-layout", "-", "-"], input=data, capture_output=True).stdout.decode("utf-8", "replace")
    lines = [l for l in t.splitlines() if l.strip()]
    ends = " ".join(lines[:3] + lines[-3:])
    return re.search(r"(?<!\d)%d(?!\d)" % page, ends) is not None

def cut_pages(pages, out_path):
    w = PdfWriter(); checks = []
    for p in pages:
        ks = chapter_of(p)
        k = ks[-1] if ks else None
        if k is None: raise ValueError("no chapter for page %d" % p)
        a, b = CH[k]
        if p in GPO_BAD or p in GPO_HARD:   # missing from govinfo's GPO-RIDDICK scan, or hard to read there: the Serial Set copy
            pg = PdfReader(ss_page(p)).pages[0]
        else:
            rd = PdfReader(os.path.join(R, "all", "GPO-RIDDICK-1992-%d.pdf" % k))
            pg = rd.pages[p - a]
        if "/Annots" in pg: del pg["/Annots"]
        one = PdfWriter(); one.add_page(pg); buf = io.BytesIO(); one.write(buf)
        ok = page_number_ok(buf.getvalue(), p)
        checks.append(dict(page=p, chapter=k, number_ok=ok, **({"serialset": True} if p in GPO_BAD else {"serialset": True, "why": GPO_HARD[p]} if p in GPO_HARD else {})))
        w.add_page(pg)
    buf = io.BytesIO(); w.write(buf)
    small, n = buf.getvalue(), 0  # cut out only, never converted: the owner's rule (2026-12-15) is that a cited page stays as govinfo gives it
    data = small if len(small) < len(buf.getvalue()) else buf.getvalue()
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    open(out_path, "wb").write(data)
    return checks, len(data)

def see_refs(s):
    """text_refs' cross-references, plus titles with no page of their own: '"A," and "B," pp. 5-6' (A shares B's pages)
    and '"A," below' (in this chapter, found by title)."""
    refs = text_refs(s, "see")
    extra = []
    for m in QT.finditer(s):
        if any(a <= m.start() < e for a, e, _ in refs): continue
        rest = s[m.end():]
        if re.match(r',? (?:and|or) ["“]', rest):
            nxt = [x for x in refs if x[0] > m.start()]
            if nxt: extra.append((m.start(), m.end(), dict(kind="riddick", title=m.group("title"), pages=nxt[0][2]["pages"])))
        else:
            w = re.match(r",? (below|above)\b", rest)
            if w: extra.append((m.start(), m.end() + w.end(), dict(kind="riddick", title=m.group("title"), pages=[], where=w.group(1))))
            # Day (2026-12-17), p. 715: 'See "Memorial Services," for announcement of deaths and eulogies to memory of
            # Senators, pp. 913-916.': a title, then words saying what for, then its pages
            w = None if w else re.match(r" (?:for|on) [^\"“”]*?, (pp?\. (\d+)(?:-(\d+))?)", rest)
            if w:
                f, l = int(w.group(2)), int(w.group(3) or w.group(2))
                extra.append((m.start(), m.end() + w.end(), dict(kind="riddick", title=m.group("title"), pages=[dict(pfx=None, first=f, last=l)])))
    # a page reference with no title (Appropriations: "See also pp. 195-196 for sections on not estimated for.")
    for m in re.finditer(r"\b[Ss]ee(?: also)? (pp?\. (\d+)(?:-(\d+))?)(?= for |\.?$)", s):
        if any(a <= m.start(1) < e for a, e, _ in refs + extra): continue
        f, l = int(m.group(2)), int(m.group(3) or m.group(2))
        extra.append((m.start(1), m.end(1), dict(kind="riddick", title=None, pages=[dict(pfx=None, first=f, last=l)])))
    # a title whose opening quotation mark Riddick's itself left out (Appropriations, p. 186: 'See also Modification of," pp. 64-70.'):
    # kept as printed, read as a title
    for m in re.finditer(r"\b[Ss]ee(?: also)? (?P<title>[A-Z][^\"“”]*?),[\"”] (?P<pp>pp?\. (\d+)(?:-(\d+))?)", s):
        if any(a <= m.start("title") < e for a, e, _ in refs + extra): continue
        f, l = int(m.group(3)), int(m.group(4) or m.group(3))
        extra.append((m.start("title"), m.end("pp"), dict(kind="riddick", title=m.group("title"), pages=[dict(pfx=None, first=f, last=l)])))
    # a title printed with no quotation marks at all (Congress, p. 494: 'See also Senate, pp. 1233-1234.'): the chapter's name
    for m in re.finditer(r"\b[Ss]ee(?: also)? (?P<title>[A-Z][A-Za-z ]*?), (?P<pp>pp?\. (\d+)(?:-(\d+))?)", s):
        if any(a <= m.start("title") < e for a, e, _ in refs + extra): continue
        f, l = int(m.group(3)), int(m.group(4) or m.group(3))
        extra.append((m.start("title"), m.end("pp"), dict(kind="riddick", title=m.group("title"), pages=[dict(pfx=None, first=f, last=l)])))
    return sorted(refs + extra, key=lambda x: x[0])


def all_xrefs(doc):
    out = []
    for bi, b in enumerate(doc["doc"]):
        if b["type"] != "see": continue
        s = " ".join(t["t"] for t in b.get("toks", []) if "pb" not in t and "mark" not in t)
        s = fix_see(re.sub(r"(?<=\d)- (?=\d)", "-", s).replace("- ", ""))      # a page range split over two lines keeps its dash
        for a, e, r in see_refs(s):
            pages = [p for pr in r["pages"] for p in range(pr["first"], pr["last"] + 1)]
            r.update(block=bi, text=s, span=(a, e), pages_list=pages, internal=all(FIRST <= p <= LAST for p in pages))
            out.append(r)
    return out

if __name__ == "__main__":
    P, site = sys.argv[1], sys.argv[2]
    doc = json.load(open(os.path.join(R, f"{P}_doc.json")))
    first = next(t["pb"] for b in doc["doc"] for t in b["toks"] if t.get("pb"))
    FIRST, LAST = [v for v in CH.values() if v[0] == first][0]
    xs = all_xrefs(doc)
    # footnotes may cite Riddick's pages in other chapters too ("p. 226, infra"): cut those, but keep xrefs for the "See" lines
    fxs = []
    for f in doc["fns"]:
        for r in footnote_refs(f["n"], f["text"], f.get("days", ()))[1]:
            if r and r["kind"] == "riddick":
                pages = [p for pr in r["pages"] for p in range(pr["first"], pr["last"] + 1)]
                fxs.append(dict(r, pages_list=pages, internal=all(FIRST <= p <= LAST for p in pages)))
    res = {}
    for r in xs + fxs:
        if r["internal"]: continue
        if not CUT_OTHER_CHAPTERS: continue     # the owner's rule (2026-12-15): no PDFs of Riddick's pages
        key = "_".join(str(p) for p in r["pages_list"])
        if key in res: continue
        spec = re.sub(r"(\d+)(?:_(\d+))+", lambda m: m.group(0), key)
        pages = r["pages_list"]
        runs = []; 
        for p in pages:
            if runs and p == runs[-1][-1] + 1: runs[-1].append(p)
            else: runs.append([p])
        name = "rid/p%s.pdf" % "_".join(str(x[0]) if len(x) == 1 else "%d-%d" % (x[0], x[-1]) for x in runs)
        checks, size = cut_pages(pages, os.path.join(site, name))
        res[key] = dict(file=name, pages=pages, checks=checks, size=size)
        print(name, size // 1024, "KB", [c["chapter"] for c in checks][:1], "number not seen on:", [c["page"] for c in checks if not c["number_ok"]])
    json.dump(dict(xrefs=xs, files=res), open(os.path.join(R, f"{P}_xrefs.json"), "w"), indent=0)
    print(len(xs), "cross-references;", sum(1 for r in xs if r["internal"]), "inside this chapter;", len(res), "files")
