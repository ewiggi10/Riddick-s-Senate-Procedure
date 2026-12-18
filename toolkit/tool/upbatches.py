#!/usr/bin/env python3
"""Make the upload_asset batches for a chapter kept as stored files (README step 11, "Too big for its own files").

Usage:  upbatches.py <site>/pub <folder>
Copies every PDF under pub/rec and pub/jrn into <folder> by a short numbered name (0001.pdf, ...) and writes
<folder>/up0.json, up1.json, ...: each a `files` list for one upload_asset call, at most 25 files and 60 MiB.
blobmap.py matches the stored files back to their paths by sha256 and size, so the names don't matter.
"""
import json, os, shutil, sys
PUB, OUT = sys.argv[1].rstrip('/'), sys.argv[2].rstrip('/')
os.makedirs(OUT, exist_ok=True)
files = sorted(os.path.join(d, f) for d in ('rec', 'jrn') if os.path.isdir(os.path.join(PUB, d))
               for f in os.listdir(os.path.join(PUB, d)) if f.endswith('.pdf'))
batches, cur, size = [], [], 0
for i, rel in enumerate(files, 1):
    src = os.path.join(PUB, rel); dst = os.path.join(OUT, f'{i:04d}.pdf')
    if os.path.exists(dst): os.remove(dst)
    shutil.copyfile(src, dst)        # a copy: upload_asset refuses a file with more than one hard link
    n = os.path.getsize(src)
    assert n <= 32 * 2**20, (rel, n)
    if cur and (len(cur) == 25 or size + n > 60 * 2**20):
        batches.append(cur); cur, size = [], 0
    cur.append({"name": f'{i:04d}.pdf', "path": dst}); size += n
if cur: batches.append(cur)
for k, b in enumerate(batches):
    json.dump(b, open(os.path.join(OUT, f'up{k}.json'), 'w'))
tot = sum(os.path.getsize(os.path.join(PUB, f)) for f in files)
print(f"{len(files)} PDFs, {tot / 2**20:.1f} MiB, {len(batches)} upload calls")
