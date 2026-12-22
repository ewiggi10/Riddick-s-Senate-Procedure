import sys,glob,re;sys.path.insert(0,'tool')
import journal as J,ed,pypdfium2 as P,json
bad=[]
for ch in sorted(set(p.split('/')[1] for p in glob.glob('new/*/jrn/*.pdf'))):
  for r in ed.Ch(ch).x:
    if r['type']=='cite' and (r.get('file') or '').startswith('jrn/'):
      try:D=P.PdfDocument(f"new/{ch}/{r['file']}")
      except Exception:continue
      pg=[int(re.search(r'\d+',c)[0]) for c in r['cap']]
      if len(pg)!=len(D):bad.append((ch,r['id'],'count'));continue
      for k,p in enumerate(pg):
        t=D[k].get_textpage().get_text_range()
        try:h=J.header_num(t)
        except Exception as e:h=repr(e)
        if h!=p:bad.append((ch,r['id'],p,h,r['file']))
print(len(bad));[print(*b) for b in bad]
