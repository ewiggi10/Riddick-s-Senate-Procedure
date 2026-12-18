"""Split a chapter's pub/ folder into publish_files batches.

publish_files takes at most 256 files and 64 MiB per call, so a big chapter goes up in several calls:
the first creates the artifact, the rest are patch calls. Each batch here has at most 250 files and
60 MiB; index.html, data.json, lib/ and fig/ go in the first one, so the page itself is there from
the start.

Usage:  python3 batches.py <site>/pub <folder>
Writes <folder>/batch0.json, batch1.json, ...: each a list of {"as": served path, "path": file on disk},
ready to pass as publish_files' files.
"""
import json
import os
import sys

MAX_FILES, MAX_BYTES = 250, 60 * 2**20

OUT, DEST = sys.argv[1].rstrip('/'), sys.argv[2]
os.makedirs(DEST, exist_ok=True)
entries = sorted(os.path.relpath(os.path.join(dp, n), OUT) for dp, _, ns in os.walk(OUT) for n in ns)
first = [e for e in entries if e in ('index.html', 'data.json') or e.startswith(('lib/', 'fig/'))]
rest = [e for e in entries if e not in first]
size = lambda e: os.path.getsize(os.path.join(OUT, e))
batches, cur = [], list(first)
used = sum(size(e) for e in first)
for e in rest:
    if len(cur) >= MAX_FILES or used + size(e) > MAX_BYTES:
        batches.append(cur)
        cur, used = [], 0
    cur.append(e)
    used += size(e)
if cur:
    batches.append(cur)
for i, b in enumerate(batches):
    print(f"batch {i}: {len(b)} files, {sum(size(e) for e in b) / 2**20:.1f} MiB")
    with open(os.path.join(DEST, f"batch{i}.json"), "w") as fh:
        json.dump([{"as": e, "path": os.path.join(OUT, e)} for e in b], fh)
print(f"total {len(entries)} files, {sum(size(e) for e in entries) / 2**20:.1f} MiB (one version may hold 256 MiB)")
