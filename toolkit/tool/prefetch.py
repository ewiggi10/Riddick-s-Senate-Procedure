import json,sys
sys.path.insert(0,'/tmp/claude-0/s/613745632839/scratchpad/w/tool'); import gi
from multiprocessing.pool import ThreadPool
r=json.load(open('/tmp/claude-0/s/613745632839/scratchpad/w/riddick/apr_journal_results.json'))
keys=["88.17","257.116","190.27","196.1","9.22","9.15","257.354","190.9","203.6","42.1","190.24","257.310","40.0","257.170","195.2","67.15"]
urls=sorted({r[k]['pdf'] for k in keys})
def f(u):
    try: gi.fetch(u,binary=True); return u[-50:]+" ok"
    except Exception as e: return u[-50:]+" ERR "+str(e)[:100]
for x in ThreadPool(6).imap_unordered(f,urls): print(x,flush=True)
