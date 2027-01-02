# SPDX-License-Identifier: GPL-3.0-or-later
"""What the function tests of the Words door share (scene.LOADED["words-rules"])."""
import contextlib
import copy
import json
import os
import re
import sqlite3
import tempfile
from datetime import datetime, timedelta, timezone

from unittest import mock
from unittest.mock import patch

import analyzer
import books
import corpus
import getanalysis
import getarasaac
import getsentmodel
import getsyn
import glossjob
import lookup
import test_wordpack as TP
import wordpack
import words_fixture
import wordstore
import writtensource
import ytpages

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
        # how long a build took is kept beside glossing's pace (lib/wordpace.py): in the test's own folder
        self.put(mock.patch.object(glossjob, "PACE_STORE", os.path.join(self.tmp, "glosspace.json")), mock.patch.dict(glossjob._PACE, clear=True))

    def setUp(self):
        pass

    def tearDown(self):
        pass

    def after(self, fn, *a, **k):
        self.last.append(lambda: fn(*a, **k))

    def over(self):
        """What after() was given, the last first."""
        while self.last:
            self.last.pop()()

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
                    me.over()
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


class Tree(Case):
    """A temporary Parseh tree every module is pointed at, with NO ANALYZER AND NO SENTENCE MODEL in it, whatever the
    computer running the tests has installed: the analyzer's backends are none (analyzer.reset(()), put back after the
    test), the analyzers' folder (lib/getanalysis.py FOLDER, through which the Arabic vocaliser is reached) and the
    sentence model's folder (lib/getsentmodel.py FOLDER) are the tree's own, empty.  A test that wants
    either brings its own stand-in (FakeAnalyzer, wordpack.build's sentence_model).  Without this, on a computer with
    the analyzer installed every build of this module took the analyzer's path, and with the sentence model installed
    the second of two builds kept the first's links and scores (NoAnalyzer's meta: "links": 44, "links_kept": 0
    against "links": 0, "links_kept": 44)."""

    def setUp(self):
        t = self.tmp = tempfile.mkdtemp(dir=self.t.tmp)           # set up again in a test, it is another tree
        self.dirs = {k: os.path.join(t, k) for k in ("corpus", "dict", "arasaac", "mt", "books", "videos", "words",
                                                           "written")}
        for d in self.dirs.values():
            os.makedirs(d)
        self.put(patch.object(corpus, "CORPUS_DIR", self.dirs["corpus"]),
                 patch.object(wordpack, "CORPUS_DIR", self.dirs["corpus"]),
                 patch.object(lookup, "DICT_DIR", self.dirs["dict"]),
                 patch.object(getarasaac, "ARASAAC_DIR", self.dirs["arasaac"]),
                 patch.object(getsyn, "MT_DIR", self.dirs["mt"]),
                 patch.object(books, "BOOKS_DIR", self.dirs["books"]),
                 patch.object(ytpages, "VIDEOS", self.dirs["videos"]),
                 # the build reads the pair's choice of books and videos (a0.8.3): this tree's, never the checkout's
                 patch.object(wordstore, "WORDS_DIR", self.dirs["words"]),
                 # no sentence model, whatever is installed beside the checkout: an absent folder
                 patch.object(getsentmodel, "FOLDER", os.path.join(t, "sentmodel")),
                 # the analyzers' folder too: the Arabic vocaliser (lib/glosssound.py _vocalise) is reached
                 # through it, not through analyzer's backends, and where it is installed it read every word
                 # of test_an_arabic_pack_differs_only_by_the_analyzer_s_readings' "without" build
                 patch.object(getanalysis, "FOLDER", os.path.join(t, "analysis")),
                 # the written database (lib/writtensource.py, a0.8.7): the tree's own folder, empty unless a
                 # test writes a file there; the shipped files would otherwise be read by every Persian build
                 patch.object(writtensource, "SHIPPED", self.dirs["written"]))
        self.analyzer_before = (dict(analyzer._BACKENDS), analyzer._defaults_loaded)
        self.analyzer_put_back_after()
        analyzer.reset(())              # no analyzer, whatever is installed beside the checkout

    def analyzer_put_back_after(self):
        """The analyzer's backends as they are now, put back when the test ends: a later test in this
        process that expects the default backends finds them (reset() alone would leave none, and the
        defaults marked as loaded)."""
        was = (dict(analyzer._BACKENDS), analyzer._defaults_loaded)

        def put_back():
            with analyzer._LOCK:
                analyzer._BACKENDS.clear()
                analyzer._BACKENDS.update(was[0])
                analyzer._defaults_loaded = was[1]
            analyzer.clear_cache()
        self.after(put_back)

    def corpus(self, code, gloss, rows, **kw):
        TP.make_corpus(corpus.path_for(code, gloss), code, rows, **kw)

    def dictionary(self, code, entries, **kw):
        TP.make_dict(lookup.path_for(code), entries, **kw)

    def build(self, code="it", gloss="en", **kw):
        wordpack.build(code, gloss, say=lambda *_a: None, **kw)
        c = wordpack.open(code, gloss)
        self.after(c.close)
        return c

    def joined(self, code="it", gloss="en", build=True, **kw):
        """The pack (built, unless told not to) with the shelf's books and videos read beside it (lib/wordown.py), as every
        reader of a pack has it."""
        import wordown
        if build:
            self.build(code, gloss, **kw)
        wordown.refresh(code, gloss)
        c = wordstore._open_pack(code, gloss)
        c.row_factory = sqlite3.Row
        self.after(c.close)
        return c

    def sents(self, c, key):
        return [dict(r) for r in c.execute("SELECT * FROM sent WHERE key = ? ORDER BY id", (key,))]
