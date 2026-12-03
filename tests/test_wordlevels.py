# SPDX-License-Identifier: GPL-3.0-or-later
"""A CEFR list imported for a language, and the names it gives the Words door's levels (lib/wordlevels.py, a0.8.0
lane I): the formats read, the lines refused and why, the words matched to a pair's pack, the band named by the
level most of its listed words carry, a thin band left plain, nothing moved, and the pair's page saying it."""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
sys.path.insert(0, HERE)
import corpus                                                  # noqa: E402
import wordlevels                                              # noqa: E402
import wordpack                                                # noqa: E402
import words_fixture as F                                      # noqa: E402


class Parse(unittest.TestCase):
    def test_tsv_csv_semicolon_and_spaces_in_either_order(self):
        for text in ("casa\tA1\ncane\tA2\n", "word,level\ncasa,A1\ncane,A2\n", "A1;casa\nA2;cane\n",
                     "casa A1\ncane A2\n", '"casa","a1"\n"cane","A2.1"\n', "﻿lemma\tCEFR\ncasa\tA1\ncane\tA2+\n"):
            got = wordlevels.parse(text)
            self.assertEqual(got["entries"], {"casa": "A1", "cane": "A2"}, text)
            self.assertEqual(got["refused"], [], text)
            self.assertEqual(got["read"], 2, text)

    def test_other_columns_are_let_be_and_a_phrase_keeps_its_words(self):
        got = wordlevels.parse("word\tpos\tlevel\nandare\tverb\tA1\nmettere su\tverb\tB2\n")
        self.assertEqual(got["entries"], {"andare": "A1", "mettere su": "B2"})
        self.assertEqual(wordlevels.parse("give up B1\n")["entries"], {"give up": "B1"})

    def test_refused_lines_are_said_with_their_number_and_why(self):
        got = wordlevels.parse("casa\tA1\ncane\nzz\tA1\tB2\n\n# a comment\ngatto\tD4\nA2\n")
        self.assertEqual(got["entries"], {"casa": "A1"})
        self.assertEqual([(r["line"], r["why"]) for r in got["refused"]],
                         [(2, "no level A1 to C2"), (3, "two levels (A1, B2)"), (6, "no level A1 to C2"), (7, "no word")])
        self.assertEqual(got["refused_count"], 4)
        self.assertEqual(got["read"], 5)          # the blank line and the comment are not lines of the list

    def test_a_word_at_two_levels_keeps_the_lower(self):
        self.assertEqual(wordlevels.parse("banca\tB1\nbanca\tA2\nbanca\tC1\n")["entries"], {"banca": "A2"})

    def test_a_header_only_where_the_first_line_has_no_level(self):
        got = wordlevels.parse("casa\tA1\nword\tlevel\n")
        self.assertEqual(got["entries"], {"casa": "A1"})
        self.assertEqual(got["refused_count"], 1)


def pack_words(n_per_band):
    """A pack of Italian words: band b holds n_per_band[b] words, each named w<b>_<i>, with one form each."""
    out, rank = [], 0
    edges = (0,) + wordpack.BAND_EDGES
    for b, n in enumerate(n_per_band):
        for i in range(n):
            rank = edges[b] + i + 1
            out.append(F.W("w%d_%d" % (b + 1, i), rank, forms=("w%d_%d" % (b + 1, i), "w%d_%ds" % (b + 1, i))))
    return out


class Bands(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="wordlevels-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for mod in (wordpack, corpus):
            old = mod.CORPUS_DIR
            mod.CORPUS_DIR = os.path.join(self.tmp, "corpus")
            self.addCleanup(setattr, mod, "CORPUS_DIR", old)
        wordlevels._CACHE.clear()
        F.make(wordpack.path_for("it", "en"), "it", "en", pack_words([30, 30, 10])).close()

    def test_import_keeps_the_list_per_language_and_counts_what_the_pack_holds(self):
        text = "parola\tlivello\n" + "".join("W1_%d\tA1\n" % i for i in range(25)) + "fantasma\tB2\nw2_3s\tA2\nrotto\n"
        got = wordlevels.import_list("it", text, "lista.tsv", "en")
        self.assertEqual((got["read"], got["kept"], got["matched"], got["refused_count"]), (28, 27, 26, 1))
        self.assertEqual(got["refused"][0]["line"], 29)
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "corpus", "it.cefr.txt")))
        a = wordlevels.about("it")
        self.assertEqual((a["have"], a["name"], a["words"]), (True, "lista.tsv", 27))
        # one list per LANGUAGE: Italian glossed in Persian reads the same one
        self.assertEqual(wordlevels.path_for("it"), os.path.join(self.tmp, "corpus", "it.cefr.txt"))

    def test_a_band_is_named_by_the_level_most_of_its_listed_words_carry(self):
        lines = ["w1_%d\tA1" % i for i in range(18)] + ["w1_%d\tA2" % i for i in range(18, 24)]
        lines += ["w2_%d\tB1" % i for i in range(10)] + ["w2_%d\tA2" % i for i in range(10, 20)]   # a tie: the lower
        lines += ["w3_%d\tC1" % i for i in range(10)]                                              # too few: plain
        wordlevels.import_list("it", "\n".join(lines), "x.txt", "en")
        bn = wordlevels.band_names("it", "en")
        self.assertEqual({lv: b["cefr"] for lv, b in bn["bands"].items()}, {1: "A1", 2: "A2", 3: None})
        self.assertEqual({lv: b["listed"] for lv, b in bn["bands"].items()}, {1: 24, 2: 20, 3: 10})
        self.assertEqual(bn["matched"], 54)
        # NOTHING MOVES: the pack is the file it was
        c = wordpack.open("it", "en")
        self.assertEqual(c.execute("SELECT level FROM word WHERE key='w3_0'").fetchone()[0], 3)
        c.close()

    def test_matched_by_form_and_folded_case(self):
        wordlevels.import_list("it", "\n".join("W1_%dS\tB2" % i for i in range(20)), "x", "en")
        self.assertEqual(wordlevels.band_names("it", "en")["bands"][1]["cefr"], "B2")

    def test_a_new_list_is_read_anew_and_removing_it_takes_the_names_away(self):
        wordlevels.import_list("it", "\n".join("w1_%d\tA1" % i for i in range(20)), "one", "en")
        self.assertEqual(wordlevels.band_names("it", "en")["bands"][1]["cefr"], "A1")
        wordlevels.import_list("it", "\n".join("w1_%d\tB1" % i for i in range(20)), "two", "en")
        self.assertEqual(wordlevels.band_names("it", "en")["bands"][1]["cefr"], "B1")
        self.assertTrue(wordlevels.remove("it"))
        self.assertEqual(wordlevels.band_names("it", "en"), {"have": False, "matched": 0, "bands": {}})
        self.assertFalse(wordlevels.remove("it"))

    def test_a_file_that_is_no_list_is_refused_and_nothing_is_kept(self):
        with self.assertRaises(wordlevels.ListError):
            wordlevels.import_list("it", "just\nsome\nwords\n", "notes.txt", "en")
        with self.assertRaises(wordlevels.ListError):
            wordlevels.import_list("it", "x\tA1\n" * (wordlevels.MAX_BYTES // 4), "big.txt", "en")
        self.assertFalse(wordlevels.about("it")["have"])

    def test_the_pairs_page_says_the_names(self):
        import wordspage
        src = wordspage.level_sources("it", "en", True)
        self.assertEqual((src["cefr"]["have"], src["level_names"]), (False, {}))
        wordlevels.import_list("it", "\n".join("w2_%d\tB1" % i for i in range(25)), "mine.csv", "en")
        src = wordspage.level_sources("it", "en", True)
        self.assertEqual(src["level_names"], {"2": "B1"})
        self.assertEqual((src["cefr"]["matched"], src["cefr"]["name"]), (25, "mine.csv"))
        self.assertIn("available", src["freq"])

    def test_persian_words_fold_as_the_pack_folds_them(self):
        # Persian, right to left: the pack keys a verb folded (the zero-width non-joiner of می‌روم taken out), and a
        # list that writes it as people do still meets it
        F.make(wordpack.path_for("fa", "en"), "fa", "en",
               [F.W("می%sم" % ("ر" * (i + 1)), i + 1) for i in range(20)]).close()
        text = "\n".join("می\u200c%sم\tA1" % ("ر" * (i + 1)) for i in range(20))
        got = wordlevels.import_list("fa", text, "fa.txt", "en")
        self.assertEqual(got["matched"], 20)
        self.assertEqual(wordlevels.band_names("fa", "en")["bands"][1]["cefr"], "A1")

if __name__ == "__main__":
    unittest.main()
