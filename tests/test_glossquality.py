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
    is one reading short of its measure, so nothing is said and the LLM stays the default; en-ca was measured with NLLB alone."""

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
        # the installed server translators, nllb first: the one source translator(), others() and line_for read
        ps = [mock.patch.object(glosstranslate, "server_providers",
                                lambda code, gloss: [{"id": i, "have": True} for i in ["nllb"] + list(others)]),
              mock.patch.object(glossing, "JOINT", None),
              mock.patch.dict(os.environ, {"PARSEH_JOINT": ""})]
        for p in ps:
            p.start()
            self.addCleanup(p.stop)

    def test_one_translator_short_of_the_measure_nothing_said(self):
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
    and which of it is missing here", read from the engine's own sources (glossing.translators_wanted and line_for,
    glosstranslate.server_providers, own_missing).  THE PROPERTY, over every pair the shipped files measure: an
    install that has everything needs names runs that line, and way() says Parseh; lacking any one named thing, it
    does not.  So the reading-help card can never say "complete" while the engine runs another line."""

    def setUp(self):
        import glossing
        for p in (mock.patch.object(glossing, "JOINT", None), mock.patch.dict(os.environ, {"PARSEH_JOINT": ""})):
            p.start()
            self.addCleanup(p.stop)
        glossquality._CACHE.clear()
        self.addCleanup(glossquality._CACHE.clear)

    def install(self, ids, have, own_missing=(), labse=True):
        import glosstranslate
        ps = [mock.patch("glosstranslate.server_providers",
                         lambda code, gloss: [{"id": i, "have": i in have} for i in ids]),
              mock.patch.object(glossquality, "own_missing", lambda code, gloss: list(own_missing)),
              mock.patch.object(glosstranslate, "similar_ready", lambda code, gloss: labse, create=True)]
        for p in ps:
            p.start()
        return ps

    @staticmethod
    def stop(ps):
        for p in ps:
            p.stop()

    def pairs(self):
        got = sorted({(r["pair"], r["variety"]) for r in glossquality.rows() if r["default"]}, key=str)
        self.assertTrue(got, "the shipped lib/glossquality.json measures some pairs")
        return got

    def test_a_pair_read_with_labse_is_not_complete_without_it(self):
        # the part "sentence" is met by the light model, which glosstranslate.similar does not use: the card said
        # "Everything this pair needs is installed" of fa-en with LaBSE missing
        import glossing
        seen = set()
        for pair, variety in self.pairs():
            code, gloss = pair.split("-")
            for labse in (False, True):
                ps = self.install(["p1", "p2"], ["p1", "p2"], labse=labse)
                try:
                    got = glossquality.needs(code, gloss, variety, installed=list(__import__("glosslevels").LEVELS))
                finally:
                    self.stop(ps)
                want = bool(glossing._pair_rows()[pair].get("similar")) and got["line"] == "joint"
                seen.add(want)
                self.assertEqual(got.get("similar", {"want": want, "have": want and labse}), {"want": want, "have": want and labse}, pair)
                self.assertEqual(got["complete"], labse or not want, pair)
                self.assertTrue(got["ready"], "the default way of glossing does not turn on it")
        self.assertEqual(seen, {True, False}, "both kinds of pair are shipped")

    def test_everything_named_runs_the_line_and_anything_lacking_does_not(self):
        ids = ["p1", "p2", "p3"]
        for pair, variety in self.pairs():
            code, gloss = pair.split("-")
            with self.subTest(pair=pair, variety=variety):
                ps = self.install(ids, ids)
                try:
                    full = glossquality.needs(code, gloss, variety, installed=list(__import__("glosslevels").LEVELS))
                finally:
                    self.stop(ps)
                want = full["translators"]["want"]
                named = [p["part"] for p in full["parts"]]
                self.assertTrue(named and full["row"], pair)
                # exactly what needs names: its parts, `want` of the providers, every own dictionary
                ps = self.install(ids, ids[:want])
                try:
                    got = glossquality.needs(code, gloss, variety, installed=named)
                    self.assertTrue(got["ready"] and got["complete"] and not got["translators"]["fetch"], got)
                    self.assertEqual(got["runs"]["line"], got["line"], "the engine runs the line needs says")
                    self.assertEqual(glossquality.way(code, gloss, named, variety), "own")
                    self.assertEqual(got["runs"]["row"], got["row"])
                finally:
                    self.stop(ps)
                lacking = [("part", p) for p in named] + [("translator", None)] * bool(want) + [("own", code)]
                for kind, what in lacking:
                    have = [p for p in named if p != what] if kind == "part" else named
                    ps = self.install(ids, ids[:want - 1] if kind == "translator" else ids[:want],
                                      [code] if kind == "own" else ())
                    try:
                        got = glossquality.needs(code, gloss, variety, installed=have)
                        self.assertFalse(got["ready"] or got["complete"], (kind, what))
                        if kind == "translator" or (kind == "part" and what == "translator"):
                            self.assertTrue(got["translators"]["fetch"] or got["translators"]["have"],
                                            "a translator the row names is fetchable by name")
                        if kind == "translator":
                            self.assertEqual(len(got["translators"]["fetch"]), 1, "the one short, named")
                        self.assertEqual(glossquality.way(code, gloss, have, variety), "llm", (kind, what))
                        if kind == "translator":
                            self.assertEqual((got["runs"]["line"], got["runs"]["translators"]),
                                             ("joint" if want > 1 else "old", want - 1),
                                             "one translator short: its line on one reading, and it says how many")
                    finally:
                        self.stop(ps)

    def test_a_page_translator_never_counts(self):
        # Mozilla runs in the page: glosstranslate never asks it, so it is not among the providers at all
        import glosstranslate
        import translators
        fake = mock.Mock(PROVIDER={"id": "mozilla", "runs": "page"}, can=lambda a, g: True,
                         available=lambda a, g: True)
        with mock.patch.object(translators, "_ordered", lambda a, g: [fake]):
            self.assertEqual(glosstranslate.server_providers("en", "fr"), [])
            self.assertIsNone(glosstranslate.translator("en", "fr"))

    def test_the_shape(self):
        ps = self.install(["p1", "p2"], ["p1"], ["fr"])
        try:
            got = glossquality.needs("en", "fr", installed=["dictionary", "translator"])
        finally:
            self.stop(ps)
        self.assertEqual(got["line"], "joint")
        self.assertEqual(got["translators"], {"want": 2, "providers": ["p1", "p2"], "have": ["p1"], "fetch": ["p2"],
                                              "reachable": True})
        self.assertEqual(got["parts"], [{"part": "dictionary", "have": True, "choice": False},
                                        {"part": "analyzer", "have": False, "choice": True},
                                        {"part": "translator", "have": True, "choice": False},
                                        {"part": "sentence", "have": False, "choice": False}])
        self.assertEqual((got["own_dictionaries"], got["ready"], got["runs"]), (["fr"], False,
                                                                                 {"line": "joint", "translators": 1, "row": None}))

    def test_get_everything_gets_every_translator_the_glossing_asks_for(self):
        # a0.8.10 (the owner: "the fact that one needs to install both is not clear enough"): with one here it fetched no more
        import glosstranslate
        import serve
        import translators
        ps = [mock.patch("corpus.available", lambda *a: True), mock.patch("translators.available", lambda *a, **k: True)]
        for p in ps:
            p.start()
        try:
            for here, want in (((), ["quickmt", "nllb"]), (("quickmt",), ["nllb"]), (("quickmt", "nllb"), [])):
                asked = {"want": 2, "ids": ["quickmt", "nllb"], "reads": list(here)}
                with mock.patch.object(glosstranslate, "asked_for", lambda c, g, asked=asked: asked), \
                        mock.patch.object(translators, "get", lambda p, here=here: mock.Mock(available=lambda *a: p in here)):
                    got = [k for what, k in serve.queue_steps("fa", "en") if what == "model"]
                self.assertEqual(got, ["fa-en~" + p for p in want], here)
        finally:
            for p in ps:
                p.stop()

    def test_a_pair_that_keeps_the_old_line(self):
        ps = self.install(["p1", "p2"], [])
        try:
            got = glossquality.needs("en", "ja", installed=["dictionary"])
        finally:
            self.stop(ps)
        self.assertEqual((got["row"], got["line"], got["translators"]["want"], got["ready"]), (None, "old", 0, False))
        self.assertEqual((got["measured"], got["complete"]), (False, False), "no row: never complete")

    def test_which_translators_to_fetch_in_order_and_a_row_out_of_reach(self):
        ps = self.install(["p1", "p2", "p3"], ["p2"])
        try:
            t = glossquality.needs("en", "fr", installed=["dictionary"])["translators"]
        finally:
            self.stop(ps)
        self.assertEqual((t["fetch"], t["reachable"]), (["p1"], True), "one short: the first not installed")
        ps = self.install(["p1"], [])
        try:
            t = glossquality.needs("en", "fr", installed=["dictionary"])["translators"]
        finally:
            self.stop(ps)
        self.assertEqual((t["want"], t["fetch"], t["reachable"]), (2, ["p1"], False))

    def test_a_row_with_a_translator_on_the_old_line_fetches_one(self):
        # pages, 12-26: ca->en is measured with a translator on the old line (want 0): fetch named nothing while
        # the parts said the translator was missing, so the card could never complete it
        row = {"pair": "ca-en", "variety": None, "parts": ["dictionary", "translator"], "set": "s", "chunks": 10,
               "right": 9, "usable": 1, "wrong": 0, "default": True, "line": None}
        with mock.patch.object(glossquality, "rows", lambda: [row]):
            ps = self.install(["p1", "p2"], [])
            try:
                got = glossquality.needs("ca", "en", installed=["dictionary"])
            finally:
                self.stop(ps)
            self.assertEqual((got["line"], got["translators"]["want"], got["translators"]["fetch"], got["complete"]),
                             ("old", 0, ["p1"], False))
            ps = self.install(["p1", "p2"], ["p1"])
            try:
                got = glossquality.needs("ca", "en", installed=["dictionary", "translator"])
            finally:
                self.stop(ps)
            self.assertEqual((got["translators"]["fetch"], got["complete"], got["runs"]["line"]), ([], True, "old"))

    def test_a_pair_absent_from_the_file_claims_nothing_but_what_runs(self):
        with mock.patch.object(glossquality, "rows", lambda: []):
            ps = self.install(["p1", "p2"], ["p1", "p2"])
            try:
                got = glossquality.needs("fr", "en", installed=list(__import__("glosslevels").LEVELS))
            finally:
                self.stop(ps)
        self.assertEqual((got["measured"], got["complete"], got["row"], got["parts"]), (False, False, None, []))
        self.assertEqual((got["line"], got["runs"]["line"]), ("joint", "joint"), "it says which line runs here")
