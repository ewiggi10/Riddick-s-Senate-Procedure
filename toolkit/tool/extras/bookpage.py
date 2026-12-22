"""Build the book's own extra pages (front matter, foreword, preface, acknowledgments, contents, appendix, index) from the checked text in app/final.
Usage: bookpage.py <name>...   -> <repo>/pages/<name>/  (index.html, data.json, lib/)"""
import sys,os,re,json,html,shutil,collections,math
S='/tmp/claude-0/s/242782356948/scratchpad/';sys.path.insert(0,S+'fix')
R='/home/user/ewiggi10/riddick-s-senate-procedure/chapters/'
esc=lambda s:html.escape(s,quote=False)
OUT='/home/user/ewiggi10/riddick-s-senate-procedure/pages/'
BASE=open(R+'house-bills/index.html').read()
URL={}
def urls():
  import refs
  h=json.load(open(R+'../toolkit/riddick/home.json'));bys={}
  for v in h['chapters'].values():
    for p in v.get('parts',[v]):bys[p['slug']]=p['url']
  sl=json.load(open(S+'slugs.json'))
  for c,s in sl.items():URL[c]=bys[s]
  return refs
OWN=json.load(open(S+'app/own.json')) if os.path.exists(S+'app/own.json') else {}   # name -> url of these pages, once published
def slug(t,seen):
  s=re.sub(r'[^a-z0-9]+','-',re.sub(r"[’']",'',t.lower())).strip('-')[:70].strip('-') or 'x';b=s;k=2
  while s in seen:s=f'{b}-{k}';k+=1
  seen.add(s);return s
def rich(t):
  t=re.sub(r'(?<=\w)(_{3,})(?=[^_ ]|$)|(?<=\b19)(_{2,})',r'\1\2',esc(t));t=re.sub(r'\*(?=\S)([^*]+)\*',r'<i>\1</i>',t)
  bl=lambda m:'<span class="bl%s"></span>'%(' s' if len(m)<6 else '')
  t=re.sub(r'\b(\d\d) ?(_{2,})([.,)]*)',lambda m:'<span class="nw">'+m.group(1)+bl(m.group(2))+m.group(3)+'</span>',t)
  return re.sub(r'_{2,}',lambda m:bl(m.group()),t)
def sc(t):   # speaker names: small capitals as printed
  return re.sub(r'^((?:[A-Z][A-Z.’\-]*\s)*[A-Z][A-Z.’\-]+|A SENATOR|[A-Z][A-Z .’\-]+)(?=[ .,(])',lambda m:'<span class="sp">'+m.group(1).rstrip('.')+'</span>'+('.' if m.group(1).endswith('.') else ''),t) if re.match(r'(THE|A|AN|MR|THIS|ANOTHER)\b[ .A-Z]*[A-Z]{3,}',t) else t
CSS='''
/* pages of the book without footnotes: one column, no source panel */
.plain #tab-index,.plain #viewer,.plain #scrim,.plain #loadstate{display:none}
@media(min-width:900px){.plain .layout{grid-template-columns:minmax(0,1fr)}.plain #read{width:100%;max-width:40em;margin:0 auto}}
#text .sp{font-variant-caps:all-small-caps;font-size:1.12em;letter-spacing:.02em}
#text p.nt{text-indent:0;font-size:.86em;line-height:1.6;padding-left:1.6em;color:var(--mute)}
#text p.or{text-indent:0;text-align:center;font-weight:600;font-size:.88em;margin:.2em 0 1em}
#text p.nt.or{font-weight:400;padding-left:0}
#text p.i1{text-indent:-1em;padding-left:2.4em;margin-bottom:.45em}
#text p.i2{text-indent:-1em;padding-left:4em;margin-bottom:.45em}
#text p.fl{text-indent:0;margin:0;padding-left:1.6em}
#text p.fl+p:not(.fl){margin-top:1em}
#text hr.r{border:0;border-top:1px solid var(--line2);width:5em;margin:1.6em auto}
#text .bl{display:inline-block;width:5.5em;border-bottom:1px solid var(--mute);height:1em;vertical-align:baseline}
#text .bl.s{width:2.6em}
#text h3.sub{font:600 1.1em/1.3 var(--serif);margin:1.8em 0 .7em;text-align:center}
#text p.tt{text-indent:0;text-align:center;font:600 1.7em/1.25 var(--serif);margin:.4em 0}
#text p.ce{text-indent:0;text-align:center}
#text table.bt{border-collapse:collapse;width:100%;font:16px/1.45 var(--serif);margin:1em 0 2em}
#text table.bt th{font:600 14px/1.35 var(--sans);text-align:left;color:var(--mute);border-bottom:1px solid var(--line2);padding:8px 10px 8px 0;vertical-align:bottom}
#text table.bt td{border-bottom:1px solid var(--line);padding:8px 10px 8px 0;vertical-align:top}
#text p.e0,#text p.e1,#text p.e2,#text p.e3{text-indent:-1.4em;padding-left:1.4em;margin:0;font-size:.95em;line-height:1.6;overflow-wrap:break-word}
#text p.e0{margin-top:.5em}
#text p.e1{padding-left:2.8em}#text p.e2{padding-left:4.2em}#text p.e3{padding-left:5.6em}
#text p.e0 a,#text p.e1 a,#text p.e2 a,#text p.e3 a{text-decoration:none;font-variant-numeric:tabular-nums;padding:3px 1px;white-space:nowrap}
#text p.e0 a:hover,#text p.e1 a:hover,#text p.e2 a:hover,#text p.e3 a:hover{text-decoration:underline}
#text p.tr{text-indent:0;margin:0}
#text p.tr a{display:flex;align-items:baseline;gap:16px;min-height:44px;padding:9px 0;border-bottom:1px solid var(--line);text-decoration:none;color:var(--acc);font:17px/1.35 var(--serif)}
#text p.tr a:hover{background:var(--hov)}#text p.tr .t{flex:1}#text p.tr .n{flex:none;font:500 14px var(--sans);color:var(--mute)}
.solo .tabs,.solo .endnav a[href="#contents"],.solo #text h2:first-child{display:none}
@media(max-width:639px){.solo .bt{display:flex}}
.plain .homebtn .hl{display:inline}
'''
def ln(f):return [l.rstrip('\n') for l in open(S+'app/final/'+f,encoding='utf-8') if l.strip()]
def pbs(n):return f'<span class="pb" title="Page {n} of Riddick\'s begins here">{n}</span>'
class Doc:
  """collects sections -> [{id,title,page,html:[...]}]"""
  def __init__(s):s.secs=[];s.seen=set();s.page=None;s.mark='';s.cur=None
  def sec(s,title,page=None,show=True):
    s.cur=dict(id=slug(title,s.seen),title=title,page=page or s.page,html=[],show=show);s.secs.append(s.cur)
    if show:s.cur['html'].append(f'<h2>{rich(title)}</h2>')
  def turn(s,n):s.page=n;s.mark+=pbs(n)
  def add(s,tag,cls,t,cont=False):
    m,s.mark=s.mark,''
    if cont and s.cur['html']:
      # join to the last paragraph, the page marker standing where the page turns
      j=len(s.cur['html'])-1
      while j>=0 and not s.cur['html'][j].startswith('<p'):j-=1
      p=s.cur['html'][j];b=p[:p.rindex('</p>')]
      if re.search(r'[a-z]-$',b):   # a word split over the page turn: keep it whole, marker after the word
        w,_,rest=t.partition(' ');s.cur['html'][j]=b[:-1]+w+' '+m+rest+'</p>'
      else:s.cur['html'][j]=b+' '+m+t+'</p>'
      return
    s.cur['html'].append(f'<{tag} class="{cls}">{m}{t}</{tag}>')
def build(name,title,pages,doc,lead,meta,foot,unit='topic',toc='az',code=None):
  P=BASE
  n=len(doc.secs)
  def sub(a,b,cnt=1):
    nonlocal P;assert P.count(a)>=1,(name,a[:80]);P=P.replace(a,b)
  sub('<title>Riddick\'s: House Bills</title>',f"<title>Riddick's: {esc(title)}</title>")
  P=re.sub(r'<meta name="claude:search" content=".*?">',lambda m:f'<meta name="claude:search" content="{html.escape(meta)}">',P,count=1)
  sub('<body data-view="home">','<body class="plain" data-view="home">')
  sub('<span id="tp">House Bills</span>',f'<span id="tp">{esc(title)}</span>')
  P=P.replace('· <span class="nw">page 864</span>',f'· <span class="nw">{esc(pages)}</span>' if pages else '')
  P=P.replace('<h1>House Bills</h1>',f'<h1>{esc(title)}</h1>')
  P=re.sub(r'<p class="lead">.*?</p>',lambda m:f'<p class="lead">{lead}</p>',P,count=1,flags=re.S)
  P=re.sub(r' <ul class="stats">.*?</ul>\n','',P,count=1,flags=re.S)
  P=P.replace('<label for="q">Search the chapter</label>','<label for="q">Search this page</label>').replace('placeholder="Words in the text or the footnotes"','placeholder="Words in the text"')
  P=P.replace('<h2 class="lh">Topics</h2>',f'<h2 class="lh">{"Letters" if unit=="letter" else "Topics" if unit=="topic" else "Parts"}</h2>')
  row=lambda s:f'<li><a href="#{s["id"]}" data-id="{s["id"]}" data-full="{html.escape(s["title"])}"><span class="t">{rich(s["title"])}</span><span class="pg">{s["page"]}</span></a></li>'
  body=''
  if toc=='az':
    g=collections.OrderedDict()
    for s in doc.secs:g.setdefault(s['title'][0].upper(),[]).append(s)
    body='<div class="az">\n'+'\n'.join(f'<section class="grp"><h3>{k}</h3><ol class="tl">{"".join(map(row,g[k]))}</ol></section>' for k in sorted(g))+'\n</div>'
  else:
    g=collections.OrderedDict()
    for s in doc.secs:g.setdefault(s.get('grp',''),[]).append(s)
    body='<div class="%s">\n'%('az' if n>8 else 'one')+'\n'.join('<section class="grp">'+(f'<h3>{esc(k)}</h3>' if k else '')+f'<ol class="tl">{"".join(map(row,v))}</ol></section>' for k,v in g.items())+'\n</div>'
  i=P.index('<div id="toclist">')+len('<div id="toclist">');j=P.index(' </div>\n <div id="results"');P=P[:i]+'\n'+body+'\n'+P[j:]
  txt='\n'.join(f'<section class="sec{" lv3" if s.get("lv3") else ""}" id="{s["id"]}">\n'+'\n'.join(s['html'])+'\n</section>' for s in doc.secs)
  i=P.index('<article id="text">')+len('<article id="text">');j=P.index(' </article>');P=P[:i]+'\n'+txt+'\n'+P[j:]
  P=P.replace('aria-label="End of the chapter"><p>This is the end of the chapter <b>House Bills</b>.</p>',f'aria-label="End of the page"><p>This is the end of <b>{esc(title)}</b>.</p>')
  P=re.sub(r'<footer>.*?</footer>',lambda m:'<footer>\n'+foot+'\n<p>Spot a mistake? Leave a comment on this page.</p>\n</footer>',P,count=1,flags=re.S)
  sub('const LS = "riddick-hbl-last-section"',f'const LS = "riddick-{name}-last-section"');sub('const CH = "House Bills"',f'const CH = {json.dumps(title)}')
  a=P.index("    if (!D.cites.size) {   // Commissions");b=P.index("    if (pending) { const f = pending",a);P=P[:a]+P[b:]
  P=P.replace('In the text and footnotes</h2>','In the text</h2>').replace("`${hits.length} in the text, ${fh.length} in footnotes${cut ? ' (the first ones are listed)' : ''}` : 'No matches in the text or footnotes'","`${hits.length} in the text${cut ? ' (the first 60 are listed)' : ''}` : 'No matches in the text'")
  P=P.replace("' (footnotes still loading)'","''")
  P=P.replace("$$('#text p, #text h2')","$$('#text p, #text h2, #text h3')")
  if n==1:   # one short text: open straight on it, no contents view
    P=P.replace('<body class="plain"','<body class="plain solo"').replace("  const from = show('home');","  if (!h && !view) { show('read'); readHash = secEls[0].id; trackSection(); BK.textContent = `Riddick\'s Senate Procedure (1992)`; TP.textContent = CH; return; }\n  const from = show('home');")
  i=P.index('</style>');P=P[:i]+CSS+P[i:]
  assert 'House Bills' not in re.sub(r'<article.*?</article>','',P,flags=re.S).replace('House Bills chapter','') or name in('appendix','index-of-the-book','contents'),name
  d=OUT+name+'/';os.makedirs(d+'lib',exist_ok=True)
  for f in os.listdir(R+'house-bills/lib'):shutil.copy(R+'house-bills/lib/'+f,d+'lib/'+f)
  open(d+'index.html','w',encoding='utf-8').write(P)
  json.dump_rows=None
  open(d+'data.json','w',encoding='utf-8').write('[\n'+',\n'.join(json.dumps({'type':'sec','id':s['id'],'title':s['title'],'page':s['page'],'lvl':'topic','full':s['title']},ensure_ascii=False) for s in doc.secs)+'\n]\n')
  print(name,n,'sections',len(P))
SRC='<p>Text of Riddick\'s Senate Procedure, S. Doc. 101-28 (1992), from the scan on <a href="https://www.govinfo.gov/app/details/GPO-RIDDICK-1992" rel="noopener">govinfo.gov</a>, with scanning errors corrected. Boxed numbers mark where each of the book\'s pages begins.</p>'
CODE=re.compile(r'(\+?)(##|#|CN|C|P|N|I1|I2|F|R|T|L|H|X|[0-3]|\|)(?: (.*))?$')
def forms(doc,files,linker,first=None):
  tab=None
  for f in files:
    for l in ln(f):
      if l[0]=='@':doc.turn(l[1:].strip());continue
      m=CODE.match(l)
      if not m:print('?? line',f,l[:80]);continue
      c,k,t=m.group(1),m.group(2),m.group(3) or ''
      if k!='T':tab=None
      if k=='#':
        if t!='APPENDIX':doc.sec(' '.join(w.lower() if w in('TO','OF','THE') else w.capitalize() if w.isupper() and len(w)>1 else w for w in t.replace('*','').split()) if t.isupper() else t.replace('*',''))
        continue
      if doc.cur is None:doc.sec(first or 'Text',show=False)
      x=linker(sc(rich(t)))
      if k=='##':doc.add('h3','sub',x)
      elif k=='P':doc.add('p','body',x,c)
      elif k=='N':doc.add('p','nt',x,c)
      elif k in('I1','I2'):doc.add('p',k.lower(),x,c)
      elif k=='C':doc.add('p','or',x,c)
      elif k=='CN':doc.add('p','nt or',x,c)
      elif k=='F':doc.add('p','fl',x,c)
      elif k=='R':doc.cur['html'].append('<hr class="r">')
      elif k=='T':
        cells=[linker(rich(z.strip())) for z in t.split(' | ')]
        if tab is None:
          m2,doc.mark=doc.mark,'';doc.cur['html'].append((f'<p class="body">{m2}</p>' if m2 else '')+'<table class="bt"><thead><tr>'+''.join(f'<th>{z}</th>' for z in cells)+'</tr></thead><tbody></tbody></table>');tab=1
        else:
          h=doc.cur['html'][-1];m2,doc.mark=doc.mark,'';doc.cur['html'][-1]=h.replace('</tbody></table>','<tr>'+''.join(f'<td>{m2 if q==0 else ""}{z}</td>' for q,z in enumerate(cells))+'</tr></tbody></table>')
      else:print('?? code',f,l[:80])
