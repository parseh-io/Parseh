# SPDX-License-Identifier: GPL-3.0-or-later
"""WHY A BOOK OR A VIDEO IS NOT IN THE DECK, IN A PERSON'S WORDS (a0.8.11; lib/wordpack.py unread_why, lib/wordown.py): what is wrong, with which of its
files, and what to do; what Python said, and where the file is on the disk, are in the log and not on the page."""
import contextlib
import errno
import io
import json
import os
from pathlib import Path
from unittest.mock import patch

from fn import test
import scene
import wordown
import wordpack
import wordstore
import words_shelf_fixture as SF

W = scene.LOADED["words-rules"]
on = W.on
T0 = W.T0
BOOK, FILM = "book:rotto", "video:vrotto"


class Deck(W.Tree):
    """The Italian deck, whose own shelf is read, and then a book and a video of two sentences that the tests break."""

    def setUp(self):
        super().setUp()
        for x in (wordstore._PACKS, wordstore._SCHED, wordown._FAILED, wordown._ANY, wordown._LOOKED, wordown._PRINTS, wordown._ASKED):
            x.clear()
        SF.shelf(self.dirs["books"], self.dirs["videos"])
        rows, entries = SF.corpus_and_dict()
        self.corpus("it", "en", rows)
        self.dictionary("it", entries)
        self.build().close()
        wordown.refresh("it", "en")
        lines = [("Il cane dorme nel prato verde.", "The dog sleeps in the green meadow."), ("Il gatto guarda la luna piena.", "The cat watches the full moon.")]
        self.book = Path(SF.book(self.dirs["books"], "rotto", "Un libro rotto", lines))
        self.film = Path(SF.video(self.dirs["videos"], "vrotto", "Un film rotto", lines))

    def read(self, topic):
        """(why its row says, what the log got) once the shelf has been read."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            wordown._read_or_say(("it", "en"))
        row = {x["topic"]: x for x in wordown.state("it", "en")["titles"]}[topic]
        return row["why"] if row["state"] == "failed" else "it is %s" % row["state"], out.getvalue()


def sub(p, a, b):
    p.write_text(p.read_text(encoding="utf-8").replace(a, b), encoding="utf-8")


def video_says(me, **kw):
    p = me.film / "video.json"
    p.write_text(json.dumps(dict(json.loads(p.read_text(encoding="utf-8")), **kw)), encoding="utf-8")


COPY = ". Put back a good copy of it"
TEXT = " is not readable text. Save it again as UTF-8 text, or put back a good copy of it"
LANG = "its file %s names a language Parseh does not know"
# what is done to it, which title, what its row says, and what of Python's the log has
BROKEN = {
    "a book with no main.tex": (lambda me: (me.book / "main.tex").unlink(), BOOK,
                                "its file main.tex is missing. Put it back, or bring the book here again from a good copy", "FileNotFoundError"),
    "a video with no annotations.json": (lambda me: (me.film / "annotations.json").unlink(), FILM,
                                         "its file annotations.json is missing. Put it back, or bring the video here again from a good copy", "FileNotFoundError"),
    "a chapter that is not UTF-8": (lambda me: (me.book / "ch1.tex").write_bytes((me.book / "ch1.tex").read_bytes() + "perché".encode("latin-1")), BOOK,
                                    "its file ch1.tex" + TEXT, "UnicodeDecodeError"),
    "a video's text that is not UTF-8": (lambda me: (me.film / "annotations.json").write_bytes(b'{"segments": "\xf2"}'), FILM,
                                         "its file annotations.json" + TEXT, "UnicodeDecodeError"),
    "a book.json that is not UTF-8": (lambda me: (me.book / "book.json").write_bytes(b'{"title": "\xf2"}'), BOOK, "its file book.json" + TEXT, "UnicodeDecodeError"),
    "a book.json cut short": (lambda me: (me.book / "book.json").write_text('{"slug": "ro', encoding="utf-8"), BOOK, "its file book.json is damaged" + COPY, "JSONDecodeError"),
    "a video.json cut short": (lambda me: (me.film / "video.json").write_text('{"id": "vr', encoding="utf-8"), FILM, "its file video.json is damaged" + COPY, "JSONDecodeError"),
    "a video.json of another shape": (lambda me: (me.film / "video.json").write_text("[]", encoding="utf-8"), FILM, "its file video.json is damaged" + COPY, "AttributeError"),
    "an annotations.json cut short": (lambda me: (me.film / "annotations.json").write_text('{"segments": [', encoding="utf-8"), FILM,
                                      "its file annotations.json is damaged" + COPY, "JSONDecodeError"),
    "an annotations.json of another shape": (lambda me: (me.film / "annotations.json").write_text("[1]", encoding="utf-8"), FILM,
                                             "its file annotations.json is damaged" + COPY, "AttributeError"),
    "half a character": (lambda me: sub(me.film / "annotations.json", "dorme", "dorme \\ud800"), FILM, "its file annotations.json is damaged" + COPY, "UnicodeEncodeError"),
    "a language nobody knows": (lambda me: video_says(me, language="qq"), FILM, LANG % "video.json", "KeyError"),
    "a language that is a number": (lambda me: video_says(me, language=5), FILM, LANG % "video.json", "AttributeError"),
    "a brace that is not closed": (lambda me: sub(me.book / "ch1.tex", "full moon.}", "full moon."), BOOK,
                                   "its file ch1.tex has something Parseh cannot read at line 7. Mend it there", "ValueError"),
}
for what, (break_it, topic, says, python) in BROKEN.items():
    @test("why: " + what)
    @on(Deck)
    def _(t, me, break_it=break_it, topic=topic, says=says, python=python):
        break_it(me)
        why, log = me.read(topic)
        t.eq(why, says, "the row says what is wrong with which file, and what to do")
        t.ok("words: the title %s was not read: %s" % (topic, python) in log, "the log has Python's words", log)


# what the disk answers for one file, whoever runs the tests
def refusing(name, e):
    import builtins
    real = open

    def open_(f, *a, **kw):
        if isinstance(f, (str, Path)) and str(f).endswith(name):
            raise OSError(e, os.strerror(e), str(f))
        return real(f, *a, **kw)
    return patch.object(builtins, "open", open_)


for what, e, topic, name, says in (
        ("a chapter Parseh may not read", errno.EACCES, BOOK, "rotto/ch1.tex", "Parseh is not allowed to read its file ch1.tex. Let it read that file"),
        ("a video.json Parseh may not read", errno.EACCES, FILM, "vrotto/video.json", "Parseh is not allowed to read its file video.json. Let it read that file"),
        ("a disk that fails", errno.EIO, FILM, "vrotto/annotations.json", "its file annotations.json could not be read from the disk"),
        ("a full disk", errno.ENOSPC, FILM, "vrotto/annotations.json", "there is no room left on the disk")):
    @test("why: " + what)
    @on(Deck)
    def _(t, me, e=e, topic=topic, name=name, says=says):
        with refusing(name, e):
            t.eq(me.read(topic)[0], says, "the row")


@test("why: anything else is one plain sentence")
@on(Deck)
def _(t, me):
    real = wordpack.shelf_read

    def odd(x):
        if x["name"] == "rotto":
            raise RuntimeError("generator raised StopIteration in /data/x.py")
        return real(x)
    with patch.object(wordpack, "shelf_read", odd):
        why, log = me.read(BOOK)
    t.eq(why, "something in it is not as Parseh expects it", "the row")
    t.ok("RuntimeError: generator raised StopIteration in /data/x.py" in log, "the log has the rest", log)


@test("why: a file in a folder of the book is named with it, and one elsewhere by its bare name")
@on(Deck)
def _(t, me):
    (me.book / "text").mkdir()
    (me.book / "text" / "ch1.tex").write_bytes(b"\\begin{frank}\xf2")
    (me.book / "ch1.tex").unlink()
    sub(me.book / "main.tex", "{ch1", "{text/ch1")
    t.eq(me.read(BOOK)[0], "its file text/ch1.tex" + TEXT, "inside")
    meta = json.loads((me.book / "book.json").read_text(encoding="utf-8"))
    (me.book / "book.json").write_text(json.dumps(dict(meta, main="../other/main.tex")), encoding="utf-8")
    t.eq(me.read(BOOK)[0], "its file main.tex is missing. Put it back, or bring the book here again from a good copy", "elsewhere")


@test("why: what stopped the whole pair is said without Python's words, to the card and to Study")
@on(Deck)
def _(t, me):
    for e, says in ((RuntimeError("list index out of range at /data/x.py"), "something went wrong in Parseh that it did not expect"),
                    (MemoryError(), "there was not enough memory free")):
        def stop(*_a, _e=e, **_kw):
            raise _e
        out = io.StringIO()
        with patch.object(wordown, "_read_shown", stop), contextlib.redirect_stdout(out):
            wordown._read_or_say(("it", "en"))
        t.eq(wordown.state("it", "en")["why"], says, "the card")
        r = wordstore.next("it", "en", {"topic": BOOK, "only": "1"}, T0)
        t.eq((r["state"], r.get("why")), ("done", says), "Study")
        t.ok("%s: %s" % (type(e).__name__, e) in out.getvalue(), "the log has the rest", out.getvalue())


@test("why: read by the app's second process, what it said of a title is in this one's log")
@on(Deck)
def _(t, me):
    import types
    import appmode
    import inproc
    said = "words: the title %s was not read: FileNotFoundError: x\n[]\n" % BOOK
    out = io.StringIO()
    with patch.object(appmode, "on", lambda: True), patch.object(inproc, "way", lambda: "process"), contextlib.redirect_stdout(out), \
            patch.object(inproc, "run_python", lambda *_a, **_kw: types.SimpleNamespace(returncode=0, stdout=said, stderr="")):
        t.ok(wordown._read_apart(("it", "en"), ()), "it was read there")
    t.eq(out.getvalue(), said.split("\n")[0] + "\n", "that line, and not its answer")
