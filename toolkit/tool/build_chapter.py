"""Build a chapter's reading page: index.html (text and contents, static) and data.json (footnotes, citations).

Usage: build_chapter.py <prefix> <site folder>
Reads riddick/<prefix>_doc.json, _refjob.json, _jobs.json, _cut_results.json (and their _daily versions),
_daily_final.json, _journal_results.json, _xrefs.json, _eye_checked.json, _heads.json, riddick/home.json (the home page's
address, for the links back to it) and tool/fixes/<prefix>.json:
  config      title (else govinfo's chapter title), toc ("heads": grouped under the main headings; "az": A to Z),
              kw_main (the keyword every cited page should mention), law_targets, title_override, word_map,
              text_note (a sentence added to the footer's note on the text), pb_titles ({book page: text} added to
              that page's boxed number, e.g. a page taken from another scan)
  cite_fixes  per citation: note (orange), dates, pages, daily, nofile, sess, sess_label, copy_sess, house_journal (a Journal
              page that is the House Journal's: labelled so);
              nofile with no job (no Record for that day on govinfo): source, copy; same_as (show another citation's
              pages, e.g. a Journal page misprinted as the Record's) with cited (the citation as printed);
              why (for a Journal citation: why govinfo.gov has no scan of that Journal, when it is not the 1946 limit)
  page_notes  {printed page: text} for a page whose running head is not the expected one; key "file#page" when two files share the number
  extra_notes {cite key: text} (blue)
  jrn_search  Record pages standing in for Senate Journals not on govinfo.gov (after 1946, or a missing volume; see daily_direct.py)
"""
import json, re, html, os, sys, datetime, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cites import footnote_refs, text_refs
from assemble import join_word
import gi, law

T = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(T, "..", "riddick")
P, SITE = sys.argv[1], sys.argv[2].rstrip("/")
J = lambda name: json.load(open(os.path.join(R, name)))
def J_opt(name, default):
    p = os.path.join(R, name)
    return json.load(open(p)) if os.path.exists(p) else default

doc = J(f"{P}_doc.json")
FX = json.load(open(os.path.join(T, "fixes", f"{P}.json")))
CFG = FX.get("config", {})
CFIX = FX.get("cite_fixes", {})
REFJOB, REFJOB_D = J(f"{P}_refjob.json"), J_opt(f"{P}_refjob_daily.json", {})
JOBS = {j["key"]: j for j in J(f"{P}_jobs.json") + J_opt(f"{P}_jobs_daily.json", [])}
CUT = {c["key"]: c for c in J(f"{P}_cut_results.json") + J_opt(f"{P}_cut_results_daily.json", [])}
DAILY = J_opt(f"{P}_daily_final.json", {})
JRN = J_opt(f"{P}_journal_results.json", {})
XR = J_opt(f"{P}_xrefs.json", dict(xrefs=[], files={}))
EYE = {(p["file"], p["index"]) for p in J_opt(f"{P}_eye_checked.json", dict(pages=[]))["pages"]}
HEADS = J(f"{P}_heads.json")
CHP = {int(k): tuple(v) for k, v in J("chapter_pages.json").items()}
GRAN = {}
for line in open(os.path.join(R, "granules.txt")):
    a = line.rstrip("\n").split("\t")
    if len(a) >= 2 and a[0].startswith("GPO-RIDDICK-1992-"): GRAN[int(a[0].rsplit("-", 1)[1])] = a[1]
FIRST_PB = next(t["pb"] for b in doc["doc"] for t in b["toks"] if t.get("pb"))
PART = CFG.get("part") or [k for k, v in sorted(CHP.items()) if v[0] == FIRST_PB][-1]
FIRST, LAST = CHP[PART]
CH = CFG.get("title") or GRAN[PART]
KW_MAIN = CFG.get("kw_main", "unanimous consent")
PAGE_NOTES = {int(k): v for k, v in FX.get("page_notes", {}).items() if "#" not in k}
PAGE_NOTES_F = {k: v for k, v in FX.get("page_notes", {}).items() if "#" in k}   # "rec/<file>.pdf#<printed page>": for a page number that two files share
EXTRA_NOTES = FX.get("extra_notes", {})
WORD_MAP = CFG.get("word_map", {})
HOME_URL = J_opt("home.json", {}).get("home", {}).get("url")   # the home page listing every chapter
if not HOME_URL: sys.exit("riddick/home.json must give the home page's url (home.url): every chapter page links back to it")

MONTH = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
MABBR = ["Jan.", "Feb.", "Mar.", "Apr.", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec."]
esc = lambda s: html.escape(str(s), quote=True)


def ordinal(n):
    n = int(n)
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def bb_ord(n):          # Bluebook: 2d, 3d
    n = int(n)
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'd', 3: 'd'}.get(n % 10, 'th')}"


def dlong(iso):
    d = datetime.date.fromisoformat(iso) if isinstance(iso, str) else datetime.date(*iso)
    return f"{MONTH[d.month - 1]} {d.day}, {d.year}"


def dabbr(t):
    d = datetime.date(*t) if not isinstance(t, datetime.date) else t
    return f"{MABBR[d.month - 1]} {d.day}, {d.year}"


def dates_text(dates):
    """[(1957,3,27),(1957,6,11)] -> 'March 27 and June 11, 1957'"""
    ds = [datetime.date(*t) for t in dates]
    if len(ds) == 1: return dlong(ds[0].isoformat())
    parts, prev = [], None
    for d in ds:
        parts.append(f"{MONTH[d.month - 1]} {d.day}" if (prev is None or prev.month != d.month) else str(d.day))
        prev = d
    return (", ".join(parts[:-1]) + " and " + parts[-1] + f", {ds[-1].year}") if len(parts) > 1 else parts[0] + f", {ds[-1].year}"


def num(n):            # Bluebook: commas in numbers of five or more digits
    return f"{n:,}" if n >= 10000 else str(n)


def span_txt(a, b, pfx=""):
    """6891, 6892 -> '6891–92'; with commas for big numbers: 29998, 29999 -> '29,998–99'"""
    if a == b: return pfx + num(a)
    sa, sb = str(a), str(b)
    i = 0
    while i < len(sa) - 1 and len(sa) == len(sb) and sa[i] == sb[i]: i += 1
    tail = sb[i:] if len(sa) == len(sb) else sb
    if len(tail) == 1 and len(sb) > 1: tail = sb[-2:]
    return pfx + num(a) + "–" + tail


def runs(pages):
    out = []
    for p in pages:
        if out and p == out[-1][1] + 1: out[-1][1] = p
        else: out.append([p, p])
    return out


def ref_pages(q):
    """A Record reference's pages as the book gives them, tidied: 'pp. 12780, 12855–61', 'pp. S 11196–97'."""
    sp = []
    for p in q["pages"]:
        a, b = p["first"], p["last"]
        sp.append((p["pfx"] + " " if p.get("pfx") else "") + (str(a) if a == b else f"{a}–{span_txt(a, b).split('–')[1]}"))
    return ("p. " if sum(p["last"] - p["first"] + 1 for p in q["pages"]) == 1 else "pp. ") + ", ".join(sp)


def pages_label(pages, word=True):
    rs = runs(pages)
    s = ", ".join(str(a) if a == b else f"{a}–{b}" for a, b in rs)
    return (("p. " if len(pages) == 1 else "pp. ") + s) if word else s


_cs = {}
def congress_session(part):
    if part not in _cs:
        s = gi.part_mods(part)
        _cs[part] = (int(re.search(r"<congress>(\d+)</congress>", s).group(1)), int(re.search(r"<session>(\d+)</session>", s).group(1)))
    return _cs[part]


def smart(s):
    """Straight quotes to curly ones."""
    s = re.sub(r'(^|[\s(\[—])"', r"\1“", s)
    s = s.replace('"', "”")
    s = re.sub(r"(^|[\s(\[—])'", r"\1‘", s)
    return s.replace("'", "’")


SMALL = {"a", "an", "and", "as", "at", "but", "by", "for", "in", "of", "on", "or", "the", "to", "upon", "with"}
def title_case(s):
    """An all-capitals heading ("ADVISORY OPINION") in title case; others as printed."""
    letters = re.sub(r"[^A-Za-z]", "", s)
    if not letters or letters != letters.upper() or len(letters) < 4: return s
    out = []
    for i, w in enumerate(s.split(" ")):
        if "." in w or not re.search(r"[A-Z]{2,}", w): out.append(w); continue
        lw = w.lower()
        if i > 0 and lw in SMALL: out.append(lw); continue
        k = re.search(r"[a-z]", lw).start()
        out.append(lw[:k] + lw[k].upper() + lw[k + 1:])
    return " ".join(out)


def cite_for_riddick(page_fn):
    pg, n = page_fn
    return f", cited in Floyd M. Riddick & Alan S. Frumin, Riddick's Senate Procedure {pg} n.{n} (1992)"


cites = {}          # id -> record
cite_order = []


def add_cite(rec):
    cites[rec["id"]] = rec
    cite_order.append(rec["id"])
    return rec["id"]


def need_law(cid):
    if cid not in cites:
        if not os.path.exists(os.path.join(SITE, "law", cid + ".pdf")) and not law.DOCS.get(cid[4:], {}).get("nofile"):
            raise SystemExit(f"{cid}: make its PDF first: python3 law.py {SITE} {cid}")
        add_cite(law.record(SITE, cid))
    return cid


def chamber_of(title):
    return "House" if title.startswith("House") else "Senate"


def page_checks(cut, file, jp):
    """Per-page checks for a cut Record file: page numbers, running heads, keywords."""
    n = len(cut["pages"])
    auto, eye, other = [], [], []
    for i, p in enumerate(cut["pages"]):
        if (file, i) in EYE: eye.append(p["printed"])
        elif p["header_ok"]: auto.append(p["printed"])
        else: other.append(p["printed"])
    out = []
    if auto and not eye and not other:
        out.append(dict(ok=True, t=("Page number" if n == 1 else "Page numbers") + " confirmed in the scan's running head."))
    else:
        if auto: out.append(dict(ok=True, t=f"{pages_label(auto).capitalize()}: number confirmed in the scan's running head."))
        if eye: out.append(dict(ok=True, t=f"{pages_label(eye).capitalize()}: {'number' if len(eye) == 1 else 'numbers'} checked by eye on the scan."))
        if other: out.append(dict(ok=False, t=f"{pages_label(other).capitalize()}: the page number could not be confirmed."))
    kinds = [HEADS.get(f"{file}#{i}", {}).get("kind") for i in range(n)]
    expect = [chamber_of(jp[i].get("title", "Senate")) for i in range(n)]
    if all(k == e for k, e in zip(kinds, expect)):
        if set(expect) == {"Senate"}: out.append(dict(ok=True, t="The running head reads “Congressional Record — Senate.”"))
        elif set(expect) == {"House"}: out.append(dict(ok=True, t="The running head reads “Congressional Record — House.”"))
        else: out.append(dict(ok=True, t="The running heads read “Congressional Record — House” on the House's pages and “Congressional Record — Senate” on the Senate's."))
    names = {"House": "“House”", "Senate": "“Senate”", "Extensions": "“Extensions of Remarks”"}
    for i, p in enumerate(cut["pages"]):
        k, e = kinds[i], expect[i]
        if k is None or k == e: continue
        if f"{file}#{p['printed']}" in PAGE_NOTES_F: out.append(dict(ok=True, t=PAGE_NOTES_F[f"{file}#{p['printed']}"]))
        elif p["printed"] in PAGE_NOTES: out.append(dict(ok=True, t=PAGE_NOTES[p["printed"]]))
        elif e == "Senate" and p["printed"] == jp[i]["glast"]:
            nxt = {"House": "the House's", "Extensions": "the Extensions of Remarks"}.get(k, "the next part")
            out.append(dict(ok=True, t=f"Page {p['printed']} is where the Senate's proceedings for the day end and {nxt} begin, so its running head reads {names[k]}."))
        else:
            out.append(dict(ok=False, t=f"Page {p['printed']}: the running head reads {names[k]}."))
            ODD.append((file, p["printed"], k))
    kw = collections.Counter()
    for p in cut["pages"]: kw.update(p.get("kw", {}))
    found = [f"“{k}” ({v}×)" for k, v in kw.items() if v]
    if found: out.append(dict(ok=True, t="The scan's text of " + ("this page" if n == 1 else "these pages") + " mentions " + ", ".join(found) + "."))
    return out, kw


ODD = []


def filed(g, edition="Record", pl=None):
    what = pl or ("this page" if g.get("one") else "these pages")
    t = g.get("title", "Senate")
    if t.startswith("Senate") or t.startswith("House"):
        who = "the Senate's" if t.startswith("Senate") else "the House's"
        return dict(ok=True, t=f"govinfo.gov files {what} with {who} proceedings for {dlong(g['date'])} ({edition} vol. {g['volume']}, pp. {g['gfirst']}–{g['glast']}).")
    return dict(ok=True, t=f"govinfo.gov files {what} with the whole Record for {dlong(g['date'])} (vol. {g['volume']}, pp. {g['gfirst']}–{g['glast']}), not with the Senate's part.")


def sess_note(bs, cong, sess, what="The date and page numbers are right, so these are the cited pages."):
    m = re.fullmatch(r"(\d+)-(\d)", bs or "")
    if m and (int(m.group(1)), int(m.group(2))) != (cong, sess):
        return dict(w=True, t=f"Riddick's prints the session as {bs}; the Record shows this day in the {ordinal(cong)} Congress, {ordinal(sess)} session ({cong}-{sess})." + (f" {what}" if what else ""))
    return None


def record_nojob(key, r, fn, fx):
    """A Record citation for a day govinfo.gov has no Record for (before 1873 the debates were printed in the Congressional
    Globe): cite_fixes gives nofile, note and check, and may give source (e.g. "Congressional Globe") and copy."""
    dates = [tuple(d) for d in (fx.get("dates") or r["dates"])]
    pages = fx.get("pages") or [[p["first"], p["last"]] for p in r["pages"]]
    cited = [p for a, b in pages for p in range(a, b + 1)]
    # Senators (2026-12-17): a special session of the Senate ("2-Special Session", sess "2-S") is labelled as such
    m = re.fullmatch(r"(\d+)-(\d|S)", fx.get("sess") or r.get("sess") or "")
    special = m.group(2) == "S"
    cong, sess = int(m.group(1)), (1 if special else int(m.group(2)))
    iso = datetime.date(*dates[0]).isoformat()
    src = fx.get("source", "Congressional Record")
    plabel = pages_label(cited) if cited else "no page given"     # Congressional Record (2026-12-16): a date cited with no page and none found
    copy = (fx.get("copy") or f"{src}, {bb_ord(cong)} Cong., {bb_ord(sess)} Sess. {', '.join(span_txt(a, b) for a, b in pages) or 'Record'} ({dates[0][0]})") \
        + cite_for_riddick((fn["page"], fn["n"]))
    return dict(type="cite", id=key, k="rec", h=f"Senate, {dates_text(dates)}", d=iso, file=None,
                sub=f"{src}, {plabel} · {ordinal(cong)} Congress, " + ("special session of the Senate" if special else f"{ordinal(sess)} session"),
                cap=[], notes=[dict(w=True, t=fx["note"])], checks=[dict(ok=False, t=fx.get("check", "The cited page is not on govinfo.gov."))],
                links=[], copy=copy, save=None,
                ix=dict(g="rec", sort=f"{iso}|{(cited or [0])[0]:06d}", date=dlong(iso), c=f"{src}, {plabel} (not on govinfo.gov)"))


def same_as_cite(key, r, fn, fx):
    """A citation that shows the pages of an earlier citation (cite_fixes "same_as": its key), with an orange note:
    e.g. "Record, p. 417" printed where the same day's Journal p. 417, cited in another footnote, is meant."""
    t = cites[fx["same_as"]]
    base = t["copy"].split(", cited in Floyd M. Riddick")[0]
    tsub = t["sub"].split(" · ")[-1]
    return dict(t, id=key, sub=f"Cited: {fx['cited']} · Shown: {tsub}", notes=[dict(w=True, t=fx["note"])] + [n for n in t["notes"] if not n["w"]],
                copy=base + cite_for_riddick((fn["page"], fn["n"])),
                ix=dict(t["ix"], c=f"{t['ix']['c']} (cited as {fx['cited']})"))


def record_cite(key, r, fn):
    """Bound-edition Congressional Record citation."""
    fx = CFIX.get(key, {})
    if fx.get("same_as"): return same_as_cite(key, r, fn, fx)
    if fx.get("nofile") and key not in REFJOB: return record_nojob(key, r, fn, fx)
    jk = REFJOB[key]
    job, cut = JOBS[jk], CUT.get(jk)
    jp = job["pages"]
    dates = [tuple(d) for d in (fx.get("dates") or r["dates"])]
    month_only = not dates and r.get("month")          # "July 1950, 81-2, Record, p. 10378": no day printed
    if month_only: dates = sorted({tuple(int(x) for x in p["date"].split("-")) for p in jp})
    pages = fx.get("pages") or [[p["first"], p["last"]] for p in r["pages"]]
    part = jp[0]["part"]
    cong, sess = congress_session(part)
    # Contempts fn 7: a cite of a special session of the Senate ("63-Special Session"; sess "63-S"), which govinfo files
    # with the volume's first session
    sess_words = (f"{ordinal(cong)} Congress, special session of the Senate" if str(fx.get("sess") or r.get("sess") or "").endswith("-S")
                  else f"{ordinal(cong)} Congress, {ordinal(sess)} session")
    vol = jp[0]["volume"]
    copy_pages = ", ".join(span_txt(a, b) for a, b in pages)
    years = sorted({d[0] for d in dates})
    copy = f"{vol} Cong. Rec. {copy_pages} ({'–'.join(str(y) for y in years)})" + cite_for_riddick((fn["page"], fn["n"]))
    if fx.get("nofile"):        # the cited page is not in govinfo's scan
        cited = [p for a, b in pages for p in range(a, b + 1)]
        iso = datetime.date(*dates[0]).isoformat()
        return dict(type="cite", id=key, k="rec", h=f"Senate, {dates_text(dates)}", d=iso, file=None,
                    sub=f"Congressional Record, vol. {vol}, {pages_label(cited)} · {sess_words}",
                    cap=[], notes=[dict(w=True, t=fx["note"])], checks=[dict(ok=False, t=fx.get("check", "The cited page is not in govinfo.gov's scan."))],
                    links=[dict(t="Nearest day on govinfo.gov", href=f"https://www.govinfo.gov/app/details/{part}/{jp[0]['gid']}")],
                    copy=copy, save=None, ix=dict(g="rec", sort=f"{iso}|{cited[0]:06d}", date=dlong(iso), c=f"Vol. {vol}, {pages_label(cited)} (not on govinfo.gov)"))
    file = cut["file"]
    gdates = sorted({p["date"] for p in jp})
    printed = [p["printed"] for p in cut["pages"]]
    notes, checks = [], []
    if fx.get("note"): notes.append(dict(t=fx["note"], w=True))
    sn = sess_note(fx.get("sess") or r.get("sess"), cong, sess, what=None if (fx.get("dates") or fx.get("pages")) else "The date and page numbers are right, so these are the cited pages.")
    if sn: notes.append(sn)
    cited_iso = {datetime.date(*d).isoformat() for d in dates}
    began = datetime.date(*r["began"]).isoformat() if r.get("began") else None
    if began and began in gdates:
        notes.append(dict(w=False, t=f"Riddick's dates this {dates_text(dates)}, after midnight of the session that began on {dlong(began)}; the Record files the whole session under {dlong(began)}."))
        cited_iso.add(began)
    off = [g for g in gdates if g not in cited_iso]
    who = "the House's" if all(p.get("title", "").startswith("House") for p in jp) else "the Senate's"
    if off and not fx.get("dates"):
        if len(off) == len(gdates):
            notes.append(dict(w=False, t=f"Riddick's dates this {dates_text(dates)}, but these pages are in {who} proceedings for {' and '.join(dlong(g) for g in gdates)}. The page numbers are as printed, so these are the cited pages."))
        else:
            bits = [f"{pages_label([p['printed'] for p in jp if p['date'] == g])} {'is' if sum(1 for p in jp if p['date'] == g) == 1 else 'are'} in {who} proceedings for {dlong(g)}" for g in off]
            notes.append(dict(w=False, t=f"Riddick's gives one date, {dates_text(dates)}, but " + "; ".join(bits) + ". The page numbers are as printed, so these are the cited pages."))
    if month_only:
        notes.append(dict(w=True, t=f"Riddick's gives only the month, {MONTH[r['month'][1] - 1]} {r['month'][0]}, with no day. "
                                    f"{pages_label(printed).capitalize()} {'is' if len(printed) == 1 else 'are'} in {who} proceedings for {dates_text(dates)}."))
    grs = {}
    for p in jp: grs.setdefault(p["gid"], dict(p, one=len(jp) == 1, pages=[])); grs[p["gid"]]["pages"].append(p["printed"])
    for g in grs.values(): checks.append(filed(g, pl=pages_label(g["pages"]) if len(grs) > 1 else None))
    pc, kw = page_checks(cut, file, jp)
    checks += pc
    if key in EXTRA_NOTES: notes.append(dict(t=EXTRA_NOTES[key], w=False))
    first = jp[0]
    # whose proceedings the pages are: from govinfo's filing, or for a page filed with the whole day, its running head
    chambers = []
    for i, p in enumerate(jp):
        t = p.get("title", "")
        c = chamber_of(t) if t.startswith(("Senate", "House")) else HEADS.get(f"{file}#{i}", {}).get("kind")
        if c in ("Senate", "House") and c not in chambers: chambers.append(c)
    h = (" and ".join(chambers) or "Senate") + ", " + (dlong(gdates[0]) if len(gdates) == 1 else dates_text([tuple(map(int, g.split("-"))) for g in gdates]))
    return dict(type="cite", id=key, k="rec", h=h, d=gdates[0], file=file,
                sub=f"Congressional Record, vol. {vol}, {pages_label(printed)} · {sess_words}",
                cap=[f"Record page {p}" for p in printed], notes=notes, checks=checks,
                links=[dict(t="Whole day on govinfo.gov", href=f"https://www.govinfo.gov/app/details/{first['part']}/{first['gid']}")],
                copy=copy, save=f"Cong-Rec-{gdates[0]}-p{pages_label(printed, False).replace('–', '-').replace(', ', '_')}.pdf",
                ix=dict(g="rec", sort=f"{gdates[0]}|{printed[0]:06d}", date=dlong(gdates[0]), c=f"Vol. {vol}, {pages_label(printed)}"),
                kwzero=not kw.get(KW_MAIN))


def orig_context(pdf, gfirst, page, phrase, width=110):
    """The scan's own wording around the matched phrase (from the cached page text), cut at word boundaries."""
    name = re.sub(r"[^A-Za-z0-9]", "_", pdf.rsplit("/", 1)[-1])
    path = os.path.join(T, "..", "cache", "ptext", f"{name}_{page - gfirst}.json")
    if not os.path.exists(path): return None
    txt = " ".join(json.load(open(path)))
    txt = re.sub(r"(\w)­\s*(\w)", r"\1\2", txt)
    txt = re.sub(r"(\w)- (\w)", r"\1\2", txt)
    txt = re.sub(r"\s+", " ", txt)
    words = phrase.split()
    pat = r"\W+".join(re.escape(w) for w in words)
    m = re.search(pat, txt, re.I)
    if not m: return None
    a = txt.rfind(" ", 0, max(0, m.start() - width)) + 1
    b = txt.find(" ", min(len(txt), m.end() + width))
    if b < 0: b = len(txt)
    return txt[a:b].strip()


def column_quote(file, index, phrase, width=110):
    """The wording around phrase on a two-column page whose scanned text mixes the columns line by line (old volumes of
    the Record): each scanned word goes to the column its middle falls in, and the column is read line by line.
    file is a cut file in SITE, index its page (from 0)."""
    import subprocess
    i = str(index + 1)
    bb = subprocess.run(["pdftotext", "-f", i, "-l", i, "-bbox", os.path.join(SITE, file), "-"], capture_output=True, text=True).stdout
    m = re.search(r'<page width="([\d.]+)"', bb)
    if not m: return None
    mid = float(m.group(1)) / 2
    words = [(float(a), float(b), float(c), float(d), html.unescape(t))
             for a, b, c, d, t in re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', bb)]
    pat = r"\W+".join(re.escape(x) for x in phrase.split())
    for left in (True, False):
        col = sorted((w for w in words if ((w[0] + w[2]) / 2 < mid) == left), key=lambda w: (w[1], w[0]))
        lines, y = [], None
        for w in col:
            if y is None or w[1] - y > (w[3] - w[1]) * 0.6: lines.append([]); y = w[1]
            lines[-1].append(w)
        t = "\n".join(" ".join(w[4] for w in sorted(l)) for l in lines)
        t = re.sub(r"\s+", " ", re.sub(r"(\w)-\n(\w)", r"\1\2", t))
        mm = re.search(pat, t, re.I)
        if not mm: continue
        a = t.rfind(" ", 0, max(0, mm.start() - width)) + 1
        b = t.find(" ", min(len(t), mm.end() + width))
        return t[a:b if b >= 0 else len(t)].strip()
    return None


def piece_label(pc):
    return f"{pc['pfx']} {pc['s_first']}" + (f"–{str(pc['s_last'])[-2:] if len(str(pc['s_last'])) == len(str(pc['s_first'])) else pc['s_last']}" if pc["s_last"] != pc["s_first"] else "")


def daily_cite(key, r, fn):
    """Daily-edition citation ("p. S 4213"), shown as the same passage in the permanent edition."""
    fx = CFIX.get(key, {})
    jk = REFJOB_D[key]
    cut = CUT[jk]
    dd = DAILY[key]
    file = cut["file"]
    pcs = dd["pieces"]
    date = dd["date"]
    y = int(date[:4])
    vol = pcs[0]["volume"]
    part = pcs[0]["part"]
    cong, sess = congress_session(part)
    printed = [p["printed"] for p in cut["pages"]]
    labels = [piece_label(pc) for pc in pcs]
    s_label = ", ".join(labels)
    chambers = []
    for pc in pcs:
        c = "House" if pc["pfx"] == "H" else "Senate"
        if c not in chambers: chambers.append(c)
    notes, checks = [], []
    if fx.get("note"): notes.append(dict(t=fx["note"], w=True))
    sn = sess_note(r.get("sess"), cong, sess, "The date and page match, so these are the cited pages.")
    if sn: notes.append(sn)
    gdates = sorted({pc["gdate"] for pc in pcs})
    if dd.get("began") and dd["began"] in gdates:
        notes.append(dict(w=False, t=f"Riddick's dates this {dlong(date)}, after midnight of the session that began on {dlong(dd['began'])}; the Record files the whole session under {dlong(dd['began'])}."))
    # Congressional Record (2026-12-16): a cite of several days ("July 9 and 12, 1956") is misdated only if a page falls on none of them
    elif any(g not in {date} | {"%04d-%02d-%02d" % tuple(d) for d in r.get("dates", [])} for g in gdates):
        notes.append(dict(w=False, t=f"Riddick's dates this {dlong(date)}, but the passage is in the proceedings the Record files under {' and '.join(dlong(g) for g in gdates)}."))
    where = lambda pc: "the House's proceedings" if pc["pfx"] == "H" else "the Senate's"
    if len(pcs) == 1:
        pc = pcs[0]
        notes.append(dict(w=False, t=f"Riddick's cites the daily edition of the Record ({'page' if pc['s_first'] == pc['s_last'] else 'pages'} {s_label}), which is not online for {y}. These are the same proceedings in the permanent edition, which numbers its pages differently. The passage was found on p. {pc['match_page']} by matching its wording (see “How this link was checked”); the page next to it is included in case the passage runs over."))
    else:
        bits = " and ".join(f"page {piece_label(pc)} on p. {pc['match_page']} ({where(pc)})" for pc in pcs)
        notes.append(dict(w=False, t=f"Riddick's cites the daily edition of the Record (pages {' and '.join(labels)}), which is not online for {y}. These are the same proceedings in the permanent edition, which numbers its pages differently. Each passage was found by matching its wording: {bits}. The page next to each is included in case the passage runs over."))
    probable = any(pc.get("confidence") == "probable" for pc in pcs)
    if probable and not fx.get("note"):
        notes.append(dict(w=True, t="This is a probable match: the passage fits the footnote, but its wording is common enough that it could not be tied to the cited page as firmly as the others."))
    if key in EXTRA_NOTES: notes.append(dict(t=EXTRA_NOTES[key], w=False))
    seen = set()
    for pc in pcs:
        if pc["gid"] in seen: continue
        seen.add(pc["gid"])
        checks.append(filed(dict(title=pc["gtitle"], date=pc["gdate"], volume=pc["volume"], gfirst=pc["gfirst"], glast=pc["glast"], one=False),
                            "permanent edition,", pl=f"the pages for {piece_label(pc)}" if len(pcs) > 1 else None))
    for pc in pcs:
        ctx = orig_context(pc["pdf"], pc["gfirst"], pc["match_page"], pc["phrase"]) or pc["context"][40:170].strip()
        who = "House's" if pc["pfx"] == "H" else "Senate's"
        checks.append(dict(ok=pc.get("confidence") != "probable",
                           t=f"Found by searching the {who} pages for the day in the permanent edition for the footnote's subject; p. {pc['match_page']} reads: “…{ctx}…”"))
    pc_, kw = page_checks(cut, file, JOBS[jk]["pages"])
    checks += pc_
    copy_pages = ", ".join(span_txt(pc["s_first"], pc["s_last"], pc["pfx"]) for pc in pcs)
    copy = f"{vol} Cong. Rec. {copy_pages} (daily ed. {dabbr(datetime.date.fromisoformat(date))})" + cite_for_riddick((fn["page"], fn["n"]))
    first = pcs[0]
    return dict(type="cite", id=key, k="daily", h=f"{' and '.join(chambers)}, {dlong(date)}", d=date, file=file,
                sub=f"Cited: daily edition, {'p.' if len(pcs) == 1 and pcs[0]['s_first'] == pcs[0]['s_last'] else 'pp.'} {s_label} · Shown: permanent edition, vol. {vol}, {pages_label(printed)} · {ordinal(cong)} Congress, {ordinal(sess)} session",
                cap=[f"Permanent edition page {p}" for p in printed], notes=notes, checks=checks,
                links=[dict(t="Whole day on govinfo.gov", href=f"https://www.govinfo.gov/app/details/{first['part']}/{first['gid']}")],
                copy=copy, save=f"Cong-Rec-{date}-daily-{s_label.replace(' ', '').replace('–', '-').replace(',', '_')}.pdf",
                ix=dict(g="rec", sort=f"{date}|{printed[0]:06d}", date=dlong(date), c=f"Vol. {vol}, {'p.' if len(pcs) == 1 else 'pp.'} {s_label} (daily)"))


def vol_label(s):
    """Serial Set volume title, without its "[bound with ...]" note."""
    s = re.sub(r"\s*\[bound with [^\]]*\]", "", s)
    return re.sub(r", (Senate Journal, )", r", and \1", s)


def journal_cite(key, r, fn, twin=None):
    fx = CFIX.get(key, {})
    dates = [tuple(d) for d in (fx.get("dates") or r["dates"])]
    sraw = fx.get("sess") or r["sess"]
    if re.fullmatch(r"\d+-S", sraw):
        # a special session of the Senate ("Mar. 29, 1893, 53-Special Session, Journal, p. 178", Credentials and Oath of
        # Office fn 53): its Journal is bound after the last session of the Congress before (journal.py special_volume)
        cong, sess = int(sraw.split("-")[0]), None
        sess_label = fx.get("sess_label") or f"{ordinal(cong)} Congress, special session of the Senate"
        copy_sess = fx.get("copy_sess") or f"{bb_ord(cong)} Cong., Spec. Sess."
        sess_short = "spec. sess."
    else:
        m = re.fullmatch(r"(\d+)-(\d)(?:-(\d))?", sraw)
        cong, sess = int(m.group(1)), int(m.group(2))
        sess_label = fx.get("sess_label") or f"{ordinal(cong)} Congress, {ordinal(sess)} session"
        copy_sess = fx.get("copy_sess") or f"{bb_ord(cong)} Cong., {bb_ord(sess)} Sess."
        sess_short = f"{ordinal(sess)} sess."
    jpages = [(p["first"], p["last"]) for p in r["pages"]]
    jlabel = pages_label([p for a, b in jpages for p in range(a, b + 1)])
    years = sorted({d[0] for d in dates})
    hj = fx.get("house_journal")      # Bills fn 19: Riddick's "Journal" page is the House Journal's (the page is shown as cited)
    copy = f"{'H.' if hj else 'S.'} Journal, {copy_sess} {', '.join(span_txt(a, b) for a, b in jpages)} ({'–'.join(map(str, years))})" + cite_for_riddick((fn["page"], fn["n"]))
    iso = datetime.date(*dates[0]).isoformat()
    notes = [dict(t=fx["note"], w=True)] if fx.get("note") else []
    jr = JRN.get(key, {})
    if jr.get("file"):
        printed = [p["printed"] for p in jr["pages"]]
        checks = [dict(ok=True, t=f"From {vol_label(jr['volume_label'])} (U.S. Serial Set), on govinfo.gov.")]
        for i, p in enumerate(jr["pages"]):
            if (jr["file"], i) in EYE:
                checks.append(dict(ok=True, t=f"Page {p['printed']}: number and date checked by eye in the scan's running head."))
                continue
            if p["header_ok"] == "printed": checks.append(dict(ok=True, t=f"Page {p['printed']}: number confirmed in the scan's running head."))
            elif p["header_ok"] == "neighbors": checks.append(dict(ok=True, t=f"Page {p['printed']}: the scan misreads this page's number, but the pages on either side read {p['printed'] - 1} and {p['printed'] + 1}."))
            else: checks.append(dict(ok=False, t=f"Page {p['printed']}: page number not confirmed."))
            if p["date_ok"] is True: checks.append(dict(ok=True, t=f"Page {p['printed']} carries the day's date, {dates_text(dates)}, or follows the page that does." if len(dates) == 1 else f"Page {p['printed']} carries one of the cited dates, or follows the page that does."))
            elif p["date_ok"] == "weekday":
                wd = datetime.date(*dates[0]).strftime("%A")
                checks.append(dict(ok=True, t=f"Page {p['printed']} shows “{wd}, {MONTH[dates[0][1] - 1]}” in its date line; the day's number is too faint in the scan, but {dlong(datetime.date(*dates[0]).isoformat())} was a {wd}."))
            else: checks.append(dict(ok=False, t=f"Page {p['printed']}: the day's date was not found on it or on the pages just before it."))
        if key in EXTRA_NOTES: notes.append(dict(t=EXTRA_NOTES[key], w=False))     # Bills 125.0 (before, a Journal page's blue note was dropped)
        return dict(type="cite", id=key, k="jrn", h=f"{'House' if hj else 'Senate'} Journal, {dates_text(dates)}", d=iso, file=jr["file"],
                    sub=f"Journal of the {'House of Representatives' if hj else 'Senate'}, {sess_label}, {pages_label(printed)}",
                    cap=[f"Journal page {p}" for p in printed], notes=notes, checks=checks,
                    links=[dict(t="Whole volume on govinfo.gov", href=f"https://www.govinfo.gov/app/details/{jr['volume']}")],
                    copy=copy, save=f"{'House' if hj else 'Senate'}-Journal-{iso}-p{pages_label(printed, False).replace('–', '-').replace(', ', '_')}.pdf",
                    ix=dict(g="jrn", sort=f"{iso}|{printed[0]:06d}", date=dates_text(dates), c=f"{ordinal(cong)} Cong., {sess_short}, {pages_label(printed)}" + (" (House Journal)" if hj else "")))
    # No scan of this Journal on govinfo (the Serial Set's Senate Journals end with 1946): show the Record's pages for the day.
    # cite_fixes "why" gives the reason when it is another one (a volume missing from govinfo's Serial Set).
    why = fx.get("why")
    gone = dict(w=True, t=f"The Senate Journal for {years[0]} is not on govinfo.gov: "
                          + (f"{why}. " if why else "its scans of the Senate Journal (in the U.S. Serial Set) stop with 1946. ")
                          + "The Journal is the Senate's official record of what it did each day, and the Congressional Record reports the same proceedings, "
                          + f"so the link shows the Record's pages for {'the day' if len(dates) == 1 else 'those days'} instead.")
    early = years[0] < 1817        # govinfo's Serial Set begins with the 15th Congress (1817)
    none_found = dict(ok=True, t=f"No Senate Journal for the {sess_label} was found on govinfo.gov" + (f": {why}." if why else "; "
                                 + ("its U.S. Serial Set, which holds the Senate Journals, begins with the 15th Congress (1817)." if early
                                    else "its Senate Journals end with the 79th Congress (1946).")))
    base = dict(type="cite", id=key, k="jrn", h=f"Senate Journal, {dates_text(dates)}", d=iso, copy=copy)
    if key in DAILY and DAILY[key].get("jrn") and DAILY[key]["pieces"]:
        dd, jk = DAILY[key], REFJOB_D[key]
        cut, pcs = CUT[jk], DAILY[key]["pieces"]
        pc = pcs[0]
        printed = [p["printed"] for p in cut["pages"]]
        js = FX.get("jrn_search", {}).get(key, {})
        jp = JOBS[jk]["pages"]
        grs = {}            # the Record's day files the pages come from (several when the Journal citation names several days)
        for p in jp: grs.setdefault(p["gid"], dict(title=p["title"], date=p["date"], volume=p["volume"], gfirst=p["gfirst"], glast=p["glast"],
                                                   part=p["part"], gid=p["gid"], pages=[]))["pages"].append(p["printed"])
        checks = [none_found] + [filed(dict(g, one=len(printed) == 1), pl=pages_label(g["pages"]) if len(grs) > 1 else None) for g in grs.values()]
        for x in pcs:
            ctx = ((js.get("columns") == 2 and column_quote(cut["file"], printed.index(x["match_page"]), x["phrase"]))
                   or orig_context(x["pdf"], x["gfirst"], x["match_page"], x["phrase"]) or x["context"][40:170].strip())
            day = f"for {dlong(x['gdate'])}" if len(grs) > 1 else "for the day"
            checks.append(dict(ok=True, t=f"Found by searching the Senate's proceedings {day} for the footnote's subject; p. {x['match_page']} reads: “…{ctx}…”"))
        pcx, kw = page_checks(cut, cut["file"], jp)
        checks += pcx
        links = ([dict(t="Whole day on govinfo.gov", href=f"https://www.govinfo.gov/app/details/{pc['part']}/{pc['gid']}")] if len(grs) == 1 else
                 [dict(t=f"{dlong(g['date'])}, on govinfo.gov", href=f"https://www.govinfo.gov/app/details/{g['part']}/{g['gid']}") for g in grs.values()])
        return dict(base, file=cut["file"],
                    sub=f"Cited: Journal of the Senate, {sess_label}, {jlabel} (not on govinfo.gov) · Shown: Congressional Record, vol. {pc['volume']}, {pages_label(printed)}",
                    cap=[f"Record page {p}" for p in printed], notes=notes + [gone] + ([dict(w=False, t=js["note"])] if js.get("note") else []), checks=checks,
                    links=links,
                    save=f"Cong-Rec-{pc['gdate']}-p{pages_label(printed, False).replace('–', '-').replace(', ', '_')}.pdf",
                    ix=dict(g="jrn", sort=f"{iso}|{jpages[0][0]:06d}", date=dates_text(dates), c=f"{ordinal(cong)} Cong., {sess_short}, {jlabel} (shown: the Record, {pages_label(printed)})"))
    if twin and cites.get(twin[0], {}).get("file"):
        t = cites[twin[0]]
        tsub = t["sub"].split(" · ")[0]
        shown = tsub[len("Cited: "):] if tsub.startswith("Cited: ") else tsub
        if t["k"] == "daily": shown = "Congressional Record, " + t["sub"].split(" · ")[1][len("Shown: "):]
        return dict(base, file=t["file"],
                    sub=f"Cited: Journal of the Senate, {sess_label}, {jlabel} (not on govinfo.gov) · Shown: {shown}",
                    cap=t["cap"], notes=notes + [gone]
                    # a doubt about the Record pages shown (not a misprinted session, which is the Record cite's own) goes with them
                    + [n for n in t["notes"] if n["w"] and not n["t"].startswith("Riddick's prints the session")]
                    + [dict(w=False, t=f"This footnote also cites the Record for the same day ({twin[1]}" + (", in the daily edition); these are the same proceedings." if t["k"] == "daily" else "); these are those pages."))]
                    + [n for n in t["notes"] if not n["w"] and "daily edition" in n["t"]]
                    + ([dict(w=False, t=EXTRA_NOTES[key])] if key in EXTRA_NOTES else []),      # Appeals 2.13: the twin's pages are from another day
                    checks=[none_found, dict(ok=True, t=f"The same footnote cites the Record for {dates_text(dates)}, {twin[1]}.")] + t["checks"],
                    links=t["links"], save=t["save"],
                    ix=dict(g="jrn", sort=f"{iso}|{jpages[0][0]:06d}", date=dates_text(dates), c=f"{ordinal(cong)} Cong., {sess_short}, {jlabel} (shown: the Record, {t['ix']['c'][0].lower() + t['ix']['c'][1:]})"))
    return dict(base, file=None, sub=f"Journal of the Senate, {sess_label}, {jlabel} (not on govinfo.gov)", cap=[],
                notes=notes + [dict(w=True, t=f"The Senate Journal for {years[0]} is not on govinfo.gov: "
                                              + (f"{why}." if why else "its scans of the Senate Journal (in the U.S. Serial Set) " + ("begin with the 15th Congress (1817)." if early else "stop with 1946."))
                                              + " So this page cannot be shown here."
                                              + (" The Library of Congress has the early Senate Journals online, in “A Century of Lawmaking for a New Nation.”" if early else ""))],
                checks=[none_found], links=[], save=None,
                ix=dict(g="jrn", sort=f"{iso}|{jpages[0][0]:06d}", date=dates_text(dates), c=f"{ordinal(cong)} Cong., {sess_short}, {jlabel} (not on govinfo.gov)"))


# ---- Riddick's cross-references to other chapters ----
# The owner (2026-12-15): "You don't need pdfs of Riddicks. When this project is done, we can link to other parts of the
# site itself instead of linking to pictures of Riddicks." So a reference to another chapter (a "See ..." line or a
# footnote) is plain text: no rid/ PDF, no button, no citation. rid_cite() is kept for RID_PDFS = True only.
RID_PDFS = False


def chapter_of(page):
    ks = [k for k, (a, b) in sorted(CHP.items()) if a <= page <= b]
    return ks[-1] if ks else None


def rid_cite(title, pages):
    key = "_".join(map(str, pages))
    f = XR["files"][key]
    cid = "rid-" + f["file"].split("/")[-1][:-4]
    if cid in cites: return cid
    chs = []
    for p in pages:
        k = chapter_of(p)
        if k not in chs: chs.append(k)
    chname = " / ".join(f"“{GRAN[k]}”" for k in chs)
    bad = [c["page"] for c in f["checks"] if not c["number_ok"]]
    checks = [dict(ok=True, t=f"Cut from the chapter{'s' if len(chs) > 1 else ''} {chname} of Riddick's on govinfo.gov.")]
    for c in f["checks"]:
        if c.get("serialset"):
            checks.append(dict(ok=True, t=f"P. {c['page']} is cut from the Serial Set copy of the same book on govinfo.gov (Serial No. 13963), "
                                           + (f"because {c['why']}." if c.get("why") else
                                              f"because govinfo's scan of the chapter repeats p. 141 where p. {c['page']} belongs.")))
    if not bad: checks.append(dict(ok=True, t=("Page number" if len(pages) == 1 else "Page numbers") + " confirmed on the scan."))
    else:
        eye = set(FX.get("config", {}).get("rid_eye_checked", []))
        for b in bad:
            k0 = chapter_of(b)
            if CHP[k0][0] == b:
                shared = [k for k, (a, z) in CHP.items() if a <= b <= z and k != k0]
                also = f" (it shares the page with the end of “{GRAN[shared[0]]}”)" if shared else ""
                checks.append(dict(ok=True, t=f"P. {b}: the scan's text misses the page number; it is the first page of the chapter “{GRAN[k0]}”, which begins on p. {b}{also}."))
            elif b in eye:
                checks.append(dict(ok=True, t=f"P. {b}: the scan's text misses the page number; number checked by eye on the scan."))
            else:
                print(f"  WARNING Riddick p. {b}: page number not seen in the scan's text; look at the page and list it in config.rid_eye_checked")
                checks.append(dict(ok=False, t=f"P. {b}: the page number could not be confirmed."))
        if len(bad) < len(pages): checks.append(dict(ok=True, t="The other page numbers are confirmed on the scan."))
    shown = smart(chr(34) + title.strip() + chr(34)) if title else None
    add_cite(dict(type="cite", id=cid, k="rid", h=f"Riddick's: {shown}" if shown else f"Riddick's {pages_label(pages)}", d="", file=f["file"],
                  sub=f"Riddick's Senate Procedure, {pages_label(pages)} · chapter{'s' if len(chs) > 1 else ''} {chname}",
                  cap=[f"Riddick's page {p}" for p in pages], notes=[], checks=checks,
                  links=[dict(t="Chapter on govinfo.gov", href=f"https://www.govinfo.gov/app/details/GPO-RIDDICK-1992/GPO-RIDDICK-1992-{chs[-1]}")],
                  copy=f"Floyd M. Riddick & Alan S. Frumin, Riddick's Senate Procedure {', '.join(span_txt(a, b) for a, b in runs(pages))} (1992)",
                  save=f"Riddick-p{pages_label(pages, False).replace('–', '-').replace(', ', '_')}.pdf",
                  ix=dict(g="rid", sort=f"{pages[0]:05d}", date="", c=f"{pages_label(pages)}, {shown}" if shown else f"{pages_label(pages)}, chapter {chname}")))
    return cid


# =========================== the text ===========================
def norm_title(s):
    return re.sub(r"[^a-z0-9 ]+", " ", s.lower().replace("—", " ").replace("-", " ")).split()


def slug(s, used):
    b = re.sub(r"[^a-z0-9]+", "-", s.lower().replace("’", "").replace("'", "")).strip("-")
    if len(b) > 64: b = b[:64].rsplit("-", 1)[0]
    if b in ("settings", "sidebar", "customize", "upgrade", "downloads", "index", "top", "contents") or b.startswith("comment-"): b = "s-" + b
    out, i = b, 2
    while out in used: out = f"{b}-{i}"; i += 1
    used.add(out)
    return out


def items_of(toks):
    """Tokens -> items ('w', word) / ('pb', n) / ('mark', n), joining line-break hyphens (also across a page break)."""
    out = []
    for t in toks:
        if t.get("pb"): out.append(("pb", t["pb"])); continue
        if "mark" in t: out.append(("mark", t["mark"])); continue
        w = t["t"]
        if not w: continue
        w = WORD_MAP.get(w, w)
        if w == ".":
            k = len(out) - 1
            while k >= 0 and out[k][0] != "w": k -= 1
            if k >= 0 and out[k][1].endswith("."): continue      # stray period after a footnote number
        # previous word item, skipping page breaks
        j = len(out) - 1
        while j >= 0 and out[j][0] == "pb": j -= 1
        if j >= 0 and out[j][0] == "w" and out[j][1].endswith("-") and not out[j][1].endswith("--") and len(out[j][1]) > 1 and re.match(r"[a-z]", w):
            out[j] = ("w", join_word(out[j][1], w))
            continue
        if t.get("glued") and out and out[-1][0] == "w": out[-1] = ("w", out[-1][1] + w); continue
        out.append(("w", w))
    return [(k, WORD_MAP.get(v, v) if k == "w" else v) for k, v in out]


def plain_with_pb(items):
    """items (no marks) -> string with \x00n\x00 page placeholders"""
    return smart(" ".join(v if k == "w" else f"\x00{v}\x00" for k, v in items))


def pb_span(p):
    extra = CFG.get("pb_titles", {}).get(str(p))           # e.g. where a page comes from another scan
    return f'<span class="pb" title="Page {p} of Riddick\'s begins here{". " + esc(extra) if extra else ""}">{p}</span>'


def html_text(s):
    """escape a plain string with page placeholders"""
    out = esc(s).replace(" \x02", "<br>").replace("\x02", "<br>")
    return re.sub(r"\x00(\d+)\x00", lambda m: pb_span(m.group(1)), out)


sections = []        # dict(id, title, page, lvl, full)
used_ids = set()
blocks_html = []
fn_sec, fn_clause = {}, {}
mentions = []        # contexts for in-text rule / statute mentions
see_ctx = []
clause_i = 0
page = FIRST
cur_sec = None


def law_targets(bi, r):
    t = CFG.get("law_targets", {}).get(str(bi))
    # Nominations (2026-12-17): a dict {rule numeral: [targets]} maps each rule mention of the block on its own, so an
    # old number ("Rule XXXVI (now Rule XXIX)") can stay plain text ([]) while the current one is linked; unlisted rules as usual
    if isinstance(t, dict) and r.get("kind") == "rule":
        t = t.get(r["rule"])
        if t is not None: return [need_law(i) for i in t]
        return [need_law(law.ref_id(r))]
    if t is not None: return t          # [] (Committees, 2026-12-16): a general mention ("except as provided in the Congressional Budget Act") stays plain text
    if r["kind"] == "cfg": return [need_law(i) for i in r["ids"]]
    if r["kind"] == "statute": raise ValueError(f"Budget Act mention in block {bi}: map it in config.law_targets")
    return [need_law(law.ref_id(r))]


def law_parts(label, targets):
    for t in targets: need_law(t)
    if len(targets) == 1: return [dict(t=label, c=targets[0])]
    if targets == ["cba-310", "cba-305"]:
        return [dict(t=label + ", § 310", c=targets[0]), dict(t=" (reconciliation bills), which applies the debate rules of "), dict(t="§ 305", c=targets[1])]
    out = [dict(t=label + " "), dict(t="(see ")]
    for i, t in enumerate(targets):
        if i: out.append(dict(t="; "))
        out.append(dict(t=cites[t]["h"], c=t))
    out.append(dict(t=")"))
    return out


# config text_links [[regex, [source ids]], ...]: a phrase in the text or a heading that names a source cites.py does not
# read, e.g. Committee on Aging's heading "Senate Resolution 4, 95th Congress" -> ["sman-79.16"] (the Senate Manual's copy)
TEXT_LINKS = [(re.compile(rx), ids) for rx, ids in CFG.get("text_links", [])]


def text_refs_cfg(s):
    found = list(text_refs(s, "p"))
    for rx, ids in TEXT_LINKS:
        for m in rx.finditer(s): found.append((m.start(), m.end(), dict(kind="cfg", ids=ids)))
    found.sort(key=lambda x: (x[0], x[0] - x[1]))     # at the same place the longer match wins (Pay Increases: "2 U.S.C. 358 and 359")
    keep, last = [], -1
    for f in found:
        if f[0] >= last: keep.append(f); last = f[1]
    return keep


def render_segment(bi, s):
    """A clause's plain text -> pieces; in-text rule/statute mentions become buttons that split the clause span."""
    refs = text_refs_cfg(s.replace("\x00", " "))
    pieces, pos = [], 0
    for a, e, r in refs:
        if a > pos: pieces.append(("t", s[pos:a]))
        tg = law_targets(bi, r)
        if not tg:
            pieces.append(("t", s[a:e])); pos = e; continue
        mid = f"t{len(mentions) + 1}"
        mentions.append(dict(type="ctx", id=mid, label="Mentioned in Riddick's text", parts=[]))
        pieces.append(("law", s[a:e], mid, tg))
        pos = e
    if pos < len(s): pieces.append(("t", s[pos:]))
    return pieces


def law_button(label, mid, targets, quote):
    mctx = mentions[int(mid[1:]) - 1]
    mctx["parts"] = law_parts(label, targets)
    mctx["quote"] = re.sub(r"\x00\d+\x00 ?", "", quote).replace("\x02", "").strip()
    return f'<span class="law" role="button" tabindex="0" data-x="{mid}">{esc(label)}</span>'


def emit_para(bi, b, cls):
    global clause_i, page
    items = items_of(b["toks"])
    out, cur = [], []
    for it in items:
        if it[0] == "pb": page = it[1]
        if it[0] == "mark":
            n = it[1]
            fn_sec[n] = cur_sec["id"] if cur_sec else "top"
            fn_clause[n] = clause_i
            out.append(("clause", cur, n)); cur = []
        else:
            cur.append(it)
    if cur: out.append(("tail", cur, None))
    parts = []
    for kind, its, n in out:
        s = plain_with_pb(its)
        segs = render_segment(bi, s)
        h = []
        if kind == "clause":
            attrs = f'class="cl" role="button" tabindex="0" aria-pressed="false" data-fn="{n}" data-i="{clause_i}"'
            for k, seg in enumerate(segs):
                last = k == len(segs) - 1
                if seg[0] == "t":
                    h.append(f'<span {attrs}>{html_text(seg[1])}{f"<sup>{n}</sup>" if last else ""}</span>')
                else:
                    h.append(law_button(seg[1], seg[2], seg[3], s))
                    if last: h.append(f'<span {attrs}><sup>{n}</sup></span>')
            clause_i += 1
        else:
            for seg in segs:
                h.append(html_text(seg[1]) if seg[0] == "t" else law_button(seg[1], seg[2], seg[3], s))
        parts.append("".join(h))
    h = f'<p class="{cls}">' + " ".join(parts) + "</p>"
    m = re.match(r'(<p class=")([^"]+)(">(?:<span [^>]*>)?)<br>', h)
    if m: h = m.group(1) + m.group(2) + " item" + m.group(3) + h[m.end():]
    return h


def head_text(b):
    items = items_of(b["toks"])
    pbs = [v for k, v in items if k == "pb"]
    words = " ".join(v for k, v in items if k == "w")
    words = re.sub(r"(?<=[a-z])(?<!\bCo)-(?=[A-Z])(?!(?:Thirds|Fifths|Fourths|Halves)\b)", "—", words).strip()  # "Two-Thirds" keeps its hyphen (Pairs)
    words = words.strip("[]").rstrip(":").strip()
    return smart(title_case(words)), pbs


def head_html(bi, title):
    """A heading's text; a rule or statute it names becomes a button, as in the text."""
    h, pos = [], 0
    for a, e, r in text_refs_cfg(title):
        h.append(esc(title[pos:a]))
        mid = f"t{len(mentions) + 1}"
        mentions.append(dict(type="ctx", id=mid, label="Named in a heading of Riddick's", parts=[]))
        h.append(law_button(title[a:e], mid, law_targets(bi, r), title))
        pos = e
    h.append(esc(title[pos:]))
    return "".join(h)


SEE_BY_BLOCK = collections.defaultdict(list)
for x in XR["xrefs"]: SEE_BY_BLOCK[x["block"]].append(x)
pending_internal = []   # (title, pages, index of the section it is in) resolved after all sections are known

forms_done = False
first_pb = None
TEXT_PAGES = {t["pb"] for b in doc["doc"] for t in b["toks"] if t.get("pb")}
FIGS = []
cur_major = cur_topic = None
BLOCKS = doc["doc"]
for bi, b in enumerate(BLOCKS):
    typ, style = b["type"], b.get("style")
    if typ == "title":
        _, pbs = head_text(b)
        if pbs: page = pbs[-1]
        # a chapter with no opening text (Business: its title is followed straight by a topic) lists no "Introduction"
        empty_intro = bi + 1 < len(BLOCKS) and BLOCKS[bi + 1]["type"] == "head"
        sec_intro = dict(id="introduction", title="Introduction", page=page, lvl="intro", full="Introduction"); used_ids.add("introduction")
        if not empty_intro: sections.append(sec_intro)
        cur_sec = sec_intro
        # with no opening text the title's wrapper is no topic (class "sec"), so the first topic counts from the top of the page
        blocks_html.append('<section class="sec" id="introduction" aria-label="Introduction">' if not empty_intro else '<section class="notopic" id="introduction">')
        first_pb = page
        continue
    if typ == "head":
        title, pbs = head_text(b)
        title = CFG.get("title_override", {}).get(str(bi), title)
        if pbs: page = pbs[-1]
        lvl = b.get("lvl") or "topic"
        if lvl == "major":
            cur_major, cur_topic, full = title, None, title
            if CFG.get("toc") != "heads": cur_major = None    # an A-Z chapter's major headings (e.g. its rules) head no topics
        elif lvl == "subhead":
            full = f"{cur_topic or cur_major} — {title}" if (cur_topic or cur_major) else title
        else:
            cur_topic = title
            full = f"{cur_major} — {title}" if cur_major else title
        sid = slug(title, used_ids)
        sections.append(dict(id=sid, title=title, page=page, lvl=lvl, full=full))
        cur_sec = sections[-1]
        nxt = BLOCKS[bi + 1] if bi + 1 < len(BLOCKS) else None
        scls = "sec" + (" gh" if nxt and nxt["type"] == "head" else "") + (" lv3" if lvl == "subhead" else "")
        hcls = {"major": ' class="major"', "subhead": ' class="sh"'}.get(lvl, "")
        # a footnote number printed on the heading itself ("Rule XXXIV 1", Committee on Ethics): a clickable number after it
        hmarks = ""
        for n in [t["mark"] for t in b["toks"] if "mark" in t]:
            fn_sec[n] = sid; fn_clause[n] = clause_i
            hmarks += f'<span class="cl" role="button" tabindex="0" aria-pressed="false" data-fn="{n}" data-i="{clause_i}"><sup>{n}</sup></span>'
            clause_i += 1
        blocks_html.append(f'</section>\n<section class="{scls}" id="{sid}">\n<h2{hcls}>{"".join(map(pb_span, pbs))}{head_html(bi, title)}{hmarks}</h2>')
        continue
    if typ == "p" and style == "form" and FX.get("forms"):      # a chapter whose forms were typed in by hand (fixes "forms")
        if not forms_done:
            forms_done = True
            h = []
            for f in FX["forms"]:
                if f.get("rule"): h.append('<hr class="formrule">'); continue
                t = smart(f["text"])
                for m in re.finditer(r"\{(\d+)\}", t): page = int(m.group(1))
                t = esc(t)
                t = re.sub(r"\{(\d+)\}", lambda m: pb_span(m.group(1)), t)
                t = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", t)
                h.append(f'<p class="form">{t}</p>')
            blocks_html.append("\n".join(h))
        continue
    if typ == "figure":           # a chart, cut from the scan by fig.py
        f = b["fig"]
        from PIL import Image
        w, h = Image.open(os.path.join(SITE, f["src"])).size
        own = b["page"] not in TEXT_PAGES          # a page that is all chart gets its page box here
        if own: page = b["page"]
        blocks_html.append(f'<figure class="chart{" wide" if f.get("wide") else ""}" id="{esc(f["id"])}"><img src="{esc(f["src"])}" width="{w}" height="{h}" loading="lazy" alt="{esc(f["alt"])}">'
                           f'<figcaption>{pb_span(b["page"]) if own else ""}{esc(f["caption"])} <span class="fp">(p. {b["page"]})</span></figcaption></figure>')
        FIGS.append(f["src"])
        continue
    if typ == "see":
        xs = SEE_BY_BLOCK.get(bi, [])
        if not xs:
            # a pointer with no page numbers ("See under various subjects as Commit, Postpone, ..."): plain text, no links
            its = [it for it in items_of(b["toks"]) if it[0] in ("w", "pb")]
            for it in its:
                if it[0] == "pb": page = it[1]
            s = plain_with_pb(its)
            # Contributions for Senatorial Candidates (2026-12-17): "See also Title I of Ethics in Government Act of 1978
            # (Pub. L. 95-521)." points to a statute, not a chapter: link it like a statute in the text, keep the see style
            if text_refs_cfg(re.sub(r"\x00\d+\x00", " ", s)):
                blocks_html.append(emit_para(bi, b, "see"))
                continue
            if re.search(r"\d", re.sub(r"\x00\d+\x00", "", s)): raise ValueError(f"see block {bi} without refs")
            blocks_html.append(f'<p class="see">{html_text(s)}</p>')
            continue
        s = xs[0]["text"]
        cid_ctx = f"x{len(see_ctx) + 1}"
        ctx = dict(type="ctx", id=cid_ctx, label="Riddick's cross-reference", parts=[])
        h, pos = [], 0
        for x in xs:
            a, e = x["span"]
            if a > pos:
                h.append(esc(smart(s[pos:a]))); ctx["parts"].append(dict(t=smart(s[pos:a])))
            label = smart(s[a:e])
            if x["internal"]:
                ph = f"\x01{len(pending_internal)}\x01"
                pending_internal.append((x["title"], x["pages_list"], len(sections) - 1))
                h.append(f'<a class="xref" href="#{ph}" data-back="1">{esc(label)}</a>')
                ctx["parts"].append(dict(t=label, sec=ph))
            elif RID_PDFS:
                cid = rid_cite(x["title"], x["pages_list"])
                h.append(f'<span class="xref ext" role="button" tabindex="0" data-x="{cid_ctx}" data-c="{cid}">{esc(label)}</span>')
                ctx["parts"].append(dict(t=label, c=cid))
            else:                   # another chapter: plain text (RID_PDFS above)
                h.append(esc(label)); ctx["parts"].append(dict(t=label))
            pos = e
        if pos < len(s):
            h.append(esc(smart(s[pos:]))); ctx["parts"].append(dict(t=smart(s[pos:])))
        if any("c" in p for p in ctx["parts"]): see_ctx.append(ctx)
        blocks_html.append(f'<p class="see">{"".join(h)}</p>')
        continue
    if typ in ("p", "label"):
        if typ == "label": cls = "lab" + ("" if b.get("centred") else " date")
        elif style == "form": cls = "form" + (" ctr" if b.get("centred") else "")
        else: cls = ("intro" if style == "intro" else "body") + (" item" if b.get("item") else "")   # lettered items hang
        ph = emit_para(bi, b, cls)
        if first_pb:
            ph = ph.replace(">", f">{pb_span(first_pb)}", 1); first_pb = None
        blocks_html.append(ph)
        continue
    raise ValueError(f"block {bi}: {typ}/{style}")
blocks_html.append("</section>")


# resolve internal cross-references to section ids
def find_section(title, pages, after=None):
    nt = norm_title(title) if title else []
    same = [i for i, s in enumerate(sections) if norm_title(s["title"]) == nt] if title else []
    if same and pages and not any(sections[i]["page"] <= pages[0] for i in same):
        same = []          # (Amendments) the same title only after the cited pages, e.g. "Strike Out," pp. 78-82: go by the page
    if same:
        if pages:
            before = [i for i in same if sections[i]["page"] <= pages[0]]
            return sections[(before or same)[-1 if before else 0]]["id"], "title"
        if after is not None:
            later = [i for i in same if i > after]
            if later: return sections[later[0]]["id"], "title"
        return sections[same[0]]["id"], "title"
    if not pages: raise ValueError(f"cross-reference {title!r} has no page and names no topic of this chapter")
    cands = [s for s in sections if s["page"] <= pages[0]]
    best = cands[-1] if cands else sections[0]
    same = [s for s in sections if s["page"] == pages[0]] or [best]
    best = max(same, key=lambda s: len(set(norm_title(s["title"])) & set(nt)))
    return best["id"], "page"


resolved = []
for i, (title, pages, at) in enumerate(pending_internal):
    sid, how = find_section(title, pages, at)
    resolved.append(sid)
    if how != "title": print("  internal xref by page:", title, pages, "->", sid)
text_html = "\n".join(blocks_html)
text_html = re.sub(r"\x01(\d+)\x01", lambda m: resolved[int(m.group(1))], text_html)
for ctx in see_ctx:
    for p in ctx["parts"]:
        if "sec" in p: p["sec"] = resolved[int(p["sec"].strip("\x01"))]

# =========================== footnotes ===========================
fns = []
fn_cites = {}            # n -> list of cite ids (for Ibid.)
fnref_parts = []         # (footnote, part) for "See footnote 55 above"
LAWKINDS = ("rule", "const", "usc", "stat", "pl", "doc", "sman", "lawid")
for f in doc["fns"]:
    n = f["n"]
    pieces, refs = footnote_refs(n, f["text"], f.get("days", ()))
    # Record citations first, so that a Journal citation with no scan can show the same day's Record pages
    for k, r in enumerate(refs):
        if r and r["kind"] == "record":
            key = f"{n}.{k}"
            daily = (any(p["pfx"] for p in r["pages"]) or CFIX.get(key, {}).get("daily")) and key in REFJOB_D
            add_cite(daily_cite(key, r, f) if daily else record_cite(key, r, f))
    parts, ids = [], []
    for pc in pieces:
        if isinstance(pc, str): parts.append(dict(t=smart(pc))); continue
        k = pc["ref"]; r = refs[k]; key = f"{n}.{k}"
        label = smart(r["label"])
        if r["kind"] == "record":
            parts.append(dict(t=label, c=key)); ids.append(key)
        elif r["kind"] == "journal":
            twin = next(((f"{n}.{j}", ref_pages(q)) for j, q in enumerate(refs)
                         if q and q["kind"] == "record" and [tuple(d) for d in q["dates"]] == [tuple(d) for d in r["dates"]]), None)
            add_cite(journal_cite(key, r, f, twin)); parts.append(dict(t=label, c=key)); ids.append(key)
        elif r["kind"] in LAWKINDS:
            lfx = CFIX.get(key, {})
            if lfx.get("law"):              # a misnumbered rule (Attendance of Senators fn 11, 24: "Rule V" for Rule VI): link the right one, with an orange note
                cid = need_law(lfx["law"])
                # Congressional Budget (2026-12-16): a "Pub. L. ..., sec. N" sent to its section needs no note when nothing is misprinted
                if lfx.get("note") and not any(x.get("t") == lfx["note"] for x in cites[cid]["notes"]): cites[cid]["notes"].insert(0, dict(w=True, t=lfx["note"]))
            else:
                cid = need_law(law.ref_id(r))
            parts.append(dict(t=label, c=cid)); ids.append(cid)
        elif r["kind"] == "riddick":
            pages = [p for pr in r["pages"] for p in range(pr["first"], pr["last"] + 1)]
            if all(FIRST <= p <= LAST for p in pages):
                sid, how = find_section(r["title"], pages)
                print("  footnote", n, "internal xref ->", sid, f"({how})")
                parts.append(dict(t=label, sec=sid))
            elif RID_PDFS:
                cid = rid_cite(r["title"], pages)
                parts.append(dict(t=label, c=cid)); ids.append(cid)
            elif CFIX.get(key, {}).get("note"):
                # Day (2026-12-17), fn 12: 'see also under "Reports," p. 520-31' names pages that are not that chapter's
                # (Reports is pp. 1176-1201). The reference stays unlinked, but an orange note needs somewhere to stand:
                # a citation with no PDF that only says what is wrong
                cid = "xref-" + key
                if cid not in cites:
                    add_cite(dict(type="cite", id=cid, k="doc", h="Riddick's cross-reference to another chapter", d="", file=None,
                                  sub=label, cap=[], notes=[dict(w=True, t=CFIX[key]["note"])],
                                  checks=[dict(ok=True, t="A reference to another chapter of Riddick's. References to other chapters are plain text until the whole book is done, so no page is shown.")],
                                  links=[], copy=label, save=None,
                                  ix=dict(g="doc", sort="9999", date="", c=f"Riddick's cross-reference: {label}")))
                parts.append(dict(t=label, c=cid)); ids.append(cid)
            else:                   # another chapter: plain text (RID_PDFS above)
                parts.append(dict(t=label))
        elif r["kind"] == "ibid":
            m = n - 1
            while m > 0 and not fn_cites.get(m): m -= 1
            parts.append(dict(t=label, ibid=m, cs=fn_cites[m]))
            ids += [c for c in fn_cites[m] if c not in ids]
        elif r["kind"] == "fnref":          # "See footnote 55 above": that footnote's sources (filled in below if it comes later)
            parts.append(dict(t=label, fns=list(range(r["first"], r["last"] + 1)), cs=[]))
            fnref_parts.append((n, parts[-1]))
            if r["last"] < n:
                parts[-1]["cs"] = [c for m in parts[-1]["fns"] for c in fn_cites.get(m, [])]
                ids += [c for c in parts[-1]["cs"] if c not in ids]
        else:
            raise ValueError(r["kind"])
    fn_cites[n] = ids
    fns.append(dict(type="fn", n=n, page=f["page"], sec=fn_sec.get(n), parts=parts))
for n, p in fnref_parts:               # pointers to later footnotes ("see also footnotes 138-142, infra")
    if not p["cs"]:
        p["cs"] = list(dict.fromkeys(c for m in p["fns"] for c in fn_cites.get(m, [])))
    if not p["cs"]: raise ValueError(f"footnote {n}: {p['t']!r} points to footnotes with no citations")

missing_marks = [f["n"] for f in doc["fns"] if f["n"] not in fn_sec]
if missing_marks: print("footnotes with no marker in the text:", missing_marks)

# which footnotes / mentions cite each source
by = collections.defaultdict(list)
for f in fns:
    for p in f["parts"]:
        for c in ([p["c"]] if "c" in p else []) + (p.get("cs") or []):
            if f["n"] not in by[c]: by[c].append(f["n"])
for ctx in mentions + see_ctx:
    for p in ctx["parts"]:
        if "c" in p and ctx["id"] not in by[p["c"]]: by[p["c"]].append(ctx["id"])
for c in cites.values(): c["by"] = by.get(c["id"], [])
see_sec = {}

# section of each mention/see context (for the index): find from the html order
cur = None
for m in re.finditer(r'<section class="[^"]*" id="([^"]+)"|data-x="([tx]\d+)"', text_html):
    if m.group(1): cur = m.group(1)
    else: see_sec.setdefault(m.group(2), cur)
for ctx in mentions + see_ctx: ctx["sec"] = see_sec.get(ctx["id"])

# ---- a chapter too big for one artifact, built as two halves (Appropriations): build_chapter.py <prefix> <site> <1|2> ----
# config "halves": {"split": id of the section that starts part 2, "parts": [{"url", "first", "last"}, {...}]}.
# Each half is a whole chapter page of its own: its sections, the footnotes whose markers are in them, and the
# citations those use. A cross-reference into the other half opens the other part's page at that topic.
HALF = int(sys.argv[3]) if len(sys.argv) > 3 else None
if HALF:
    HV = CFG["halves"]
    OTHER = HV["parts"][2 - HALF]
    other_link = lambda sid, label: f'<a class="xref" href="{esc(OTHER["url"])}#{sid}" target="_blank" rel="noopener">{label}</a>'
    split = next(i for i, s in enumerate(sections) if s["id"] == HV["split"])
    # part 2 may start partway through one of the book's main headings: name that heading in part 2's opening note
    under = next((s for s in reversed(sections[:split + 1]) if s["lvl"] == "major"), None)
    under_txt = (f' The topics at the start of this part come under the heading “{esc(under["title"])},” which starts in part 1 at '
                 f'{other_link(under["id"], "page " + str(under["page"]))}.' if under and under["id"] != HV["split"] else "")
    all_ids = {s["id"] for s in sections}
    sections = sections[:split] if HALF == 1 else sections[split:]
    mine = {s["id"] for s in sections}
    m = re.search(r'</section>\n<section class="[^"]*" id="%s">' % re.escape(HV["split"]), text_html)
    if HALF == 1:
        text_html = text_html[:m.start()]
        text_html += (f'<p class="see cont">The chapter continues in part 2 (pages {OTHER["first"]}–{OTHER["last"]}), which starts with '
                      f'{other_link(HV["split"], esc(HV["split_title"]))}.</p>\n</section>')
    else:
        rest = text_html[m.start() + len("</section>\n"):]
        k = rest.index(">") + 1
        text_html = (rest[:k] + f'\n<p class="see cont">This is part 2 of the chapter (pages {HV["parts"][1]["first"]}–{HV["parts"][1]["last"]}). '
                     f'Part 1 (pages {OTHER["first"]}–{OTHER["last"]}) has the {other_link("introduction", "Introduction")} and the topics before this one.{under_txt}</p>' + rest[k:])
    # cross-references into the other half
    def _fix(mm):
        sid = mm.group(1)
        if sid in mine or sid not in all_ids: return mm.group(0)
        return f'<a class="xref" href="{esc(OTHER["url"])}#{sid}" target="_blank" rel="noopener">'
    text_html = re.sub(r'<a class="xref" href="#([^"]+)" data-back="1">', _fix, text_html)
    fns = [f for f in fns if f["sec"] in mine]
    fn_ns = {f["n"] for f in fns}
    mentions = [c for c in mentions if c["sec"] in mine]
    see_ctx = [c for c in see_ctx if c["sec"] in mine]
    used = set()
    for rec in fns + mentions + see_ctx:
        for pt in rec["parts"]:
            if "c" in pt: used.add(pt["c"])
            used.update(pt.get("cs") or [])
            if "sec" in pt and pt["sec"] not in mine and pt["sec"] in all_ids:
                pt["url"] = f'{OTHER["url"]}#{pt.pop("sec")}'
    ctx_ids = {c["id"] for c in mentions + see_ctx}
    cite_order = [i for i in cite_order if i in used]
    cites = {i: cites[i] for i in cite_order}
    for c in cites.values(): c["by"] = [b for b in c["by"] if b in fn_ns or b in ctx_ids]
    FIRST, LAST = HV["parts"][HALF - 1]["first"], HV["parts"][HALF - 1]["last"]
    SITE = os.path.join(SITE, f"h{HALF}")
    os.makedirs(SITE, exist_ok=True)
    for d in ("rec", "jrn", "law", "lib", "fig", "rtp"):
        if os.path.isdir(os.path.join(SITE, "..", d)) and not os.path.exists(os.path.join(SITE, d)):
            os.symlink(os.path.join("..", d), os.path.join(SITE, d))
    print(f"half {HALF}: {len(sections)} sections, {len(fns)} footnotes, {len(cites)} cite records")

# ---- stats ----
kinds = collections.Counter(c["k"] for c in cites.values())
n_refs = sum(1 for f in fns for p in f["parts"] if "c" in p or "sec" in p or "ibid" in p or "fns" in p)
files = {c["file"] for c in cites.values() if c.get("file")}
# config law_notes {source id: orange note}: a rule or law Riddick's quotes with a word that differs from the source shown
# (Business p. 252 quotes Rule XVIII with "adjustment" where the rule reads "adjournment"); the text stays as printed
for _cid, _note in CFG.get("law_notes", {}).items():
    assert _cid in cites, f"law_notes: {_cid} is not cited"
    if not any(x.get("t") == _note for x in cites[_cid]["notes"]): cites[_cid]["notes"].insert(0, dict(w=True, t=_note))
# config law_infos {source id: blue note}: where on a long rule's pages the passage Riddick's cites stands
# (Contingent Fund fn 1: Rule XXV, paragraph 1(n)(1), item 8, is on the 10th of its 16 pages)
for _cid, _note in CFG.get("law_infos", {}).items():
    assert _cid in cites, f"law_infos: {_cid} is not cited"
    if not any(x.get("t") == _note for x in cites[_cid]["notes"]): cites[_cid]["notes"].append(dict(w=False, t=_note))
missing_files = [fl for fl in files if not os.path.exists(os.path.join(SITE, fl))]
assert not missing_files, missing_files
print("sections", len(sections), "clauses", clause_i, "footnotes", len(fns), "footnote citations", n_refs,
      "cite records", len(cites), dict(kinds), "files", len(files), "mentions", len(mentions), "see lines with outside refs", len(see_ctx))
print("no file:", [c["id"] for c in cites.values() if not c.get("file")])
print(f"kw-zero record cites ({KW_MAIN}):", [c["file"] for c in cites.values() if c.get("kwzero")])
print("notes:", sum(1 for c in cites.values() for x in c["notes"] if x["w"]), "warnings,", sum(1 for c in cites.values() for x in c["notes"] if not x["w"]), "infos")
print("running heads to explain (file, page, head):", ODD)
for c in cites.values(): c.pop("kwzero", None)

stats = dict(fns=len(fns), refs=n_refs, sources=len(files), sections=len(sections), figures=FIGS)
json.dump(dict(sections=sections, stats=stats), open(os.path.join(R, f"{P}_build{HALF or ''}.json"), "w"))

# ---- write data.json: one record per line ----
recs = [dict(type="sec", **s) for s in sections] + fns + mentions + see_ctx + [cites[i] for i in cite_order]
with open(os.path.join(SITE, "data.json"), "w") as fh:
    fh.write("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in recs) + "\n]\n")


# ---- table of contents ----
def toc_li(s, cls=""):
    c = f' class="{cls}"' if cls else ""
    return (f'<li{c}><a href="#{s["id"]}" data-id="{s["id"]}" data-full="{esc(s.get("full") or s["title"])}">'
            f'<span class="t">{esc(s["title"])}</span><span class="pg">{s["page"]}</span></a></li>')


LI_CLS = {"major": "mj", "subhead": "sh"}
if CFG.get("toc") == "heads":
    opening = [s for s in sections[:1] if s["lvl"] == "intro"]; groups = []
    for s in sections[len(opening):]:
        if s["lvl"] == "major": groups.append([s])
        elif groups: groups[-1].append(s)
        else: opening.append(s)
    # part 2 of a chapter in halves that starts partway through a main heading: show that heading first, linking to part 1
    cont_li = ''
    if HALF == 2 and under_txt:
        cont_li = (f'<li class="mj"><a href="{esc(OTHER["url"])}#{under["id"]}" target="_blank" rel="noopener" data-full="{esc(under["title"])}">'
                   f'<span class="t">{esc(under["title"])} (starts in part 1)</span><span class="pg">{under["page"]}</span></a></li>')
    toc = ('<div class="az hd">\n' + (f'<section class="grp{"" if cont_li else " opening"}" aria-label="{esc(under["title"]) if cont_li else "Introduction"}"><ol class="tl">' + cont_li
           + "".join(toc_li(s, LI_CLS.get(s["lvl"], "")) for s in opening) + '</ol></section>\n' if opening else '')
           + "\n".join(f'<section class="grp" aria-label="{esc(g[0]["title"])}"><ol class="tl">' + "".join(toc_li(s, LI_CLS.get(s["lvl"], "")) for s in g) + '</ol></section>' for g in groups)
           + '\n</div>')
    print("contents groups:", " | ".join(f"{g[0]['title']} ({len(g) - 1})" for g in groups), "| opening", len(opening))
else:
    pre = tuple(CFG.get("toc_opening", []))
    opening = [s for s in sections if s["id"] == "introduction" or (pre and s["title"].startswith(pre))]
    letters = collections.OrderedDict()
    last_letter = None
    in_opening = False
    for s in sections:
        if s in opening: in_opening = True; prev_open = s; continue
        # Impeachment (2026-12-17): a subhead under an opening section (the forms inside the quoted impeachment
        # rules) stays with that section at the top, indented
        if s["lvl"] == "subhead" and in_opening:
            opening.insert(opening.index(prev_open) + 1 + sum(1 for x in opening if x.get("_under") == prev_open["id"]), dict(s, _under=prev_open["id"])); continue
        in_opening = False
        if s["lvl"] == "subhead" and last_letter:           # listed under its topic, not by its own first letter
            letters[last_letter].append(s); continue
        last_letter = re.search(r"[A-Za-z]", s["title"]).group(0).upper()
        letters.setdefault(last_letter, []).append(s)
    # Executive Business (2026-12-17): one-line entries after the last topic ("EXECUTIVE DAY" after "Vote") go under
    # their own letter in A-Z order, not in a group after the last letter
    letters = collections.OrderedDict(sorted(letters.items()))
    li = lambda s: toc_li(s, "sh" if s["lvl"] == "subhead" else "")
    toc = ('<div class="az">\n<section class="grp opening" aria-label="Introduction"><ol class="tl">' + "".join(map(li, opening)) + '</ol></section>\n'
           + "\n".join(f'<section class="grp"><h3>{L}</h3><ol class="tl">' + "".join(map(li, ss)) + '</ol></section>' for L, ss in letters.items())
           + '\n</div>')
    print("contents groups:", " ".join(f"{L}{len(ss)}" for L, ss in letters.items()), "| opening", len(opening))

# ---- the page: placeholders in the template ----
GROUP_NAMES = [("rec", "Congressional Record"), ("jrn", "Senate Journal"), ("rule", "Senate rules"), ("sman", "Senate Manual"), ("const", "Constitution"),
               ("usc", "U.S. Code"), ("stat", "Statutes at Large"), ("cba", "Congressional Budget Act"), ("doc", "Reports and documents"), ("rid", "Riddick's, other chapters")]
present = {c["ix"]["g"] for c in cites.values()}
groups_js = [[g, t] for g, t in GROUP_NAMES if g in present]
what = {"rec": "Congressional Record", "jrn": "Senate Journal", "rule": "Senate rules", "sman": "the Senate Manual", "const": "the Constitution", "usc": "the U.S. Code",
        "stat": "the Statutes at Large", "cba": "the Budget Act", "doc": "congressional reports and documents", "rid": "other parts of Riddick's"}
kind_list = [what[g] for g, _ in GROUP_NAMES if g in present]
kind_list[0:2] = [" and ".join(kind_list[0:2]) + " pages"] if kind_list[:2] == ["Congressional Record", "Senate Journal"] else kind_list[0:2]
kinds_txt = ", ".join(kind_list)
def and_list(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + (", and " if len(xs) > 2 else " and ") + xs[-1]


srcs = []
sm = [x for x, g in (("Senate rules", "rule"), ("a section of the Manual", "sman"), ("the Constitution", "const")) if g in present]
if sm: srcs.append(and_list(sm) + " from the 1995 Senate Manual")
uc = [x for x, g in (("the Budget Act", "cba"), ("U.S. Code sections", "usc")) if g in present]
if uc: srcs.append(and_list(uc) + " from the 1994 U.S. Code")
if "stat" in present: srcs.append("statutes from the Statutes at Large")
if "doc" in present: srcs.append("reports from the U.S. Serial Set")
foot_law = ""
if srcs:
    s0 = and_list(srcs)
    foot_law = s0[0].upper() + s0[1:] + ": the closest editions on govinfo.gov to the 1992 book. "
foot = [
    f"<p>Text of Riddick's Senate Procedure, S. Doc. 101-28 (1992), from the scan on <a href=\"https://www.govinfo.gov/app/details/GPO-RIDDICK-1992\" rel=\"noopener\">govinfo.gov</a>, with scanning errors corrected.{" " + CFG["text_note"] if CFG.get("text_note") else ""} Boxed numbers mark where each of the book's pages begins; small raised numbers are its footnote numbers.</p>",
    "<p>Congressional Record and Senate Journal pages are cut from the U.S. Government Publishing Office's scans on govinfo.gov (Congressional Record, permanent edition; U.S. Serial Set). The cut-out PDFs are plain copies; the signed originals are behind each “on govinfo.gov” link."
    + (" Citations to the daily edition of the Record, which is not online for those years, open the same proceedings in the permanent edition, found by matching the passage's words." if kinds.get("daily") else "")
    + (" The Senate Journals on govinfo.gov stop with 1946; for a later Journal citation the link shows the Record's pages for the same day, and says so." if any(c["k"] == "jrn" and c.get("file") and c["file"].startswith("rec/") and c["d"] >= "1947" for c in cites.values()) else "")
    + (" Where an earlier Senate Journal is missing from govinfo.gov, the link shows the Record's pages for the same days, and says why." if any(c["k"] == "jrn" and c.get("file") and c["file"].startswith("rec/") and c["d"] < "1947" for c in cites.values()) else "")
    + "</p>",
    f"<p>{foot_law}Where Riddick's misprints a date, page or session, the citation's panel says so in orange and explains which pages the link opens.</p>",
    "<p>Spot a wrong link? Leave a comment on this page that names the footnote.</p>",
]
tpl = open(os.path.join(T, "chapter_template.html")).read()
if HALF:
    toc = (f'<p class="see cont">This chapter is in two parts. This is part {HALF}; part {3 - HALF} (pages {OTHER["first"]}–{OTHER["last"]}) is '
           f'<a href="{esc(OTHER["url"])}" target="_blank" rel="noopener">on its own page</a>.</p>\n') + toc
TITLE_SHOWN = f"{CH} (part {HALF} of 2)" if HALF else CH
page_html = (tpl.replace("<!--TEXT-->", text_html).replace("<!--TOC-->", toc).replace("<!--FOOTER-->", "\n".join(foot))
             .replace("{{TITLE}}", esc(TITLE_SHOWN)).replace("{{HOMEURL}}", esc(HOME_URL)).replace("pages {{PAGES}}", f"pages {FIRST}–{LAST}" if FIRST != LAST else f"page {FIRST}").replace("{{KINDS}}", esc(kinds_txt))
             .replace("{{CHJS}}", json.dumps(CH)).replace("{{LSKEY}}", json.dumps(f"riddick-{P}{HALF or ''}-last-section"))
             .replace("{{GROUPS}}", json.dumps(groups_js, ensure_ascii=False))
             .replace("{{FNS}}", str(stats["fns"])).replace("{{REFS}}", f"{n_refs:,}").replace("{{SOURCES}}", f"{len(files):,}")
             .replace("{{SECTIONS}}", str(len(sections))))
if n_refs == 0:     # nothing cited (Commissions and Committees): the search description must not promise footnotes
    page_html = re.sub(r'(<meta name="claude:search" content=")[^"]*(">)', lambda m: m.group(1) + esc(
        f"A reading edition of the {CH} chapter of Riddick's Senate Procedure (1992), page {FIRST}" + (f"–{LAST}" if LAST != FIRST else "")
        + ": the chapter's text, with a contents page and a chapter search. It has no footnotes and cites no sources.") + m.group(2), page_html, count=1)
page_html = page_html.replace("chapter's 1 topics;", "chapter's 1 topic;")
for _w in ("topic", "footnote", "citation", "source PDF"):     # "1 topic", not "1 topics" (Commissions and Committees, 2026-12-16)
    page_html = page_html.replace(f"<li><b>1</b>{_w}s</li>", f"<li><b>1</b>{_w}</li>")
if HALF == 1:     # the end of part 1 leads on to part 2
    page_html = page_html.replace(f'<p>This is the end of the chapter <b>{esc(TITLE_SHOWN)}</b>.</p><div class="ctas">',
        f'<p>This is the end of <b>part 1</b> of the chapter {esc(CH)}. It continues in part 2, pages {OTHER["first"]}–{OTHER["last"]}.</p><div class="ctas">'
        f'<a class="btn" href="{esc(OTHER["url"])}" target="_blank" rel="noopener">Go to part 2</a>', 1)
    assert "Go to part 2" in page_html
left = re.findall(r"\{\{[A-Z]+\}\}|<!--[A-Z]+-->", page_html)
assert not left, left
open(os.path.join(SITE, "index.html"), "w").write(page_html)
print("index.html", len(page_html) // 1024, "KB; data.json", os.path.getsize(os.path.join(SITE, "data.json")) // 1024, "KB")

# Quote marks that look misplaced: an opening quote followed by a space, a space before a closing
# quote, or a straight quote standing alone. Usually the scan put a quote on the wrong side of a
# space (fix it with "seqs" in the chapter's fixes file); in Amendments a clean-up rule did it too.
def odd_quotes(s):
    return [s[max(0, m.start() - 40):m.end() + 20] for m in re.finditer(r'\u201c\s|\s\u201d|(?:^|\s)"(?=\s|$)', s)]
def strings_of(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "parts" and isinstance(v, list):
                yield "".join(p.get("t", "") for p in v if isinstance(p, dict))
            yield from strings_of(v)
    elif isinstance(o, list):
        for v in o:
            yield from strings_of(v)
    elif isinstance(o, str):
        yield o
odd = odd_quotes(re.sub(r"<[^>]+>", "", text_html))
for s in strings_of(json.load(open(os.path.join(SITE, "data.json"), encoding="utf-8"))):
    odd += odd_quotes(s)
print("quote marks to look at:", odd)
