"""acct.py <batch>: which citations of your batch are not yet accounted for in out/<batch>.json"""
import json,sys,os
S='/tmp/claude-0/s/242782356948/scratchpad/';v=sys.argv[1]
I=[a+' '+b for a,b in json.load(open(f'{S}ver/b/{v}.ids.json'))];o=json.load(open(f'{S}ver/out/{v}.json'))
D=[x['ch']+' '+x['id'] for x in json.load(open(f'{S}fix/dec/{v}.json'))] if os.path.exists(f'{S}fix/dec/{v}.json') else []
ok=set(o['ok']);un=set(u[0] for u in o['unsure']);d=set(D)
print('batch',len(I),'ok',len(ok),'decisions',len(d),'unsure',len(un));print('MISSING:',[i for i in I if i not in ok|d|un]);print('NOT IN BATCH:',[x for x in ok|d|un if x not in I]);print('IN TWO LISTS:',sorted((ok&d)|(ok&un)))
