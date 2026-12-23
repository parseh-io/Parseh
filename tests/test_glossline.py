#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/glossline.py, the reader of a dictionary line (lane dict, a0.8.7).  The owner, 2026-12-23: "the thing that
cuts the dictionary line should be smarter".  The shapes lib/glosslexicon.py's short_items read wrong (core's head
2d3e5ece): "see live, in" -> in, "God, seen as ..." -> God, "name of the letter K, k" -> k, "To rely on, trust, or
expect." -> or expect."""
import os
import sqlite3
import sys
import tempfile
import shutil
import unittest
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import glossline  # noqa: E402
import lookup  # noqa: E402

# a small English dictionary: the check of rule 3
EN = [("in", "prep"), ("in", "adv"), ("live", "verb"), ("live", "adj"), ("rely on", "verb"), ("trust", "verb"),
      ("trust", "noun"), ("expect", "verb"), ("God", "name"), ("dog", "noun"), ("big", "adj"), ("large", "adj"),
      ("great", "adj"), ("grab", "verb"), ("grip", "verb"), ("water", "noun"), ("the", "article"), ("plate", "noun"),
      ("plate", "verb"), ("on", "prep"), ("with", "prep"), ("sibling", "noun"), ("be careful", "intj"), ("be", "verb")]


def read(line, pos=""):
    r = glossline.read(line, pos)
    return r["kind"], r["equivalents"]


class Lines(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="glossline-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        c = sqlite3.connect(os.path.join(self.tmp, "en.db"))
        c.executescript("CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT);"
                        "CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT);")
        c.executemany("INSERT INTO entry (headword, pos) VALUES (?, ?)", EN)
        c.execute("INSERT INTO form VALUES ('siblings', (SELECT id FROM entry WHERE headword = 'sibling'), 'plural')")
        c.commit()
        c.close()
        p = patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)

    def test_the_old_shapes(self):
        self.assertEqual(read("Used other than figuratively or idiomatically: see live, in.", "verb"), ("parts", []))
        self.assertEqual(read("God, seen as self-sufficient and self-existent.", "name"), ("explanation", []))
        self.assertEqual(glossline.read("God, seen as self-sufficient and self-existent.", "name")["head"], "God")
        self.assertEqual(read("name of the letter K, k", "noun"), ("name", []))
        self.assertEqual(read("To rely on, trust, or expect.", "verb"),
                         ("equivalents", ["to rely on", "to trust", "to expect"]))

    def test_what_a_line_is(self):
        self.assertEqual(read("plural of کتاب", "noun"), ("form", []))
        self.assertEqual(read("The twenty-first letter of the Persian alphabet.", "character"), ("name", []))
        self.assertEqual(read("Final interrogative particle forming a tag question.", "particle"), ("explanation", []))
        self.assertEqual(read("Used to express surprise", "intj"), ("explanation", []))
        self.assertEqual(read("a male given name", "name"), ("explanation", []))
        self.assertEqual(read("one who teaches", "noun"), ("explanation", []))
        self.assertEqual(read("See rompersi.", "verb"), ("form", []))
        self.assertEqual(read("only used in 嫦娥 (Cháng'é)", "character"), ("form", []))
        self.assertEqual(read("Causative suffix.", "suffix"), ("explanation", []))
        self.assertEqual(read("a male given name, Shakir, from Arabic", "name"), ("equivalents", ["Shakir"]))
        self.assertEqual(read("right; opposite of left", "adj"), ("equivalents", ["right"]))
        self.assertEqual(read("compound of firmando, the gerund of firmare, with lo", "verb"), ("form", []))
        self.assertEqual(read("A barangay of Siquijor, Siquijor, Philippines.", "name"), ("explanation", []))
        # a name keeps the name; "present at ..." is a remark
        self.assertEqual(read("Mary, mother of Jesus, present at the Crucifixion", "name"), ("equivalents", ["Mary"]))
        self.assertEqual(read("UNEP, United Nations Environment Programme", "name"),
                         ("equivalents", ["UNEP", "United Nations Environment Programme"]))
        self.assertEqual(read("the resin obtained of such a plant, balsam, balm", "noun"),
                         ("equivalents", ["balsam", "balm"]))
        self.assertEqual(read("To violate rules in order to gain, or attempt to gain, advantage from a situation.",
                              "verb"), ("explanation", []))
        self.assertEqual(read("Mary, mother of Jesus, Mary of Clopas", "name"), ("equivalents", ["Mary"]))
        self.assertEqual(read("To become untwisted or frayed, as the end of a rope, or the edge of canvas.", "verb"),
                         ("equivalents", ["to become untwisted", "to become frayed"]))
        self.assertEqual(read("high tide; high water; but not necessarily", "noun"),
                         ("equivalents", ["high tide", "high water"]))

    def test_its_grammar(self):
        self.assertEqual(read("big, large; great", "adj"), ("equivalents", ["big", "large", "great"]))
        self.assertEqual(read("hand (side; part, camp)", "noun"), ("equivalents", ["hand"]))
        self.assertEqual(read("dog, especially a small one", "noun"), ("equivalents", ["dog"]))
        self.assertEqual(read("to plot or scheme", "verb"), ("equivalents", ["to plot", "to scheme"]))
        self.assertEqual(read("throbbing or shooting pain", "noun"), ("equivalents", ["throbbing or shooting pain"]))
        self.assertEqual(read("to be allowed, permitted (to do something)", "verb"),
                         ("equivalents", ["to be allowed", "to be permitted"]))
        self.assertEqual(read("indicating possession: on, with", "prep"), ("equivalents", ["on", "with"]))
        self.assertEqual(read("鍍金, 滅金: plate", "verb"), ("equivalents", ["plate"]))
        self.assertEqual(read("a dog", "noun"), ("equivalents", ["dog"]))
        self.assertEqual(read("Water", "noun"), ("equivalents", ["water"]))

    def test_the_english_dictionary_refuses_a_contradiction_only(self):
        # "in" is a word of grammar for a verb's line; a word it does not know is no contradiction
        self.assertEqual(read("live, in", "verb"), ("equivalents", ["live"]))
        self.assertEqual(read("siblings, wished-for", "noun"), ("equivalents", ["siblings", "wished-for"]))
        self.assertEqual(read("to take care; to be careful", "verb"), ("equivalents", ["to take care", "to be careful"]))

    def test_without_the_english_dictionary_rules_one_and_two(self):
        with patch.object(lookup, "DICT_DIR", os.path.join(self.tmp, "none")):
            # rule 2 alone: a preposition after a verb's head is a fragment
            self.assertEqual(read("live, in", "verb"), ("equivalents", ["live"]))
            self.assertEqual(read("God, seen as self-sufficient and self-existent.", "name"), ("explanation", []))
            self.assertEqual(glossline.read("x", "noun")["why"], [])


class Synonyms(unittest.TestCase):
    """An own dictionary's definition: its synonyms, by each language's punctuation; a definition that explains
    gives none (lib/glosslexicon.py cut ، , ؛ ; and took every piece of two words, so a Chinese or Japanese
    sentence, written without spaces, was one "word")."""

    def test_each_language(self):
        S = glossline.synonyms
        self.assertEqual(S("خوب، نیکو؛ پسندیده", "fa"), ["خوب", "نیکو", "پسندیده"])
        self.assertEqual(S("مجازاً: تیزرو.", "fa"), ["تیزرو"])
        self.assertEqual(S("جيد، حسن", "ar"), ["جيد", "حسن"])
        self.assertEqual(S("美丽；漂亮、好看", "zh"), ["美丽", "漂亮", "好看"])
        self.assertEqual(S("液體不斷流出的樣子", "zh"), [])
        self.assertEqual(S("中國戰國時期哲學家。", "zh"), [])
        self.assertEqual(S("美しい、きれい", "ja"), ["美しい", "きれい"])
        self.assertEqual(S("なかば酒に酔っていること。", "ja"), [])
        self.assertEqual(S("सुंदर, मनोहर", "hi"), ["सुंदर", "मनोहर"])
        self.assertEqual(S("Hund, Köter", "de"), ["Hund", "Köter"])
        self.assertEqual(S("an Zahl oder Intensität zunehmen", "de"), [])
        self.assertEqual(S("bello o grazioso", "it"), ["bello", "grazioso"])
        self.assertEqual(S("vedi casa", "it"), [])
        self.assertEqual(S("仅按字面意思，并无比喻或俗语义；参见炒、魷魚。", "zh"), [])
        self.assertEqual(S("Action d’encocher.", "fr"), [])
        self.assertEqual(S("Apellido.", "es"), [])
        self.assertEqual(S("deutscher Nachname, Familienname", "de"), [])
        self.assertEqual(S("दे॰ 'मृग' ।", "hi"), [])
        self.assertEqual(S("गैल । मार्ग । रास्ता ।", "hi"), ["गैल", "मार्ग", "रास्ता"])
        self.assertEqual(S("姓氏", "zh"), [])


if __name__ == "__main__":
    unittest.main()
