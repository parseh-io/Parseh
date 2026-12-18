# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.5 (TODOs/PROMPT-a0.8.5-words-bump-and-cram.md): "Study again" for one word, and "Cram…" on a topic or a set.

STUDY AGAIN (wordstore.study_again): a word studied already goes back to the scheduler's first relearning step, due
now, first in the next session even past the day's review limit; its answers, history, sets and choices are kept, and
Undo (wordstore.study_again_undo) puts its file back byte for byte.

CRAM (wordstore.cram_plan, cram, cram_exercise, cram_answer): review that changes nothing.  Every file of the pair's
folder and the sync's list of touched files are the same, byte for byte, after a cram with wrong answers, "I was
right" and Skip, in both choices, on a topic and on a set; blocking a sentence is the one thing that writes.

Run:  python3 tests/test_words_cram.py"""
import hashlib
import json
import os
import random
import sys
import unittest
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from test_wordstore import Base, T0                            # noqa: E402
import wordstore                                               # noqa: E402
import wordgen                                                 # noqa: E402
import synctouch                                               # noqa: E402


def mature(test, key, now, ivl=40):
    """A word made mature by hand: a review due in a month, with the answers it took to get there."""
    path = os.path.join(test.sdir(), wordstore.file_of(key))
    with open(path, encoding="utf-8") as fh:
        s = json.load(fh)
    s["state"] = dict(s["state"], state="review", interval=ivl, ease=2.5, step=0,
                      due=(now + timedelta(days=30)).isoformat(), last_review=now.isoformat())
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(s, ensure_ascii=False, indent=1) + "\n")
    os.utime(path, ns=(os.stat(path).st_atime_ns, os.stat(path).st_mtime_ns + 10 ** 9))


def snapshot(root):
    """Every file under `root`, by its bytes' hash; and the sync's touched paths."""
    out = {}
    for dirpath, _dirs, names in os.walk(root):
        for n in names:
            p = os.path.join(dirpath, n)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, root)] = hashlib.sha256(fh.read()).hexdigest()
    with synctouch._LOCK:
        touched = sorted(synctouch._PATHS)
    return out, touched


class StudyAgain(Base):
    def setUp(self):
        super().setUp()
        wordstore.set_settings(*self.pair, {"direction": "production"})
        self.done = self.study(T0, n=4, flt={"topic": "noun.animal"})
        self.keys = [r["unit"] for r, _a in self.done]

    def test_a_mature_word_goes_back_to_learning_due_now_and_keeps_the_rest(self):
        key = self.keys[0]
        mature(self, key, T0)
        sid = wordstore.make_set(*self.pair, "Animals", now=T0)["id"]
        wordstore.put_in_set(*self.pair, sid, key, now=T0)
        wordstore.keep_on_form1(*self.pair, key, True, now=T0)
        before = self.sched(key)
        self.assertEqual(wordgen.stage(before), "mature")
        now = T0 + timedelta(days=2)
        r = wordstore.study_again(*self.pair, key, now)
        self.assertEqual(r["state"], "ok")
        self.assertTrue(r.get("undo"))
        after = self.sched(key)
        self.assertEqual(after["state"]["state"], "relearning")
        self.assertEqual(after["state"]["step"], 0)
        self.assertLessEqual(wordstore._parse(after["state"]["due"]), now)
        self.assertEqual(wordgen.stage(after), "learning")
        self.assertEqual(after["history"], before["history"])            # its answers kept
        self.assertEqual(after["state"]["reps"], before["state"]["reps"])
        self.assertEqual(after["state"]["lapses"], before["state"]["lapses"])
        self.assertEqual(after["form1"], before["form1"])                # its choice kept
        self.assertIn(key, [w["key"] for w in wordstore.set_words(*self.pair, sid)["words"]])   # its set kept
        self.assertEqual(r["stage"], "learning")

    def test_it_comes_first_ahead_of_words_due_earlier_even_at_the_review_limit(self):
        for k in self.keys:
            mature(self, k, T0)
        # three words due days ago, one studied again now: it comes first
        later = T0 + timedelta(days=40)
        again = self.keys[3]
        wordstore.study_again(*self.pair, again, later)
        r = wordstore.next(*self.pair, {}, later)
        self.assertEqual((r["unit"], r["kind"]), (again, "again"))
        # the review limit spent: still first
        wordstore.set_settings(*self.pair, {"reviews_per_day": 1})
        self.study(later, n=1, flt={"topic": "noun.food"})          # nothing to do with the limit: a new word
        other = self.keys[0]
        out = wordstore.answer(*self.pair, other, {"form": 1, "result": "right"}, later)
        self.assertEqual(out["state"], "ok")
        self.assertEqual(wordstore._today(wordstore._schedules(wordstore.pair_dir(*self.pair)), later,
                                          wordstore._srs_cfg(wordstore.settings(*self.pair)))["review"], 1)
        r = wordstore.next(*self.pair, {}, later + timedelta(seconds=5))
        self.assertEqual((r["unit"], r["kind"]), (again, "again"))
        # once answered it is an ordinary relearning word, counted among the day's reviews
        wordstore.answer(*self.pair, again, {"form": r["post"]["form"], "result": "right"}, later + timedelta(seconds=6),
                         reps=r["post"]["reps"])
        self.assertEqual(self.sched(again)["history"][-1]["before"], "review")
        r = wordstore.next(*self.pair, {}, later + timedelta(seconds=7))
        self.assertNotEqual(r.get("kind"), "again")

    def test_undo_puts_the_file_back_byte_for_byte(self):
        key = self.keys[1]
        mature(self, key, T0)
        path = os.path.join(self.sdir(), wordstore.file_of(key))
        with open(path, "rb") as fh:
            raw = fh.read()
        r = wordstore.study_again(*self.pair, key, T0 + timedelta(days=1))
        with open(path, "rb") as fh:
            self.assertNotEqual(fh.read(), raw)
        u = wordstore.study_again_undo(*self.pair, r["undo"], T0 + timedelta(days=1, seconds=3))
        self.assertEqual(u["state"], "ok")
        with open(path, "rb") as fh:
            self.assertEqual(fh.read(), raw)
        # the copy is gone, and is no forgotten word
        self.assertEqual(wordstore.forgotten(*self.pair, T0 + timedelta(days=1, seconds=4)), [])
        with self.assertRaises(wordstore.WordsError):
            wordstore.study_again_undo(*self.pair, r["undo"], T0 + timedelta(days=1, seconds=5))

    def test_not_for_a_word_never_studied_or_waiting(self):
        with self.assertRaises(wordstore.WordsError):
            wordstore.study_again(*self.pair, "uva", T0)                     # never studied: no file
        wordstore.add_confirm(*self.pair, "zanzara", "mosquito", "Una zanzara mi punge.", now=T0)
        with self.assertRaises(wordstore.WordsError):
            wordstore.study_again(*self.pair, "zanzara", T0)                 # added and waiting: first already


class StudyAgainWhereItChangesSomething(Base):
    # a0.8.5's look-and-use review, second pass: Study again is not drawn where it would change nothing -- a word
    # learning on its first step and due now is already where Study again would put it
    def test_moot_for_a_word_on_its_first_step_due_now_not_for_a_mature_one(self):
        import wordspage
        wordstore.set_settings(*self.pair, {"direction": "production"})
        wordstore.answer(*self.pair, "cane", {"form": 2, "result": "wrong"}, T0)
        wordstore.answer(*self.pair, "gatto", {"form": 2, "result": "right"}, T0)
        mature(self, "gatto", T0)
        now = T0 + timedelta(hours=2)
        rows = {r["key"]: r for r in wordstore._rows(*self.pair, now)[0]}
        self.assertTrue(rows["cane"].get("again_moot"), rows["cane"])
        self.assertFalse(rows["gatto"].get("again_moot"), rows["gatto"])
        self.assertTrue(wordstore.word_page(*self.pair, "cane", now=now)["again_moot"])
        self.assertFalse(wordstore.word_page(*self.pair, "gatto", now=now)["again_moot"])
        units = wordstore.word_page(*self.pair, "cane", now=now)["units"]
        self.assertEqual(wordspage.again_line("cane", units, moot=True), "")


class Cram(Base):
    def setUp(self):
        super().setUp()
        wordstore.set_settings(*self.pair, {"direction": "production", "new_per_day": 2})
        # two words met (named: the new word is drawn since a0.8.5, and lupo must stay unmet)
        for i, k in enumerate(("cane", "gatto")):
            wordstore.answer(*self.pair, k, {"form": 2, "result": "right"}, T0 + timedelta(seconds=i))
        self.met = ["cane", "gatto"]
        self.sid = wordstore.make_set(*self.pair, "Mixed", now=T0)["id"]
        for k in (self.met[0], "mela", "lupo"):
            wordstore.put_in_set(*self.pair, self.sid, k, now=T0)
        # a word added by hand and waiting: never in "Your words"
        wordstore.add_confirm(*self.pair, "zanzara", "mosquito", "Una zanzara mi punge.", now=T0)
        self.now = T0 + timedelta(hours=1)

    def animal_words(self):
        c = wordstore._open_pack(*self.pair)
        try:
            return wordstore._pack_info(c, *self.pair).topic_map(c)["noun.animal"]
        finally:
            c.close()

    def test_the_draws(self):
        plan = wordstore.cram_plan(*self.pair, "noun.animal", self.now)
        met = wordstore.cram(*self.pair, "noun.animal", True, seed="a", now=self.now)["units"]
        every = wordstore.cram(*self.pair, "noun.animal", False, seed="a", now=self.now)["units"]
        self.assertEqual(sorted(met), self.met)                              # only the words met at least once
        self.assertEqual(plan["met"], len(met))
        self.assertEqual(plan["all"], len(every))
        self.assertTrue(set(met) < set(every))
        self.assertLessEqual({wordstore._base(u) for u in every}, self.animal_words())
        # every word of the topic that can be asked, each once, in an order of its own
        for u in every:
            self.assertEqual(wordstore.cram_exercise(*self.pair, u, "noun.animal", self.now)["state"], "ok")
        self.assertEqual(len(every), len(set(every)))
        orders = {tuple(wordstore.cram(*self.pair, "noun.animal", False, seed=s, now=self.now)["units"])
                  for s in "abcdefgh"}
        self.assertGreater(len(orders), 1)
        self.assertEqual({tuple(sorted(o)) for o in orders}, {tuple(sorted(every))})
        # a set: its members; "Your words" leaves out what was never answered
        sm = wordstore.cram(*self.pair, "set:" + self.sid, True, seed="a", now=self.now)["units"]
        sa = wordstore.cram(*self.pair, "set:" + self.sid, False, seed="a", now=self.now)["units"]
        self.assertEqual(sm, [self.met[0]])
        self.assertEqual(sorted(wordstore._base(u) for u in sa), sorted([wordstore._base(self.met[0]), "mela", "lupo"])
                         if wordstore.cram_exercise(*self.pair, "lupo", "set:" + self.sid, self.now)["state"] == "ok"
                         else sorted([wordstore._base(self.met[0]), "mela"]))
        self.assertNotIn("zanzara", every + sa)                             # added and waiting: never in a cram
        empty = wordstore.make_set(*self.pair, "Empty", now=T0)["id"]
        self.assertEqual(wordstore.cram_plan(*self.pair, "set:" + empty, self.now), {"met": 0, "all": 0,
                                                                                     "name": "Empty"})

    def test_a_cram_changes_nothing(self):
        folder = wordstore.pair_dir(*self.pair)
        synctouch.drain()
        before = snapshot(folder)
        counts = wordstore.hub_counts(*self.pair, self.now)
        listed = wordstore.word_list(*self.pair, now=self.now)["counts"]
        rnd = random.Random(7)
        for topic in ("noun.animal", "set:" + self.sid):
            for met in (True, False):
                queue = list(wordstore.cram(*self.pair, topic, met, seed="x", now=self.now)["units"])
                wrong_once = set()
                turns = 0
                while queue and turns < 60:
                    turns += 1
                    u = queue.pop(0)
                    r = wordstore.cram_exercise(*self.pair, u, topic, self.now)
                    self.assertEqual(r["state"], "ok")
                    if u not in wrong_once:
                        wrong_once.add(u)
                        res = {"form": r["post"]["form"], "result": "wrong"}
                    else:
                        res = rnd.choice([{"form": r["post"]["form"], "result": "right"},
                                          {"form": r["post"]["form"], "result": "wrong", "override": True},
                                          {"form": r["post"]["form"], "result": "self", "rating": "good"}])
                    a = wordstore.cram_answer(*self.pair, u, res)
                    if a["again"]:
                        queue.append(u)                         # a wrong answer comes back before the end
                self.assertEqual(queue, [])
        self.assertEqual(snapshot(folder), before)
        self.assertEqual(wordstore.hub_counts(*self.pair, self.now), counts)
        self.assertEqual(wordstore.word_list(*self.pair, now=self.now)["counts"], listed)
        # Bad sentence: the one action that writes during a cram
        r = wordstore.cram_exercise(*self.pair, self.met[0], "noun.animal", self.now)
        wordstore.block(*self.pair, r["post"]["ref"], "", self.now)
        after, _touched = snapshot(folder)
        self.assertEqual(set(after) - set(before[0]), {"blocked.json"})
        self.assertEqual({k: v for k, v in after.items() if k != "blocked.json"}, before[0])

    def test_the_answer_says_again_for_a_wrong_one_only(self):
        u = self.met[0]
        r = wordstore.cram_exercise(*self.pair, u, "noun.animal", self.now)
        f = r["post"]["form"]
        self.assertTrue(wordstore.cram_answer(*self.pair, u, {"form": f, "result": "wrong"})["again"])
        self.assertTrue(wordstore.cram_answer(*self.pair, u, {"form": f, "result": "typo"})["again"])
        self.assertFalse(wordstore.cram_answer(*self.pair, u, {"form": f, "result": "right"})["again"])
        self.assertFalse(wordstore.cram_answer(*self.pair, u, {"form": f, "result": "wrong", "override": True})["again"])
        self.assertTrue(wordstore.cram_answer(*self.pair, u, {"form": f, "result": "self", "rating": "again"})["again"])
        self.assertEqual(wordstore.cram_answer(*self.pair, u, {"form": f, "result": "near"})["state"], "again")

    def test_the_last_choice_is_a_pair_setting(self):
        self.assertTrue(wordstore.settings(*self.pair)["cram_met"])          # the default: your words
        wordstore.set_settings(*self.pair, {"cram_met": False})
        self.assertFalse(wordstore.settings(*self.pair)["cram_met"])


if __name__ == "__main__":
    unittest.main()
