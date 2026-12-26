# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/glossquality.py (a0.8.7, part D): the measure said only where a row exists, and the default way from it.
The shipped rows are tested in Shipped; the rest read tests/fixtures/glossquality.json."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
import glossquality  # noqa: E402

FIXTURE = os.path.join(HERE, "fixtures", "glossquality.json")


class Shipped(unittest.TestCase):
    """The rows placed at integration (2026-12-25): eighteen pairs, each measured on the joint line with the four parts
    it reads (the measures ran with all six: the corpus and the writer are not required)."""
    FOUR = ["dictionary", "analyzer", "translator", "sentence"]
    PAIRS = {"fa-en", "tr-en", "hi-en", "de-en", "ar-en", "ja-en", "zh-en", "fr-en", "it-en",
             "es-en", "en-es", "en-ca", "en-ar", "en-tr", "en-hi", "en-fa", "en-de", "en-fr"}

    def test_the_shipped_rows(self):
        with open(glossquality.FILE, encoding="utf-8") as f:
            raw = json.load(f)["rows"]
        got = glossquality.rows()
        self.assertEqual(len(got), len(raw), "every shipped row is usable")
        self.assertEqual({r["pair"] for r in got}, self.PAIRS)
        for r in got:
            self.assertEqual((r["parts"], r["line"], r["default"], r["variety"]), (self.FOUR, "joint", True, None), r["pair"])
            self.assertTrue(r["set"], r["pair"])
        fa = [r for r in got if r["pair"] == "fa-en"][0]
        self.assertEqual((fa["chunks"], fa["right"], fa["usable"], fa["wrong"]), (450, 210, 166, 74))

    def test_no_row_for_a_pair_left_on_the_old_line(self):
        for pair in ("ca-en", "en-ja", "en-zh", "en-it"):
            self.assertEqual(glossquality.of_pair(*pair.split("-")), [], pair)


class Fixture(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(glossquality, "FILE", FIXTURE)
        p.start()
        self.addCleanup(p.stop)
        # the own dictionaries every row was measured with stood in for as installed: this class tests the parts
        # (ARowNeedsTheOwnDictionariesItWasMeasuredWith tests them)
        p = mock.patch.object(glossquality, "own_missing", lambda code, gloss: [])
        p.start()
        self.addCleanup(p.stop)

    def test_a_bad_row_is_left_out_and_the_rest_read(self):
        self.assertEqual(len(glossquality.rows()), 4, "an unknown part, and more verdicts than chunks: out")

    def test_the_measure_is_the_largest_set_this_install_reaches(self):
        self.assertEqual(glossquality.reached("fa", "en", ["dictionary"])["right"], 60)
        self.assertEqual(glossquality.reached("fa", "en", ["dictionary", "analyzer", "translator", "corpus"])["right"], 84)
        self.assertIsNone(glossquality.reached("fa", "en", ["analyzer"]), "no row reached: nothing said")
        self.assertIsNone(glossquality.reached("de", "en", ["dictionary"]), "a pair never measured")

    def test_the_default_is_parseh_only_where_a_default_row_is_reached(self):
        self.assertEqual(glossquality.way("fa", "en", ["dictionary"]), "llm")
        self.assertEqual(glossquality.way("fa", "en", ["dictionary", "translator", "analyzer"]), "own")
        self.assertEqual(glossquality.way("de", "en", ["dictionary", "translator"]), "llm")

    def test_a_variety_has_its_own_rows_and_falls_back_to_the_language(self):
        self.assertEqual(glossquality.way("ar", "en", ["dictionary"], "egy"), "llm", "Egyptian's own row says not yet")
        self.assertEqual(glossquality.way("ar", "en", ["dictionary"], "lev"), "own", "no Levantine row: Arabic's")

    def test_said_plainly(self):
        r = glossquality.reached("fa", "en", ["dictionary", "analyzer", "translator"])
        self.assertEqual(glossquality.said(r, {"dictionary": "dictionaries", "analyzer": "the word analyzer",
                                               "translator": "a translator"}),
                         "On 150 chunks of sentences of books, with dictionaries, the word analyzer and a translator: "
                         "84 right, 44 usable, 22 wrong.")
        self.assertEqual(glossquality.said(None), "")

    def test_a_broken_or_other_version_file_is_no_rows(self):
        with tempfile.TemporaryDirectory() as d:
            for body in ("{not json", json.dumps({"v": 2, "rows": [{"pair": "fa-en"}]})):
                p = os.path.join(d, "q%d.json" % len(body))
                with open(p, "w", encoding="utf-8") as f:
                    f.write(body)
                with mock.patch.object(glossquality, "FILE", p):
                    self.assertEqual(glossquality.rows(), [])




class ARowIsReachedOnlyOnItsLine(unittest.TestCase):
    """A row says which line it was measured on ("line": "joint"; absent = any): it is reached, and makes Parseh the
    default, only where that line applies for the pair on this install (glossing.line_for): with one translator fa-en
    gets the old line, so nothing is said and the LLM stays the default; en-ca was measured with NLLB alone."""

    PARTS = ["dictionary", "analyzer", "translator"]

    def setUp(self):
        d = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, d, True)
        f = os.path.join(d, "q.json")
        rows = [{"pair": "fa-en", "parts": self.PARTS, "set": "sentences of books", "chunks": 450, "right": 210,
                 "usable": 166, "wrong": 74, "default": True, "line": "joint"},
                {"pair": "en-ca", "parts": ["dictionary", "translator"], "set": "s", "chunks": 150, "right": 90,
                 "usable": 40, "wrong": 11, "default": True, "line": "joint"}]
        with open(f, "w", encoding="utf-8") as fh:
            json.dump({"v": 1, "rows": rows}, fh)
        # the own dictionaries stood in for as installed: this class tests the line
        for p in (mock.patch.object(glossquality, "FILE", f),
                  mock.patch.object(glossquality, "own_missing", lambda code, gloss: [])):
            p.start()
            self.addCleanup(p.stop)
        glossquality._CACHE.clear()
        self.addCleanup(glossquality._CACHE.clear)

    def install(self, others):
        import glossing, glosstranslate
        ps = [mock.patch.object(glosstranslate, "translator", return_value="nllb"),
              mock.patch.object(glosstranslate, "others", return_value=others),
              mock.patch.object(glossing, "JOINT", None),
              mock.patch.dict(os.environ, {"PARSEH_JOINT": ""})]
        for p in ps:
            p.start()
            self.addCleanup(p.stop)

    def test_one_translator_the_old_line_nothing_said(self):
        self.install([])
        self.assertIsNone(glossquality.reached("fa", "en", self.PARTS))
        self.assertEqual(glossquality.way("fa", "en", self.PARTS), "llm")

    def test_two_translators_the_row_said_and_parseh_the_default(self):
        self.install(["quickmt"])
        self.assertEqual(glossquality.reached("fa", "en", self.PARTS)["right"], 210)
        self.assertEqual(glossquality.way("fa", "en", self.PARTS), "own")

    def test_en_ca_with_nllb_alone_is_reached(self):
        self.install([])
        self.assertEqual(glossquality.reached("en", "ca", ["dictionary", "translator"])["right"], 90)
        self.assertEqual(glossquality.way("en", "ca", ["dictionary", "translator"]), "own")


if __name__ == "__main__":
    unittest.main()


class ARowNeedsTheOwnDictionariesItWasMeasuredWith(unittest.TestCase):
    """Every row was measured with the own dictionary of each side of its pair that has one (the evaluation lanes'
    heads 371d and c530: eval-a ar fa hi it tr and kenet, eval-b ca de es fa fr it ja tr zh, eval-c all of them), and
    a language's own dictionary moves the gloss line (en-fr: 16 of 60 records differ with French's own present
    against absent).  So a row is reached, and makes Parseh the default, only where each side of the pair whose
    language declares an own dictionary (lib/languages.json, owndict.sources, of a format other than "bilingual") has one installed; English declares none.
    The bilingual dictionary alone reaches no row."""

    PARTS = ["dictionary", "analyzer", "translator", "sentence"]

    def setUp(self):
        d = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, d, True)
        f = os.path.join(d, "q.json")
        rows = [{"pair": "en-fr", "parts": self.PARTS, "set": "s", "chunks": 150, "right": 101, "usable": 32,
                 "wrong": 17, "default": True}]
        with open(f, "w", encoding="utf-8") as fh:
            json.dump({"v": 1, "rows": rows}, fh)
        p = mock.patch.object(glossquality, "FILE", f)
        p.start()
        self.addCleanup(p.stop)
        glossquality._CACHE.clear()
        self.addCleanup(glossquality._CACHE.clear)

    def own(self, here):
        """The own dictionaries installed: those of the languages in `here`, every declared one (the file's check
        stood in for, as Settings would have fetched them)."""
        import owndict
        real = owndict.installed_sources
        p = mock.patch.object(owndict, "installed_sources",
                              lambda code: [x for x in owndict._all(code)] if code in here else [])
        p.start()
        self.addCleanup(p.stop)
        self.assertTrue(real)

    def test_without_the_learners_own_dictionary_nothing_is_said(self):
        self.own(set())
        self.assertIsNone(glossquality.reached("en", "fr", self.PARTS))
        self.assertEqual(glossquality.way("en", "fr", self.PARTS), "llm")
        self.assertEqual(glossquality.own_missing("en", "fr"), ["fr"])

    def test_with_it_the_row_is_said(self):
        self.own({"fr"})
        self.assertEqual(glossquality.reached("en", "fr", self.PARTS)["right"], 101)
        self.assertEqual(glossquality.way("en", "fr", self.PARTS), "own")
        self.assertEqual(glossquality.own_missing("en", "fr"), [])

    def test_english_declares_none(self):
        import owndict
        # English's one declared source is its bilingual dictionary itself (format "bilingual"), nothing of its own
        self.assertEqual([x for x in owndict.sources("en") if x.get("format") != "bilingual"], [])
        self.assertTrue([x for x in owndict.sources("fr") if x.get("format") != "bilingual"])


class WhatAPairNeeds(unittest.TestCase):
    """glossquality.needs: ONE answer to "what does this pair need to run the line its default row was measured on,
    and which of it is missing here" -- the parts the row names, the server translators the joint line counts
    (lib/glosspairs.json "translators", absent 2: glosstranslate.translator and others, never a page's own), and each
    side's own dictionary (own_missing).  way() and reached() say yes exactly where it says nothing is missing; the
    reading-help card ("Install what this pair needs") takes its list from it and from nowhere else."""

    PARTS = ["dictionary", "analyzer", "translator", "sentence"]

    def setUp(self):
        d = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, d, True)
        f = os.path.join(d, "q.json")
        rows = [{"pair": "en-fr", "parts": self.PARTS, "set": "s", "chunks": 150, "right": 101, "usable": 32,
                 "wrong": 17, "default": True, "line": "joint"},
                {"pair": "en-fr", "parts": ["dictionary"], "set": "s", "chunks": 150, "right": 40, "usable": 30,
                 "wrong": 80, "default": False}]
        with open(f, "w", encoding="utf-8") as fh:
            json.dump({"v": 1, "rows": rows}, fh)
        import glossing
        for p in (mock.patch.object(glossquality, "FILE", f), mock.patch.object(glossing, "JOINT", None),
                  mock.patch.dict(os.environ, {"PARSEH_JOINT": ""})):
            p.start()
            self.addCleanup(p.stop)
        glossquality._CACHE.clear()
        self.addCleanup(glossquality._CACHE.clear)

    def here(self, others, own):
        import glosstranslate
        for p in (mock.patch.object(glosstranslate, "translator", return_value="nllb"),
                  mock.patch.object(glosstranslate, "others", return_value=others),
                  mock.patch.object(glossquality, "own_missing", lambda code, gloss: [c for c in ("fr",) if c not in own])):
            p.start()
            self.addCleanup(p.stop)

    def test_what_is_missing_named_part_by_part(self):
        self.here([], set())
        got = glossquality.needs("en", "fr", ["dictionary", "translator"])
        self.assertEqual(got["row"]["right"], 101, "the default row is the one aimed at")
        self.assertEqual((got["parts"], got["translators"], got["own"], got["ready"]),
                         (["analyzer", "sentence"], 1, ["fr"], False))
        self.assertEqual(glossquality.way("en", "fr", ["dictionary", "translator"]), "llm")

    def test_one_translator_short_is_still_missing_with_every_part_here(self):
        self.here([], {"fr"})
        got = glossquality.needs("en", "fr", self.PARTS)
        self.assertEqual((got["parts"], got["translators"], got["own"], got["ready"]), ([], 1, [], False))
        self.assertEqual(glossquality.way("en", "fr", self.PARTS), "llm")

    def test_all_here_nothing_missing_and_parseh_the_default(self):
        self.here(["quickmt"], {"fr"})
        got = glossquality.needs("en", "fr", self.PARTS)
        self.assertEqual((got["parts"], got["translators"], got["own"], got["ready"]), ([], 0, [], True))
        self.assertEqual(glossquality.way("en", "fr", self.PARTS), "own")
        self.assertEqual(glossquality.reached("en", "fr", self.PARTS)["right"], 101)

    def test_a_pair_never_measured_needs_nothing_said(self):
        self.here([], set())
        got = glossquality.needs("de", "en", ["dictionary"])
        self.assertEqual((got["row"], got["ready"]), (None, False))

    def test_way_says_own_exactly_where_needs_says_ready(self):
        import itertools
        for others, own, n in itertools.product(([], ["quickmt"]), (set(), {"fr"}), range(len(self.PARTS) + 1)):
            with self.subTest(others=others, own=own, n=n):
                glossquality._CACHE.clear()
                ps = [mock.patch("glosstranslate.translator", return_value="nllb"),
                      mock.patch("glosstranslate.others", return_value=others),
                      mock.patch.object(glossquality, "own_missing",
                                        lambda code, gloss, own=own: [c for c in ("fr",) if c not in own])]
                for p in ps:
                    p.start()
                try:
                    have = self.PARTS[:n]
                    self.assertEqual(glossquality.way("en", "fr", have) == "own",
                                     glossquality.needs("en", "fr", have)["ready"])
                finally:
                    for p in ps:
                        p.stop()
