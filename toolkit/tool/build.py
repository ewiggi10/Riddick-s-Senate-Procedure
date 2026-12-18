"""Cut cited pages, verify them, render page images and build the results page."""
import json, os, re, subprocess, shutil, datetime
import gi
from pypdf import PdfReader, PdfWriter
SCR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SITE = "/home/user/riddick-test/site"
for d in ("img", "pdf"):
    os.makedirs(os.path.join(SITE, d), exist_ok=True)

cites = json.load(open(f"{SCR}/cites.json"))
loc = json.load(open(f"{SCR}/located.json"))

def ptext(pdf, i):
    return subprocess.run(["pdftotext", "-layout", "-f", str(i), "-l", str(i), pdf, "-"], capture_output=True, text=True).stdout

def head_lines(t, n=4):
    return "\n".join([l for l in t.splitlines() if l.strip()][:n])

def has_num(s, num):
    return re.search(r"(?<!\d)" + r"\s?".join(str(num)) + r"(?!\d)", s) is not None

def part_cs(pkg):
    s = gi.part_mods(pkg)
    return int(re.search(r"<congress>(\d+)</congress>", s).group(1)), int(re.search(r"<session>(\d+)</session>", s).group(1))

def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1:'st',2:'nd',3:'rd'}.get(n % 10, 'th')}"

KEYWORDS = [("unanimous consent", r"unanimous\s+consent"), ("regular order", r"regular\s+order"),
            ("right to object", r"right\s+to\s+object")]
out_cites, summary = {}, []
for k, r in loc.items():
    date, first, last = k.split("|"); first, last = int(first), int(last)
    d = datetime.date.fromisoformat(date)
    g = r["granule"]; pdf = gi.fetch(g["pdf"], binary=True)
    rd = PdfReader(pdf); n = len(rd.pages); gfirst = int(g["first"])
    idxs, num_ok, senate_ok, kw = [], True, True, {}
    for printed in range(first, last + 1):
        idx = printed - gfirst + 1
        t = ptext(pdf, idx) if 1 <= idx <= n else ""
        if not has_num(head_lines(t), printed):
            for dlt in (1, -1, 2, -2, 3, -3):
                j = idx + dlt
                if 1 <= j <= n and has_num(head_lines(ptext(pdf, j)), printed):
                    idx, t = j, ptext(pdf, j); break
            else:
                num_ok = False
        if "SENATE" not in head_lines(t).upper().replace(" ", ""):
            senate_ok = False
        flat = re.sub(r"\s+", " ", t)
        for name, pat in KEYWORDS:
            kw[name] = kw.get(name, 0) + len(re.findall(pat, flat, re.I))
        idxs.append(idx)
    base = f"{date}_p{first}" + (f"-{last}" if last != first else "")
    w = PdfWriter()
    for i in idxs:
        pg = rd.pages[i - 1]
        if "/Annots" in pg: del pg["/Annots"]  # GPO signature widget would drag the whole day file along
        w.add_page(pg)
    with open(f"{SITE}/pdf/{base}.pdf", "wb") as f: w.write(f)
    imgs = []
    for j, i in enumerate(idxs):
        wpt = float(rd.pages[i - 1].mediabox.width)
        dpi = max(100, round(1700 / (wpt / 72)))
        stem = f"{SITE}/img/{base}_{first + j}"
        subprocess.run(["pdftoppm", "-r", str(dpi), "-jpeg", "-jpegopt", "quality=72", "-singlefile", "-f", str(i), "-l", str(i), pdf, stem], check=True)
        imgs.append(f"img/{base}_{first + j}.jpg")
    cong, sess = part_cs(r["part"])
    found = [f"“{name}” ({c}×)" for name, c in kw.items() if c]
    checks = [
        dict(ok=True, text=f"Matched to the Senate's proceedings for {d.strftime('%B')} {d.day}, {d.year} (Record pp. {g['first']}–{g['last']})."),
        dict(ok=num_ok, text=("Page number" + ("s" if last > first else "") + " confirmed in the scan's header." ) if num_ok else "Could not read the page number in the scan's header; check by eye."),
        dict(ok=senate_ok, text="Header reads “Congressional Record — Senate.”" if senate_ok else "Could not read “Senate” in the scan's header; check by eye."),
        dict(ok=bool(found), text=("Text on the cited page mentions " + ", ".join(found) + ".") if found else "Could not find “unanimous consent” in the page's text (old scans can misread words)."),
    ]
    out_cites[k] = dict(date=date, first=first, last=last, volume=r["volume"], congress=cong, session=sess,
                        congressText=f"{ordinal(cong)} Congress, {ordinal(sess)} session",
                        dateShort=f"{d.strftime('%b')}. {d.day}, {d.year}".replace("May.", "May").replace("Jun.", "June").replace("Jul.", "July").replace("Sep.", "Sept."),
                        dateLong=f"{d.strftime('%B')} {d.day}, {d.year}", pdf=f"pdf/{base}.pdf", imgs=imgs,
                        dayUrl=f"https://www.govinfo.gov/app/details/{r['part']}/{g['id']}", dayPdf=g["pdf"],
                        part=r["part_title"], checks=checks, footnotes=[], num_ok=num_ok, senate_ok=senate_ok, kw=kw)
    summary.append((k, num_ok, senate_ok, kw, idxs))
    print(k, "num", num_ok, "senate", senate_ok, kw, "pdfpages", idxs)

# footnotes in book order, with flags where the book's Congress-session differs from the Record
fns, flags = [], []
for c in cites:
    k = f"{c['year']}-{c['month']:02d}-{c['day']:02d}|{c['first']}|{c['last']}"
    oc = out_cites[k]
    if c["footnote"] not in oc["footnotes"]: oc["footnotes"].append(c["footnote"])
    ref = dict(key=k)
    if (c["congress"], c["session"]) != (oc["congress"], oc["session"]):
        ref["flag"] = f"book: {c['congress']}-{c['session']}"
        flags.append((c["footnote"], oc["dateLong"], f"{c['congress']}-{c['session']}", f"{oc['congress']}-{oc['session']}"))
    if not fns or fns[-1]["n"] != c["footnote"]:
        fns.append(dict(n=c["footnote"], refs=[]))
    fns[-1]["refs"].append(ref)
json.dump(dict(cites=out_cites, footnotes=fns, flags=flags), open(f"{SCR}/build.json", "w"), indent=1)
print("flags:", flags)
