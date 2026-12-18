"""Cut pages out of a remote PDF while downloading only the parts needed."""
import io, warnings, logging
from rangefile import RangeFile
from pypdf import PdfReader, PdfWriter
logging.getLogger("pypdf").setLevel(logging.ERROR)
warnings.filterwarnings("ignore")

def find_page(rd, idx):
    node = rd.trailer["/Root"].get_object()["/Pages"].get_object(); i = idx
    while node.get("/Type") == "/Pages":
        for kid in node["/Kids"]:
            ko = kid.get_object()
            cnt = ko.get("/Count", 1) if ko.get("/Type") == "/Pages" else 1
            if i < cnt:
                node = ko; break
            i -= cnt
        else:
            raise IndexError(idx)
    return node

def open_remote(url, local=None):
    rf = RangeFile(url, local=local)
    return rf, PdfReader(rf, strict=True)

def cut(rd, idxs):
    """idxs: 0-based page positions. Returns (pdf_bytes, page_objects)."""
    from pypdf._page import PageObject
    w = PdfWriter()
    for i in idxs:
        node = find_page(rd, i)
        if "/Annots" in node: del node["/Annots"]
        po = PageObject(rd, node.indirect_reference); po.update(node)
        w.add_page(po)
    buf = io.BytesIO(); w.write(buf)
    return buf.getvalue()
