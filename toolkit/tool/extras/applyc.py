"""applyc.py c1 [save] : put a helper's decisions into the chapters. New pages are cut from govinfo's files unchanged."""
import sys,os,re,json,datetime,io
sys.path.insert(0,'.');sys.path.insert(0,'tool')
import ed,pikepdf,locate_all as L,gi,pypdfium2 as pdfium
NEW='new/';MON='January February March April May June July August September October November December'.split()
def D(d):return datetime.date.fromisoformat(d)
def long(d):d=D(d);return f'{MON[d.month-1]} {d.day}, {d.year}'
def runs(P):
  o=[]
  for p in P:
    if o and p==o[-1][1]+1:o[-1][1]=p
    else:o.append([p,p])
  return o
def lab(P):
  r=runs(P);return ('p. ' if len(P)==1 else 'pp. ')+', '.join(str(a) if a==b else f'{a}–{b}' for a,b in r)
def cm(n):return f'{n:,}' if n>=10000 else str(n)
def cop(P):
  def e(a,b):
    if a==b:return cm(a)
    A,B=str(a),str(b);return cm(a)+'–'+(B[-2:] if len(A)==len(B) and A[:-2]==B[:-2] else B[-3:] if len(A)==len(B) and A[:-3]==B[:-3] else cm(b))
  return ', '.join(e(a,b) for a,b in runs(P))
def head(ds):
  X=[D(d) for d in ds]
  if len(X)==1:return long(ds[0])
  if all((x.year,x.month)==(X[0].year,X[0].month) for x in X):
    n=[str(x.day) for x in X];return f'{MON[X[0].month-1]} '+(' and '.join(n) if len(n)==2 else ', '.join(n[:-1])+' and '+n[-1])+f', {X[0].year}'
  if all(x.year==X[0].year for x in X):return ' and '.join(f'{MON[x.month-1]} {x.day}' for x in X)+f', {X[0].year}'
  return ' and '.join(long(d) for d in ds)
SES={'reports 4.0':' · 63rd Congress, 2nd session','reports 5.4':' · 63rd Congress, 2nd session','voting 103.0':' · 93rd Congress, 1st session'}
ses_=lambda x:'special' if x=='special' else ordi(x)
warn=[];DR=re.compile('andidate|not been verified|pending review|No page attached')
def ordi(n):return f"{n}{'th' if n%100 in(11,12,13) else {1:'st',2:'nd',3:'rd'}.get(n%10,'th')}"
def jbuild(ch,c,dec,P,ds,tag):
  import journal as J
  old=[int(x) for x in re.findall(r'Journal page (\d+)',' '.join(c['cap']))];c['notes']=dec['notes']
  y=long(ds[0])
  if P==old and not dec.get('recut'):
    c['checks']=[k for k in c['checks'] if not DR.search(k['t']) and not (dec.get('date_ok') and "date was not found" in k['t'])]
    if dec.get('date_ok'):
      for k in c['checks']:
        m=re.match(r'Page (\d+): page number not confirmed',k['t'])
        if m:k.update(ok=True,t=f"Page {m.group(1)}: number checked by eye on the scan.")
      if len(old)==1 and not any("carries the day's date" in k['t'] for k in c['checks']):c['checks'].append({'ok':True,'t':f"Page {old[0]} is in the Journal's proceedings for {y}."})
    return 'same (journal)'
  m=re.search(r'(\d+)\w+ Congress, (?:(\d)\w+|special) session',c['sub']);cs=dec.get('jrn') or f'{m.group(1)}-{m.group(2)}';co,se=((int(x) if x.isdigit() else 'special') for x in cs.split('-'))
  v=J.special_volume(co) if se=='special' else J.volume_for(co,se);assert v,cs
  out=pikepdf.new();idx=dec.get('idx');idx=[idx] if isinstance(idx,int) else idx;ok=[]
  for j,p in enumerate(P):
    b,_,n=J.cut_granule_pages(v['pdf'],[idx[j] if idx else p-1]);d=pikepdf.open(io.BytesIO(b));assert len(d.pages)==1;out.pages.append(d.pages[0])
    t=pdfium.PdfDocument(b)[0].get_textpage().get_text_range();ok.append(bool(re.search(r'(?<!\d)'+str(p)+r'(?!\d)',t[:150]+t[-80:])))
  fn=f"jrn/{cs}-p{'_'.join(str(a) if a==b else f'{a}-{b}' for a,b in runs(P))}.pdf";os.makedirs(NEW+ch.n+'/jrn',exist_ok=True);out.save(NEW+ch.n+'/'+fn)
  c['k']='jrn';c['h']='Senate Journal, '+head(ds);c['d']=ds[0];c['file']=fn;c.pop('pg',None);c.pop('fp',None);c['sub']=f"Journal of the Senate, {ordi(co)} Congress, {ses_(se)} session{' of the Senate' if se=='special' else ''}, {lab(P)}";c['cap']=[f'Journal page {p}' for p in P]
  c['checks']=[{'ok':True,'t':f"From Senate Journal, {ordi(co)} Congress, {ses_(se)} session (U.S. Serial Set), on govinfo.gov."},{'ok':True if all(ok) else None,'t':('Page number' if len(P)==1 else 'Page numbers')+(" confirmed in the scan's running head." if all(ok) else ' checked by eye on the scan.')}]
  if not all(ok):warn.append((tag,'EYE journal',[p for p,o in zip(P,ok) if not o],fn))
  pid=v['pdf'].split('/')[-1][:-4];c['links']=[{'t':'Whole volume on govinfo.gov','href':'https://www.govinfo.gov/app/details/'+pid}]
  tail=c['copy'].split(', cited in ',1)[1];c['copy']=f"S. Journal, {ordi(co)} Cong., {ses_(se).replace('2nd','2d').replace('3rd','3d').replace('special','Spec.')} Sess. {cop(P)} ({ds[0][:4]}), cited in {tail}"
  c['save']=f"Senate-Journal-{ds[0]}-p{'_'.join(str(a) if a==b else f'{a}-{b}' for a,b in runs(P))}.pdf"
  c['ix']={'g':'jrn','sort':f'{ds[0]}|{P[0]:06d}','date':head(ds),'c':f"{ordi(co)} Cong., {ses_(se)} sess., {lab(P)}"}
  return f'JOURNAL {old} -> {P} {ds}'
def sess(d):
  y=D(d).year
  return y
def words(old):
  m=[w for k in old for w in re.findall(r'“([^”]*)” \(\d',k['t'])];return m
def build(ch,c,dec):
  parts=dec.get('parts') or ([{'date':dec['date'],'pages':dec['pages']}] if dec.get('pages') else [])
  tag=f"{dec['ch']} {dec['id']}"
  if not parts:
    if c.get('file') and not dec.get('keep'):
      warn.append((tag,'pages null, drops file'));c['file']=None;c['cap']=[];c.pop('pg',None);c['save']=None;c['checks']=[k for k in c['checks'] if not k['ok']] or []
      if '(not on govinfo.gov)' not in c['ix']['c']:c['ix']['c']+=' (not on govinfo.gov)'
    c['notes']=dec['notes'];return 'null'
  P=[p for q in parts for p in q['pages']];ds=[q['date'] for q in parts];old=[int(x) for x in re.findall(r'Record page (\d+)',' '.join(c['cap']))]
  if dec.get('src')=='journal' or c['cap'] and c['cap'][0].startswith('Journal'):return jbuild(ch,c,dec,P,ds,tag)
  if P==old and (c.get('d')==ds[0] or 'Shown in' in (c['sub'] or '')):   # same pages: keep what is there
    c['notes']=dec['notes'];c['checks']=[k for k in c['checks'] if not DR.search(k['t'])]
    if ds and c['k']=='rec':c['h']=c['h'].split(', ')[0]+', '+head(list(dict.fromkeys(ds)))
    return 'same'
  out=pikepdf.new();info=[];txt='';num=[];hd=[];chm=[]
  for q in parts:
    for p in q['pages']:
      g=L.find_page([D(q['date'])],p)
      if not g:warn.append((tag,'NO GRANULE',p,q['date']));return 'fail'
      if g['date']!=q['date']:warn.append((tag,'page',p,'is filed under',g['date'],'not',q['date']))
      f=gi.fetch(g['pdf'],binary=True);k=p-g['gfirst'];doc=pdfium.PdfDocument(f)
      if len(doc)!=g['glast']-g['gfirst']+1:warn.append((tag,'page count',len(doc),g['gfirst'],g['glast']))
      t=doc[k].get_textpage().get_text_range();top=t[:260].replace('\r\n',' ');txt+=t
      num.append(bool(re.search(r'(?<!\d)'+str(p)+r'(?!\d)',top)));hd.append('S' if re.search(r'SENATE',top) else 'H' if 'HOUSE' in top else '?');chm.append('H' if g['house'] else 'S' if g['senate'] else 'I')
      with pikepdf.open(f) as s:out.pages.append(s.pages[k])
      info.append((g,p))
  G={}
  for g,p in info:G.setdefault(g['id'],(g,[]))[1].append(p)
  house=set(chm)=={'H'} or dec.get('house')
  ch_=[]
  for g,ps in G.values():
    who="Senate's proceedings" if g['senate'] else "House's proceedings" if g['house'] else None
    pre='these pages' if len(G)==1 and len(ps)>1 else 'this page' if len(G)==1 else lab(ps)
    ch_.append({'ok':True,'t':f"govinfo.gov files {pre} with the {who} for {long(g['date'])} (Record vol. {g['volume']}, pp. {g['gfirst']}–{g['glast']})." if who else f"govinfo.gov files {pre} with the whole Record for {long(g['date'])} (vol. {g['volume']}, pp. {g['gfirst']}–{g['glast']}), not with the Senate's part."})
  Y=[p for p,n in zip(P,num) if n];N=[p for p,n in zip(P,num) if not n]
  if not N:ch_.append({'ok':True,'t':('Page number' if len(P)==1 else 'Page numbers')+" confirmed in the scan's running head."})
  else:
    if Y:ch_.append({'ok':True,'t':f"{lab(Y).capitalize()}: number confirmed in the scan's running head."})
    ch_.append({'ok':None,'t':f"{lab(N).capitalize()}: number checked by eye on the scan."});warn.append((tag,'EYE',N,parts,c['id']))
  if set(hd)=={'S'}:ch_.append({'ok':True,'t':'The running head reads “Congressional Record — Senate.”'})
  elif set(hd)=={'H'}:ch_.append({'ok':True,'t':'The running head reads “Congressional Record — House.”'})
  w=words(c['checks']) or ['Senate'];cnt=[(x,len(re.findall(re.escape(x),txt,re.I))) for x in dict.fromkeys(w)];cnt=[f'“{x}” ({n}×)' for x,n in cnt if n]
  if cnt:ch_.append({'ok':True,'t':f"The scan's text of {'this page' if len(P)==1 else 'these pages'} mentions {', '.join(cnt)}."})
  c['checks']=ch_;c['notes']=dec['notes'];
  if not(c['k']=='jrn' and 'Shown in' in c['sub']):c['h']=('Senate and House, ' if len({q.get('house',False) for q in parts})==2 else 'House, ' if house else 'Senate, ')+head(list(dict.fromkeys(ds)))
  same=P==old and c.get('d')==ds[0]
  if same:return 'same'
  v=info[0][0]['volume'];ses=re.search(r' · (.*)$',SES.get(tag) or c['sub'] or '');y0=(c.get('d') or '')[:4]
  if (y0!=ds[0][:4] or not ses) and tag not in SES and not(c['k']=='jrn'):warn.append((tag,'YEAR CHANGED: session',c['sub'],ds))
  shown=c['k']=='jrn' and 'Shown in the Record' in c['sub']
  if shown:
    c['sub']=c['sub'].split('Shown in the Record')[0]+f"Shown in the Record, {head(ds)}, {lab(P)}"
  elif c['k']!='rec':warn.append((tag,'kind was',c['k'],c['sub']));c['k']='rec'
  if not shown:c['sub']=f"Congressional Record, vol. {v}, {lab(P)}"+(' · '+ses.group(1) if ses else '')
  fn=f"rec/{ds[0]}-p{'_'.join(str(a) if a==b else f'{a}-{b}' for a,b in runs(P))}.pdf";os.makedirs(NEW+ch.n+'/rec',exist_ok=True);out.save(NEW+ch.n+'/'+fn)
  c['file']=fn;c.pop('pg',None);c.pop('fp',None);c.pop('rt',None);c['cap']=[f'Record page {p}' for p in P];c['d']=ds[0]
  g=info[0][0];c['links']=[{'t':'Whole day on govinfo.gov','href':f"https://www.govinfo.gov/app/details/{g['part']}/{g['id']}"}]
  if not shown and 'daily ed.' not in (c.get('copy') or ''):
    tail=c['copy'].split(', cited in ',1)[1];c['copy']=f"{v} Cong. Rec. {cop(P)} ({ds[0][:4]}), cited in {tail}"
  c['save']=f"Cong-Rec-{ds[0]}-p{'_'.join(str(a) if a==b else f'{a}-{b}' for a,b in runs(P))}.pdf"
  if not shown:c['ix']={'g':'rec','sort':f'{ds[0]}|{P[0]:06d}','date':head(list(dict.fromkeys(ds))),'c':f"Vol. {v}, {lab(P)}"}
  return f'{old} -> {P} {ds}'
if __name__=='__main__':
  C={}
  for b in [a for a in sys.argv[1:] if a!='save']:
    for dec in json.load(open(f'dec/{b}.json')):
      ch=C.setdefault(dec['ch'],None) or C.__setitem__(dec['ch'],ed.Ch(dec['ch'])) or C[dec['ch']]
      r=build(ch,ch.cite(dec['id']),dec);print(dec['ch'],dec['id'],r,'' if dec.get('sure',True) else 'UNSURE','|',' || '.join(('!' if n['w'] else '')+n['t'] for n in dec['notes'])[:600])
  json.dump([w for w in warn if 'EYE' in str(w[1])],open('eye_'+'_'.join(a for a in sys.argv[1:] if a!='save')+'.json','w'))
  print('\nWARN');[print(*w) for w in warn]
  if 'save' in sys.argv:[c.save() for c in C.values()]
