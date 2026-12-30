# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SERVER'S DOOR, ASKED WITHOUT A SERVER (a0.8.8).  Internal: under tests/, which no release carries.

serve.Handler is what answers every request of Parseh's.  Here it is given a request as bytes and what it writes is read
back: no socket, no port, no thread, no serve.main(), and every store in a folder in memory.  It is Parseh's own code
from the request line to the last byte of the answer, so what a page test is given (tests/smart/scenes.py) is what the
server says, and a function test of a route needs nothing more.

    d = Door(tree)                          serve imported, every store of Parseh's pointed at `tree` (a Path)
    r = d.get("/words/it-en/")              r.status, r.headers (a dict, lower case), r.body (bytes), r.text, r.json
    r = d.post("/words/api/next", {...})    any of put, patch, delete too; `cookies={...}`, `headers={...}`
    Door(tree, app=True)                    the app mode: PARSEH_APP and a key, whose cookie every request carries
"""
import io
import json
import os
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KEY = "smart-test-key-0123456789abcdefghijklmnopqrs"
PORT = 8000                             # the number the pages are told; nobody listens on it


def paths():
    for folder in ("tests/lib", "tests", "markdown/exlex", "markdown/app", "youtube/lib", "lib", "."):
        p = str(ROOT / folder)
        if p in sys.path:
            sys.path.remove(p)
        sys.path.insert(0, p)


class Answer:
    def __init__(self, raw, printed=""):
        head, _, self.body = raw.partition(b"\r\n\r\n")
        lines = head.decode("latin-1").split("\r\n")
        self.status = int(lines[0].split(" ")[1])
        self.headers, self.cookies = {}, []
        for line in lines[1:]:
            k, _, v = line.partition(": ")
            if k.lower() == "set-cookie":
                self.cookies.append(v)
            else:
                self.headers[k.lower()] = v
        self.printed = printed

    text = property(lambda self: self.body.decode("utf-8"))
    json = property(lambda self: json.loads(self.body))


class _Wire:
    """A connection that is two pieces of memory."""
    def __init__(self, said):
        self.said, self.heard = said, bytearray()

    def makefile(self, mode="rb", *_a, **_k):
        return io.BytesIO(self.said)

    def sendall(self, data):
        self.heard += data

    def settimeout(self, _s):
        pass

    setsockopt = lambda self, *_a: None
    gettimeout = lambda self: None


class _Nobody:
    """What a request asks of the server it came through."""
    server_address, ssl_ctx = ("127.0.0.1", PORT), None

    def shutdown(self):
        raise AssertionError("a test's request asked the server to stop")


class _Own(io.TextIOBase):
    """What is printed while a request is answered, kept for the request; what another thread prints meanwhile goes where it
    would have gone without the request."""
    def __init__(self, under, said):
        self.under, self.said, self.thread = under, said, threading.get_ident()

    def _to(self):
        return self.said if self.said is not None and threading.get_ident() == self.thread else self.under

    def write(self, x):
        return self._to().write(x)

    def flush(self):
        self._to().flush()

    def writable(self):
        return True

    def __getattr__(self, name):                # encoding, buffer, fileno, isatty
        return getattr(self.under, name)


class Door:
    def __init__(self, tree, app=False):
        paths()
        self.tree = Path(tree)
        self.app = app
        for k in [k for k in os.environ if k.startswith("PARSEH_APP")]:
            del os.environ[k]
        if app:
            os.environ.update(PARSEH_APP="android", PARSEH_APP_KEY=KEY, PARSEH_APP_DEVICE="smart-device",
                              PARSEH_APP_NAME="Smart phone", PARSEH_APP_PORT=str(PORT))
        import serve
        import appmode
        appmode.reload()
        self.serve = serve
        self._point()

    def _point(self):
        import audiofile
        import tree
        audiofile.ffmpeg = lambda: None
        tree.point(self.tree)
        self.serve.RUN.update(host="127.0.0.1", port=PORT, scheme="http")

    def ask(self, method, path, body=None, headers=None, cookies=None):
        data = b"" if body is None else body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        h = {"Host": "127.0.0.1:%d" % PORT, "User-Agent": "smart", "Connection": "close"}
        if method not in ("GET", "HEAD"):
            h.update({"Content-Type": "application/json", "Content-Length": str(len(data)), "Origin": "http://127.0.0.1:%d" % PORT,
                      "Sec-Fetch-Site": "same-origin"})
        jar = {"parseh_app_key": KEY, "parseh_mode": "mobile"} if self.app else {}
        jar.update(cookies or {})
        if jar:
            h["Cookie"] = "; ".join("%s=%s" % kv for kv in jar.items())
        h.update(headers or {})
        return self.raw(method, path, data, h)

    def raw(self, method, path, data, h):
        """The request as it is on the wire: `h` is every header it has."""
        data = data or b""
        raw = ("%s %s HTTP/1.1\r\n" % (method, path) + "".join("%s: %s\r\n" % kv for kv in h.items()) + "\r\n").encode("utf-8") + data
        return Answer(*self.through(_Wire(raw), "%s %s" % (method, path), printed=True))

    def through(self, wire, what, address=("127.0.0.1", 50000), printed=False):
        """The bytes serve.Handler answers to what is on the wire."""
        said = io.StringIO()
        mine = {n: _Own(getattr(sys, n), said) for n in ("stderr", "stdout")}
        for n, own in mine.items():
            setattr(sys, n, own)
        try:
            self.serve.Handler(wire, address, _Nobody())
        finally:
            for n, own in mine.items():
                if getattr(sys, n) is own:      # (another thread's own redirection, begun meanwhile, is let be)
                    setattr(sys, n, own.under)
                own.said = None
        if "Traceback" in said.getvalue():
            raise AssertionError("the server's own traceback, asked %s:\n%s" % (what, said.getvalue()[-3000:]))
        if not wire.heard:
            raise AssertionError("no answer at all to %s: %s" % (what, said.getvalue()[-2000:]))
        return (bytes(wire.heard), said.getvalue()) if printed else bytes(wire.heard)

    get = lambda self, path, **k: self.ask("GET", path, **k)
    post = lambda self, path, body=None, **k: self.ask("POST", path, {} if body is None else body, **k)
    put = lambda self, path, body=None, **k: self.ask("PUT", path, {} if body is None else body, **k)
    delete = lambda self, path, body=None, **k: self.ask("DELETE", path, body, **k)
