# SPDX-License-Identifier: GPL-3.0-or-later
"""tests/setups.py: the two set-ups a run is made in, read from a copy's own installs, refused where the copy is not
the one declared, and shown in a module's sandbox.  On temporary trees only: no install is read."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import setups


def tree(root, *files):
    for rel in files:
        p = Path(root) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x", encoding="utf-8")


class ACopysOwnInstalls(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = self.td.name
        self.addCleanup(self.td.cleanup)
        p = mock.patch.dict(os.environ, {"PARSEH_TEST_PARTS": ""})
        p.start()
        self.addCleanup(p.stop)
        # a temporary tree has no code to ask of its writer (setups.writer runs the copy's own glossmodel): a writer
        # that may write, unless a test says otherwise
        self.writer = {"record": True, "model": "a model", "jobs": {"fa": ["write"]}, "runtime": True}
        w = mock.patch.object(setups, "writer", lambda checkout: self.writer)
        w.start()
        self.addCleanup(w.stop)

    def got(self):
        return setups.probe(checkout=self.root)

    def test_a_first_install_is_bare_and_not_full(self):
        tree(self.root, "dict/.gitkeep", "dict/fa.db", "dict/it.db", "analysis/.gitkeep", "mt/.gitkeep")
        got = self.got()
        self.assertEqual(got["kinds"], {"dict": ["fa", "it"]})
        self.assertEqual(setups.problems("bare", got), [])
        said = setups.problems("full", got)
        for what in ("the analyzer", "the sentence model", "a translator", "stt/", "glossmodel/", "corpus/",
                     "dict/ lacks"):
            self.assertTrue(any(what in x for x in said), (what, said))

    def everything(self, but=()):
        tree(self.root, *["dict/%s.db" % d for d in setups.full_dictionaries() if d not in but])
        tree(self.root, "analysis/runtime/bin/python", "sentmodel/labse/model.onnx", "mt/fa-en/x",
             "glossmodel/w.gguf", "stt/models/x", "corpus/fa-en/x")

    def test_the_owners_computer_is_full_and_not_bare(self):
        self.everything()
        got = self.got()
        self.assertEqual(setups.problems("full", got), [])
        said = setups.problems("bare", got)
        self.assertEqual(len(said), 3, said)            # the analyzer, the sentence model, the writing model

    def test_a_full_copy_without_an_own_dictionary_is_not_full_and_says_which(self):
        # the release run of 12-25 was made in a "full" copy that held the own dictionaries of fa, it and tr only
        self.assertIn("tr.own.kenet", setups.full_dictionaries())
        self.everything(but=("tr.own.kenet", "zh.own.moe"))
        said = setups.problems("full", self.got())
        self.assertEqual(len(said), 1, said)
        self.assertIn("lacks 2", said[0])
        self.assertIn("tr.own.kenet, zh.own.moe", said[0])

    def test_a_full_copy_whose_writer_may_not_write_is_not_full(self):
        # the converb red of the release run came from fin-B's writer (earned writing, its runtime there); a copy
        # with the record but without llm-scoring/runtime wrote nothing and was green
        self.everything()
        self.writer = dict(self.writer, runtime=False)
        self.assertEqual(setups.problems("full", self.got()),
                         ["the llama.cpp runtime is not installed (llm-scoring/runtime): the writer cannot run"])
        self.writer = dict(self.writer, runtime=True, jobs={})
        said = setups.problems("full", self.got())
        self.assertEqual(len(said), 1, said)
        self.assertIn("no writer that may write", said[0])

    def test_no_dictionary_is_neither(self):
        tree(self.root, "dict/.gitkeep")
        for name in ("bare", "full"):
            self.assertTrue(any("no dictionary" in s for s in setups.problems(name, self.got())), name)

    def test_every_installed_folder_is_shown_in_the_sandbox(self):
        tree(self.root, "dict/fa.db", "analysis/runtime/bin/python", "stt/models/x")
        with tempfile.TemporaryDirectory() as sb:
            self.assertEqual(setups.show(sb, checkout=self.root), 3)
            self.assertTrue(os.path.islink(os.path.join(sb, "dict", "fa.db")))
            self.assertEqual(os.path.realpath(os.path.join(sb, "analysis")), os.path.realpath(
                os.path.join(self.root, "analysis")))
            self.assertTrue(os.path.isfile(os.path.join(sb, "stt", "models", "x")))

    def test_a_parts_folder_named_wins_over_the_copy(self):
        tree(self.root, "dict/fa.db")
        with tempfile.TemporaryDirectory() as parts:
            got = setups.probe(folder=parts, checkout=self.root)
            self.assertEqual((got.get("folder"), got.get("kinds")), (parts, {}))     # the folder's, never the copy's
            self.assertTrue(setups.problems("bare", got))                           # and an empty one is no set-up


if __name__ == "__main__":
    unittest.main()
