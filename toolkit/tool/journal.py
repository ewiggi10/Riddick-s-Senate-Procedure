"""Cut cited pages out of the Senate Journal scans in govinfo's Serial Set, checking page number and date."""
import io, json, os, re, sys, datetime
sys.path.insert(0, os.path.dirname(__file__))
from cut_all import cut_granule_pages, page_texts
from serial import senate_journals
from slim import slim
from pypdf import PdfReader, PdfWriter

ORD = {1: "1st", 2: "2d", 3: "3d", 4: "4th"}
WEEKDAYS = ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"]
ABBR = ["JAN", "FEB", "MAR", "APR", "MAY", "JUNE", "JULY", "AUG", "SEPT?", "OCT", "NOV", "DEC"]
MONTHS = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"]


def volume_for(congress, session):
    want = "%s session" % ORD[session]
    for j in senate_journals(congress):
        label = j["path"].split(";")[-1]
        if re.search(r"\b%s\b" % re.escape(want), label) or (re.search(r"\b%s and %s sessions" % (ORD.get(session - 1, "x"), ORD[session]), label)) \
                or re.search(r"\b%s and %s sessions" % (ORD[session], ORD.get(session + 1, "x")), label):
            return j
    return None


def special_volume(congress):
    """The volume holding the Senate's special session at the start of a Congress (see run())."""
    for j in senate_journals(congress):
        if re.search(r"\b%d(?:st|d|nd|rd|th) Congress,? Special session" % congress, j["path"].split(";")[-1], re.I): return j
    prev = senate_journals(congress - 1)
    best = None
    for j in prev:
        m = re.findall(r"\b(\d)(?:st|d|nd|rd|th) session", j["path"].split(";")[-1])
        if m and (best is None or max(map(int, m)) > best[0]): best = (max(map(int, m)), j)
    return best[1] if best else None


def header_num(t):
    """Page number printed in the header (first non-empty line), ignoring years."""
    lines = [l for l in t.splitlines() if l.strip()]
    if not lines: return None
    raw = lines[0].split()
    toks = [t.strip(".,;:[]()") for t in raw]
    # a day of the month in a date line ("Mar. 27, 1861.]") is not the page number
    MON = r"(Jan|Feb|Mar|Apr|May|June?|July?|Aug|Sept?|Oct|Nov|Dec)\.?"
    nums = [int(t.translate(str.maketrans("lIO", "110"))) for i, t in enumerate(toks) if re.fullmatch(r"[\dlIO]{1,4}", t) and re.search(r"\d", t)
            and not (i > 0 and re.fullmatch(MON, raw[i - 1].strip("[(,"), re.I))]
    nums = [n for n in nums if not (1780 <= n <= 1999)]
    return nums[0] if nums else None


_cache = {}
def text_at(url, idx):
    k = (url, idx)
    if k not in _cache:
        data, idxs, n = cut_granule_pages(url, [idx])
        _cache[k] = (page_texts(data)[0] if idxs else "", data, n)
    return _cache[k]


def find_page(url, printed, dates):
    """Return (idx, how_number_checked, ok_date).  how_number_checked is "printed" when the page's own header shows
    the number, "neighbors" when the header is unreadable but the pages on both sides show printed-1 and printed+1,
    or False."""
    n = text_at(url, 0)[2]
    guess = min(printed, n - 1)
    for _ in range(6):
        t, _, n = text_at(url, guess)
        h = header_num(t)
        if h == printed: break
        if h is None or h > n + 50:      # unreadable header, or a number bigger than the volume: creep forward
            guess = min(n - 1, guess + 1); continue
        guess = max(0, min(n - 1, guess + printed - h))
    cands = [guess] + [guess + d for d in (1, -1, 2, -2)]

    def date_ok_at(idx):
        for back in range(0, 6):
            tt = text_at(url, idx - back)[0].upper() if idx - back >= 0 else ""
            tt = re.sub(r"\s+", " ", tt)
            # full or abbreviated month ("MARCH 27, 1861", "APR. 26, 1935"), not followed by another digit
            if any(re.search(r"\b(%s|%s)\.? ?%d(?!\d)" % (MONTHS[m - 1], ABBR[m - 1], d), tt) for (y, m, d) in dates):
                return True
        # the scan's text sometimes loses the day number of a heading; the weekday and month together still pin it down
        for back in range(0, 6):
            tt = re.sub(r"\s+", " ", text_at(url, idx - back)[0].upper()) if idx - back >= 0 else ""
            if any(("%s, %s" % (WEEKDAYS[datetime.date(y, m, d).weekday()], MONTHS[m - 1])) in tt for (y, m, d) in dates):
                return "weekday"
        return False

    for idx in cands:
        if 0 <= idx < n and header_num(text_at(url, idx)[0]) == printed:
            return idx, "printed", date_ok_at(idx)
    for idx in cands:
        if 1 <= idx < n - 1 and header_num(text_at(url, idx - 1)[0]) == printed - 1 and header_num(text_at(url, idx + 1)[0]) == printed + 1:
            return idx, "neighbors", date_ok_at(idx)
    return guess, False, False


def run(refs, out_dir):
    results = {}
    for key, r in refs.items():
        if r["sess"].split("-")[1] == "S":
            # a special session of the Senate ("53—Special Session", Credentials and Oath of Office fn 53): its Journal
            # is bound either as its own volume of that Congress or after the last session of the Congress before,
            # its pages numbered on (Contempts: 63-S with 62-3)
            cong = int(r["sess"].split("-")[0]); vol = special_volume(cong)
        else:
            cong, sess = map(int, r["sess"].split("-")[:2])
            vol = volume_for(cong, sess)
        if not vol:
            results[key] = dict(error="no Journal volume found for %d-%d" % (cong, sess)); continue
        pages, checks = [], []
        for pr in r["pages"]:
            for printed in range(pr["first"], pr["last"] + 1):
                idx, num_ok, date_ok = find_page(vol["pdf"], printed, [tuple(d) for d in r["dates"]])
                pages.append(idx); checks.append(dict(printed=printed, idx=idx, header_ok=num_ok, date_ok=date_ok))
        w = PdfWriter()
        for idx in pages:
            data = text_at(vol["pdf"], idx)[1]
            for p in PdfReader(io.BytesIO(data)).pages: w.add_page(p)
        buf = io.BytesIO(); w.write(buf)
        small, nimg = buf.getvalue(), 0  # cut out only, never converted: the owner's rule (2026-12-15) is that a cited page stays as govinfo gives it
        fname = "jrn/%d-%d_p%s.pdf" % (cong, sess, "_".join(str(c["printed"]) for c in checks))
        os.makedirs(os.path.join(out_dir, "jrn"), exist_ok=True)
        open(os.path.join(out_dir, fname), "wb").write(small)
        results[key] = dict(file=fname, size=len(small), raw=len(buf.getvalue()), volume=vol["pkg"], volume_label=vol["path"].split(";")[-1],
                            pdf=vol["pdf"], pages=checks)
        print(key, r["label"], "->", fname, len(small) // 1024, "KB", [(c["printed"], c["idx"], c["header_ok"], c["date_ok"]) for c in checks], flush=True)
    return results


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(__file__))
    from cites import footnote_refs
    d = json.load(open(sys.argv[1]))
    # optional 4th argument: the chapter's fixes file; its cite_fixes may correct a misprinted "sess" or "dates"
    cfix = json.load(open(sys.argv[4])).get("cite_fixes", {}) if len(sys.argv) > 4 else {}
    refs = {}
    for f in d["fns"]:
        _, rs = footnote_refs(f["n"], f["text"], f.get("days", ()))
        for k, r in enumerate(rs):
            if r and r["kind"] == "journal":
                key = "%d.%d" % (f["n"], k)
                fx = cfix.get(key, {})
                if fx.get("sess"): r = dict(r, sess=fx["sess"])
                if fx.get("dates"): r = dict(r, dates=fx["dates"])
                refs[key] = r
    res = run(refs, sys.argv[2])
    json.dump(res, open(sys.argv[3], "w"), indent=1)
