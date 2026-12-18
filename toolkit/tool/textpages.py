"""Read only the hidden OCR text layer of pages in a remote scanned PDF (no images), as positioned words."""
import re, sys, os, threading
sys.path.insert(0, os.path.dirname(__file__))
from cutrange import open_remote, find_page

WIN = {0x80: "€", 0x91: "‘", 0x92: "’", 0x93: "“", 0x94: "”", 0x96: "–", 0x97: "—", 0x85: "…", 0xA7: "§", 0xB6: "¶"}
def winansi(b):
    return "".join(WIN.get(c, chr(c)) for c in b)

def lit(s, i):
    """Parse a literal string starting after '(' at s[i]; return (bytes, next index)."""
    out = bytearray(); depth = 1
    while i < len(s):
        c = s[i]
        if c == 0x5C:  # backslash
            n = s[i + 1]
            if n in b"nrtbf":
                out.append({ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8, ord("f"): 12}[n]); i += 2
            elif 0x30 <= n <= 0x37:
                m = re.match(rb"[0-7]{1,3}", s[i + 1:i + 4]); out.append(int(m.group(0), 8) & 255); i += 1 + len(m.group(0))
            elif n in b"\r\n":
                i += 2
            else:
                out.append(n); i += 2
        elif c == 0x28:
            depth += 1; out.append(c); i += 1
        elif c == 0x29:
            depth -= 1
            if depth == 0: return bytes(out), i + 1
            out.append(c); i += 1
        else:
            out.append(c); i += 1
    return bytes(out), i

def parse_cmap(data):
    m = {}
    for blk in re.findall(rb"beginbfchar(.*?)endbfchar", data, re.S):
        for a, b in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk):
            m[int(a, 16)] = bytes.fromhex(b.decode()).decode("utf-16-be", "replace")
    for blk in re.findall(rb"beginbfrange(.*?)endbfrange", data, re.S):
        for a, b, c in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk):
            a, b, c = int(a, 16), int(b, 16), int(c, 16)
            for k in range(a, b + 1): m[k] = chr(c + k - a)
    return m

def words_of(content, cmaps):
    """Positioned words from a content stream: list of (x, y, text)."""
    out = []; i = 0; s = content; n = len(s)
    stack = []; font = None; x = y = 0.0
    tok = re.compile(rb"\s*(\(|<[0-9A-Fa-f\s]*>|\[|\]|/[^\s/\[\]()<>{}]+|[-+]?\d*\.?\d+|[A-Za-z'\"*]+|<<|>>)")
    while i < n:
        m = tok.match(s, i)
        if not m:
            i += 1; continue
        t = m.group(1); i = m.end()
        if t == b"(":
            b, i = lit(s, i); stack.append(("s", b))
        elif t.startswith(b"<") and t != b"<<":
            stack.append(("h", bytes.fromhex(re.sub(rb"\s", b"", t[1:-1]).decode() or "")))
        elif t[:1] == b"/":
            stack.append(("n", t[1:].decode("latin-1")))
        elif re.fullmatch(rb"[-+]?\d*\.?\d+", t):
            stack.append(("f", float(t)))
        elif t in (b"[", b"]", b"<<", b">>"):
            stack.append(("p", t))
        else:
            op = t.decode("latin-1")
            if op == "Tf":
                names = [v for k, v in stack if k == "n"]
                if names: font = names[-1]
            elif op == "Tm":
                nums = [v for k, v in stack if k == "f"]
                if len(nums) >= 6: x, y = nums[-2], nums[-1]
            elif op in ("Td", "TD"):
                nums = [v for k, v in stack if k == "f"]
                if len(nums) >= 2: x += nums[-2]; y += nums[-1]
            elif op in ("Tj", "TJ", "'", '"'):
                txt = ""
                for k, v in stack:
                    if k == "s": txt += winansi(v)
                    elif k == "h":
                        cm = cmaps.get(font)
                        if cm:
                            txt += "".join(cm.get(int.from_bytes(v[j:j + 2], "big"), "") for j in range(0, len(v), 2))
                if txt.strip(): out.append((x, y, txt))
            stack = []
    return out

_lock = threading.Lock()
_open = {}
def remote(url):
    with _lock:
        if url not in _open: _open[url] = open_remote(url) + (threading.Lock(),)
        return _open[url]

def page_words(url, idx):
    rf, rd, lk = remote(url)
    with lk:          # one reader per file is not safe to share between threads
        return _page_words(rd, idx)

def _page_words(rd, idx):
    node = find_page(rd, idx)
    res = node["/Resources"].get_object()
    cmaps = {}
    for k, v in res.get("/Font", {}).items():
        fo = v.get_object()
        if "/ToUnicode" in fo:
            cmaps[k[1:]] = parse_cmap(fo["/ToUnicode"].get_object().get_data())
    cont = node["/Contents"]
    co = cont.get_object()
    if isinstance(co, list) or co.__class__.__name__ == "ArrayObject":
        data = b"\n".join(x.get_object().get_data() for x in co)
    else:
        data = co.get_data()
    return words_of(data, cmaps)

def page_lines(words, cols=((0, 190), (190, 370), (370, 9999))):
    """Words grouped into reading order: header line(s) first, then column by column, top to bottom."""
    if not words: return []
    top = max(y for _, y, _ in words)
    head = sorted([w for w in words if w[1] > top - 6], key=lambda w: w[0])
    body = [w for w in words if w[1] <= top - 6]
    lines = [" ".join(t.strip() for _, _, t in head)]
    for a, b in cols:
        cw = sorted([w for w in body if a <= w[0] < b], key=lambda w: (-round(w[1] / 3), w[0]))
        cur, cy = [], None
        for x, y, t in cw:
            if cy is not None and abs(y - cy) > 3:
                lines.append(" ".join(cur)); cur = []
            cur.append(t.strip()); cy = y
        if cur: lines.append(" ".join(cur))
    return lines

if __name__ == "__main__":
    url = sys.argv[1]
    for idx in map(int, sys.argv[2:]):
        print("=== idx", idx); print("\n".join(page_lines(page_words(url, idx)))[:3000])
