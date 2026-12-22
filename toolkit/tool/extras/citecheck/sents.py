import json,sys
I={(a['ch'],a['id']):a for a in json.load(open('items.json'))}
for x in sys.argv[1:]:
  c,i=x.split(':');a=I[(c,i)];print(x,a['sent'][0]['t'][:500],a['notes'])
