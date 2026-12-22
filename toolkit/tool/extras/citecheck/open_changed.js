// opens every cite that got a new PDF, in the real viewer, and checks the pictures are drawn
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const ROOT='/home/user/ewiggi10/riddick-s-senate-procedure/chapters/',NEW='/tmp/claude-0/s/242782356948/scratchpad/fix/new/';
const [,,k,N]=process.argv;const T={html:'text/html; charset=utf-8',js:'text/javascript',json:'application/json',pdf:'application/pdf'};
const all=fs.readdirSync(NEW).filter(c=>fs.existsSync(ROOT+c));
const J=[];for(const c of all){const t=fs.readFileSync(ROOT+c+'/data.json','utf8');let R;try{R=JSON.parse(t)}catch(e){R=t.split('\n').filter(l=>l.trim().startsWith('{')).map(l=>JSON.parse(l.replace(/,\s*$/,'')))}
 const fn={};for(const r of R)if(r.type=='fn')for(const p of r.parts)if(p.c)fn[p.c]=r.n;
 for(const r of R)if(r.type=='cite'&&r.file&&fs.existsSync(NEW+c+'/'+r.file)&&fn[r.id])J.push([c,fn[r.id],r.id,r.cap.length]);}
const O=JSON.parse(fs.readFileSync('/tmp/claude-0/s/242782356948/scratchpad/chk.json'));const mine=J.filter(([c,n,id])=>O.includes(c+' '+id)).filter((_,i)=>i%N==k);mine.sort();
(async()=>{const b=await chromium.launch();let cur='',p,ok=0,bad=[];
for(const [c,n,id,np] of mine){if(c!=cur){if(p)await p.close();cur=c;p=await b.newPage({viewport:{width:1280,height:900}});p.on('pageerror',e=>bad.push([c,'js',e.message]));
 await p.route('**/*',r=>{const u=new URL(r.request().url());if(u.hostname!='riddick.test')return r.fulfill({status:200,contentType:'text/css',body:''});let f=ROOT+c+(u.pathname=='/'?'/index.html':decodeURIComponent(u.pathname));if(!fs.existsSync(f))f=NEW+c+decodeURIComponent(u.pathname);
  if(!fs.existsSync(f)||fs.statSync(f).isDirectory())return r.fulfill({status:404,body:''});return r.fulfill({status:200,contentType:T[f.split('.').pop()]||'text/plain',body:fs.readFileSync(f)})});
 await p.goto('http://riddick.test/#fn-'+n);await p.waitForTimeout(900);}
 const has=await p.evaluate(n=>{document.querySelector('#start')&&document.querySelector('#tab-read,#start').click();const e=document.querySelector(`#text .cl[data-fn="${n}"]`);if(!e)return false;e.click();return true},String(n));
 if(!has){bad.push([c,id,'no sentence']);continue}
 const r=await p.evaluate(async([id,np])=>{const V=document.querySelector('#viewer');const b=V.querySelector(`button.ref[data-c="${id}"]`);if(b)b.click();else if(V.querySelectorAll('button.ref').length)return 'no button';
  const g=V.querySelector('#pages');if(g)g.scrollIntoView();const t0=Date.now();for(;;){const c=V.querySelector('#pages canvas');if(c&&c.width>100){const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let lo=255,hi=0;for(let i=0;i<d.length;i+=404){if(d[i+3]>0){lo=Math.min(lo,d[i]);hi=Math.max(hi,d[i])}}if(hi-lo>60){const f=V.querySelectorAll('#pages figure').length;return f==np?'':'figures '+f+' of '+np}}
   if(Date.now()-t0>9000)return 'not drawn: '+(V.querySelector('#pstate')||{}).textContent+' '+(c?c.width:'no canvas');await new Promise(r=>setTimeout(r,40))}},[id,np]);
 if(r)bad.push([c,id,r]);else ok++;
}
console.log(k,mine.length,'ok',ok,JSON.stringify(bad));await b.close()})()
