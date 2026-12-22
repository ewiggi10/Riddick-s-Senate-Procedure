import sys,re,json,html,collections
from xl_test import *
HOME=open('/home/user/ewiggi10/riddick-s-senate-procedure/home/index.html').read()
m={v:k for k,v in ()}
SL=json.load(open('../slugs.json'))
def urls():
  U={}
  for u,t in re.findall(r'<li[^>]*><a class="card" href="(https://claude.ai/artifact/\w+)"><span class="ct">(.*?)</span>',HOME)+re.findall(r'<a (?:class="pt" )?href="(https://claude.ai/artifact/\w+)"[^>]*><span class="t">(.*?)</span>',HOME):U.setdefault(html.unescape(re.sub('<.*?>','',t)),u)
  return U
U={};URL={v.split('/')[1]:k for k,v in json.load(open('../app/map.json')).items() if v.startswith('chapters/')}
for c,(a,b,t) in CH.items():
  if t in U:URL[c]=U[t]
P2={'appropriations-part-1-of-2':'https://claude.ai/artifact/EX7W7RRCy4vSf7bKoepY9K'}
FIRST={}
for c,i,f,t,p in SEC:FIRST.setdefault(c,i)
URL.update({'appropriations-part-1-of-2':'https://claude.ai/artifact/EX7W7RRCy4vSf7bKoepY9K','appropriations-part-2-of-2':'https://claude.ai/artifact/Lo6KerKMKjjmTbpLz97tTT'})
assert len(URL)==len(CH)
CT={}
for c,(a,b,t) in CH.items():CT.setdefault(' '.join(nt(t)),c)
APP=[]   # appendix pages, linked when that page exists
def target(r,c):
  """-> href, same"""
  k,d,i=r[0],r[1],r[2]
  if d==c:return '#'+(i or FIRST[c]),True
  return URL[d]+('#'+i if i else ''),False
def attrs(h,same):return f'href="{h}" data-back="1"' if same else f'href="{h}" target="_blank" rel="noopener"'
NEXT=re.compile(r'(?:, and|,| and|;)\s(?:pp?\. ?)?(\d{1,4})(?:\s?[-–]\s?(\d{1,4}))?(?![\d,]|\s(?:U\.S|Stat|[A-Z][a-z]+\.? \d))')
ONLY=re.compile(r'[Ss]ee (?:also )?(?:also )?(?:under )?(“[^“”\x00]{2,150}”)|“[^“”\x00]{2,150}”,? (?:below|above)')
def chapter(c,log):
  H=open(R+c+'/index.html').read();x,y=px.region(H);T=H[x:y];P,ix=px.plainmap(T)
  skip=[(m.start(),m.end()) for m in re.finditer(r'<(a|button)\b.*?</\1>',T,re.S)]
  def inside(p):return any(a<=p<b for a,b in skip)
  E=[];n=0
  def html_range(s,e):
    q=ix[e-1];return ix[s],(T.index(';',q)+1 if T[q]=='&' else q+1)
  def put(s,e,s2,r):
    nonlocal n
    for a in(s,s2):
      if a is None:continue
      while P[a] in ' \x00':a+=1
      hs,he=html_range(a,e);sub=T[hs:he]
      if '\x00' in P[a:e]:continue
      if '<' in re.sub(r'<span class="pb"[^>]*>\d+</span>','',sub):continue
      if inside(hs) or inside(he-1) or any(hs<b[0]<he for b in skip):return log.append((c,'IN-LINK',P[a:e])) and False
      if any(hs<b and a0<he for a0,b,_ in E):return False
      h,same=target(r,c);E.append((hs,he,attrs(h,same)));n+=1;log.append((c,'LINK',P[a:e],h,r[0],r[3],r[4]));return True
    log.append((c,'BROKEN',P[s:e]));return False
  for m in PAT.finditer(P):
    if inside(ix[m.end()-1]):continue
    a,b=rng(m.group(2),m.group(3))
    if a<1:continue
    if a>1440:APP.append((c,m.group()));log.append((c,'APPENDIX',m.group()));continue
    if not m.group(1) and re.search(r'(Record|Journal|Globe),\s*$',P[m.start()-12:m.start()]) and 'leave to print' not in P[m.start()-40:m.start()]:log.append((c,'OTHER BOOK',P[m.start()-50:m.end()]));continue
    r=resolve(m.group(1) or '',a,b,c)
    if r[0]=='none':log.append((c,'NONE',m.group()));continue
    pg=P.index('p',max(m.start(),(m.end(1) if m.group(1) else m.start())))
    put(m.start(1) if m.group(1) else pg,m.end(),pg,r);e=m.end()
    while True:
      k=NEXT.match(P,e)
      if not k:break
      a2,b2=rng(k.group(1),k.group(2))
      if not(a<a2<=1440):break
      put(k.start(1),k.end(),None,resolve('',a2,b2,c));log.append((c,'NEXT',P[m.start():k.end()]));e=k.end();a=a2
  for m in ONLY.finditer(P):
    g=m.group(1) or m.group()
    s=m.start(1) if m.group(1) else m.start();e=s+g.index('”')+1
    if inside(ix[e-1]) or any(a<=ix[s]<b for a,b,_ in E):continue
    if re.match(r'\s?pp?\.',P[e:e+4]):continue
    t=' '.join(nt(g[:g.index('”')]));r=None
    own=[q for q in SEC if q[0]==c and ' '.join(nt(q[2]))==t] or [q for q in SEC if q[0]==c and ' '.join(nt(q[3]))==t]
    if t in CT and not re.search('below|above',P[e:e+8]):r=('title',CT[t],'',1,'chapter')
    elif own:r=('title',c,own[0][1],1,'own section')
    else:log.append((c,'TITLE?',P[s:e+50]));continue
    put(s,e,None,r)
  for s,e,at in sorted(E,reverse=True):T=T[:s]+f'<a class="xref" {at}>'+T[s:e]+'</a>'+T[e:]
  return H[:x]+T+H[y:],n,sorted(E)
if __name__=='__main__':
  log=[];out={}
  for c in CH:
    h,n,E=chapter(c,log);out[c]=h
    a=re.sub(r'<a class="xref"[^>]*>|</a>','',open(R+c+'/index.html').read());b=re.sub(r'<a class="xref"[^>]*>|</a>','',h);assert a==b,c
  K=collections.Counter(x[1] for x in log);print(K)
  json.dump(log,open('xlog.json','w'),ensure_ascii=False)
  if 'save' in sys.argv:
    for c,h in out.items():
      p=R+c+'/index.html'
      if h!=open(p).read():open(p+'.tmp','w').write(h);os.replace(p+'.tmp',p)
