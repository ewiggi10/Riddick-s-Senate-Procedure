"""Review helper: words in a chapter's text (not footnotes) that look like scanning errors: odd characters,
or words the rest of the book never uses.  Usage: oddwords.py <prefix> [max count in book, default 2]"""
import json, re, sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vocab import load
from assemble import text_of
WORDS, HYPH = load()
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick")
d = json.load(open(os.path.join(R, sys.argv[1] + "_doc.json")))
lim = int(sys.argv[2]) if len(sys.argv) > 2 else 2
from assemble import join_word
seen = collections.OrderedDict()
page = None
for b in d["doc"]:
    items = []                                   # words with line-break hyphens joined, as build_chapter.py does
    for t in b["toks"]:
        if t.get("pb"): page = t["pb"]; continue
        w = t.get("t") or ""
        if not w or "mark" in t: continue
        if items and items[-1][0].endswith("-") and not items[-1][0].endswith("--") and len(items[-1][0]) > 1 and re.match(r"[a-z]", w):
            items[-1] = (join_word(items[-1][0], w), items[-1][1]); continue
        items.append((w, page))
    for w, page in items:
        core = w.strip(".,;:()[]\"'!?“”’‘—-")
        if not core: continue
        odd = re.search(r"[^A-Za-z0-9.,;:()\[\]\"'!?“”’‘—\-/&§%$]", w) or re.search(r"[a-z][A-Z]|[A-Za-z]\d|\d[a-z]", core)
        parts = [p for p in re.split(r"[-—/]", core.lower()) if p]
        rare = any(WORDS.get(p, 0) <= lim and not p.isdigit() for p in parts)
        if odd or rare:
            seen.setdefault(w, []).append(page)
for w, ps in seen.items():
    print(f"{w!r} {ps[:6]}")
print(len(seen), "odd words")
