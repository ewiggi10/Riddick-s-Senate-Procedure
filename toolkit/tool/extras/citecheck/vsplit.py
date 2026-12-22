import json,re,os
S='/tmp/claude-0/s/242782356948/scratchpad/ver/'
import sys
kind,K,off=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])
T=[t for t in json.load(open(S+'T.json')) if t[3]==kind];order=['quorum','voting','reconsideration','references-to-committees','recommit','table','recognition','recess','reports','treaties','unfinished-business','points-of-order','rules','resolutions']
T.sort(key=lambda t:order.index(t[0]));tot=sum(len(t[2]) for t in T);B=[[]];a=0
for t in T:
  if a>tot/K*len(B) and len(B)<K:B.append([])
  B[-1].append(t);a+=len(t[2])
os.makedirs(S+'b',exist_ok=True);os.makedirs(S+'out',exist_ok=True)
for i,b in enumerate(B,off):
  # files of about 45,000 characters
  f=[];z=0;n=0
  def w():
    global f,z,n
    if f:n+=1;open(S+f'b/v{i}_{n}.txt','w').write('\n\n'.join(f)+'\n');f=[];z=0
  for t in b:
    if z+len(t[2])>45000:w()
    f.append(t[2]);z+=len(t[2])
  w();json.dump([[t[0],t[1]] for t in b],open(S+f'b/v{i}.ids.json','w'));print(i,len(b),n,b[0][:2],b[-1][:2])
