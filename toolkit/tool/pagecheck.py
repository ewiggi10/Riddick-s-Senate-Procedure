"""Check govinfo's Riddick scan page by page: does each part's PDF page show the book page it should?

Usage: pagecheck.py [part ...]   (default: every part in chapter_pages.json). Reads riddick/all/GPO-RIDDICK-1992-<N>.pdf.
Prints the pages whose printed number is missing or different (missing: often a page with a table or a picture;
different: a page the scan repeats or puts out of order, such as p. 141 printed where p. 131 belongs in part 8).
"""
import json, os, re, subprocess, sys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "riddick")
CH = {int(k): tuple(v) for k, v in json.load(open(os.path.join(R, "chapter_pages.json"))).items()}

def printed(pdf, i):
    t = subprocess.run(["pdftotext", "-layout", "-f", str(i), "-l", str(i), pdf, "-"], capture_output=True, text=True).stdout
    lines = [l for l in t.splitlines() if l.strip() and not l.lstrip().startswith("VerDate")]
    ends = lines[:2] + lines[-2:]
    nums = []
    for l in ends:
        for m in re.finditer(r"(?<![\d,.-])(\d{1,4})(?![\d,.-])", l.translate(str.maketrans("lIO", "110"))):
            nums.append(int(m.group(1)))
    return nums

def main(parts):
    for k in parts:
        a, b = CH[k]
        pdf = os.path.join(R, "all", "GPO-RIDDICK-1992-%d.pdf" % k)
        n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout).group(1))
        if n != b - a + 1: print("part %d: %d PDF pages for book pages %d-%d" % (k, n, a, b))
        for i in range(1, n + 1):
            want = a + i - 1
            nums = printed(pdf, i)
            if want in nums: continue
            near = [x for x in nums if abs(x - want) <= 40 and x != want and 1 <= x <= 1610]
            print("part %d pdf page %d: book page %d %s" % (k, i, want, ("shows %s" % near) if near else "number not seen"))

if __name__ == "__main__":
    main([int(x) for x in sys.argv[1:]] or sorted(CH))
