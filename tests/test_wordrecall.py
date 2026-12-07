#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""RECALL, A WAY OF PRACTISING CHOSEN PER PAIR (a0.8.1, lane D, workstream 7), on the owner's case: English glossed
in Italian (tests/words_sentence_harness.py's pair: run and table with sentences a person translated, window with
only a sentence nobody translated, chair with none).

  * the default way is untouched: a pair never set is "door", and its draws are the door's;
  * recall goes from the translation to the language practised, whatever the pair's direction: a word met for the
    first time in the typed cloze (the translation its cue), then the recall card (form 9), self-graded;
  * only sentences a person translated: a word with none is not asked, not brought in as new, and counted per level;
  * the machine says only whether the word, in any of its forms, is in what was typed (wordgen.found_in);
  * switching loses no schedule; another pair keeps its own way.

    python3 -m unittest tests.test_wordrecall"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import test_wordstore as TW                                     # noqa: E402
import words_sentence_harness as H                              # noqa: E402
import wordgen                                                  # noqa: E402
import wordstore                                                # noqa: E402

LEARNING = {"state": {"state": "learning", "step": 0, "due": None}, "history": [{"rating": "good", "form": 2}]}
MATURE = {"state": {"state": "review", "interval": 40, "ease": 2.5, "due": None, "reps": 6},
          "history": [{"rating": "good", "form": 4}]}


class Base(TW.Base):
    pair = ("en", "it")
    builder = staticmethod(H.english_italian)

    def make(self, unit, sched=None, seed="s", **cfg):
        c = wordstore._open_pack(*self.pair)
        try:
            return wordgen.make(c, unit, sched, dict({"lang": "en", "gloss": "it"}, **cfg), set(), seed)
        finally:
            c.close()


class Card(Base):
    def test_the_default_way_is_the_doors(self):
        self.assertEqual(wordstore.settings("en", "it")["practice"], "door")
        # the door's way asks window from its sentence nobody translated, and the word alone for chair
        self.assertIsNotNone(self.make("window"))
        self.assertIsNotNone(self.make("chair"))
        for i in range(20):
            self.assertNotEqual(self.make("run", MATURE, "d%d" % i)["form"], 9)

    def test_a_new_word_first_in_the_typed_cloze_then_the_recall_card(self):
        for direction in ("production", "comprehension"):
            ex = self.make("run", None, practice="recall", direction=direction)
            self.assertEqual((ex["form"], ex["direction"]), (2, "production"), direction)
            self.assertTrue(ex["translation"]["text"] in ("Lei corre a scuola ogni mattina.", "Corro nel parco la domenica."))
            # the bank where typing is off
            self.assertEqual(self.make("run", None, practice="recall", typed=False)["form"], 1)
        for sched in (LEARNING, MATURE):
            for i in range(10):
                ex = self.make("run", sched, "r%d" % i, practice="recall", direction="comprehension")
                self.assertEqual(ex["form"], 9)
                self.assertEqual(ex["graded"], "self")
                self.assertEqual(ex["direction"], "production")
                # the translation is the prompt (the card's word marked in it), the sentence is the answer
                self.assertTrue("scuola ogni mattina" in ex["markdown"] or "nel parco la domenica" in ex["markdown"])
                self.assertIn("Say it in English: write the sentence, or think it, then show the answer.", ex["markdown"])
                self.assertIn(ex["sentence_view"]["text"], ("She runs to school every morning.", "I run in the park on Sundays."))
                self.assertEqual(ex["answer"], ex["sentence_view"]["text"])
                self.assertTrue({"run", "runs", "ran"} <= set(ex["recall"]["forms"]), ex["recall"])
        self.assertEqual(wordgen.label_of({"form": 9, "markdown": ""}), "Recall the sentence")

    def test_only_sentences_a_person_translated(self):
        self.assertIsNone(self.make("window", None, practice="recall"), "only a sentence nobody translated")
        self.assertIsNone(self.make("window", MATURE, practice="recall"))
        self.assertIsNone(self.make("chair", None, practice="recall"), "no sentence: not taught another way")

    def test_the_word_in_what_was_typed(self):
        forms = ["run", "runs", "ran"]
        self.assertEqual(wordgen.found_in("Yesterday she RAN home!", forms, "en"), "ran")
        self.assertEqual(wordgen.found_in("She runs to school.", forms, "en"), "runs")
        self.assertIsNone(wordgen.found_in("She is running to school.", forms, "en"), "running is not one of its forms")
        self.assertIsNone(wordgen.found_in("She jogs to school.", forms, "en"))
        self.assertIsNone(wordgen.found_in("", forms, "en"))


class Store(Base):
    def units(self):
        got, skip = [], set()
        for _ in range(10):
            r = wordstore.next("en", "it", {}, TW.T0, skip=skip)
            if r["state"] != "ok":
                break
            got.append((r["unit"], r["exercise"]["form"]))
            skip.add(r["unit"])
        return got

    def test_recall_brings_in_only_words_it_can_ask(self):
        door = {u for u, _f in self.units()}
        self.assertTrue({"window", "chair"} & door, door)
        wordstore.set_settings("en", "it", {"practice": "recall"})
        got = self.units()
        self.assertEqual({u for u, _f in got}, {"run", "table", "water"})
        self.assertEqual({f for _u, f in got}, {2}, "each met first in the typed cloze")

    def test_how_much_of_each_level_recall_reaches(self):
        self.assertEqual(wordstore.recall_reach("en", "it"), [{"level": 1, "words": 5, "without": 2}])

    def test_switching_loses_no_schedule_and_another_pair_keeps_its_way(self):
        r = wordstore.next("en", "it", {}, TW.T0)
        wordstore.answer("en", "it", r["unit"], {"form": r["exercise"]["form"], "result": "right"}, TW.T0)
        d = os.path.join(wordstore.pair_dir("en", "it"), "schedule")

        def files():
            out = {}
            for n in sorted(os.listdir(d)):
                with open(os.path.join(d, n), encoding="utf-8") as f:
                    out[n] = json.load(f)
            return out
        before = files()
        self.assertTrue(before)
        wordstore.set_settings("en", "it", {"practice": "recall"})
        self.assertEqual(files(), before)
        self.assertEqual(wordstore.settings("it", "en")["practice"], "door", "another pair keeps its own way")
        # the word already met is a recall card when it comes back; graded by the person, scheduled by the grade
        wordstore._SCHED.clear()
        sched = next(iter(before.values()))
        ex = self.make(sched["key"], sched, practice="recall")
        self.assertEqual(ex["form"], 9)
        out = wordstore.answer("en", "it", sched["key"], {"form": 9, "result": "self", "rating": "good"}, TW.T0)
        self.assertEqual(out["rating"], "good")
        self.assertEqual(out["schedule"]["history"][-1]["form"], 9)
        wordstore.set_settings("en", "it", {"practice": "door"})
        self.assertEqual(files()[next(iter(before))]["history"][-1]["form"], 9, "and back: nothing lost either way")
        with open(os.path.join(wordstore.pair_dir("en", "it"), "pair.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["settings"]["practice"], "door")


if __name__ == "__main__":
    unittest.main()
