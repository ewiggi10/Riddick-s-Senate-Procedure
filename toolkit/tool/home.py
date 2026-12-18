"""The project's home page: every chapter of Riddick's Senate Procedure, with the finished ones linked.

Usage: home.py <output folder>      writes <output folder>/index.html
Reads riddick/granules.txt (chapter titles), riddick/chapter_pages.json (their pages) and riddick/home.json:
  {"home": {"slug": ..., "url": ...},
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


def build():
    H = json.load(open(os.path.join(R, "home.json")))
    done = {int(k): v for k, v in H["chapters"].items()}
    chs = chapters()
    body = [c for c in chs if c["title"] != "Appendix"]
    app = [c for c in chs if c["title"] == "Appendix"]
    ready = [c for c in body if c["n"] in done]
    n_ready, n_all = len(ready), len(body)

    def card(c):
        d = done[c["n"]]
        meta = f'{pg(c)} · {d["topics"]} topic{"" if d["topics"] == 1 else "s"} · {d["footnotes"]} footnote{"" if d["footnotes"] == 1 else "s"}'   # Campaign Expenditures: 1 topic
        if "parts" not in d:
            return (f'<li><a class="card" href="{esc(d["url"])}"><span class="ct">{esc(c["title"])}</span>'
                    f'<span class="cm">{meta}</span><span class="go">Read the chapter →</span></a></li>')
        # a chapter too big for one page (Appropriations) is published as parts, each its own page
        links = "".join(f'<a class="go" href="{esc(p["url"])}">Read part {i} (pp. {p["first"]}–{p["last"]}) →</a>'
                        for i, p in enumerate(d["parts"], 1))
        return (f'<li><div class="card"><span class="ct">{esc(c["title"])}</span>'
                f'<span class="cm">{meta} · in {len(d["parts"])} parts</span>{links}</div></li>')
    cards = "".join(card(c) for c in ready)

    def row(c):
        if c["n"] in done and "parts" in done[c["n"]]:
            ps = done[c["n"]]["parts"]
            links = "".join(f'<a class="pt" href="{esc(p["url"])}">Part {i}</a>' for i, p in enumerate(ps, 1))
            return (f'<li data-t="{esc(c["title"].lower())}"><span class="row parts"><span class="t">{esc(c["title"])}</span>'
                    f'{links}<span class="pg">{pg(c)}</span></span></li>')
        if c["n"] in done:
            return (f'<li data-t="{esc(c["title"].lower())}"><a href="{esc(done[c["n"]]["url"])}"><span class="t">{esc(c["title"])}</span>'
                    f'<span class="pg">{pg(c)}</span></a></li>')
        return (f'<li class="no" data-t="{esc(c["title"].lower())}"><span class="row"><span class="t">{esc(c["title"])}</span>'
                f'<span class="st">Not done yet</span><span class="pg">{pg(c)}</span></span></li>')

    groups = {}
    for c in body: groups.setdefault(c["title"][0].upper(), []).append(c)
    az = "".join(f'<section class="grp"><h3>{L}</h3><ol class="tl">{"".join(map(row, cs))}</ol></section>' for L, cs in groups.items())
    az += "".join(f'<section class="grp"><h3>Appendix</h3><ol class="tl">{row(c)}</ol></section>' for c in app)
    pct = round(100 * n_ready / n_all, 1)

    page = TEMPLATE.replace("{{CARDS}}", cards).replace("{{AZ}}", az).replace("{{READY}}", str(n_ready)) \
        .replace("{{ALL}}", str(n_all)).replace("{{PCT}}", str(max(pct, 1.2))).replace("{{CH_WORD}}", "chapter is" if n_ready == 1 else "chapters are")
    return page


TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Riddick's Senate Procedure</title>
<meta name="claude:search" content="The home page of an interactive edition of Riddick's Senate Procedure (1992), the guide to the precedents and practices of the United States Senate. It lists every chapter of the book A to Z with its pages, links to the chapters that are ready to read, and shows how many are done. A table of contents, book index or library shelf for the chapter pages.">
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
.prog{max-width:620px;margin:0 0 8px}
.prog p{margin:0 0 10px;font-size:16px}.prog b{font:600 21px var(--serif);margin-right:4px}
.bar{height:10px;border-radius:5px;background:var(--panel);border:1px solid var(--line);overflow:hidden}
.bar i{display:block;height:100%;background:var(--acc)}
h2{font:600 clamp(24px,2.6vw,28px)/1.2 var(--serif);margin:48px 0 16px;padding:0 0 12px;border-bottom:1px solid var(--ink)}
.cards{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,340px),1fr));gap:16px}
.card{display:flex;flex-direction:column;gap:6px;height:100%;padding:20px 22px;border:1px solid var(--line2);border-radius:12px;text-decoration:none;color:var(--ink)}
.card:hover{background:var(--hov);border-color:var(--acc)}
.ct{font:600 24px/1.2 var(--serif)}
.cm{color:var(--mute);font-size:15px}
.go{margin-top:auto;padding-top:10px;color:var(--acc);font-weight:500}
div.card .go{text-decoration:none;min-height:44px;display:flex;align-items:center}
div.card .go+.go{margin-top:0;padding-top:0}
div.card .go:hover{text-decoration:underline}
.find{max-width:620px;margin:0 0 8px}
.find label{display:block;font:600 16px var(--sans);margin:0 0 8px}
#q{width:100%;min-height:52px;padding:10px 16px;font-size:17px;border:1px solid var(--line2);border-radius:12px;background:var(--bg)}
#q:focus{border-color:var(--acc);outline:none}
#none{color:var(--mute);margin:16px 0 0}
.az{columns:2 360px;column-gap:56px}
.grp{break-inside:avoid;padding-top:20px}
.grp h3{font:600 24px/1 var(--serif);margin:0 0 6px;padding:0 0 8px;border-bottom:1px solid var(--line)}
.tl{list-style:none;margin:0;padding:0}
.tl a,.tl .row{display:flex;align-items:baseline;gap:12px 16px;min-height:44px;padding:10px;margin:0 -10px;border-radius:8px;text-decoration:none;color:var(--ink)}
.tl a:hover{background:var(--hov)}
.tl .t{flex:1;font:17px/1.35 var(--serif)}
.tl a .t{color:var(--acc);font-weight:600}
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
<div class="prog"><p><b>{{READY}}</b>of {{ALL}} chapters are ready to read</p><div class="bar" role="img" aria-label="{{READY}} of {{ALL}} chapters ready"><i style="width:{{PCT}}%"></i></div></div>
<h2>Ready to read</h2>
<ul class="cards">{{CARDS}}</ul>
<h2>All chapters</h2>
<div class="find"><label for="q">Find a chapter</label><input id="q" type="search" autocomplete="off" placeholder="Type part of a chapter's name"></div>
<p id="none" hidden>No chapter has that in its name.</p>
<div class="az" id="az">{{AZ}}</div>
<footer>From the scans of Riddick's Senate Procedure (S. Doc. 101-28) on govinfo.gov. Chapters in grey aren't done yet; the page numbers are the book's own.</footer>
</main>
<script>
{
  const q = document.getElementById('q'), none = document.getElementById('none');
  const groups = [...document.querySelectorAll('#az .grp')];
  q.addEventListener('input', () => {
    const v = q.value.trim().toLowerCase();
    let any = false;
    for (const g of groups) {
      let shown = 0;
      for (const li of g.querySelectorAll('li')) { const ok = !v || li.dataset.t.includes(v); li.hidden = !ok; shown += ok; }
      g.hidden = !shown; any = any || shown > 0;
    }
    none.hidden = any;
  });
}
</script>
</body>
</html>
"""

if __name__ == "__main__":
    if len(sys.argv) != 2: sys.exit(__doc__)
    os.makedirs(sys.argv[1], exist_ok=True)
    page = build()
    open(os.path.join(sys.argv[1], "index.html"), "w").write(page)
    print("index.html", len(page.encode()), "bytes")
