"""The project's home page: every chapter of Riddick's Senate Procedure, with the finished ones linked.

Usage: home.py <output folder> <repo folder> <slugs.json: folder name -> slug>      writes index.html and search.json (needs img/riddick.jpg beside them)
Reads riddick/granules.txt (chapter titles), riddick/chapter_pages.json (their pages) and riddick/home.json:
  {"home": {"slug": ..., "url": ...},
   "extras": [{"title": ..., "pages": "pp. IX–XI", "what": one line, "url": ..., "slug": ..., "where": "front" or "back"}],   # the book's other pages
   "chapters": {"<govinfo part>": {"url": "https://claude.ai/artifact/...", "slug": ..., "footnotes": N, "topics": N}}}
To add a finished chapter: add its entry to home.json, run this, and republish the home artifact's index.html.
"""
import html, json, os, re, sys

R = os.path.join(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")), "riddick")
esc = lambda s: html.escape(str(s), quote=True)


def chapters():
    pages = {int(k): v for k, v in json.load(open(os.path.join(R, "chapter_pages.json"))).items()}
    out = []
    for line in open(os.path.join(R, "granules.txt")):
        a = line.rstrip("\n").split("\t")
        if len(a) < 2 or not a[0].startswith("GPO-RIDDICK-1992-"): continue
        n = int(a[0].rsplit("-", 1)[1])
        if n not in pages: continue
        title = re.sub(r"(?<=[a-z])-(?=[A-Z])", "—", html.unescape(a[1]))
        out.append(dict(n=n, title=title, first=pages[n][0], last=pages[n][1]))
    return sorted(out, key=lambda c: c["first"] * 1000 + c["n"])


def pg(c):
    return f"p. {c['first']}" if c["first"] == c["last"] else f"pp. {c['first']}–{c['last']}"


def build(chlist=()):
    H = json.load(open(os.path.join(R, "home.json")))
    done = {int(k): v for k, v in H["chapters"].items()}
    chs = chapters()
    body = [c for c in chs if c["title"] != "Appendix"]

    def small(c):
        d = done[c["n"]]
        if not d["footnotes"]: return f'<small>{d["topics"]} topic{"" if d["topics"] == 1 else "s"}</small>'
        return f'<small>{d["topics"]} topic{"" if d["topics"] == 1 else "s"} · {d["footnotes"]} footnote{"" if d["footnotes"] == 1 else "s"}</small>'

    def row(c):
        if c["n"] in done and "parts" in done[c["n"]]:
            ps = done[c["n"]]["parts"]
            links = "".join(f'<a class="pt" href="{esc(p["url"])}">Part {i}</a>' for i, p in enumerate(ps, 1))
            return (f'<li data-t="{esc(c["title"].lower())}"><span class="row parts"><span class="t">{esc(c["title"])}{small(c)}</span>'
                    f'{links}<span class="pg">{pg(c)}</span></span></li>')
        if c["n"] in done:
            return (f'<li data-t="{esc(c["title"].lower())}"><a href="{esc(done[c["n"]]["url"])}"><span class="t">{esc(c["title"])}{small(c)}</span>'
                    f'<span class="pg">{pg(c)}</span></a></li>')
        return (f'<li class="no" data-t="{esc(c["title"].lower())}"><span class="row"><span class="t">{esc(c["title"])}</span>'
                f'<span class="st">Not done yet</span><span class="pg">{pg(c)}</span></span></li>')

    groups = {}
    for c in body: groups.setdefault(c["title"][0].upper(), []).append(c)
    az = "".join(f'<section class="grp"><h3>{L}</h3><ol class="tl">{"".join(map(row, cs))}</ol></section>' for L, cs in groups.items())
    ex = H.get("extras", [])
    def xrow(x):
        return (f'<li data-t="{esc(x["title"].lower())}"><a href="{esc(x["url"])}"><span class="t">{esc(x["title"])}<small>{esc(x["what"])}</small></span>'
                f'<span class="pg">{esc(x["pages"])}</span></a></li>')
    grp = lambda name, w: "".join([f'<section class="grp"><h3>{name}</h3><ol class="tl">{"".join(xrow(x) for x in ex if x["where"] == w)}</ol></section>'] if any(x["where"] == w for x in ex) else [])
    az = grp("Before the chapters", "front") + az + grp("After the chapters", "back")
    fw = next((x for x in ex if x["title"] == "Foreword"), None)
    fw = f'<li><a href="{esc(fw["url"])}">The foreword to this book</a><span>Senator Robert C. Byrd on Riddick\'s career · on this site</span></li>\n' if fw else ""
    page = TEMPLATE.replace("{{SINCE}}", since()).replace("{{AZ}}", az).replace("{{FOREWORD}}", fw).replace("{{CHLIST}}", json.dumps(chlist, ensure_ascii=False).replace("<", "\\u003c"))
    return page


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Riddick's Senate Procedure</title>
<meta name="claude:search" content="The home page of an interactive edition of Riddick's Senate Procedure (1992), the guide to the precedents and practices of the United States Senate. It finds a chapter by name, searches the section titles, text and footnotes of the whole book, lists every chapter A to Z with its pages, and has a short life of Floyd M. Riddick with his portrait. A table of contents and search page for the chapter pages.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,400;8..60,600&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root{color-scheme:light dark;--bg:light-dark(#ffffff,#121418);--ink:light-dark(#17191e,#e8e8e5);--mute:light-dark(#5c616a,#a4a9b0);--line:light-dark(#e4e6ea,#2a2e35);--line2:light-dark(#cdd1d8,#3b4049);--panel:light-dark(#f5f6f8,#1a1d22);--acc:light-dark(#1e44c0,#9cb1ff);--hov:light-dark(#f1f4fc,#1c2234);--serif:"Source Serif 4",Georgia,"Times New Roman",serif;--sans:Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;--gut:max(2.2vw,16px)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 var(--sans);overflow-x:clip}
input{font:inherit;color:inherit}
a{color:var(--acc)}
:focus-visible{outline:3px solid var(--acc);outline-offset:2px}
main{max-width:1240px;margin:0 auto;padding:clamp(32px,6vw,72px) var(--gut) 64px}
.src{font:500 15px/1.4 var(--sans);color:var(--mute);margin:0 0 12px}
h1{font:600 clamp(34px,5.2vw,52px)/1.05 var(--serif);letter-spacing:-.012em;margin:0 0 20px;text-wrap:balance}
.lead{font:17px/1.6 var(--sans);color:var(--mute);max-width:62ch;margin:0 0 28px}
.lead b{color:var(--ink);font-weight:600}
h2{font:600 clamp(24px,2.6vw,28px)/1.2 var(--serif);margin:48px 0 16px;padding:0 0 12px;border-bottom:1px solid var(--ink)}
.find{max-width:620px;margin:0 0 8px}
.find label{display:block;font:600 16px var(--sans);margin:0 0 8px}
.qw{position:relative}
.qw svg{position:absolute;left:16px;top:50%;width:20px;height:20px;margin-top:-10px;color:var(--mute);pointer-events:none}
.qw input{padding-left:48px!important}
input[type=search],select{width:100%;min-height:52px;padding:10px 16px;font:inherit;font-size:17px;color:inherit;border:1px solid var(--line2);border-radius:12px;background:var(--bg)}
input[type=search]:focus,select:focus{border-color:var(--acc)}
#hits{margin:8px 0 0;padding:4px 14px;border:1px solid var(--line);border-radius:12px}
#hits .moreh{padding:10px 0;color:var(--mute);font-size:15px}
#none{color:var(--mute);margin:16px 0 0}
.lucky{margin:12px 0 0}.btn.lk{background:none;color:var(--acc);border-color:var(--line2)}
.since{background:light-dark(#fdf1e7,#2c1f15);border-radius:12px;padding:14px 20px 6px;margin:0 0 28px;max-width:76ch}
.since h2{font:600 18px/1.35 var(--sans);color:light-dark(#9a3412,#fdba74);margin:0 0 6px;padding:0;border:0}
.since p{margin:0 0 6px}.since ul{list-style:none;margin:0 0 6px;padding:0}
.since li{padding:2px 0}.since li a{display:inline-block;padding:6px 0;font-weight:600}
.since summary{cursor:pointer;min-height:44px;line-height:44px;font-weight:600;color:var(--acc)}
.jump{display:flex;flex-wrap:wrap;gap:4px 24px;margin:16px 0 0}
.jump a{display:inline-flex;align-items:center;min-height:44px;font-weight:500}
[hidden]{display:none!important}
html{scroll-padding-top:12px}
.note{color:var(--mute);max-width:62ch;margin:0 0 20px}
form{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px 20px;max-width:760px}
.f{margin:0;padding:0;border:0}.wide{grid-column:1/-1}
.f>label:not(.ck),legend{display:block;font:600 16px var(--sans);margin:0 0 8px;padding:0}
.ck{display:inline-flex;align-items:center;gap:10px;min-height:44px;margin-right:24px;cursor:pointer}
.ck input{width:20px;height:20px;accent-color:var(--acc);margin:0}
.btn{min-height:48px;padding:8px 22px;border:1px solid var(--acc);border-radius:10px;background:var(--acc);color:light-dark(#fff,#0c1230);font:500 16px var(--sans);cursor:pointer}
.btn.ghost{background:none;color:var(--acc);border-color:var(--line2);margin:14px 0 0}
#as{margin:20px 0 0;color:var(--mute)}#as:empty{display:none}
#ar h3{font:600 20px/1.2 var(--serif);margin:28px 0 4px}#ar h3 span{font:500 15px var(--sans);color:var(--mute);margin-left:6px}
#ar ol{list-style:none;margin:0;padding:0;max-width:80ch}
#ar li a{display:block;padding:12px 10px;margin:0 -10px;border-bottom:1px solid var(--line);color:var(--ink);text-decoration:none}
#ar li a:hover{background:var(--hov)}
#ar .w{display:block;font:600 14px/1.4 var(--sans);color:var(--acc);margin-bottom:3px}
#ar .x{font:16px/1.5 var(--serif)}
mark{background:light-dark(#fff0a3,#5a4a00);color:inherit;border-radius:2px}
.az{columns:2 360px;column-gap:56px}
.grp{break-inside:avoid;padding-top:20px}
.grp h3{font:600 24px/1 var(--serif);margin:0 0 6px;padding:0 0 8px;border-bottom:1px solid var(--line)}
.tl{list-style:none;margin:0;padding:0}
.tl a,.tl .row{display:flex;align-items:baseline;gap:12px 16px;min-height:44px;padding:10px;margin:0 -10px;border-radius:8px;text-decoration:none;color:var(--ink)}
.tl a:hover{background:var(--hov)}
.tl .t{flex:1;font:17px/1.35 var(--serif)}
.tl a .t{color:var(--acc);font-weight:600}
.tl small{display:block;font:14px/1.4 var(--sans);color:var(--mute);margin-top:2px}
.bio{display:grid;grid-template-columns:minmax(0,300px) minmax(0,1fr);gap:clamp(24px,4vw,56px);align-items:start}
.bio figure{margin:0}.bio img{display:block;width:100%;height:auto;border-radius:6px;}
.bio figcaption{font-size:14px;color:var(--mute);margin-top:10px}
.bio p{font:18px/1.65 var(--serif);max-width:62ch;margin:0 0 1em}
.bio h3{font:600 21px/1.2 var(--serif);margin:1.6em 0 .6em}
.more{list-style:none;margin:0;padding:0;max-width:62ch}
.more li{padding:10px 0;border-bottom:1px solid var(--line)}
.more a{font-weight:600;display:inline-block;padding:4px 0}.more span{display:block;font-size:14px;color:var(--mute)}
@media(max-width:700px){.bio{grid-template-columns:minmax(0,1fr)}.bio figure{max-width:260px}form{grid-template-columns:minmax(0,1fr)}}
.tl .no .t{color:var(--mute)}
.tl .parts .t{font-weight:600}
.tl .pt{display:inline-flex;align-items:center;min-height:44px;padding:0 10px;margin:-10px 0;color:var(--acc);font:600 15px var(--sans);text-decoration:none;border-radius:8px}
.tl .pt:hover{background:var(--hov)}
.tl .st{flex:none;font-size:13px;color:var(--mute)}
.tl .pg{flex:none;font:500 14px var(--sans);color:var(--mute);font-variant-numeric:tabular-nums;min-width:5.5em;text-align:right}
footer{margin-top:56px;padding-top:16px;border-top:1px solid var(--line);color:var(--mute);font-size:15px;max-width:80ch}
@media(max-width:600px){.tl .st{display:none}}
</style>
</head>
<body>
<main>
<p class="src">Floyd M. Riddick and Alan S. Frumin · 1992 edition</p>
<h1>Riddick's Senate Procedure</h1>
<p class="lead">The Senate's precedents and practices, chapter by chapter. In a chapter, <b>click any sentence</b> to see what its footnote cites, with the cited pages of the Congressional Record, the Senate Journal, the rules and the laws shown right in the page.</p>
{{SINCE}}
<div class="find"><label for="q">Find a chapter</label>
<div class="qw"><svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.6-3.6"/></svg><input id="q" type="search" autocomplete="off" placeholder="Type part of a chapter's name"></div>
<ul id="hits" class="tl" hidden></ul>
<p id="none" hidden>No chapter has that in its name. <a href="#search" id="tryadv">Look for it inside the chapters</a></p>
<div class="lucky"><button id="lucky" class="btn lk" type="button">Surprise me</button></div></div>
<nav class="jump" aria-label="On this page"><a href="#search">Advanced search</a><a href="#chapters">All chapters</a><a href="#about">About Floyd Riddick</a></nav>

<section id="search" aria-labelledby="hs">
<h2 id="hs">Advanced search</h2>
<p class="note">Searches the whole book at once: section titles, the text, and the footnotes. Each result opens its chapter at that spot.</p>
<form id="af">
<div class="f wide"><label for="aw">Words to look for</label><input id="aw" type="search" autocomplete="off" placeholder="For example: germane amendment"></div>
<div class="f"><label for="am">Find</label><select id="am"><option value="all">All of the words</option><option value="phrase">This exact phrase</option><option value="any">Any of the words</option></select></div>
<div class="f"><label for="ac">Chapter</label><select id="ac"><option value="">Every chapter</option></select></div>
<fieldset class="f wide"><legend>Look in</legend><label class="ck"><input type="checkbox" id="k0" checked>Section titles</label><label class="ck"><input type="checkbox" id="k1" checked>The text</label><label class="ck"><input type="checkbox" id="k2" checked>Footnotes</label></fieldset>
<div class="f wide"><button id="go" class="btn">Search the book</button></div>
</form>
<p id="as" role="status"></p>
<div id="ar"></div>
</section>

<section id="chapters" aria-labelledby="hc">
<h2 id="hc">All chapters</h2>
<div class="az" id="az">{{AZ}}</div>
</section>

<section id="about" aria-labelledby="ha">
<h2 id="ha">About Floyd Riddick</h2>
<div class="bio">
<figure><img src="img/riddick.jpg" width="640" height="856" alt="Portrait photograph of Floyd M. Riddick"><figcaption>Floyd M. Riddick, from the front of <i>Riddick's Senate Procedure</i> (1992)</figcaption></figure>
<div>
<p>Floyd M. Riddick (1908–2000), known around the Senate as “Doc,” was the second person ever to hold the job of Senate Parliamentarian. He held it from 1964 to 1974. The Parliamentarian sits just below the presiding officer and advises whoever is in the chair on what the Senate's rules and past rulings allow.</p>
<p>Riddick was born in Trotville, North Carolina. He studied at Duke and Vanderbilt, and spent a year watching the House of Representatives at work for his doctorate at Duke. He turned that research into his first book, <i>Congressional Procedure</i>, in 1941. He then taught political science at American University and edited a daily report on Congress for the U.S. Chamber of Commerce.</p>
<p>In 1947 he came to work for the Senate and started the Daily Digest, the summary at the back of each day's <i>Congressional Record</i>. It is still printed today. In 1951 he became assistant to Charles L. Watkins, the first Parliamentarian, and he took over the job in 1964. After he retired in 1974, the Senate named him Parliamentarian Emeritus, and he went on advising its Rules Committee without pay.</p>
<h3>His part in this book</h3>
<p>The Senate's written rules are short. Much of how it really works comes from rulings made on the floor, scattered through more than a century of the <i>Record</i> and the <i>Senate Journal</i>. In 1954, working under Watkins, Riddick began pulling those rulings together by subject. The first <i>Senate Procedure</i> came out in 1958 and a second in 1964. He put together the 1974 and 1981 editions by himself.</p>
<p>In 1985 Congress ordered a new edition and put his name in the title. Alan S. Frumin, then the Parliamentarian, revised it, and it was printed in 1992. That is the edition on this site.</p>
<h3>Read more</h3>
<ul class="more">
{{FOREWORD}}<li><a href="https://www.senate.gov/about/oral-history/riddick-floyd-m-oral-history.htm" target="_blank" rel="noopener">Riddick's own memories of the Senate</a><span>Interviews with the Senate Historical Office, 1978–1979 · senate.gov</span></li>
<li><a href="https://www.congress.gov/bill/106th-congress/senate-resolution/245" target="_blank" rel="noopener">The Senate's resolution on his death</a><span>S. Res. 245, January 26, 2000 · congress.gov</span></li>
<li><a href="https://www.govinfo.gov/link/crec/146/S/589" target="_blank" rel="noopener">Senator Byrd's tribute to him</a><span>Congressional Record, February 10, 2000, starting on p. S589 · govinfo.gov</span></li>
<li><a href="https://www.congress.gov/crs-product/RS20544" target="_blank" rel="noopener">What the Parliamentarian does</a><span>A short report by the Congressional Research Service · congress.gov</span></li>
<li><a href="https://www.govinfo.gov/app/details/GPO-RIDDICK-1992" target="_blank" rel="noopener">The printed book, scanned</a><span>S. Doc. 101-28 · govinfo.gov</span></li>
</ul>
</div>
</div>
</section>
<footer>The text is from the scans of Riddick's Senate Procedure (S. Doc. 101-28) on govinfo.gov. The page numbers are the book's own. The section about Floyd Riddick was written for this site from the book's foreword and the Senate's tributes to him in the Congressional Record.</footer>
</main>
<script>
{
const $ = i => document.getElementById(i), esc = t => String(t).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
/* the same length as the text it came from, so a place found in one is the same place in the other */
const norm = t => t.toLowerCase().replace(/[‘’]/g, "'").replace(/[“”]/g, '"').replace(/[–—‑]/g, '-').replace(/\u00a0/g, ' ');

/* find a chapter */
const rows = [...document.querySelectorAll('#az li')];
$('q').addEventListener('input', () => {
  const v = norm($('q').value).trim().split(/\s+/).filter(Boolean), h = $('hits');
  const m = v.length ? rows.filter(li => v.every(w => norm(li.dataset.t).includes(w))) : [];
  m.sort((a, b) => !norm(a.dataset.t).startsWith(v[0]) - !norm(b.dataset.t).startsWith(v[0]));
  h.innerHTML = m.slice(0, 12).map(li => li.outerHTML).join('') + (m.length > 12 ? `<li class="moreh">and ${m.length - 12} more in the list below</li>` : '');
  h.hidden = !m.length; $('none').hidden = !v.length || m.length > 0;
});
$('q').addEventListener('keydown', e => { if (e.key === 'Enter') { const a = $('hits').querySelector('a'); if (a) a.click(); } });
/* a random chapter: any but the pages before and after the chapters, and not the same one twice running */
let lastPick = null;
$('lucky').addEventListener('click', () => {
  const all = [...document.querySelectorAll('#az .grp')].filter(g => g.querySelector('h3').textContent.length === 1).flatMap(g => [...g.querySelectorAll('a')]);
  const from = all.filter(a => a !== lastPick);
  lastPick = from[Math.floor(Math.random() * from.length)];
  lastPick.click();
});
$('tryadv').addEventListener('click', () => { $('aw').value = $('q').value; run(); });

/* advanced search: search.json holds every section title, paragraph and footnote; it loads on the first search */
let B = null, loading = null, N = null, last = null;
const KIND = ['Section titles', 'The text', 'Footnotes'];
const load = () => loading || (loading = (async () => {
  const r = await fetch('search.json'); if (!r.ok) throw new Error(r.status);
  let got = 0; const parts = [], rd = r.body && r.body.getReader ? r.body.getReader() : null;
  if (rd) for (;;) { const { done, value } = await rd.read(); if (done) break; parts.push(value); got += value.length; $('as').textContent = `Loading the book's text… ${(got / 1048576).toFixed(1)} MB (only the first time)`; }
  else parts.push(new Uint8Array(await r.arrayBuffer()));
  B = JSON.parse(await new Blob(parts).text()); N = B.r.map(x => norm(x[4]));
})().catch(e => { loading = null; throw e; }));
const rx = w => new RegExp((/^\w/.test(w) ? '(?<![a-z0-9])' : '') + w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'g');
function snip(t, n, W) {
  const at = []; for (const w of W) { w.lastIndex = 0; for (let m; (m = w.exec(n)) && at.length < 60;) at.push([m.index, m.index + m[0].length]); }
  at.sort((a, b) => a[0] - b[0]);
  let s = Math.max(0, (at[0] || [0])[0] - 90), e = Math.min(t.length, s + 260);
  if (s) s = t.indexOf(' ', s) + 1; if (e < t.length) e = t.lastIndexOf(' ', e);
  let o = s ? '… ' : '', p = s;
  for (const [a, b] of at) { if (a < p || b > e) continue; o += esc(t.slice(p, a)) + '<mark>' + esc(t.slice(a, b)) + '</mark>'; p = b; }
  return o + esc(t.slice(p, e)) + (e < t.length ? ' …' : '');
}
async function run() {
  const q = norm($('aw').value).trim().replace(/\s+/g, ' '), mode = $('am').value, ch = $('ac').value, on = [0, 1, 2].map(k => $('k' + k).checked);
  const st = $('as'), out = $('ar'), me = last = {};
  if (q.length < 2) { st.textContent = 'Type a word to look for.'; out.innerHTML = ''; return; }
  if (!on.some(Boolean)) { st.textContent = 'Tick at least one place to look in.'; out.innerHTML = ''; return; }
  try { if (!B) { st.textContent = "Loading the book's text…"; await load(); } } catch (e) { st.textContent = "The book's text could not be loaded. Check the connection and try again."; return; }
  if (me !== last) return;
  const W = (mode === 'phrase' ? [q] : q.replace(/"/g, '').split(' ')).filter(Boolean).map(rx), hit = [[], [], []];
  B.r.forEach((x, i) => { if (!on[x[2]] || ch !== '' && x[0] !== +ch) return; const f = w => { w.lastIndex = 0; return w.test(N[i]); }; if (mode === 'any' ? W.some(f) : W.every(f)) hit[x[2]].push(i); });
  const n = hit[0].length + hit[1].length + hit[2].length;
  st.textContent = n ? `${n.toLocaleString('en-US')} ${n === 1 ? 'result' : 'results'}` : 'Nothing found. Try fewer words, or “Any of the words”.';
  const li = i => { const [c, s, k, at, t] = B.r[i], C = B.c[c], S = C.s[s]; return `<li><a href="${esc(C.u)}#${k === 0 ? esc(S[0]) : k === 1 ? 't-' + at : 'fn-' + at}" target="_blank" rel="noopener"><span class="w">${esc(C.t)}${k ? ' › ' + esc(S[1]) : ''} · ${k === 2 ? 'footnote ' + at : 'p. ' + esc(S[2])}</span><span class="x">${snip(t, N[i], W)}</span></a></li>`; };
  out.innerHTML = hit.map((h, k) => h.length ? `<h3>${KIND[k]} <span>${h.length.toLocaleString('en-US')}</span></h3><ol data-k="${k}">${h.slice(0, 15).map(li).join('')}</ol>${h.length > 15 ? `<button class="btn ghost" data-more="${k}">Show more</button>` : ''}` : '').join('');
  const seen = [15, 15, 15];
  out.onclick = e => { const b = e.target.closest('[data-more]'); if (!b) return; const k = +b.dataset.more; out.querySelector(`ol[data-k="${k}"]`).insertAdjacentHTML('beforeend', hit[k].slice(seen[k], seen[k] + 50).map(li).join('')); seen[k] += 50; if (seen[k] >= hit[k].length) b.remove(); };
}
$('af').addEventListener('submit', e => { e.preventDefault(); run(); });
for (const i of ['am', 'ac', 'k0', 'k1', 'k2']) $(i).addEventListener('change', () => { if ($('aw').value.trim()) run(); });
$('ac').insertAdjacentHTML('beforeend', {{CHLIST}}.map((t, i) => `<option value="${i}">${esc(t)}</option>`).join(''));
}
</script>
</body>
</html>
"""

def since():
    """the notice that the book is from 1992, with the chapters that carry a note (riddick/since1992.json, tool/since.py)"""
    J = json.load(open(os.path.join(R, "since1992.json"), encoding="utf-8")); H = json.load(open(os.path.join(R, "home.json"), encoding="utf-8")); e = html.escape
    slug = lambda t: re.sub(r"[^a-z0-9]+", "-", t.lower().replace("'", "")).strip("-")
    li = [f'<li><a href="{e(H["chapters"][str(c["n"])]["url"])}">{e(c["title"])}</a>: {e(x["home"][0].lower() + x["home"][1:])}</li>' for c in chapters() for k, x in J["chapters"].items() if slug(c["title"]) == k]
    assert len(li) == len(J["chapters"]), (len(li), len(J["chapters"]))
    return f'''<aside class="since" aria-labelledby="hy"><h2 id="hy">This book is from 1992</h2>
<p>It is shown as printed, but some Senate practice has changed since. The biggest change: a simple majority can now end debate on a nomination. Bills still need three-fifths.</p>
<details><summary>What changed, by chapter</summary><p>These {len(li)} chapters have a note on what changed:</p><ul>{"".join(li)}</ul>
<p>Those are the main changes, not all of them. For the rules as they stand today, see <a href="https://www.senate.gov/about/powers-procedures/rules-procedures.htm" target="_blank" rel="noopener">the Senate's own page</a>.</p></details></aside>'''


def words(h):
    """the plain text of a piece of a page, without footnote numbers and page markers"""
    h = re.sub(r'<sup\b.*?</sup>|<span class="pb"[^>]*>.*?</span>|<span class="bl[^>]*></span>', lambda m: "____" if 'class="bl' in m[0] else " ", h, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", h))).strip()


def search(root, extra):
    """search.json for the whole book: c = the chapters (title, address, sections), r = [chapter, section, kind, place, text];
    kind 0 a section title, 1 a paragraph (place: its number on the page, as the page's own search counts), 2 a footnote (place: its number)"""
    H = json.load(open(os.path.join(R, "home.json"))); C = []; rec = []
    done = {int(k): v for k, v in H["chapters"].items()}
    todo = [("pages/" + x["folder"], x["title"], x["url"]) for x in H.get("extras", []) if x["where"] == "front" and x["folder"] != "contents"]
    for c in chapters():
        d = done.get(c["n"])
        for i, p in enumerate(d.get("parts", [d]) if d else [], 1):
            todo.append(("chapters/" + extra[p["slug"]], c["title"] + (f" (part {i})" if "parts" in d else ""), p["url"]))
    todo += [("pages/" + x["folder"], x["title"], x["url"]) for x in H.get("extras", []) if x["where"] == "back" and x["folder"] != "index-of-the-book"]
    for folder, title, url in todo:
        page = open(os.path.join(root, folder, "index.html"), encoding="utf-8").read()
        body = page[page.index('<article id="text">'):page.index("</article>")]
        data = json.load(open(os.path.join(root, folder, "data.json"), encoding="utf-8"))
        secs = [x for x in data if x["type"] == "sec"]; at = {x["id"]: i for i, x in enumerate(secs)}; ci = len(C)
        C.append(dict(t=title, u=url, s=[[x["id"], x.get("full") or x["title"], str(x["page"])] for x in secs]))
        for i, x in enumerate(secs): rec.append([ci, i, 0, 0, x.get("full") or x["title"]])
        tags = "p|h2|h3" if folder.startswith("pages/") else "p|h2"
        cur = None; n = -1
        for m in re.finditer(r'<section[^>]*\bid="([^"]+)"[^>]*>|<(' + tags + r')\b[^>]*>(.*?)</\2>', body, re.S):
            if m[1]: cur = at.get(m[1], cur if m[1] not in at else None); continue
            n += 1; t = words(m[3])
            if m[2] != "h2" and t and cur is not None: rec.append([ci, cur, 1, n, t])
        for x in data:
            if x["type"] == "fn":
                t = re.sub(r"\s+", " ", "".join(p["t"] for p in x["parts"])).strip()
                rec.append([ci, at.get(x["sec"], 0), 2, x["n"], t])
    return C, rec


if __name__ == "__main__":
    if len(sys.argv) != 4: sys.exit(__doc__)
    out, root, slugs = sys.argv[1:]
    C, rec = search(root, {v: k for k, v in json.load(open(slugs)).items()})
    j = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "search.json"), "w", encoding="utf-8") as f:
        f.write('{"c":[\n' + ",\n".join(map(j, C)) + '\n],"r":[\n' + ",\n".join(map(j, rec)) + "\n]}\n")
    page = build([c["t"] for c in C])
    open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(page)
    print("index.html", len(page.encode()), "bytes; search.json", len(C), "chapters,", len(rec), "records,", os.path.getsize(os.path.join(out, "search.json")), "bytes")
