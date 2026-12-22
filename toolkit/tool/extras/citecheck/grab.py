# text of every Record page cited in the 14 chapters -> ver/rec.json  {"date|page": text}
import sys,os,re,json,datetime
F='/tmp/claude-0/s/242782356948/scratchpad/fix/';sys.path[:0]=[F,F+'tool'];os.chdir(F+'tool')
from cut_all import cut_granule_pages
import ed,locate_all as L,gi,pypdfium2 as pdfium
from concurrent.futures import ProcessPoolExecutor
V='/tmp/claude-0/s/242782356948/scratchpad/ver/'
CH=list(json.load(open(V+'../gpt14.json')).values())
def want():
  W=set();odd=[]
  for n in CH:
    for c in ed.Ch(n).x:
      if c['type']!='cite' or not c.get('cap'):continue
      P=[int(re.findall(r'(\d+)$',t)[0]) for t in c['cap'] if re.search(r'Record page \d+$',t)]
      if not P:
        if c['k'] in('rec',):odd.append((n,c['id'],c['cap'][:3]))
        continue
      ds=set()
      for l in c['links']:
        pass
      for p in P:W.add((c['d'] or '',p,c['sub'].split(' · ')[0] if 'Shown' in (c['sub'] or '') else ''))
  return sorted(W),odd
def one(a):
  d,p,s=a;m=re.search(r'Record, (\w+) (\d+)(?:[^\d,].*?)?, (\d{4})',s)
  if m:
    try:d=datetime.datetime.strptime(f'{m[1]} {m[2]} {m[3]}','%B %d %Y').date().isoformat()
    except ValueError:pass
  try:
    g=L.find_page([datetime.date.fromisoformat(d)],p)
    if not g:return a,None,'nf'
    import hashlib
    q=gi.BASE+'/'+hashlib.sha1(g['pdf'].encode()).hexdigest();j=p-g['gfirst']
    if os.path.exists(q) and os.path.getsize(q):t=pdfium.PdfDocument(q)[j].get_textpage().get_text_range()
    else:
      b,ix,n=cut_granule_pages(g['pdf'],[j]);t=pdfium.PdfDocument(b)[0].get_textpage().get_text_range()
    t=t.replace('\r\n','\n')
    return a,t,[g['date'],g['title'],g['id']]
  except Exception as e:return a,None,repr(e)[:150]
if __name__=='__main__':
  W,odd=want();print(len(W),'pages; odd',len(odd),odd[:10],flush=True);out=[]
  with ProcessPoolExecutor(12) as ex:
    for i,r in enumerate(ex.map(one,W,chunksize=6)):
      out.append(r)
      if i%200==199:print(i+1,sum(1 for x in out if x[1] is None),flush=True)
  json.dump(out,open(V+'rec.json','w'));bad=[(x[0],x[2]) for x in out if x[1] is None];print('done',len(out),'bad',len(bad),bad[:20])
