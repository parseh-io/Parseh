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
