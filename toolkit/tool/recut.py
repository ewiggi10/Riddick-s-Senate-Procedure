"""Cut every cited Record and Journal page again, from the chapter's results (same pages, same order), as govinfo gives them.

Usage: python3 recut.py <chapter> <site folder> [workers]   e.g. recut.py amd $SITE 8
Reads riddick/<chapter>_cut_results*.json and <chapter>_journal_results.json; writes $SITE/rec/ and $SITE/jrn/.
A file already there is kept, so a stopped run can simply be started again (delete the folders for a fresh cut).
"""
import io, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, W + '/tool')
from cut_all import cut_granule_pages
from pypdf import PdfReader, PdfWriter
P, OUT = sys.argv[1], sys.argv[2]
R = W + '/riddick/'
work = []                                             # (file, [(url, idx), ...])
for rf in (f'{P}_cut_results.json', f'{P}_cut_results_daily.json'):
    if not os.path.exists(R + rf): continue
    for r in json.load(open(R + rf)):
        urls = json.loads(r['key'])
        assert len(urls) == len(r['pages']), r['key']
        work.append((r['file'], [(u, rp['idx']) for (u, _), rp in zip(urls, r['pages'])]))
jr = json.load(open(R + f'{P}_journal_results.json'))
seen = set()
for k, v in jr.items():
    if isinstance(v, dict) and 'file' in v and v['file'] not in seen:
        seen.add(v['file']); work.append((v['file'], [(v['pdf'], p['idx']) for p in v['pages']]))
print(len(work), 'files to cut', flush=True)

def one(item):
    f, pages = item
    path = os.path.join(OUT, f)
    if os.path.exists(path): return f, os.path.getsize(path), 'had'
    w = PdfWriter()
    for url, idx in pages:
        for t in range(4):
            try:
                data, idxs, n = cut_granule_pages(url, [idx]); break
            except Exception as e:
                if t == 3: raise
                time.sleep(5 * (t + 1))
        assert idxs == [idx], (f, url, idx, n)
        for p in PdfReader(io.BytesIO(data)).pages: w.add_page(p)
    b = io.BytesIO(); w.write(b)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path + '.tmp', 'wb').write(b.getvalue()); os.replace(path + '.tmp', path)
    return f, len(b.getvalue()), 'cut'

t0 = time.time(); n = 0
with ThreadPoolExecutor(int(sys.argv[3]) if len(sys.argv) > 3 else 8) as ex:
    for fu in as_completed([ex.submit(one, it) for it in work]):
        try:
            f, size, how = fu.result(); n += 1
            print(f'{n}/{len(work)} {f} {size//1024} KB {how} {time.time()-t0:.0f}s', flush=True)
        except Exception as e:
            print('FAILED', repr(e), flush=True)
print('done', time.time() - t0, flush=True)
