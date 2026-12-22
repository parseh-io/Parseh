#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""What is installed, as the glossing asks it (lib/glosslevels.py, docs/glossing.md "The levels").

    python3 -m unittest discover -s tests -p test_glosslevels.py

Every store is a temporary folder: a dictionary, a corpus and a pack are made empty files of the right name, the
analyzer, the translators and the models answer through fakes.  Nothing is loaded, nothing under dict/, corpus/ or
config/ is touched.  Standard library only.
"""
import os
import sqlite3
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import glosslevels as GL      # noqa: E402
import lookup                 # noqa: E402
import corpus                 # noqa: E402
import wordpack               # noqa: E402


def touch_db(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    c = sqlite3.connect(path)
    c.executescript(lookup.SCHEMA)
    c.close()


class Levels(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = td.name
        dict_dir = os.path.join(self.root, "dict")
        corpus_dir = os.path.join(self.root, "corpus")
        for p in (mock.patch.object(lookup, "DICT_DIR", dict_dir),
                  mock.patch.object(corpus, "CORPUS_DIR", corpus_dir),
                  mock.patch.object(wordpack, "CORPUS_DIR", corpus_dir),
                  # nothing of the computer's own: no analyzer, no translator, no LaBSE, no models' door
                  mock.patch.dict(GL.PROBES, {
                      "analyzer": lambda code: False,
                      "translator": lambda code, gloss: False,
                      "labse": lambda code: False,
                  }),
                  mock.patch.dict(sys.modules, {"glossmodel": None, "owndict": None})):
            p.start()
            self.addCleanup(p.stop)
        self.dict_dir, self.corpus_dir = dict_dir, corpus_dir

    def test_nothing_installed_is_an_answer_not_an_error(self):
        got = GL.installed("fa", "en")
        self.assertEqual(got.names(), [])
        self.assertFalse(got.has("dictionary"))
        self.assertEqual(got.as_json(), {
            "language": "fa", "gloss": "en", "variety": "",
            "dictionary": {"bilingual": False, "own": False},
            "analyzer": False, "corpus": {"corpus": False, "pack": False},
            "translator": False, "sentence": None, "writing": None,
            "installed": [], "notes": []})

    def test_a_bilingual_dictionary_is_the_first_level(self):
        touch_db(os.path.join(self.dict_dir, "fa.db"))
        got = GL.installed("fa", "en")
        self.assertEqual(got.names(), ["dictionary"])
        self.assertEqual(got.dictionary, {"bilingual": True, "own": False})
        self.assertFalse(GL.installed("tr", "en").has("dictionary"))

    def test_the_own_dictionary_is_asked_of_its_lane_and_counts_alone(self):
        own = types.SimpleNamespace(available=lambda code: code == "fa")
        with mock.patch.dict(sys.modules, {"owndict": own}):
            got = GL.installed("fa", "en")
        self.assertEqual(got.dictionary, {"bilingual": False, "own": True})
        self.assertEqual(got.names(), ["dictionary"])

    def test_corpus_and_pack_are_per_pair(self):
        open(os.path.join(self._dir(self.corpus_dir), "fa-en.db"), "w").close()
        open(os.path.join(self.corpus_dir, "fa-it.words.db"), "w").close()
        en, it = GL.installed("fa", "en"), GL.installed("fa", "it")
        self.assertEqual(en.corpus, {"corpus": True, "pack": False})
        self.assertEqual(it.corpus, {"corpus": False, "pack": True})
        self.assertEqual(en.names(), ["corpus"])
        self.assertEqual(it.names(), ["corpus"])

    def test_levels_come_in_the_table_order_and_are_independent(self):
        touch_db(os.path.join(self.dict_dir, "tr.db"))
        with mock.patch.dict(GL.PROBES, {"translator": lambda code, gloss: (code, gloss) == ("tr", "en"),
                                         "analyzer": lambda code: code == "tr"}):
            got = GL.installed("tr", "en")
        self.assertEqual(got.names(), ["dictionary", "analyzer", "translator"])
        self.assertTrue(got.has("translator"))
        self.assertFalse(got.has("corpus"))

    def test_a_probe_that_breaks_says_so_and_counts_as_not_installed(self):
        def broken(code, gloss):
            raise RuntimeError("the provider list is unreadable")
        with mock.patch.dict(GL.PROBES, {"translator": broken}):
            got = GL.installed("fa", "en")
        self.assertFalse(got.translator)
        self.assertEqual(got.notes, ["translator: the provider list is unreadable"])

    def test_a_variety_has_no_analyzer_and_falls_back_to_the_standard_dictionary(self):
        touch_db(os.path.join(self.dict_dir, "ar.db"))
        with mock.patch.dict(GL.PROBES, {"analyzer": lambda code: True}):
            got = GL.installed("ar", "en", variety="egy")
        self.assertEqual(got.variety, "egy")
        self.assertFalse(got.analyzer)
        self.assertEqual(got.dictionary["bilingual"], True)
        self.assertIn("analyzer: Egyptian Arabic is a dialect, and the analyzers read only standard Arabic",
                      got.notes)
        touch_db(os.path.join(self.dict_dir, "ar.egy.db"))
        self.assertTrue(GL.installed("ar", "en", variety="egy").dictionary["bilingual"])

    def test_labse_is_the_sentence_level_where_the_models_door_is_not_there(self):
        with mock.patch.dict(GL.PROBES, {"labse": lambda code: code == "fa"}):
            got = GL.installed("fa", "en")
        self.assertEqual(got.sentence, {"name": "LaBSE", "kind": "labse"})
        self.assertEqual(got.names(), ["sentence"])
        self.assertIsNone(got.writing)

    def test_the_models_door_answers_for_sentence_and_writing_models(self):
        door = types.SimpleNamespace(installed=lambda code: {
            "sentence": {"name": "light", "kind": "light"},
            "writing": {"name": "small", "size": "small", "jobs": ["smooth"]}})
        with mock.patch.dict(sys.modules, {"glossmodel": door}):
            got = GL.installed("tr", "en")
        self.assertEqual(got.sentence["kind"], "light")
        self.assertEqual(got.writing["jobs"], ["smooth"])
        self.assertEqual(got.names(), ["sentence", "writing"])
        self.assertTrue(got.earned("smooth"))
        self.assertFalse(got.earned("pick"))

    def test_a_job_no_model_earned_is_refused_by_name(self):
        with self.assertRaises(ValueError):
            GL.installed("fa", "en").earned("write")
        with self.assertRaises(ValueError):
            GL.installed("fa", "en").has("llm")

    def _dir(self, d):
        os.makedirs(d, exist_ok=True)
        return d


if __name__ == "__main__":
    unittest.main()
