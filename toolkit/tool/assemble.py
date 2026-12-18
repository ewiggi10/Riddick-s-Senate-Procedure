"""Turn classified lines into headings, paragraphs and footnotes, and place footnote markers."""
import re, json, sys, collections
from chapter import build, statute_note_pages, SUP
from vocab import load
WORDS, HYPH = load()
DIG = {"0": "0OoGD", "1": "1lIi!", "2": "2Z", "3": "3", "4": "4", "5": "5Ss", "6": "6GBs", "7": "7", "8": "8SBs", "9": "9g"}
NUMCH = "0-9lIiOoGDSsZgB!"

def join_word(prev, nxt):
    """prev ends with '-' at a line end; decide how to join with nxt."""
    a = prev[:-1]; m = re.match(r"([A-Za-z]+)(.*)", nxt)
    if not m or not re.search(r"[A-Za-z]$", a): return prev + nxt
    head = re.search(r"([A-Za-z]+)$", a).group(1)
    joined = (head + m.group(1)).lower(); hy = (head + "-" + m.group(1)).lower()
    if WORDS.get(joined, 0) >= 1: return a + nxt
    if HYPH.get(hy, 0) >= 1: return prev + nxt
    return a + nxt

def tokens_of_line(line):
    out = []
    for w in line["ws"]:
        t = w["t"]
        if w.get("small"):
            out.append(dict(t=t, small=True)); continue
        m = re.match(r"^(.*?[A-Za-z.,;:)\]'\"”])(\d{1,3})$", t)
        m2 = re.match(r"^(.*?[a-z][.,;:)\]'\"”])([" + NUMCH + r"]{1,3})$", t)
        if m2 and not re.search(r"\d", m2.group(1)) and re.search(r"\d", m2.group(2)):
            out.append(dict(t=m2.group(1))); out.append(dict(t=m2.group(2), glued=True))
        elif m and not re.search(r"\d", m.group(1)):
            out.append(dict(t=m.group(1))); out.append(dict(t=m.group(2), glued=True))
        elif m2 and not re.search(r"\d", m2.group(1)) and nxt_is_num(line["ws"], w):
            out.append(dict(t=m2.group(1))); out.append(dict(t=m2.group(2), glued=True))
        else:
            out.append(dict(t=t))
    return out

def nxt_is_num(ws, w):
    i = ws.index(w)
    return i + 1 < len(ws) and re.fullmatch(r"\d{1,2}[.,;:]?", ws[i + 1]["t"]) is not None

def assemble(bbox, first_page, cfg=None):
    blocks = build(bbox, first_page, cfg)
    doc, fns = [], []
    cur = None; last_page = None; prev_line = None
    rights = {}
    for b in blocks:
        if b["type"] == "text" and b["style"] == "form":
            rights[b["page"]] = max(rights.get(b["page"], 0), b["line"]["x1"])
    pending_figs = []        # a chart waits until the paragraph it interrupts has ended
    pending_notes = []       # so does a quoted statute's own note (config statute_notes)
    snote_pages = statute_note_pages(cfg)
    def flush():
        nonlocal cur
        if cur: doc.append(cur); cur = None
        while pending_figs: doc.append(pending_figs.pop(0))
        while pending_notes: doc.append(pending_notes.pop(0))
    for b in blocks:
        typ = b["type"]
        if typ == "figure":
            pending_figs.append(dict(type="figure", page=b["page"], fig=b["fig"], toks=[], raw=""))
            if not cur: flush()
            continue
        if typ == "snote":
            l = b["line"]; toks = tokens_of_line(l)
            if b["start"]:
                lead = ""
                while toks and (toks[0].get("small") or re.fullmatch(r"[\dlI]{1,3}|[•*]", toks[0]["t"])) and len(lead) < 3:
                    lead += toks.pop(0)["t"]
                lead = re.sub(r"[lI]", "1", lead).translate(SUP)
                if toks: toks[0] = dict(toks[0], t=lead + toks[0]["t"])
                note = dict(type="p", style="form", note=True, toks=toks, raw=l["text"])
                if b["page"] != last_page:
                    note["toks"] = [dict(t="⟦pb:%d⟧" % b["page"], pb=b["page"])] + note["toks"]; last_page = b["page"]
                pending_notes.append(note)
            else:
                tgt = pending_notes[-1] if pending_notes else next(x for x in reversed(doc) if x.get("note"))
                tgt["toks"] += toks; tgt["raw"] += " " + l["text"]
            if not cur: flush()
            continue
        if typ == "fnline":
            l = b["line"]; toks = tokens_of_line(l)
            numtok = []
            while toks and (toks[0].get("small") or (b["start"] and re.fullmatch(r"[\dlI]{1,3}", toks[0]["t"]) and not fns_started_text(toks))):
                numtok.append(toks.pop(0)["t"])
            text = " ".join(t["t"] for t in toks)
            if b["start"] or not fns:
                fns.append(dict(n=len(fns) + 1, page=b["page"], ocrnum="".join(numtok), text=text))
            else:
                prev = fns[-1]["text"]
                fns[-1]["text"] = join_word(prev, text) if prev.endswith("-") else (prev + " " + text)
            continue
        if b["page"] != last_page:
            pb = dict(t="⟦pb:%d⟧" % b["page"], pb=b["page"])
            last_page = b["page"]
        else:
            pb = None
        l = b["line"]; toks = tokens_of_line(l)
        sn = snote_pages.get(b["page"])
        if sn and (sn is True or l["c"] < sn[1]):
            # a note reference in the quoted statute's text: a raised figure, set as a superscript after its word
            for t in toks:
                if t.get("small") and re.fullmatch(r"\d{1,2}|[•*]", t["t"]):
                    t["t"] = t["t"].translate(SUP); t["glued"] = True; del t["small"]
        if pb: toks = [pb] + toks
        if typ in ("head", "title"):
            lvl = b.get("lvl")
            if cur and cur["type"] == typ and cur.get("lvl") == lvl and not re.search(r"[:\]]$", cur["raw"].rstrip()) \
                    and l["text"].strip() not in (cfg or {}).get("head_break", []):   # config head_break: this line starts a new heading (Conferences p. 471)
                cur["toks"] += toks; cur["raw"] += " " + l["text"]; continue
            flush(); cur = dict(type=typ, toks=toks, raw=l["text"])
            if lvl: cur["lvl"] = lvl
            continue
        if typ == "label":
            # a bracketed label printed over two lines, e.g. "[Bills and Resolutions-Amendment and" / "Commitment of]"
            if not cur and doc and doc[-1]["type"] == "label" and doc[-1]["raw"].lstrip().startswith("[") and not doc[-1]["raw"].rstrip().endswith("]"):
                doc[-1]["toks"] += toks; doc[-1]["raw"] += " " + l["text"]; prev_line = l; continue
            flush(); doc.append(dict(type="label", toks=toks, raw=l["text"], centred=b["centred"])); prev_line = l; continue
        if typ == "see":
            if cur and cur["type"] == "see":
                cur["toks"] += toks; cur["raw"] += " " + l["text"]; continue
            flush(); cur = dict(type="see", toks=toks, raw=l["text"]); continue
        # body text
        if cur and cur["type"] == "head" and cur["raw"].lstrip().startswith("[") and not cur["raw"].rstrip().endswith("]"):
            cur["toks"] += toks; cur["raw"] += " " + l["text"]; continue
        style = b["style"]
        if style == "form":
            t = l["text"].lstrip()
            same = cur is not None and cur["type"] == "p" and cur["style"] == "form"
            if same and b["centred"] and cur.get("centred") and prev_line is not None and b["page"] == cur.get("cpage") \
                    and 0 < l["c"] - prev_line["c"] < 11 and (cfg or {}).get("centre_rule") == "symmetric":
                newpara = False          # a centred heading of the quoted Act printed over two lines (Congressional Budget p. 550)
            elif not same or b["centred"] or cur.get("centred"):
                newpara = True
            else:
                enum = re.match(r"\((?:\d{1,2}|[a-z])\)(?:\(\d{1,2}\))?\s", t) is not None   # "(b)(1) It shall ..." (Committee on Aging, S. Res. 4)
                if (cfg or {}).get("centre_rule") == "symmetric":   # the quoted Budget Act: "(ii)", "(iv)", "(II)", "(A)(i)" items too
                    enum = re.match(r"[(C][\dlIivxA-Za-z]{1,4}\)(?:\([\dlivxA-Za-z]{1,4}\))*\s", t) is not None
                upper = re.match(r"[\"“(]?[A-Z]", t) is not None
                short = prev_line is not None and prev_line["x1"] < rights.get(b["page"], 999) - 25
                ended = re.search(r"[.:;,—\-][\"”’]?$", cur["raw"].rstrip()) is not None
                moved = prev_line is not None and abs(l["x"] - prev_line["x"]) >= 3
                numbered = re.match(r"\d{1,2}\.\s+(?:\([a-z]\)\s+)?[A-Z]", t) is not None and (short or ended)   # "2. The Presiding Officer ..." (Appeals, Rule XX); "6. (a) The supervisor ..." (Campaign Expenditures, Rule XLI)
                if enum and not (short or ended or moved): enum = False   # "(d) of rule XXVII ..." continuing a full line (Committee on Aging p. 336)
                newpara = enum or numbered or (upper and (short or (moved and ended)))
            if newpara:
                flush(); cur = dict(type="p", style=style, toks=toks, raw=l["text"])
                if b["centred"]: cur["centred"] = True; cur["cpage"] = b["page"]
            else:
                cur["toks"] += toks; cur["raw"] += " " + l["text"]
            prev_line = l
            continue
        dash = re.match(r"^[-—–]\s*[a-z]", l["text"].lstrip()) is not None
        # a lettered item printed with a hanging indent (Amendments Between Houses: "a. A motion to refer ..." with its
        # next lines further in): one paragraph, shown as an item
        letter = re.match(r"^[a-z]\.\s", l["text"].lstrip()) is not None and b["xoff"] >= 14
        cont_item = cur is not None and cur.get("item") and b["xoff"] >= cur.get("item_x", 0) + 14
        newpara = (not cur) or cur["type"] != "p" or cur["style"] != style or dash or letter or (b["indent"] and not cont_item)
        if newpara:
            flush(); cur = dict(type="p", style=style, toks=toks, raw=l["text"])
            if dash or letter: cur["item"] = True
            if letter: cur["item_x"] = round(b["xoff"], 1)
        else:
            cur["toks"] += toks; cur["raw"] += " " + l["text"]
        prev_line = l
    flush()
    return doc, fns


def fns_started_text(toks):
    return False

def text_of(toks):
    """Join tokens into text, handling line-break hyphens (tokens keep their order)."""
    s = ""
    for t in toks:
        w = t["t"]
        if t.get("pb"): s += w; continue
        if not s: s = w; continue
        if s.endswith("-") and re.match(r"[a-z]", w) and not s.endswith(" -"):
            s = s[:len(s) - len(re.search(r"(\S+)$", s).group(1))] + join_word(re.search(r"(\S+)$", s).group(1), w)
        elif t.get("glued"):
            s += w
        else:
            s += ("" if s.endswith("⟧") and False else " ") + w
    return s

def place_markers(doc, fns, manual=frozenset()):
    """Find each footnote's number in the body text, page by page, in order."""
    stream = []  # (block index, token index)
    for bi, b in enumerate(doc):
        if b["type"] != "p": 
            for ti, t in enumerate(b["toks"]):
                if t.get("pb"): stream.append((bi, ti))
            continue
        for ti, t in enumerate(b["toks"]): stream.append((bi, ti))
    # page of each stream position
    page_at, page = [], None
    for bi, ti in stream:
        t = doc[bi]["toks"][ti]
        if t.get("pb"): page = t["pb"]
        page_at.append(page)
    def numish(t):
        x = t["t"].strip(".,;:)")
        return x if re.fullmatch(r"[" + NUMCH + r"]{1,3}", x) else None
    def digits_match(s, n):
        n = str(n)
        if len(s) != len(n): return False
        return all(c in DIG[d] for c, d in zip(s, n))
    pos, missing = 0, []
    for f in fns:
        n, fpage = f["n"], f["page"]
        if n in manual:
            # a marker on a heading is not in the text stream: the search goes on from where it was
            pos = next((i + 1 for i, (bi, ti) in enumerate(stream) if doc[bi]["toks"][ti].get("mark") == n), pos)
            continue
        start = pos
        while start < len(stream) and page_at[start] is not None and page_at[start] < fpage: start += 1
        cands = []
        j = start
        while j < len(stream) and (page_at[j] is None or page_at[j] <= fpage):
            bi, ti = stream[j]; t = doc[bi]["toks"][ti]
            if numish(t) is not None and not t.get("used"):
                for k in (1, 2, 3):
                    seq = [stream[j + q] for q in range(k) if j + q < len(stream)]
                    if len(seq) < k or any(s[0] != bi for s in seq): break
                    ts = [doc[s[0]]["toks"][s[1]] for s in seq]
                    if any(numish(x) is None for x in ts): break
                    if digits_match("".join(numish(x) for x in ts), n):
                        prev = doc[bi]["toks"][ti - 1]["t"] if ti > 0 else ""
                        nxt = doc[bi]["toks"][seq[-1][1] + 1]["t"] if seq[-1][1] + 1 < len(doc[bi]["toks"]) else ""
                        small = any(x.get("small") or x.get("glued") for x in ts)
                        if not small and not re.search(r"\d", "".join(numish(x) for x in ts)): break
                        ok = small or (not re.match(r"^\d", nxt) and not re.search(r"(Rule|rule|section|sec\.|paragraph|No\.|p\.|pp\.|of|than|to)$", prev))
                        if ok: cands.append((0 if small else 1, j, seq))
                        break
            j += 1
        if not cands:
            missing.append((n, fpage)); continue
        cands.sort(key=lambda c: (c[0], c[1]))
        # prefer the earliest candidate; small ones win only if they come before the next body candidate
        best = min(cands, key=lambda c: c[1])
        smalls = [c for c in cands if c[0] == 0]
        if smalls and best[0] == 1 and smalls[0][1] - best[1] < 40: best = smalls[0]
        _, j, seq = best
        first = doc[seq[0][0]]["toks"][seq[0][1]]
        first["mark"] = n; first["t"] = ""
        for s in seq[1:]:
            t = doc[s[0]]["toks"][s[1]]; t["t"] = ""; t["used"] = True
        first["used"] = True
        pos = j + len(seq)
    return missing

def manual_markers(doc, fixfile):
    """Hand-placed markers (scan dropped or garbled the number). Returns the set placed."""
    fx = json.load(open(fixfile)) if fixfile else {}
    placed = set()
    for n, m in fx.get("markers", {}).items():
        n = int(n); page = None; done = False
        for b in doc:
            for ti, t in enumerate(b["toks"]):
                if t.get("pb"): page = t["pb"]; continue
                if page != m["page"] or done: continue
                if m.get("head"):
                    # a footnote number printed on a heading ("Rule XXXIV 1", Committee on Ethics): only that heading
                    if b["type"] != "head" or not b["raw"].lstrip().startswith(m["head"]): continue
                elif b["type"] != "p": continue
                rep = m.get("replace")
                if isinstance(rep, list):          # several scanned pieces of one number, e.g. ["11", "°"] for 110
                    seq = b["toks"][ti:ti + len(rep)]
                    if [x["t"] for x in seq] == rep:
                        for x in seq[1:]: x["t"] = ""; x["used"] = True
                        t["t"] = ""; t["mark"] = n; t["used"] = True; done = True
                elif rep is not None and t["t"] == rep:
                    t["t"] = ""; t["mark"] = n; t["used"] = True; done = True
                elif "after" in m:
                    words = m["after"].split()
                    seg = [x["t"] for x in b["toks"][max(0, ti - len(words) + 1): ti + 1]]
                    if seg == words:
                        b["toks"].insert(ti + 1, dict(t="", mark=n, used=True)); done = True
            if done: break
        if not done: raise SystemExit("manual marker %d not placed" % n)
        placed.add(n)
    return placed

def apply_fixes(fns, fixfile):
    fx = json.load(open(fixfile)) if fixfile else {}
    pages = {int(p): v for p, v in fx.get("footnote_pages", {}).items()}
    out, done = [], set()
    def emit_fixed(p):
        for n, t in pages[p]: out.append(dict(n=n, page=p, ocrnum=str(n), text=t, fixed=True))
        done.add(p)
    for f in fns:
        for p in sorted(pages):
            if p not in done and p <= f["page"]: emit_fixed(p)
        if f["page"] in pages: continue
        out.append(f)
    for p in sorted(pages):
        if p not in done: emit_fixed(p)
    n = 0
    for f in out:
        if f.get("fixed"): n = f["n"]
        else: n += 1; f["n"] = n
    return out

if __name__ == "__main__":
    cfg = json.load(open(sys.argv[4])).get("config") if len(sys.argv) > 4 else None
    doc, fns = assemble(sys.argv[1], int(sys.argv[2]), cfg)
    fns = apply_fixes(fns, sys.argv[4] if len(sys.argv) > 4 else None)
    manual = manual_markers(doc, sys.argv[4] if len(sys.argv) > 4 else None)
    missing = place_markers(doc, fns, manual)
    print("blocks", collections.Counter(b["type"] for b in doc), "footnotes", len(fns))
    bad = [(f["n"], f["ocrnum"]) for f in fns if f["ocrnum"] and re.sub(r"\D", "", f["ocrnum"].replace("l", "1").replace("I", "1")) != str(f["n"])]
    print("footnote number mismatches (ours vs scan):", bad[:40], len(bad))
    print("markers not found:", missing)
    json.dump(dict(doc=doc, fns=fns), open(sys.argv[3], "w"))
