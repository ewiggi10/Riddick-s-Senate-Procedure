"""Make the pages. Usage: pages.py [appendix index front]"""
from bookpage import *
refs=urls()
APPN='appendix'
APPURL=OWN.get('appendix','https://claude.ai/artifact/APPENDIX')
# ---- which chapter has book page N (a page can be shared by several chapters) and what its text says
PT=collections.defaultdict(dict);TITLES={}
def load():
  for c in sorted(os.listdir(R)):
    if c not in URL:continue
    H=open(R+c+'/index.html',encoding='utf-8').read();TITLES[c]=html.unescape(re.sub('<.*?>','',re.search('<h1>(.*?)</h1>',H).group(1)))
    A=H[H.index('<article id="text">'):H.index('</article>')]
    z=re.split(r'<span class="pb"[^>]*>(\d+)</span>',A)
    for i in range(1,len(z),2):
      # a heading just before the marker belongs to the page after it
      hd=re.findall(r'<h2[^>]*>(.*?)</h2>(?!.*<h2)',z[i-1][-400:],re.S)
      PT[int(z[i])][c]=PT[int(z[i])].get(c,'')+' '+' '.join(hd)+' '+html.unescape(re.sub('<.*?>',' ',z[i+1]))
load()
st=lambda w:re.sub(r'(ies|es|s|ing|ed|ment|ments|ion|ions)$','',w) if len(w)>4 else w
wd=lambda t:{st(w) for w in re.findall(r'[a-z]{3,}',t.lower())}-{'the','and','for','not','see','also','with','under','from','when','senat','order'}
DF=collections.Counter(w for p in PT.values() for t in p.values() for w in wd(t));NN=sum(map(len,PT.values()))
SK=[];stats=collections.Counter();MISS=[]
def target(n,words=''):
  """book page -> link address"""
  if 1441<=n<=1564:return APPURL+f'#p-{n}'
  P=PT.get(n)
  if not P:
    c=[c for c in refs.chapters_at(n) if c in URL]
    if not c:MISS.append(n);return None
    c=c[0] if len(c)==1 else max(c,key=lambda k:len(wd(words)&wd(TITLES[k])));q=n
    while q>refs.CH[c][0] and c not in PT.get(q,{}):q-=1
    stats['near']+=1;return URL[c]+(f'#p-{q}' if c in PT.get(q,{}) else '')
  if len(P)==1:return URL[next(iter(P))]+f'#p-{n}'
  W=wd(words);sc=lambda c:sum(math.log(NN/(DF[w] or 1))*(1+2*(w in wd(TITLES[c]))) for w in W if w in wd(P[c]) or w in wd(TITLES[c]))
  stats['shared']+=1;return URL[max(P,key=sc)]+f'#p-{n}'
NUM=re.compile(r'(?<!section )(?<!Rule )(?<![\w.§#-])(\d{1,4})(?:–(\d{1,4}))?(?![\w%])(?! (?:days?|hours?|minutes?)\b)')
def a(u,t,own=False):
  if not u:return t
  if own:return f'<a class="xref" href="#{u.split("#")[1]}" data-back="1">{t}</a>'
  return f'<a class="xref" href="{u}" target="_blank" rel="noopener">{t}</a>'
def seelink(own,ctx=''):
  """links 'pp. 1530–1531' (with the quoted title before it) inside running text"""
  def f(x):
    def r(m):
      n=int(m.group(2));u=target(n,re.sub('<.*?>','',m.group(1) or '')+' '+ctx)
      if not 1<=n<=1608 or not u or n>1564:return m.group(0)
      stats['see']+=1;return a(u,m.group(0),own and 1441<=n<=1564)
    return re.sub(r'((?:“[^”<>]{3,140}”(?:,? etc\.)?,? ?)?)pp?\. ?(\d{1,4})(?:[–-]\d{1,4})?(?! ?U\.? ?S)',r,x)
  return f
def appendix():
  d=Doc();F=[f'{n}.txt' for n in range(1441,1565)]
  forms(d,F,seelink(True))
  build('appendix','Appendix','pages 1441–1564',d,'Model wording for the Senate floor: what the Presiding Officer, the Senators and the Clerk say, step by step, for each kind of business. Pick a topic to start reading there. The Appendix has no footnotes, so there are no cited pages to show.',
   "A reading edition of the Appendix of Riddick's Senate Procedure (1992), pages 1441–1564: the forms of words used on the Senate floor for each kind of motion, question and proceeding, A to Z, with a contents page and a search.",SRC)
def index():
  d=Doc();part=None;path=[];main=True
  for n in range(1565,1609):
    d.turn(n)
    for l in ln(f'{n}.txt'):
      if l[0]=='@' or l=='|':continue
      m=CODE.match(l)
      if not m:print('?? index',n,l[:80]);continue
      k,t=m.group(2),m.group(3) or ''
      if k=='H':
        if 'ppendix' in t or 'APPENDIX' in t:main=False
        continue
      if k=='X':d.note=t;continue
      if k=='L':
        d.sec(t if main else f'Appendix: {t}');d.cur['grp']='The chapters' if main else 'The Appendix'
        if not main and getattr(d,'note',None):d.add('p','see',rich(d.note.strip('*')));d.note=None
        path=[];continue
      if k not in '0123':print('?? index',n,l[:80]);continue
      lv=int(k)
      if re.search(r'—Continued:?$',t.replace('*','')):
        b=re.sub(r':?—Continued:?$','',t);path=path[:lv]+[b];continue
      path=path[:lv]+[re.sub(r',? ?\d[\d–, ]*.*$','',t)]
      ctx=' '.join(re.sub(r'[*]','',p) for p in path)
      def r(q):
        n_=int(q.group(1))
        if not 1<=n_<=1564:stats['skip']+=1;SK.append((n,t));return q.group(0)
        stats['idx']+=1;return a(target(n_,ctx),q.group(0))
      d.add('p','e'+k,NUM.sub(r,rich(t)))
  build('index-of-the-book','Index','pages 1565–1608',d,'The book’s own index. <b>Tap any page number</b> to open the right chapter at that page. The first part covers the chapters; the second, shorter part covers the forms in the Appendix.',
   "The index of Riddick's Senate Procedure (1992), pages 1565–1608, A to Z, with every page number linked to the chapter that has that page, plus the separate index to the Appendix, and a search.",SRC,unit='letter',toc='g')
def front():
  L=seelink(False)
  def one(f,name,title,pages,lead,meta,first=None,heads=None):
    d=Doc();forms(d,[f],L,first=first or title)
    if len(d.secs)==1 and d.secs[0]['title']!=title and not heads:d.secs[0]['title']=title
    build(name,title,pages,d,lead,meta,SRC,unit='part',toc='g');return d
  for q in FR:one(*q)
  contents()
exec(open(S+'app/front_def.py').read()) if os.path.exists(S+'app/front_def.py') else None
if __name__=='__main__':
  for x in sys.argv[1:]:{'appendix':appendix,'index':index,'front':front}[x]()
  print(dict(stats),SK,'no chapter for pages',sorted(set(MISS)))
