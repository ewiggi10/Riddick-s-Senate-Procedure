"""jt20.py cong sess page [span]: text by scan index near a readable neighbour"""
import sys,os
F='/tmp/claude-0/s/242782356948/scratchpad/fix/';sys.path[:0]=[F,F+'tool'];os.chdir(F+'tool')
import journal as J
k,s,p=map(int,sys.argv[1:4]);v=J.volume_for(k,s) if s else J.special_volume(k)
for q in (p-1,p+1,p-2,p+2,p-3,p+3):
  i,h,ok=J.find_page(v['pdf'],q,[])
  if h:
    i+=p-q;print('via',q,'idx',i,'hdr',J.header_num(J.text_at(v['pdf'],i)[0]));t,d,n=J.text_at(v['pdf'],i);print(t);open(f'/tmp/claude-0/s/242782356948/scratchpad/ver/w20_{k}_{s}_{p}.pdf','wb').write(d);break
