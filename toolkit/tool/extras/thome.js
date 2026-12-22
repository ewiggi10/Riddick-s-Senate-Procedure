const {chromium}=require('playwright');const http=require('http'),fs=require('fs'),path=require('path');
const root='/home/user/ewiggi10/riddick-s-senate-procedure/';const T={'.html':'text/html','.js':'text/javascript','.json':'application/json','.jpg':'image/jpeg','.png':'image/png'};
(async()=>{const s=http.createServer((q,r)=>{const p=root+decodeURIComponent(q.url.split('?')[0]);fs.readFile(p,(e,b)=>{if(e){r.writeHead(404);r.end()}else{r.writeHead(200,{'content-type':T[path.extname(p)]||'text/plain'});r.end(b)}})}).listen(0);
const port=s.address().port,b=await chromium.launch();
for(const w of [390,1200]){const c=await b.newPage({viewport:{width:w,height:900}});c.on('pageerror',e=>console.log('ERR',e.message));
await c.goto(`http://localhost:${port}/home/index.html`);await c.waitForTimeout(500);await c.screenshot({path:`img/h${w}a.png`});
await c.fill('#q','comm');console.log(await c.$$eval('#hits li',x=>x.map(y=>y.innerText.replace(/\n/g,' | ')).join(' / ')));
await c.fill('#q','filibuster');console.log(await c.isVisible('#none'));await c.click('#tryadv');await c.waitForFunction(()=>/result|Nothing/.test(document.getElementById('as').textContent));console.log(await c.textContent('#as'));
for(const [t,m] of [['germane amendment','all'],['point of order','phrase'],["Senator's",'all'],['zzzz','all'],['quorum call','any']]){await c.fill('#aw',t);await c.selectOption('#am',m);await c.click('#go');await c.waitForTimeout(400);console.log(t,m,await c.textContent('#as'),await c.$$eval('#ar h3',x=>x.map(y=>y.textContent).join(', ')))}
await c.fill('#aw','germane amendment');await c.selectOption('#am','all');await c.click('#go');await c.waitForTimeout(400);console.log(await c.$$eval('#ar li a',x=>[0,16,32].map(i=>x[i]&&x[i].getAttribute('href')+' '+x[i].innerText)));
await c.$eval('#search',e=>e.scrollIntoView());await c.screenshot({path:`img/h${w}b.png`});await c.$eval('#about',e=>e.scrollIntoView());await c.screenshot({path:`img/h${w}c.png`});await c.$eval('#chapters',e=>e.scrollIntoView());await c.screenshot({path:`img/h${w}d.png`});
console.log('overflow',await c.evaluate(()=>document.documentElement.scrollWidth-innerWidth));await c.close()}
// do search links land on the right words?
const D=JSON.parse(fs.readFileSync(root+'home/search.json'));const map=JSON.parse(fs.readFileSync(process.argv[2]));let bad=0,n=0;
const c=await b.newPage({viewport:{width:1200,height:900}});let k=7;
for(let z=0;z<40;z++){k=(k*7919+13)%D.r.length;const [ci,si,kind,at,t]=D.r[k];const f=map[D.c[ci].u];if(!f)continue;await c.goto('about:blank');await c.goto(`http://localhost:${port}/${f}/index.html#${kind==0?D.c[ci].s[si][0]:kind==1?'t-'+at:'fn-'+at}`);await c.waitForTimeout(700);
const r=await c.evaluate(([kind,at])=>{const nr=s=>s.replace(/\s+/g,' ').trim();if(kind==2){const v=document.querySelector('#viewer .fnlabel');return [v?v.textContent:'none',document.body.dataset.view]}const all=[...document.querySelectorAll(document.body.classList.contains('plain')?'#text p, #text h2, #text h3':'#text p, #text h2')];const e=kind==1?all[at]:null;const q=e?e.getBoundingClientRect():null;return [e?nr(e.textContent).slice(0,60):'',document.body.dataset.view,q&&q.top<900&&q.bottom>0]},[kind,at]);
n++;const wd=x=>x.replace(/[^A-Za-z]/g,'').slice(0,20);const ok=r[1]=='read'&&(kind==0||kind==1&&r[2]&&wd(r[0]).slice(0,10)==wd(t).slice(0,10)||kind==2&&r[0].includes('footnote '+at+' '));if(!ok){bad++;console.log('BAD',f,kind,at,t.slice(0,60),r)}}
console.log('links',n,'bad',bad);await b.close();s.close()})();
