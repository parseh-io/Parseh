#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""YOUR OWN BOOKS FIRST, AND THE SENTENCE AND THE WORD DRAWN (a0.8.5, TODOs/PROMPT-a0.8.5-words-own-books-first.md).

  A  the file beside a pack (lib/wordown.py, a0.8.11) keeps up to OWN_KEEP of a word's chunks beside its capped
     sentences, one of each book or video before a second of any, none of a book left out; the word's collection
     sentences are the same with or without a shelf; the server's background follows the shelf with no build, and two
     Parseh on one folder leave one whole file;
  B  the sentence is drawn along one list (not shown lately first; his books, then the collections, Wiktionary,
     pivots, solos), PICK_FALL ** place; seeded; a book's sentence at every "lowest source";
  C  the next new word is drawn among the lowest level, 1 / (place + NEW_SPREAD); a review is drawn among those due,
     a learning step still first; the same state gives the same word.

    python3 -m unittest tests.test_words_own_first"""
import json
import os
import random
import shutil
import sqlite3
import subprocess
import sys
import unittest
from collections import Counter
from datetime import timedelta
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
import test_wordpack as TWP                                     # noqa: E402
import test_wordstore as TW                                     # noqa: E402
import words_shelf_fixture as SF                                # noqa: E402
import srs                                                      # noqa: E402
import wordgen                                                  # noqa: E402
import wordjobs                                                 # noqa: E402
import wordown                                                  # noqa: E402
import wordpack                                                 # noqa: E402
import wordstore                                                # noqa: E402

# a second book, all about the dog: more chunks of cane than OWN_KEEP
DOG_BOOK = ("tanti-cani", "Tanti cani")
DOG_CHUNKS = [("Il cane di Marco aspetta davanti alla scuola.", "Marco's dog waits in front of the school."),
              ("Il cane bianco gioca con i bambini nel giardino.", "The white dog plays with the children in the garden."),
              ("Ogni sera il cane torna a casa da solo.", "Every evening the dog comes home by itself."),
              ("Il cane vecchio dorme tutto il giorno al sole.", "The old dog sleeps all day in the sun."),
              ("Il nostro cane ha paura dei temporali estivi.", "Our dog is afraid of summer storms."),
              ("Quel cane nero abbaia a tutte le biciclette.", "That black dog barks at every bicycle."),
              ("Il cane del vicino ha trovato un osso grande.", "The neighbour's dog found a big bone.")]


class Shelf(TWP.Tree):
    def setUp(self):
        super().setUp()
        wordstore._PACKS.clear()
        wordstore._SCHED.clear()
        rows, entries = SF.corpus_and_dict()
        self.corpus("it", "en", rows)
        self.dictionary("it", entries)

    def shelf(self, dog_book=True):
        SF.shelf(self.dirs["books"], self.dirs["videos"])
        if dog_book:
            SF.book(self.dirs["books"], DOG_BOOK[0], DOG_BOOK[1], DOG_CHUNKS)

    @staticmethod
    def kept(c, key):
        return [(r[0], r[1]) for r in c.execute("SELECT ref, src FROM sent WHERE key = ? ORDER BY id", (key,))]


class OwnAllowance(Shelf):
    def test_chunks_kept_beside_the_capped_sentences_one_of_each_book_first(self):
        plain = self.joined()
        without = [x for x in self.kept(plain, "cane") if not x[0].startswith("chunk:")]
        plain.close()
        self.shelf()
        c = self.joined()
        got = self.kept(c, "cane")
        chunks = [ref for ref, _s in got if ref.startswith("chunk:")]
        others = [x for x in got if not x[0].startswith("chunk:")]
        self.assertEqual(others, without, "the word's collection sentences are the same with or without a shelf")
        self.assertEqual(len(chunks), wordown.OWN_KEEP)
        books = Counter(ref.split(":")[1] for ref in chunks)
        # one of each book or video that holds cane before a second of any
        for name in (SF.BOOK[0], SF.GOOD[0], SF.BAD[0]):
            self.assertEqual(books[name], 1, books)
        self.assertEqual(books[DOG_BOOK[0]], wordown.OWN_KEEP - 3)

    def test_a_book_left_out_gives_none(self):
        self.shelf()
        wordstore.set_settings("it", "en", {"shelf_build": {"off": ["book:" + DOG_BOOK[0]]}})
        c = self.joined()
        chunks = [ref for ref, _s in self.kept(c, "cane") if ref.startswith("chunk:")]
        self.assertFalse([r for r in chunks if r.startswith("chunk:%s:" % DOG_BOOK[0])])
        self.assertEqual(len(chunks), 3)

    def test_the_pack_says_what_it_read_and_kept(self):
        self.shelf()
        c = self.joined()
        meta = dict(c.execute("SELECT key, value FROM meta"))
        read = json.loads(meta["shelf_read"])
        self.assertEqual(read["book:" + DOG_BOOK[0]][0], len(DOG_CHUNKS))
        kept = json.loads(meta["shelf_kept"])
        self.assertGreaterEqual(kept["book:" + DOG_BOOK[0]], wordown.OWN_KEEP - 3)


class Behind(Shelf):
    """A book or a video is never a reason to build a pack again (a0.8.11): the file beside it follows the shelf."""

    def refs(self):
        c = wordstore._open_pack("it", "en")
        try:
            return {r[0].split(":")[1] for r in c.execute("SELECT ref FROM sent WHERE source = 3")}
        finally:
            c.close()

    def test_a_gloss_added_is_in_the_deck_and_asks_for_no_build(self):
        self.shelf()
        self.joined().close()
        pack = os.stat(wordpack.path_for("it", "en")).st_mtime_ns
        SF.book(self.dirs["books"], "nuovo", "Un libro nuovo",
                [("Il cane mangia la pasta con il formaggio.", "The dog eats the pasta with cheese.")])
        self.assertEqual(wordjobs.pack_state("it", "en")["state"], "current")
        self.assertNotIn("nuovo", self.refs())
        self.assertEqual(wordown.refresh("it", "en"), ["book:nuovo"])
        self.assertIn("nuovo", self.refs())
        os.remove(os.path.join(self.dirs["books"], "italian", SF.BOOK[0], "ch1.tex"))
        self.assertEqual(wordown.refresh("it", "en"), ["book:" + SF.BOOK[0]])
        self.assertNotIn(SF.BOOK[0], self.refs())
        self.assertEqual(wordjobs.pack_state("it", "en")["state"], "current")
        self.assertEqual(os.stat(wordpack.path_for("it", "en")).st_mtime_ns, pack, "the pack itself was not touched")


class Background(Shelf):
    """What a server does by itself: nothing is pressed for a book to be in a deck."""

    def own(self):
        c = wordstore._open_pack("it", "en")
        try:
            return {(k, r.split(":")[1]) for k, r in c.execute("SELECT key, ref FROM sent WHERE source = 3")}
        finally:
            c.close()

    def test_the_background_follows_the_shelf(self):
        self.shelf(dog_book=False)
        self.build().close()
        for p in (mock.patch.dict(wordown._STATE, {"on": False}), mock.patch.object(wordown, "SETTLE", 0.05)):
            p.start()
            self.addCleanup(p.stop)
        self.assertNotIn(("gatto", SF.BOOK[0]), self.own())
        wordown.start()
        self.assertTrue(wordown.settle(30))
        self.assertIn(("gatto", SF.BOOK[0]), self.own(), "started, it reads what is on the shelf")
        SF.book(self.dirs["books"], "nuovo", "Un libro nuovo", DOG_CHUNKS)
        wordown.shelf_changed()
        self.assertTrue(wordown.settle(30))
        self.assertIn(("cane", "nuovo"), self.own(), "a book added is in the deck")
        with open(os.path.join(self.dirs["videos"], "italian", SF.GOOD[0], "video.json"), "w", encoding="utf-8") as f:
            json.dump({"id": SF.GOOD[0], "title": "Un altro titolo", "language": "it", "gloss": "en"}, f)
        wordown.wanted("it", "en", "video:" + SF.GOOD[0])
        self.assertTrue(wordown.settle(30))
        rows = {r["topic"]: r for r in wordown.state("it", "en")["titles"]}
        self.assertEqual((rows["video:" + SF.GOOD[0]]["title"], rows["video:" + SF.GOOD[0]]["state"]), ("Un altro titolo", "ready"))
        # a deck opened now and then is compared with the shelf too, whatever wrote the book and told nobody
        shutil.rmtree(os.path.join(self.dirs["books"], "italian", "nuovo"))
        wordown._LOOKED.clear()
        self.own()
        self.assertTrue(wordown.settle(30))
        self.assertNotIn(("cane", "nuovo"), self.own())


    def test_it_is_work_the_server_shows_and_in_the_app_a_second_process_does_it(self):
        import appmode
        import inproc
        import workstate
        self.shelf(dog_book=False)
        self.build().close()
        for p in (mock.patch.dict(wordown._STATE, {"on": False}), mock.patch.object(wordown, "SETTLE", 0.05)):
            p.start()
            self.addCleanup(p.stop)
        seen, real, run = [], wordown._read_title, inproc.run_python

        def shown():
            return [f["title"] for _h, f in workstate._active.values()]

        def read(*a):
            seen.append(shown())
            return real(*a)
        with mock.patch.object(wordown, "_read_title", read):
            wordown.start()
            self.assertTrue(wordown.settle(30))
        self.assertEqual(seen, [["Reading your books and videos for the Italian deck"]] * len(seen))
        self.assertTrue(seen)
        self.assertEqual(shown(), [], "over, nothing is shown")
        with mock.patch.object(workstate, "working", wraps=workstate.working) as shown_as_work:
            wordown.shelf_changed()
            self.assertTrue(wordown.settle(30))
            self.assertIn(("gatto", SF.BOOK[0]), self.own())
        self.assertEqual(shown_as_work.call_count, 0, "nothing behind, nothing shown")
        # in the app: read by the second process, in this tree, while the page is told which title it is at
        SF.book(self.dirs["books"], "nuovo", "Un libro nuovo", DOG_CHUNKS)
        states = []

        def apart(*a, **k):
            states.append((shown(), {r["topic"]: r["state"] for r in wordown.state("it", "en")["titles"]}["book:nuovo"]))
            return run(*a, **k)
        with mock.patch.object(appmode, "on", lambda: True), mock.patch.object(inproc, "way", lambda: "process"), \
                mock.patch.object(inproc, "run_python", apart), \
                mock.patch.object(wordown, "refresh", side_effect=AssertionError("read in the server's process")):
            wordown.shelf_changed()
            self.assertTrue(wordown.settle(60))
        self.assertEqual(states, [(["Reading your books and videos for the Italian deck"], "reading")])
        self.assertIn(("cane", "nuovo"), self.own())


class TwoParseh(Shelf):
    def test_two_on_one_folder_at_once_leave_one_whole_file(self):
        self.shelf(dog_book=False)
        self.build().close()
        SF.book(self.dirs["books"], "lungo", "Un libro lungo",
                [("Il cane numero %d corre nel parco." % i, "Dog number %d runs in the park." % i) for i in range(300)])
        root = os.path.dirname(HERE)
        say = ("import sys; sys.path[:0] = [%r, %r]; import corpus, wordpack, lookup, books, ytpages, wordstore, wordown; "
               "corpus.CORPUS_DIR = wordpack.CORPUS_DIR = %r; lookup.DICT_DIR = %r; books.BOOKS_DIR = %r; "
               "ytpages.VIDEOS = %r; wordstore.WORDS_DIR = %r; print(len(wordown.refresh('it', 'en')))" % (
                   os.path.join(root, "lib"), os.path.join(root, "youtube", "lib"), self.dirs["corpus"], self.dirs["dict"],
                   self.dirs["books"], self.dirs["videos"], self.dirs["words"]))
        ps = [subprocess.Popen([sys.executable, "-c", say], stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(3)]
        out = [p.communicate(timeout=120) for p in ps]
        self.assertEqual(sorted(o.strip() for o, _e in out), [b"0", b"0", b"4"], [e[-400:] for _o, e in out])
        c = sqlite3.connect(wordown.path_for("it", "en"))
        self.addCleanup(c.close)
        self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertEqual(c.execute("SELECT COUNT(*) FROM chunk WHERE topic = 'book:lungo'").fetchone()[0], 300)
        self.assertEqual([f for f in os.listdir(self.dirs["corpus"]) if f.endswith(".part")], [])


def sent(ref, source, words=8, group=1, trans="dog"):
    return {"ref": ref, "source": source, "words": words, "trans": trans, "others": "[]",
            "origin": json.dumps({"group": group}), "whole": 1, "src": ref, "dst": ref}


class WordPageTopics(Shelf):
    def test_a_book_topic_on_the_word_page_is_its_title(self):
        # a0.8.5's look-and-use review: the word's page said "book:tanti-cani", the pair's topics "Tanti cani"
        import wordspage
        self.shelf()
        self.joined().close()
        w = wordstore.word_page("it", "en", "cane")
        self.assertTrue(any(t.startswith("book:") for t in w["topics"]), w["topics"])
        html = wordspage.word_page("it", "en", "cane")
        topics = html.split('<h2 class="wd-h2">Topics</h2>', 1)[1].split("</p>", 1)[0]
        self.assertIn(DOG_BOOK[1], topics)
        self.assertNotIn("book:", topics)


class Pick(unittest.TestCase):
    CANDS = [sent("chunk:b:1", 3)] + [sent("tatoeba:%d" % i, 1) for i in range(5)]

    def draws(self, cands, history=(), n=3000):
        return Counter(wordgen._pick_sentence(cands, list(history), set(), random.Random("s%d" % i))["ref"]
                       for i in range(n))

    def test_the_book_most_often_every_other_sometimes(self):
        got = self.draws(self.CANDS)
        self.assertEqual(got.most_common(1)[0][0], "chunk:b:1")
        self.assertGreater(got["chunk:b:1"], 0.3 * 3000)
        for s in self.CANDS:
            self.assertGreater(got[s["ref"]], 0, s["ref"])

    def test_the_list_falls_by_pick_fall(self):
        order = wordgen.sentence_order(self.CANDS, [], set())
        self.assertEqual(order[0]["ref"], "chunk:b:1")
        got = self.draws(self.CANDS, n=6000)
        a, b = got[order[0]["ref"]], got[order[1]["ref"]]
        self.assertAlmostEqual(b / a, wordgen.PICK_FALL, delta=0.08)

    def test_the_same_seed_the_same_sentence(self):
        one = wordgen._pick_sentence(self.CANDS, [], set(), random.Random("x"))
        two = wordgen._pick_sentence(self.CANDS, [], set(), random.Random("x"))
        self.assertIs(one, two)

    def test_a_sentence_shown_lately_falls_to_the_end(self):
        order = wordgen.sentence_order(self.CANDS, [{"ref": "chunk:b:1"}], set())
        self.assertEqual(order[-1]["ref"], "chunk:b:1")
        # a word with one sentence still has it
        self.assertEqual(wordgen._pick_sentence(self.CANDS[:1], [{"ref": "chunk:b:1"}], set(),
                                                random.Random(1))["ref"], "chunk:b:1")

    def test_never_the_same_sentence_twice_running_where_the_word_has_another(self):
        for k in range(1, len(self.CANDS)):
            cands = self.CANDS[:k + 1]
            for last in cands:
                got = self.draws(cands, history=[{"ref": last["ref"]}], n=300)
                self.assertEqual(got[last["ref"]], 0, (k, last["ref"], got))

    def test_the_sources_in_order(self):
        cands = [sent("solo:1", 5), sent("pivot:1", 4), sent("wikt:1", 2), sent("tatoeba:1", 1, group=2),
                 sent("tatoeba:2", 1), sent("chunk:b:2", 3)]
        self.assertEqual([s["ref"] for s in wordgen.sentence_order(cands, [], set())],
                         ["chunk:b:2", "tatoeba:2", "tatoeba:1", "wikt:1", "pivot:1", "solo:1"])

    def test_a_book_at_every_lowest_source(self):
        for lowest in range(1, 7):
            self.assertTrue(wordgen.source_allowed(3, lowest), lowest)
        self.assertFalse(wordgen.source_allowed(2, 1))
        self.assertTrue(wordgen.source_allowed(1, 1))


class PickInMake(TW.Base):
    def test_lowest_source_1_still_asks_a_books_sentence(self):
        c = wordpack.open("it", "en")
        self.addCleanup(c.close)
        refs = set()
        for i in range(60):
            ex = wordgen.make(c, "topo", None, {"lang": "it", "gloss": "en", "lowest_source": 1}, set(), "s%d" % i)
            refs.add(ex["sentence"])
        self.assertIn("chunk:abc123:1.0", refs)
        self.assertGreater(len(refs), 1)


def cands(n, level=1, start=100):
    return [(level, start + i, "w%03d" % i) for i in range(n)]


class DrawNew(unittest.TestCase):
    def test_commoner_likelier_and_every_word_comes(self):
        cs = cands(30) + cands(5, level=2, start=500)
        got = Counter(wordstore.draw_new(cs, random.Random("n%d" % i)) for i in range(20000))
        self.assertFalse([k for k in got if k.startswith("w") and int(k[1:]) >= 30 and k in
                          {x[2] for x in cs if x[0] == 2}], "never a word of a higher level while a lower one waits")
        self.assertEqual(set(got), {x[2] for x in cs if x[0] == 1})
        self.assertGreater(got["w000"], got["w029"])
        ratio = got["w000"] / got["w019"]
        self.assertAlmostEqual(ratio, (19 + wordstore.NEW_SPREAD) / wordstore.NEW_SPREAD, delta=0.35)


class DrawReview(unittest.TestCase):
    def test_every_due_one_and_the_order_moves_with_the_seed(self):
        ids = ["r%d" % i for i in range(20)]
        a = [wordstore.draw_review(ids, random.Random("day1|%d" % i)) for i in range(400)]
        self.assertEqual(set(a), set(ids))
        self.assertGreater(len({wordstore.draw_review(ids, random.Random("d%d" % i)) for i in range(5)}), 1)
        self.assertEqual(wordstore.draw_review(ids, random.Random("d1")), wordstore.draw_review(ids, random.Random("d1")))

    def test_the_store_names_the_due_reviews_and_srs_answers_as_before(self):
        now = TW.T0
        past = (now - timedelta(days=2)).isoformat()
        st = {"state": "review", "due": past, "interval": 3, "ease": 2.5, "reps": 3, "lapses": 0}
        scheds = {k: {"state": dict(st), "introduced": "", "history": []} for k in ("a", "b", "c")}
        q = wordstore._queue(scheds, now, wordstore._srs_cfg(wordstore.settings("it", "en")))
        self.assertEqual(q["reviews"], ["a", "b", "c"])
        self.assertEqual(len(q["reviews"]), q["counts"]["review"])
        self.assertNotIn("reviews", srs.queue([("a", "", dict(st))], now, {}), "the decks' scheduler as before")
        self.assertEqual(wordstore._queue(scheds, now, {"reviews_per_day": 2})["reviews"], ["a", "b"])


class NextDrawn(TW.Base):
    def test_asked_twice_with_nothing_answered_the_same_word(self):
        wordstore.set_settings("it", "en", {"new_per_day": 50})
        one = wordstore.next("it", "en", {}, now=TW.T0)
        two = wordstore.next("it", "en", {}, now=TW.T0)
        self.assertEqual(one["unit"], two["unit"])
        self.assertEqual(one["exercise"]["sentence"], two["exercise"]["sentence"])

    def test_new_words_are_drawn_not_listed(self):
        wordstore.set_settings("it", "en", {"new_per_day": 50})
        firsts = set()
        for day in range(12):
            wordstore._SCHED.clear()
            r = wordstore.next("it", "en", {}, now=TW.T0 + timedelta(days=day))
            firsts.add(r["unit"])
        self.assertGreater(len(firsts), 1, "the same first new word every day: not drawn")

    def put(self, key, state, history=1):
        d = wordstore.pair_dir(*self.pair)
        os.makedirs(os.path.join(d, "schedule"), exist_ok=True)
        wordstore._write_sched(d, {"key": key, "head": key, "introduced": "2026-11-01T09:00:00+00:00", "state": state,
                                   "history": [{"at": "2026-11-0%dT09:00:00+00:00" % (i + 1), "before": "new"}
                                               for i in range(history)]})
        wordstore._SCHED.clear()

    def review_due(self, key, days=2):
        due = (TW.T0 - timedelta(days=days)).isoformat()
        self.put(key, {"state": "review", "due": due, "interval": 3, "ease": 2.5, "reps": 3, "lapses": 0})

    def test_reviews_drawn_all_come_and_the_order_moves_with_the_day(self):
        keys = ["cane", "gatto", "topo", "pane", "lupo"]
        for k in keys:
            self.review_due(k)
        wordstore.set_settings("it", "en", {"new_per_day": 0})
        firsts = set()
        for day in range(8):
            r = wordstore.next("it", "en", {}, now=TW.T0 + timedelta(days=day))
            self.assertEqual(r["kind"], "review")
            firsts.add(r["unit"])
        self.assertGreater(len(firsts), 1)
        one = wordstore.next("it", "en", {}, now=TW.T0)["unit"]
        self.assertEqual(wordstore.next("it", "en", {}, now=TW.T0 + timedelta(hours=1))["unit"], one,
                         "asked twice on a day with nothing answered: the same review")
        seen, skip = [], []
        for _ in keys:
            r = wordstore.next("it", "en", {}, now=TW.T0, skip=skip)
            seen.append(r["unit"])
            skip.append(r["unit"])
        self.assertEqual(sorted(seen), sorted(keys))

    def test_a_learning_step_due_comes_before_a_review(self):
        for k in ("cane", "gatto", "topo"):
            self.review_due(k)
        self.put("pane", {"state": "learning", "step": 0, "due": (TW.T0 - timedelta(minutes=1)).isoformat(),
                          "reps": 1, "lapses": 0})
        r = wordstore.next("it", "en", {}, now=TW.T0)
        self.assertEqual((r["unit"], r["kind"]), ("pane", "learning"))

    # an added word first, a set in its order: test_wordstore's test_added_words_come_first_and_outside_the_limit and
    # test_words_sets keep pinning them


class CramDrawn(TW.Base):
    def test_every_word_once_the_commoner_earlier(self):
        info = wordstore._PACKS
        ranks = {}
        early = Counter()
        for i in range(300):
            units = wordstore.cram("it", "en", "noun.animal", False, seed="s%d" % i)["units"]
            self.assertEqual(len(units), len(set(units)))
            early[units[0]] += 1
            if not ranks:
                c = wordpack.open("it", "en")
                ranks = {k: r for k, r in c.execute("SELECT key, rank FROM word")}
                c.close()
        common = min(early, key=lambda k: ranks.get(k, 10 ** 9))
        self.assertEqual(early.most_common(1)[0][0], common, (early, ranks))
        self.assertGreater(len(early), 1)
        del info


if __name__ == "__main__":
    unittest.main()
