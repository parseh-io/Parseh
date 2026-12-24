# SPDX-License-Identifier: GPL-3.0-or-later
"""look_up(..., whole=True): a sentence read whole (a0.8.7, lane units for lane sound's sentence reading).

    python3 -m unittest tests.test_lookup_whole

A chunk's look-up lists a word once and stops at CHUNK_WORDS words, as the panel shows them; a caller reading a
sentence (wordgen.sentence_reading, lib/glossunits.py) needs every word in order, a word written twice twice."""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import lookup                                       # noqa: E402
from test_wordpack import make_dict                 # noqa: E402

HI = [(1, "यह", "pron", "this", []), (2, "पीतल", "noun", "brass", []), (3, "की", "postp", "of", []),
      (4, "है", "verb", "is", []), (5, "मेरी", "pron", "my", [])]
TR = [(1, "ev", "noun", "house", [])]


class Whole(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="lookup-whole-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        p = mock.patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)
        lookup._CONNS.__dict__.clear()
        make_dict(lookup.path_for("hi"), HI)
        make_dict(lookup.path_for("tr"), TR)

    def test_a_word_written_twice_is_read_twice(self):
        s = "यह पीतल की है। यह मेरी है।"
        chunk = [w["word"].rstrip("।") for w in lookup.look_up("hi", s)["words"]]
        whole = [w["word"].rstrip("।") for w in lookup.look_up("hi", s, whole=True)["words"]]
        self.assertEqual(chunk, ["यह", "पीतल", "की", "है", "मेरी"])         # the panel's, unchanged
        self.assertEqual(whole, ["यह", "पीतल", "की", "है", "यह", "मेरी", "है"])
        self.assertTrue(all(w["hits"] for w in lookup.look_up("hi", s, whole=True)["words"]))

    def test_a_long_sentence_is_not_cut(self):
        s = " ".join("ev%d" % k for k in range(40))
        self.assertEqual(len(lookup.look_up("tr", s)["words"]), lookup.CHUNK_WORDS)
        self.assertEqual(len(lookup.look_up("tr", s, whole=True)["words"]), 40)


AR = [(1, "استطار", "verb", "to agitate", ["اسْتَطَارَ"]), (2, "ميتة", "noun", "manner of death", []),
      (3, "حسب", "noun", "sufficiency", ["حَسْب"]), (4, "حسبه", "noun", "his sufficiency", []),
      (5, "ألف", "noun", "thousand", ["آلاف"]), (6, "أب", "noun", "father", ["الآباء"])]
FA = [(1, "کتاب", "noun", "book", [])]
HI2 = [(1, "फ़ैशन", "noun", "fashion", []), (2, "पीतल", "noun", "brass", [])]
TR2 = [(1, "dikkat", "noun", "attention", []), (2, "kâğıt", "noun", "paper", ["kağıt"])]


class TextMarks(unittest.TestCase):
    """headwords(): a text word carrying marks its dictionary's headwords do not (Arabic harakat and tatweel, Persian
    the same, the Devanagari nukta either way, a Turkish circumflex) reaches the entry, AFTER its exact spelling
    finds nothing and never before (lib/lang/<code>.lookup.json "text_marks")."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="lookup-marks-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        p = mock.patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)
        lookup._CONNS.__dict__.clear()
        lookup._NUQTA.clear()
        lookup._TEXT_MARKED.clear()
        for code, rows in (("ar", AR), ("fa", FA), ("hi", HI2), ("tr", TR2)):
            make_dict(lookup.path_for(code), rows)

    def heads(self, code, w):
        return [h["headword"] for h in lookup.headwords(code, w)]

    def test_an_arabic_vowelled_text_word(self):
        self.assertEqual(self.heads("ar", "اسْتَطَارَ"), ["استطار"])   # a listed form, as it is
        self.assertEqual(self.heads("ar", "اسْتَطارَ"), ["استطار"])     # partly vowelled: listed nowhere
        self.assertEqual(self.heads("ar", "مِيتة"), ["ميتة"])
        self.assertEqual(self.heads("ar", "حَسْبُه"), ["حسبه"])
        self.assertEqual(self.heads("ar", "حَسَـــب"), ["حسب"])        # tatweel

    def test_the_hamza_seat_after_the_marks(self):
        self.assertEqual(self.heads("ar", "اَلاف"), ["ألف"])           # a fatha on a bare alef: the madda آلاف
        self.assertEqual(self.heads("ar", "الاباء"), ["أب"])          # the article, then the seat: الآباء

    def test_the_exact_spelling_first(self):
        self.assertEqual(self.heads("ar", "حَسْب"), ["حسب"])           # a listed vowelled form, found as it is
        self.assertEqual(self.heads("tr", "kağıt"), ["kâğıt"])

    def test_persian_hindi_turkish(self):
        self.assertEqual(self.heads("fa", "کِتاب"), ["کتاب"])
        self.assertEqual(self.heads("hi", "फैशन"), ["फ़ैशन"])          # the nukta the dictionary writes
        self.assertEqual(self.heads("hi", "पी़तल"), ["पीतल"])          # one it does not
        self.assertEqual(self.heads("tr", "dikkât"), ["dikkat"])
