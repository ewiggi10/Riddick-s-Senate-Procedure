"""Rebuild a Riddick chapter's structure from the scanned PDF's text layer (word boxes with heights).

Each kept line gets a role:
  title     the chapter's title (the first one), or a later title such as a one-line cross-reference entry
  head      a heading; "lvl" is "major" (centred, e.g. "Adjourn [Form of Motion]") or "topic" (at the left margin)
  subhead   a smaller topic heading under a topic heading (only when the chapter's config gives "subhead_h")
  label     a bracketed line such as "[Form of Motion]", or a line matching the config's "label_re"
  see       a "See ..." cross-reference line and its continuation lines
  text      body text ("body"), the 8.5-point introduction ("intro") or small type ("form": forms, quoted rules,
            statutes and resolutions)
  fnline    a footnote line

The config (the "config" object of the chapter's fixes file) may hold:
  running_head   the chapter's running head, e.g. "ADJOURNMENT" (with the page number it is page furniture), or a list of
                 them when a page carries another (Amendments Between Houses p. 143: "AMENDMENTS IN DISAGREEMENT")
  subhead_h      [lo, hi]: lines whose words are this tall are smaller topic headings
  label_re       lines matching this are labels, not headings (e.g. the dates over quoted resolutions)
  force          {exact line text: role} to override the automatic role ("major", "topic", "subhead", "label", "text")
  see_rule       "starts" (default): a see-line starts with "See"; "indent": any small line at least 14 points in
                 from the margin (the rule used for Unanimous Consent Agreements)
  subhead_kinds  which line kinds "subhead_h" turns into subheads: ["small"] (default) or ["small", "body"]
                 (Amendments: some subheads measure 9.8-9.99 points, which reads as body type)
  word_fixes     {book page: [[word, new text ("" drops it), new left edge or null, top (to pick one of several)], ...]}
                 (or ["+", text, left, top, height]: adds a printed line the text layer lacks, e.g. a row of stars):
                 words a mark on the page hid or garbled, fixed before lines are built (a wrong left edge makes a new
                 paragraph); e.g. Amendments Between Houses p. 126: ["oth", "by both", 181.6]
  restyle        {book page: {kind: kind}}: e.g. {"25": {"fn": "intro"}} for an introduction page whose type
                 measures like footnotes
  page_end       {book page: top}: words at or below this top (points from the top of the scan) belong to the next
                 chapter, which starts lower on the same page, and are dropped (Bills p. 251: "BRIEF SESSIONS OF THE SENATE"
                 begins at 300, under Bills' last one-line entry)
  page_start     {book page: top}: the opposite of page_end: words above this top belong to the chapter before, which
                 ends higher on the same page, and are dropped (Brief Sessions of the Senate p. 251: "BILLS APPROVED BY
                 BOTH HOUSES ..." stands above its title, which begins at 304)
  page_cut       {book page: [[top, bottom], ...]}: words whose top is in [top, bottom) belong to the next chapter and are
                 dropped: for a chapter that ends mid-page while its last footnote stands below the next chapter's
                 opening (Censure p. 273: "CHARTS ALLOWED ON SENATE FLOOR" and its footnote 1, between and under
                 Censure's footnote 29)
  shift_bands    {book page: [[top, bottom, dy], ...]}: words whose top is in [top, bottom) move dy points down (negative:
                 up) before lines are built, to put a passage where it is read (Congressional Budget p. 586: the quoted
                 Act's note 3, printed among Riddick's footnotes, moved up to stand before "Allocations to Committees:")
  centre_rule    "symmetric": a small-type line is centred only when its margins match (the quoted Budget Act's deeply
                 indented items are not centred headings); default: far enough in and short enough
  statute_notes  {"first-last" or book page: true or [top, bottom]}: pages of a quoted statute (or, with a band, the lines
                 above its bottom) whose raised note references become superscript figures (assemble.py), since they
                 are the statute's own notes, not Riddick's footnotes (Congressional Budget, pp. 507-586)
  statute_caps_h [lo, hi]: on statute_notes pages, words of letters this tall (above the notes) are the statute's
                 small-capital headings ("PART A-GENERAL PROVISIONS"), which otherwise measure like raised note marks
  snote_text     {book page: {"band": [top, bottom], "notes": [typed note, ...], "at": top}}: the statute's own notes on
                 that page, typed from the picture (the scan reads their 6-point type badly); the band's scanned words are
                 dropped; the notes stand at "at" (default: the band's top) in the page's line order, and are shown as
                 small notes after the paragraph they interrupt ("snote" blocks)
  figures        {book page: {"y": [top, bottom], "src": "fig/chart-1.png", "alt": ..., "caption": ...}}: a chart
                 or other picture; the words inside [top, bottom] (points from the top of the scan) are dropped and a
                 "figure" block stands in their place (build_chapter.py shows the picture; fig.py cuts it from the scan)
"""
import re, json, collections, glob, sys, statistics


def load_words(bbox_html):
    html = open(bbox_html).read()
    pages = re.findall(r"<page width=\"[\d.]+\" height=\"[\d.]+\">(.*?)</page>", html, re.S)
    out = []
    for pi, pg in enumerate(pages):
        ws = []
        for m in re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', pg):
            t = m.group(5).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&apos;", "'")
            x0, y0, x1, y1 = map(float, m.group(1, 2, 3, 4))
            ws.append(dict(x=x0, x1=x1, y=y0, y1=y1, h=y1 - y0, c=(y0 + y1) / 2, t=t))
        out.append(ws)
    return out


def cls(h):
    if h >= 13: return "title"
    if h >= 11.0: return "head"
    if h >= 9.8: return "body"
    if h >= 8.2: return "small"      # see-also lines, forms
    if h >= 7.45: return "intro"     # 8.5pt intro text on the first pages
    if h >= 6.4: return "fn"
    if h >= 5.2: return "mark"
    return "fnnum"


def lines_of(ws):
    # A footnote number printed as a raised full-size number (e.g. "39", "8 6") sits 3-4 points above its line.
    # Such number-only words join their line in a second pass, so they cannot start a line of their own.
    def num(w): return re.fullmatch(r"\d{1,3}°?", w["t"]) is not None
    big = sorted([w for w in ws if cls(w["h"]) not in ("mark", "fnnum") and not num(w)], key=lambda w: (w["c"], w["x"]))
    lines = []
    for w in big:
        if lines and abs(lines[-1]["c"] - w["c"]) < 3.4:
            lines[-1]["ws"].append(w)
        else:
            lines.append(dict(c=w["c"], ws=[w]))
    for w in sorted([w for w in ws if cls(w["h"]) not in ("mark", "fnnum") and num(w)], key=lambda w: (w["c"], w["x"])):
        best = None
        for l in lines:
            d = abs(statistics.median(x["c"] for x in l["ws"]) - w["c"])
            if best is None or d < best[0]: best = (d, l)
        if best and best[0] < 4.6:
            best[1]["ws"].append(w)
        else:
            lines.append(dict(c=w["c"], ws=[w]))
    lines.sort(key=lambda l: statistics.median(x["c"] for x in l["ws"]))
    for l in lines:
        ks = [cls(w["h"]) for w in l["ws"] if len(w["t"]) > 2] or [cls(w["h"]) for w in l["ws"]]
        l["k"] = collections.Counter(ks).most_common(1)[0][0]
        hs = [w["h"] for w in l["ws"] if len(w["t"]) > 2] or [w["h"] for w in l["ws"]]
        l["h"] = statistics.median(hs)
    smalls = [w for w in ws if cls(w["h"]) in ("mark", "fnnum")]
    for w in smalls:
        best = None
        for l in lines:
            y0 = min(x["y"] for x in l["ws"]); y1 = max(x["y1"] for x in l["ws"])
            if y0 - 7 <= w["c"] <= y1 + 2:
                d = abs(w["c"] - (y0 + y1) / 2)
                if best is None or d < best[0]: best = (d, l)
        if best: best[1]["ws"].append(dict(w, small=True))
    for l in lines:
        l["ws"].sort(key=lambda w: w["x"])
        l["x"] = l["ws"][0]["x"]
        l["x1"] = max(w["x1"] for w in l["ws"])
        l["text"] = " ".join(w["t"] for w in l["ws"])
    return lines


def furniture(l, bookp, cfg):
    """Running heads, page numbers and 'Continued' lines."""
    t = l["text"].strip()
    if t == "Continued" or t == str(bookp): return True
    if l["k"] == "title" or l["c"] >= 175: return False
    if "SENATE PROCEDURE" in t: return True
    rh = cfg.get("running_head")
    if rh:
        t2 = re.sub(r"\s+", " ", t)
        for h in ([rh] if isinstance(rh, str) else rh):      # a list: some pages carry another head (p. 143: "AMENDMENTS IN DISAGREEMENT")
            if t2 in (f"{h} {bookp}", f"{bookp} {h}", h): return True
        return False
    # the rule used for Unanimous Consent Agreements (pages 1311-1369)
    return re.search(r"UNANIMOUS CONSENT AGREEMENTS$|^\d{3,4}$|^\d{3,4} |\d{3,4}$", t) is not None


def heading_like(t):
    """A centred line of the quoted Budget Act: a heading in capitals ("TITLE II-CONGRESSIONAL BUDGET OFFICE") or a row of stars."""
    t = t.strip()
    if re.fullmatch(r"[*\s]+", t): return True
    if t.startswith("("): return False
    letters = [c for c in t if c.isalpha()]
    return bool(letters) and sum(c.isupper() for c in letters) >= 0.8 * len(letters)


def statute_note_pages(cfg):
    """{book page: True or [top, bottom]} from config statute_notes ("507-585": true, "586": [585, 633])."""
    out = {}
    for k, v in (cfg or {}).get("statute_notes", {}).items():
        a, _, b = str(k).partition("-")
        for p in range(int(a), int(b or a) + 1): out[p] = v
    return out


SUP = str.maketrans("0123456789", "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079")


def build(bbox_html, first_page_no, cfg=None):
    cfg = cfg or {}
    sub_h = cfg.get("subhead_h")
    label_re = re.compile(cfg["label_re"]) if cfg.get("label_re") else None
    force = cfg.get("force", {})
    see_rule = cfg.get("see_rule", "starts")
    sub_kinds = tuple(cfg.get("subhead_kinds", ["small"]))
    restyle = {int(k): v for k, v in cfg.get("restyle", {}).items()}
    figs = {int(k): v for k, v in cfg.get("figures", {}).items()}
    pages = load_words(bbox_html)
    for bp, edits in cfg.get("word_fixes", {}).items():           # words the scan lost or garbled, fixed before lines are built
        ws = pages[int(bp) - first_page_no]
        for e in edits:
            old, new, x = e[0], e[1], (e[2] if len(e) > 2 else None)
            if old == "+":                                         # ["+", text, left, top, height]: a printed line the scan's text left out
                for k, t in enumerate(new.split()):
                    ws.append(dict(x=x + k * 0.1, x1=x + k * 0.1 + 1, y=e[3], y1=e[3] + e[4], h=e[4], c=e[3] + e[4] / 2, t=t))
                continue
            hits =[w for w in ws if w["t"] == old and (len(e) < 4 or e[3] is None or abs(w["y"] - e[3]) < 2)]
            if not hits: raise SystemExit("word_fixes: %r not found on p. %s" % (old, bp))
            if len(hits) > 1: print("word_fixes: %r is on p. %s %d times; the first is fixed (give its top as a 4th item)" % (old, bp, len(hits)))
            w = hits[0]; i = ws.index(w)
            if x is not None: w["x"] = x
            if len(e) > 4 and e[4]: w["y"] = w["y1"] - e[4]; w["h"] = e[4]; w["c"] = (w["y"] + w["y1"]) / 2   # 5th item: the word's true height (a footnote number glued to it made the box short)
            if not new: del ws[i]; continue
            parts = new.split()
            w["t"] = parts[0]
            for k, t in enumerate(parts[1:], 1): ws.insert(i + k, dict(w, t=t, x=w["x"] + k * 0.1))
    for bp, bands in cfg.get("shift_bands", {}).items():           # move a passage to where it is read
        for w in pages[int(bp) - first_page_no]:
            for a, b, dy in bands:
                if a <= w["y"] < b:
                    w["y"] += dy; w["y1"] += dy; w["c"] += dy; break
    snote_text = {int(k): v for k, v in cfg.get("snote_text", {}).items()}
    caps = cfg.get("statute_caps_h")          # small-capital headings of a quoted statute measure like raised marks
    if caps:
        for bp in statute_note_pages(cfg):
            for w in pages[bp - first_page_no]:
                if caps[0] <= w["h"] < caps[1] and re.search(r"[A-Za-z]{2}", w["t"]) and w["y"] < 640:
                    w["y"] = w["y1"] - 8.6; w["h"] = 8.6; w["c"] = (w["y"] + w["y1"]) / 2
    for bp, ytop in cfg.get("page_end", {}).items():               # the next chapter starts lower on this page: drop its words
        k = int(bp) - first_page_no
        pages[k] = [w for w in pages[k] if w["y"] < ytop]
    for bp, bands in cfg.get("page_cut", {}).items():              # the next chapter's words in bands of this page: drop them
        k = int(bp) - first_page_no
        pages[k] = [w for w in pages[k] if not any(a <= w["y"] < b for a, b in bands)]
    for bp, ytop in cfg.get("page_start", {}).items():             # the chapter before ends higher on this page: drop its words
        k = int(bp) - first_page_no
        pages[k] = [w for w in pages[k] if w["y"] >= ytop]
    blocks = []   # dict(type=..., page=book page, line=...)
    titles = 0
    for pi, ws in enumerate(pages):
        bookp = first_page_no + pi
        ws = [w for w in ws if w["y"] < 740]                                         # drop VerDate line
        fig = figs.get(bookp)
        if fig:                                                                      # a chart: its words are not text
            ws = [w for w in ws if not (fig["y"][0] <= (w["y"] + w["y1"]) / 2 <= fig["y"][1])]
        st = snote_text.get(bookp)
        if st:                                                                       # the statute's notes: typed, their scanned words dropped
            a, b = st["band"]
            ws = [w for w in ws if not a <= w["y"] < b]
        ls = [l for l in lines_of(ws) if not furniture(l, bookp, cfg)]
        if st:
            for i, txt in enumerate(st["notes"]):
                ls.append(dict(snote=True, c=st.get("at", st["band"][0]) + i * 0.01, k="fn", h=6.0, x=0, x1=0, text=txt,
                               ws=[dict(t=t) for t in txt.split()]))
            ls.sort(key=lambda l: l["c"])
        for l in ls:
            l["k"] = restyle.get(bookp, {}).get(l["k"], l["k"])
        # footnote-sized type with other text below it on the page is not a footnote (e.g. "(2 U.S.C. 198)" under a heading)
        last_other = max([l["c"] for l in ls if l["k"] != "fn"], default=-1)
        for l in ls:
            if l["k"] == "fn" and l["c"] < last_other: l["k"] = "small"
            if sub_h and l["k"] in sub_kinds and sub_h[0] <= l["h"] < sub_h[1]: l["k"] = "subhead"
        left = min([l["x"] for l in ls if l["k"] == "body" and not l["text"].lstrip().startswith("[")] + [161.5])   # pages of list items only: use the usual margin
        right = max([l["x1"] for l in ls if l["k"] in ("body", "small", "intro")] + [0])
        sym_centre = cfg.get("centre_rule") == "symmetric"   # Congressional Budget: the quoted Act's deep indents are not centred lines
        ileft = min((l["x"] for l in ls if l["k"] == "intro"), default=left)
        fleft = min((l["x"] for l in ls if l["k"] == "fn"), default=157)
        first = True
        see_x = None
        prev_role = None
        fig_done = not fig
        prev_text = None; sec_open = False
        for l in ls:
            if not fig_done and l["c"] > fig["y"][0]:
                blocks.append(dict(type="figure", page=bookp, fig=fig, first=first)); first = False; fig_done = True
            k, t = l["k"], l["text"].strip()
            role = force.get(t)
            if l.get("snote"):                                   # the quoted statute's own note, typed (config snote_text)
                blocks.append(dict(type="snote", page=bookp, start=True, line=l))
                continue
            if role is None and k == "fn":
                # a new footnote begins with its number; an indented line without one is a footnote's second paragraph
                starts = any(w.get("small") for w in l["ws"][:1]) or (l["x"] >= fleft + 4 and re.match(r"[\dlI]", l["ws"][0]["t"]) is not None)
                blocks.append(dict(type="fnline", page=bookp, start=starts, line=l))
                continue
            if role is None:
                if re.fullmatch(r"\[[^\]]*\]", t) and k != "fn": role = "label"
                elif label_re and label_re.fullmatch(t): role = "label"
                elif k == "title": role = "title"
                elif k == "head": role = "major" if l["x"] >= left + 25 else "topic"
                elif k == "subhead": role = "subhead"
                elif k == "small" and see_rule == "indent" and l["x"] >= left + 14: role = "see"
                elif k == "small" and see_rule == "starts" and re.match(r"See\b", t) and l["x"] >= left + 10: role = "see"
                elif k == "small" and see_rule == "starts" and prev_role == "see" and see_x is not None and l["x"] >= see_x + 4: role = "see"
                elif k == "body" and t.startswith("[") and see_rule == "indent": role = "topic"   # Unanimous Consent Agreements
                else: role = "text"
            if role == "see" and prev_role != "see": see_x = l["x"]
            prev_role = role
            if role == "see":
                blocks.append(dict(type="see", page=bookp, line=l, first=first)); first = False; continue
            if role == "title":
                titles += 1
                # the chapter's title printed over two lines ("AMENDMENTS BETWEEN" / "HOUSES") stays one title
                # (or three: "EMPLOYMENT-OUTSIDE" / "EMPLOYMENT OF SENATE" / "OFFICERS AND EMPLOYEES")
                cont = titles in (2, 3) and blocks and blocks[-1]["type"] == "title" and blocks[-1]["page"] == bookp
                blocks.append(dict(type="title" if titles == 1 or cont else "head", lvl="major", page=bookp, line=l, first=first)); first = False; continue
            if role in ("major", "topic", "subhead"):
                blocks.append(dict(type="head", lvl=role, page=bookp, line=l, first=first)); first = False; continue
            if role == "label":
                centred = l["x"] >= left + 25
                blocks.append(dict(type="label", page=bookp, line=l, centred=centred, first=first)); first = False; continue
            lf = ileft if k == "intro" else left
            style = "form" if k in ("small", "subhead", "fn") else "intro" if k == "intro" else "body"
            blocks.append(dict(type="text", page=bookp, line=l, indent=l["x"] >= lf + 6, xoff=l["x"] - lf, left=left,
                               centred=style == "form" and (l["x"] >= left + 40 and l["x1"] <= 470 if not sym_centre else
                                                            heading_like(l["text"]) and not re.match(r"[C(]\w\)", l["text"].strip()) and not (prev_text or "").rstrip().endswith(("-", "—")) and not sec_open and (l["x"] >= left + 20 and abs((l["x"] - left) - (right - l["x1"])) < 14
                                                                                    or not re.match(r"SEC\b", l["text"].strip()) and len(l["text"].split()) >= 3)),
                               style=style, first=first))
            first = False
            pt = l["text"].strip()
            # a section heading of the quoted Act run over several lines ("SEC. 606. 5-YEAR BUDGET RESOLUTIONS; ... MUST" / "CONFORM TO ...")
            sec_open = (bool(re.match(r"SEC\. \d+[A-Z]?\. (?:\([a-z]\) )?[A-Z0-9][A-Z0-9 ,;'-]{8,}$", pt)) or sec_open and heading_like(pt)) and not re.search(r"(\.|\.-|—)$", pt)
            prev_text = l["text"]
        if not fig_done:
            blocks.append(dict(type="figure", page=bookp, fig=fig, first=first))
    return blocks
