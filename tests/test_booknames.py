#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A BOOK'S OWN LIST OF NAMES as a person sees and changes it (a0.8.7, lib/booknames.py, the page lib/namespage.py).

    python3 -m unittest discover -s tests -p test_booknames.py

On a scratch copy of tests/fixtures/books/persian/names-fa (a few sentences written for these tests: the name سارا
in three passages, two of them glossed, and تا, a word that is no name): the list seen (each name, how a gloss shows
it, where it was first met, how many glossed passages hold it), a name taken off, added, put back, its spelling
corrected; no gloss touched by any change; every later glossing job hands the engine the list as the person left it
(a word taken off never put back by the names pass, even after the pass's version changes); "Gloss those passages
again" glosses those passages alone.  Standard library only, no model: the engine is the seam's stand-in.
"""
import json
import os
import shutil
import tempfile
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import glossing                   # noqa: E402
import glossjob                   # noqa: E402
import tasks                      # noqa: E402
import test_glossregion as T      # noqa: E402,F401  (the paths of lib/ and youtube/lib/)
import booknames                  # noqa: E402

import modtemp                     # noqa: E402  its own stores, removed when it ends
glossjob.PACE_STORE = os.path.join(modtemp.folder("parseh-pace-"), "glosspace.json")
tasks.STORE = os.path.join(modtemp.folder("parseh-tasks-"), "tasks")
BOOK = os.path.join(ROOT, "tests", "fixtures", "books", "persian", "names-fa")
BOOK_IT = os.path.join(ROOT, "tests", "fixtures", "books", "italian", "names-it")
SARA, TA = "سارا", "تا"


class Base(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.d = os.path.join(td.name, "names-fa")
        shutil.copytree(BOOK, self.d)
        old = (tasks.STORE, glossing.gloss_units, glossjob.installed, glossjob.REBUILD, glossjob.BATCH)
        tasks.STORE = os.path.join(td.name, "tasks")
        self.contexts, self.units = [], []
        seam = self

        def gloss_units(code, gloss, units, variety=None, context=None, say=None, cancel=None, levels=None):
            seam.contexts.append(dict(context or {}))
            seam.units.extend(str(u["key"]) for u in units)
            return [{"key": u["key"], "address": u["address"], "words": [],
                     "chunks": [dict({"j": c["j"], "fa": c["fa"]}, **({"tr": "x", "voc": "", "en": "again",
                                "evidence": {"v": 1, "words": [], "en": {"from": "composed"}}} if c["todo"] else {}))
                                for c in u["chunks"]]} for u in units]
        glossing.gloss_units = gloss_units
        glossjob.installed = lambda code, gloss, variety=None: {"can": True, "say": "dictionaries"}
        glossjob.REBUILD = lambda d: {"ok": True}
        glossjob.BATCH = 1

        def back():
            tasks.STORE, glossing.gloss_units, glossjob.installed, glossjob.REBUILD, glossjob.BATCH = old
        self.addCleanup(back)

    def keep(self, names):
        doc = glossjob.read_record(self.d)
        doc["names"] = dict({"v": glossjob.NAMES_V}, **names)
        glossjob._write_record(self.d, doc)

    def tex(self):
        with open(os.path.join(self.d, "ch1.tex"), encoding="utf-8") as f:
            return f.read()

    def wait(self, tid):
        end = time.time() + 180
        while time.time() < end:
            t = tasks.get(tid)
            if t and t.get("state") in ("done", "stopped", "failed"):
                return t
            time.sleep(0.02)
        raise AssertionError(tasks.get(tid))

    def row(self, got, name, where="names"):
        rows = [r for r in got[where] if r["name"] == name]
        self.assertEqual(len(rows), 1, (name, got[where]))
        return rows[0]


class See(Base):
    def test_an_empty_list(self):
        got = booknames.listing("book", self.d)
        self.assertEqual((got["names"], got["off"]), ([], []))
        self.assertEqual(got["passages"], 3)
        self.assertEqual(got["glossed"], 2)

    def test_each_name_its_spelling_and_where_it_was_first_met(self):
        self.keep({"names": [SARA, TA], "book_names": {SARA: "Sara", TA: "Ta"}})
        got = booknames.listing("book", self.d)
        r = self.row(got, SARA)
        self.assertEqual(r["shown"], "Sara")
        self.assertEqual(r["first"], {"n": 0, "label": "1.1"}, "its first passage, by the reader's chunk number")
        self.assertEqual((r["met"], r["glossed"]), (3, 2), "three passages hold it, two of them glossed")
        self.assertEqual(self.row(got, TA)["first"]["n"], 2)

    def test_a_list_of_another_version_shows_what_the_person_did(self):
        doc = glossjob.read_record(self.d)
        doc["names"] = {"v": 0, "names": [TA], "book_names": {TA: "Ta"}, "by_hand": {SARA: "Sarah"}}
        glossjob._write_record(self.d, doc)
        got = booknames.listing("book", self.d)
        self.assertEqual([r["name"] for r in got["names"]], [SARA])
        self.assertEqual(self.row(got, SARA)["shown"], "Sarah")


class Change(Base):
    def test_take_off_add_back_and_correct_never_touch_a_gloss(self):
        self.keep({"names": [SARA, TA], "book_names": {SARA: "Sara", TA: "Ta"}})
        before = self.tex()
        got = booknames.change("book", self.d, "off", TA)
        self.assertEqual([r["name"] for r in got["names"]], [SARA])
        self.assertEqual([r["name"] for r in got["off"]], [TA])
        kept = glossjob.read_record(self.d)["names"]
        self.assertEqual(kept["not_names"], [TA])
        self.assertNotIn(TA, kept["names"])
        self.assertNotIn(TA, kept["book_names"])
        got = booknames.change("book", self.d, "spell", SARA, "Sarah")
        self.assertEqual(self.row(got, SARA)["shown"], "Sarah")
        self.assertTrue(self.row(got, SARA)["by_hand"])
        got = booknames.change("book", self.d, "spell", SARA, "")
        self.assertEqual(self.row(got, SARA)["shown"], "Sara", "an empty spelling is Parseh's own again")
        got = booknames.change("book", self.d, "back", TA)
        self.assertEqual(sorted(r["name"] for r in got["names"]), sorted([SARA, TA]))
        self.assertEqual(got["off"], [])
        got = booknames.change("book", self.d, "add", "«مریم»،", "Maryam")    # the punctuation around it is no part of it
        self.assertEqual(got["name"], "مریم", "the answer names it as kept")
        r = self.row(got, "مریم")
        self.assertEqual((r["shown"], r["added"], r["met"], r["first"]), ("Maryam", True, 0, None))
        self.assertEqual(self.tex(), before, "no gloss is rewritten by a change of the list")

    def test_refused(self):
        for do, name in (("add", ""), ("add", "x" * 81), ("spell", "نیست"), ("back", SARA), ("rename", SARA)):
            with self.assertRaises(booknames.Refused, msg=(do, name)):
                booknames.change("book", self.d, do, name, "Y")

    def test_a_video_keeps_its_list_by_the_same_code(self):
        d = os.path.join(os.path.dirname(self.d), "vid")
        shutil.copytree(os.path.join(ROOT, "tests", "fixtures", "videos", "persian", "fA6bK2mQ8sT"), d)
        got = booknames.listing("video", d)
        self.assertEqual(got["names"], [])
        self.assertGreater(got["passages"], 0)
        word = booknames._passages("video", d)[0][0]["text"].split()[0]
        got = booknames.change("video", d, "add", word, "Word")
        r = self.row(got, booknames._bare(word))        # the caption's punctuation after it is no part of it
        self.assertIn("start", r["first"])
        self.assertGreaterEqual(r["met"], 1)


class TheEngineReadsIt(Base):
    """Every glossing job reads the list as the page left it and hands it to the engine (gloss_units' context)."""

    def regloss(self):
        first, last = glossjob.whole("book", self.d)
        t = self.wait(glossjob.start("book", self.d, first, last, "fill"))
        self.assertIn(t["state"], ("done",), t)

    def test_a_word_taken_off_is_no_name_at_the_next_glossing_and_an_added_one_is(self):
        self.keep({"names": [SARA, TA], "book_names": {SARA: "Sara", TA: "Ta"}})
        booknames.change("book", self.d, "off", TA)
        booknames.change("book", self.d, "add", "مادرش", "Madar")
        # the names pass finds تا again in the passage left to gloss: it is never put back
        with mock.patch.object(glossing, "_repeated_names", lambda *a: [TA, SARA]), \
                mock.patch.object(glossing, "_units_book_names", lambda *a: []), \
                mock.patch.object(glossing, "_levels", lambda *a: (None, {"dictionary", "translator"})), \
                mock.patch.object(glossing, "book_names", lambda *a: {TA: "Ta"}):
            self.regloss()
        self.assertTrue(self.contexts)
        for c in self.contexts:
            self.assertEqual(c["names"], sorted(["مادرش", SARA]))
            self.assertNotIn(TA, c.get("book_names") or {})
            self.assertEqual(c["book_names"].get("مادرش"), "Madar")
            self.assertEqual(c["not_names"], [TA], "handed to the engine as words never to take for names")
        kept = glossjob.read_record(self.d)["names"]
        self.assertNotIn(TA, kept["names"], "the job's landing keeps it off")
        self.assertEqual(kept["not_names"], [TA])
        self.assertEqual(kept["added"], ["مادرش"])

    def test_what_the_person_did_outlives_a_new_version_of_the_pass(self):
        self.keep({"names": [SARA, TA], "book_names": {SARA: "Sara", TA: "Ta"}})
        booknames.change("book", self.d, "off", TA)
        booknames.change("book", self.d, "add", "مادرش")
        with mock.patch.object(glossjob, "NAMES_V", glossjob.NAMES_V + 1), \
                mock.patch.object(glossing, "_repeated_names", lambda *a: [TA]), \
                mock.patch.object(glossing, "_units_book_names", lambda *a: []), \
                mock.patch.object(glossing, "_levels", lambda *a: (None, {"dictionary"})):
            self.regloss()
        for c in self.contexts:
            self.assertEqual(c["names"], ["مادرش"])
            self.assertEqual(c["not_names"], [TA])


class NoEditNoChange(Base):
    """A book nobody edited the list of: the job hands the engine what it handed before (no not_names key), and the
    list kept carries no key of the page's."""

    def test_the_context_and_the_record_as_before(self):
        self.keep({"names": [SARA], "book_names": {SARA: "Sara"}})
        with mock.patch.object(glossing, "_repeated_names", lambda *a: [SARA]), \
                mock.patch.object(glossing, "_units_book_names", lambda *a: []), \
                mock.patch.object(glossing, "_levels", lambda *a: (None, {"dictionary"})):
            first, last = glossjob.whole("book", self.d)
            self.wait(glossjob.start("book", self.d, first, last, "fill"))
        for c in self.contexts:
            self.assertNotIn("not_names", c)
            self.assertEqual((c["names"], c["book_names"]), ([SARA], {SARA: "Sara"}))
        kept = glossjob.read_record(self.d)["names"]
        self.assertEqual(sorted(kept), ["book_names", "names", "v"])


class TheEngineGlossesItAsAWord(unittest.TestCase):
    """THROUGH THE REAL PATH, with core's door (context["not_names"], dd732064) and a real dictionary: the page's door
    takes a name off -> glossing.json -> a glossing job -> the real glossing.gloss_units.  Beside it the same job on the
    list as it was, where the word is a name.  Persian (سارا: the list alone makes it a name) and Italian (Rosa, a
    capital mid-sentence: the capital alone would make it a name again, which only core's door prevents).  Skipped,
    naming why, until lib/glossing.py reads not_names, and where no dictionary is given (PARSEH_TEST_DICT=<a folder
    holding fa.db and it.db>, default core's cache, read only)."""

    def ready(self, code):
        src = open(os.path.join(ROOT, "lib", "glossing.py"), encoding="utf-8").read()
        if "not_names" not in src:
            self.skipTest("waiting for core's commit: lib/glossing.py does not read context['not_names'] yet")
        given = os.environ.get("PARSEH_TEST_DICT") or os.path.expanduser("~/.cache/parseh-a087-core/dict")
        if not os.path.isfile(os.path.join(given, code + ".db")):
            self.skipTest("no %s dictionary given (PARSEH_TEST_DICT=<a folder holding %s.db>)" % (code, code))
        import lookup
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.td = td.name
        dicts = os.path.join(self.td, "dict")
        os.makedirs(dicts)
        os.symlink(os.path.join(given, code + ".db"), os.path.join(dicts, code + ".db"))      # read only, linked
        old = (lookup.DICT_DIR, tasks.STORE, glossjob.REBUILD, glossing.gloss_units)
        lookup.DICT_DIR = dicts
        tasks.STORE = os.path.join(self.td, "tasks")
        glossjob.REBUILD = lambda d: {"ok": True}
        real, self.got = glossing.gloss_units, []

        def spy(*a, **k):                       # the real engine, its answer kept to read
            out = real(*a, **k)
            self.got.extend(out)
            return out
        glossing.gloss_units = spy

        def back():
            lookup.DICT_DIR, tasks.STORE, glossjob.REBUILD, glossing.gloss_units = old
        self.addCleanup(back)
        if not glossjob.installed(code, "en")["can"]:
            self.skipTest("the %s dictionary given does not gloss here: %s" % (code, glossjob.installed(code, "en")["say"]))

    def gloss(self, book, word, spelt, off):
        d = os.path.join(self.td, "off" if off else "kept", os.path.basename(book))
        shutil.copytree(book, d)
        doc = glossjob.read_record(d)
        doc["names"] = {"v": glossjob.NAMES_V, "names": [word], "book_names": {word: spelt}}
        glossjob._write_record(d, doc)
        if off:
            booknames.change("book", d, "off", word)            # the page's own door
        self.got[:] = []
        first, last = glossjob.whole("book", d)
        end = time.time() + 600
        tid = glossjob.start("book", d, first, last, "fill")    # the blank passage holds the word
        while time.time() < end and (tasks.get(tid) or {}).get("state") not in ("done", "stopped", "failed"):
            time.sleep(0.05)
        t = tasks.get(tid)
        self.assertEqual(t["state"], "done", t)
        words = []
        for u in self.got:                      # a word by its span in its sentence (the chunks joined by a space)
            src = " ".join(c.get("fa") or c.get("src") or "" for c in u["chunks"])
            at = src.find(word)
            words += [w for w in (u.get("words") or []) if at >= 0 and (w.get("span") or [None])[0] == at]
        self.assertTrue(words, "the engine read %s (%d units)" % (word, len(self.got)))
        return words

    def both(self, book, word, spelt):
        kept = self.gloss(book, word, spelt, off=False)
        self.assertTrue(any(glossing._name_said(w) for w in kept), ("on the list, %s is a name" % word, kept))
        off = self.gloss(book, word, spelt, off=True)
        self.assertFalse(any(glossing._name_said(w) for w in off), ("taken off, %s is no name" % word, off))

    def test_a_word_taken_off_on_the_page_is_glossed_as_an_ordinary_word(self):
        self.ready("fa")
        self.both(BOOK, SARA, "Sara")

    def test_a_capital_mid_sentence_taken_off_is_glossed_as_an_ordinary_word(self):
        self.ready("it")
        self.both(BOOK_IT, "Rosa", "Rosa")


class GlossThoseAgain(Base):
    def test_only_the_glossed_passages_that_hold_the_word_are_glossed_again_after_a_confirm(self):
        first, last, keys = booknames.passages_holding("book", self.d, SARA)
        self.assertEqual(keys, ["ch1:1.1", "ch1:1.2"], "the two glossed passages that hold it, not the third")
        est = glossjob.estimate("book", self.d, first, last, "regloss", only=keys)
        self.assertEqual(est["sentences"], 2)
        before = self.tex()
        t = self.wait(glossjob.start("book", self.d, first, last, "regloss", only=keys))
        self.assertEqual(sorted(set(self.units)), keys)
        self.assertEqual((t["state"], t.get("offer")), ("stopped", "confirm"), "it asks before replacing")
        self.assertEqual(self.tex(), before, "nothing written before the confirm")
        status, _ = glossjob.act(t["id"], "confirm")
        self.assertEqual(status, 200)
        t = self.wait(t["id"])
        self.assertEqual(t["state"], "done", t)
        after = self.tex()
        self.assertEqual(after.count("{again}"), 4, "the four chunks of the two passages")
        third = before[before.index("\\parnum{۱.۳}"):]
        self.assertEqual(after[after.index("\\parnum{۱.۳}"):], third, "the passage left out is as it was")


if __name__ == "__main__":
    unittest.main()
