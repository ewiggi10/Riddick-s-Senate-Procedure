"""Daily-edition citations ("p. S 4213", "p. H 1291") matched directly by their wording.

The daily edition of the Record is not on govinfo for the 1980s, so each cited daily page is found in the permanent
edition: the day's Senate pages (for "S") or House pages (for "H") are searched for a phrase that must be on the cited
page, such as the number of the resolution the footnote names ("H. Con. Res. 97"). The phrase is a regular expression
from the chapter's fixes file ("daily_phrases": {cite key: {"S": regex, "H": regex}}); without one, a "Con. Res. N"
or "S. Res. N" written just before the citation in the footnote is used.

Usage: daily_direct.py <prefix>            writes riddick/<prefix>_daily_final.json
       daily_direct.py <prefix> --show KEY REGEX   lists every page of KEY's day(s) that matches REGEX (to choose a phrase)
Cite keys whose book page lacks the "S" are listed in the fixes' cite_fixes with "daily": true.

Other fixes keys used here:
  daily_phrases     a list instead of one regex gives one phrase for each of the citation's page ranges, in order
  daily_pick        {"KEY.S": page}   the page to use when the phrase is on several pages ("KEY.S.i" for the i-th range)
  daily_span        {"KEY.S": [first, last]}   the bound pages to show, when the estimate is off ("KEY.S.i" per range)
  daily_confidence  {"KEY.S": "probable"}   the match fits but could not be tied firmly to the cited page
  jrn_search        {KEY: {"S": regex, "pick": page, "span": [first, last], "days": ["YYYY-MM-DD"], "note": text}}
                    Senate Journal citations whose Journals are not on govinfo (after 1946, or a volume missing from
                    its Serial Set): the same day's Record pages are found by their wording instead (written with
                    "jrn": true). For a citation of several days, or several passages of one day, give
                    {KEY: {"pieces": [{"day": "YYYY-MM-DD", "S": regex, "pick": page, "span": [first, last]}, ...], "note": text}}:
                    one search each, all in one file.
"""
import json, re, sys, os, datetime, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import locate_all as L
from textpages import page_words, page_lines
from cites import footnote_refs

T = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(T, "..", "riddick")
CACHE = os.path.join(T, "..", "cache", "ptext")       # the same page-text cache as daily_search.py
os.makedirs(CACHE, exist_ok=True)


def page_text(url, idx):
    key = re.sub(r"\W", "_", url.split("/")[-1]) + "_%d.json" % idx
    p = os.path.join(CACHE, key)
    if os.path.exists(p): return json.load(open(p))
    lines = page_lines(page_words(url, idx))
    tmp = p + ".tmp%d" % os.getpid()
    json.dump(lines, open(tmp, "w")); os.replace(tmp, p)
    return lines


def day_granules(dates, chamber):
    """Day granules of the Senate ("S") or House ("H") proceedings for any of the dates."""
    out = []
    for d in dates:
        for v in L.candidate_volumes(d.year):
            for p in L.parts_of(v):
                if not (p["a"] - datetime.timedelta(days=3) <= d <= p["b"] + datetime.timedelta(days=3)): continue
                for g in L.day_granules(p["pkg"]):
                    if g["date"] != d: continue
                    if (chamber == "S" and g["senate"]) or (chamber == "H" and g["house"]):
                        out.append(dict(g, volume=v, part=p["pkg"]))
    seen, uniq = set(), []
    for g in out:
        if g["id"] not in seen: seen.add(g["id"]); uniq.append(g)
    return uniq


def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"­\s*", "", s))


def page_hits(g, rx):
    """Pages of granule g whose text matches rx: [(page, matched text, context)]."""
    pages = list(range(g["f"], g["l"] + 1))
    def one(p):
        txt = norm(" ".join(page_text(g["pdf"], p - g["f"])))
        m = rx.search(txt)
        if not m: return None
        a = max(0, m.start() - 90); b = min(len(txt), m.end() + 150)
        return (p, m.group(0), txt[a:b].strip(), round(m.start() / max(1, len(txt)), 2))
    with cf.ThreadPoolExecutor(8) as ex:
        res = list(ex.map(one, pages))
    return [r for r in res if r]


def refs_of(doc, fx):
    cf_ = fx.get("cite_fixes", {})
    out = {}
    for f in doc["fns"]:
        _, refs = footnote_refs(f["n"], f["text"], f.get("days", ()))
        for k, r in enumerate(refs):
            key = f"{f['n']}.{k}"
            if not r or r["kind"] != "record": continue
            if not (any(p["pfx"] for p in r["pages"]) or cf_.get(key, {}).get("daily")): continue
            before = f["text"][:f["text"].find(r["label"])][-40:]
            out[key] = dict(r, before=before)
    return out


def phrase_for(key, r, chamber, fx, i=0):
    ph = fx.get("daily_phrases", {}).get(key, {}).get(chamber)
    if isinstance(ph, list): ph = ph[min(i, len(ph) - 1)]      # one phrase for each page range of the citation, in order
    if ph: return re.compile(ph, re.I)
    m = re.search(r"\b([HS])\. (Con\. )?Res\. (\d+),\s*$", r["before"])
    if m: return re.compile(r"\b%s\.?\s*%sRes\.?\s*%s\b" % (m.group(1), r"Con\.?\s*" if m.group(2) else "", m.group(3)), re.I)
    raise SystemExit(f"{key}: no phrase for the {chamber} page; add one to daily_phrases")


def jrn_refs(doc, fx):
    js = fx.get("jrn_search", {})
    out = {}
    for f in doc["fns"]:
        _, refs = footnote_refs(f["n"], f["text"], f.get("days", ()))
        for k, r in enumerate(refs):
            key = f"{f['n']}.{k}"
            if key in js and r and r["kind"] == "journal": out[key] = r
    missing = set(js) - set(out)
    if missing: raise SystemExit(f"jrn_search keys that are not Journal citations: {sorted(missing)}")
    return out


def jrn_pieces(key, r, js):
    """The Record pages standing in for a Journal citation that is not on govinfo."""
    if "pieces" in js:          # several days, or several passages of one day: one search each
        return [pc for one in js["pieces"]
                for pc in jrn_pieces(key, dict(r, dates=[list(map(int, one["day"].split("-")))]), {k: v for k, v in one.items() if k != "day"})]
    dates = [datetime.date(*d) for d in r["dates"]] + [datetime.date.fromisoformat(x) for x in js.get("days", [])]
    rx = re.compile(js["S"], re.I)
    hits = [(g, h) for g in day_granules(dates, "S") for h in page_hits(g, rx)]
    if js.get("pick"): hits = [x for x in hits if x[1][0] == js["pick"]] or hits
    if not hits:
        print(key, "Journal stand-in NOT FOUND", rx.pattern); return []
    g, (p, txt, ctx, rpos) = hits[0]
    first, last = js.get("span") or ((p, p + 1) if rpos >= 0.5 else (p - 1, p))
    first, last = max(first, g["f"]), min(last, g["l"])
    print(key, "Journal", r["label"], "->", p, f"({first}-{last})", g["title"], "|", ctx[:150])
    return [dict(pfx="S", s_first=r["pages"][0]["first"], s_last=r["pages"][-1]["last"], match_page=p, rpos=rpos, first=first, last=last,
                 phrase=txt, context=ctx, confidence="matched", gid=g["id"], pdf=g["pdf"], gfirst=g["f"], glast=g["l"],
                 gdate=g["date"].isoformat(), gtitle=g["title"], volume=g["volume"], part=g["part"])]


def main(prefix, show=None):
    doc = json.load(open(os.path.join(R, f"{prefix}_doc.json")))
    fx = json.load(open(os.path.join(T, "fixes", f"{prefix}.json")))
    refs = refs_of(doc, fx)
    if show:
        key, rx = show
        r = refs[key]
        dates = [datetime.date(*d) for d in r["dates"]] + ([datetime.date(*r["began"])] if r.get("began") else [])
        for ch in sorted({p["pfx"] or "S" for p in r["pages"]}):
            for g in day_granules(dates, ch):
                print("==", ch, g["title"], g["f"], g["l"])
                for h in page_hits(g, re.compile(rx, re.I)): print("  p.", h[0], h[3], "|", h[2])
        return
    out = {}
    for key, r in refs.items():
        if fx.get("cite_fixes", {}).get(key, {}).get("nofile"): continue    # no passage found: shown without a page (Conferences fn 61)
        dates = [datetime.date(*d) for d in r["dates"]] + ([datetime.date(*r["began"])] if r.get("began") else [])
        pieces = []
        for i, pr in enumerate(r["pages"]):
            ch = pr["pfx"] or "S"
            rx = phrase_for(key, r, ch, fx, i)
            hits = []
            for g in day_granules(dates, ch):
                for h in page_hits(g, rx): hits.append((g, h))
            if not hits:
                print(key, ch, pr["first"], "NOT FOUND", rx.pattern); continue
            pick = fx.get("daily_pick", {}).get(f"{key}.{ch}.{i}") or fx.get("daily_pick", {}).get(f"{key}.{ch}")
            if pick: hits = [x for x in hits if x[1][0] == pick] or hits
            g, (p, txt, ctx, rpos) = hits[0]
            n = pr["last"] - pr["first"] + 1
            first, last = p, p + n - 1
            # a daily page holds about one permanent-edition page of text: add the neighbouring page on the side
            # the passage leans to, in case it runs over
            if rpos >= 0.5: last += 1
            else: first -= 1
            # config daily_span {"KEY.S" or "KEY.S.i": [first, last]} (Impeachment, 2026-12-17): the bound pages to show,
            # read by eye, when the estimate above takes in pages of other business or misses one
            span = fx.get("daily_span", {}).get(f"{key}.{ch}.{i}") or fx.get("daily_span", {}).get(f"{key}.{ch}")
            if span: first, last = span
            first, last = max(first, g["f"]), min(last, g["l"])
            conf = fx.get("daily_confidence", {}).get(f"{key}.{ch}.{i}") or fx.get("daily_confidence", {}).get(f"{key}.{ch}") or ("matched" if len(hits) == 1 or pick else "first of %d" % len(hits))
            pieces.append(dict(pfx=ch, s_first=pr["first"], s_last=pr["last"], match_page=p, rpos=rpos, first=first, last=last,
                               phrase=txt, context=ctx, confidence=conf,
                               gid=g["id"], pdf=g["pdf"], gfirst=g["f"], glast=g["l"], gdate=g["date"].isoformat(),
                               gtitle=g["title"], volume=g["volume"], part=g["part"]))
            print(key, ch, pr["first"], "->", p, f"({first}-{last})", g["title"], "|", len(hits), "hit(s):", [x[1][0] for x in hits], "|", ctx[:150])
        out[key] = dict(label=r["label"], date=datetime.date(*r["dates"][0]).isoformat(),
                        began=datetime.date(*r["began"]).isoformat() if r.get("began") else None, pieces=pieces)
    for key, r in jrn_refs(doc, fx).items():
        out[key] = dict(label=r["label"], date=datetime.date(*r["dates"][0]).isoformat(), began=None, jrn=True,
                        pieces=jrn_pieces(key, r, fx["jrn_search"][key]))
    json.dump(out, open(os.path.join(R, f"{prefix}_daily_final.json"), "w"), indent=1)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[2] == "--show": main(sys.argv[1], (sys.argv[3], sys.argv[4]))
    else: main(sys.argv[1])
