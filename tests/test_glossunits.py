# SPDX-License-Identifier: GPL-3.0-or-later
"""Units before words, and the endings named (a0.8.7, workstream D: lib/glossunits.py, lib/glossendings.py).

    python3 -m unittest tests.test_glossunits

Each on a small dictionary made for the test (tests/test_wordpack.py make_dict) and no analyzer: the dictionary level
of the brief's section 4, which must work alone.  The analyzer's level is driven on the shelf (the hand-over); one
test holds the Turkish parse chosen by UDPipe's reading, on records made by hand.
"""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import analyzer                                     # noqa: E402
import glossendings                                 # noqa: E402
import glossunits                                   # noqa: E402
import lookup                                       # noqa: E402
from test_wordpack import make_dict                 # noqa: E402

FA = [(1, "فکر", "noun", "thought", []),
      (2, "کردن", "verb", "to do", ["میکنم", "نمیکنم", "کرد"]),
      (3, "فکر کردن", "verb", "to think", ["فکر میکنم", "فکر کرد"]),
      (4, "کتاب", "noun", "book", []),
      (5, "را", "particle", "(object)", []),
      (6, "من", "pron", "I", [])]
IT = [(1, "avere", "verb", "to have", ["ho", "hai"]),
      (2, "bisogno", "noun", "need", []),
      (3, "avere bisogno", "verb", "to need", []),
      (4, "molto", "adv", "very", []),
      (5, "andarsene", "verb", "to go away", ["me ne vàdo"])]
TR = [(1, "akıl", "noun", "mind", ["aklına", "aklıma"]),
      (2, "gelmek", "verb", "to come", ["geldi"]),
      (3, "aklına gelmek", "verb", "to occur to", []),
      (4, "ev", "noun", "house", []),
      (5, "çıkmak", "verb", "to go out", ["çıktık"]),
      (6, "eve çıkmak", "verb", "to move in", []),
      (7, "pırıl", "adj", "shining", [])]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="glossunits-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for p in (mock.patch.object(lookup, "DICT_DIR", self.tmp),
                  mock.patch.object(glossunits, "pack_compounds", lambda code: set())):    # no pack
            p.start()
            self.addCleanup(p.stop)
        for cache in (glossunits._ENTRIES, glossunits._LOOKED, glossunits._STRESSED, glossunits._LEMMA_INDEX,
                      glossunits._PACKS):
            cache.clear()
        lookup._CONNS.__dict__.clear()
        make_dict(lookup.path_for("fa"), FA)
        make_dict(lookup.path_for("it"), IT)
        make_dict(lookup.path_for("tr"), TR)

    def read(self, code, text):
        got = glossunits.read(code, text, analysis=False)
        self.assertEqual(got["level"], "dictionary")
        return got

    def lexical(self, got):
        return [(u["head"], u["words"], u["sure"], u["apart"]) for u in got["units"] if u["layer"] == "lexical"]


class Units(Base):
    def test_a_form_of_the_compound_as_written_is_one_unit_and_sure(self):
        got = self.read("fa", "من فکر می‌کنم.")
        self.assertEqual(self.lexical(got), [("فکر کردن", ["فکر", "می‌کنم"], True, False)])
        words = got["words"]
        self.assertEqual([w["unit"] for w in words], [None, 0, 0])

    def test_the_pieces_over_the_lemmas_make_a_unit_that_says_it_is_not_sure(self):
        got = self.read("fa", "من فکر نمی‌کنم.")
        self.assertEqual(self.lexical(got), [("فکر کردن", ["فکر", "نمی‌کنم"], False, False)])
        self.assertEqual(got["units"][0]["check"], "none")

    def test_never_across_a_stop(self):
        got = self.read("fa", "فکر. می‌کنم")
        self.assertEqual(self.lexical(got), [])

    def test_a_verb_entry_with_a_word_between_its_pieces(self):
        got = self.read("it", "Ho molto bisogno di te.")
        self.assertEqual(self.lexical(got), [("avere bisogno", ["Ho", "bisogno"], False, True)])

    def test_a_form_written_with_its_stress(self):
        got = self.read("it", "Me ne vado.")
        self.assertEqual(self.lexical(got), [("andarsene", ["Me", "ne", "vado"], True, False)])

    def test_an_inflected_piece_matches_its_own_case_only(self):
        self.assertEqual(self.lexical(self.read("tr", "Aklıma geldi.")),
                         [("aklına gelmek", ["Aklıma", "geldi"], False, False)])
        self.assertEqual(self.lexical(self.read("tr", "Evlerimizden çıktık.")), [])

    def test_a_word_said_twice(self):
        self.assertEqual(self.lexical(self.read("tr", "pırıl pırıl")), [("pırıl pırıl", ["pırıl", "pırıl"], True,
                                                                         False)])

    def test_an_ending_written_apart(self):
        got = self.read("fa", "کتاب ها را")
        word = [(u["kind"], u["words"]) for u in got["units"] if u["layer"] == "word"]
        self.assertEqual(word, [("ending written apart", ["کتاب", "ها"])])

    def test_the_grammar_words_from_the_language_files(self):
        got = self.read("fa", "کتاب را")
        ra = got["words"][1]
        self.assertTrue(ra["never_gloss"])
        self.assertEqual(ra["grammar"], "PART")
        self.assertEqual(ra["endings"], {})


class Endings(Base):
    def test_turkish_with_no_analyzer_by_the_dictionary_and_the_shapes(self):
        got = self.read("tr", "evlerimizden")
        e = got["words"][0]["endings"]
        self.assertEqual(e["segmentation"], "ev-ler-imiz-den")
        self.assertEqual([p["name"] for p in e["pieces"]], ["plural", "our", "from"])
        self.assertEqual(e["names_in"], "en")

    def test_the_names_in_the_learners_language(self):
        got = glossunits.read("tr", "evlerimizden", analysis=False, gloss="it")
        e = got["words"][0]["endings"]
        self.assertEqual([p["name"] for p in e["pieces"]], ["plurale", "nostro", "da"])
        self.assertEqual(e["names_in"], "it")

    def test_persian_endings_peeled_off_the_headword(self):
        got = self.read("fa", "کتاب‌هایش")
        e = got["words"][0]["endings"]
        self.assertEqual(e["base"], "کتاب")
        self.assertEqual([(p["text"], p["key"]) for p in e["pieces"]], [("-hā", "plural"), ("-aš", "his")])

    def test_a_persian_verbs_form_from_the_dictionarys_note(self):
        c = lookup._conn("fa")
        c.close()
        lookup._CONNS.__dict__.clear()
        import sqlite3
        db = sqlite3.connect(lookup.path_for("fa"))
        db.execute("UPDATE form SET note = 'first-person indicative present singular' WHERE form = 'میکنم'")
        db.commit()
        db.close()
        glossunits._LOOKED.clear()
        got = self.read("fa", "می‌کنم")
        self.assertEqual(got["words"][0]["endings"]["form"], "I, present")


class TurkishParseChosenByUDPipe(unittest.TestCase):
    def test_the_parse_agreeing_with_the_sentence_is_taken(self):
        def cand(rank, root, parse, pos):
            from analyzer_starlang import candidate
            return candidate(rank, root, parse, pos)
        cands = [cand(0, "dü", "dü+NOUN+A3SG+P2SG+NOM", "NOUN"), cand(1, "dün", "dün+NOUN+A3SG+PNON+NOM", "NOUN")]
        ud = analyzer.Word(id="s0.w1", token="t0", source="udpipe", lemma="dün", upos="NOUN",
                           feats={"Case": "Nom", "Number": "Sing"})
        best, how = glossendings._tr_choose(cands, ud)
        self.assertEqual((best.root, how), ("dün", "udpipe"))
        self.assertEqual(glossendings._tr_segment("arkadaşlarımla", "arkadaş",
                                                  ["NOUN", "A3PL", "P1SG", "INS"]),
                         [("arkadaş", "ROOT"), ("lar", "A3PL"), ("ım", "P1SG"), ("la", "INS")])


if __name__ == "__main__":
    unittest.main()
