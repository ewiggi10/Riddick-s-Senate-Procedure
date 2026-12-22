import json,re,html,math,collections,sys,os
S='/tmp/claude-0/s/242782356948/scratchpad/';R='/home/user/ewiggi10/riddick-s-senate-procedure/chapters/'
G=json.load(open(S+'gpt14.json'))
rec=collections.defaultdict(list)
for (d,p,s),t,i in json.load(open(S+'ver/rec.json')):
  rec[(d,p)].append((s,t,i))
jr={}
if os.path.exists(S+'ver/jrn.json'):
  for (k,s,d,p),t,i in json.load(open(S+'ver/jrn.json')):jr[(k,s,d,p)]=(t,i)
STOP=set('the of and to in a that is it on for was be as by not or which an at from this with has have had been were are any such may but if when upon would there his he no all so its under than after before other into being them they their will senate senator senators president'.split())
W=lambda t:[w for w in re.findall(r"[a-z]{3,}|\d+",re.sub(r'[\ufffe\u0002\u00ad\uffff]\s*','',t).lower().replace('-\n','')) if w not in STOP]
stem=lambda w:w[:6]
docs=collections.Counter();N=0
for v in rec.values():
  for s,t,i in v:
    if t:N+=1;docs.update({stem(w) for w in W(t)})
idf=lambda s:math.log((N+1)/(docs[s]+1))+.05
def clauses(h):
  C=collections.defaultdict(list);last=''
  b=h[h.index('<article id="text">'):h.index('</article>')]
  for m in re.finditer(r'<(p|h2|td|li)\b[^>]*>(.*?)</\1>',b,re.S):
    P=m[2];lead=1
    cur=re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>','',re.sub(r'<sup\b.*?</sup>|<span class="pb"[^>]*>.*?</span>','',P,flags=re.S)))).strip()
    for c in re.finditer(r'<span class="cl"[^>]*data-fn="(\d+)"[^>]*>',P):
      # the clause runs to its matching close
      i=c.end();d=1
      for z in re.finditer(r'<(/?)span\b[^>]*>',P[i:]):
        d+=-1 if z[1] else 1
        if not d:break
      body=P[i:i+z.start()];pre=P[:c.start()]
      cl=lambda x:re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>','',re.sub(r'<sup\b.*?</sup>|<span class="pb"[^>]*>.*?</span>','',x,flags=re.S)))).strip()
      C[int(c[1])].append(((last+' ¶ ' if len(cl(pre))<120 else '')+cl(pre),cl(body)))
    if cur and not(last.endswith(':') and re.match(r'\(?[\da-zA-Z]{1,3}[).]|“?[A-Z]',cur) and cur.endswith(';')):last=cur
  return C
CH=re.compile(r'(?:VICE PRESIDENT|PRESIDING OFFICER|PRESIDENT pro tempore|ACTING PRESIDENT)[^.]{0,25}\. ?[^.]{0,80}(?:Chair|rule|order|motion|question|opinion|hold|overrule|sustain)|point of order|parliamentary inquiry',re.I)
def wins(t,S_,size=700,step=220):
  t=re.sub(r'[\ufffe\u0002\u00ad\uffff]\s*','',t);t=re.sub(r'-\n(?=[a-z])','',t);t=re.sub(r'\s+',' ',t);o=[]
  for i in range(0,max(1,len(t)-size//2),step):
    w=t[i:i+size];h={stem(x) for x in W(w)}&S_;o.append((sum(idf(x) for x in h)*(1.25 if CH.search(w) else 1),i,w,len(h)))
  return sorted(o,key=lambda x:-x[0])
def make(n):
  X=json.load(open(R+n+'/data.json'));C=clauses(open(R+n+'/index.html').read());F={x['n']:x for x in X if x['type']=='fn'};sec={x['id']:x.get('full') or x['title'] for x in X if x['type']=='sec'};O=[]
  for c in X:
    if c['type']!='cite':continue
    sent=[];part=[]
    for b in c['by']:
      f=F.get(b)
      if not f:continue
      part+=[p['t'] for p in f['parts'] if p.get('c')==c['id']]
      cs=C.get(b,[]);tx=' … '.join(x[1] for x in cs);pre=cs[0][0][-240:] if cs else ''
      sent.append(dict(fn=b,sec=sec.get(f['sec'],''),pre=pre,t=tx))
    full=' '.join(x['t']+' '+x['pre']+' '+x['sec'] for x in sent);key={stem(w) for w in W(full)}
    strong={stem(w) for w in W(' '.join(x['t'] for x in sent))}
    P=[]
    for cap in c.get('cap') or []:
      m=re.search(r'Record page (\d+)$',cap);j=re.search(r'Journal page (\d+)$',cap);t=None;i=None
      if m:
        for s,tt,ii in rec.get((c['d'] or '',int(m[1])),[]):
          if tt and (s=='' or s==(c['sub'] or '').split(' · ')[0]):t,i=tt,ii
      elif j:
        q=re.search(r'Senate, (\d+)\w+ Congress(?:, (\d)\w+ session)?',c['sub']);
        if q:t,i=jr.get((int(q[1]),int(q[2] or 0),c['d'] or '',int(j[1])),(None,None))
      P.append((cap,t,i))
    ws=[]
    for cap,t,i in P:
      if t:
        
        z=wins(t,strong or key);keep=[]
        for a in z:
          if all(abs(a[1]-b[1])>=560 for b in keep):keep.append(a)
          if len(keep)==2:break
        for a in keep:ws.append((a[0],cap,a[1],a[2],a[3]))
    ws.sort(key=lambda x:-x[0]);tot=sum(idf(x) for x in strong) or 1
    O.append(dict(ch=n,id=c['id'],k=c['k'],h=c['h'],sub=c['sub'],cap=c['cap'],part=part,sent=sent,notes=[z['t'] for z in c.get('notes',[])],miss=[p[0] for p in P if not p[1]],score=round(ws[0][0]/tot,2) if ws else None,w=ws[:1] if ws and ws[0][0]/tot>=.62 else ws[:2],npages=len(P)))
  return O
if __name__=='__main__':
  A=[]
  for n in G.values():A+=make(n)
  json.dump(A,open(S+'ver/items.json','w'));print(len(A),collections.Counter((a['k'],bool(a['w'])) for a in A))
  sc=sorted(a['score'] for a in A if a['score'] is not None);print([sc[int(len(sc)*q)] for q in(.05,.1,.25,.5,.75,.9)])
  print('no sentence',sum(1 for a in A if not any(x['t'] for x in a['sent'])),'missing text',sum(1 for a in A if a['miss']))
  T=[]
  for a in A:
    if a['k'] not in('rec','jrn'):continue
    x=[f"### {a['ch']} {a['id']}"];sn=a['sent']
    for q in sn:x.append(f"[{q['sec']}] {('… '+q['pre']+' ') if q['pre'] else ''}>> {q['t'][:900]} <<")
    x.append('CITE: '+'; '.join(a['part'])+' | SHOWN: '+(a['h']+', ' if 'Shown' in a['sub'] else '')+re.sub('Congressional Record, |Congress|session','',a['sub']))
    for n in a['notes']:x.append('NOTE: '+n)
    if a['miss']:x.append('NO TEXT HERE FOR: '+', '.join(a['miss'][:6])+' (use item.py)')
    for w in a['w']:x.append(f"«{re.sub('Record page|Journal page','p.',w[1])}» {w[3]}")
    T.append((a['ch'],a['id'],'\n'.join(x),'jrn' if a['cap'] and a['cap'][0].startswith('Journal') else 'rec'))
  json.dump(T,open(S+'ver/T.json','w'));print(len(T),sum(len(t[2]) for t in T),collections.Counter(t[0] for t in T))
  for t in T[1500:1504]+T[2300:2302]:print(t[2],'\n')
