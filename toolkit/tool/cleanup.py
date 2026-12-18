"""Fix scanning errors: word corrections in the text, and a tidy-up of footnote citations."""
import re, json, collections
from vocab import load
WORDS, HYPH = load()
MON = r"(?:Jan|Feb|Mar|Apr|May|June|July|Aug|Sept|Oct|Nov|Dec)"

OF_SPLIT = r"of(the|time|those|them|this|that|these|recognition|a|an|his|her|its|their|such|which|said|any|each|all|order|debate)"

def fix_tokens(doc, fx):
    """Apply exact-token corrections and joins; split words glued to 'of'. Returns counts for review."""
    used = collections.Counter()
    tokmap = fx.get("tokens", {})
    def mapped(w):
        m = re.fullmatch(r"(.*?)([.,;:]*)", w)
        core, punct = m.group(1), m.group(2)
        if w in tokmap: return tokmap[w]
        if core in tokmap: return tokmap[core] + punct
        m = re.fullmatch(OF_SPLIT + r"([.,;:]*)", w)
        if m: return "of " + m.group(1) + m.group(2)
        return None
    for b in doc:
        toks = b["toks"]
        if fx.get("leaders"):
            # Committees (2026-12-16): a table's dot leaders ("Finance.......... 20") become one "…" between the name
            # and the number; a stray dot the scan left after the leaders goes with them
            out = []
            for t in toks:
                w = t.get("t", "")
                if t.get("pb") or "mark" in t or not w: out.append(t); continue
                m = re.fullmatch(r"(.*?[^.·\s])?[.·\s]*[.·]{3,}[.·\s]*", w)
                if m:
                    used["leaders"] += 1
                    if m.group(1): out.append(dict(t, t=m.group(1)))
                    if not (out and out[-1].get("t") == "…"): out.append(dict(t="…"))
                    continue
                if re.fullmatch(r"[.·]{1,2}", w) and out and out[-1].get("t") == "…": continue
                out.append(t)
            toks[:] = out
        # word sequences fixed only in that context, e.g. ["may", "he", "enter-"] -> ["may", "be", "enter-"]
        for a, c in fx.get("seqs", []):
            words = [j for j, t in enumerate(toks) if not t.get("pb") and "mark" not in t and t.get("t")]
            for k in range(len(words) - len(a) + 1):
                js = words[k:k + len(a)]
                if [toks[j]["t"] for j in js] == a and js[-1] - js[0] == len(a) - 1:
                    used[" ".join(a)] += 1
                    for j, w in zip(js, c): toks[j]["t"] = w
                    for j in reversed(js[len(c):]): del toks[j]
                    for w in reversed(c[len(a):]): toks.insert(js[-1] + 1, dict(t=w))
                    break
        i = 0
        while i < len(toks):
            t = toks[i]
            if t.get("pb") or "mark" in t: i += 1; continue
            for a, c in fx.get("joins", []):
                if t["t"] == a and i + 1 < len(toks) and "mark" not in toks[i + 1] and toks[i + 1].get("t", "").rstrip(".,;:") == c:
                    used[a + " " + c] += 1; t["t"] = a + toks[i + 1]["t"]; del toks[i + 1]
            new = mapped(t["t"])
            if new is not None: used[t["t"]] += 1; t["t"] = new
            m = re.fullmatch(r"(pp?\.)(\d[\d,\-–]*[.,;:]?)", t["t"])
            if m: t["t"] = m.group(1); toks.insert(i + 1, dict(t=m.group(2))); used["p./pp. spacing"] += 1
            # "21,1945," -> "21," "1945,"   and   "15-16,712-715." -> "15-16," "712-715."
            m = re.fullmatch(r"(\d{1,2},)((?:1[789]|20)\d\d[.,;:)]*)", t["t"]) or re.fullmatch(r"(\d+[-–]\d+,)(\d[\d\-–]*[.,;:]?)", t["t"])
            if m: t["t"] = m.group(1); toks.insert(i + 1, dict(t=m.group(2))); used["comma spacing"] += 1
            i += 1
        if fx.get("blanks"):
            # Impeachment (2026-12-17): a form's blank lines, which the scan reads as runs of "_", "___", "_." pieces,
            # become one "________" each, with the punctuation after it set close ("________, greeting")
            i = 0
            while i < len(toks):
                t = toks[i]
                if not t.get("pb") and "mark" not in t and re.fullmatch(r"_[_.]*", t.get("t", "")):
                    while i + 1 < len(toks) and "mark" not in toks[i + 1] and re.fullmatch(r"_[_.]*", toks[i + 1].get("t", "")):
                        del toks[i + 1]
                    t["t"] = "________"; used["blanks"] += 1
                    if i + 1 < len(toks) and re.fullmatch(r"[.,;:]+[\"”]?", toks[i + 1].get("t", "")):
                        toks[i + 1]["glued"] = True
                i += 1
    return used

def fix_fn(s):
    s = s.strip().lstrip(",.;: ")
    s = s.replace("JuIy", "July").replace("Tuly", "July").replace("JUly", "July").replace("Recard", "Record").replace("RecQrd", "Record")
    s = re.sub(r"\b([HS])\. Can\. Res\.", r"\1. Con. Res.", s)
    s = re.sub(r"\bparagraph [lI]\b", "paragraph 1", s)
    s = re.sub(r"(?<=[a-z])-{1,2}(?=see\b)", "—", s)
    s = re.sub(r"\b(%s)\.\s?[lI](?=[,\s])" % MON, r"\1. 1", s)
    s = re.sub(r"^&e\b", "See", s)
    s = re.sub(r"(?<=\d) -(?=\d)", "-", s)
    s = re.sub(r"\b(Jan|Feb|Mar|Apr|Aug|Sept|Oct|Nov|Dec)\.? I,", r"\1. 1,", s)
    s = re.sub(r"\b(Jan|Feb|Mar|Apr|Aug|Sept|Oct|Nov|Dec), (?=\d)", r"\1. ", s)
    s = re.sub(r"\b(pp?), (?=\d)", r"\1. ", s)
    s = re.sub(r"\b(Record|Journal)\. (?=pp?\.)", r"\1, ", s)
    s = re.sub(r"(\d-\d)\.? (?=Record|Journal)", r"\1, ", s)
    s = re.sub(r"\b(1[789]\d\d|20\d\d)[;]? (?=\d{2,3}-\d,)", r"\1, ", s)
    s = re.sub(r": (?=%s)" % MON, "; ", s)
    s = re.sub(r"\bSee(?=[A-Z])", "See ", s)
    s = re.sub(r"\b(%s)\.?(?=\d)" % MON, lambda m: m.group(1) + ("." if m.group(1) not in ("May", "June", "July") else "") + " ", s)
    s = re.sub(r"\b([\dlIO]{1,2})and\b", lambda m: m.group(1).translate(str.maketrans("lIO", "110")) + " and", s)
    # letters read inside numbers
    def numfix(m):
        w = m.group(0)
        if not re.search(r"\d", w) and not re.fullmatch(r"[lIOG]{2,3}", w): return w
        return w.translate(str.maketrans("lIOoG", "11000"))
    s = re.sub(r"(?<![A-Za-z])[\dlIOoG]{2,}(?![A-Za-z])", numfix, s)
    s = re.sub(r"(?<=\d-)[lI]\b", "1", s)
    # (Amendments) dashes read as dots or tildes, "Record" and months misread, then the session's period again after "l" -> "1"
    s = re.sub(r"(?<=\d) ?\.{2,4} ?(?=[\dlI])", "-", s)
    s = re.sub(r"(?<=\d)(?:~|--)(?=\d)", "-", s)
    s = re.sub(r"(?<=\d-)[lI]\b", "1", s)
    s = re.sub(r"\b(?:Tiecord|Rec'Ord|Re cord|Reconi)\b", "Record", s).replace("JournaZ", "Journal")
    s = re.sub(r"(?<![A-Za-z])~ar\.", "Mar.", s)
    # Appropriations (2026-12-16): more garbled forms of "Record" and "Journal"
    s = re.sub(r"(?<=\d-\d)\.11ecord\b", ", Record", s)
    s = re.sub(r"(?<![A-Za-z])(?:llecord|l1ecord|ltecord|&cord|Reco~d|Rec~rd)(?=[,.;]|$|\s)", "Record", s)
    s = re.sub(r"\bJourna[/:]?(?=,)", "Journal", s)
    s = re.sub(r"(?<=\d-\d)\.(?=Record\b)", ", ", s)
    s = re.sub(r"(?<=\s)\.Journal\b", "Journal", s)
    s = re.sub(r"(?<![A-Za-z])~ay\b", "May", s)
    s = re.sub(r"\b(%s)\.(?=\d)" % MON, r"\1. ", s)                       # "Mar.11, 1983"
    s = re.sub(r"\b(Journal|Record) ,", r"\1,", s)                          # "Journal , p."
    s = re.sub(r"\bpp \. (?=\d)", "pp. ", s)
    s = re.sub(r"\b(Journal|Record)\. (?=pp?\. )", r"\1, ", s)               # "Journal. p. 240" (printed so)
    s = re.sub(r"(\d{2,3}-\d); (?=Record\b|Journal\b)", r"\1, ", s)         # "71-2; Journal" (printed so; the comma lets the citation be read)
    s = re.sub(r"\b(1[89]\d\d) (\d{2,3}-\d),", r"\1, \2,", s)               # "Feb. 28, 1929 70-2," (printed so)
    s = re.sub(r"\bMaL (?=\d)", "Mar. ", s)
    s = re.sub(r"\bMdY (?=\d)", "May ", s)
    s = s.replace("Juiy", "July")
    s = re.sub(r"(\d-\d)\.? (?=Record|Journal)", r"\1, ", s)
    # date punctuation
    s = re.sub(r"(\b%s\.? \d{1,2})[.,]\s*(1[789]\d\d|20\d\d)\b" % MON, r"\1, \2", s)
    s = re.sub(r"\b(1[789]\d\d|20\d\d)[.,]\s*(\d{2,3}-\d)\b", r"\1, \2", s)
    # a space after a comma or semicolon, but not before a closing quote: "Strike Out," etc.
    s = re.sub(r",(?=\S)(?![\"”'’](?:\s|$|[.,;:)\]]))", ", ", s)
    s = re.sub(r";(?=\S)(?![\"”'’](?:\s|$|[.,;:)\]]))", "; ", s)
    s = re.sub(r"(?<=\d) ,", ",", s)
    s = re.sub(r"\bRecord; (?=pp?\.)", "Record, ", s)
    s = re.sub(r"\b(pp?)\.?\s*(?=(?:S )?\d)", r"\1. ", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()

if __name__ == "__main__":
    import sys
    d = json.load(open(sys.argv[1])); fx = json.load(open(sys.argv[2]))
    used = fix_tokens(d["doc"], fx)
    print("token fixes:", dict(used))
    # Paragraphs the layout split or joined wrongly (Committee on Ethics): "para_split" lists word sequences that start
    # a paragraph of their own inside a block; "para_join" lists the first words of blocks that continue the block before.
    def words_at(toks, i, n):
        ws = [(j, t["t"]) for j, t in enumerate(toks[i:], i) if t.get("t") and not t.get("pb") and "mark" not in t][:n]
        return ws
    for seq in fx.get("para_split", []):
        a = seq.split(); done = False
        for bi, b in enumerate(d["doc"]):
            if b["type"] != "p" or done: continue
            for i in range(1, len(b["toks"])):
                ws = words_at(b["toks"], i, len(a))
                if ws and ws[0][0] == i and [w for _, w in ws] == a:
                    nb = dict(b, toks=b["toks"][i:]); b["toks"] = b["toks"][:i]
                    d["doc"].insert(bi + 1, nb); done = True; break
        if not done: raise SystemExit("para_split not found: " + seq)
    for seq in fx.get("para_join", []):
        a = seq.split(); done = False
        for bi, b in enumerate(d["doc"]):
            if bi and b["type"] == "p" and d["doc"][bi - 1]["type"] == "p" and [w for _, w in words_at(b["toks"], 0, len(a))] == a:
                prev = d["doc"][bi - 1]["toks"]
                # a word broken by a line-end hyphen across the two blocks ("Cen-" + "tral", Committee on
                # Intelligence): join it as the layout joins hyphens inside a block
                lw = [j for j, t in enumerate(prev) if t.get("t") and not t.get("pb") and "mark" not in t]
                fw = words_at(b["toks"], 0, 1)
                if lw and fw and re.fullmatch(r"[A-Za-z]+-", prev[lw[-1]]["t"]) and re.match(r"[a-z]", fw[0][1]):
                    prev[lw[-1]] = dict(prev[lw[-1]], t=prev[lw[-1]]["t"][:-1] + fw[0][1])
                    b["toks"] = b["toks"][:fw[0][0]] + b["toks"][fw[0][0] + 1:]
                d["doc"][bi - 1]["toks"] += b["toks"]; del d["doc"][bi]; done = True; break
        if not done: raise SystemExit("para_join not found: " + seq)
    # Reorganization Plans (2026-12-17): a quoted law's section headings that para_split made paragraphs of their own
    # ("§ 906. Effective date ...") are centred as the book prints them: "centre" lists their first words
    for seq in fx.get("centre", []):
        a = seq.split(); done = False
        for b in d["doc"]:
            if b["type"] == "p" and [w for _, w in words_at(b["toks"], 0, len(a))] == a:
                b["centred"] = True; done = True
        if not done: raise SystemExit("centre not found: " + seq)
    for f in d["fns"]:
        new = fx.get("fn_text", {}).get(str(f["n"])) or fix_fn(f["text"])
        for a, c in fx.get("fn_replace", {}).get(str(f["n"]), []): new = re.sub(a, c, new)
        if new != f["text"]: f.setdefault("ocr", f["text"]); f["text"] = new
        if fx.get("day_cites", {}).get(str(f["n"])): f["days"] = fx["day_cites"][str(f["n"])]   # dates cited with no page (cites.py)
    json.dump(d, open(sys.argv[1], "w"))
