"""Adds the "Since 1992" notes to the chapter pages. The notes are kept in riddick/since1992.json.
Usage: since.py <chapters folder>       (safe to run again: it replaces what it put there before)
Run it after a chapter is rebuilt. The notes are never part of Riddick's text: they use div and aside, not p or h2,
so the paragraph links (#t-n), the search and the copy buttons do not see them."""
import sys, os, re, json, html
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick", "since1992.json")
CSS = """/* since1992 */
.since{display:block;background:var(--warnbg);color:var(--ink);border-radius:10px;padding:16px 18px;margin:0 0 28px;font:16px/1.55 var(--sans);max-width:62ch}
.since b,.since summary{color:var(--ink);font-weight:600}
.since .own{color:var(--mute);font-size:15px;margin:0 0 12px}
.since .it{margin:12px 0 0}
.since .so{display:block;font-size:15px;margin-top:2px}
.since .so a{display:inline-block;padding:4px 0;color:var(--acc)}
.since summary{cursor:pointer;color:var(--warn);min-height:44px;padding:9px 0 9px 24px;position:relative;list-style:none}
.since summary::-webkit-details-marker{display:none}
.since summary::before{content:"";position:absolute;left:4px;top:17px;width:8px;height:8px;border:solid currentColor;border-width:0 2px 2px 0;transform:rotate(-45deg)}
.since[open] summary::before{transform:rotate(45deg);top:14px}
details.since{margin:28px 0 0;padding:4px 18px}
details.since[open]{padding-bottom:16px}
.chead+details.since,.chead+*+details.since{margin:0 0 32px}
.since.spot{font-size:15px;padding:10px 14px;margin:0 0 20px}
/* /since1992 */
"""
def build(name, h, E, checked):
    h = re.sub(r"/\* since1992 \*/.*?/\* /since1992 \*/\n", "", h, flags=re.S)
    h = re.sub(r"<!--since-->.*?<!--/since-->", "", h, flags=re.S)
    if not E: return h
    e = html.escape
    items = "".join(f'<div class="it"><b>{e(a)}.</b> {e(t, quote=False)}' + "".join(
        f'<span class="so">Source: <a href="{e(u)}" target="_blank" rel="noopener">{e(s, quote=False)}</a></span>' for s, u in L) + "</div>" for a, t, L in E["items"])
    own = f'<div class="own">This note was added for this website and checked in {checked}. It is not part of Riddick\'s book. The chapter itself is shown as printed in 1992.</div>'
    fold = f'<!--since--><details class="since"><summary>Changed since 1992: {e(E["home"][0].lower() + E["home"][1:], quote=False)}</summary>{own}{items}</details><!--/since-->'
    def put(pat, new):
        nonlocal h
        m = re.findall(pat, h)
        assert len(m) == 1, (name, pat, len(m))
        h = re.sub(pat, lambda k: k[0] + new, h)
    put(r'<header class="chead">.*?</header>', fold)
    put(r'<ul class="stats">.*?</ul>', fold)
    for sec, t in E["spots"].items():
        m = re.search(rf'<section class="sec[^"]*" id="{re.escape(sec)}"[^>]*>\s*<h2[^>]*>.*?</h2>', h, re.S)
        assert m, (name, sec)
        h = h[:m.end()] + f'<!--since--><aside class="since spot" aria-label="Changed since 1992">{e(t, quote=False)} <span class="own">(Not Riddick\'s text.)</span></aside><!--/since-->' + h[m.end():]
    assert h.count("</style>") >= 1
    return h.replace("</style>", CSS + "</style>", 1)
if __name__ == "__main__":
    J = json.load(open(R, encoding="utf-8")); root = sys.argv[1]
    for n, E in J["chapters"].items():
        p = os.path.join(root, n, "index.html"); a = open(p, encoding="utf-8").read(); b = build(n, a, E, J["checked"])
        if a != b: open(p, "w", encoding="utf-8").write(b)
        print(n, "changed" if a != b else "same")
