import json, re, html
from passage import PARAS, FOOTNOTES
from extract import parse
import os
SCR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
b = json.load(open(f"{SCR}/build.json"))
C = b["cites"]
C["1949-01-27|599|600"]["checks"][1] = dict(ok=True, text="Page numbers confirmed by eye (the scan's text missed them).")
C["1924-05-09|8217|8217"]["checks"][2] = dict(ok=True, text="Last page of the Senate's day: the header reads “House” because the House's proceedings begin lower on this page.")
C["1913-02-05|2593|2595"]["checks"][2] = dict(ok=True, text="Header reads “Congressional Record — Senate.”")
for c in C.values():
    for k in ("num_ok", "senate_ok", "kw", "dayPdf", "part", "footnotes"): c.pop(k, None)

def ordinal(n): return f"{n}{'th' if 10 <= n % 100 <= 20 else {1:'st',2:'nd',3:'rd'}.get(n % 10, 'th')}"

# footnotes as text parts, each citation a clickable part
FNS = {}
for n, text in FOOTNOTES.items():
    parts, pos = [], 0
    for m in re.finditer(r"(Jan|Feb|Mar|Apr|May|June|July|Aug|Sept|Oct|Nov|Dec)\.? \d{1,2}, \d{4}, \d+-\d, Record, pp?\. \d+(?:-\d+)?", text):
        c = parse(m.group(0))[0]
        key = f"{c['year']}-{c['month']:02d}-{c['day']:02d}|{c['first']}|{c['last']}"
        assert key in C, key
        if m.start() > pos: parts.append(dict(t=text[pos:m.start()]))
        p = dict(t=m.group(0), c=key)
        if (c["congress"], c["session"]) != (C[key]["congress"], C[key]["session"]):
            p["flag"] = (f"Riddick's prints the session here as {c['congress']}-{c['session']}; the Record shows this day in the "
                         f"{ordinal(C[key]['congress'])} Congress, {ordinal(C[key]['session'])} session ({C[key]['congress']}-{C[key]['session']}). "
                         "The date and page number are right, so these are the right pages.")
        parts.append(p); pos = m.end()
    if pos < len(text): parts.append(dict(t=text[pos:]))
    FNS[n] = dict(parts=parts, n=sum(1 for p in parts if "c" in p))

# passage HTML (static, so the text shows even without the script)
clauses, out, i = [], [], 0
for para in PARAS:
    spans = []
    for t, fn in para:
        plain = t.replace("{1337} ", "")
        words = plain.split()
        short = plain if len(words) <= 18 else " ".join(words[:8]) + " … " + " ".join(words[-7:])
        clauses.append(dict(fn=fn, short=short))
        body = html.escape(t).replace("{1337}", '<span class="pb" title="Page 1337 begins here">1337</span>')
        spans.append(f'<span class="cl" role="button" tabindex="0" aria-pressed="false" data-fn="{fn}" data-i="{i}">{body}<sup>{fn}</sup></span>')
        i += 1
    out.append("<p>" + " ".join(spans) + "</p>")
data = dict(cites=C, fns=FNS, clauses=clauses)
tpl = open(f"{SCR}/tool/reader_template.html").read()
page = tpl.replace("<!--PASSAGE-->", "\n".join(out)).replace("/*DATA*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
open("/home/user/riddick-test/site/index.html", "w").write(page)
print("clauses", len(clauses), "footnotes", len(FNS), "citation links", sum(f["n"] for f in FNS.values()),
      "flags", [(n, p["c"]) for n, f in FNS.items() for p in f["parts"] if p.get("flag")], "bytes", len(page))
