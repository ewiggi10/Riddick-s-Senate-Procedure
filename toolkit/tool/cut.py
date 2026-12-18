"""Cut cited pages out of the day PDF and verify the printed page number on each."""
import json, os, re, subprocess, sys
import gi
from pypdf import PdfReader, PdfWriter
OUT = sys.argv[2]
os.makedirs(OUT, exist_ok=True)

def page_text(pdf, i):  # i 1-based
    return subprocess.run(["pdftotext", "-layout", "-f", str(i), "-l", str(i), pdf, "-"], capture_output=True, text=True).stdout

def header_has(text, num):
    head = "\n".join([l for l in text.splitlines() if l.strip()][:4])
    # allow OCR noise: digits possibly split by spaces
    pat = r"\s?".join(list(str(num)))
    return re.search(r"(?<!\d)" + pat + r"(?!\d)", head) is not None, head.strip()[:160]

loc = json.load(open(sys.argv[1]))
report = {}
for k, r in loc.items():
    date, first, last = k.split("|"); first, last = int(first), int(last)
    g = r["granule"]; pdf = gi.fetch(g["pdf"], binary=True)
    n = len(PdfReader(pdf).pages)
    gfirst = int(g["first"])
    pages, checks = [], []
    for printed in range(first, last + 1):
        idx = printed - gfirst + 1
        ok, head = header_has(page_text(pdf, idx), printed) if 1 <= idx <= n else (False, "")
        if not ok:  # search nearby pages in case of an offset
            for d in (1, -1, 2, -2, 3, -3):
                j = idx + d
                if 1 <= j <= n:
                    ok2, head2 = header_has(page_text(pdf, j), printed)
                    if ok2:
                        idx, ok, head = j, True, head2; break
        pages.append(idx); checks.append(dict(printed=printed, pdf_page=idx, header_found=ok, header=head))
    w = PdfWriter(); rd = PdfReader(pdf)
    for i in pages:
        w.add_page(rd.pages[i - 1])
    name = f"{date}_p{first}" + (f"-{last}" if last != first else "") + ".pdf"
    with open(os.path.join(OUT, name), "wb") as f:
        w.write(f)
    report[k] = dict(file=name, size=os.path.getsize(os.path.join(OUT, name)), granule=g["id"], granule_title=g["title"],
                     part=r["part"], part_title=r["part_title"], source_pdf=g["pdf"], checks=checks)
    print(k, name, f'{report[k]["size"]/1e6:.2f}MB', ["OK" if c["header_found"] else "??" for c in checks], "|", checks[0]["header"].replace("\n", " / ")[:110])
json.dump(report, open(os.path.join(OUT, "report.json"), "w"), indent=1)
