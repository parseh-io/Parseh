# SPDX-License-Identifier: GPL-3.0-or-later
"""An idiom's head is met in the text as the units' joiner meets every entry of several words, in every language that
has idioms written (fa, tr, hi): through the look-up's forms and lemmas, and, in a phrase whose pieces stand as written
(a preposition's, an adverb's), with what the language's recipe lets a written piece carry -- its pronoun clitics, and
in Persian its written ezafe (به اندازهٔ, به اندازه‌ی: به اندازه).  Measured on 2,000 fresh collection sentences per
language: Persian's idioms were missed where the ezafe was written; the indefinite ی stays out (به نظری is no به نظر)."""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import glossunits                                   # noqa: E402
import lookup                                       # noqa: E402
import written                                      # noqa: E402
from test_wordpack import make_dict                 # noqa: E402

FA = [(1, "به", "prep", "to", []), (2, "اندازه", "noun", "size", ["اندازهٔ"]), (3, "نظر", "noun", "view", []),
      (4, "هزار", "num", "thousand", []), (5, "کلمه", "noun", "word", []), (6, "کافی", "adj", "enough", []),
      (7, "دنبال", "noun", "following", []), (8, "رسید", "verb", "arrived", [])]
TR = [(1, "kilogram", "noun", "kilogram", ["kilogramı"]), (2, "vermek", "verb", "to give", ["verdim", "verdi"]),
      (3, "iki", "num", "two", [])]
HI = [(1, "नज़र", "noun", "sight", []), (2, "आना", "verb", "to come", ["आता", "आती", "आया"]),
      (3, "वह", "pron", "he", []), (4, "थका", "adj", "tired", []), (5, "है", "verb", "is", [])]
ROWS = {"fa": [("به اندازه", "prep", "as much as ; the size of"), ("به نظر", "prep", "in the view of"),
               ("به دنبال", "prep", "after ; in search of")],
        "tr": [("kilogram vermek", "verb", "to lose weight")],
        "hi": [("नज़र आना", "verb", "to appear ; to seem")]}


class Idioms(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="written-idioms-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        wdir = os.path.join(self.tmp, "written")
        os.makedirs(wdir)
        for code, rows in ROWS.items():
            with open(os.path.join(wdir, "%s-en.written.tsv" % code), "w", encoding="utf-8") as f:
                f.write("\t".join(written.COLUMNS) + "\n")
                for head, pos, meanings in rows:
                    f.write("\t".join((head, pos, meanings, "", "idiom", "", "idiom")) + "\n")
        for p in (mock.patch.object(lookup, "DICT_DIR", self.tmp), mock.patch.object(written, "DIR", wdir),
                  mock.patch.object(written, "WRITTEN_ENTRIES", True),
                  mock.patch.object(glossunits, "pack_compounds", lambda code: set())):
            p.start()
            self.addCleanup(p.stop)
        for cache in (glossunits._ENTRIES, glossunits._LOOKED, glossunits._STRESSED, glossunits._LEMMA_INDEX,
                      glossunits._PACKS, getattr(glossunits, "_READS", {}), glossunits._COMPOUND_OF,
                      getattr(written, "_TABLES", {})):
            cache.clear()
        lookup._CONNS.__dict__.clear()
        for code, rows in (("fa", FA), ("tr", TR), ("hi", HI)):
            make_dict(lookup.path_for(code), rows)

    def heads(self, code, text):
        got = glossunits.read(code, text, analysis=False)
        return [u["head"] for u in got["units"] if u.get("source") == "written"]

    def test_fa_the_written_ezafe(self):
        self.assertEqual(self.heads("fa", "به اندازهٔ هزار کلمه"), ["به اندازه"])
        self.assertEqual(self.heads("fa", "به اندازه‌ی کافی"), ["به اندازه"])
        self.assertEqual(self.heads("fa", "به اندازهِ هزار کلمه"), ["به اندازه"])

    def test_fa_the_pronoun_clitic_as_before(self):
        self.assertEqual(self.heads("fa", "به نظرم"), ["به نظر"])
        self.assertEqual(self.heads("fa", "به دنبالش رسید"), ["به دنبال"])

    def test_fa_the_indefinite_stays_out(self):
        self.assertEqual(self.heads("fa", "به نظری رسید"), [])

    def test_tr_through_the_verb_forms(self):
        self.assertEqual(self.heads("tr", "iki kilogram verdim"), ["kilogram vermek"])

    def test_hi_through_the_verb_forms(self):
        self.assertEqual(self.heads("hi", "वह थका नज़र आता है"), ["नज़र आना"])


if __name__ == "__main__":
    unittest.main()
