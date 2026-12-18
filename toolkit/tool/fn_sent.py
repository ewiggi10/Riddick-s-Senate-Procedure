"""Print the chapter text just before each footnote's marker: the sentence a footnote supports.

Usage: fn_sent.py <site folder> <footnote number> ...      (reads <site>/index.html as build_chapter.py writes it)
"""
import html, os, re, sys

if __name__ == "__main__":
    if len(sys.argv) < 3: sys.exit(__doc__)
    s = open(os.path.join(sys.argv[1], "index.html")).read()
    s = s[s.index('id="text"'):]
    for n in sys.argv[2:]:
        for m in re.finditer(r'<sup[^>]*>\s*%s\s*</sup>' % n, s):
            pre = s[max(0, m.start() - 3000):m.start()]
            t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", pre)))
            print(n, ": …", t[-450:], "\n")
