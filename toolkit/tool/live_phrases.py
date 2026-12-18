"""When redoing a chapter whose daily-edition matches were made by the older chain (Unanimous Consent), find a
daily_phrases entry for each daily cite that finds exactly the page the published page matched.

The published data.json records each match as a check: "The footnote's subject matches the text on p. X: “…quote…”".
For every range of a daily cite this tries 5-, 4-, 6- and 3-word windows of that quote (skipping its first word,
which is often cut) and keeps the first one that hits exactly [X] among the day's Senate pages.

Usage:  python3 live_phrases.py <prefix> <published data.json> <out.json>
        e.g. python3 live_phrases.py uca ../../uca_live/data.json ../riddick/uca_phrases.json   (about 25 minutes)
Then copy its "phrases" into fixes/<prefix>.json as daily_phrases ({key: {"S": regex or [regex per range]}}),
run daily_direct.py and check every cite shows the same pages as the published page. "miss" lists any it could not do.
"""
import json, re, sys, os, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import daily_direct as D

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P, LIVE, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
live = {c['id']: c for c in json.load(open(LIVE)) if c['type'] == 'cite'}
doc = json.load(open(f'{W}/riddick/{P}_doc.json'))
fx = json.load(open(f'{W}/tool/fixes/{P}.json'))
refs = D.refs_of(doc, fx)
out, miss = {}, {}
for key, r in sorted(refs.items(), key=lambda x: [float(t) for t in x[0].split('.')]):
    c = live.get(key)
    if not c:
        miss[key] = 'not in the published page'; continue
    quotes = [re.search(r'on p\. (\d+): “…(.*)…”', x['t']) for x in c['checks'] if 'matches the text on p.' in x['t']]
    quotes = [(int(m.group(1)), m.group(2)) for m in quotes if m]
    dates = [datetime.date(*d) for d in r['dates']] + ([datetime.date(*r['began'])] if r.get('began') else [])
    grans = D.day_granules(dates, 'S')
    phrases = []
    for i, pr in enumerate(r['pages']):
        if i >= len(quotes):
            miss[key] = f'no published quote for range {i}'; break
        want, q = quotes[i]
        words = [w.strip('.,') for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9'.,]*", q)]
        found = None
        for n in (5, 4, 6, 3):
            for s in range(1, len(words) - n):
                ws = words[s:s + n]
                if sum(len(w) for w in ws) < 14 or any(len(w) < 2 for w in ws): continue
                pat = r'\b' + r'\W+'.join(re.escape(w) for w in ws) + r'\b'
                hits = [h[0] for g in grans for h in D.page_hits(g, re.compile(pat, re.I))]
                if hits == [want]:
                    found = pat; break
            if found: break
        if not found:
            miss[key] = f'no unique phrase for range {i} (want p. {want})'; break
        phrases.append(found)
        print(key, i, want, '<-', found, flush=True)
    else:
        out[key] = phrases
json.dump(dict(phrases=out, miss=miss), open(OUT, 'w'), indent=1)
print('found', len(out), 'missed', miss)
