# SPDX-License-Identifier: GPL-3.0-or-later
"""WHO MAY ASK WHETHER A THING IS ON THE SHELF (serve.py `_add_door`): GET /__add/video (a0.8.8) stands behind the gates GET /__add/book
stands behind, and is answered with the same words by each: the launch key, the device let in, the name of this computer, the app mode."""
import shutil
from pathlib import Path

import door
from fn import test
from scene import LOADED

VIDEO = "eN5wX7zA9bC"
FIX = Path(__file__).resolve().parents[2] / "fixtures"
BOOK, FILM = "/__add/book?book=german/mini-de", "/__add/video?video=" + VIDEO
OTHER = {"Origin": "https://evil.example", "Referer": "https://evil.example/x", "Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "cors"}


def asked(d, path, ip="127.0.0.1", key=door.KEY, host="127.0.0.1:%d" % door.PORT, method="GET", more=None):
    """-> [status, the headers but the date and the length, the body]"""
    h = dict({"Host": host, "Connection": "close"}, **(more or {}))
    cookies = "; ".join(x for x in (key and "parseh_app_key=" + key, h.pop("Cookie", "")) if x)
    if cookies:
        h["Cookie"] = cookies
    wire = door._Wire(("%s %s HTTP/1.1\r\n" % (method, path) + "".join("%s: %s\r\n" % x for x in h.items()) + "\r\n").encode())
    r = door.Answer(d.through(wire, "%s %s" % (method, path), address=(ip, 50000)))
    return [r.status, {k: v for k, v in r.headers.items() if k not in ("date", "content-length")}, r.text]


def shelf(d):
    root = Path(d.serve.ROOT)
    for x in ("books/german/mini-de", "youtube/videos/english/" + VIDEO):
        shutil.copytree(FIX / x.replace("youtube/", ""), root / x, dirs_exist_ok=True)


@test("the two doors of the shelf refuse the same, word for word")
def _(t):
    import network
    d = LOADED["app"].door(t, app=True)
    shelf(d)
    LAN = "192.168.1.20"
    for who, how, status, says in (
            ("a device not let in", dict(ip=LAN), 403, "code"),
            ("a device not let in, with no launch key", dict(ip=LAN, key=None), 403, "answers only the app that started it"),
            ("a device with a cookie of another's making", dict(ip=LAN, more={"Cookie": "parseh_device=0123456789abcdef"}), 403, "code"),
            ("another program of this device, with no launch key", dict(key=None), 403, "answers only the app that started it"),
            ("one with a wrong launch key", dict(key="x" * len(door.KEY)), 403, "answers only the app that started it"),
            ("a name of another site pointed at this computer", dict(host="evil.example"), 421, "not at evil.example"),
            ("a page of another origin, with no launch key", dict(key=None, more=OTHER), 403, "answers only the app that started it"),
            ("a write", dict(method="DELETE", more={"Sec-Fetch-Site": "same-origin"}), 404, "")):
        book, film = asked(d, BOOK, **how), asked(d, FILM, **how)
        t.eq(film, book, who + ": the video's door answers as the book's")
        t.eq([film[0], says in film[2], '"here"' in film[2]], [status, True, False], who + ": refused, and told nothing of the shelf")
    token = network.remember("a tablet", LAN)
    for who, how in (("the app's own page", {}), ("a device let in", dict(ip=LAN, more={"Cookie": "parseh_device=" + token})), ("a page of another origin", dict(more=OTHER))):
        book, film = asked(d, BOOK, **how), asked(d, FILM, **how)
        t.eq([film[0], film[1], '"here": true' in film[2]], [200, book[1], True], who + ": answered as the book's, with the same headers")
        t.eq([k for k in film[1] if k.startswith("access-control")], [], who + ": and no other site's page is allowed to read it")


@test("with no app there is no such door")
def _(t):
    d = LOADED["app"].door(t)
    shelf(d)
    for ip in ("127.0.0.1", "192.168.1.20"):
        book, film = asked(d, BOOK, ip=ip, key=None), asked(d, FILM, ip=ip, key=None)
        t.eq([film == book, film[0], '"here"' in film[2]], [True, 404 if ip == "127.0.0.1" else 403, False], ip + ": the video's door answers as the book's")
