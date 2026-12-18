#!/usr/bin/env python3
"""Point a chapter page at PDFs kept as the artifact's stored files (assets).

A chapter too big for an artifact's own files (256 MiB, 512 files) keeps its
rec/ and jrn/ PDFs as stored files instead (upload_asset; up to 1 GiB, 5000
files). Each stored file is served at /_blob/<id>, and the page looks a path
up in its <script id="blobs"> map before fetching it.

Usage:
  python3 blobmap.py <site>/pub <list_assets result .json> [folder ...]
    folders default to: rec jrn

The list_assets result is the JSON the list_assets tool returns (saved to a
file when it is large). Each PDF under the folders is matched to a stored
file by its sha256 and size, so no id is copied by hand. The map is written
into <site>/pub/index.html. Stops, changing nothing, if any PDF has no
stored file or more than one PDF has the same bytes.
"""
import hashlib, json, os, re, sys

def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    pub, listing = sys.argv[1], sys.argv[2]
    folders = sys.argv[3:] or ['rec', 'jrn']
    assets = json.load(open(listing))['assets']
    by_sum = {}
    for a in assets:
        by_sum.setdefault((a['sha256'], a['size_bytes']), []).append(a['opaque_id'])
    m, missing, seen = {}, [], {}
    for f in folders:
        d = os.path.join(pub, f)
        if not os.path.isdir(d):
            continue
        for n in sorted(os.listdir(d)):
            p = os.path.join(d, n)
            b = open(p, 'rb').read()
            key = (hashlib.sha256(b).hexdigest(), len(b))
            rel = f + '/' + n
            if key in seen:
                sys.exit(f'{rel} has the same bytes as {seen[key]}: cannot tell their stored files apart')
            seen[key] = rel
            ids = by_sum.get(key)
            if not ids:
                missing.append(rel)
            else:
                m[rel] = '/_blob/' + ids[0]
    if missing:
        sys.exit(f'{len(missing)} file(s) not stored yet, nothing changed: ' + ', '.join(missing[:20]))
    ip = os.path.join(pub, 'index.html')
    h = open(ip, encoding='utf-8').read()
    pat = re.compile(r'(<script id="blobs" type="application/json">)(.*?)(</script>)', re.S)
    if len(pat.findall(h)) != 1:
        sys.exit('index.html has no <script id="blobs"> (rebuild it with the current chapter_template.html)')
    h = pat.sub(lambda x: x.group(1) + json.dumps(m, sort_keys=True, separators=(',', ':')) + x.group(3), h)
    open(ip, 'w', encoding='utf-8').write(h)
    unused = len(assets) - len(m)
    print(f'mapped {len(m)} PDFs to stored files; {unused} stored file(s) not used by this page')

if __name__ == '__main__':
    main()
