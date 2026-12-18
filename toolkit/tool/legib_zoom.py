"""Legibility check (LEGIBILITY.md): a 2x close-up of part of a page picture drawn by legib_pages.py.

Usage:  python3 legib_zoom.py <out> <key> <x0> <y0> <x1> <y1> <close-up.png>
  x0 y0 x1 y1: a box in pixels of <out>/pages/<key>.png (150 dpi; about 1250 x 1660 for a Record page).
"""
import os, sys

from PIL import Image

if len(sys.argv) != 8: sys.exit(__doc__)
out, key = sys.argv[1], sys.argv[2]
x0, y0, x1, y1 = map(int, sys.argv[3:7])
im = Image.open(os.path.join(out, 'pages', key + '.png')).crop((x0, y0, x1, y1))
im.resize((im.size[0] * 2, im.size[1] * 2), Image.LANCZOS).save(sys.argv[7])
