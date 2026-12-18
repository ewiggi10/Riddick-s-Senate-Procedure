"""Turn the verified S-page matches into page lists for the PDFs, with the phrase that confirmed each match."""
import json, os, re, sys, datetime
sys.path.insert(0, os.path.dirname(__file__))
import daily_map as dm
from daily_search import page_text
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick")
VOL = {"1987": "133", "1988": "134", "1989": "135", "1990": "136", "1980": "126"}
# ref key -> list of (S-page range first, last, matched bound page of first, phrase found on that page, confidence)
M = {
 "8.7":   [(4655, 4655, 10034, "except by unanimous consent", "matched")],
 "24.0":  [(10282, 10282, 20408, "amends language", "matched")],
 "42.0":  [(4434, 4434, 7814, "statute governing", "matched")],
 "47.0":  [(9830, 9831, 19721, "The amendment is in order to the un", "matched")],
 "55.0":  [(15632, 15632, 30503, "All time having expired", "matched")],
 "60.0":  [(8976, 8976, 18127, "1 has been adopted", "matched")],
 "96.0":  [(9486, 9486, 19143, "2 minutes were deducted", "matched")],
 "96.1":  [(14506, 14506, 28261, "subtracted from", "matched")],
 "96.2":  [(16250, 16250, 31840, "All of that time will be reduced", "matched")],
 "96.3":  [(10657, 10657, 20026, "16 minutes of debate", "probable")],
 "97.0":  [(6332, 6332, 11850, "the time will be appor", "matched")],
 "115.0": [(8163, 8163, 15169, "not in a timely manner", "matched")],
 "116.0": [(16830, 16830, 33464, "is no requirement", "matched")],
 "135.0": [(10578, 10578, 20966, "not preclude an amendment", "matched")],
 "169.0": [(3759, 3760, 6399, "Parliamentarian has advised the Chair", "matched")],
 "169.1": [(13281, 13281, 26086, "remainder of my time to the Senator from Wyoming", "probable")],
 "170.0": [(12436, 12436, 24716, "propriately recognized by the Chair", "matched")],
 "181.1": [(3210, 3210, 5880, "time is divided equally between the", "matched")],
 "187.1": [(14669, 14670, 27881, "notes the absence of the Senator", "matched"), (14672, 14674, 27883, "need unanimous con", "matched")],
 "195.0": [(13048, 13048, 25586, "debate is in order at 9", "matched")],
 "199.0": [(8975, 8975, 18126, "no time for debate on that", "matched")],
 "226.0": [(2772, 2772, 4678, "then had a quorum", "matched")],
 "233.0": [(5920, 5920, 11129, "aware of any germaneness issue", "matched")],
 "323.0": [(8416, 8416, 15558, "point of order is waived as a result", "matched")],
 "324.0": [(8197, 8197, 14496, "points of order are not deemed waived", "matched")],
 "332.0": [(15782, 15783, 30642, "UNANIMOUS-CONSENT AGREEMENT", "matched")],
 "333.0": [(14851, 14851, 28185, "point of order has been raised against", "matched")],
 "344.0": [(887, 887, 1437, "will be in order on that", "matched")],
 "347.0": [(4357, 4357, 7632, "motion is not de", "matched")],
 "347.1": [(11856, 11856, 23536, "no time on any motion to reconsider", "matched")],
 "374.0": [(12801, 12801, 24387, "it would run propor", "matched")],
 "376.1": [(13811, 13811, 27018, "If the Senator favors the amendment", "matched")],
 "384.0": [(15069, 15069, 29265, "balance of time has been yielded", "matched")],
}
SAME = {"171.0": "96.0", "171.1": "96.1", "171.2": "96.2", "171.3": "96.3", "172.0": "97.0", "218.1": "199.0"}
refs = {r["key"]: r for r in json.load(open(os.path.join(R, "daily_refs.json")))}
out = {}
for key, r in refs.items():
    src = SAME.get(key, key)
    d = datetime.date(*r["dates"][0]).isoformat()
    t = dm.TAB[VOL[d[:4]]][d]
    pieces = []
    for (s1, s2, B, phrase, conf) in M[src]:
        L = page_text(t["pdf"], B - t["f"]); txt = re.sub(r"\s+", " ", " ".join(L))
        norm = lambda x: re.sub(r"\s+", " ", re.sub(r"[\u00ad]\s*", "", x)).lower()
        txt = norm(txt); i = txt.find(norm(phrase))
        assert i >= 0, (key, B, phrase)
        rpos = i / max(1, len(txt))
        n = s2 - s1 + 1
        first, last = B, B + n - 1
        # a daily page holds about one bound page of text; add the neighbouring page on the side the passage leans to
        if rpos >= 0.5: last += 1
        else: first -= 1
        first, last = max(first, t["f"]), min(last, t["l"])
        quote = txt[max(0, i - 60): i + len(phrase) + 140].strip()
        pieces.append(dict(s_first=s1, s_last=s2, match_page=B, rpos=round(rpos, 2), first=first, last=last, phrase=phrase,
                           context=quote, confidence=conf))
    out[key] = dict(label=r["label"], date=d, pdf=t["pdf"], id=t["id"], gfirst=t["f"], glast=t["l"], pieces=pieces)
    print(key, d, [(p["s_first"], p["match_page"], p["rpos"], p["first"], p["last"], p["confidence"]) for p in pieces])
json.dump(out, open(os.path.join(R, "daily_final.json"), "w"), indent=1)
