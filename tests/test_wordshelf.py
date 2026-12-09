#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""WHICH BOOKS AND VIDEOS A PACK USES (a0.8.3, item 8; docs/words.md "Which books and videos a pack uses").

  * the choice: {"off": [topics], "videos": bool}; Books only leaves out every video, one added later too;
  * at the build (`shelf_build`): a book or video left out gives the pack no sentence and no topic, and the pack says
    what it left out (meta shelf_off); every build reads it;
  * afterwards (`shelf_study`): its sentences are never asked, its topic goes, the word's page says so, at once and
    with no rebuild; switched back on, they return; the words left with no sentence are counted, and not brought in
    where the word alone is not allowed;
  * the choice is the pair's settings: it reaches a paired computer and a device with the sync, and each studies by it.

    python3 -m unittest tests.test_wordshelf"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_wordpack as TWP                                     # noqa: E402
import test_wordstore as TW                                     # noqa: E402
import words_f_fixture as FF                                    # noqa: E402
import words_shelf_fixture as SF                                # noqa: E402
import wordpack                                                 # noqa: E402
import wordspage                                                # noqa: E402
import wordstore                                                # noqa: E402

BAD, GOOD, BOOK = "video:" + SF.BAD[0], "video:" + SF.GOOD[0], "book:" + SF.BOOK[0]


class Choice(unittest.TestCase):
    def test_books_only_leaves_out_every_video_even_one_added_later(self):
        c = wordpack.shelf_choice({"off": [BOOK], "videos": False})
        self.assertTrue(wordpack.shelf_left_out(c, BOOK))
        self.assertTrue(wordpack.shelf_left_out(c, "video:never-seen-before"))
        self.assertFalse(wordpack.shelf_left_out(c, "book:another"))
        self.assertFalse(wordpack.shelf_left_out(None, BAD), "no choice: everything is used")

    def test_a_choice_is_checked_and_kept_tidy(self):
        self.assertEqual(wordpack.shelf_choice({"off": [BAD, BOOK, BAD]}), {"off": [BOOK, BAD], "videos": True})
        for bad in ({"off": ["chapter:1"]}, {"off": "video:x"}, {"videos": "no"}, {"off": [], "more": 1}, []):
            with self.assertRaises(ValueError):
                wordpack.shelf_choice(bad)


class Base(TWP.Tree):
    """Italian glossed in English built by the real builder, a book and two videos on the shelf (one badly glossed)."""

    def setUp(self):
        super().setUp()
        wordstore._PACKS.clear()
        wordstore._SCHED.clear()
        SF.shelf(self.dirs["books"], self.dirs["videos"])
        rows, entries = SF.corpus_and_dict()
        self.corpus("it", "en", rows)
        self.dictionary("it", entries)

    def chunk_refs(self, c):
        return {r[0].rpartition(":")[0] for r in c.execute("SELECT ref FROM sent WHERE ref LIKE 'chunk:%'")}

    def topics(self, c):
        return {r[0] for r in c.execute("SELECT DISTINCT topic FROM topic WHERE topic LIKE 'book:%' OR topic LIKE 'video:%'")}

    def asked(self, flt=None, n=200):
        """Every exercise the study would give, word after word, as (unit, ref)."""
        wordstore.set_settings("it", "en", {"new_per_day": 500})
        out, skip = [], []
        for _ in range(n):
            r = wordstore.next("it", "en", flt or {}, now=TW.T0, skip=skip)
            if r["state"] != "ok":
                return out
            out.append((r["unit"], r["exercise"]["sentence"] or ""))
            skip.append(r["unit"])
        self.fail("never done")


class Build(Base):
    def test_every_book_and_video_by_default(self):
        c = self.build()
        self.assertEqual(self.chunk_refs(c), {"chunk:" + SF.BOOK[0], "chunk:" + SF.GOOD[0], "chunk:" + SF.BAD[0]})
        self.assertEqual(self.topics(c), {BOOK, GOOD, BAD})
        self.assertEqual(json.loads(dict(c.execute("SELECT key, value FROM meta"))["shelf_off"]), {})

    def test_a_video_unticked_gives_the_pack_nothing(self):
        wordstore.set_settings("it", "en", {"shelf_build": {"off": [BAD]}})
        c = self.build()
        self.assertEqual(self.chunk_refs(c), {"chunk:" + SF.BOOK[0], "chunk:" + SF.GOOD[0]})
        self.assertEqual(self.topics(c), {BOOK, GOOD})
        self.assertEqual(json.loads(dict(c.execute("SELECT key, value FROM meta"))["shelf_off"]), {BAD: SF.BAD[1]})
        # pesce's sentences were all the bad video's: none left
        self.assertEqual(c.execute("SELECT nsent FROM word WHERE key = 'pesce'").fetchone()[0], 0)

    def test_books_only_then_every_video_with_one_added_later(self):
        wordstore.set_settings("it", "en", {"shelf_build": {"off": [BAD], "videos": False}})
        c = self.build()
        self.assertEqual(self.chunk_refs(c), {"chunk:" + SF.BOOK[0]})
        c.close()
        SF.video(self.dirs["videos"], "vlater", "Un film nuovo", SF.GOOD_CHUNKS)
        rows = {r["topic"]: r for r in wordspage.shelf_view("it", "en")["shelf"]}
        self.assertFalse(rows["video:vlater"]["on"], "a video glossed later follows Books only")
        self.assertTrue(wordspage.shelf_view("it", "en")["rebuild"] is False)
        # its opposite: every video, the one unticked by itself too
        wordstore.set_settings("it", "en", {"shelf_build": {"off": [], "videos": True}})
        self.assertTrue(wordspage.shelf_view("it", "en")["rebuild"], "built with another choice: Build again")
        c = self.build()
        self.assertEqual(self.topics(c), {BOOK, GOOD, BAD, "video:vlater"})


class Study(Base):
    def test_a_video_switched_off_is_never_asked_and_comes_back(self):
        c = self.build()
        c.close()
        before = self.asked()
        self.assertTrue(any(ref.startswith("chunk:%s:" % SF.BAD[0]) for _u, ref in before) or
                        any(ref.startswith("chunk:%s:" % SF.BAD[0]) for _u, ref in self.asked({"topic": BAD, "only": "1"})))
        wordstore.set_settings("it", "en", {"shelf_study": {"off": [BAD]}})
        for flt in ({}, {"topic": BAD, "only": "1"}):
            got = self.asked(flt)
            self.assertTrue(got)
            self.assertFalse([x for x in got if x[1].startswith("chunk:%s:" % SF.BAD[0])], flt)
        self.assertNotIn(BAD, {t["topic"] for t in wordstore.topics("it", "en", min_words=1)["topics"]})
        page = wordstore.word_page("it", "en", "gatto")
        left = [s for s in page["sentences"] if s["left_out"]]
        self.assertEqual([s["ref"].rpartition(":")[0] for s in left], ["chunk:" + SF.BAD[0]])
        self.assertEqual(left[0]["left_out"], SF.BAD[1])
        self.assertNotIn(BAD, page["topics"])
        # back on: asked again from it
        wordstore.set_settings("it", "en", {"shelf_study": None})
        got = self.asked({"topic": BAD, "only": "1"})
        self.assertTrue(got and all(ref.startswith("chunk:%s:" % SF.BAD[0]) for _u, ref in got))

    def test_the_words_left_with_no_sentence_are_counted_and_not_brought_in(self):
        c = self.build()
        c.close()
        v = wordspage.shelf_view("it", "en")
        self.assertEqual([(r["topic"], r["on"]) for r in v["held"]], [(BOOK, True), (GOOD, True), (BAD, True)])
        self.assertEqual(v["gone"], 0)
        wordstore.set_settings("it", "en", {"shelf_study": {"off": [], "videos": False}})
        v = wordspage.shelf_view("it", "en")
        self.assertEqual(v["gone"], 1, "pesce: every sentence of it was the bad video's")
        self.assertEqual([r["on"] for r in v["held"]], [True, False, False])
        # with the word alone allowed (the default) it is asked alone; with the lowest source a sentence, not at all
        alone = dict(self.asked())
        self.assertEqual(alone.get("pesce"), "")
        wordstore.set_settings("it", "en", {"lowest_source": 5})
        self.assertNotIn("pesce", dict(self.asked()))


class Sync(unittest.TestCase):
    """The switch is the pair's settings (pair.json, `wordpair:`): set on a computer, it reaches a paired computer and
    a device, and each one's study leaves the video out with no pack of its own built."""

    def test_the_switch_reaches_a_computer_and_a_device(self):
        import syncexchange as X
        import syncpacks
        import syncrules as R
        from syncfake import World
        w = World("A", "B", "C").__enter__()
        self.addCleanup(w.__exit__, None, None, None)
        A, B, C = w.A, w.B, w.C                       # A and C computers, B a device that only calls
        w.device(B, calls_only=True)
        was = (dict(X.RULES), list(X.ON_TAKEN), list(X.BEFORE_PULL), list(X.AFTER_PULL), syncpacks.is_device)

        def restore():
            X.RULES.clear()
            X.RULES.update(was[0])
            X.ON_TAKEN[:], X.BEFORE_PULL[:], X.AFTER_PULL[:] = was[1:4]
            syncpacks.is_device = was[4]
            R.close()
        self.addCleanup(restore)
        R.install()
        syncpacks.is_device = lambda: w._stack[-1] is B
        for inst in (A, B, C):
            with w.on(inst):
                wordstore._PACKS.clear()
                FF.spanish(wordpack.path_for("es", "en")).close()
        with w.on(A):
            wordstore.set_settings("es", "en", {"shelf_study": {"off": ["video:v1"]}})
            X.sync_with(C.id)
        with w.on(B):
            X.sync_with(A.id)
        for inst in (B, C):
            with w.on(inst):
                wordstore._PACKS.clear()
                wordstore._SCHED.clear()
                self.assertEqual(wordstore.settings("es", "en")["shelf_study"], {"off": ["video:v1"], "videos": True},
                                 inst.name)
                wordstore.set_settings("es", "en", {"new_per_day": 100})
                skip, refs = [], []
                for _ in range(60):
                    r = wordstore.next("es", "en", {"topic": "video:v1", "only": "1"}, now=TW.T0, skip=skip)
                    if r["state"] != "ok":
                        break
                    refs.append(r["exercise"]["sentence"] or "")
                    skip.append(r["unit"])
                self.assertTrue(refs, inst.name)
                self.assertFalse([x for x in refs if x.startswith("chunk:v1:")], inst.name)
                self.assertNotIn("video:v1", {t["topic"] for t in wordstore.topics("es", "en")["topics"]}, inst.name)


if __name__ == "__main__":
    unittest.main()
