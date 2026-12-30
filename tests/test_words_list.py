# SPDX-License-Identifier: GPL-3.0-or-later
"""Your words (a0.8.4): the list of a pair's words, its search, forgetting a word, resetting the pair, and bringing
either back (lib/wordstore.py word_list, forget, reset, bring_back; docs/words.md "Your words, forgetting a word,
resetting a pair").

    python3 -m unittest tests.test_words_list

Every test runs in its own Parseh root with a pack made by hand (tests/words_fixture.py) and passes `now`
everywhere: the store's clock fails when read.  The sync side (on every device, on this device only, bringing back
across a sync) is tests/test_sync_words_reset.py."""
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

import words_fixture as F                                      # noqa: E402
import srs                                                     # noqa: E402
import wordgen                                                 # noqa: E402
import wordpack                                                # noqa: E402
import wordstore                                               # noqa: E402

TZ = timezone(timedelta(hours=1))
T0 = datetime(2026, 12, 13, 10, 0, tzinfo=TZ)
W, S = F.W, F.S


def no_clock():
    raise AssertionError("the store read the clock")


def italian(path):
    words = [
        W("cane", 10, [("dog", "dog", 3)], gloss="dog", topics=["noun.animal"], sents=[
            S("Il cane dorme.", "The dog sleeps.", "cane", "dog", "dog")]),
        W("gatto", 20, [("cat", "cat", 3)], gloss="cat", topics=["noun.animal"], sents=[
            S("Il gatto mangia.", "The cat eats.", "gatto", "cat", "cat")]),
        W("città", 30, [("city", "city", 3), ("town", "town", 2)], gloss="city", topics=["noun.location"], sents=[
            S("La città è grande.", "The city is big.", "città", "city", "city")]),
        W("ingenuo", 40, [("naïve", "naïve", 3)], gloss="naïve", sents=[
            S("Sei ingenuo.", "You are naïve.", "ingenuo", "naïve", "naïve")]),
        W("banca", 50, [("bank", "bank", 3, 1), ("bench", "bench", 3, 1)], gloss="bank", sents=[
            S("La banca è chiusa.", "The bank is closed.", "banca", "bank", "bank"),
            S("Siedo sulla banca.", "I sit on the bench.", "banca", "bench", "bench")]),
        W("pane", 60, [("bread", "bread", 3)], gloss="bread", topics=["noun.food"]),
        W("acqua", 70, [("water", "water", 3)], gloss="water", topics=["noun.food"]),
        W("libro", 3000, [("book", "book", 3)], gloss="book"),
    ]
    return F.make(path, "it", "en", words)


def persian(path):
    words = [
        W("کتاب", 10, [("book", "book", 3)], gloss="book"),
        W("یک", 20, [("one", "one", 3)], gloss="one"),
        W("میکنم", 30, [("do", "I do", 3)], head="می‌کنم", gloss="I do", forms=("میکنم",)),
        W("خانه", 40, [("house", "house", 3)], gloss="house"),
        W("بازی", 50, [("game", "game", 3)], gloss="game"),
    ]
    return F.make(path, "fa", "en", words)


def arabic(path):
    words = [
        W("كتاب", 10, [("book", "book", 3)], head="كِتَاب", gloss="book"),
        W("مدرسة", 20, [("school", "school", 3)], gloss="school"),
        W("قلم", 30, [("pen", "pen", 3)], gloss="pen"),
    ]
    return F.make(path, "ar", "en", words)


def sched(at, state="review", interval=3, reps=1, **extra):
    t = at.isoformat()
    due = (at + timedelta(days=interval)).isoformat()
    doc = {"head": extra.pop("head", None), "trans": "", "level": 1, "rank": 10,
           "state": {"state": state, "reps": reps, "last_review": t, "due": due, "interval": interval, "step": 0,
                     "ease": 2.5, "lapses": 0},
           "history": [{"at": t, "rating": "good", "result": "right", "before": "new", "form": 2, "trans": ""}],
           "introduced": t}
    doc.update(extra)
    return doc


class Base(unittest.TestCase):
    pair = ("it", "en")
    builder = staticmethod(italian)

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="wordlist-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for mod, name, value in ((wordpack, "CORPUS_DIR", os.path.join(self.tmp, "corpus")),
                                 (wordstore, "WORDS_DIR", os.path.join(self.tmp, "words")),
                                 (wordstore, "_wall", no_clock),
                                 (wordgen, "reading_of", lambda code, head: {})):
            old = getattr(mod, name)
            setattr(mod, name, value)
            self.addCleanup(setattr, mod, name, old)
        # the sounds asked in the background (wordstore._warm_sounds) end before this test's stand-ins are put back
        self.addCleanup(lambda: [t.join() for t in list(wordstore._WARMING.values())])
        wordstore._SCHED.clear()
        wordstore._PACKS.clear()
        wordstore._MEANINGS.clear()
        wordstore._SOUNDS.clear()
        if self.builder:
            self.builder(wordpack.path_for(*self.pair)).close()

    def d(self):
        return wordstore.pair_dir(*self.pair)

    def put(self, key, doc):
        wordstore._write_json(os.path.join(self.d(), "schedule", wordstore.file_of(key)), doc)

    def files(self):
        try:
            return sorted(os.listdir(os.path.join(self.d(), "schedule")))
        except OSError:
            return []

    def pairjson(self):
        with open(os.path.join(self.d(), "pair.json"), encoding="utf-8") as fh:
            return json.load(fh)

    def rows(self, **kw):
        return wordstore.word_list(*self.pair, now=kw.pop("now", T0), **kw)

    def keys(self, **kw):
        return [r["key"] for r in self.rows(limit=200, **kw)["rows"]]


# ------------------------------------------------------------------ the rows and the counts
class Rows(Base):
    def setUp(self):
        super().setUp()
        self.put("cane", sched(T0 - timedelta(days=1), interval=2))                  # young, back tomorrow
        self.put("gatto", sched(T0 - timedelta(days=30), interval=40))               # mature
        self.put("città", sched(T0 - timedelta(hours=1), state="learning", interval=0))
        self.put("banca|bank", sched(T0 - timedelta(days=2), interval=5))
        self.put("banca|bench", sched(T0 - timedelta(days=3), state="learning", interval=0))
        wordstore.add_confirm(*self.pair, "pane", "bread", now=T0)                    # added, waiting
        wordstore.keep_on_form1(*self.pair, "acqua", True, now=T0)                    # only a choice: not met
        wordstore.placement_done(*self.pair, [{"rank": 10, "right": True}, {"rank": 40, "right": True},
                                              {"rank": 3000, "right": False}, {"rank": 3000, "right": False}], now=T0)

    def test_every_word_met_once_with_its_kind_and_stage(self):
        got = self.rows(limit=200)
        by = {r["key"]: r for r in got["rows"]}
        self.assertEqual(sorted(by), ["banca", "cane", "città", "gatto", "ingenuo", "pane"])
        self.assertEqual({k: (r["kind"], r["stage"]) for k, r in by.items()}, {
            "cane": ("studied", "young"), "gatto": ("studied", "mature"), "città": ("studied", "learning"),
            "banca": ("studied", "learning"), "pane": ("added", "new"), "ingenuo": ("known", "known")})
        self.assertEqual(got["counts"], {"all": 6, "meanings": 7, "studied": 4, "added": 1, "set": 0, "known": 1, "new": 1, "learning": 2,
                                         "young": 1, "mature": 1})
        self.assertEqual(got["total"], 6)
        # a word split into senses is ONE row, its senses named; its due the soonest of them
        self.assertEqual(by["banca"]["senses"], ["bank", "bench"])
        self.assertEqual(by["banca"]["units"], ["banca|bank", "banca|bench"])
        self.assertEqual(by["cane"]["due_in"], 1)
        self.assertEqual(by["gatto"]["due_in"], 10)
        self.assertEqual(by["cane"]["meanings"], ["dog"])
        self.assertEqual(by["città"]["meanings"], ["city", "town"])
        self.assertEqual(by["pane"]["meanings"], ["bread"])
        self.assertEqual(by["cane"]["step"], {"form": 2, "said": "Type the missing word"})
        self.assertEqual(by["cane"]["last"], (T0 - timedelta(days=1)).isoformat())
        self.assertIsNone(by["ingenuo"]["last"])
        self.assertEqual(by["cane"]["file"], "cane")
        self.assertEqual(by["città"]["file"], wordstore.file_of("città")[:-5])

    def test_one_item_per_unit(self):
        # ONE ROW PER UNIT on the page (a0.8.5, the meanings brief H): each row carries its units, additive -- the
        # row's own fields as they were.  A pack built before a0.8.5 (no `meaning`): one item per schedule
        by = {r["key"]: r for r in self.rows(limit=200)["rows"]}
        pick = lambda r: [(u["unit"], u["meaning"], u["stage"], u["due_in"], u["answers"]) for u in r["per_unit"]]
        self.assertEqual(pick(by["banca"]), [("banca|bank", "bank", "young", 3, 1),
                                             ("banca|bench", "bench", "learning", -3, 1)])
        self.assertEqual(pick(by["cane"]), [("cane", "dog", "young", 1, 1)])
        self.assertEqual(pick(by["città"]), [("città", "city, town", "learning", 0, 1)])
        self.assertEqual(pick(by["pane"]), [("pane", "bread", "new", None, 0)])
        self.assertEqual(by["ingenuo"]["per_unit"], [])
        u = by["cane"]["per_unit"][0]
        self.assertEqual(sorted(u), ["again", "again_moot", "answers", "due", "due_in", "last", "meaning", "stage", "step",
                                     "unit"])
        self.assertEqual([u["step"], u["last"], u["again"]], [{"form": 2, "said": "Type the missing word"},
                                                             (T0 - timedelta(days=1)).isoformat(), False])
        self.assertEqual(by["banca"]["due_in"], -3, "the row's own fields as they were: its due the soonest")

    def test_the_count_of_meanings_beside_the_count_of_words(self):
        # a0.8.5's look-and-use review, second pass: "12 words" over 14 rows said nothing of the two words in two
        # meanings; the counts say both, for the whole list and for a filter (banca: bank and bench)
        got = self.rows(limit=200)
        self.assertEqual((got["counts"]["all"], got["counts"]["meanings"]), (6, 7))
        found = self.rows(q="banca")
        self.assertEqual((found["total"], found["total_meanings"]), (1, 2))
        found = self.rows(q="cane")
        self.assertEqual((found["total"], found["total_meanings"]), (1, 1))

    def test_one_item_per_unit_through_the_packs_units(self):
        # a pack of a0.8.5: "bench" reviewed in the unit of "bank" (the meaning table's `unit`, empty in the fixture);
        # a retired part is not a unit any more
        import sqlite3
        c = sqlite3.connect(wordpack.path_for(*self.pair))
        c.executemany("INSERT INTO meaning (key, trans, unit) VALUES (?, ?, ?)",
                      [("banca", "bank", "bank"), ("banca", "bench", "bank"), ("cane", "dog", "")])
        c.commit()
        c.close()
        self.put("banca|bench", sched(T0 - timedelta(days=3), state="learning", interval=0, retired="merged"))
        by = {r["key"]: r for r in self.rows(limit=200)["rows"]}
        self.assertEqual([(u["unit"], u["meaning"]) for u in by["banca"]["per_unit"]], [("banca|bank", "bank, bench")])
        self.assertEqual([(u["unit"], u["meaning"]) for u in by["cane"]["per_unit"]], [("cane", "dog")])

    def test_the_orders(self):
        # the word added and waiting first, then by the due (banca's sense "bench" has been due three days), the known last
        self.assertEqual(self.keys(), ["pane", "banca", "città", "cane", "gatto", "ingenuo"])
        self.assertEqual(self.keys(order="alpha"), ["banca", "cane", "città", "gatto", "ingenuo", "pane"])
        self.assertEqual(self.keys(order="last")[:4], ["città", "cane", "banca", "gatto"])
        self.assertEqual(self.keys(order="last")[4:], ["ingenuo", "pane"])
        with self.assertRaises(wordstore.WordsError):
            self.rows(order="sideways")

    def test_the_filters(self):
        self.assertEqual(self.keys(stage="learning"), ["banca", "città"])
        self.assertEqual(self.keys(stage=["young", "mature"]), ["cane", "gatto"])
        self.assertEqual(self.keys(stage="known"), ["ingenuo"])
        self.assertEqual(self.keys(topic="noun.animal"), ["cane", "gatto"])
        self.assertEqual(self.keys(topic="added"), ["pane"])
        self.assertEqual(self.keys(level=wordpack.level_of(3000)), [])
        self.assertEqual(set(self.keys(level=1)), {"pane", "città", "banca", "cane", "gatto", "ingenuo"})
        self.assertEqual(self.rows(stage="known")["counts"]["all"], 6)       # the counts are the whole list's
        with self.assertRaises(wordstore.WordsError):
            self.rows(stage="forgotten")

    def test_pages_of_rows(self):
        a = self.rows(limit=2)
        b = self.rows(limit=2, offset=2)
        c = self.rows(limit=2, offset=4)
        self.assertEqual([len(x["rows"]) for x in (a, b, c)], [2, 2, 2])
        self.assertEqual([r["key"] for x in (a, b, c) for r in x["rows"]], self.keys())
        self.assertEqual(self.rows(limit=2, offset=6)["rows"], [])
        self.assertEqual(self.rows(limit=10 ** 6)["limit"], wordstore.LIST_PAGE_MAX)

    def test_without_a_pack_the_studied_words_are_still_listed(self):
        os.unlink(wordpack.path_for(*self.pair))
        got = self.rows(limit=200)
        self.assertFalse(got["pack"])
        self.assertEqual(sorted(r["key"] for r in got["rows"]), ["banca", "cane", "città", "gatto", "pane"])

    def test_thousands_of_words_answer_a_page(self):
        # a page of the list looks at every word ONCE.  Counted, not timed: the schedules read, and the calls made (a
        # number of the program's, the same on every computer; what goes on inside one call of C's is not in it)
        def words(a, b):
            for i in range(a, b):
                with open(os.path.join(self.d(), "schedule", wordstore.file_of("w%04d" % i)), "w", encoding="utf-8") as fh:
                    json.dump(sched(T0 - timedelta(days=i % 50), interval=1 + i % 60, head="w%04d" % i), fh)

        def page(**kw):
            calls, read, real = [0], [], wordstore._read_json

            def count(_frame, event, _arg):
                calls[0] += event in ("call", "c_call")
            with mock.patch.object(wordstore, "_read_json", lambda p: read.append(p) or real(p)):
                sys.setprofile(count)
                try:
                    got = self.rows(limit=50, **kw)
                finally:
                    sys.setprofile(None)
            return got, calls[0], [os.path.basename(p) for p in read if os.path.basename(os.path.dirname(p)) == "schedule"]
        words(0, 250)
        page(q="w")
        few = page(q="w")
        words(250, 1000)
        got, _, read = page(q="w")
        self.assertEqual((got["total"], len(got["rows"])), (1001, 50))       # and città, for "town"
        self.assertEqual((len(read), len(set(read))), (750, 750), "each new schedule is read once, and those known are not read again")
        many = page(q="w")
        self.assertEqual((few[2], many[2]), ([], []), "a second page reads no schedule")
        self.assertLess(many[1], 5 * few[1], "four times the words cost about four times the calls, not sixteen")
        words(1000, 3000)
        got = self.rows(q="w12", limit=50)
        self.assertEqual(got["total"], 100)          # w1200 .. w1299
        self.assertEqual(len(got["rows"]), 50)


# ------------------------------------------------------------------ the search, folded as the language folds
class SearchItalian(Base):
    def setUp(self):
        super().setUp()
        for k in ("cane", "città", "ingenuo"):
            self.put(k, sched(T0 - timedelta(days=1)))

    def test_the_word_without_its_accent_or_its_case(self):
        self.assertEqual(self.keys(q="citta"), ["città"])
        self.assertEqual(self.keys(q="CITTÀ"), ["città"])
        self.assertEqual(self.keys(q="Cit"), ["città"])

    def test_a_meaning_in_the_gloss_language(self):
        self.assertEqual(self.keys(q="naive"), ["ingenuo"])
        self.assertEqual(self.keys(q="TOWN"), ["città"])
        self.assertEqual(self.keys(q="do"), ["cane"])                 # "dog"
        self.assertEqual(self.keys(q="zebra"), [])

    def test_the_sound(self):
        wordgen.reading_of = lambda code, head: {"translit": {"cane": "KAH-neh"}.get(head, "")}
        it = __import__("languages").get("it")
        with mock.patch.object(it, "require_tr", True):
            got = self.rows(q="kah")
        self.assertEqual([r["key"] for r in got["rows"]], ["cane"])
        self.assertEqual(got["rows"][0]["sound"], "KAH-neh")


class SearchPersian(Base):
    pair = ("fa", "en")
    builder = staticmethod(persian)

    def setUp(self):
        super().setUp()
        for k in ("کتاب", "یک", "میکنم", "خانه", "بازی"):
            self.put(k, sched(T0 - timedelta(days=1)))

    def test_arabic_letters_find_persian_words(self):
        self.assertEqual(self.keys(q="كتاب"), ["کتاب"])            # Arabic kaf
        self.assertEqual(self.keys(q="بازي"), ["بازی"])            # Arabic yeh
        self.assertEqual(self.keys(q="بازى"), ["بازی"])            # alef maksura
        self.assertEqual(sorted(self.keys(q="يك")), ["میکنم", "یک"])   # a part of a word finds it too

    def test_the_sounds_are_asked_in_the_background_once_the_list_opens(self):
        asked = []
        wordgen.reading_of = lambda code, head: asked.append(head) or {"translit": "s-" + head}
        page = wordstore.word_list(*self.pair, limit=2, now=T0)
        self.assertEqual(len(page["rows"]), 2)
        wordstore._WARMING["fa"].join()
        heads = [r["head"] for r in wordstore.word_list(*self.pair, limit=200, now=T0, sounds=False)["rows"]]
        self.assertEqual(len(heads), 5)
        self.assertEqual(sorted(asked), sorted(heads), "every word, each once")
        del asked[:]
        self.assertEqual(self.keys(q="s-خانه"), ["خانه"])
        self.assertEqual(asked, [], "the search asks the dictionary nothing more")

    def test_the_zero_width_non_joiner_is_no_letter(self):
        self.assertEqual(self.keys(q="میکنم"), ["میکنم"])
        self.assertEqual(self.keys(q="می‌کنم"), ["میکنم"])
        self.assertEqual(self.keys(q="I DO"), ["میکنم"])


class SearchArabic(Base):
    pair = ("ar", "en")
    builder = staticmethod(arabic)

    def setUp(self):
        super().setUp()
        for k in ("كتاب", "مدرسة", "قلم"):
            self.put(k, sched(T0 - timedelta(days=1)))

    def test_harakat_persian_letters_and_teh_marbuta(self):
        self.assertEqual(self.keys(q="كتاب"), ["كتاب"])
        self.assertEqual(self.keys(q="كِتَاب"), ["كتاب"])          # with the harakat
        self.assertEqual(self.keys(q="کتاب"), ["كتاب"])            # the Persian keyboard's kaf
        self.assertEqual(self.keys(q="مدرسه"), ["مدرسة"])          # ه typed for ة
        self.assertEqual(self.keys(q="School"), ["مدرسة"])
        rows = self.rows(q="كتاب")["rows"]
        self.assertEqual(rows[0]["head"], "كِتَاب")                # the word as the pack writes it


# ------------------------------------------------------------------ forgetting a word, and a sense
class Forget(Base):
    def setUp(self):
        super().setUp()
        self.put("cane", sched(T0 - timedelta(days=1)))
        self.put("banca", sched(T0 - timedelta(days=4), retired="split"))
        self.put("banca|bank", sched(T0 - timedelta(days=2)))
        self.put("banca|bench", sched(T0 - timedelta(days=3)))

    def test_a_copy_is_written_before_anything_is_deleted(self):
        seen = []
        real = os.unlink

        def unlink(p, *a, **kw):
            if os.sep + "schedule" + os.sep in p:
                seen.append(sorted(os.listdir(os.path.join(self.d(), wordstore.UNDO_DIR))))
            return real(p, *a, **kw)
        with mock.patch("os.unlink", unlink):
            got = wordstore.forget(*self.pair, "banca", now=T0)
        self.assertEqual(got["forgot"], ["banca", "banca|bank", "banca|bench"])
        self.assertEqual(len(seen), 3)
        self.assertTrue(all(s == [got["copy"] + ".json"] for s in seen), seen)
        self.assertEqual(self.files(), ["cane.json"])
        self.assertNotIn("banca", self.keys())
        f = wordstore.forgotten(*self.pair, now=T0)
        self.assertEqual([(x["key"], x["units"], x["since"], x["meaning"]) for x in f], [("banca", 3, False, "bank")])
        self.assertEqual(f[0]["until"], (T0 + timedelta(days=wordstore.UNDO_DAYS)).isoformat(timespec="microseconds"))
        self.assertEqual(self.rows()["forgotten"], f)

    def test_one_sense_alone(self):
        got = wordstore.forget(*self.pair, "banca", unit="banca|bench", now=T0)
        self.assertEqual(got["forgot"], ["banca|bench"])
        self.assertEqual(self.files(), ["banca%7Cbank.json", "banca.json", "cane.json"])
        self.assertEqual([r["senses"] for r in self.rows()["rows"] if r["key"] == "banca"], [["bank"]])

    def test_bring_it_back(self):
        before = {n: open(os.path.join(self.d(), "schedule", n), "rb").read() for n in self.files()}
        got = wordstore.forget(*self.pair, "banca", now=T0)
        back = wordstore.bring_back(*self.pair, got["copy"], now=T0 + timedelta(hours=1))
        self.assertEqual((back["kind"], back["back"], back["left"]), ("forget", 1, 0))
        after = {n: open(os.path.join(self.d(), "schedule", n), "rb").read() for n in self.files()}
        self.assertEqual(after, before)
        self.assertEqual(wordstore.forgotten(*self.pair, now=T0), [])
        with self.assertRaises(wordstore.WordsError):
            wordstore.bring_back(*self.pair, got["copy"], now=T0)

    def test_a_word_studied_since_is_left_as_it_is(self):
        got = wordstore.forget(*self.pair, "cane", now=T0)
        wordstore.answer(*self.pair, "cane", {"form": 2, "result": "right"}, T0 + timedelta(minutes=5))
        self.assertTrue(wordstore.forgotten(*self.pair, now=T0)[0]["since"])
        now = json.load(open(os.path.join(self.d(), "schedule", "cane.json")))
        back = wordstore.bring_back(*self.pair, got["copy"], now=T0 + timedelta(minutes=6))
        self.assertEqual((back["back"], back["left"]), (0, 1))
        self.assertEqual(json.load(open(os.path.join(self.d(), "schedule", "cane.json"))), now)

    def test_the_copy_expires_by_itself(self):
        got = wordstore.forget(*self.pair, "cane", now=T0)
        later = T0 + timedelta(days=wordstore.UNDO_DAYS, seconds=1)
        self.assertEqual(wordstore.forgotten(*self.pair, now=later), [])
        self.assertEqual(os.listdir(os.path.join(self.d(), wordstore.UNDO_DIR)), [])
        with self.assertRaises(wordstore.WordsError):
            wordstore.bring_back(*self.pair, got["copy"], now=later)

    def test_nothing_to_forget(self):
        with self.assertRaises(wordstore.WordsError):
            wordstore.forget(*self.pair, "gatto", now=T0)
        self.assertFalse(os.path.isdir(os.path.join(self.d(), wordstore.UNDO_DIR)))

    def test_the_quiet_hook_is_handed_the_units_and_does_the_deletion(self):
        calls = []

        def quiet(uids, do):
            calls.append(list(uids))
            self.assertEqual(len(self.files()), 4)
            do()
        wordstore.forget(*self.pair, "banca", now=T0, quiet=quiet)
        self.assertEqual(calls, [["wordprog:it-en/banca", "wordprog:it-en/banca%7Cbank",
                                  "wordprog:it-en/banca%7Cbench"]])
        self.assertTrue(wordstore.forgotten(*self.pair, now=T0)[0]["here_only"])


# ------------------------------------------------------------------ resetting the pair
class Reset(Base):
    def setUp(self):
        super().setUp()
        self.put("cane", sched(T0 - timedelta(days=1)))
        self.put("gatto", sched(T0 - timedelta(days=2)))
        wordstore.add_confirm(*self.pair, "pane", "bread", now=T0 - timedelta(days=3))
        wordstore.answer(*self.pair, "pane", {"form": 2, "result": "right"}, T0 - timedelta(days=3))
        wordstore.add_confirm(*self.pair, "acqua", "water", now=T0 - timedelta(hours=1))   # waiting: stays
        wordstore.keep_on_form1(*self.pair, "città", True, now=T0)                        # a choice: stays
        wordstore.set_settings(*self.pair, {"new_per_day": 7})
        wordstore.block(*self.pair, "tatoeba:1-2", "Il cane dorme.", now=T0)
        wordstore.placement_done(*self.pair, [{"rank": 10, "right": True}, {"rank": 40, "right": True},
                                              {"rank": 3000, "right": False}, {"rank": 3000, "right": False}],
                                 now=T0 - timedelta(days=5))

    def test_the_plan_in_numbers(self):
        p = wordstore.reset_plan(*self.pair, now=T0)
        self.assertEqual({k: p[k] for k in ("words", "added", "waiting", "units", "placement")},
                         {"words": 2, "added": 1, "waiting": 1, "units": 3, "placement": True})
        self.assertEqual(p["uids"], ["wordprog:it-en/cane", "wordprog:it-en/gatto", "wordprog:it-en/pane"])
        known = [r for r in wordstore.word_list(*self.pair, limit=200, now=T0, sounds=False)["rows"] if r["kind"] == "known"]
        self.assertTrue(known)
        self.assertEqual(p["known"], len(known), "the words the placement test counted as known, named by the sheet")

    def test_what_goes_and_what_stays(self):
        pack = open(wordpack.path_for(*self.pair), "rb").read()
        got = wordstore.reset(*self.pair, now=T0, by="Laptop")
        self.assertEqual((got["words"], got["added"], got["placement"]), (2, 1, True))
        self.assertEqual(self.files(), ["acqua.json", "citt%C3%A0.json", "pane.json"])
        pane = json.load(open(os.path.join(self.d(), "schedule", "pane.json")))
        self.assertEqual((pane["history"], pane["state"], pane["added"]["meaning"]), ([], srs.new_state(), "bread"))
        self.assertTrue(wordstore.on_form1(json.load(open(os.path.join(self.d(), "schedule", "citt%C3%A0.json")))))
        pj = self.pairjson()
        self.assertNotIn("placement", pj)
        self.assertEqual(pj["settings"]["new_per_day"], 7)
        self.assertEqual(pj["reset"]["by"], "Laptop")
        self.assertEqual(pj["reset"]["id"], got["copy"])
        self.assertIn("tatoeba:1-2", wordstore.blocked(*self.pair))
        self.assertEqual(open(wordpack.path_for(*self.pair), "rb").read(), pack)
        self.assertEqual(wordstore.placement_rank(*self.pair), 0)
        self.assertEqual(sorted(r["key"] for r in self.rows()["rows"]), ["acqua", "pane"])
        self.assertTrue(all(r["kind"] == "added" for r in self.rows()["rows"]))
        r = wordstore.resets(*self.pair, now=T0)
        self.assertEqual((r["here"]["words"], r["here"]["added"], r["elsewhere"]), (2, 1, None))

    def test_bring_the_pair_back(self):
        before = {n: open(os.path.join(self.d(), "schedule", n), "rb").read() for n in self.files()}
        got = wordstore.reset(*self.pair, now=T0)
        back = wordstore.bring_back(*self.pair, got["copy"], now=T0 + timedelta(days=2))
        self.assertEqual((back["back"], back["left"], back["placement"]), (3, 0, True))
        after = {n: open(os.path.join(self.d(), "schedule", n), "rb").read() for n in self.files()}
        self.assertEqual(after, before)
        self.assertEqual(self.pairjson()["placement"]["rank"], 40)
        self.assertNotIn("reset", self.pairjson())
        self.assertEqual(wordstore.resets(*self.pair, now=T0)["here"], None)

    def test_bringing_back_many_words_puts_every_schedule_back_and_leaves_no_temp_file(self):
        # 313 words brought back took 15 to 30 s on this computer's disk with an fsync a file one after another (~90 ms
        # each), and the pair's page gave up waiting; what is asked of the disk is TheDisk's
        for i in range(120):
            self.put("parola%03d" % i, sched(T0 - timedelta(days=1)))
        before = {n: open(os.path.join(self.d(), "schedule", n), "rb").read() for n in self.files()}
        got = wordstore.reset(*self.pair, now=T0)
        with mock.patch.object(os, "sync", side_effect=AssertionError("the whole system flushed")):
            back = wordstore.bring_back(*self.pair, got["copy"], now=T0 + timedelta(minutes=5))
        self.assertEqual(back["back"], 123)
        after = {n: open(os.path.join(self.d(), "schedule", n), "rb").read() for n in self.files()}
        self.assertEqual(after, before, "every schedule back as it was")
        self.assertEqual([n for n in os.listdir(os.path.join(self.d(), "schedule")) if n.endswith(".tmp")], [])

    def test_where_the_writeout_is_refused_every_file_has_its_own_fsync(self):
        # a Mac, Windows, or a Linux filesystem that refuses sync_file_range: an fsync a file (eight at a time), each
        # before it is put in place, and still no flush of the whole system
        for i in range(20):
            self.put("parola%03d" % i, sched(T0 - timedelta(days=1)))
        before = {n: open(os.path.join(self.d(), "schedule", n), "rb").read() for n in self.files()}
        got = wordstore.reset(*self.pair, now=T0)
        flushed, real = [], os.fsync
        placed = []
        real_replace = os.replace

        by = set()

        def fsync(fd):
            flushed.append(os.path.basename(os.readlink("/proc/self/fd/%d" % fd)) if os.path.exists("/proc/self/fd") else fd)
            if not placed:
                by.add(threading.current_thread())
            return real(fd)

        def replace(a, b):
            placed.append((os.path.basename(a), list(flushed)))
            return real_replace(a, b)
        with mock.patch.object(wordstore, "_write_out", lambda paths: False), \
                mock.patch.object(os, "fsync", fsync), mock.patch.object(os, "replace", replace), \
                mock.patch.object(os, "sync", side_effect=AssertionError("the whole system flushed")):
            back = wordstore.bring_back(*self.pair, got["copy"], now=T0 + timedelta(minutes=5))
        self.assertEqual(back["back"], 23)
        self.assertEqual({n: open(os.path.join(self.d(), "schedule", n), "rb").read() for n in self.files()}, before)
        temps = [a for a, _ in placed if a.endswith(".tmp") and not a.startswith(".pair.json.")]   # the schedules'
        self.assertEqual(len(temps), 23)
        self.assertNotIn(threading.current_thread(), by, "the words' files are flushed beside one another, not one after another")
        if os.path.exists("/proc/self/fd"):
            self.assertTrue(all(t in seen for t, seen in placed if t.endswith(".tmp")),
                            "every temp file flushed before it is put in place")

    def test_a_placement_test_taken_since_is_kept(self):
        got = wordstore.reset(*self.pair, now=T0)
        wordstore.placement_done(*self.pair, [{"rank": 10, "right": True}, {"rank": 20, "right": False},
                                              {"rank": 30, "right": False}], now=T0 + timedelta(hours=1))
        self.put("cane", sched(T0 + timedelta(hours=2)))
        back = wordstore.bring_back(*self.pair, got["copy"], now=T0 + timedelta(hours=3))
        self.assertEqual((back["back"], back["left"], back["placement"]), (2, 1, False))
        self.assertEqual(self.pairjson()["placement"]["rank"], 10)

    def test_on_this_device_only_the_marker_is_hidden_here(self):
        calls = []
        got = wordstore.reset(*self.pair, now=T0, quiet=lambda uids, do: (calls.append(uids), do()))
        self.assertEqual(len(calls[0]), 3)
        pj = self.pairjson()
        self.assertEqual(pj["placement"]["rank"], 40)                  # pair.json travels: untouched
        self.assertNotIn("reset", pj)
        self.assertEqual(wordstore.placement_rank(*self.pair), 0)       # but not counted here
        self.assertEqual(wordstore.levels(*self.pair, T0)["levels"][0]["placed"], 0)
        self.assertTrue(wordstore.resets(*self.pair, now=T0)["here"]["here_only"])
        # a placement test taken since counts
        wordstore.placement_done(*self.pair, [{"rank": 10, "right": True}, {"rank": 40, "right": False},
                                              {"rank": 50, "right": False}], now=T0 + timedelta(minutes=1))
        self.assertEqual(wordstore.placement_rank(*self.pair), 10)
        wordstore.placement_done(*self.pair, [], now=T0)
        wordstore._write_json(os.path.join(self.d(), "pair.json"), dict(self.pairjson(), placement={
            "rank": 40, "at": (T0 - timedelta(days=5)).isoformat()}))
        back = wordstore.bring_back(*self.pair, got["copy"], now=T0 + timedelta(minutes=2))
        self.assertEqual(back["back"], 3)
        self.assertEqual(wordstore.placement_rank(*self.pair), 40)
        self.assertFalse(os.path.exists(os.path.join(self.d(), wordstore.HERE_FILE)) and
                         "reset_at" in json.load(open(os.path.join(self.d(), wordstore.HERE_FILE))))

    def test_a_reset_seen_from_another_device(self):
        got = wordstore.reset(*self.pair, now=T0, by="Laptop")
        os.unlink(os.path.join(self.d(), wordstore.UNDO_DIR, got["copy"] + ".json"))   # the copy is the other's
        r = wordstore.resets(*self.pair, now=T0 + timedelta(days=1))
        self.assertEqual(r["here"], None)
        self.assertEqual(r["elsewhere"]["by"], "Laptop")
        self.assertEqual(wordstore.resets(*self.pair, now=T0 + timedelta(days=31))["elsewhere"], None)

    def test_nothing_studied_nothing_to_reset_but_the_marker(self):
        wordstore.reset(*self.pair, now=T0)
        p = wordstore.reset_plan(*self.pair, now=T0)
        self.assertEqual((p["words"], p["added"], p["units"], p["placement"]), (0, 0, 0, False))


# ------------------------------------------------------------------ what bringing back asks of the disk
class Libc:
    """ctypes.CDLL's stand-in: the real library, each call told to `tell(name, fd, result)`."""

    def __init__(self, real, tell):
        self.__dict__.update(_real=real, _tell=tell, _made={})

    def __getattr__(self, name):
        if name not in self._made:
            self._made[name] = Call(name, getattr(self._real, name), self._tell)
        return self._made[name]


class Call:
    def __init__(self, name, f, tell):
        self.__dict__.update(_name=name, _f=f, _tell=tell)

    def __setattr__(self, k, v):
        setattr(self._f, k, v)

    def __call__(self, *a):
        got = self._f(*a)
        self._tell(self._name, a[0] if a else None, got)
        return got


class TheDisk(Base):
    """BRINGING BACK WAITS FOR NO OTHER PROGRAM, NOR FOR ITS OWN FILES ONE AFTER ANOTHER, with the pair's lock held.  Two
    versions did: an fsync a file (313 words: 15 to 30 s, and the pair's page gave up), then one flush of the whole
    filesystem (syncfs, c5f317ac), which waits for whatever a browser, an emulator or a download has not yet put on
    the disk (4 to 8 s for one word).  What is looked at is what was ASKED of the disk, of which files, in which order:
    it is the same on a disk that is busy and on one that is not, so no second is counted."""

    def asked(self, do):
        """-> (what do() answers, [(what was asked, the file's inode, served)], every flush and every file put in place)"""
        import ctypes
        import concurrent.futures as futures
        seen, real_fsync, real_replace, real_cdll = [], os.fsync, os.replace, ctypes.CDLL
        self.folders, self.by, self.pools = set(), {}, []         # where files were placed; inode -> the thread that flushed it; how many at a time

        def tell(name, fd, got=0):
            ino = os.fstat(fd).st_ino if isinstance(fd, int) else None
            seen.append((name, ino, got == 0))
            if name == "fsync":
                self.by[ino] = threading.current_thread()

        def fsync(fd):
            real_fsync(fd)
            tell("fsync", fd)

        def replace(a, b):
            seen.append(("place", os.stat(a).st_ino, os.path.basename(b)))
            self.folders.add(os.stat(os.path.dirname(b)).st_ino)
            return real_replace(a, b)

        class Pool(futures.ThreadPoolExecutor):
            def __init__(me, n=None, *a, **k):
                self.pools.append(n)
                super().__init__(n, *a, **k)
        with mock.patch.object(futures, "ThreadPoolExecutor", Pool), mock.patch.object(wordstore, "_SRF", []), mock.patch.object(ctypes, "CDLL", lambda *a, **k: Libc(real_cdll(*a, **k), tell)), \
                mock.patch.object(os, "fsync", fsync), mock.patch.object(os, "replace", replace), \
                mock.patch.object(os, "sync", lambda: seen.append(("sync", None, True))):
            return do(), seen

    def only_its_own(self, seen):
        """No flush but of a file this call itself puts in place, and of the folder it is in."""
        mine = {ino for what, ino, _ in seen if what == "place"}
        self.assertTrue(mine)
        mine |= self.folders
        self.assertEqual([x for x in seen if x[0] not in ("place", "fsync", "sync_file_range")], [],
                         "the whole filesystem was flushed: that waits for every other program's data")
        self.assertEqual([x for x in seen if x[1] not in mine], [], "a file that is not this call's was flushed")

    def test_one_word_brought_back_flushes_no_other_programs_data(self):
        self.put("cane", sched(T0 - timedelta(days=1)))
        before = open(os.path.join(self.d(), "schedule", "cane.json"), "rb").read()
        got = wordstore.forget(*self.pair, "cane", now=T0)
        back, seen = self.asked(lambda: wordstore.bring_back(*self.pair, got["copy"], now=T0 + timedelta(minutes=5)))
        self.assertEqual(back["back"], 1)
        self.assertEqual(open(os.path.join(self.d(), "schedule", "cane.json"), "rb").read(), before)
        self.assertIn("cane.json", [n for what, _, n in seen if what == "place"])
        self.only_its_own(seen)

    def test_a_reset_of_313_words_brought_back_flushes_them_together(self):
        for i in range(313):
            self.put("parola%03d" % i, sched(T0 - timedelta(days=1)))
        before = {n: open(os.path.join(self.d(), "schedule", n), "rb").read() for n in self.files()}
        got = wordstore.reset(*self.pair, now=T0)
        together = wordstore._write_out([os.path.join(self.d(), "pair.json")])       # can this disk write many files out at once?
        back, seen = self.asked(lambda: wordstore.bring_back(*self.pair, got["copy"], now=T0 + timedelta(minutes=5)))
        self.assertEqual(back["back"], 313)
        self.assertEqual({n: open(os.path.join(self.d(), "schedule", n), "rb").read() for n in self.files()}, before)
        self.assertEqual([n for n in os.listdir(os.path.join(self.d(), "schedule")) if n.endswith(".tmp")], [])
        self.only_its_own(seen)
        words = {ino for what, ino, n in seen if what == "place" and n in before}
        self.assertEqual(len(words), 313)
        first = [what for what, _, _ in seen].index("place")
        fsyncs = [ino for what, ino, _ in seen[:first] if what == "fsync" and ino in words]
        self.assertEqual(sorted(fsyncs), sorted(words), "every word's file has its own fsync before the first is put in place: on btrfs "
                                                        "the fsync of one says nothing of the others")
        self.assertNotIn(threading.current_thread(), [self.by[ino] for ino in words], "they are flushed beside one another ...")
        self.assertTrue(self.pools and min(self.pools) > 1, "... several at a time, not one after another: %r" % self.pools)
        if together:
            out = [i for i, x in enumerate(seen) if x[0] == "sync_file_range" and x[1] in words]
            self.assertEqual({seen[i][1] for i in out}, words, "their data goes out together")
            self.assertLess(max(out), min(i for i, x in enumerate(seen) if x[0] == "fsync" and x[1] in words), "before the first is waited for")
        if os.name != "nt":
            placed = max(i for i, x in enumerate(seen) if x[0] == "place" and x[1] in words)
            folder = os.stat(os.path.join(self.d(), "schedule")).st_ino
            self.assertIn(("fsync", folder, True), seen[placed:], "last the folder, which holds their names")


class Placement(Base):
    def test_known_rows_and_study_it(self):
        wordstore.placement_done(*self.pair, [{"rank": 10, "right": True}, {"rank": 40, "right": True},
                                              {"rank": 3000, "right": False}, {"rank": 3000, "right": False}], now=T0)
        got = self.rows()
        self.assertEqual([(r["key"], r["kind"]) for r in got["rows"]],
                         [("cane", "known"), ("gatto", "known"), ("città", "known"), ("ingenuo", "known")])
        self.assertEqual(got["counts"]["known"], 4)
        # "Study it": the word becomes one to learn, first in the next session (added by hand, its first meaning)
        self.assertEqual(wordstore.add_confirm(*self.pair, "gatto", "cat", now=T0, own=False)["state"], "added")
        self.assertEqual({r["key"]: r["kind"] for r in self.rows()["rows"]}["gatto"], "added")
        self.assertEqual(wordstore.next(*self.pair, {}, T0)["unit"], "gatto")


if __name__ == "__main__":
    unittest.main()
