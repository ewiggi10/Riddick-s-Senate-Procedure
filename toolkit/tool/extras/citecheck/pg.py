import sys,os,re,datetime
F='/tmp/claude-0/s/242782356948/scratchpad/fix/';sys.path[:0]=[F,F+'tool'];os.chdir(F+'tool')
import locate_all as L,pypdfium2 as pdfium
from cut_all import cut_granule_pages
d,p,r=sys.argv[1],int(sys.argv[2]),sys.argv[3];w=int(sys.argv[4]) if len(sys.argv)>4 else 350
g=L.find_page([datetime.date.fromisoformat(d)],p);b,_,_=cut_granule_pages(g['pdf'],[p-g['gfirst']]);t=re.sub(r'\s+',' ',pdfium.PdfDocument(b)[0].get_textpage().get_text_range().replace('\ufffe',''))
print(f'== {d} p.{p}')
last=-9999
for m in re.finditer(r,t,re.I):
  if m.start()-last<w:continue
  last=m.start();print('  …',t[max(0,m.start()-w):m.end()+w])
