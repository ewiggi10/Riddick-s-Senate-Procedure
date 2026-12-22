import shutil as _sh
def img(name,f,w,alt):
  os.makedirs(OUT+name+'/img',exist_ok=True);_sh.copy(S+'app/pic/'+f,OUT+name+'/img/'+f);return f'<p class="ce"><img src="img/{f}" alt="{alt}" style="width:{w}px;max-width:100%;height:auto"></p>'
def titles():
  d=Doc();N='title-pages';NAME={'[I]':'Half title','[II]':'Portrait of Floyd M. Riddick','[III]':'Title page','[IV]':'Copyright','[V]':'Public Law 99–75','[VII]':'Dedication'}
  os.makedirs(OUT+N,exist_ok=True)
  for l in ln('fm1.txt'):
    if l[0]=='@':
      p=l[1:].strip();d.turn(p.strip('[]'));d.sec(NAME[p])
      if p=='[II]':d.cur['html'].append(img(N,'riddick.jpg',340,'Portrait photograph of Floyd M. Riddick, from the front of the book').replace('<p class="ce">','<p class="ce">'+d.mark));d.mark=''
      continue
    m=CODE.match(l);k,t=m.group(2),rich(m.group(3) or '')
    if k=='T':t=' &nbsp;·&nbsp; '.join(t.split(' | '));k='C'
    if k=='R':d.cur['html'].append('<hr class="r">');continue
    d.add('p',{'#':'tt','C':'ce','CN':'nt or','F':'ce','P':'body'}[k],t)
    if t.startswith('Alan S. Frumin, Parl'):d.cur['html'].append(img(N,'seal.png',150,'The seal of the United States Senate'))
  build(N,'Title Pages','pages I–VII',d,'The pages at the very front of the book: the title page, the portrait of Floyd M. Riddick, the copyright notice, the law that ordered this edition, and the dedication.',
   "The opening pages of Riddick's Senate Procedure (1992): half title, portrait of Floyd M. Riddick, title page, copyright, Public Law 99-75 and dedication, with a list of the parts.",SRC,unit='part',toc='g')
FR=[('fm2.txt','foreword','Foreword','pages IX–XI','','The foreword to Riddick\'s Senate Procedure (1992) by Senator Robert C. Byrd, President pro tempore, on the careers of Floyd M. Riddick and Alan S. Frumin. A single page to read.'),
 ('fm3.txt','preface','Preface','pages XIII–XVIII','Alan S. Frumin explains how this edition was made and how the book is laid out. Floyd Riddick’s own preface to the 1981 edition follows, with his tables showing where each old Senate rule went when the rules were renumbered in 1979.','The two prefaces of Riddick\'s Senate Procedure (1992): Alan S. Frumin\'s preface to this edition and Floyd M. Riddick\'s preface to the 1981 edition, with tables matching the old Senate rule numbers to the new ones.'),
 ('fm4.txt','acknowledgments','Acknowledgments','pages XIX–XX','','The acknowledgments of Riddick\'s Senate Procedure (1992), by Alan S. Frumin, thanking the people who helped make the book. A single page to read.')]
def contents():
  d=Doc();ul=None;byt={}
  for c,t in TITLES.items():byt[re.sub(r'\W+','',t.lower())]=c
  for l in ln('fm5.txt'):
    if l[0]=='@':d.turn(l[1:].strip());continue
    if l[0]=='#':d.sec('Contents');d.cur['html'].append('<p class="see">The book’s own table of contents. Tap a chapter to open it.</p>');continue
    if l[0]=='N':continue
    t,n=l[2:].rsplit(' | ',1);k=re.sub(r'\W+','',t.lower().replace('—',''))
    u=URL.get(byt.get(k,''));rows=[(t,u)]
    if t=='Appendix':rows=[(t,APPURL)]
    if t=='Appropriations':rows=[('Appropriations (part 1)',URL['appropriations-part-1-of-2']),('Appropriations (part 2)',URL['appropriations-part-2-of-2'])]
    for a_,(tt,u) in enumerate(rows):
      if not u:print('?? contents',t,k);continue
      m,d.mark=d.mark,'';nn=n if a_==0 else '197'
      if int(n)<1441:
        lo=refs.CH[byt.get(k) or 'appropriations-part-1-of-2'][0]
        if lo!=int(n):print('page differs',t,n,lo)
      d.cur['html'].append(f'<p class="tr">{m}<a href="{u}" target="_blank" rel="noopener"><span class="t">{esc(tt)}</span><span class="n">{nn}</span></a></p>')
  build('contents','Contents','pages XXI–XXIV',d,'',"The table of contents of Riddick's Senate Procedure (1992) as printed, all 139 chapters and the Appendix, each linked to its own page.",SRC,unit='part',toc='g')
  titles()
