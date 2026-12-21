# SPDX-License-Identifier: GPL-3.0-or-later
"""Sets of your own (a0.8.4, the second brief): a set of a pair's words the learner fills with Add a word, studied as
a topic (lib/wordstore.py make_set, rename_set, delete_set, put_in_set, remove_from_set, sets, topics, next,
word_list; docs/words.md "Sets of your own").

    python3 -m unittest tests.test_words_sets

The owner's answers: a word put in a set comes "Only when I study the set" (never first in an ordinary session), and
it is put in from "The Words door only".  Every test runs in its own root with tests/words_fixture.py's Italian pack
and passes `now` everywhere.  The sync side is tests/test_sync_words_sets.py."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import words_fixture as F                                      # noqa: E402
import wordgen                                                 # noqa: E402
import wordpack                                                # noqa: E402
import wordstore                                               # noqa: E402

TZ = timezone(timedelta(hours=1))
T0 = datetime(2026, 12, 13, 10, 0, tzinfo=TZ)
P = ("it", "en")


def no_clock():
    raise AssertionError("the store read the clock")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="wordsets-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for mod, name, value in ((wordpack, "CORPUS_DIR", os.path.join(self.tmp, "corpus")),
                                 (wordstore, "WORDS_DIR", os.path.join(self.tmp, "words")),
                                 (wordstore, "_wall", no_clock),
                                 (wordgen, "reading_of", lambda code, head: {})):
            old = getattr(mod, name)
            setattr(mod, name, value)
            self.addCleanup(setattr, mod, name, old)
        self.addCleanup(lambda: [t.join(10) for t in list(wordstore._WARMING.values())])
        for cache in (wordstore._SCHED, wordstore._PACKS, wordstore._MEANINGS, wordstore._SOUNDS):
            cache.clear()
        F.italian(wordpack.path_for(*P)).close()

    def d(self):
        return wordstore.pair_dir(*P)

    def text(self, name):
        with open(os.path.join(self.d(), "schedule", name), encoding="utf-8") as fh:
            return fh.read()

    def files(self):
        try:
            return sorted(os.listdir(os.path.join(self.d(), "schedule")))
        except OSError:
            return []

    def colours(self, *words, at=T0):
        sid = wordstore.make_set(*P, "Colours", now=at)["id"]
        for i, w in enumerate(words):
            wordstore.put_in_set(*P, sid, w, now=at + timedelta(minutes=i))
        return sid

    def study(self, flt=None, now=T0, n=1):
        """The units next() brings, answering each right, n times."""
        got = []
        for i in range(n):
            r = wordstore.next(*P, flt or {}, now=now + timedelta(seconds=i))
            if r.get("state") != "ok":
                break
            got.append((r["unit"], r["kind"]))
            wordstore.answer(*P, r["unit"], {"form": r["post"]["form"], "result": "right"}, now + timedelta(seconds=i))
        return got


class Making(Base):
    def test_make_rename_delete(self):
        sid = wordstore.make_set(*P, "Colours", now=T0)["id"]
        self.assertEqual([(s["name"], s["words"]) for s in wordstore.sets(*P)], [("Colours", 0)])
        with self.assertRaises(wordstore.WordsError):
            wordstore.make_set(*P, "colours", now=T0)            # one name a pair, case ignored
        with self.assertRaises(wordstore.WordsError):
            wordstore.make_set(*P, "   ", now=T0)
        wordstore.rename_set(*P, sid, "Animals")
        self.assertEqual(wordstore.sets(*P)[0]["name"], "Animals")
        self.assertEqual(wordstore.delete_set(*P, sid)["state"], "ok")
        self.assertEqual(wordstore.sets(*P), [])
        self.assertFalse(os.path.exists(os.path.join(self.d(), "sets", sid)))

    def test_deleting_a_set_keeps_every_schedule(self):
        sid = self.colours("cane", "gatto")
        self.study(n=1)                                          # a word studied in an ordinary session
        wordstore.answer(*P, "gatto", {"form": 2, "result": "right"}, T0)
        before = {n: self.text(n) for n in self.files()}
        plan = wordstore.delete_set_plan(*P, sid)
        self.assertEqual((plan["words"], plan["typed"]), (2, 0))
        self.assertEqual(len(plan["uids"]), 3)
        wordstore.delete_set(*P, sid)
        after = {n: self.text(n) for n in self.files()}
        self.assertEqual(after, before)


class Putting(Base):
    def test_a_pack_word_is_grouped_not_waiting(self):
        sid = self.colours("cane")
        self.assertEqual(self.files(), [], "a pack word put in a set gets no schedule: the set only groups it")
        self.assertEqual(wordstore.sets_of(*P, "cane"), [{"id": sid, "name": "Colours"}])
        self.assertEqual(wordstore.put_in_set(*P, sid, "cani", now=T0)["state"], "already")   # its form finds it
        r = wordstore.next(*P, {}, now=T0)
        self.assertNotEqual(r.get("kind"), "added", "never first in an ordinary session (the owner's answer)")

    def test_the_study_head_counts_the_set_whole(self):
        """The set's study head (`filter.count`, a0.8.5's What to study) and its card count the same words: a word of
        one's own put in it from Add a word (no level, not in the pack) is in the set and is studied in it."""
        sid = self.colours("cane")
        wordstore.put_in_set(*P, sid, "arancione", meaning="orange", own=True, now=T0)
        topic = "set:" + sid
        r = wordstore.next(*P, {"topic": topic}, now=T0)
        self.assertEqual(r["state"], "ok", r)
        self.assertEqual(r["filter"]["count"]["words"], 2, r["filter"])
        self.assertEqual(r["filter"]["count"]["new"], 2, r["filter"])
        asked, skip = set(), []
        for _ in range(4):
            x = wordstore.next(*P, {"topic": topic}, now=T0, skip=skip)
            if x.get("state") != "ok":
                break
            asked.add(wordstore._base(x["unit"])); skip.append(x["unit"])
        self.assertEqual(asked, {"cane", "arancione"})

    def test_a_typed_word_waits_in_the_set_only(self):
        sid = self.colours()
        got = wordstore.put_in_set(*P, sid, "arancione", meaning="orange", own=True, now=T0)
        self.assertEqual(got["state"], "ok")
        self.assertEqual(self.files(), ["arancione.json"])
        doc = json.loads(self.text("arancione.json"))
        self.assertEqual((doc["added"]["meaning"], doc["added"]["set"], doc["added"]["own"]), ("orange", sid, True))
        self.assertNotEqual(wordstore.next(*P, {}, now=T0).get("unit"), "arancione")
        self.assertEqual(wordstore.hub_counts(*P, now=T0)["added"], 0, "not counted as a word waiting")
        tops = wordstore.topics(*P, now=T0)["topics"]
        self.assertNotIn("added", [t["topic"] for t in tops], "not in Added by me while it waits in the set")
        with self.assertRaises(wordstore.WordsError):
            wordstore.put_in_set(*P, sid, "viola", now=T0)       # not in the pack, and no meaning

    def test_a_word_studied_already_keeps_its_schedule(self):
        wordstore.answer(*P, "cane", {"form": 2, "result": "right"}, T0)
        before = self.text("cane.json")
        self.colours("cane")
        self.assertEqual(self.text("cane.json"), before)

    def test_remove_from_a_set(self):
        sid = self.colours("cane")
        wordstore.put_in_set(*P, sid, "arancione", meaning="orange", own=True, now=T0)
        self.assertEqual(wordstore.remove_from_set(*P, sid, "cane")["state"], "ok")
        self.assertEqual(wordstore.remove_from_set(*P, sid, "cane")["state"], "absent")
        wordstore.remove_from_set(*P, sid, "arancione")
        self.assertEqual(self.files(), [], "a typed word never studied goes with its line: nothing of it was learned")
        self.assertEqual(wordstore.sets(*P)[0]["words"], 0)

    def test_deleting_the_set_makes_a_typed_word_an_ordinary_added_word(self):
        sid = self.colours()
        wordstore.put_in_set(*P, sid, "arancione", meaning="orange", own=True, now=T0)
        self.assertEqual(wordstore.delete_set(*P, sid)["typed"], 1)
        doc = json.loads(self.text("arancione.json"))
        self.assertNotIn("set", doc["added"])
        self.assertEqual(doc["added"]["meaning"], "orange")
        self.assertEqual(wordstore.next(*P, {}, now=T0)["unit"], "arancione", "now waiting, first in the session")


class Studying(Base):
    def test_a_set_is_a_topic_right_after_added_by_me_whatever_its_size(self):
        wordstore.add_confirm(*P, "pane", "bread", now=T0)
        sid = self.colours("cane")
        tops = wordstore.topics(*P, now=T0)["topics"]
        self.assertEqual([t["topic"] for t in tops[:2]], ["added", "set:" + sid])
        self.assertEqual((tops[1]["name"], tops[1]["words"], tops[1]["own_set"]), ("Colours", 1, True))

    def test_the_set_s_session_gives_its_new_words_in_the_order_put_in(self):
        # put in against the curriculum's order (cane is the commonest): the set's order holds
        sid = self.colours("topo", "gatto", "cane")
        wordstore.put_in_set(*P, sid, "arancione", meaning="orange", own=True, now=T0 + timedelta(minutes=9))
        got = self.study({"topic": "set:" + sid}, n=6)
        self.assertEqual([u for u, k in got if k == "new"], ["topo", "gatto", "cane", "arancione"])
        r = wordstore.next(*P, {"topic": "set:" + sid}, now=T0 + timedelta(seconds=30))
        self.assertIn(r["state"], ("done", "ok"))
        if r["state"] == "ok":
            self.assertNotEqual(r["kind"], "new", "only the set's words")
        self.assertEqual(r["filter"]["name"], "Colours")

    def test_a_word_added_by_hand_outside_the_set_waits_for_an_ordinary_session(self):
        wordstore.add_confirm(*P, "pane", "bread", now=T0)
        sid = self.colours("topo")
        self.assertEqual(self.study({"topic": "set:" + sid}, n=1), [("topo", "new")])
        self.assertEqual(wordstore.next(*P, {}, now=T0 + timedelta(minutes=1))["unit"], "pane",
                         "still first in the next ordinary session")

    def test_a_set_word_below_the_placement_marker_still_comes_in_its_set(self):
        pj = os.path.join(self.d(), "pair.json")
        wordstore._write_json(pj, {"placement": {"rank": 10 ** 6, "at": T0.isoformat()}})
        sid = self.colours("cane")
        self.assertEqual(self.study({"topic": "set:" + sid}, n=1), [("cane", "new")])

    def test_out_of_its_set_a_word_is_an_ordinary_word(self):
        # the draw may reach it by itself; nothing brings it first: with or without the set, the same words come
        before = [wordstore.next(*P, {}, now=T0 + timedelta(days=i))["unit"] for i in range(8)]
        self.colours("topo")
        self.assertEqual([wordstore.next(*P, {}, now=T0 + timedelta(days=i))["unit"] for i in range(8)], before)


class TheList(Base):
    def test_your_words_names_a_set_s_words_and_filters_by_set(self):
        sid = self.colours("cane", "gatto")
        wordstore.answer(*P, "gatto", {"form": 2, "result": "right"}, T0)
        lst = wordstore.word_list(*P, now=T0, limit=200)
        by = {r["key"]: r for r in lst["rows"]}
        self.assertEqual((by["cane"]["kind"], by["cane"]["sets"]), ("set", ["Colours"]))
        self.assertEqual((by["gatto"]["kind"], by["gatto"]["sets"]), ("studied", ["Colours"]))
        self.assertEqual(lst["counts"]["set"], 1)
        only = wordstore.word_list(*P, topic="set:" + sid, now=T0, limit=200)
        self.assertEqual(sorted(r["key"] for r in only["rows"]), ["cane", "gatto"])


    def test_a_word_counted_as_known_put_in_a_set_is_one_to_learn_there(self):
        wordstore._write_json(os.path.join(self.d(), "pair.json"), {"placement": {"rank": 10 ** 6, "at": T0.isoformat()}})
        self.colours("topo")
        by = {r["key"]: r for r in wordstore.word_list(*P, now=T0, limit=500)["rows"]}
        self.assertEqual((by["topo"]["kind"], by["topo"]["stage"]), ("set", "new"))
        self.assertEqual(by["gatto"]["kind"], "known")


class ThePack(Base):
    def test_a_set_survives_a_pack_rebuild(self):
        sid = self.colours("cane", "gatto")
        os.unlink(wordpack.path_for(*P))
        F.italian(wordpack.path_for(*P)).close()
        wordstore._PACKS.clear()
        self.assertEqual([w["key"] for w in wordstore.set_words(*P, sid)["words"]], ["cane", "gatto"])

    def test_a_word_missing_from_a_rebuilt_pack_is_kept(self):
        sid = self.colours("cane")
        os.unlink(wordpack.path_for(*P))
        F.make(wordpack.path_for(*P), "it", "en", [F.W("gatto", 10, [("cat", "cat", 3)], gloss="cat")]).close()
        wordstore._PACKS.clear()
        self.assertEqual([w["key"] for w in wordstore.set_words(*P, sid)["words"]], ["cane"])
        self.assertEqual(wordstore.sets(*P)[0]["words"], 1)


if __name__ == "__main__":
    unittest.main()
