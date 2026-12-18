"""Appropriations helper: for each "Pub. Res. No. N; V Stat. P" pair of a footnote, find the granule on page P whose own printed
text carries that number (reads each candidate's PDF text). Usage: stat_match.py <doc.json> <footnote n>"""
import json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gi
d = json.load(open(sys.argv[1])); n = int(sys.argv[2])
t = [f for f in d["fns"] if f["n"] == n][0]["text"]
pairs = re.findall(r"((?:Pub\. (?:Res\. |Law )?|Private )No\. ?(\d+))[;:] (\d+) [Ss]tat\. (\d+)", t)
out = []
for label, num, v, p in pairs:
    lines = subprocess.run(["python3", os.path.join(os.path.dirname(os.path.abspath(__file__)), "stat_lookup.py"), v, p],
                           capture_output=True, text=True).stdout.splitlines()[1:]
    found = []
    for ln in lines:
        g = json.loads(ln)
        path = gi.fetch(f"https://www.govinfo.gov/content/pkg/STATUTE-{v}/pdf/{g['id']}.pdf", binary=True)
        txt = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True).stdout
        head = txt[:1500]
        ok = bool(re.search(r"(?:Resolution|Res\.|Law|Private|Public|\[)[^\n\]]{0,25}No[.,]?\s*%s\b" % num, head)) or g["pl"].endswith("-" + num)
        found.append(dict(g, ok=ok, head=re.sub(r"\s+", " ", head[:300])))
    out.append(dict(label=label, num=num, vol=v, page=p, granules=found))
    m = [g["id"] for g in found if g["ok"]]
    print(label, v, p, "->", m or "NONE")
    if not m:
        for g in found: print("    ", g["id"], g["head"][:230])
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "apr_stat_match.json"), "w"), indent=1)
