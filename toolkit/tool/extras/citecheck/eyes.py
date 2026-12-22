import json,re,glob,sys,os
import pypdfium2 as pdfium
from PIL import Image
I=[]
for l in open(sys.argv[1]):
  m=re.match(r"(\S+) (\S+) EYE (journal )?\[([\d, ]+)\] (.*)",l)
  if not m:continue
  ch,i,j,ps,r=m.groups()
  for p in ps.split(', '):
    if j:f=f'new/{ch}/'+r.strip();
    c=None
    if not j:
      parts=eval(r.rsplit(' ',1)[0]);P=[x for q in parts for x in q['pages']];fs=[g for g in glob.glob(f'new/{ch}/rec/{parts[0]["date"]}-p{P[0]}*.pdf')]
      f=[g for g in fs if len(pdfium.PdfDocument(g))==len(P)][0];k=P.index(int(p))
    else:
      a,b=re.search(r'p(\d+)',r).group(1),0;k=int(p)-int(a)
    im=pdfium.PdfDocument(f)[k].render(scale=1.6).to_pil().convert('RGB');im=im.crop((0,0,im.width,int(im.height*.1)));print(len(I),ch,i,p,f);I.append(im)
W=max(i.width for i in I);o=Image.new('RGB',(W,sum(i.height+8 for i in I)),'red');y=0
for i in I:o.paste(i,(0,y));y+=i.height+8
o.save(sys.argv[2])
