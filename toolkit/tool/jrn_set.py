"""Journal helper (Appropriations): cut a Journal citation's pages again from volume positions found by eye
(jrn_win.py / jrn_probe.py), when journal.py picked a wrong page (an index page, or a misread number).
jrn_set.py <results.json> <site> <key> <printed:idx> [<printed:idx> ...]   (idx counted from 0 in the whole volume)
The new pages get header_ok "eye" and date_ok None: record them in riddick/<prefix>_eye_checked.json after looking."""
import io, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import journal
from pypdf import PdfReader, PdfWriter
res = json.load(open(sys.argv[1])); site = sys.argv[2]; key = sys.argv[3]
r = res[key]; pairs = [tuple(map(int, a.split(":"))) for a in sys.argv[4:]]
w = PdfWriter()
for printed, idx in pairs:
    for p in PdfReader(io.BytesIO(journal.text_at(r["pdf"], idx)[1])).pages: w.add_page(p)
buf = io.BytesIO(); w.write(buf)
sess = r["file"].split("/")[1].split("_")[0]
fname = "jrn/%s_p%s.pdf" % (sess, "_".join(str(p) for p, _ in pairs))
open(os.path.join(site, fname), "wb").write(buf.getvalue())
r.update(file=fname, size=len(buf.getvalue()), raw=len(buf.getvalue()),
         pages=[dict(printed=p, idx=i, header_ok="eye", date_ok=None) for p, i in pairs])
json.dump(res, open(sys.argv[1], "w"), indent=1)
print(key, "->", fname, len(buf.getvalue()) // 1024, "KB")
