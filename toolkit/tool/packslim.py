"""Make the chapter's packed PDFs smaller without changing any page (lossless).

Why: one version of an artifact may hold at most 256 MiB, and Amendments' packed files came to 262 MiB.
A Record page from govinfo stores its hidden text layer as about 8 separately compressed pieces.
Joining a page's pieces into one and compressing it at the highest setting, and storing the PDF's
small objects together in compressed object streams, saves about 4% of a Record file
(about 10 MiB for Amendments).

What stays exactly the same, and is checked for every page before a file is replaced:
  - every image (the scanned page) keeps its bytes as they were;
  - the text layer is the same bytes, only joined into one piece;
  - every other part of the page (fonts, sizes, links) decodes to the same thing.
A file that would not get smaller is left as it is.

Usage:  python3 packslim.py <site>/pub        (slims rec/, rid/ and jrn/ in place; pack.py also calls slim_tree)
Needs pikepdf (pip install pikepdf).
"""
import hashlib
import os
import sys

import pikepdf

FOLDERS = ('rec', 'rid', 'jrn')          # law/ keeps its files as cut (the Rules PDF has form fields)
GENERAL = {'/FlateDecode', '/LZWDecode', '/ASCII85Decode', '/ASCIIHexDecode', '/RunLengthDecode'}


def _filters(s):
    f = s.get('/Filter')
    if f is None:
        return []
    return [str(x) for x in f] if isinstance(f, pikepdf.Array) else [str(f)]


def _fp(o, depth=0, stack=()):
    """A fingerprint of an object that ignores how it is stored (compression, object numbers)."""
    if depth > 40:
        return 'deep'
    if isinstance(o, pikepdf.Object) and o.is_indirect:
        og = o.objgen
        if og in stack:
            return 'cycle'
        stack = stack + (og,)
    if isinstance(o, pikepdf.Stream):
        special = [f for f in _filters(o) if f not in GENERAL]
        if any(f not in GENERAL for f in _filters(o)):
            data = o.read_bytes(decode_level=pikepdf.StreamDecodeLevel.generalized) if special != _filters(o) else o.read_raw_bytes()
        else:
            data = o.read_bytes()
        d = {str(k): _fp(v, depth + 1, stack) for k, v in o.items() if k not in ('/Length', '/Filter', '/DecodeParms')}
        return ('stream', special, hashlib.sha256(data).hexdigest(), sorted(d.items()))
    if isinstance(o, pikepdf.Dictionary):
        return ('dict', sorted((str(k), _fp(v, depth + 1, stack)) for k, v in o.items() if k not in ('/Parent', '/P')))
    if isinstance(o, pikepdf.Array):
        return ('array', [_fp(v, depth + 1, stack) for v in o])
    return ('value', repr(o))


def _joined_contents(page):
    """The page's text-and-drawing instructions, all pieces joined the way qpdf joins them."""
    c = page.obj.get('/Contents')
    pieces = [] if c is None else ([c] if isinstance(c, pikepdf.Stream) else list(c))
    out, need_nl = b'', False
    for s in pieces:
        d = s.read_bytes()
        if need_nl:
            out += b'\n'
        out += d
        need_nl = not d.endswith(b'\n')
    return out


def _page_fp(page):
    rest = ('dict', sorted((str(k), _fp(v)) for k, v in page.obj.items() if k not in ('/Parent', '/Contents')))
    return hashlib.sha256(_joined_contents(page)).hexdigest(), rest


def slim(path):
    """Slim one PDF in place; returns (bytes before, bytes after). Raises if any page would change."""
    pikepdf.settings.set_flate_compression_level(9)
    tmp = path + '.slim.tmp'
    before = os.path.getsize(path)
    with pikepdf.open(path) as pdf:
        fp0 = [_page_fp(p) for p in pdf.pages]
        for p in pdf.pages:
            p.contents_coalesce()
        pdf.save(tmp, compress_streams=True, recompress_flate=True, deterministic_id=True,
                 object_stream_mode=pikepdf.ObjectStreamMode.generate)   # same input, same bytes
    with pikepdf.open(tmp) as pdf:
        fp1 = [_page_fp(p) for p in pdf.pages]
    if fp0 != fp1:
        os.remove(tmp)
        bad = [i for i, (a, b) in enumerate(zip(fp0, fp1)) if a != b] if len(fp0) == len(fp1) else 'page count'
        raise ValueError(f'slim would change {path}: pages {bad}')
    after = os.path.getsize(tmp)
    if after < before:
        os.replace(tmp, path)
        return before, after
    os.remove(tmp)
    return before, before


def slim_tree(out, folders=FOLDERS):
    """Slim every PDF under out/<folder>/; prints and returns the bytes saved."""
    b0 = b1 = n = 0
    for d in folders:
        top = os.path.join(out, d)
        if not os.path.isdir(top):
            continue
        for name in sorted(os.listdir(top)):
            if name.endswith('.pdf'):
                a, b = slim(os.path.join(top, name))
                b0 += a; b1 += b; n += 1
    print('slimmed %d files: %.2f -> %.2f MiB (saved %.2f MiB, every page checked unchanged)'
          % (n, b0 / 2**20, b1 / 2**20, (b0 - b1) / 2**20))
    return b0 - b1


if __name__ == '__main__':
    slim_tree(sys.argv[1].rstrip('/'))
