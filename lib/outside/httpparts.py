#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A file read in parts over HTTP, never fetched whole.

    f = httpparts.Remote(url, size=..., sha256=...)   one request: is it the file?
    f.prefetch([(start, length), ...])                the parts, a few at a time
    f.seek(n); f.read(k)                              then read as a local file

TWO COLLECTIONS NEED IT (6.8).  CoVoST's copy keeps the recordings in the same
Parquet files as the sentences (Persian into English 1.68 GB, English into each
language 13.8 GB), and Global Voices' English stories are one zip of 366 MB of
which a pair links a few hundred stories.  Both formats say where each piece is
-- Parquet in its footer, a zip in its central directory, both at the file's
end -- so a reader asks for the end, then for the pieces it needs, and nothing
else crosses the line.  Both servers answer a request for a part (`Range`,
seen 2026-12-04).

IS IT THE FILE?  A fixed file has its size and SHA-256 written in the reader's
code.  Hugging Face says the SHA-256 of the whole file before sending a byte
(`X-Linked-ETag`, on the redirect to its store) and its size (`X-Linked-Size`);
a server that says no digest is held to the size and to the ETag recorded with
it.  The bytes read are then checked by what the format carries: a zip's every
member by its CRC-32 (zipfile does it), Parquet's footer by a SHA-256 written
in covost.py.  A file that does not match is `Refused`, and nothing of it used.

`bytes` counts what came over the line, for the report and the page.

Standard library only.
"""
import http.client
import io
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import outside

BLOCK = 1 << 20        # parts nearer than this are fetched as one
# parts fetched at once.  CoVoST's text lies in two small parts per hundred
# recordings, each a request that waits half a second on the store (measured
# 4 December 2026): it is the waiting, not the bytes, that a fetch is made of.
# Hugging Face states limits only for its /resolve/ addresses (3,000 per five
# minutes; a CoVoST config makes 24), none for the store they redirect to; a
# store that says it is busy (429, 503) is waited for and asked again (BUSY_TRIES).
# Measured on one 36,179-row shard (727 parts), connections kept open: 4 at once
# 54 s, 24 at once 11.5 s, no busy answer
WORKERS = 16
TIMEOUT = 60
BUSY_TRIES = 5
BUSY_WAIT = 2.0        # seconds, doubled each time, unless the store says how long


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_plain = urllib.request.build_opener(_NoRedirect)


class _Busy(Exception):
    def __init__(self, wait):
        super().__init__("busy")
        self.wait = wait


def _retry_after(h, n):
    try:
        return max(0.0, min(60.0, float(h.get("Retry-After"))))
    except (TypeError, ValueError):
        return BUSY_WAIT * (2 ** n)


_conns = threading.local()     # (scheme, host, port) -> a connection kept open, one per thread


def _proxied(url):
    """Does urllib send this address through a proxy (the environment's)?  Then
    the connections kept open are not used: urllib knows the proxy, http.client
    does not."""
    host = urllib.parse.urlsplit(url).hostname or ""
    proxies = urllib.request.getproxies()
    scheme = urllib.parse.urlsplit(url).scheme
    return bool(proxies.get(scheme) or proxies.get("all")) and not urllib.request.proxy_bypass(host)


def _kept_get(url, headers):
    """GET over a connection this thread keeps open to the host -> (status,
    headers, body).  A connection the server closed is opened again once.
    Opening a connection is a TLS handshake each time: half of every part's
    wait at Hugging Face's store (4 December 2026)."""
    u = urllib.parse.urlsplit(url)
    key = (u.scheme, u.hostname, u.port)
    pool = getattr(_conns, "pool", None)
    if pool is None:
        pool = _conns.pool = {}
    path = (u.path or "/") + ("?" + u.query if u.query else "")
    for attempt in (1, 2):
        conn = pool.get(key)
        if conn is None:
            cls = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
            conn = pool[key] = cls(u.hostname, u.port, timeout=TIMEOUT)
        try:
            conn.request("GET", path, headers=headers)
            r = conn.getresponse()
            body = r.read()
            if r.getheader("Connection", "").lower() == "close" or r.version == 10:
                conn.close()
                pool.pop(key, None)
            return r.status, r.headers, body
        except (http.client.HTTPException, OSError):
            conn.close()
            pool.pop(key, None)
            if attempt == 2:
                raise


class Remote(io.RawIOBase):
    """A seekable, readable file whose bytes come from `url` in parts."""

    def __init__(self, url, size=None, sha256=None, etag=None, headers=None, opener=None):
        super().__init__()
        self.url = url
        self.headers = dict(outside.HEADERS, **(headers or {}))
        self._open = opener or urllib.request.urlopen
        self.bytes = 0            # what came over the line
        self.calls = 0
        self.pos = 0
        self._parts = {}          # start -> bytes, prefetched
        self._allowed = None      # [(start, length)]: only these may be fetched
        self._lock = threading.Lock()
        self.where = url          # where the bytes are: the redirect's target, once known
        self.size = self._check(size, sha256, etag)

    # ------------------------------------------------------------ the check
    def _check(self, size, sha256, etag):
        """Ask once, for the first byte, without following a redirect: a
        Hugging Face file names its digest on the redirect itself."""
        req = urllib.request.Request(self.url, headers=dict(self.headers, Range="bytes=0-0"))
        name = self.url.rsplit("/", 1)[-1]
        try:
            opener = _plain if self._open is urllib.request.urlopen else None
            r = (opener.open if opener else self._open)(req, timeout=TIMEOUT)
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308):
                r = e
            else:
                raise outside.Refused("%s could not be read (%s)" % (name, e))
        except (urllib.error.URLError, OSError) as e:
            raise outside.Refused("%s could not be read (%s)" % (name, e))
        with r:
            h = r.headers
            status = r.getcode() if hasattr(r, "getcode") else r.code
            said_sha = (h.get("X-Linked-ETag") or "").strip('"').lower() or None
            said_size = h.get("X-Linked-Size")
            if status in (301, 302, 303, 307, 308):
                self.where = h.get("Location") or self.url
                got_size = int(said_size) if said_size and said_size.isdigit() else None
                got_etag = None
                self.calls += 1
            else:
                body = r.read()
                self.bytes += len(body)
                self.calls += 1
                got_size = None
                cr = h.get("Content-Range") or ""
                if status == 206 and "/" in cr and cr.rsplit("/", 1)[1].isdigit():
                    got_size = int(cr.rsplit("/", 1)[1])
                elif status == 200:
                    raise outside.Refused("%s: the server does not send a part of a file, "
                                          "so it was not read" % name)
                got_etag = (h.get("ETag") or "").strip('"') or None
        if size is not None and got_size != size:
            raise outside.Refused("%s is not the file this Parseh was written for (%s bytes, "
                                  "not %s), so it was not used" % (name, got_size, size))
        if sha256 and said_sha and said_sha != sha256.lower():
            raise outside.Refused("%s is not the file this Parseh was written for (its "
                                  "SHA-256 is %s), so it was not used" % (name, said_sha))
        if sha256 and not said_sha and self.where != self.url:
            raise outside.Refused("%s: the server no longer says which file it is, so it "
                                  "was not used" % name)
        if etag and got_etag is not None and got_etag != etag:
            raise outside.Refused("%s has changed since this Parseh was written (ETag %s), "
                                  "so it was not used" % (name, got_etag))
        if got_size is None:
            raise outside.Refused("%s: the server does not say how big it is" % name)
        return got_size

    # --------------------------------------------------------- the parts
    def _ask(self, start, end):
        """One part -> its bytes; urllib.error.HTTPError for a refusal, _Busy for a busy store."""
        headers = dict(self.headers, Range="bytes=%d-%d" % (start, end))
        if self._open is urllib.request.urlopen and not _proxied(self.where):
            status, h, body = _kept_get(self.where, headers)
            if status in (429, 503):
                raise _Busy(_retry_after(h, 0))
            if status >= 400:
                raise urllib.error.HTTPError(self.where, status, "HTTP %d" % status, h, None)
            if status != 206:
                raise outside.Refused("%s: the server sent the whole file instead of a "
                                      "part, so it was not read" % self.url.rsplit("/", 1)[-1])
            return body
        req = urllib.request.Request(self.where, headers=headers)
        try:
            with self._open(req, timeout=TIMEOUT) as r:
                if r.getcode() != 206:
                    raise outside.Refused("%s: the server sent the whole file instead of a "
                                          "part, so it was not read" % self.url.rsplit("/", 1)[-1])
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                raise _Busy(_retry_after(e.headers or {}, 0))
            raise

    def _get(self, start, length):
        end = start + length - 1
        renewed, busy = False, 0
        while True:
            try:
                data = self._ask(start, end)
            except _Busy as b:
                busy += 1
                if busy >= BUSY_TRIES:
                    raise outside.Refused("%s could not be read (the server stayed busy)"
                                          % self.url.rsplit("/", 1)[-1])
                time.sleep(b.wait if b.wait else BUSY_WAIT * (2 ** busy))
                continue
            except urllib.error.HTTPError as e:
                # a store's signed address expires: ask the fixed address again
                if e.code in (401, 403) and not renewed and self.where != self.url:
                    renewed = True
                    self.size = self._check(self.size, None, None)
                    continue
                raise outside.Refused("%s could not be read (%s)" % (self.url.rsplit("/", 1)[-1], e))
            except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
                raise outside.Refused("%s could not be read (%s)" % (self.url.rsplit("/", 1)[-1], e))
            if len(data) != length:
                raise outside.Refused("%s: a part came back cut short" % self.url.rsplit("/", 1)[-1])
            with self._lock:
                self.bytes += len(data)
                self.calls += 1
            return data

    @staticmethod
    def coalesce(ranges, gap=BLOCK):
        """[(start, length)] merged where two are nearer than `gap`."""
        out = []
        for s, n in sorted((s, n) for s, n in ranges if n > 0):
            if out and s <= out[-1][0] + out[-1][1] + gap:
                ps, pn = out[-1]
                out[-1] = (ps, max(pn, s + n - ps))
            else:
                out.append((s, n))
        return out

    def prefetch(self, ranges, gap=BLOCK, workers=WORKERS):
        """Fetch these parts now, a few at a time, and keep them for read()."""
        merged = [(s, min(n, self.size - s)) for s, n in self.coalesce(ranges, gap)]
        merged = [(s, n) for s, n in merged if n > 0 and not self._held(s, n)]
        if self._allowed is not None:
            for s, n in merged:
                if not any(a <= s and s + n <= a + ln for a, ln in self._allowed):
                    raise ValueError("a part outside what is allowed: %d+%d" % (s, n))
        if not merged:
            return
        with ThreadPoolExecutor(max_workers=workers) as ex:
            for (s, _n), data in zip(merged, ex.map(lambda r: self._get(*r), merged)):
                self._parts[s] = data

    def allow(self, ranges):
        """From now on only these parts of the file may cross the line: a read
        elsewhere is answered with zero bytes, never fetched.  It is what
        keeps a recording out of CoVoST's read whatever the Parquet library
        asks for (it reads the last 64 kB of a file to find the footer, and
        that can reach into a column nobody wants)."""
        self._allowed = self.coalesce((self._allowed or []) + list(ranges), gap=0)

    def _fetch_window(self, start, n):
        """The bytes [start, start+n) where only allowed parts are fetched."""
        out = bytearray(n)
        for s, ln in self._allowed:
            a, b = max(s, start), min(s + ln, start + n)
            if a >= b:
                continue
            data = self._held(a, b - a)
            if data is None:
                data = self._get(a, b - a)
            out[a - start:b - start] = data
        return bytes(out)

    def drop(self):
        """Forget the parts fetched (the next ones are elsewhere)."""
        self._parts.clear()

    def _held(self, start, length):
        for s, b in self._parts.items():
            if s <= start and start + length <= s + len(b):
                return b[start - s:start - s + length]
        return None

    # ---------------------------------------------------------- a file
    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=io.SEEK_SET):
        if whence == io.SEEK_SET:
            self.pos = offset
        elif whence == io.SEEK_CUR:
            self.pos += offset
        else:
            self.pos = self.size + offset
        return self.pos

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        n = max(0, min(n, self.size - self.pos))
        if not n:
            return b""
        data = self._held(self.pos, n)
        if data is None:
            data = (self._get(self.pos, n) if self._allowed is None
                    else self._fetch_window(self.pos, n))
        self.pos += len(data)
        return data

    def readinto(self, b):
        data = self.read(len(b))
        b[:len(data)] = data
        return len(data)

    def readall(self):
        return self.read(-1)
