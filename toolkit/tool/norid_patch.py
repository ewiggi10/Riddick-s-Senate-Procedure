"""One-off (2026-12-15): take the PDFs of Riddick's own pages out of a published chapter, changing nothing else.

The owner: "You don't need pdfs of Riddicks." and, of the two published chapters that had them, "I would like those
removed". The live page may come from an older build of the tools than the current one, so rather than publish a fresh
build (which would also bring that build's other changes), apply to the live files only the difference that
build_chapter.RID_PDFS = False makes, measured on two builds by the same tools: A1 (with the PDFs) and A2 (without).

Usage: norid_patch.py <live folder> <A1 data.json> <A1 index.html> <A2 data.json> <A2 index.html> <out folder>
Writes <out>/data.json and <out>/index.html, and prints what changed. Stops on anything it cannot place exactly.
"""
import difflib, json, os, re, sys

live_dir, a1d, a1i, a2d, a2i, out = sys.argv[1:7]


def key(r):
    return ("fn", r["n"]) if r.get("type") == "fn" else (r.get("type"), r.get("id"))


def dump(recs):
    return "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in recs) + "\n]\n"


live_raw = open(os.path.join(live_dir, "data.json"), encoding="utf-8").read()
live = json.loads(live_raw)
assert dump(live) == live_raw, "the live data.json is not written the way dump() writes it"
A1 = {key(r): r for r in json.load(open(a1d, encoding="utf-8"))}
A2 = {key(r): r for r in json.load(open(a2d, encoding="utf-8"))}
assert len(A1) == len(json.load(open(a1d))) and len(A2) == len(json.load(open(a2d))), "duplicate keys"

new, dropped, changed, problems = [], [], [], []
for r in live:
    k = key(r)
    if k not in A1:
        problems.append(f"live record {k} is not in the build with the PDFs"); new.append(r); continue
    if k not in A2:
        if r.get("k") == "rid" or (r.get("type") == "ctx" and any("c" in p and str(p["c"]).startswith("rid-") for p in r.get("parts", []))):
            dropped.append(k); continue
        problems.append(f"record {k} goes away without the PDFs but is not a Riddick's page citation or its context"); new.append(r); continue
    if A1[k] == A2[k]:
        new.append(r); continue                    # untouched by the change: keep the live record as it is
    if r == A1[k]:
        new.append(A2[k]); changed.append(k); continue
    problems.append(f"record {k} differs between the live page and the build, and the change touches it too"); new.append(r)
added = [k for k in A2 if k not in A1]
if added: problems.append(f"records only in the build without the PDFs: {added}")

# what each changed record lost: no link to a Riddick's page may remain anywhere
left = [key(r) for r in new if '"rid-' in json.dumps(r)]
if left: problems.append(f"records still pointing at Riddick's pages: {left}")

# index.html: the same line changes, placed by exact match in the live file
L1 = open(a1i, encoding="utf-8").read().split("\n")
L2 = open(a2i, encoding="utf-8").read().split("\n")
LV = open(os.path.join(live_dir, "index.html"), encoding="utf-8").read().split("\n")
hunks = [op for op in difflib.SequenceMatcher(None, L1, L2, autojunk=False).get_opcodes() if op[0] != "equal"]
text = "\n".join(LV)
for tag, i1, i2, j1, j2 in hunks:
    if tag == "insert":
        problems.append(f"index.html: an inserted block at line {i1} needs a hand look"); continue
    old = "\n".join(L1[i1:i2]); rep = "\n".join(L2[j1:j2])
    n = text.count(old)
    if n == 1:
        text = text.replace(old, rep); continue
    if tag == "replace" and i2 - i1 == j2 - j1:
        # the live line differs elsewhere (an older build): place each change by itself, as tags and text runs with two
        # tokens of context on each side, found exactly once in the live page
        ok = True
        for a, b in zip(L1[i1:i2], L2[j1:j2]):
            ta, tb = re.findall(r"<[^>]+>|[^<]+", a), re.findall(r"<[^>]+>|[^<]+", b)
            for t, x1, x2, y1, y2 in difflib.SequenceMatcher(None, ta, tb, autojunk=False).get_opcodes():
                if t == "equal": continue
                pre, post = ta[max(0, x1 - 2):x1], ta[x2:x2 + 2]
                o = "".join(pre + ta[x1:x2] + post); r = "".join(pre + tb[y1:y2] + post)
                if text.count(o) != 1:
                    problems.append(f"index.html: line {i1 + 1}: {o!r} is found {text.count(o)} times in the live page"); ok = False; continue
                text = text.replace(o, r); print(f"   placed by itself: {o!r} -> {r!r}")
        if ok: continue
        continue
    problems.append(f"index.html: lines {i1 + 1}-{i2} of the build are found {n} times in the live page")
if "rid-" in text and 'data-c="rid-' in text: problems.append("index.html still has buttons for Riddick's pages")

print(f"data.json: {len(live)} -> {len(new)} records; dropped {len(dropped)}: {[k[1] for k in dropped]}")
print(f"data.json: changed {len(changed)}: {changed}")
print(f"index.html: {len(hunks)} changed blocks")
for tag, i1, i2, j1, j2 in hunks:
    for a, b in zip(L1[i1:i2], L2[j1:j2]):
        if a != b:
            sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
            for t, x1, x2, y1, y2 in sm.get_opcodes():
                if t != "equal": print(f"   {t}: {a[max(0, x1 - 40):x2 + 20]!r}\n      -> {b[max(0, y1 - 40):y2 + 20]!r}")
    if i2 - i1 != j2 - j1: print(f"   lines {i1 + 1}-{i2} ({i2 - i1}) -> {j2 - j1} lines")
if problems:
    print("PROBLEMS:"); [print("  ", p) for p in problems]; sys.exit(1)
os.makedirs(out, exist_ok=True)
open(os.path.join(out, "data.json"), "w", encoding="utf-8").write(dump(new))
open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(text)
print("written to", out)
