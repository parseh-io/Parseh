# SPDX-License-Identifier: GPL-3.0-or-later
"""THE NETWORK A SMART TEST GIVES PARSEH (a0.8.8).  Internal: under tests/, which no release carries.

    web.answers((r"^https://kaikki\\.org/.*Catalan", b"{...}", 1),      this address answers these bytes, after a second
                (r"^https://kaikki\\.org/.*Turkish", web.SILENT),       this one takes the question and never answers: Parseh's own limit ends it
                (r"^https://example\\.org/", web.REFUSED),             this one is not there
                (r"^https://example\\.net/", web.LOST),                this one hangs up without a word
                (r"^https://.*api", lambda url, data: b"..."),          and this one answers what it is asked
                (r"^https://x\\.org/", site))                          site.asked(request): the whole Request, headers and all; what it gives is the answer

What Parseh asks through urllib.request.urlopen is answered here, HEAD and Range too; an address with no answer is a red
that names it.  Nothing leaves the process.  The seconds are the clock's (clock.py): a page follows a download second by
second and nobody waits.  web.ASKED is every address asked, in order."""
import email.message
import io
import re
import time
import urllib.error
import urllib.request

SILENT, LOST, REFUSED = "silent", "lost", "refused"
SITES, ASKED = [], []


class Answer(io.BytesIO):
    def __init__(self, url, body, status=200, headers=None, head=False):
        super().__init__(b"" if head else body)
        self.url, self.status, self.code, self.reason = url, status, status, "OK"
        self.headers = self.msg = email.message.Message()
        for k, v in {"Content-Length": str(len(body)), **(headers or {})}.items():
            self.headers[k] = v

    def info(self):
        return self.headers

    def geturl(self):
        return self.url

    def getcode(self):
        return self.status

    def getheader(self, name, default=None):
        return self.headers.get(name, default)


def urlopen(req, data=None, timeout=None, **_k):
    if isinstance(req, str):
        req = urllib.request.Request(req, data=data)
    url = req.full_url
    ASKED.append(url)
    for pat, body, *more in SITES:
        if not re.search(pat, url):
            continue
        time.sleep(more[0] if more else 0)
        if body == REFUSED:
            raise urllib.error.URLError(ConnectionRefusedError(111, "Connection refused"))
        if body == SILENT:
            if not timeout:
                raise AssertionError("asked with no limit, and nobody answers: Parseh would wait for ever for %s" % url)
            time.sleep(timeout)
            raise urllib.error.URLError(TimeoutError("timed out"))
        if body == LOST:
            raise urllib.error.URLError(ConnectionResetError(104, "Connection reset by peer"))
        if hasattr(body, "asked"):
            return body.asked(req)
        if callable(body):
            body = body(url, req.data)
        m = re.match(r"bytes=(\d+)-(\d*)$", req.get_header("Range") or "")
        if m:
            a, z = int(m.group(1)), int(m.group(2) or len(body) - 1)
            return Answer(url, body[a:z + 1], 206, {"Content-Range": "bytes %d-%d/%d" % (a, z, len(body))})
        return Answer(url, body, head=req.get_method() == "HEAD")
    raise AssertionError("the test gives the network no answer for %s %s" % (req.get_method(), url))


def answers(*sites):
    SITES[:] = sites
    ASKED.clear()
    urllib.request.urlopen = urlopen
