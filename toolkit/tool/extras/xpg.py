from xlink import *
inv={v:k for k,v in URL.items()};PG={};pos={}
def rng(c):
  H=open(R+c+'/index.html').read();return [int(x) for x in re.findall(r'title="Page (\d+)',H)]
for c in CH:PG[c]=rng(c)
HM={}
h=json.load(open('/home/user/ewiggi10/riddick-s-senate-procedure/toolkit/riddick/home.json'))
def chk(c,txt,u):
  m=re.search(r'pp?\.\s*(\d+)',txt)
  if not m:return
  n=int(m[1]);b,_,i=u.partition('#');d=c if not b else inv.get(b)
  if not d or not PG[d]:return
  lo,hi=min(PG[d]),max(PG[d])
  # the first page may have no marker
  if not lo-1<=n<=hi+1:
    own=[x for x in CH if PG[x] and min(PG[x])<=n<=max(PG[x])];bad.append((c,re.sub(r'\s+',' ',txt)[:110],'->',d,i[:40],'pages',lo,hi,'| book page is in',own))
bad=[];n=0
for c in CH:
  H=open(R+c+'/index.html').read()
  for u,t in re.findall(r'<a class="xref"[^>]*href="([^"]*)"[^>]*>(.*?)</a>',H,re.S):n+=1;chk(c,html.unescape(re.sub('<.*?>','',t)),u)
  for r in json.load(open(R+c+'/data.json')):
    if r['type'] in('fn','ctx'):
      for p in r['parts']:
        if p.get('sec') or p.get('url'):n+=1;chk(c,p['t'],'#'+p['sec'] if p.get('sec') else p['url'])
print(n,len(bad));[print(*b) for b in bad]
