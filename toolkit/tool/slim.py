"""Make scanned-page PDFs smaller: turn each grayscale page scan into a sharp 300 dpi black-and-white
image (lossless JBIG2), keeping the hidden text layer so the pages stay searchable."""
import io, os, subprocess, tempfile, sys
from PIL import Image, ImageFilter
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, NumberObject

def otsu(img):
    h = img.histogram()[:256]
    total = sum(h); sum_all = sum(i * c for i, c in enumerate(h))
    wb = sb = 0.0; best = (0, 128)
    for t in range(256):
        wb += h[t]
        if wb == 0: continue
        wf = total - wb
        if wf == 0: break
        sb += t * h[t]
        mb, mf = sb / wb, (sum_all - sb) / wf
        between = wb * wf * (mb - mf) ** 2
        if between > best[0]: best = (between, t)
    return best[1]


def to_jbig2(im):
    """PIL grayscale image (about 150 dpi) -> (jbig2 bytes, width, height) at twice the resolution."""
    g = im.convert("L").filter(ImageFilter.MedianFilter(3))
    th = round(0.88 * otsu(g))
    up = g.resize((g.width * 2, g.height * 2), Image.LANCZOS) if g.width < 2000 else g   # high-resolution scans stay as they are
    bw = up.point(lambda v: 255 if v > th else 0).convert("1")
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "p.png")
        bw.save(p)
        r = subprocess.run(["jbig2", "-p", p], capture_output=True, cwd=td)
        if r.returncode != 0 or not r.stdout:
            raise RuntimeError("jbig2 failed: " + r.stderr.decode()[:200])
        return r.stdout, bw.width, bw.height


def slim(pdf_bytes):
    rd = PdfReader(io.BytesIO(pdf_bytes))
    w = PdfWriter(clone_from=rd)
    changed = 0
    for page in w.pages:
        res = page.get("/Resources")
        if not res: continue
        xo = res.get_object().get("/XObject")
        if not xo: continue
        for name, ref in xo.get_object().items():
            x = ref.get_object()
            if x.get("/Subtype") != "/Image": continue
            f = x.get("/Filter")
            f = f if isinstance(f, str) else (f[0] if f else None)
            if f not in ("/DCTDecode", "/JPXDecode") or int(x.get("/Width", 0)) < 600: continue
            im = Image.open(io.BytesIO(x._data))
            data, iw, ih = to_jbig2(im)
            x._data = data
            x[NameObject("/Filter")] = NameObject("/JBIG2Decode")
            x[NameObject("/ColorSpace")] = NameObject("/DeviceGray")
            x[NameObject("/BitsPerComponent")] = NumberObject(1)
            x[NameObject("/Width")] = NumberObject(iw)
            x[NameObject("/Height")] = NumberObject(ih)
            for k in ("/DecodeParms", "/Decode", "/SMask"):
                if k in x: del x[k]
            changed += 1
    out = io.BytesIO(); w.write(out)
    return out.getvalue(), changed


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    data, n = slim(open(src, "rb").read())
    open(dst, "wb").write(data)
    print(n, "images", os.path.getsize(src), "->", len(data))
