"""Word list from the whole book, used to decide line-break hyphens and spot scanning errors."""
import re, glob, collections, json, os
R = os.path.join(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")), "riddick")
P = os.path.join(R, "vocab.json")
def build():
    words, hyph = collections.Counter(), collections.Counter()
    for f in glob.glob(os.path.join(R, "alltxt", "*.txt")):
        for line in open(f, errors="replace"):
            toks = line.split()
            for i, t in enumerate(toks):
                w = t.strip(".,;:()[]\"'!?").lower()
                if not w: continue
                if i == len(toks) - 1 and w.endswith("-"): continue      # line-end break, not evidence
                if "-" in w.strip("-"): hyph[w] += 1
                for part in re.split(r"[-—]", w):
                    if part: words[part] += 1
    json.dump(dict(words=words, hyph=hyph), open(P, "w"))
def load():
    if not os.path.exists(P): build()
    d = json.load(open(P)); return collections.Counter(d["words"]), collections.Counter(d["hyph"])
