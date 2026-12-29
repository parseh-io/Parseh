# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/wordstore.py: the Words door's schedules, settings, queue and adding by hand.

Every test runs in its own Parseh root (wordpack.CORPUS_DIR and
wordstore.WORDS_DIR point into a temp folder) with a pack made by hand, and
passes `now` everywhere: the clock is replaced by one that fails, so a read of
the real time inside the logic is a failure."""
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

import words_fixture as F                                      # noqa: E402
import wordpack                                                # noqa: E402
import wordstore                                               # noqa: E402
import srs                                                     # noqa: E402

TZ = timezone(timedelta(hours=1))
T0 = datetime(2026, 12, 3, 10, 0, tzinfo=TZ)


def no_clock():
    raise AssertionError("the store read the clock")


class Base(unittest.TestCase):
    pair = ("it", "en")
    builder = staticmethod(F.italian)

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="wordstore-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for mod, name, value in ((wordpack, "CORPUS_DIR", os.path.join(self.tmp, "corpus")),
                                 (wordstore, "WORDS_DIR", os.path.join(self.tmp, "words")),
                                 (wordstore, "_wall", no_clock)):
            old = getattr(mod, name)
            setattr(mod, name, value)
            self.addCleanup(setattr, mod, name, old)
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


class Keys(unittest.TestCase):
    def test_file_names_are_stable_and_reversible(self):
        self.assertEqual(wordstore.file_of("cane"), "cane.json")
        self.assertEqual(wordstore.file_of("cane|dog"), "cane%7Cdog.json")
        self.assertEqual(wordstore.file_of("give up"), "give%20up.json")
        self.assertEqual(wordstore.file_of("سگ"), "%D8%B3%DA%AF.json")
        self.assertEqual(wordstore.file_of("ılık"), "%C4%B1l%C4%B1k.json")
        self.assertEqual(wordstore.file_of("100%"), "100%25.json")
        for key in ("cane", "cane|dog", "犬", "می‌کنم", "ılık|warm", "a.b", "../x"):
            name = wordstore.file_of(key)
            self.assertNotIn("/", name)
            self.assertEqual(wordstore.key_of(name), key)
        self.assertIsNone(wordstore.key_of(".cane.json.1234.tmp"))

    def test_pair_folder_is_named_as_its_pack(self):
        self.assertEqual(wordstore.pair_name("it", "en"), "it-en")
        self.assertEqual(os.path.basename(wordpack.path_for("it", "en")), "it-en.words.db")


class Settings(Base):
    def test_sparse_and_validated(self):
        s = wordstore.settings(*self.pair)
        self.assertEqual((s["new_per_day"], s["reviews_per_day"], s["build_sentence"], s["typed"]),
                         (20, 200, False, True))
        wordstore.set_settings(*self.pair, {"new_per_day": 5, "cards": "flip"})
        with open(os.path.join(wordstore.pair_dir(*self.pair), "pair.json")) as fh:
            self.assertEqual(json.load(fh)["settings"], {"new_per_day": 5, "cards": "flip"})
        for bad in ({"new_per_day": -1}, {"new_per_day": "5"}, {"typed": 1}, {"cards": "both"},
                    {"lowest_source": 7}, {"lowest_source": 0}, {"colour": "red"}, {"direction": "sideways"}):
            with self.assertRaises(wordstore.WordsError, msg=bad):
                wordstore.set_settings(*self.pair, bad)
        s = wordstore.set_settings(*self.pair, {"new_per_day": None})
        self.assertEqual((s["new_per_day"], s["cards"], s["explicit"]), (20, "flip", ["cards"]))

    def test_the_lowest_source_has_six_and_a_stored_five_was_everything(self):
        # a0.8.0 improvements: sentences with no translation are source 5, the word alone moved to 6
        self.assertEqual(wordstore.settings(*self.pair)["lowest_source"], 6, "the default is everything")
        path = os.path.join(wordstore.pair_dir(*self.pair), "pair.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            json.dump({"settings": {"lowest_source": 5, "typed": False}}, fh)       # written on the scale of five
        self.assertEqual(wordstore.settings(*self.pair)["lowest_source"], 6, "its 5 meant everything")
        wordstore.set_settings(*self.pair, {"typed": True})
        with open(path) as fh:
            got = json.load(fh)
        self.assertEqual((got["settings"]["lowest_source"], got["source_scale"]), (6, 6), "and is written so")
        s = wordstore.set_settings(*self.pair, {"lowest_source": 5})
        self.assertEqual(s["lowest_source"], 5, "a 5 chosen now is sentences with no translation")
        self.assertEqual(wordstore.settings(*self.pair)["lowest_source"], 5)
        with open(path, "w") as fh:
            json.dump({"settings": {"lowest_source": 3}}, fh)
        self.assertEqual(wordstore.settings(*self.pair)["lowest_source"], 3, "1 to 4 are the same on both scales")


class Ratings(unittest.TestCase):
    def test_the_specifications_table(self):
        seen = {"history": [{"at": "x"}], "state": {"state": "learning"}}
        r = wordstore.rating_of
        self.assertEqual(r({"result": "right"}, seen), "good")
        self.assertEqual(r({"result": "hint"}, seen), "hard")
        self.assertEqual(r({"result": "wrong"}, seen), "again")
        self.assertEqual(r({"result": "typo"}, seen), "again")
        self.assertIsNone(r({"result": "near"}, seen))
        self.assertEqual(r({"result": "right"}, None), "easy")              # first sight
        self.assertEqual(r({"result": "right", "first_sight": False}, None), "good")
        self.assertEqual(r({"result": "hint"}, None), "hard")               # a hint is never first sight
        self.assertEqual(r({"result": "self", "rating": "hard"}, seen), "hard")
        self.assertEqual(r({"result": "typo", "override": True}, seen), "good")
        # "I was right" after a hint is right after the hint: Hard (lane L, point 3)
        self.assertEqual(r({"result": "wrong", "override": True, "hinted": True}, None), "hard")
        with self.assertRaises(wordstore.WordsError):
            r({"result": "self"}, seen)
        with self.assertRaises(wordstore.WordsError):
            r({"result": "maybe"}, seen)


class Answers(Base):
    def test_a_file_is_written_at_each_answer(self):
        self.assertEqual(self.files(), [])
        r = wordstore.next(*self.pair, {}, T0)
        key = r["unit"]
        sizes = []
        now = T0
        for result in ("right", "wrong", "hint"):
            r = wordstore.next(*self.pair, {}, now, skip=()) if not sizes else r
            a = wordstore.answer(*self.pair, key, {"form": 1, "result": result, "ref": "tatoeba:1-1"}, now)
            s = self.sched(key)
            sizes.append(len(s["history"]))
            self.assertEqual(s["state"], a["schedule"]["state"])
            now += timedelta(minutes=30)
        self.assertEqual(sizes, [1, 2, 3])
        rows = self.sched(key)["history"]
        self.assertEqual([x["rating"] for x in rows], ["easy", "again", "hard"])
        self.assertEqual([x["before"] for x in rows], ["new", "review", "relearning"])
        self.assertFalse([n for n in os.listdir(self.sdir()) if n.endswith(".tmp")])

    def test_near_writes_nothing_and_override_is_recorded(self):
        r = wordstore.next(*self.pair, {}, T0)
        a = wordstore.answer(*self.pair, r["unit"], {"form": 2, "result": "near", "typed": "x"}, T0)
        self.assertEqual(a["state"], "again")
        self.assertEqual(self.files(), [])
        wordstore.answer(*self.pair, r["unit"], {"form": 2, "result": "typo", "override": True,
                                                 "typed": "cnae"}, T0)
        row = self.sched(r["unit"])["history"][-1]
        self.assertEqual((row["rating"], row["override"], row["typed"]), ("easy", True, "cnae"))

    def test_a_stale_answer_is_refused(self):
        r = wordstore.next(*self.pair, {}, T0)
        wordstore.answer(*self.pair, r["unit"], {"form": 1, "result": "right"}, T0, reps=0)
        with self.assertRaises(wordstore.Conflict) as e:
            wordstore.answer(*self.pair, r["unit"], {"form": 1, "result": "right"}, T0, reps=0)
        self.assertEqual(e.exception.reason, "reviewed")

    def test_the_level_is_fixed_when_the_word_is_first_shown(self):
        wordstore.answer(*self.pair, "cane", {"form": 1, "result": "right"}, T0)
        self.assertEqual((self.sched("cane")["level"], self.sched("cane")["rank"]), (1, 120))
        self.rebuild(lambda c: c.execute("UPDATE word SET level = 3, rank = 2000 WHERE key = 'cane'"))
        wordstore.answer(*self.pair, "cane", {"form": 1, "result": "right"}, T0 + timedelta(days=5))
        self.assertEqual(self.sched("cane")["level"], 1)
        rows = {r["level"]: r for r in wordstore.levels(*self.pair, T0)["levels"]}
        self.assertEqual(rows[1]["learning"] + rows[1]["known"], 1)
        self.assertEqual(rows[3]["learning"] + rows[3]["known"], 0)


class OnTheDisk(Base):
    """WHAT IS SAID TO BE WRITTEN IS ON THE DISK (a0.8.8).  Each write of the store goes to a temp file, asks the disk to
    have the whole of it (os.fsync), and only then puts it in place: a power cut leaves the old file or the new one,
    never half of one.  The pages' suites answer without that wait (tests/words_harness.py no_disk_wait), so it is
    asserted here, for each of the store's three ways to write."""

    def placed(self, do):
        """What `do` put in place, by name; each asked of the disk first, with nothing written to it since."""
        asked, named = {}, []
        real_fsync, real_replace = os.fsync, os.replace

        def fsync(fd):
            st = os.fstat(fd)
            real_fsync(fd)
            asked[st.st_dev, st.st_ino] = st.st_size

        def replace(a, b):
            st = os.stat(a)
            self.assertEqual(asked.get((st.st_dev, st.st_ino)), st.st_size,
                             "%s is put in place before the disk was asked to have the whole of it" % os.path.basename(b))
            self.assertGreater(st.st_size, 0)
            named.append(os.path.basename(b))
            return real_replace(a, b)
        with mock.patch.object(os, "fsync", fsync), mock.patch.object(os, "replace", replace):
            do()
        return named

    def test_an_answer_a_choice_and_a_setting_are_on_the_disk_before_they_are_in_place(self):
        said = []
        named = self.placed(lambda: said.extend(self.study(T0)))
        unit = said[0][0]["unit"]
        self.assertIn(wordstore.file_of(unit), named)
        self.assertEqual(self.placed(lambda: wordstore.keep_on_form1(*self.pair, unit, True, now=T0)),
                         [wordstore.file_of(unit)])
        self.assertEqual(self.placed(lambda: wordstore.set_settings(*self.pair, {"new_per_day": 7})), ["pair.json"])

    def test_a_file_put_back_as_it_was_is_on_the_disk_before_it_is_in_place(self):
        path = os.path.join(self.tmp, "back.json")
        self.assertEqual(self.placed(lambda: wordstore._write_text(path, "{}\n")), ["back.json"])

    def test_many_files_at_once_are_on_the_disk_before_any_is_in_place(self):
        # where sync_file_range serves (Linux) every file is written out and one fsync, the last's, flushes them all;
        # where it does not, each has its own (tests/test_words_list.py drives that one through "bring back")
        items = [(os.path.join(self.tmp, "many", "%d.json" % i), {"n": i}) for i in range(5)]
        done, real_out, real_fsync, real_replace = [], wordstore._write_out, os.fsync, os.replace

        def write_out(paths):
            ok = real_out(paths)
            done.append(("out", len(paths) if ok else 0))
            return ok

        def fsync(fd):
            real_fsync(fd)
            done.append(("fsync", os.fstat(fd).st_size))

        def replace(a, b):
            done.append(("place", os.path.basename(b)))
            return real_replace(a, b)
        with mock.patch.object(wordstore, "_write_out", write_out), mock.patch.object(os, "fsync", fsync), \
                mock.patch.object(os, "replace", replace):
            wordstore._write_many(items)
        first = [k for k, _ in done].index("place")
        self.assertEqual([k for k, _ in done[first:]], ["place"] * 5)
        out = [n for k, n in done[:first] if k == "out"]
        fsyncs = [n for k, n in done[:first] if k == "fsync"]
        self.assertEqual(len(out), 1)
        self.assertEqual(len(fsyncs), 1 if out == [5] else 5)
        self.assertTrue(all(fsyncs), "the disk was asked while a file was still empty")


class Queue(Base):
    def test_a_fresh_pair_starts_with_comprehension(self):
        # a0.8.0 review (lane L, point 5): comprehension is the direction a fresh pair's SETTING starts at,
        # not the direction of its first exercise -- it outlives the first answer and a word kept on form 1
        wordstore.keep_on_form1(*self.pair, "pane", True, now=T0)
        r = wordstore.next(*self.pair, {}, T0)
        self.assertEqual(r["exercise"]["direction"], "comprehension", "a choice-only file is not study")
        self.assertNotIn("direction", wordstore.settings(*self.pair)["explicit"])
        wordstore.answer(*self.pair, r["unit"], {"form": r["post"]["form"], "result": "right"}, T0)
        cfg = wordstore.settings(*self.pair)
        self.assertEqual((cfg["direction"], "direction" in cfg["explicit"]), ("comprehension", True),
                         "the Settings show it chosen")
        for _ in range(3):
            r = wordstore.next(*self.pair, {}, T0)
            self.assertEqual(r["exercise"]["direction"], "comprehension")
            wordstore.answer(*self.pair, r["unit"], {"form": r["post"]["form"], "result": "right"}, T0)
        self.assertEqual(wordstore.next(*self.pair, {}, T0 + timedelta(days=3))["exercise"]["direction"],
                         "comprehension", "the next day too")
        wordstore.set_settings(*self.pair, {"direction": "production"})
        self.assertEqual(wordstore.next(*self.pair, {}, T0)["exercise"]["direction"], "production")
        wordstore.set_settings(*self.pair, {"direction": None})     # back to the default: a pair studied
        self.assertEqual(wordstore.next(*self.pair, {}, T0)["exercise"]["direction"], "production")
        shutil.rmtree(self.sdir())
        wordstore.set_settings(*self.pair, {"direction": "production"})
        self.assertEqual(wordstore.next(*self.pair, {}, T0)["exercise"]["direction"], "production")

    def test_a_pair_studied_before_is_left_in_production(self):
        wordstore.answer(*self.pair, "cane", {"form": 1, "result": "right"}, T0)
        wordstore.set_settings(*self.pair, {"direction": None})
        wordstore.answer(*self.pair, "gatto", {"form": 1, "result": "right"}, T0)
        self.assertNotIn("direction", wordstore.settings(*self.pair)["explicit"])

    def test_a_filter_holds_for_reviews_and_counts(self):
        # a0.8.0 review (lane L, point 1): "Travel, levels 2-3" or "Added by me" is the session chosen: its
        # reviews, its counts -- not every review of the pair
        for k in ("cane", "gatto", "pane", "correre"):
            wordstore.answer(*self.pair, k, {"form": 1, "result": "right"}, T0)
        later = T0 + timedelta(days=6)                  # every first interval is fuzzed, five days at most
        whole = wordstore.next(*self.pair, {}, later)
        self.assertEqual((whole["kind"], whole["counts"]["review"]), ("review", 4))
        r = wordstore.next(*self.pair, {"topic": "noun.food"}, later)
        self.assertEqual((r["kind"], r["unit"], r["counts"]["review"]), ("review", "pane", 1))
        r = wordstore.next(*self.pair, {"topic": "noun.animal"}, later, skip=["cane", "gatto"])
        self.assertEqual(r["kind"], "new", "no review of another topic in its place")
        self.assertIn(r["exercise"]["word"]["key"], {"topo", "lupo", "cagnolino", "cavallo"})
        r = wordstore.next(*self.pair, {"level": 2}, later)
        self.assertEqual((r["kind"], r["unit"], r["counts"]["review"]), ("review", "correre", 1))
        r = wordstore.next(*self.pair, {"levels": [2, 3]}, later)
        self.assertEqual(r["unit"], "correre")
        # a word's level is the one it had when first shown, as the Levels rows count it
        path = os.path.join(self.sdir(), wordstore.file_of("pane"))
        data = self.sched("pane")
        data["level"] = 2
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        st = os.stat(path)
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 10 ** 9))
        self.assertEqual(wordstore.next(*self.pair, {"level": 2}, later)["counts"]["review"], 2)
        # Added by me: none added yet, so nothing -- not the pair's reviews
        r = wordstore.next(*self.pair, {"added": True}, later)
        self.assertEqual((r["state"], r["counts"]["review"]), ("done", 0))
        wordstore.add_confirm(*self.pair, "uva", "grapes", now=later)
        r = wordstore.next(*self.pair, {"added": True}, later)
        self.assertEqual((r["kind"], r["unit"]), ("added", "uva"))
        wordstore.answer(*self.pair, "uva", {"form": r["post"]["form"], "result": "wrong"}, later)
        r = wordstore.next(*self.pair, {"added": True}, later + timedelta(minutes=20))
        self.assertEqual((r["kind"], r["unit"]), ("learning", "uva"))
        self.assertEqual((r["counts"]["review"], r["counts"]["learning"]), (0, 1))
        # an added word waiting comes first under any filter (it ignores the level and topic filters)
        wordstore.add_confirm(*self.pair, "zanzara", "mosquito", "Una zanzara mi punge.", now=later)
        self.assertEqual(wordstore.next(*self.pair, {"level": 2}, later)["unit"], "zanzara")

    def test_new_word_limit_and_reviews_first(self):
        wordstore.set_settings(*self.pair, {"new_per_day": 2})
        done = self.study(T0, n=5, flt={"topic": "noun.animal"})
        self.assertEqual(len(done), 2)
        r = wordstore.next(*self.pair, {}, T0 + timedelta(minutes=1))
        self.assertEqual(r["state"], "done")
        self.assertEqual(r["counts"]["new"], 0)
        # six days on, the two are reviews, and come before new words (a word with no sentence, asked alone, waits
        # five days after a first right answer; the draw may bring one in: a0.8.5)
        later = T0 + timedelta(days=6)
        r = wordstore.next(*self.pair, {}, later)
        self.assertEqual((r["kind"], r["counts"]["review"]), ("review", 2))
        wordstore.set_settings(*self.pair, {"reviews_per_day": 1})
        r = wordstore.next(*self.pair, {}, later)
        self.assertEqual(r["counts"]["review"], 1)
        self.assertEqual(wordstore.hub_counts(*self.pair, later)["due"], 1)
        self.study(later, n=1)
        r = wordstore.next(*self.pair, {}, later + timedelta(minutes=1))
        self.assertEqual(r["kind"], "new")            # the review limit is spent: new words now

    def test_the_lowest_source_leaves_out_words_with_no_sentence_of_its_rank(self):
        # a0.8.0 review (lane M): "Lowest source the door may use" set to Tatoeba only, and a word with
        # no Tatoeba pair was still brought in as new and taught from its gloss or its pictogram
        wordstore.set_settings(*self.pair, {"lowest_source": 1, "new_per_day": 50})
        with_pairs = {r[0] for r in sqlite3.connect(wordpack.path_for(*self.pair)).execute(
            "SELECT DISTINCT key FROM sent WHERE source = 1")}
        first = wordstore.next(*self.pair, {}, T0)
        self.assertEqual(first["counts"]["new"], len(with_pairs))
        done = self.study(T0, n=40)
        self.assertEqual({wordstore._base(r["unit"]) for r, _a in done}, with_pairs)
        self.assertFalse({r["exercise"]["form"] for r, _a in done} & {6, 7, 8})
        # a word the learner added, with the meaning they typed, is theirs: it is still asked
        wordstore.add_confirm(*self.pair, "zanzara", "mosquito", now=T0)
        r = wordstore.next(*self.pair, {}, T0 + timedelta(minutes=5))
        self.assertEqual((r["unit"], r["exercise"]["form"]), ("zanzara", 6))
        # rank 6 again: the word alone comes back
        wordstore.set_settings(*self.pair, {"lowest_source": 6})
        self.assertGreater(wordstore.next(*self.pair, {}, T0 + timedelta(minutes=6))["counts"]["new"], 0)

    def test_sentences_with_no_translation_bring_in_only_a_word_of_one_meaning(self):
        # source 5: a word whose only sentences have no translation is new at "lowest source" 5 when it has one
        # meaning (forno), never when it has several (riva: reviews only), and at 4 not at all
        self.rebuild(lambda c: None)
        F.italian(wordpack.path_for(*self.pair), extra=F.solo_words()).close()
        wordstore._PACKS.clear()
        for lowest, want in ((4, set()), (5, {"forno"})):
            wordstore.set_settings(*self.pair, {"lowest_source": lowest, "new_per_day": 50})
            wordstore._PACKS.clear()
            c = wordstore._open_pack(*self.pair)
            try:
                info = wordstore._pack_info(c, *self.pair)
                got = {k for _l, _r, k in wordstore._new_candidates(info, c, {}, {}, 0, set(), lowest)}
            finally:
                c.close()
            self.assertEqual(got & {"forno", "riva"}, want, lowest)

    def test_added_words_come_first_and_outside_the_limit(self):
        wordstore.set_settings(*self.pair, {"new_per_day": 1, "direction": "production"})
        self.study(T0, n=1)
        self.assertEqual(wordstore.next(*self.pair, {}, T0)["state"], "done")
        self.assertEqual(wordstore.add_confirm(*self.pair, "Correre", "run", now=T0),
                         {"state": "added", "key": "correre"})
        self.assertEqual(wordstore.add_confirm(*self.pair, "zanzara", "mosquito", "Una zanzara mi punge.",
                                               now=T0 + timedelta(seconds=1)),
                         {"state": "added", "key": "zanzara"})
        self.assertEqual(wordstore.hub_counts(*self.pair, T0)["added"], 2)
        r = wordstore.next(*self.pair, {}, T0)
        self.assertEqual((r["kind"], r["unit"]), ("added", "correre"))
        wordstore.answer(*self.pair, "correre", {"form": r["post"]["form"], "result": "right"}, T0)
        self.assertTrue(self.sched("correre")["history"][0]["added"])
        r = wordstore.next(*self.pair, {}, T0)
        self.assertEqual((r["kind"], r["unit"], r["exercise"]["form"]), ("added", "zanzara", 1))
        self.assertIn("Una [[w]] mi punge.", r["exercise"]["markdown"])
        wordstore.answer(*self.pair, "zanzara", {"form": 1, "result": "right"}, T0)
        self.assertEqual(wordstore.next(*self.pair, {}, T0)["state"], "done")
        topics = wordstore.topics(*self.pair, T0)["topics"]
        self.assertEqual((topics[0]["topic"], topics[0]["name"], topics[0]["words"]),
                         ("added", "Added by me", 2))

    def test_an_added_word_comes_before_the_reviews_due(self):
        # the specification, "Adding a word by hand" step 3: "goes to the front of the next session" --
        # before the reviews due, not after them (a0.8.0 review, point 8)
        self.study(T0, n=2, flt={"topic": "noun.animal"})
        later = T0 + timedelta(days=4)
        self.assertEqual(wordstore.next(*self.pair, {}, later)["kind"], "review")
        wordstore.add_confirm(*self.pair, "zanzara", "mosquito", "Una zanzara mi punge.", now=later)
        wordstore.add_confirm(*self.pair, "correre", "run", now=later + timedelta(seconds=1))
        r = wordstore.next(*self.pair, {}, later)
        self.assertEqual((r["kind"], r["unit"]), ("added", "zanzara"))
        wordstore.answer(*self.pair, r["unit"], {"form": r["post"]["form"], "result": "right"}, later)
        self.assertEqual(wordstore.next(*self.pair, {}, later)["unit"], "correre")

    def test_a_typed_meaning_is_kept_as_the_learners_own(self):
        wordstore.add_confirm(*self.pair, "zanzara", "mosquito", own=True, now=T0)
        wordstore.add_confirm(*self.pair, "correre", "run", own=False, now=T0 + timedelta(seconds=1))
        self.assertIs(self.sched("zanzara")["added"]["own"], True)
        self.assertIs(self.sched("correre")["added"]["own"], False)
        r = wordstore.next(*self.pair, {}, T0)
        self.assertEqual(r["unit"], "zanzara")
        self.assertIn("typed by you", r["exercise"]["origin"]["says"])

    def test_a_word_kept_on_form_1(self):
        # a0.8.0 review, point 5: the word's own choice, in its schedule files (synced as progress)
        # a word with sentences (the new word is drawn, a0.8.5: one with none is asked alone, never on form 1)
        wordstore.answer(*self.pair, "cane", {"form": 1, "result": "right"}, T0)
        first = [k for k in os.listdir(self.sdir())][0]
        word = wordstore.key_of(first)
        r = wordstore.keep_on_form1(*self.pair, word, True, now=T0)
        self.assertEqual((r["on"], r["units"]), (True, [word]))
        self.assertEqual(self.sched(word)["form1"], {"on": True, "at": wordstore._stamp(T0)})
        later = T0 + timedelta(days=30)
        # production asked for (the choice is about production: comprehension has no bank cloze), so the form is
        # asserted every time, never under an `if` the draw may skip
        wordstore.set_settings(*self.pair, {"direction": "production"})
        r = wordstore.next(*self.pair, {"topic": "noun.animal"}, later)
        self.assertEqual((r["unit"], r["form1"]), (word, True))
        self.assertEqual((r["exercise"]["direction"], r["exercise"]["form"]), ("production", 1))
        wordstore.keep_on_form1(*self.pair, word, False, now=T0 + timedelta(seconds=1))
        self.assertIs(self.sched(word)["form1"]["on"], False)
        # a word never studied: the choice is kept in a file of its own, and the word is still offered as new
        wordstore.keep_on_form1(*self.pair, "pane", True, now=T0)
        self.assertTrue(self.sched("pane")["form1"]["on"])
        # (the new word is drawn, a0.8.5: on some day of twenty it is pane)
        got = [wordstore.next(*self.pair, {"topic": "noun.food"}, T0 + timedelta(days=i, minutes=1)) for i in range(20)]
        got = [(r["kind"], r["unit"], r["form1"]) for r in got if r["unit"] == "pane"]
        self.assertTrue(got)
        self.assertEqual(set(got), {("new", "pane", True)})
        with self.assertRaises(wordstore.WordsError):
            wordstore.keep_on_form1(*self.pair, "nonesiste", True, now=T0)
        page = wordstore.word_page(*self.pair, word)
        self.assertEqual([u["form1"] for u in page["units"]], [False])

    def test_a_split_part_inherits_form_1(self):
        wordstore.answer(*self.pair, "banca", {"form": 1, "result": "right", "trans": "bank"}, T0)
        wordstore.keep_on_form1(*self.pair, "banca", True, now=T0)
        later = T0 + timedelta(days=5)
        wordstore.next(*self.pair, {}, later)            # the split happens when the word is shown
        parts = [k for k in map(wordstore.key_of, os.listdir(self.sdir())) if k.startswith("banca|")]
        self.assertTrue(parts)
        for k in parts:
            self.assertTrue(self.sched(k)["form1"]["on"], k)

    def test_a_book_topic_is_named_by_its_title(self):
        # lane H saw `book:<slug>` on the pair's page: the pack keeps the titles (meta "shelf")
        def edit(c):
            c.executemany("INSERT INTO topic VALUES (?,?,?)",
                          [(k, "book:il-libro", "book:il-libro") for (k,) in
                           c.execute("SELECT key FROM word WHERE nsent > 0 LIMIT 12").fetchall()])
        self.rebuild(edit)
        before = {t["topic"]: t["name"] for t in wordstore.topics(*self.pair, T0, min_words=1)["topics"]}
        self.assertEqual(before.get("book:il-libro"), "book:il-libro")     # an older pack: the address
        self.rebuild(lambda c: c.execute("INSERT OR REPLACE INTO meta VALUES ('shelf', ?)",
                                         (json.dumps({"book:il-libro": "Il libro"}),)))
        after = {t["topic"]: t["name"] for t in wordstore.topics(*self.pair, T0, min_words=1)["topics"]}
        self.assertEqual(after.get("book:il-libro"), "Il libro")

    def test_many_reviews_with_nothing_to_make_are_passed_over(self):
        # lane M's finding: a review nothing can be made of was skipped by calling next() again,
        # one call deeper per word -- past Python's recursion limit with enough of them
        os.makedirs(self.sdir(), exist_ok=True)
        st = dict(srs.new_state(), state="review", due=(T0 - timedelta(days=1)).isoformat(), interval=3, reps=2)
        n = sys.getrecursionlimit() + 200
        for i in range(n):
            with open(os.path.join(self.sdir(), wordstore.file_of("ignoto%04d" % i)), "w", encoding="utf-8") as fh:
                json.dump({"head": "ignoto%04d" % i, "trans": "", "level": 1, "state": st,
                           "history": [{"at": T0.isoformat(), "rating": "good"}]}, fh)
        wordstore.set_settings(*self.pair, {"reviews_per_day": 9999})
        r = wordstore.next(*self.pair, {}, T0)
        self.assertEqual((r["state"], r["kind"]), ("ok", "new"))

    def test_a_word_kept_on_form_1_before_study_can_be_added(self):
        # a0.8.0 review (lane L, point 4a): a file holding only the choice is not study
        wordstore.keep_on_form1(*self.pair, "pane", True, now=T0)
        self.assertEqual([(f["key"], f["studying"]) for f in wordstore.add_word(*self.pair, "pane")["found"]],
                         [("pane", False)])
        r = wordstore.add_confirm(*self.pair, "pane", "bread", now=T0)
        self.assertEqual(r, {"state": "added", "key": "pane"})
        s = self.sched("pane")
        self.assertEqual((s["added"]["meaning"], s["form1"]["on"]), ("bread", True), "and it keeps the choice")
        r = wordstore.next(*self.pair, {}, T0)
        self.assertEqual((r["kind"], r["unit"], r["form1"]), ("added", "pane", True))

    def test_added_and_waiting_says_so(self):
        wordstore.add_confirm(*self.pair, "uva", "grapes", now=T0)
        f = wordstore.add_word(*self.pair, "uva")["found"][0]
        self.assertEqual((f["studying"], f["unit"], f["waiting"]), (True, "uva", True))
        r = wordstore.add_confirm(*self.pair, "uva", "grapes", now=T0)
        self.assertEqual((r["state"], r["key"], r["waiting"]), ("already", "uva", True))
        self.assertIs(wordstore.bring_forward(*self.pair, "uva", T0)["moved"], False)
        wordstore.answer(*self.pair, "uva", {"form": 6, "result": "right"}, T0)
        f = wordstore.add_word(*self.pair, "uva")["found"][0]
        self.assertEqual((f["studying"], f["unit"], f["waiting"]), (True, "uva", False))
        self.assertIs(wordstore.bring_forward(*self.pair, "uva", T0)["moved"], True)

    def test_added_twice_says_already_and_brings_forward(self):
        wordstore.answer(*self.pair, "cane", {"form": 1, "result": "right"}, T0)
        r = wordstore.add_confirm(*self.pair, "cani", "dog", now=T0)
        self.assertEqual((r["state"], r["key"]), ("already", "cane"))
        self.assertEqual(wordstore.hub_counts(*self.pair, T0)["due"], 0)
        wordstore.bring_forward(*self.pair, "cane", T0)
        self.assertEqual(wordstore.hub_counts(*self.pair, T0)["due"], 1)
        self.assertEqual(wordstore.next(*self.pair, {}, T0)["unit"], "cane")

    def test_add_word_finds_by_word_and_by_meaning(self):
        got = wordstore.add_word(*self.pair, "Cani")
        self.assertEqual([(f["key"], f["by"]) for f in got["found"]], [("cane", "word")])
        got = wordstore.add_word(*self.pair, "dog")
        self.assertEqual({f["key"] for f in got["found"]}, {"cane", "cagnolino"})
        self.assertEqual(got["found"][0]["meanings"][0]["shown"], "dog")
        r = wordstore.add_confirm(*self.pair, "banca", "bench", now=T0)
        self.assertEqual(r["key"], "banca|bench")      # the meaning chosen selects the sense
        # lane G: the meaning typed as English is, not as the pack keys it ("happy" is kept as "happi")
        got = wordstore.add_word(*self.pair, "Dogs")
        self.assertEqual({f["key"] for f in got["found"]}, {"cane", "cagnolino"})
        self.assertEqual({f["by"] for f in got["found"]}, {"meaning"})

    def test_filters_and_the_placement_marker(self):
        r = wordstore.next(*self.pair, {"level": 2}, T0)
        self.assertEqual(r["exercise"]["word"]["level"], 2)
        # the topic's words only, drawn (a0.8.5): over days, each of them, and no other
        got = {wordstore.next(*self.pair, {"topic": "verb.motion"}, T0 + timedelta(days=i))["exercise"]["word"]["key"]
               for i in range(20)}
        c = wordstore._open_pack(*self.pair)
        motion = wordstore._pack_info(c, *self.pair).topic_map(c)["verb.motion"]
        c.close()
        self.assertEqual(got, set(motion))
        items = wordstore.placement_items(*self.pair, "s", n=6)["items"]
        self.assertEqual([i["rank"] for i in items], sorted(i["rank"] for i in items))
        self.assertTrue(all(":::exercise single-choice" in i["markdown"] for i in items))
        done = wordstore.placement_done(*self.pair, [
            {"rank": 120, "right": True}, {"rank": 140, "right": True}, {"rank": 160, "right": True},
            {"rank": 300, "right": False}, {"rank": 400, "right": True}, {"rank": 600, "right": False},
            {"rank": 620, "right": False}], T0)
        self.assertEqual(done["rank"], 160)
        with open(os.path.join(wordstore.pair_dir(*self.pair), "pair.json")) as fh:
            self.assertEqual(json.load(fh)["placement"]["rank"], 160)
        offered = {r["exercise"]["word"]["rank"] for r, _a in self.study(T0, n=20)}
        self.assertTrue(offered and min(offered) > 160, offered)
        r = wordstore.next(*self.pair, {"below": True, "level": 1}, T0)
        self.assertLessEqual(r["exercise"]["word"]["rank"], 160)
        rows = {x["level"]: x for x in wordstore.levels(*self.pair, T0)["levels"]}
        self.assertGreater(rows[1]["placed"], 0)

    # (the curriculum's rule -- the word that makes the most sentences readable -- was replaced in a0.8.5 by a draw,
    # the commoner likelier: tests/test_words_own_first.py DrawNew)

    def test_blocked_sentences_are_never_offered(self):
        refs = [s["ref"] for s in wordstore.word_page(*self.pair, "cane")["sentences"]]
        for ref in refs[:-1]:
            wordstore.block(*self.pair, ref, "src", T0)
        self.assertEqual(set(wordstore.blocked(*self.pair)), set(refs[:-1]))
        for i in range(10):
            ex = wordstore.next(*self.pair, {"topic": "noun.animal"}, T0 + timedelta(seconds=i),
                                skip={"topo", "gatto", "cavallo", "lupo", "cagnolino", "mela"})
            if ex["unit"] == "cane":
                self.assertEqual(ex["exercise"]["sentence"], refs[-1])
        page = wordstore.word_page(*self.pair, "cane")
        self.assertEqual(sum(s["blocked"] for s in page["sentences"]), len(refs) - 1)


class HiddenMeanings(Base):
    """fixes.md 29, the owner's answer of 2026-12-12: a meaning the exercises never show (trans_ok, gloss_ok) is not
    shown by the readers that skipped the checks either -- the add box, the word's page, the placement test and the
    tap cloud (wordspage.look_word)."""

    def hide(self):
        def edit(c):
            c.executemany("INSERT INTO register VALUES (?,?,?,?,?,?)", [("gatto", "cat", "vulgar", 1, 1.0, -1),
                                                                          ("gatto", "", "vulgar", 1, 1.0, -1),
                                                                          ("banca", "bench", "offensive", 0, 0.5, -1)])
        self.rebuild(edit)

    def readers(self):
        import wordspage
        f = {x["key"]: x for x in wordstore.add_word(*self.pair, "gatto")["found"]}["gatto"]
        page = wordstore.word_page(*self.pair, "gatto")
        bank = wordstore.word_page(*self.pair, "banca")
        look = wordspage.look_word(*self.pair, "gatto")
        html = wordspage.word_page(*self.pair, "gatto")
        items = [i for seed in "abcdefgh" for i in wordstore.placement_items(*self.pair, seed, n=20)["items"]]
        return {"add": (f["gloss"], [m["shown"] for m in f["meanings"]]),
                "page": (page["gloss"], [s["shown"] for s in page["senses"]]),
                "bank": [s["shown"] for s in bank["senses"]],
                "look": [m for e in look["entries"] if e.get("key") == "gatto" for m in e["meanings"]],
                "html": ("&ldquo;cat&rdquo;" in html, "<b>cat</b>" in html),
                "placed": any(i["key"] == "gatto" for i in items),
                "answers": {i["options"][i["answer"]] for i in items}}

    def test_a_hidden_meaning_is_in_no_reader(self):
        before = self.readers()
        self.assertEqual(before["add"], ("cat", ["cat"]))
        self.assertIn("bench", before["bank"])
        self.hide()
        got = self.readers()
        self.assertEqual(got["add"], ("", []))
        self.assertEqual(got["page"], ("", []))
        self.assertEqual(got["bank"], ["bank"])
        self.assertEqual(got["look"], [])
        self.assertEqual(got["html"], (False, False))
        self.assertEqual(before["html"], (True, True))
        self.assertFalse(got["placed"])
        self.assertNotIn("cat", got["answers"])
        self.assertNotIn("bench", got["answers"])


class Splits(Base):
    def test_split_by_the_pack_then_merged_back(self):
        wordstore.answer(*self.pair, "banca", {"form": 1, "result": "right", "trans": "bank"}, T0)
        self.assertEqual(self.files(), ["banca%7Cbank.json", "banca%7Cbench.json", "banca.json"])
        for k in ("banca|bank", "banca|bench"):
            s = self.sched(k)
            self.assertEqual((s["split"], s["state"]["interval"]), ("pack", 4))
        # the whole word rests: its unsorted sentence would keep a third schedule of banca alive;
        # it reviews the parts instead, from the meaning to the word (lane G)
        self.assertEqual(self.sched("banca")["retired"], "split")
        later = T0 + timedelta(days=4)
        wordstore.set_settings(*self.pair, {"direction": "production", "new_per_day": 0})
        r = wordstore.next(*self.pair, {}, later, skip={"banca|bank"})
        self.assertEqual(r["unit"], "banca|bench")
        # a part answered later is the newest; then the pack stops supporting the split
        wordstore.answer(*self.pair, "banca|bench", {"form": 2, "result": "wrong", "trans": "bench"}, later)
        self.rebuild(lambda c: c.execute("UPDATE trans SET split = 0 WHERE key = 'banca'"))
        wordstore.next(*self.pair, {}, later + timedelta(minutes=1))
        self.assertEqual(self.sched("banca|bench")["retired"], "merged")
        self.assertEqual(self.sched("banca|bank")["retired"], "merged")
        self.assertEqual(self.sched("banca")["state"], self.sched("banca|bench")["state"])
        with self.assertRaises(wordstore.Conflict):
            wordstore.answer(*self.pair, "banca|bench", {"form": 1, "result": "right"}, later)

    def test_one_answer_on_a_split_word_is_one_word_due_today(self):
        # lane E: one wrong answer on banca (which the pack splits) made the due count jump to 3 --
        # banca, banca|bench and banca|bank all learning.  The part of the sentence's translation
        # goes on; the other part waits for tomorrow, as Anki buries a card's siblings
        wordstore.set_settings(*self.pair, {"direction": "production"})
        wordstore.answer(*self.pair, "banca", {"form": 1, "result": "wrong", "trans": "bench",
                                               "ref": "x"}, T0)
        self.assertEqual(wordstore.hub_counts(*self.pair, T0 + timedelta(minutes=2))["due"], 1)
        r = wordstore.next(*self.pair, {}, T0 + timedelta(minutes=2))
        self.assertEqual((r["unit"], r["kind"]), ("banca|bench", "learning"))
        self.assertEqual(r["exercise"]["trans"], "bench")
        # the next day the other part comes, as the spec's split gave it the word's state
        tomorrow = T0 + timedelta(days=1, hours=1)
        units = set()
        for i in range(2):
            r = wordstore.next(*self.pair, {}, tomorrow, skip=units)
            units.add(r["unit"])
        self.assertIn("banca|bank", units)

    def test_split_on_evidence(self):
        self.rebuild(lambda c: c.execute("UPDATE trans SET split = 0 WHERE key = 'banca'"))
        now = T0
        for trans, result in (("bank", "right"), ("bench", "wrong"), ("bench", "wrong"), ("bench", "wrong")):
            a = wordstore.answer(*self.pair, "banca", {"form": 2, "result": result, "trans": trans}, now)
            now += timedelta(hours=1)
        self.assertEqual(a["split"], "banca|bench")
        self.assertEqual(self.sched("banca|bench")["split"], "evidence")
        # what is left of banca is drawn (the others skipped until it comes), and never as the sense split off
        skip = {"banca|bench"}
        for _ in range(12):
            r = wordstore.next(*self.pair, {}, now + timedelta(days=1), skip=skip)
            if r.get("state") != "ok" or r["unit"] == "banca":
                break
            skip.add(r["unit"])
        self.assertEqual((r.get("state"), r.get("unit")), ("ok", "banca"), r)
        self.assertNotEqual(r["exercise"]["trans"], "bench")


class NoPack(Base):
    builder = None

    def test_a_missing_pack_is_a_state(self):
        for got in (wordstore.next("it", "en", {}, T0), wordstore.levels("it", "en", T0),
                    wordstore.topics("it", "en", T0), wordstore.placement_items("it", "en", "s")):
            self.assertEqual((got["state"], got["pack"]), ("no pack", "missing"))
        self.assertEqual(wordstore.hub_counts("it", "en", T0)["due"], 0)
        self.assertEqual(wordstore.hub_stats(T0), {"pairs": 0, "due": 0, "by_pair": {}})
        self.assertEqual(wordstore.add_word("it", "en", "cane")["state"], "no pack")
        self.assertEqual(wordstore.add_confirm("it", "en", "cane", "dog", now=T0)["state"], "added")
        self.assertEqual(wordstore.hub_stats(T0)["pairs"], 1)

    def test_a_pack_of_another_format_is_not_read(self):
        F.italian(wordpack.path_for("it", "en")).close()
        c = sqlite3.connect(wordpack.path_for("it", "en"))
        c.execute("UPDATE meta SET value = '0' WHERE key = 'format'")
        c.commit()
        c.close()
        self.assertEqual(wordstore.next("it", "en", {}, T0)["pack"], "out of date")


class OtherLanguages(Base):
    builder = None

    def run_pair(self, code, builder, word):
        self.pair = (code, "en")
        builder(wordpack.path_for(code, "en")).close()
        r = wordstore.next(code, "en", {}, T0)
        self.assertEqual(r["state"], "ok")
        wordstore.answer(code, "en", word, {"form": 1, "result": "right"}, T0)
        self.assertIn(wordstore.file_of(word), self.files())
        self.assertEqual(wordstore.word_page(code, "en", word)["units"][0]["key"], word)
        return r

    def test_persian(self):
        self.run_pair("fa", F.persian, "سگ")
        self.assertEqual(wordstore.add_confirm("fa", "en", "می‌کنم", "I do", now=T0)["key"], "میکنم")

    def test_japanese(self):
        self.run_pair("ja", F.japanese, "犬")

    def test_turkish(self):
        self.run_pair("tr", F.turkish, "ılık")
        self.assertEqual(wordstore.add_confirm("tr", "en", "ILIK", "warm", now=T0)["state"], "already")
        self.assertEqual(wordstore.add_confirm("tr", "en", "İstanbul", "Istanbul", now=T0)["key"], "istanbul")


class PosSplit(Base):
    """A WORD STUDIED WHOLE, THEN SPLIT BY PART OF SPEECH (a0.8.5, the seven points B; the owner's rule of
    2026-12-21): the part that keeps the word's first meaning keeps its schedule and its history, the other starts as
    new. A split of one part of speech (banca: bank and bench, both nouns) still gives each part the word's state."""

    def split_by_pos(self, pos_bench="verb", seat=None):
        def edit(c):
            c.execute("UPDATE trans SET split = 1 WHERE key = 'banca'")
            if seat:
                c.execute("INSERT INTO trans (key, trans, shown, n, dict_sense, split) VALUES ('banca', 'seat', 'seat', "
                          "3, -1, 1)")
            c.execute("CREATE TABLE IF NOT EXISTS meaning (key TEXT NOT NULL, trans TEXT NOT NULL, entry INTEGER NOT "
                      "NULL DEFAULT -1, line INTEGER NOT NULL DEFAULT -1, via TEXT NOT NULL DEFAULT '', unit TEXT NOT "
                      "NULL DEFAULT '', kind TEXT NOT NULL DEFAULT '')")
            c.execute("CREATE TABLE IF NOT EXISTS dentry (key TEXT NOT NULL, entry INTEGER NOT NULL, nth INTEGER NOT "
                      "NULL, head TEXT NOT NULL, sound TEXT NOT NULL DEFAULT '', pos TEXT NOT NULL DEFAULT '', parts "
                      "TEXT NOT NULL DEFAULT '', lines TEXT NOT NULL DEFAULT '[]', said TEXT NOT NULL DEFAULT '', "
                      "words TEXT NOT NULL DEFAULT '[]')")
            c.execute("DELETE FROM meaning WHERE key = 'banca'")
            c.execute("DELETE FROM dentry WHERE key = 'banca'")
            c.executemany("INSERT INTO meaning (key, trans, entry) VALUES ('banca', ?, ?)",
                          [("bank", 901), ("bench", 902)] + ([("seat", 903)] if seat else []))
            c.executemany("INSERT INTO dentry (key, entry, nth, head, pos) VALUES ('banca', ?, ?, 'banca', ?)",
                          [(901, 0, "noun"), (902, 1, pos_bench)] + ([(903, 2, seat)] if seat else []))
        self.rebuild(edit)

    def studied_whole(self):
        self.rebuild(lambda c: c.execute("UPDATE trans SET split = 0 WHERE key = 'banca'"))
        wordstore.answer(*self.pair, "banca", {"form": 1, "result": "right", "trans": "bank"}, T0)
        wordstore.answer(*self.pair, "banca", {"form": 1, "result": "right", "trans": "bank"}, T0 + timedelta(days=1))
        self.assertEqual(self.files(), ["banca.json"])
        return self.sched("banca")

    def test_the_part_with_the_first_meaning_keeps_the_schedule(self):
        whole = self.studied_whole()
        self.split_by_pos()
        wordstore.next(*self.pair, {"new_per_day": 0}, T0 + timedelta(days=60))
        bank, bench = self.sched("banca|bank"), self.sched("banca|bench")
        self.assertEqual(bank["state"], whole["state"])
        self.assertEqual(len(bank["history"]), len(whole["history"]))
        self.assertEqual(bench["state"], srs.new_state())
        self.assertEqual(bench["history"], [])

    def test_a_part_of_the_keepers_own_kind_inherits(self):
        # the coordinator's answer (2026-12-21, پیش: ago and ahead both adverbs): only a part of ANOTHER part of speech
        # starts new; a second part of the keeper's kind inherits, as a split within one part of speech always did
        whole = self.studied_whole()
        self.split_by_pos("verb", seat="noun")
        wordstore.next(*self.pair, {"new_per_day": 0}, T0 + timedelta(days=60))
        bank, seat, bench = self.sched("banca|bank"), self.sched("banca|seat"), self.sched("banca|bench")
        self.assertEqual((bank["state"], len(bank["history"])), (whole["state"], len(whole["history"])))
        self.assertEqual(seat["state"], whole["state"])
        self.assertEqual(seat["history"], [])
        self.assertEqual(bench["state"], srs.new_state())

    def test_one_part_of_speech_still_inherits(self):
        whole = self.studied_whole()
        self.split_by_pos("noun")
        wordstore.next(*self.pair, {"new_per_day": 0}, T0 + timedelta(days=60))
        self.assertEqual(self.sched("banca|bench")["state"], whole["state"])


if __name__ == "__main__":
    unittest.main()
