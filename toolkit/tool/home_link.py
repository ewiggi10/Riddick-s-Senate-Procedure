"""Links from a chapter page back to the home page: an "All chapters" button in the top bar, the book's name above
the chapter title as a link, and an end-of-chapter block with "Back to the contents" and "All chapters".

chapter_template.html already has these (with {{HOME_URL}}, filled in by build_chapter.py from riddick/home.json).
This file holds the change as text edits, so it can also be applied to a chapter page published before it existed:
    home_link.py <page.html> <home url> <chapter title> [--json]
rewrites the page in place, or with --json prints the edits as [{"old_text", "new_text"}] for edit_version.
Every old text must occur exactly once in the page.
"""
import html, json, sys

HOUSE = ('<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
         'stroke-linejoin="round"><path d="M3 10.5 12 3l9 7.5"/><path d="M5.5 9v11h4.5v-6h4v6h4.5V9"/></svg>')
CSS_BAR = (".homebtn{flex:none;display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:0 12px 0 10px;margin-left:-10px;"
           "border-radius:8px;color:var(--ink);text-decoration:none;font:500 15px var(--sans);white-space:nowrap}\n"
           ".homebtn:hover{background:var(--hov)}\n"
           ".homebtn svg{width:20px;height:20px;flex:none}\n"
           ".homebtn + .bt{border-left:1px solid var(--line);padding-left:16px}\n")
CSS_PHONE = "@media(max-width:639px){.bar .in{gap:6px}.homebtn{padding:0 12px;margin-left:-6px}.homebtn .hl{display:none}}\n"
CSS_MORE = (".src a{color:inherit;text-decoration-color:var(--line2);text-underline-offset:3px}\n"
            ".src a:hover{color:var(--acc);text-decoration-color:currentColor}\n"
            ".endnav{max-width:34em;margin:64px 0 0;padding:28px 0 0;border-top:1px solid var(--line)}\n"
            ".endnav p{margin:0 0 16px;font:18px/1.5 var(--serif);color:var(--mute)}\n"
            ".endnav p b{color:var(--ink);font-weight:600}\n")
MEDIA = "@media(max-width:639px){.bt{display:none}.tabs{flex:1}.tabs button{flex:1;padding:0 6px}.tabs .lg{display:none}.tabs .sm{display:inline}}\n"
BOOK = "Riddick's Senate Procedure (1992)"


def edits(url, title, pages_html):
    """pages_html: the text after "pages " in the .src lines, e.g. "1311–1369" or "{{PAGES}}"."""
    u = html.escape(url, quote=True)
    src_old = f'<p class="src">{BOOK} · <span class="nw">pages {pages_html}</span></p>'
    src_new = f'<p class="src"><a href="{u}">{BOOK}</a> · <span class="nw">pages {pages_html}</span></p>'
    return [
        (".tabs .sm{display:none}\n", ".tabs .sm{display:none}\n" + CSS_BAR),
        (MEDIA, MEDIA + CSS_PHONE),
        ("footer a{color:inherit}\n", "footer a{color:inherit}\n" + CSS_MORE),
        ('<header class="bar"><div class="in">\n <div class="bt">',
         f'<header class="bar"><div class="in">\n <a class="homebtn" href="{u}" aria-label="All chapters" title="All chapters of Riddick\'s Senate Procedure">'
         f'{HOUSE}<span class="hl">All chapters</span></a>\n <div class="bt">'),
        ('<section id="home" aria-label="Contents">\n ' + src_old, '<section id="home" aria-label="Contents">\n ' + src_new),
        ('<header class="chead">' + src_old, '<header class="chead">' + src_new),
        (" </article>\n",
         " </article>\n"
         f' <nav class="endnav" aria-label="End of the chapter"><p>This is the end of the chapter <b>{title}</b>.</p>'
         f'<div class="ctas"><a class="btn" href="#contents">Back to the contents</a><a class="btn" href="{u}">All chapters</a></div></nav>\n'),
    ]


if __name__ == "__main__":
    if len(sys.argv) < 4: sys.exit(__doc__)
    path, url, title = sys.argv[1], sys.argv[2], sys.argv[3]
    s = open(path).read()
    pages = s.split('<span class="nw">pages ', 1)[1].split("</span>", 1)[0]
    eds = edits(url, html.escape(title, quote=False), pages)
    for a, b in eds:
        n = s.count(a)
        if n != 1: sys.exit(f"expected 1 match, found {n}: {a[:80]!r}")
        s = s.replace(a, b)
    if "--json" in sys.argv: print(json.dumps([dict(old_text=a, new_text=b) for a, b in eds], ensure_ascii=False))
    else:
        open(path, "w").write(s)
        print("ok", path)
