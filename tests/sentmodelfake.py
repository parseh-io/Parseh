# SPDX-License-Identifier: GPL-3.0-or-later
"""A made-up sentence model and a made-up download of it, for the suites (tests/smart/fn/words-sentmodel.py and its journey,
tests/sentmodel_harness.py).  Nothing here touches the network beyond 127.0.0.1, and nothing is PyTorch.

    wheel(name, version, local)   the bytes of a tiny wheel pip installs as `name` (with __version__)
    Server(files)                 an HTTP server of these {path: bytes}, with ranges and ETags, slowed on asking
    use(server, folder)           lib/sentmodelpins.py and lib/getsentmodel.py pointed at that server and folder
    FAKE_WORKER                   a program that answers lib/sentmodelworker.py's protocol from the texts alone
"""
import base64
import hashlib
import http.server
import io
import os
import sys
import threading
import time
import zipfile


def wheel(name, version, local=""):
    """(file name, bytes) of a pure-Python wheel of one module, whose __version__ is version + local."""
    dist = "%s-%s.dist-info" % (name, version)
    files = {"%s/__init__.py" % name: '__version__ = "%s%s"\n' % (version, local),
             dist + "/METADATA": "Metadata-Version: 2.1\nName: %s\nVersion: %s\n" % (name, version),
             dist + "/WHEEL": "Wheel-Version: 1.0\nGenerator: parseh-test\nRoot-Is-Purelib: true\nTag: py3-none-any\n"}
    record = []
    for path, text in files.items():
        data = text.encode()
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
        record.append("%s,sha256=%s,%d" % (path, digest, len(data)))
    record.append(dist + "/RECORD,,")
    files[dist + "/RECORD"] = "\n".join(record) + "\n"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for path, text in files.items():
            z.writestr(path, text)
    return "%s-%s-py3-none-any.whl" % (name, version), buf.getvalue()


class Server:
    """{path: bytes} over HTTP on 127.0.0.1, with Range and a strong ETag (lib/download.py resumes only then).
    `slow[path]` seconds per 64 KB; `fail[path]` an HTTP status; `requests` every (path, Range) asked."""

    def __init__(self, files):
        self.files, self.slow, self.fail, self.requests = dict(files), {}, {}, []
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                path = self.path.split("?")[0]
                outer.requests.append((path, self.headers.get("Range")))
                if path in outer.fail:
                    self.send_error(outer.fail[path])
                    return
                data = outer.files.get(path)
                if data is None:
                    self.send_error(404)
                    return
                etag = '"%s"' % hashlib.sha1(data).hexdigest()
                start, status = 0, 200
                rng = self.headers.get("Range")
                if rng and rng.startswith("bytes=") and self.headers.get("If-Range") in (None, etag):
                    start = int(rng[6:].split("-")[0])
                    status = 206
                self.send_response(status)
                self.send_header("ETag", etag)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(len(data) - start))
                if status == 206:
                    self.send_header("Content-Range", "bytes %d-%d/%d" % (start, len(data) - 1, len(data)))
                self.end_headers()
                step = 1 << 16
                try:
                    for k in range(start, len(data), step):
                        self.wfile.write(data[k:k + step])
                        if outer.slow.get(path):
                            time.sleep(outer.slow[path])
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.httpd.daemon_threads = True
        self.url = "http://127.0.0.1:%d" % self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


MODEL = {"config.json": b'{"model_type": "bert"}\n', "model.safetensors": os.urandom(3 << 20),
         "2_Dense/model.safetensors": b"dense" * 100}


def use(server, folder, model=None):
    """Points the pins at a made-up program (fake torch and transformers wheels) and model on `server`, and the
    getter at `folder`.  Returns the patches' undo."""
    import getsentmodel
    import sentmodelpins as pins
    model = dict(model or MODEL)
    rows = []
    for name, ver, local in (("torch", pins.TORCH_VERSION, "+cpu"), ("transformers", pins.TRANSFORMERS_VERSION, "")):
        fname, data = wheel(name, ver, local)
        server.files["/w/" + fname] = data
        rows.append((fname, server.url + "/w/" + fname, len(data), hashlib.sha256(data).hexdigest()))
    files = {}
    for name, data in model.items():
        server.files["/m/" + name] = data
        files[name] = (hashlib.sha256(data).hexdigest(), len(data))
    saved = (dict(pins.WHEELS), dict(pins.MODEL_FILES), pins.MODEL_URL, getsentmodel.FOLDER, dict(pins.KEPT))
    key = getsentmodel.platform_key()
    pins.WHEELS.clear()
    pins.WHEELS[key] = rows
    pins.MODEL_FILES.clear()
    pins.MODEL_FILES.update(files)
    pins.MODEL_URL = server.url + "/m/%(file)s"
    pins.KEPT[key] = 40 << 20
    getsentmodel.FOLDER = folder

    def undo():
        pins.WHEELS.clear()
        pins.WHEELS.update(saved[0])
        pins.MODEL_FILES.clear()
        pins.MODEL_FILES.update(saved[1])
        pins.MODEL_URL = saved[2]
        getsentmodel.FOLDER = saved[3]
        pins.KEPT.clear()
        pins.KEPT.update(saved[4])
    return undo


FAKE_WORKER = r'''
import json, sys, time
def score(a, b):
    sa, sb = set(a.lower().split()), set(b.lower().split())
    return round(len(sa & sb) / max(1, len(sa | sb)), 4)
for line in sys.stdin:
    ask = json.loads(line)
    op = ask.get("op")
    if op == "load":
        out = {"ok": True, "layers": 12}
    elif op == "score":
        if any(a == "SLOW" for a, _ in ask["pairs"]):
            time.sleep(30)
        out = {"ok": True, "scores": [score(a, b) for a, b in ask["pairs"]]}
    elif op == "links":
        out = {"ok": True, "links": [[[i, i, 1.0] for i in range(min(len(it["a_spans"]), len(it["b_spans"])))]
                                     for it in ask["items"]]}
    elif op == "die":
        sys.exit(3)
    else:
        out = {"ok": False, "error": "no such request"}
    sys.stdout.write(json.dumps(out) + "\n")
    sys.stdout.flush()
'''

# The made-up scorer of the contract (docs/words.md): PARSEH_SENTMODEL_FAKE names this file.
PIN = "fake-pin-1"


def status():
    return {"installed": True, "pin": PIN}


def knows(code):
    return code.split(".")[0] != "xx"


class _Scorer:
    pin = PIN

    def score(self, pairs):
        return [1.0 if a == b else 0.5 for a, b in pairs]

    def links(self, items, layer):
        return [[] for _ in items]

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def open(say=None, cancel=None):  # noqa: A001
    return _Scorer()


if __name__ == "__main__":
    sys.exit("a module for the suites")
