# SPDX-License-Identifier: GPL-3.0-or-later
"""One writer at a time of the words store and of the lexicon, between two Parseh on one folder (lib/onewriter.py).
The other Parseh is another opening of the same hidden file, which the system keeps apart as it does another
process's; a real process, and one killed: tests/test_onewriter.py."""
import fcntl
import os
import types
from unittest import mock

from fn import test
import glosslexicon
import onewriter
import wordstore

def busy(path):
    """Is the file held by another: asked at once, never waited for."""
    with open(path, "a+b") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


@test("one writer: held until the outermost end, and by nobody after it")
def _(t):
    path = os.path.join(str(t.tmp), ".store.lock")
    lock = onewriter.Lock(path)
    with lock:
        with lock:                      # a function that holds it calls one that takes it again
            pass
        t.eq(busy(path), True, "still held after the inner one ended")
    t.eq(busy(path), False, "let go at the outer end")


@test("one writer: one lock for a path, however it is written")
def _(t):
    (t.tmp / "real").mkdir()
    os.symlink(t.tmp / "real", t.tmp / "link")
    with onewriter.of(str(t.tmp / "real" / ".store.lock")), onewriter.of(str(t.tmp / "link" / ".store.lock")) as lock:
        t.eq(lock._deep, 2, "a thread that takes both waits for nobody")


@test("one writer: with no folder yet the lock makes none, and refuses nobody")
def _(t):
    folder = os.path.join(str(t.tmp), "not-made")
    with onewriter.Lock(os.path.join(folder, ".store.lock")) as lock:
        t.eq(lock._deep, 1, "held by this process alone")
    t.eq(os.path.exists(folder), False, "no folder made")


@test("one writer: on Windows the wait goes on past the ten seconds one try lasts")
def _(t):
    calls = []

    def locking(fd, how, n):
        calls.append(how)
        if len(calls) == 1:
            raise OSError(36, "Resource deadlock avoided")      # what LK_LOCK says after its ten tries
    fake = types.SimpleNamespace(LK_LOCK="lock", LK_UNLCK="unlock", locking=locking)
    with mock.patch.object(onewriter, "fcntl", None), mock.patch.object(onewriter, "msvcrt", fake, create=True):
        with onewriter.Lock(os.path.join(str(t.tmp), ".store.lock")):
            t.eq(calls, ["lock", "lock"], "asked again, and held")
    t.eq(calls, ["lock", "lock", "unlock"], "and let go")


@test("one writer: a pair's schedules and a lexicon's file are written under it")
def _(t):
    root = os.path.join(str(t.tmp), "words")
    os.makedirs(root)
    with mock.patch.object(wordstore, "WORDS_DIR", root):
        with wordstore._lock(wordstore.pair_dir("it", "en")):
            t.eq(busy(os.path.join(root, ".it-en.lock")), True, "the pair's own")
            t.eq(busy(os.path.join(root, ".fr-en.lock")), False, "no other pair waits for it")
    seen = []
    lex = os.path.join(str(t.tmp), "lexicon")
    lock = os.path.join(lex, ".it-en.db.lock")
    write, schema = glosslexicon._write, glosslexicon._opened
    with mock.patch.object(glosslexicon, "LEXICON_DIR", lex), \
            mock.patch.object(glosslexicon, "_opened", lambda *a: (seen.append(("made", busy(lock))), schema(*a))[1]), \
            mock.patch.object(glosslexicon, "_write", lambda *a: (seen.append(("word", busy(lock))), write(*a))[1]):
        glosslexicon.compile_words("it", "en", ["zzz"])
        glosslexicon.close_all()
    t.eq(seen, [("made", True), ("word", True)], "the file made, and a word written")
    t.eq(busy(lock), False, "and let go")
