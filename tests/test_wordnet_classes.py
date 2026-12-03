#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""WordNet's coarse classes for the Words door (a0.8.0): lib/getsyn.py writes
`mt/lexnames.en.json` from the same archive as the synonym table -- the class
of each lemma's first sense in each part of speech -- and getsyn.lexnames()
reads it, {} where it is not built.

    python3 -m unittest tests.test_wordnet_classes

A WordNet archive made here, a few lines a file; nothing is downloaded.
"""
import io
import json
import os
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import download   # noqa: E402
import getsyn     # noqa: E402


def wordnet(lexnames=True):
    """`bank` is a group (first sense) before it is a river's side; `run` a
    verb of motion and a noun act; `ice_cream` a food, multiword."""
    files = {
        "dict/index.noun": ("bank n 2 0 2 0 00000010 00000011  \n"
                            "ice_cream n 1 0 1 0 00000012  \n"
                            "run n 1 0 1 0 00000013  \n"),
        "dict/data.noun": ("00000010 14 n 01 bank 0 000 | a financial institution  \n"
                           "00000011 17 n 01 bank 0 000 | sloping land  \n"
                           "00000012 13 n 01 ice_cream 0 000 | a frozen dessert  \n"
                           "00000013 04 n 01 run 0 000 | a score in baseball  \n"),
        "dict/index.verb": "run v 1 0 1 0 00000020  \n",
        "dict/data.verb": "00000020 38 v 01 run 0 000 | move fast  \n",
        "dict/index.adj": "", "dict/data.adj": "",
        "dict/index.adv": "", "dict/data.adv": ""}
    if lexnames:
        files["dict/lexnames"] = "04\tnoun.act\t1\n13\tnoun.food\t1\n14\tnoun.group\t1\n" \
                                 "17\tnoun.object\t1\n38\tverb.motion\t2\n"
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for name, text in files.items():
            b = text.encode("latin-1")
            info = tarfile.TarInfo(name)
            info.size = len(b)
            tf.addfile(info, io.BytesIO(b))
    return buf.getvalue()


class Classes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="parseh-wordnet-")
        self.patches = [patch.object(getsyn, "MT_DIR", self.tmp.name),
                        patch.object(getsyn, "OUT", os.path.join(self.tmp.name, "synonyms.en.json"))]
        for p in self.patches:
            p.start()
        getsyn._LEX.clear()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        getsyn._LEX.clear()
        self.tmp.cleanup()

    def fetch(self, archive):
        def fake(url, dest, **kw):
            self.fetched += 1
            with open(dest, "wb") as f:
                f.write(archive)
        self.fetched = 0
        return patch.object(download, "fetch", fake)

    def test_the_first_sense_of_each_part_of_speech(self):
        got = getsyn.classes_from(wordnet())
        self.assertEqual(got, {"bank": ["noun.group"], "ice cream": ["noun.food"],
                               "run": ["noun.act", "verb.motion"]})

    def test_an_archive_without_the_names_uses_wordnets_own_list(self):
        self.assertEqual(getsyn.classes_from(wordnet(lexnames=False))["bank"], ["noun.group"])

    def test_written_and_read_beside_the_synonyms(self):
        self.assertEqual(getsyn.lexnames(), {})
        with self.fetch(wordnet()):
            self.assertTrue(getsyn.get(say=lambda m: None))
        with open(getsyn.lex_out(), encoding="utf-8") as f:
            doc = json.load(f)
        self.assertEqual((doc["source"], doc["licence"]), (getsyn.SOURCE, getsyn.LICENCE))
        self.assertEqual(getsyn.lexnames()["ice cream"], ["noun.food"])
        self.assertEqual(sorted(os.listdir(self.tmp.name)), ["lexnames.en.json", "synonyms.en.json"])
        self.assertEqual(getsyn.plan()["download"], 0)

    def test_a_synonym_table_from_before_is_fetched_again_for_the_classes(self):
        with open(getsyn.OUT, "w") as f:
            json.dump({"synonyms": {}}, f)
        self.assertEqual(getsyn.plan()["download"], getsyn.MEASURED[0], "the plan says so")
        with self.fetch(wordnet()):
            self.assertTrue(getsyn.get(say=lambda m: None))
        self.assertEqual(self.fetched, 1)
        self.assertTrue(getsyn.lexnames_installed())

    def test_removed_together(self):
        with self.fetch(wordnet()):
            getsyn.get(say=lambda m: None)
        self.assertTrue(getsyn.remove(say=lambda m: None))
        self.assertEqual(os.listdir(self.tmp.name), [])
        self.assertEqual(getsyn.lexnames(), {})

    def test_discard_takes_a_half_written_table(self):
        with open(getsyn.lex_out() + ".part", "wb") as f:
            f.write(b"x" * 5)
        self.assertEqual(getsyn.discard(), 5)
        self.assertEqual(os.listdir(self.tmp.name), [])


if __name__ == "__main__":
    unittest.main()
