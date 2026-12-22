import sys,os,re,json,datetime
F='/tmp/claude-0/s/242782356948/scratchpad/fix/';sys.path[:0]=[F,F+'tool'];os.chdir(F+'tool')
import ed,locate_all as L,io,pypdfium2 as pdfium
from cut_all import cut_granule_pages
from concurrent.futures import ThreadPoolExecutor
I={(a['ch'],a['id']):a for a in json.load(open(F+'../ver/items.json'))}
def one(l):
  c,i,p=l.split();bot=p[0]=='-';p=abs(int(p));a=I[(c,i)];d=ed.Ch(c).cite(i)['d']
  try:
    g=L.find_page([datetime.date.fromisoformat(d)],p);b,_,_=cut_granule_pages(g['pdf'],[p-g['gfirst']]);t=re.sub(r'\s+',' ',pdfium.PdfDocument(b)[0].get_textpage().get_text_range().replace('\ufffe',''))
  except Exception as e:return f'## {l} FAIL {e!r}'
  k=1700
  return f"## {c} {i} [{d}] {a['cap']} + {p} (filed {g['date']})\nS: {a['sent'][0]['t'][:400]}\nNOTES {a['notes']}\nTEXT: {t[-k:] if bot else t[:k]}\n"
ls=[l for l in open(F+'../ver/nextpage.txt') if l[0]!='#']
with ThreadPoolExecutor(6) as e:
  for r in e.map(one,ls):print(r)
