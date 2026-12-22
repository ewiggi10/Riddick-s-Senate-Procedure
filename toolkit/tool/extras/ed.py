import json,re
R='/home/user/ewiggi10/riddick-s-senate-procedure/chapters/'
def J(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def ser(x,end):return '[\n'+',\n'.join(J(r) for r in x)+end
class Ch:
  def __init__(s,n):
    s.n=n;t=open(R+n+'/data.json',encoding='utf-8').read();s.x=json.loads(t);s.h=open(R+n+'/index.html',encoding='utf-8').read()
    s.end='\n]\n' if t.endswith('\n]\n') else '\n]';s.ok=ser(s.x,s.end)==t;s.k0=s.keys()
    assert s.ok,n+' format'
  def cite(s,i):return next(c for c in s.x if c['type']=='cite' and c['id']==i)
  def keys(s):return len({(c['file'],str(c.get('pg'))) for c in s.x if c['type']=='cite' and c.get('file')})
  def save(s):
    d=s.keys()-s.k0
    if d:
      def f(m):return f'<b>{int(m.group(1).replace(",",""))+d:,}</b>source PDF'
      s.h,k=re.subn(r'<b>([\d,]+)</b>source PDF',f,s.h);assert k==1,(s.n,k)
    import os
    for f,t in(('data.json',ser(s.x,s.end)),('index.html',s.h)):
      p=R+s.n+'/'+f;open(p+'.tmp','w',encoding='utf-8').write(t);os.replace(p+'.tmp',p)
