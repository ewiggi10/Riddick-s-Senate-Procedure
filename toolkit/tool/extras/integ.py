import sys,json,re,os,collections;sys.path.insert(0,'.');import ed
BAD=re.compile(r'tentativ|candidate page|possible match|\bverify\b|check the original scan|transcription read|not been verified|could not be confirmed|not confirmed|was not found on it|TODO|unverified|needs? (?:a )?check|draft',re.I)
hits=collections.Counter();ex={};miss=[]
for c in sorted(os.listdir(ed.R)):
  X=ed.Ch(c)
  m=re.search(r'<script id="blobs"[^>]*>(.*?)</script>',X.h,re.S);bl=json.loads(m[1]) if m else {}
  for r in X.x:
    if r['type']!='cite':continue
    for z in r['notes']+r['checks']:
      m=BAD.search(z['t'])
      if m:hits[(c,m[0].lower())]+=1;ex.setdefault(m[0].lower(),(c,r['id'],z['t'][:200]))
    f=r.get('file')
    if f and f not in bl and not os.path.exists(f'new/{c}/{f}'):miss.append((c,f))
print(sum(hits.values()));print(hits);[print(k,v) for k,v in ex.items()]
json.dump(sorted(set(miss)),open('ownfiles.json','w'));print('own files to confirm on live',len(set(miss)))
