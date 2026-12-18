"""Find every citation in a chapter's footnotes and text, as structured references.

Footnote citations: Congressional Record (bound and daily edition, Senate "S" and House "H" pages), Senate Journal,
Senate rules, the Constitution, Riddick cross-references, "Ibid." (and "Ibid;"), pointers to other footnotes Text references: Senate rules, the Congressional
Budget Act, the U.S. Code, the Statutes at Large, and the "See ..." cross-reference lines.
"""
import re, json, sys

MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "april": 4, "may": 5, "june": 6, "july": 7, "aug": 8,
          "sept": 9, "sep": 9, "oct": 10, "nov": 11, "dec": 12, "january": 1, "february": 2, "march": 3,
          "august": 8, "september": 9, "october": 10, "november": 11, "december": 12}
MON = r"(?:January|February|March|April|August|September|October|November|December|Jan|Feb|Mar|Apr|May|June|July|Aug|Sept|Sep|Oct|Nov|Dec)\.?"
DATES = MON + r" \d{1,2}(?:(?:,| and|, and) (?:" + MON + r" )?\d{1,2})*, \d{4}"
# Contempts fn 7 ("Journal, p. 308, 63—Special Session, Record, p. 7"): a number followed by "—Special Session" is the next
# citation's Congress, not a page
PG = r"(?:[SH]\.? )?\d+(?:-\d+)?(?!\d*[-—–]+Special)"
PAGES = PG + r"(?:, " + PG + r")*"
# "p. H 1291 (as adopted by the House) and p. S 4213 (adopted by the Senate without amendment)"
ONE = r"(?:[Pp]p?\. ?)?" + PAGES + r"(?: \([^()]*\))?"        # "P. 7549" is printed now and then
SOURCE = r"(?:Record|Journal),? " + ONE + r"(?:,? and " + ONE + r")*"
SIGNAL = r"(?:for discussion of issue )?(?:[Ss]ee also|[Ss]ee|[Cc]f\.|[Bb]ut see)"
# "Aug. 4, 1990 (after midnight of the session that began on Aug. 3), 101-2, Record, p. S 12115"
SEGMENT = re.compile(r"(?P<signal>" + SIGNAL + r" )?(?P<dates>" + DATES + r")(?P<note>,? \([^()]*\))?, (?P<sess>\d{1,3}-\d(?:-\d)?),? (?P<sources>" + SOURCE + r"(?:,? " + SOURCE + r")*)")
# "Sept. 27, 1966, Record, 89-2, pp. 23931-32": the session printed after the source
SEGMENT_SWAP = re.compile(r"(?P<signal>" + SIGNAL + r" )?(?P<dates>" + DATES + r"), (?P<src>Record|Journal), (?P<sess>\d{1,3}-\d), (?P<pages>" + ONE + r")")
# "July 1950, 81-2, Record, p. 10378": no day printed (the day is found from the page)
SEGMENT_MONTH = re.compile(r"(?P<signal>" + SIGNAL + r" )?(?P<mon>" + MON + r") (?P<year>\d{4}), (?P<sess>\d{1,3}-\d(?:-\d)?),? (?P<sources>" + SOURCE + r"(?:,? " + SOURCE + r")*)")
# Riddick's own pages in a footnote: "p. 226, infra" and "pp. 78-82, under section on "Strike Out,""
RIDPAGE = re.compile(r"\b(?P<pp>pp?)\. (?P<pages>\d+(?:-\d+)?(?:, \d+(?:-\d+)?)*),? (?P<where>infra|supra)\b")
# Morning Hour (2026-12-17), fn 18: "see also pp. 689-96, 253-54, and 257-62 of this volume" (pages of Riddick's, no title)
RIDVOL = re.compile(r"\b(?P<pp>pp?)\. (?P<pages>\d+(?:-\d+)?(?:,? (?:and )?\d+(?:-\d+)?)*) of this volume\b")
RIDSECTION = re.compile(r"\b(?P<pp>pp?)\. (?P<pages>\d+(?:-\d+)?(?:, \d+(?:-\d+)?)*),? under (?:the )?section on [\"“](?P<title>[^\"”]+?),?\s?[\"”]")
SRC_ONE = re.compile(r"(?P<src>Record|Journal),? (?P<pages>" + ONE + r"(?:,? and " + ONE + r")*)")
XREF = re.compile(r"[\"“](?P<title>[^\"”]+?),?[\"”],? (?P<pp>pp?)\. (?P<pages>\d+(?:-\d+)?(?:, \d+(?:-\d+)?)*)")
RULE = re.compile(r"\bRule (?P<num>[IVXL]+)(?:, (?:[Cc]lause|[Pp]aragraph) (?P<cl>\d+))?")
RULES_LIST = re.compile(r"\bRules (?P<list>[IVXL]+(?: \([^()]*\))?(?:,? (?:and )?[IVXL]+(?: \([^()]*\))?)+)")
CONST = re.compile(r"\bArticle (?P<art>[IVX]+), (?:[Ss]ec\.|section) (?P<sec>\d+)(?:, (?:cl\.|clause) (?P<cl>\d+))?")
# "2 U.S.C. 198", "Title 2 of the United States Code, section 198", "Sec. 198 of title II of the Code"
USC = re.compile(r"\b(?P<title>\d+) U\.S\.C\. (?:§ )?(?P<sec>\d+[a-z]?)"
                 r"|\b[Tt]itle (?P<title2>\d+) of the United States Code, section (?P<sec2>\d+[a-z]?)"
                 r"|\b[Ss]ec\. (?P<sec3>\d+[a-z]?) of [Tt]itle (?P<title3>[IVX]+) of the Code")
STAT = re.compile(r"\b(?P<vol>\d+) [Ss]tat\. (?P<page>\d+)")   # "30 stat. 220" (Appropriations fn 4)
BUDGET = re.compile(r"\bCongressional Budget Act(?: of 1974)?")
IBID = re.compile(r"\bIbid\.")
IBID_SEMI = re.compile(r"\bIbid(?=[;,])")       # "Ibid; July 24, 1914, ..." (Amendments Between Houses); "Ibid, also ..." (Attendance of Senators fn 2)
# a footnote pointing to others: "See footnote 55 above", "see also footnotes 138-142, infra", "footnote 603, supra"
FNREF = re.compile(r"\b[Ff]ootnotes? (?P<a>\d{1,3})(?:-(?P<b>\d{1,3})|(?P<list>(?:(?:,| and|, and) \d{1,3})+))?,? (?:above|below|supra|infra)\b")
# Discharge of Committees (2026-12-17) fn 14: "See footnotes 6, 7, 8 and 9 above" -- a list of footnotes in a row (a list
# with gaps is left as plain text)
# Added for Appropriations, last so that earlier chapters' keys stay the same: a Record cite printed with its session
# but no date ("H.R. 8617, 73-2, Record, pp. 9155, 9156-57"; "(97-2, Record, pp. 6167-70.)") and a bare "see also pp. 15146-54"
# after a dated Record cite. Both need `cite_fixes` `dates` (with a note) to be found.
SEGMENT_NODATE = re.compile(r"(?<!1[789]\d\d, )(?<!\d{4} )(?<=[ (])(?P<sess>\d{2,3}-\d), (?P<src>Record), (?P<pages>pp?\. " + PAGES + r")")
USC_SECS = re.compile(r"\b(?P<title>\d+) U\.S\. Code\.? Secs\. (?P<a>\d+)-(?P<b>\d+)")     # "31 U.S. Code. Secs. 1105-1107"
PUBLAW = re.compile(r"\bPublic Law (?P<c>\d{2,3})-(?P<n>\d+)")   # Committees fn 121: "See Public Law 86-272, Title II" (appended last)
PUBL = re.compile(r"\bPub\. L\. ?(?:(?P<c>\d{2,3})-(?P<n>\d+)|(?P<n2>\d+), (?P<c2>\d{2,3})-\d)"
                  # Congressional Budget (2026-12-16): the section cited with it is part of the link ("Pub. L. 93-344, as amended,
                  # sec. 305(b)(6)", "Pub. L. 101-508, sec. 13207(b)(1)", "secs. 305(b)(2) and 310(e)(1)"); no earlier chapter has this
                  r"(?:,? (?:as amended, )?secs?\.,? ?\d+[A-Z]?(?:\([0-9a-zA-Z]{1,4}\))*(?:(?:,| and) \d{3,4}(?:\([0-9a-zA-Z]{1,4}\))*(?![\d(]| Stat))*)?")    # "Pub. L. 86-118", "Pub. L. 70, 82-1"
# reports and documents: "House Report No. 147, 46-3, p. 9"; "Sen. Doc. No. 96-27, pp. 45-46" (Appropriations fns 8, 78, 79)
DOCREF = re.compile(r"\b(?:(?P<hr>House Report) No\. (?P<num>\d+), (?P<sess>\d{2,3}-\d), |(?P<sd>Sen\. Doc\.) No\. (?P<num2>\d{2,3}-\d+), )(?P<pages>pp?\. \d+(?:-\d+)?)")
# Added for Bills, last so that earlier chapters' keys stay the same: a dated Record cite printed with no session
# ("Aug. 5, 1971, Record, pp. 30046-48"; "May 23, 1919, Record, pp. 128-129"). The day's file gives the session.
SEGMENT_NOSESS = re.compile(r"(?P<signal>" + SIGNAL + r" )?(?P<dates>" + DATES + r"), (?P<src>Record),? (?P<pages>[Pp]p?\. ?" + PAGES + r")")
# Added for Censure, last: a Senate Report named with no page ("Senate Report No. 96-337"): the whole report
SENREPT = re.compile(r"\bSenate Report No\. (?P<cong>\d{2,3})-(?P<num>\d+)")
# Added for Charts Allowed on Senate Floor, last: a section of the Senate Manual ("See Rules and Manual United States
# Senate, Sen. Doc. 100-1, 100th Cong., section 98."): the whole name, document and section are the label
SMANSEC = re.compile(r"\bRules and Manual,? United States Senate, Sen\. Doc\. (?P<cong>\d{2,3})-(?P<num>\d+), \d{2,3}(?:st|nd|d|rd|th) Cong\., section (?P<sec>\d+(?:\.\d+)?)")
# Added for Cloture Procedure, last: a special session of the Senate ("Mar. 12, 1925, 69-Special Session, Record, p. 156";
# "Mar. 12, 1925, 69-Special Session of the Senate, Record, p. 156"): the session is given as "<congress>-S", as Closed Doors' fn 10
SEGMENT_SPECIAL = re.compile(r"(?P<signal>" + SIGNAL + r" )?(?P<dates>" + DATES + r"), (?P<cong>\d{2,3})[-—]Special [Ss]ession(?: of (?:the )?Senate)?,? (?P<sources>" + SOURCE + r"(?:,? " + SOURCE + r")*)")
# Added for Cloture Procedure, last: the 1974 edition of this book ("pp. 209-212 of the 1974 edition of Senate Procedure";
# "1974 edition of Senate Procedure, at pp. 218-19") and an older Senate Manual ("Senate Manual, 95th Cong. (S. Doc. 95-1),
# p. 24"). Neither is on govinfo.gov: law.py DOCS has them as nofile
RID1974 = re.compile(r"\b(?:(?P<pages>pp?\. \d+(?:-\d+)?) of the 1974 edition of Senate Procedure|1974 edition of Senate Procedure, at (?P<pages2>pp?\. \d+(?:-\d+)?))")
SMANOLD = re.compile(r"\bSenate Manual, (?P<cong>\d{2,3})th Cong\. \(S\. Doc\. (?P=cong)-(?P<num>\d+)\), (?P<pages>pp?\. \d+(?:-\d+)?)")
# Concurrent Resolutions fn 2 (appended last): "S. Rept. 1335, of the 54th Cong., prepared by the Committee on the Judiciary,
# pursuant to a resolution adopted by the Senate on Feb. 20, 1896, p. 6." (a Senate Report by number and Congress, with a page)
SREPT_OF = re.compile(r"\bS\. Rept\. (?P<num>\d+), of the (?P<cong>\d{2,3})(?:st|nd|d|rd|th) Cong\.,[^;]*?, (?P<pages>pp?\. \d+(?:-\d+)?)(?=\.?$|;)")
CLEAVES = re.compile(r"\b(?:Cleaves' Manual, Senate Manual, |Senate Manual, \"Cleaves' Manual[^\"]*,\" )(?P<pages>pp?\. \d+(?:-\d+)?) of (?:the )?(?P<cong>\d{2,3})(?:st|nd|d|rd|th) Congress")   # Conferences fns 208, 215, 219, 314
SEEALSO_PP = re.compile(r"(?<=; )see also (?P<pages>pp\. \d{4,5}-\d{2,5})")


def expand(a, b):
    """'566', '68' -> (566, 568)"""
    if not b: return int(a), int(a)
    if len(b) < len(a): b = a[:len(a) - len(b)] + b
    return int(a), int(b)


def parse_pages(s):
    out = []
    s = re.sub(r"\([^()]*\)", "", s)          # drop notes such as "(as adopted by the House)"
    for m in re.finditer(r"(?:(?P<pfx>[SH])\.? )?(?P<a>\d+)(?:-(?P<b>\d+))?", s):
        a, b = expand(m.group("a"), m.group("b"))
        out.append(dict(pfx=m.group("pfx"), first=a, last=b))
    return out


def parse_dates(s):
    """'Mar. 27 and June 11, 1957' -> [(1957,3,27),(1957,6,11)]"""
    year = int(re.search(r"(\d{4})$", s).group(1))
    body = s[:s.rfind(",")]
    out, mon = [], None
    for tok in re.findall(r"[A-Za-z]+|\d+", body):
        if tok.isalpha():
            if tok.lower() in MONTHS: mon = MONTHS[tok.lower()]
        else:
            out.append((year, mon, int(tok)))
    return out


def roman(s):
    v = dict(I=1, V=5, X=10, L=50)
    n = 0
    for i, c in enumerate(s):
        n += -v[c] if i + 1 < len(s) and v[s[i + 1]] > v[c] else v[c]
    return n


def footnote_refs(n, text, days=()):
    """Return (pieces, refs): pieces is the footnote text cut into plain strings and ref ids.
    days: dates printed with no page that the chapter's fixes name as citations of that day's Record ("day_cites",
    copied onto the footnote as "days" by cleanup.py); each becomes a Record ref with no pages, which needs
    cite_fixes "pages" and "note" (Bills fn 60: "See also proceedings for Jan. 15, 1979, for such an order ...")."""
    refs, spans = [], []
    for m in SEGMENT.finditer(text):
        dates = parse_dates(m.group("dates"))
        began = None
        bm = re.search(r"began on (" + MON + r") (\d{1,2})", m.group("note") or "")
        if bm: began = (dates[0][0], MONTHS[bm.group(1).rstrip(".").lower()], int(bm.group(2)))
        for sm in SRC_ONE.finditer(m.group("sources")):
            st = m.start("sources") + sm.start()
            en = m.start("sources") + sm.end()
            # a closing comment in parentheses, e.g. "(as adopted by the Senate without amendment)", stays plain text after the link
            tm = re.search(r"\s*\([^()\d]*\)\s*$", text[st:en])
            if tm and tm.start() > 0: en = st + tm.start()
            # a ref's label runs from the segment start (date) for the first source, else from the source word
            lab_start = m.start() if not spans or spans[-1][1] < m.start() else st
            if lab_start == m.start() and m.group("signal"):
                lab_start = m.start("dates")
            refs.append(dict(kind="journal" if sm.group("src") == "Journal" else "record",
                             signal=(m.group("signal") or "").strip(), dates=dates, sess=m.group("sess"),
                             pages=parse_pages(sm.group("pages")), seg=m.group(0)))
            if began: refs[-1]["began"] = began
            spans.append((lab_start, en, len(refs) - 1))
    for m in IBID.finditer(text):
        refs.append(dict(kind="ibid")); spans.append((m.start(), m.end(), len(refs) - 1))
    for m in XREF.finditer(text):
        refs.append(dict(kind="riddick", title=m.group("title"), pages=parse_pages(m.group("pages"))))
        spans.append((m.start(), m.end(), len(refs) - 1))
    for m in RULE.finditer(text):
        refs.append(dict(kind="rule", rule=m.group("num"), num=roman(m.group("num")), clause=m.group("cl")))
        spans.append((m.start(), m.end(), len(refs) - 1))
    for m in CONST.finditer(text):
        refs.append(dict(kind="const", art=m.group("art"), sec=m.group("sec"), clause=m.group("cl")))
        spans.append((m.start(), m.end(), len(refs) - 1))
    # Kinds added for Amendments. They come after the older ones so that earlier chapters' citation keys ("n.k") stay the same.
    for m in SEGMENT_SWAP.finditer(text):
        lab_start = m.start("dates") if m.group("signal") else m.start()
        refs.append(dict(kind="journal" if m.group("src") == "Journal" else "record", signal=(m.group("signal") or "").strip(),
                         dates=parse_dates(m.group("dates")), sess=m.group("sess"), pages=parse_pages(m.group("pages")), seg=m.group(0)))
        spans.append((lab_start, m.end(), len(refs) - 1))
    for m in SEGMENT_MONTH.finditer(text):
        mon = MONTHS[m.group("mon").rstrip(".").lower()]
        for sm in SRC_ONE.finditer(m.group("sources")):
            st = m.start("sources") + sm.start(); en = m.start("sources") + sm.end()
            lab_start = (m.start("mon") if m.group("signal") else m.start()) if sm.start() == 0 else st
            refs.append(dict(kind="journal" if sm.group("src") == "Journal" else "record", signal=(m.group("signal") or "").strip(),
                             dates=[], month=[int(m.group("year")), mon], sess=m.group("sess"),
                             pages=parse_pages(sm.group("pages")), seg=m.group(0)))
            spans.append((lab_start, en, len(refs) - 1))
    for m in USC.finditer(text):
        title = m.group("title") or m.group("title2") or str(roman(m.group("title3")))
        refs.append(dict(kind="usc", title=title, sec=m.group("sec") or m.group("sec2") or m.group("sec3")))
        spans.append((m.start(), m.end(), len(refs) - 1))
    for m in STAT.finditer(text):
        refs.append(dict(kind="stat", vol=m.group("vol"), page=m.group("page")))
        spans.append((m.start(), m.end(), len(refs) - 1))
    for m in RIDPAGE.finditer(text):
        refs.append(dict(kind="riddick", title=None, where=m.group("where"), pages=parse_pages(m.group("pages"))))
        spans.append((m.start(), m.end(), len(refs) - 1))
    for m in RIDVOL.finditer(text):
        refs.append(dict(kind="riddick", title=None, where="this volume", pages=parse_pages(m.group("pages").replace("and ", ""))))
        spans.append((m.start(), m.end(), len(refs) - 1))
    for m in RIDSECTION.finditer(text):
        refs.append(dict(kind="riddick", title=m.group("title"), pages=parse_pages(m.group("pages"))))
        spans.append((m.start(), m.end(), len(refs) - 1))
    # Kinds added for Amendments Between Houses, last so that earlier chapters' keys stay the same: "Ibid;" with more
    # citations after it, and pointers to other footnotes (the page shows those footnotes' sources, as for Ibid.)
    for m in IBID_SEMI.finditer(text):
        refs.append(dict(kind="ibid")); spans.append((m.start(), m.end(), len(refs) - 1))
    for m in FNREF.finditer(text):
        a = int(m.group("a")); b = int(m.group("b") or a)
        if m.group("list"):
            ns = [a] + [int(x) for x in re.findall(r"\d+", m.group("list"))]
            if ns != list(range(a, a + len(ns))): continue
            b = ns[-1]
        if b < a: b = a
        refs.append(dict(kind="fnref", first=a, last=b)); spans.append((m.start(), m.end(), len(refs) - 1))
    for m in USC_SECS.finditer(text):
        refs.append(dict(kind="usc", title=m.group("title"), sec=f"{m.group('a')}_{m.group('b')}"))
        spans.append((m.start(), m.end(), len(refs) - 1))
    for m in PUBL.finditer(text):
        refs.append(dict(kind="pl", cong=m.group("c") or m.group("c2"), num=m.group("n") or m.group("n2")))
        spans.append((m.start(), m.end(), len(refs) - 1))
    for m in DOCREF.finditer(text):
        pg = parse_pages(m.group("pages"))[0]
        if m.group("hr"): refs.append(dict(kind="doc", series="hrpt", cong=m.group("sess").split("-")[0], num=m.group("num"), first=pg["first"], last=pg["last"]))
        else: refs.append(dict(kind="doc", series="sdoc", cong=m.group("num2").split("-")[0], num=m.group("num2").split("-")[1], first=pg["first"], last=pg["last"]))
        spans.append((m.start(), m.end(), len(refs) - 1))
    for m in SEGMENT_NODATE.finditer(text):
        refs.append(dict(kind="record", signal="", dates=[], sess=m.group("sess"), pages=parse_pages(m.group("pages")), seg=m.group(0)))
        spans.append((m.start(), m.end(), len(refs) - 1))
    for m in SEEALSO_PP.finditer(text):
        refs.append(dict(kind="record", signal="see also", dates=[], sess=None, pages=parse_pages(m.group("pages")), seg=m.group(0)))
        spans.append((m.start(), m.end(), len(refs) - 1))
    for m in SEGMENT_NOSESS.finditer(text):
        lab_start = m.start("dates") if m.group("signal") else m.start()
        refs.append(dict(kind="record", signal=(m.group("signal") or "").strip(), dates=parse_dates(m.group("dates")), sess=None,
                         pages=parse_pages(m.group("pages")), seg=m.group(0)))
        spans.append((lab_start, m.end(), len(refs) - 1))
    for m in SENREPT.finditer(text):
        refs.append(dict(kind="doc", series="srpt", cong=m.group("cong"), num=m.group("num"), first=None, last=None))
        spans.append((m.start(), m.end(), len(refs) - 1))
    for m in SMANSEC.finditer(text):
        refs.append(dict(kind="sman", sec=m.group("sec"), cong=m.group("cong"), num=m.group("num")))
        spans.append((m.start(), m.end(), len(refs) - 1))
    for m in SEGMENT_SPECIAL.finditer(text):
        dates = parse_dates(m.group("dates"))
        for sm in SRC_ONE.finditer(m.group("sources")):
            st = m.start("sources") + sm.start(); en = m.start("sources") + sm.end()
            lab_start = (m.start("dates") if m.group("signal") else m.start()) if sm.start() == 0 else st
            refs.append(dict(kind="journal" if sm.group("src") == "Journal" else "record", signal=(m.group("signal") or "").strip(),
                             dates=dates, sess=m.group("cong") + "-S", pages=parse_pages(sm.group("pages")), seg=m.group(0)))
            spans.append((lab_start, en, len(refs) - 1))
    for m in RID1974.finditer(text):
        pg = parse_pages(m.group("pages") or m.group("pages2"))[0]
        refs.append(dict(kind="doc", series="sp1974", cong="93", num="ed", first=pg["first"], last=pg["last"]))
        spans.append((m.start(), m.end(), len(refs) - 1))
    for m in SMANOLD.finditer(text):
        pg = parse_pages(m.group("pages"))[0]
        refs.append(dict(kind="doc", series="sman", cong=m.group("cong"), num=m.group("num"), first=pg["first"], last=pg["last"]))
        spans.append((m.start(), m.end(), len(refs) - 1))
    for m in PUBLAW.finditer(text):
        refs.append(dict(kind="pl", cong=m.group("c"), num=m.group("n")))
        spans.append((m.start(), m.end(), len(refs) - 1))
    for m in CLEAVES.finditer(text):
        pg = parse_pages(m.group("pages").split(" ", 1)[1])[0]
        refs.append(dict(kind="doc", series="cleaves", cong=m.group("cong"), num="man", first=pg["first"], last=pg["last"]))
        spans.append((m.start(), m.end(), len(refs) - 1))
    for m in SREPT_OF.finditer(text):
        pg = parse_pages(m.group("pages").split(" ", 1)[1])[0]
        refs.append(dict(kind="doc", series="srpt", cong=m.group("cong"), num=m.group("num"), first=pg["first"], last=pg["last"]))
        spans.append((m.start(), m.end(), len(refs) - 1))
    over = set()
    for d in days:
        if isinstance(d, dict) and d.get("kind") == "law":
            # a source named in a footnote in words no pattern reads (Congressional Budget fn 97: "Chadha v. Immigration and
            # Naturalization Service, 462 U.S. 919 (1983)"): {"span": the words linked, "kind": "law", "id": law.py id}
            i = text.find(d["span"])
            if i < 0: raise SystemExit("day_cites: %r not in footnote %s" % (d["span"], n))
            refs.append(dict(kind="lawid", id=d["id"], seg=d["span"]))
            spans.append((i, i + len(d["span"]), len(refs) - 1))
            if d.get("over"): over.add(len(refs) - 1)     # Senate Legal Counsel fn 1: "2 U.S.C. § 288, et seq." over the pattern's "2 U.S.C. § 288"
            continue
        if isinstance(d, dict):
            # a citation written out in words (Censure fn 2: "on April 17, 1850, 31st Congress, first session and is found
            # on pages 290 and 490 of the Journal for that year"): {"span": the words linked, "kind": "journal" or
            # "record", "dates": "Apr. 17, 1850", "sess": "31-1", "pages": "pp. 290, 490"}
            i = text.find(d["span"])
            if i < 0: raise SystemExit("day_cites: %r not in footnote %s" % (d["span"], n))
            refs.append(dict(kind=d["kind"], signal="", dates=parse_dates(d["dates"]), sess=d["sess"], pages=parse_pages(d["pages"]), seg=d["span"]))
            spans.append((i, i + len(d["span"]), len(refs) - 1))
            if d.get("over"): over.add(len(refs) - 1)     # wins over a pattern's shorter citation at the same place (Electoral Vote fn 1)
            continue
        i = text.find(d)
        if i < 0: raise SystemExit("day_cites: %r not in footnote %s" % (d, n))
        if any(a < i + len(d) and i < b for a, b, _ in spans): raise SystemExit("day_cites: %r in footnote %s is already part of a citation" % (d, n))
        refs.append(dict(kind="record", signal="", dates=parse_dates(d), sess=None, pages=[], seg=d, day_only=True))
        spans.append((i, i + len(d), len(refs) - 1))
    # "over": a written-out citation that replaces the pattern's reading of the same words: it sorts first, so the shorter
    # pattern citation it overlaps is dropped (Electoral Vote fn 1: "pp.197-98; 209-12, 223-24, 245-46", read only to the ";")
    spans.sort(key=lambda s: (s[0], 0 if s[2] in over else 1, s[1]))
    # drop overlaps (keep the first)
    keep, last_end = [], -1
    for s in spans:
        if s[0] >= last_end: keep.append(s); last_end = s[1]
    pieces, pos = [], 0
    for a, b, i in keep:
        if a > pos: pieces.append(text[pos:a])
        refs[i]["label"] = text[a:b]
        pieces.append({"ref": i})
        pos = b
    if pos < len(text): pieces.append(text[pos:])
    used = {i for _, _, i in keep}
    return pieces, [r if i in used else None for i, r in enumerate(refs)]


def text_refs(s, kind):
    """References inside the chapter's own text (rules, Budget Act) or in a 'See' line (cross-references)."""
    found = []
    if kind == "see":
        for m in XREF.finditer(s):
            found.append((m.start("title") - 1, m.end(), dict(kind="riddick", title=m.group("title"), pages=parse_pages(m.group("pages")))))
        return found
    for m in RULE.finditer(s):
        before = s[max(0, m.start() - 10):m.start()]
        if re.search(r"amend\s*$", before):     # "a resolution to amend Rule XXV" describes a bill, not an authority
            continue
        found.append((m.start(), m.end(), dict(kind="rule", rule=m.group("num"), num=roman(m.group("num")), clause=m.group("cl"))))
    for m in RULES_LIST.finditer(s):          # "Rules IV (Commencement of Daily Sessions), VII (...), and VIII (...)"
        for rm in re.finditer(r"(?<![A-Za-z])(?P<num>[IVXL]+)(?: \([^()]*\))?", m.group("list")):
            a = m.start("list") + rm.start() if rm.start() else m.start()
            found.append((a, m.start("list") + rm.end(), dict(kind="rule", rule=rm.group("num"), num=roman(rm.group("num")), clause=None)))
    for m in BUDGET.finditer(s):
        found.append((m.start(), m.end(), dict(kind="statute", name="Congressional Budget Act of 1974")))
    for m in USC.finditer(s):
        title = m.group("title") or m.group("title2") or str(roman(m.group("title3")))
        found.append((m.start(), m.end(), dict(kind="usc", title=title, sec=m.group("sec") or m.group("sec2") or m.group("sec3"))))
    for m in STAT.finditer(s):
        found.append((m.start(), m.end(), dict(kind="stat", vol=m.group("vol"), page=m.group("page"))))
    for m in CONST.finditer(s):
        found.append((m.start(), m.end(), dict(kind="const", art=m.group("art"), sec=m.group("sec"), clause=m.group("cl"))))
    found.sort(key=lambda x: x[0])
    keep, last = [], -1
    for f in found:                           # drop overlaps (keep the first)
        if f[0] >= last: keep.append(f); last = f[1]
    return keep


if __name__ == "__main__":
    d = json.load(open(sys.argv[1]))
    total, kinds = 0, {}
    for f in d["fns"]:
        pieces, refs = footnote_refs(f["n"], f["text"])
        for r in refs:
            if r:
                k = r["kind"] + ("-daily" if r["kind"] == "record" and any(p["pfx"] for p in r["pages"]) else "")
                kinds[k] = kinds.get(k, 0) + 1
    print(kinds)
