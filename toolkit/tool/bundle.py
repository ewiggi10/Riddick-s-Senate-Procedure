"""Pack a finished chapter's working files into one JSON file, or unpack one (Committees, 2026-12-16).

The toolkit artifact may hold at most 512 files and refuses archives (.tar.gz, .zip), so the working files of finished
chapters are kept as one text file each: riddick/bundles/<prefix>_working_files.json = {"riddick/<name>": text, ...}.

Usage (from $W/tool):
  python3 bundle.py pack <prefix> [<prefix> ...]     writes riddick/bundles/<prefix>_working_files.json from riddick/<prefix>_*
  python3 bundle.py unpack [<prefix> ...]            writes the files back under riddick/ (all bundles if none named)
  python3 bundle.py packmany <name> <prefix> ...     (2026-12-17) several small chapters in ONE file,
                                                     riddick/bundles/<name>_working_files.json, to save toolkit files;
                                                     "unpack <prefix>" finds a chapter inside it too
"""
import glob, json, os, sys
W = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
B = os.path.join(W, "riddick", "bundles")
cmd, pres = sys.argv[1], sys.argv[2:]
if cmd == "pack":
    os.makedirs(B, exist_ok=True)
    for p in pres:
        fs = sorted(glob.glob(os.path.join(W, "riddick", p + "_*")))
        d = {os.path.relpath(f, W): open(f, encoding="utf-8").read() for f in fs}
        json.dump(d, open(os.path.join(B, p + "_working_files.json"), "w", encoding="utf-8"), ensure_ascii=False)
        print(p, len(d), "files")
elif cmd == "packmany":
    os.makedirs(B, exist_ok=True)
    d = {}
    for p in pres[1:]:
        fs = sorted(glob.glob(os.path.join(W, "riddick", p + "_*")))
        if not fs: sys.exit(f"no working files for {p}")
        d.update({os.path.relpath(f, W): open(f, encoding="utf-8").read() for f in fs})
        print(p, len(fs), "files")
    json.dump(d, open(os.path.join(B, pres[0] + "_working_files.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(pres[0], len(d), "files in all")
elif cmd == "unpack":
    for f in sorted(glob.glob(os.path.join(B, "*_working_files.json"))):
        d = json.load(open(f, encoding="utf-8"))
        if pres:      # a chapter's own bundle, or its files inside a shared one (packmany)
            d = {rel: t for rel, t in d.items() if os.path.basename(rel).split("_")[0] in pres}
        if not d: continue
        for rel, text in d.items():
            open(os.path.join(W, rel), "w", encoding="utf-8").write(text)
        print(os.path.basename(f), len(d), "files")
else:
    sys.exit(__doc__)
