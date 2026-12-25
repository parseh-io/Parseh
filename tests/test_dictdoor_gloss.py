# SPDX-License-Identifier: GPL-3.0-or-later
"""The Dictionary door glosses an entry's texts as a book is glossed by Parseh (a0.8.7, the coordinator's order of
2026-12-25): each text cut into its sentences and sense groups by the book's own cutting (lib/draft.py: sentences,
_cut_all, lib/chunker.py), then glossing.gloss_units on those chunks; the line is the engine's own (the door sets
no JOINT); the sentence's translation is kept beside its gloss, in the same store as Translate's, for the page to
show above the chunks.  The engine is replaced by a recorder: what is tested is what the door hands it."""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
sys.path.insert(0, HERE)

import dictdoor                         # noqa: E402
import dictdoor_harness                 # noqa: E402
import draft                            # noqa: E402
import glossing                         # noqa: E402
import glosstranslate                   # noqa: E402
import lookup                           # noqa: E402


class GlossLikeABook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="ddg-")
        cls.dicts = os.path.join(cls.tmp, "dict")
        dictdoor_harness.fixture(cls.dicts)
        cls.was = (lookup.DICT_DIR, dictdoor.STORE)
        lookup.DICT_DIR = cls.dicts
        dictdoor.STORE = os.path.join(cls.tmp, "kept")

    @classmethod
    def tearDownClass(cls):
        lookup.DICT_DIR, dictdoor.STORE = cls.was
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def press(self):
        shutil.rmtree(dictdoor.STORE, ignore_errors=True)       # each press on an entry nothing was kept for
        seen = {"units": [], "read": 0, "joint": []}

        def units(code, gloss, us, *a, **k):
            seen["units"] += us
            seen["joint"].append(glossing.JOINT)
            return [{"key": u["key"], "address": u["address"],
                     "chunks": [{"j": c["j"], "fa": c["fa"], "en": "<%s>" % c["fa"]} for c in u["chunks"]],
                     "words": []} for u in us]

        def read(*a, **k):
            seen["read"] += 1
            return {"words": [], "chunks": []}

        e = dictdoor._owndict().entries("fa", "دست")[0]
        with mock.patch.object(glossing, "gloss_units", units), mock.patch.object(glossing, "read_sentence", read), \
                mock.patch.object(glosstranslate, "translator", lambda c, g: "fake"), \
                mock.patch.object(glosstranslate, "translate", lambda c, g, ss, **k: ["T:" + s for s in ss]):
            got = dictdoor.gloss("fa", e["id"], "en")
        return e, got, seen

    def test_the_book_cut_reaches_the_engine(self):
        e, got, seen = self.press()
        texts = [s["text"] for s in dictdoor._sentences(dictdoor._owndict().entry("fa", e["id"]))]
        want = []
        for t in texts:
            subs = draft.sentences(t)
            want += [[c for c in cut] for cut in draft._cut_all(subs, "fa", "phrase")]
        self.assertEqual(len(want), 3, "the fixture's دست: two senses, one example, each one sentence")
        self.assertEqual([[c["fa"] for c in u["chunks"]] for u in seen["units"]], want)
        self.assertEqual(seen["read"], 0, "the door read sentences itself, one word a chunk")
        self.assertTrue(all(c["todo"] for u in seen["units"] for c in u["chunks"]))
        for u in seen["units"]:                 # every chunk a slice of its sentence, as the engine reads it
            for c in u["chunks"]:
                self.assertEqual(u["sentence"][c["span"][0]:c["span"][1]], c["fa"])

    def test_the_line_is_the_engines(self):
        _e, _got, seen = self.press()
        self.assertEqual(set(seen["joint"]), {glossing.JOINT})

    def test_the_translation_is_kept_for_above_the_chunks(self):
        e, got, _seen = self.press()
        self.assertTrue(got["translation"], "the gloss came back without the sentences' translation")
        some = next(iter(got["translation"].values()))
        self.assertTrue(some["text"].startswith("T:"))
        self.assertEqual(some["by"]["id"], "fake")
        kept = dictdoor._read("fa", e["id"])
        self.assertEqual(set(kept["translation"]["en"]), set(kept["gloss"]["en"]))


if __name__ == "__main__":
    unittest.main()
