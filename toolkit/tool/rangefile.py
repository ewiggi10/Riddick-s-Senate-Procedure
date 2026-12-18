"""A read-only file object that fetches only the blocks of a remote (or local) file it is asked for."""
import io, os, subprocess, hashlib, threading
_sizes, _lock = {}, threading.Lock()
BLOCK = 128 * 1024
CACHE = os.path.join(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")), "rcache")
os.makedirs(CACHE, exist_ok=True)

class RangeFile(io.RawIOBase):
    def __init__(self, url, size=None, local=None):
        self.url, self.local, self.pos, self.fetched = url, local, 0, 0
        self.blocks = {}
        self.size = size if size is not None else self._size()
    def _size(self):
        if self.local: return os.path.getsize(self.local)
        with _lock:
            if self.url in _sizes: return _sizes[self.url]
        r = subprocess.run(["curl", "-sS", "-L", "-r", "0-0", "-D", "-", "-o", "/dev/null", self.url], capture_output=True, text=True)
        for line in r.stdout.splitlines():
            if line.lower().startswith("content-range:"):
                n = int(line.split("/")[-1])
                with _lock: _sizes[self.url] = n
                return n
        raise RuntimeError("no content-range for " + self.url + " " + r.stdout[:200])
    def _block(self, i):
        if i in self.blocks: return self.blocks[i]
        a = i * BLOCK; b = min(self.size, a + BLOCK) - 1
        if self.local:
            with open(self.local, "rb") as f: f.seek(a); data = f.read(b - a + 1)
        else:
            key = hashlib.sha1(f"{self.url}|{i}".encode()).hexdigest()
            p = os.path.join(CACHE, key)
            if os.path.exists(p):
                data = open(p, "rb").read()
            else:
                for _ in range(4):
                    r = subprocess.run(["curl", "-sS", "-L", "--fail", "-r", f"{a}-{b}", self.url], capture_output=True)
                    if r.returncode == 0 and len(r.stdout) == b - a + 1: break
                else:
                    raise RuntimeError(f"range fetch failed {self.url} {a}-{b}")
                data = r.stdout
                tmp = "%s.%d.%d" % (p, os.getpid(), threading.get_ident())
                open(tmp, "wb").write(data); os.replace(tmp, p)
        self.fetched += len(data)
        self.blocks[i] = data
        return data
    def readable(self): return True
    def seekable(self): return True
    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else (self.pos + off if whence == 1 else self.size + off)
        return self.pos
    def tell(self): return self.pos
    def read(self, n=-1):
        if n is None or n < 0: n = self.size - self.pos
        n = max(0, min(n, self.size - self.pos))
        out = bytearray(); p = self.pos
        while len(out) < n:
            i = p // BLOCK; blk = self._block(i); off = p - i * BLOCK
            take = blk[off: off + (n - len(out))]
            if not take: break
            out += take; p += len(take)
        self.pos = p
        return bytes(out)
    def readinto(self, b):
        d = self.read(len(b)); b[:len(d)] = d; return len(d)
