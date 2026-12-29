# SPDX-License-Identifier: GPL-3.0-or-later
"""A Parseh that is KILLED and started again over the same tree (a0.7.5 P4: nothing lost to a restart).

    app = Restartable(env)          serve.main in the app mode, through tests/appmode_harness.py
    app.kill()                      SIGKILL: no handler runs, no file is closed
    app.start()                     the same tree, the same port, the same environment
    app.ask(method, path, body)     (status, bytes, response), with the launch key

    files = FileServer({"de.bin": data}, rate=2_000_000)
    files.url, files.sent            what it has sent, counted in bytes (Range answered with 206, ETag kept)
"""
import hashlib
import http.client
import http.server
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

import heldport        # noqa: E402
from test_appmode import APP_ENV, KEY, tmp_tree    # noqa: E402


class Restartable(object):
    def __init__(self, env=None, network=None, second_python=False, start=True):
        self.tmp = tmp_tree()
        self.held = heldport.Held()
        self.port = self.held.port
        (self.tmp / "config").mkdir(exist_ok=True)
        net = dict(network or {"lan": False, "vpn": False}, port=self.port)
        (self.tmp / "config" / "network.json").write_text(json.dumps(net), encoding="utf-8")
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir(exist_ok=True)
        fake = bin_dir / "openssl"
        fake.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        fake.chmod(0o755)
        e = {k: v for k, v in os.environ.items() if not k.startswith("PARSEH_APP")}
        e.update(APP_ENV)
        e.update(env or {})
        e["PATH"] = str(bin_dir)
        if not second_python:
            e["APPTEST_NO_SECOND_PYTHON"] = "1"
        e["PYTHONDONTWRITEBYTECODE"] = "1"
        self.env = e
        self.proc = None
        self.runs = 0
        if start:
            self.start()

    def start(self, limit=60):
        self.runs += 1
        self.log = open(self.tmp / ("server-%d.log" % self.runs), "wb")
        held, self.held = self.held or heldport.Held(self.port), None       # a start again: on the same port
        self.proc = held.popen([sys.executable, str(ROOT / "tests" / "appmode_harness.py"),
                                      "serve", str(self.tmp), str(self.port)],
                                     cwd=str(ROOT), env=self.env, stdout=self.log, stderr=subprocess.STDOUT)
        end = time.time() + limit
        while time.time() < end:
            if self.proc.poll() is not None:
                raise AssertionError("the server stopped: %s" % self.said())
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.5).close()
                return
            except OSError:
                time.sleep(0.05)
        raise AssertionError("the server did not start: %s" % self.said())

    def said(self):
        self.log.flush()
        return (self.tmp / ("server-%d.log" % self.runs)).read_text(encoding="utf-8", errors="replace")[-4000:]

    def kill(self):
        self.proc.send_signal(signal.SIGKILL)
        self.proc.wait(10)
        self.log.close()

    def ask(self, method, path, body=None, key=KEY, headers=None, timeout=60):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        h = {"Host": "127.0.0.1:%d" % self.port}
        if key is not None:
            h["Cookie"] = "parseh_app_key=" + key
        h.update(headers or {})
        data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode("utf-8"))
        if data is not None:
            h.setdefault("Content-Type", "application/json")
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        out = (r.status, r.read(), r)
        c.close()
        return out

    def json(self, method, path, body=None, **kw):
        code, data, _r = self.ask(method, path, body, **kw)
        try:
            return code, json.loads(data or b"null")
        except ValueError:
            return code, {"raw": data[:300].decode("utf-8", "replace")}

    def work(self):
        """The first /__work answer, as the shell reads it."""
        return self.json("GET", "/__work")[1]

    def stop(self):
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        try:
            self.log.close()
        except Exception:                               # noqa: BLE001
            pass
        shutil.rmtree(str(self.tmp), ignore_errors=True)


class FileServer(object):
    """Files over http with ETag and Range, sent at `rate` bytes a second, every byte counted."""

    def __init__(self, files, rate=2_000_000):
        self.files = dict(files)
        self.rate = rate
        self.sent = 0
        self.asks = []
        self.lock = threading.Lock()
        me = self

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def _head(self, send):
                name = self.path.lstrip("/")
                data = me.files.get(name)
                if data is None:
                    self.send_response(404)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                etag = '"%s"' % hashlib.sha256(data).hexdigest()[:16]
                start = 0
                rng = self.headers.get("Range")
                ifr = self.headers.get("If-Range")
                if rng and rng.startswith("bytes=") and (not ifr or ifr == etag):
                    start = int(rng[6:].split("-")[0] or 0)
                me.asks.append((name, start))
                if start:
                    self.send_response(206)
                    self.send_header("Content-Range", "bytes %d-%d/%d" % (start, len(data) - 1, len(data)))
                else:
                    self.send_response(200)
                self.send_header("ETag", etag)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(len(data) - start))
                self.end_headers()
                if not send:
                    return
                step = 32 * 1024
                pos = start
                try:
                    while pos < len(data):
                        chunk = data[pos:pos + step]
                        self.wfile.write(chunk)
                        with me.lock:
                            me.sent += len(chunk)
                        pos += len(chunk)
                        time.sleep(len(chunk) / float(me.rate))
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def do_GET(self):
                self._head(True)

            def do_HEAD(self):
                self._head(False)

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.httpd.daemon_threads = True
        self.url = "http://127.0.0.1:%d" % self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def until(fn, limit=60, step=0.05, what="it"):
    end = time.time() + limit
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(step)
    raise AssertionError("%s did not happen in %ss" % (what, limit))
