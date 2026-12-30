# SPDX-License-Identifier: GPL-3.0-or-later
"""A SERVER OF FILES THAT MISBEHAVES, WITH NO PORT (a0.8.8): the same handler a real server would have, answering over a connection held in
memory.  Everything above the connection is the real thing: Python's own reading of an address, a redirect, an error, a body cut short.
Internal: under tests/, which no release carries.

    srv = Server(); url = srv.serve("/a", Served(body, cut=1000)); download.fetch(url, dest); srv.seen; srv.close()
"""
import email.utils
import http.server
import io
import socket
import threading
import time

import clock


class Served:
    """One file the test server serves, and how it misbehaves."""

    def __init__(self, body, etag='"v1"', modified=True, length=True,
                 ranges=True, head=True, cut=None, trickle=0.0,
                 range_etag=None, if_range=True):
        self.body = body
        self.etag = etag
        self.modified = (email.utils.formatdate(1_700_000_000, usegmt=True)
                         if modified else None)
        self.length = length          # announce Content-Length
        self.ranges = ranges          # honour Range at all
        self.head = head              # answer HEAD (else 405)
        self.cut = cut                # the next GET sends this many bytes and hangs up
        self.trickle = trickle        # seconds to sleep between 16 kB blocks
        self.range_etag = range_etag  # the ETag a 206 claims (a lying server)
        self.if_range = if_range      # honour If-Range (else: a range of whatever it has now)

    def change(self, body, etag):
        self.body, self.etag = body, etag
        self.modified = email.utils.formatdate(1_800_000_000, usegmt=True)


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"     # one request a connection: a cut is a close

    def log_message(self, *a):
        pass

    def do_HEAD(self):
        self._answer(head=True)

    def do_GET(self):
        self._answer(head=False)

    def _answer(self, head):
        srv = self.server
        srv.seen.append((self.command, self.path, dict(self.headers)))
        f = srv.files.get(self.path)
        if f is None:
            self.send_error(404)
            return
        if head and not f.head:
            self.send_error(405)
            return
        body, status, first = f.body, 200, 0
        want = self.headers.get("Range")
        if want and f.ranges and not head:
            cond = self.headers.get("If-Range")
            if not cond or not f.if_range or cond in (f.etag, f.modified):
                first = int(want.split("=")[1].split("-")[0])
                if first >= len(body):
                    self.send_response(416)
                    self.send_header("Content-Range", "bytes */%d" % len(body))
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                status = 206
        part = body[first:]
        self.send_response(status)
        if status == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d"
                             % (first, len(body) - 1, len(body)))
        etag = f.range_etag if (status == 206 and f.range_etag) else f.etag
        if etag:
            self.send_header("ETag", etag)
        if f.modified:
            self.send_header("Last-Modified", f.modified)
        if f.length:
            self.send_header("Content-Length", str(len(part)))
        self.end_headers()
        if head:
            return
        if f.cut is not None:
            part, f.cut = part[:f.cut], None
        for i in range(0, len(part), 16384):
            try:
                self.wfile.write(part[i:i + 16384])
                self.wfile.flush()
            except OSError:
                return
            if f.trickle:
                self.wfile.rest(f.trickle)


class Sent(io.RawIOBase):
    """What the server sent, its rests between two pieces with it: a rest is taken when the reader comes to it."""
    def __init__(self):
        self.parts, self.at = [], 0

    readable = writable = lambda self: True

    def write(self, data):
        self.parts.append(bytes(data))
        return len(data)

    def rest(self, seconds):
        self.parts.append(seconds)

    def readinto(self, into):
        while self.parts and not isinstance(self.parts[0], bytes):
            # two jobs at once wait for each other at a lock, which the tests' clock cannot see: theirs is a real moment
            (time.sleep if threading.current_thread() is threading.main_thread() else clock.REAL["sleep"])(self.parts.pop(0))
        if not self.parts:
            return 0
        piece = self.parts[0][self.at:self.at + len(into)]
        into[:len(piece)] = piece
        self.at += len(piece)
        if self.at >= len(self.parts[0]):
            self.parts.pop(0)
            self.at = 0
        return len(piece)


class Wire:
    """One connection: what was said to it is read by the handler when the answer is first asked for."""
    def __init__(self, server):
        self.server, self.said, self.heard = server, bytearray(), None

    def sendall(self, data, *_a):
        self.said += data

    def makefile(self, *_a, **_k):
        if self.heard is None:
            self.heard = Sent()
            here = self

            class One(Handler):
                def setup(self):
                    self.rfile, self.wfile = io.BytesIO(bytes(here.said)), here.heard

                def finish(self):
                    pass
            One(None, ("127.0.0.1", 50000), self.server)
        return io.BufferedReader(self.heard, 4096)

    def settimeout(self, _s):
        pass

    setsockopt = lambda self, *_a: None
    close = shutdown = lambda self, *_a: None


class Server:
    PORT = 8765

    def __init__(self):
        self.files, self.seen, self.real = {}, [], socket.create_connection
        self.httpd = self
        socket.create_connection = self.connect

    def connect(self, address, *_a, **_k):
        if address != ("127.0.0.1", self.PORT):
            raise ConnectionRefusedError(111, "Connection refused")
        return Wire(self)

    def url(self, path):
        return "http://127.0.0.1:%d%s" % (self.PORT, path)

    def serve(self, path, served):
        self.files[path] = served
        return self.url(path)

    def gets(self, path):
        return [h for m, p, h in self.seen if m == "GET" and p == path]

    def close(self):
        socket.create_connection = self.real
