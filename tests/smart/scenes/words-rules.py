# SPDX-License-Identifier: GPL-3.0-or-later
"""What the function tests of the Words door share (scene.LOADED["words-rules"])."""
import contextlib
import copy
import json
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone

import wordpack
import words_fixture
import wordstore

class Look:
    """Several things read of one answer, said as one check: a red shows each that is not as it should be."""
    def __init__(self):
        self.bad, self.n, self.under = [], 0, []

    def _add(self, ok, seen, msg=""):
        self.n += 1
        if not ok:
            at = " ".join([*self.under, str(msg)]).strip()
            self.bad.append(("%d. %s: %s" % (self.n, at, seen)) if at else "%d. %s" % (self.n, seen))

    def eq(self, got, want, msg=""):
        self._add(got == want, "got %r, want %r" % (got, want), msg)

    def ok(self, v, msg=""):
        self._add(bool(v), "got %r" % (v,), msg)

    def has(self, part, whole, msg=""):
        self._add(part in whole, "%r is not in %r" % (part, whole), msg)

    def lacks(self, part, whole, msg=""):
        self._add(part not in whole, "%r is in %r" % (part, whole), msg)

    def fail(self, msg=""):
        raise AssertionError(msg)

    @contextlib.contextmanager
    def raises(self, kind, saying="", msg=""):
        """What must be refused.  -> as unittest's: .exception, once it is over."""
        e = Refusal()
        try:
            yield e
        except kind as x:
            e.exception = x
            self._add(re.search(saying, str(x)), "it said %r" % str(x), msg)
        else:
            self._add(False, "nothing was refused", msg)

    raises_saying = raises

    @contextlib.contextmanager
    def sub(self, *what, **more):
        self.under.append(" ".join([str(x) for x in what] + ["%s=%s" % kv for kv in more.items()]))
        try:
            yield
        finally:
            self.under.pop()

    def said(self, t, name):
        t.ok(self.n and not self.bad, name, "\n".join(self.bad) or "nothing was read")


class Refusal:
    exception = None


class Case:
    """What the tests of one kind stand on: setUp() before each, tearDown() and what after() was given once it is over."""
    def __init__(self, t):
        self.t, self.look, self.tmp, self.last = t, Look(), str(t.tmp), []

    def setUp(self):
        pass

    def tearDown(self):
        pass

    def after(self, fn, *a, **k):
        self.last.append(lambda: fn(*a, **k))

    def put(self, *patches):
        """Stand-ins (mock.patch), taken away when the test is over."""
        for p in patches:
            p.start()
            self.after(p.stop)


def on(kind):
    """@test("...") @on(Kind) def _(t, me): what the test reads with me.look is said as one check."""
    def put(fn):
        def run(t):
            me = kind(t)
            try:
                me.setUp()
                fn(t, me)
                if me.look.n:
                    me.look.said(t, "each thing it reads is as it should be")
            finally:
                try:
                    me.tearDown()
                finally:
                    for f in reversed(me.last):
                        f()
        return run
    return put


TZ = timezone(timedelta(hours=1))
T0 = datetime(2026, 12, 3, 10, 0, tzinfo=TZ)


def no_clock():
    raise AssertionError("the store read the clock")


class Store(Case):
    """A pair of its own for every test, with a pack made by hand, and a store that may not read the clock."""
    pair = ("it", "en")
    builder = staticmethod(words_fixture.italian)

    def setUp(self):
        for mod, name, value in ((wordpack, "CORPUS_DIR", os.path.join(self.tmp, "corpus")),
                                 (wordstore, "WORDS_DIR", os.path.join(self.tmp, "words")),
                                 (wordstore, "_wall", no_clock)):
            old = getattr(mod, name)
            setattr(mod, name, value)
            self.after(setattr, mod, name, old)
        wordstore._SCHED.clear()
        wordstore._PACKS.clear()
        if self.builder:
            self.builder(wordpack.path_for(*self.pair)).close()

    def rebuild(self, edit):
        """Change the pack as a rebuild would (a new file: new mtime and size)."""
        path = wordpack.path_for(*self.pair)
        c = sqlite3.connect(path)
        edit(c)
        c.commit()
        c.close()
        st = os.stat(path)
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 10 ** 9))

    def sdir(self):
        return os.path.join(wordstore.pair_dir(*self.pair), "schedule")

    def files(self):
        try:
            return sorted(os.listdir(self.sdir()))
        except OSError:
            return []

    def sched(self, key):
        with open(os.path.join(self.sdir(), wordstore.file_of(key)), encoding="utf-8") as fh:
            return json.load(fh)

    def study(self, now, result="right", n=1, flt=None, **extra):
        out = []
        for _ in range(n):
            r = wordstore.next(*self.pair, flt or {}, now)
            if r["state"] != "ok":
                break
            outcome = {"form": r["post"]["form"], "result": result, "ref": r["post"]["ref"],
                       "trans": r["post"]["trans"], **extra}
            a = wordstore.answer(*self.pair, r["unit"], outcome, now, reps=r["post"]["reps"])
            out.append((r, a))
            now += timedelta(seconds=5)
        return out
