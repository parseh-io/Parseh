# SPDX-License-Identifier: GPL-3.0-or-later
"""MANY EDITS OF ONE BOOK, OR OF ONE VIDEO, AT ONE MOMENT (lib/pathlock.py): two tabs, or two devices.  Each edit reads the file,
changes one piece and writes it whole.  Each is a thread in the server's own handler, and each reading takes a while, so
that edits nobody keeps apart would all read the same file and lose each other's change every time."""
import json
import os
import shutil
import sys
import threading
import time
from unittest import mock

import door
from fn import ROOT, test

MINI, FILM = "books/english/mini-en", "eN5wX7zA9bC"


class Turn:
    """pathlock's lock (the same thread may take it twice), made of what the clock can see waiting."""
    def __init__(self):
        self.free, self.whose, self.n = threading.Condition(), None, 0

    def __enter__(self):
        me = threading.get_ident()
        with self.free:
            while self.whose not in (None, me):
                self.free.wait()
            self.whose, self.n = me, self.n + 1

    def __exit__(self, *_e):
        with self.free:
            self.n -= 1
            if not self.n:
                self.whose = None
                self.free.notify_all()


def at_once(t, d, folder, module, reading, calls):
    """Every call at one moment -> the answers, in the calls' order."""
    import pathlock
    pathlock._LOCKS[pathlock.key(folder)] = Turn()
    real, got = getattr(module, reading), [None] * len(calls)

    def slow(path):
        out = real(path)
        time.sleep(0.15)
        return out

    def one(i, path, body):
        data = json.dumps(body).encode()
        wire = door._Wire(("POST %s HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nConnection: close\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n" % (path, door.PORT, len(data))).encode() + data)
        d.serve.Handler(wire, ("127.0.0.1", 50000 + i), door._Nobody())
        got[i] = door.Answer(bytes(wire.heard))
    err, sys.stderr = sys.stderr, open(os.devnull, "w")
    try:
        with mock.patch.object(module, reading, slow), mock.patch.object(d.serve.Handler, "_rebuild_reader", lambda *_a: None):
            for i, call in enumerate(calls):
                threading.Thread(target=one, args=(i, *call)).start()
            t.clock.move(60)
    finally:
        sys.stderr = err
    return got


@test("a book's chunks, all edited at once")
def _(t):
    import texwrite
    d = t.door()
    book = t.tmp / "root" / MINI
    shutil.copytree(ROOT / "tests/fixtures" / MINI, book, ignore=shutil.ignore_patterns("reader"))
    chunks = lambda: texwrite.read_chunks(str(book / "ch1.tex"))
    want = {i: "edited at once %d" % i for i in range(len(chunks()))}
    got = at_once(t, d, book, texwrite, "_read", [("/%s/reader/__edit/chunk" % MINI, {"index": i, "fields": {"en": v}}) for i, v in want.items()])
    t.all(got, lambda r: r is not None and r.status == 200, "every edit is answered as made")
    t.eq((len(want) >= 6, {i: c.get("en") for i, c in enumerate(chunks())}), (True, want), "and every one, six or more, is in the chapter")
    t.eq([p for p in os.listdir(book) if p.endswith(".tmp")], [], "nothing half-written is left")


@test("a video's notes, all edited at once")
def _(t):
    import annwrite
    d = t.door()
    film = t.tmp / "root/youtube/videos/english" / FILM
    shutil.copytree(ROOT / "tests/fixtures/videos/english" / FILM, film, dirs_exist_ok=True)
    pieces = lambda: {(s, c): x.get("note") for s, g in enumerate(annwrite.read(str(film))["segments"]) for c, x in enumerate(g.get("chunks") or []) if not x.get("plain")}
    want = {w: "a note at once %d.%d" % w for w in pieces()}
    got = at_once(t, d, film, annwrite, "read", [("/youtube/api/edit", {"video": FILM, "segment": s, "chunk": c, "fields": {"note": v}}) for (s, c), v in want.items()])
    t.all(got, lambda r: r is not None and r.status == 200, "every edit is answered as made")
    t.eq((len(want) >= 6, pieces()), (True, want), "and every one, six or more, is in the video's file")
    t.eq([p for p in os.listdir(film) if p.endswith(".tmp")], [], "nothing half-written is left")
