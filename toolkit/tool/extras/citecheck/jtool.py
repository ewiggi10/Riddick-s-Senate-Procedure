"""Senate Journal helper.
 jtool.py show <chapter> <cite id>            sentence, footnote, and the whole text of the shown Journal pages
 jtool.py page <congress> <session> <page> [<page>…]   the text of any Journal page (session 0 = special session)
 jtool.py grep <congress> <session> <first> <last> 'regex'   search a run of Journal pages (keep it under 25 pages)"""
import sys,os,re,json
F='/tmp/claude-0/s/242782356948/scratchpad/fix/';V=F+'../ver/';sys.path[:0]=[F,F+'tool'];os.chdir(F+'tool')
a=sys.argv[1:]
def vol(k,s):
  import journal as J
  v=J.volume_for(k,s) if s else J.special_volume(k);return J,v
def get(k,s,p,d=[]):
  J,v=vol(k,s);i,h,ok=J.find_page(v['pdf'],p,d);return J.text_at(v['pdf'],i)[0],h
if not a or a[0] not in('show','page','grep'):sys.exit(__doc__)
if a[0]=='show':
  it=[x for x in json.load(open(V+'items.json')) if x['ch']==a[1] and x['id']==a[2]][0]
  for q in it['sent']:print(f"fn {q['fn']} [{q['sec']}] … {q['pre']} >> {q['t']} <<")
  print('CITE',it['part'],'| SHOWN',it['h'],it['sub'],it['cap'],'\nNOTES',it['notes'])
  m=re.search(r'Senate, (\d+)\w+ Congress(?:, (\d)\w+ session)?',it['sub']);k,s=int(m[1]),int(m[2] or 0)
  for (kk,ss,d,p),t,i in json.load(open(V+'jrn.json')):
    if (kk,ss)==(k,s) and f'Journal page {p}' in it['cap'] and d==(re.findall(r'',it['h']) and next((c['d'] for c in __import__('ed').Ch(a[1]).x if c.get('id')==a[2] and c['type']=='cite'),'') or ''):print(f'\n--- Journal page {p} (number check: {i[0]}) ---\n{t}')
elif a[0]=='page':
  for p in a[3:]:t,h=get(int(a[1]),int(a[2]),int(p));print(f'--- Journal page {p} (number check: {h}) ---\n{t}')
else:
  k,s,x,y=map(int,a[1:5])
  for p in range(x,min(y,x+30)+1):
    t,h=get(k,s,p);t=re.sub(r'\s+',' ',t)
    for m in list(re.finditer(a[5],t,re.I))[:4]:print(f'p. {p} (number check {h}): …{t[max(0,m.start()-200):m.end()+300]}…\n')
