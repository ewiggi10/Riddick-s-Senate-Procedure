"""Cut every cited Record page range out of govinfo's day files, check each page, and shrink the result.

Input: a jobs JSON (list of {key, file, pages: [{url, gfirst, glast, printed, title, date}]}).
Output: PDFs under OUT/<file>, and a results JSON with what was checked for each page.
"""
import io, json, os, re, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, os.path.dirname(__file__))
from cutrange import open_remote, cut
from slim import slim
from pypdf import PdfReader, PdfWriter

# Words counted on each cut page, for the "How this link was checked" notes. A chapter's fixes file can set its own
# under "config": {"keywords": [[name, regex], ...]} (give that file as the 5th argument); these are for Unanimous Consent.
KEYWORDS = [("unanimous consent", r"unanimous[\s-]+consent"), ("agreement", r"agreement"), ("objection", r"object")]


def page_texts(pdf_bytes):
    with tempfile.NamedTemporaryFile(suffix=".pdf") as t:
        t.write(pdf_bytes); t.flush()
        n = len(PdfReader(t.name).pages)
        out = []
        for i in range(1, n + 1):
            r = subprocess.run(["pdftotext", "-layout", "-f", str(i), "-l", str(i), t.name, "-"], capture_output=True, text=True)
            out.append(r.stdout)
        return out


def head(t, n=4):
    return "\n".join([l for l in t.splitlines() if l.strip()][:n])


def has_num(s, num):
    """Page number in a header, allowing the scan's odd spacing and common misreadings."""
    s2 = s.translate(str.maketrans("lIOoSB", "110058"))
    return re.search(r"(?<!\d)" + r"\s?".join(str(num)) + r"(?!\d)", s2) is not None


def chamber(t):
    h = re.sub(r"\s+", "", head(t).upper())
    if "SENATE" in h: return "Senate"
    if "HOUSE" in h: return "House"
    if "EXTENSION" in h: return "Extensions"
    return None


_open_lock = threading.Lock()


def cut_granule_pages(url, idxs):
    rf, rd = open_remote(url)
    n = int(rd.trailer["/Root"].get_object()["/Pages"].get_object()["/Count"])
    idxs = [i for i in idxs if 0 <= i < n]
    return cut(rd, idxs), idxs, n


def do_job(job, out_dir):
    pages_out, writer_parts = [], []
    for pg in job["pages"]:
        idx = pg["printed"] - pg["gfirst"]
        data, idxs, n = cut_granule_pages(pg["url"], [idx])
        t = page_texts(data)[0] if idxs else ""
        found = idx if idxs and has_num(head(t), pg["printed"]) else None
        if found is None:      # look at neighbouring pages in the same day file
            near = [idx + d for d in (1, -1, 2, -2, 3, -3)]
            d2, idx2, _ = cut_granule_pages(pg["url"], near)
            texts = page_texts(d2) if idx2 else []
            for i, tt in zip(idx2, texts):
                # Senators (2026-12-17): a neighbour that shows its own number is that page, even when its date line holds
                # the wanted number too ("4 ... January 3" taken for the masthead page 3 of January 3, 1957)
                if i + pg["gfirst"] != pg["printed"] and has_num(head(tt), i + pg["gfirst"]) and not has_num(head(tt)[:12], pg["printed"]): continue
                if has_num(head(tt), pg["printed"]):
                    found = i
                    data, _, _ = cut_granule_pages(pg["url"], [i]); t = tt
                    break
        flat = re.sub(r"\s+", " ", t)
        pages_out.append(dict(printed=pg["printed"], idx=found if found is not None else idx, header_ok=found is not None,
                              chamber=chamber(t), kw={k: len(re.findall(p, flat, re.I)) for k, p in KEYWORDS},
                              chars=len(flat)))
        writer_parts.append(data)
    w = PdfWriter()
    for part in writer_parts:
        for p in PdfReader(io.BytesIO(part)).pages: w.add_page(p)
    buf = io.BytesIO(); w.write(buf)
    raw = buf.getvalue()
    small, nimg = raw, 0  # cut out only, never converted: the owner's rule (2026-12-15) is that a cited page stays as govinfo gives it
    path = os.path.join(out_dir, job["file"])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "wb").write(small)
    return dict(key=job["key"], file=job["file"], size=len(small), raw=len(raw), pages=pages_out)


def save(done, res_path):
    """Write the results file whole or not at all, so a run that is stopped part way leaves a readable file to resume from."""
    json.dump(list(done.values()), open(res_path + ".tmp", "w"))
    os.replace(res_path + ".tmp", res_path)


if __name__ == "__main__":
    jobs = json.load(open(sys.argv[1])); out_dir = sys.argv[2]; res_path = sys.argv[3]
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    if len(sys.argv) > 5: KEYWORDS = [tuple(k) for k in json.load(open(sys.argv[5]))["config"]["keywords"]]
    done = {}
    if os.path.exists(res_path):
        done = {r["key"]: r for r in json.load(open(res_path))}
    todo = [j for j in jobs if not j.get("nofile") and (j["key"] not in done or not os.path.exists(os.path.join(out_dir, j["file"])))]
    print(len(jobs), "jobs,", len(todo), "to do", flush=True)
    t0 = time.time(); lock = threading.Lock(); count = 0
    with ThreadPoolExecutor(workers) as ex:
        futs = {ex.submit(do_job, j, out_dir): j for j in todo}
        for f in as_completed(futs):
            j = futs[f]
            try:
                r = f.result()
            except Exception as e:
                r = dict(key=j["key"], file=j["file"], error=repr(e)[:300])
            with lock:
                done[j["key"]] = r; count += 1
                if count % 10 == 0 or "error" in r:
                    save(done, res_path)
                    print(f"{count}/{len(todo)} {time.time() - t0:.0f}s", r.get("error", ""), flush=True)
    save(done, res_path)
    nofile = {j["key"] for j in jobs if j.get("nofile")}
    bad = [r for r in done.values() if r["key"] not in nofile and ("error" in r or not all(p["header_ok"] for p in r.get("pages", [])))]
    print("done;", len(bad), "need a look;", sum(r.get("size", 0) for r in done.values()) // 1024, "KB total")
