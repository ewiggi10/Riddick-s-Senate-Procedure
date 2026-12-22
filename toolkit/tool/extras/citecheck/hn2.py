import re,subprocess,pypdfium2 as P,ed
from PIL import Image,ImageDraw
L=subprocess.run(['python3','hn.py'],capture_output=True,text=True).stdout.splitlines()[1:]
seen={};I=[]
for l in L:
  a=l.split();f=a[-1]
  if len(a)<5 or (f,a[2]) in seen:continue
  seen[f,a[2]]=1;c=ed.Ch(a[0]).cite(a[1]);pg=[int(re.search(r'\d+',x)[0]) for x in c['cap']];D=P.PdfDocument(f'new/{a[0]}/{f}');k=pg.index(int(a[2]))
  im=D[k].render(scale=1).to_pil().convert('RGB');w=640;im=im.resize((w,int(im.height*w/im.width)));im=im.crop((0,int(im.height*.02),w,int(im.height*.105)));x=Image.new('RGB',(w+60,im.height),'yellow');x.paste(im,(60,0));ImageDraw.Draw(x).text((5,30),a[2],fill='black',font_size=22);I.append(x)
n=len(I);print(n)
for s in range(0,n,32):
  J=I[s:s+32];h=max(i.height for i in J)+3;o=Image.new('RGB',(1404,h*16),'red')
  for q,i in enumerate(J):o.paste(i,(704*(q//16),h*(q%16)))
  o.save(f'hn_{s//32}.png')
