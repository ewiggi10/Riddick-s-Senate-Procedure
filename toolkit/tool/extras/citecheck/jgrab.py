import sys,os,re,json
F='/tmp/claude-0/s/242782356948/scratchpad/fix/';sys.path[:0]=[F,F+'tool'];os.chdir(F+'tool')
import ed,journal as J
from concurrent.futures import ProcessPoolExecutor
V='/tmp/claude-0/s/242782356948/scratchpad/ver/'
def want():
  W={}
  for n in json.load(open(V+'../gpt14.json')).values():
    for c in ed.Ch(n).x:
      if c['type']=='cite' and c['k']=='jrn':
        m=re.search(r'Senate, (\d+)\w+ Congress(?:, (\d)\w+ session|,? [Ss]pecial)?',c.get('sub') or '');P=[int(x) for t in c.get('cap') or [] for x in re.findall(r'Journal page (\d+)$',t)]
        if m and P:
          for p in P:W.setdefault((int(m[1]),int(m[2] or 0)),set()).add((c['d'] or '',p))
        else:print('odd',n,c['id'],c.get('sub'),c.get('cap'))
  return W
def one(a):
  (k,s),P=a;v=J.volume_for(k,s) if s else J.special_volume(k);o=[]
  for d,p in P:
    try:
      i,h,ok=J.find_page(v['pdf'],p,[tuple(map(int,d.split('-')))] if d else []);o.append([[k,s,d,p],J.text_at(v['pdf'],i)[0],[h,ok]])
    except Exception as e:o.append([[k,s,d,p],None,repr(e)[:200]])
  return o
if __name__=='__main__':
  W=want();jobs=[]
  for k,P in W.items():
    P=sorted(P)
    for i in range(0,len(P),6):jobs.append((k,P[i:i+6]))
  print(len(jobs),sum(len(p) for _,p in jobs),flush=True);out=[]
  with ProcessPoolExecutor(8) as ex:
    for r in ex.map(one,jobs):out+=r
  json.dump(out,open(V+'jrn.json','w'));print('done',len(out),[x[0] for x in out if not x[1] or not x[2][0]][:30])
