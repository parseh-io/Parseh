#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The dictionary as the Words door needs it (a0.8.0): a sense's translated
examples and its topic labels kept by lib/getdict.py, on the line of
entry.sense they belong to; lookup.examples / topics / headwords reading
them, and a dictionary built before (no such tables) still answering.

    python3 -m unittest tests.test_dict_words

Records written here in kaikki's shape, through the same convert() a real
build runs; nothing is downloaded.
"""
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import getdict   # noqa: E402
import lookup    # noqa: E402

LONG = "x" * (getdict.EXAMPLE_MAX + 1)

RECORDS = [
    {"word": "cane", "pos": "noun", "forms": [{"form": "cani", "tags": ["plural"]}],
     "senses": [
         {"glosses": ["dog"], "topics": ["zoology", "mammals"],
          "examples": [
              {"text": "Il cane abbaia.", "english": "The dog barks."},
              {"text": "Un cane senza traduzione."},                      # no translation
              {"text": LONG, "english": "too long"},
              {"text": "Il cane dorme.", "translation": "The dog sleeps.", "ref": "a book, 1990"},
              {"text": "Il cane corre.", "english": "The dog runs."},
              {"text": "Il cane mangia.", "english": "The dog eats."}]},  # a fourth: over the cap
         # a sub-sense: its parent's gloss again, then its own -- one new line
         {"glosses": ["dog", "freezing cold (in a phrase)"], "topics": ["weather"],
          "examples": [{"text": "Oggi fa un freddo cane!",
                        "english": "Today is freezing cold!"}]},
         {"glosses": ["hammer (of a gun)"], "topics": ["firearms", "firearms"]}]},
    {"word": "cani", "pos": "noun",
     "senses": [{"form_of": [{"word": "cane"}], "tags": ["form-of", "plural"],
                 "glosses": ["plural of cane"]}]},
]


def build(path, records=RECORDS, code="it"):
    src = path + ".jsonl"
    with open(src, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(dict(r, lang_code=code), ensure_ascii=False) + "\n")
    getdict.convert(src, code, path, say=lambda *a: None)


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="parseh-dict-words-")
        self.patch = patch.object(lookup, "DICT_DIR", self.tmp.name)
        self.patch.start()
        self.db = lookup.path_for("it")

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def cane(self):
        hw = [h for h in lookup.headwords("it", "cane") if h["headword"] == "cane"]
        self.assertEqual(len(hw), 1)
        return hw[0]


class Kept(Case):
    def setUp(self):
        super().setUp()
        build(self.db)

    def test_senses_are_the_lines_the_examples_point_at(self):
        h = self.cane()
        self.assertEqual(h["senses"], ["dog", "freezing cold (in a phrase)", "hammer (of a gun)"])
        self.assertEqual(h["pos"], "noun")
        self.assertEqual(h["note"], "")

    def test_only_translated_short_examples_three_a_sense(self):
        got = [(e["sense"], e["text"], e["trans"], e["ref"])
               for e in lookup.examples("it", self.cane()["entry"])]
        self.assertEqual(got, [
            (0, "Il cane abbaia.", "The dog barks.", ""),
            (0, "Il cane dorme.", "The dog sleeps.", "a book, 1990"),
            (0, "Il cane corre.", "The dog runs.", ""),
            (1, "Oggi fa un freddo cane!", "Today is freezing cold!", "")])

    def test_topics_on_their_lines_once(self):
        got = [(t["sense"], t["topic"]) for t in lookup.topics("it", self.cane()["entry"])]
        self.assertEqual(got, [(0, "zoology"), (0, "mammals"), (1, "weather"), (2, "firearms")])

    def test_a_form_finds_its_headword(self):
        heads = lookup.headwords("it", "cani")
        self.assertIn("cane", [h["headword"] for h in heads])
        self.assertEqual([h for h in heads if h["headword"] == "cane"][0]["note"], "plural")
        self.assertEqual(lookup.headwords("it", "gatto"), [])

    def test_the_count_is_in_meta(self):
        self.assertEqual(lookup.about("it").get("examples"), "4")


class Capped(Case):
    def test_a_sense_cut_by_the_cap_takes_its_examples_with_it(self):
        senses = [{"glosses": ["meaning %d" % i],
                   "examples": [{"text": "Frase %d." % i, "english": "Sentence %d." % i}]}
                  for i in range(15)]
        build(self.db, [{"word": "molto", "pos": "adv", "senses": senses}])
        h = lookup.headwords("it", "molto")[0]
        self.assertEqual(len(h["senses"]), 12)
        got = lookup.examples("it", h["entry"])
        self.assertEqual(len(got), 12)
        for e in got:
            self.assertEqual(h["senses"][e["sense"]].split()[-1], e["text"].split()[-1].rstrip("."))


class Older(Case):
    """A dictionary built before a0.8.0: no example or topic table."""

    def test_it_answers_empty(self):
        build(self.db)
        c = sqlite3.connect(self.db)
        c.execute("DROP TABLE example")
        c.execute("DROP TABLE topic")
        c.commit()
        c.close()
        eid = self.cane()["entry"]
        self.assertEqual(lookup.examples("it", eid), [])
        self.assertEqual(lookup.topics("it", eid), [])
        self.assertTrue(lookup.look_up("it", "cane"), "and it still looks words up")

    def test_no_dictionary_at_all(self):
        self.assertEqual(lookup.examples("it", 1), [])
        self.assertEqual(lookup.topics("it", 1), [])
        self.assertEqual(lookup.headwords("it", "cane"), [])


if __name__ == "__main__":
    unittest.main()
