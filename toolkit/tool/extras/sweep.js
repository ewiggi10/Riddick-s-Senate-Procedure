const { chromium } = require('playwright'); const fs=require('fs'),path=require('path');
const ROOT='/home/user/ewiggi10/riddick-s-senate-procedure/chapters/'; const all=(process.env.ONLY?process.env.ONLY.split(','):fs.readdirSync(ROOT)).sort();
const [,,k,N]=process.argv; const mine=all.filter((_,i)=>i%N==k); const blank=fs.readFileSync('blank.pdf');
const T={html:'text/html; charset=utf-8',js:'text/javascript',json:'application/json'};
(async()=>{ const br=await chromium.launch(); const out=[];
for(const n of mine){ const R={n,issues:[]}; const bad=(a,...b)=>R.issues.push([a,...b]);
 for(const [mode,vp] of [['desk',{width:1280,height:850}],['phone',{width:360,height:740}]]){
  const cx=await br.newContext({viewport:vp,hasTouch:mode=='phone',isMobile:mode=='phone'}); const p=await cx.newPage();
  p.on('pageerror',e=>bad('js error '+mode,String(e).slice(0,200))); p.on('console',m=>{if(m.type()=='error'&&!/404/.test(m.text()))bad('console '+mode,m.text().slice(0,200))});
  await p.route('**/*',r=>{const u=new URL(r.request().url()); if(u.hostname!='riddick.test')return r.fulfill({status:200,contentType:'text/css',body:''});
   if(u.pathname.endsWith('.pdf')||u.pathname.startsWith('/_blob/'))return r.fulfill({status:404,body:''});
   const f=ROOT+n+(u.pathname=='/'?'/index.html':u.pathname); if(!fs.existsSync(f)){ if(!u.pathname.includes('favicon'))bad('404',u.pathname); return r.fulfill({status:404,body:''});}
   r.fulfill({status:200,contentType:T[f.split('.').pop()]||'application/octet-stream',body:fs.readFileSync(f)});});
  await p.goto('http://riddick.test/'); await p.waitForFunction(()=>document.querySelector('#loadstate').hidden,null,{timeout:20000}).catch(()=>bad('data did not load',mode));
  const over=async w=>{const o=await p.evaluate(()=>{const d=document.documentElement;const W=innerWidth;if(d.scrollWidth<=W+1)return null;const e=[...document.querySelectorAll('body *')].filter(x=>x.getBoundingClientRect().right>W+2&&x.offsetParent).slice(0,3).map(x=>x.tagName+'.'+x.className+':'+x.textContent.slice(0,40));return [d.scrollWidth,W,e]}); if(o)bad('sideways scroll '+mode+' '+w,o)};
  await over('contents');
  // each toc link
  await p.evaluate(()=>document.querySelector('#start').click()); await p.waitForTimeout(150); await over('read');
  const hid=await p.evaluate(()=>[...document.querySelectorAll('#text p,#text table,#text figure')].filter(x=>x.scrollWidth>x.clientWidth+3&&getComputedStyle(x).overflowX=='visible').slice(0,4).map(x=>x.textContent.slice(0,60)));
  if(hid.length)bad('text spills out '+mode,hid);
  const cl=await p.evaluate(async()=>{const V=document.querySelector('#viewer'),r=[];let c=0;
   for(const e of document.querySelectorAll('#text .cl, #text .law')){c++;e.click();const t=V.textContent;
    if(e.classList.contains('cl')){const l=V.querySelector('.fnlabel');if(!l||!l.textContent.includes('footnote '+e.dataset.fn+' '))r.push([e.dataset.fn,'wrong panel',l&&l.textContent]);}
    if(/undefined|NaN|\[object/.test(t))r.push([e.dataset.fn||e.dataset.x,'junk',t.match(/.{20}(undefined|NaN|\[object).{20}/)?.[0]]);
    if(getComputedStyle(V).display=='none')r.push('viewer hidden');}
   return [c,r.slice(0,6),r.length]}).catch(e=>[0,[String(e)],1]); R['clicks_'+mode]=cl[0]; if(cl[2])bad('click '+mode,cl[1],cl[2]);
  if(mode=='phone'){await p.evaluate(()=>document.querySelector('#close')?.click());}
  // index
  await p.evaluate(()=>document.querySelector('#tab-index').click()); await p.waitForTimeout(200); await over('index');
  const ix=await p.evaluate(()=>{const V=document.querySelector('#viewer'),r=[];let c=0;for(const b of document.querySelectorAll('.ixc')){c++;b.click();const h=V.querySelector('h2');if(!h||!h.textContent)r.push(b.textContent)}
    const dead=[...document.querySelectorAll('.by a')].filter(a=>a.dataset.fn?!document.querySelector(`.cl[data-fn="${a.dataset.fn}"]`):!document.querySelector(`#text [data-x="${a.dataset.x}"]`)).length;
    const un=[...document.querySelectorAll('.ixnav a')].map(a=>a.textContent);const no=[...document.querySelectorAll('#ixview tbody tr')].filter(t=>!t.querySelector('.by a')).length; const grp=[...document.querySelectorAll('.ixnav a')].filter(a=>/\(0\)/.test(a.textContent)).length;return [c,r.slice(0,5),dead,no,grp]}); R['ix_'+mode]=ix[0]; if(ix[1].length||ix[2]||ix[3])bad('index '+mode,ix); if(ix[4]&&mode=='desk')bad('index empty group link',ix[4]);
  if(mode=='phone')await p.evaluate(()=>document.querySelector('#close')?.click());
  // search
  await p.evaluate(()=>document.querySelector('#tab-home').click()); await p.waitForSelector('#q',{state:'visible',timeout:8000}).catch(()=>bad('contents did not come back',mode)); await p.fill('#q','senate mark',{timeout:3000}).catch(()=>{}); await p.waitForTimeout(250);
  const g=await p.evaluate(()=>{const t=document.querySelector('#results').textContent;return /<\/?mark|mark>/.test(t)}); if(g)bad('search shows code '+mode);
  await p.fill('#q','motion',{timeout:3000}).catch(()=>{}); await p.waitForTimeout(250); await over('search'); 
  await p.evaluate(()=>{const b=document.querySelector('#results button');if(b)b.click()}); await p.waitForTimeout(100); await over('after search');
  await cx.close(); }
 out.push(R); fs.writeFileSync(`sweep${k}.json`,JSON.stringify(out)); }
await br.close();})();
