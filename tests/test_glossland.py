#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Parseh's own glosses land through the LLM's rules (lib/glossland.py, docs/glossing.md "Landing").

    python3 -m unittest discover -s tests -p test_glossland.py

On every fixture edition and video, as tests/test_glossregion.py does for an LLM's answer: a glossed chunk has its
gloss deleted, the region round it is read as the chooser receives it (every sentence whole, each chunk's span in it,
what is to do), a stand-in chooser answers the deleted gloss for the chunks to do, and the files are then the files
they were, BYTE FOR BYTE.  Every fixture is copied first.  Standard library only.
"""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (os.path.join(ROOT, "lib"), os.path.join(ROOT, "youtube", "lib"), os.path.join(ROOT, "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import glossland                  # noqa: E402
import test_glossregion as T      # noqa: E402


class Landing(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.td = td.name

    def check_region(self, units, L):
        for u in units:
            self.assertEqual(u["sentence"], L.word_sep.join(c["fa"] for c in u["chunks"]))
            for c in u["chunks"]:
                s, e = c["span"]
                self.assertEqual(u["sentence"][s:e], c["fa"])

    def chooser(self, units, old, where):
        """The deleted gloss for the one chunk to do: what a chooser that knew would answer."""
        out = []
        for u in units:
            chunks = []
            for c in u["chunks"]:
                d = {"fa": c["fa"]}
                if c["todo"]:
                    self.assertEqual((u["key"], c["j"]), where, "only the deleted chunk is to do")
                    d.update(old)
                chunks.append(d)
            out.append(dict(u["address"], chunks=chunks))
        return out

    def test_a_book(self):
        for bj in T.BOOKS:
            with self.subTest(os.path.relpath(os.path.dirname(bj), T.FIX)):
                b = T.Book(self, bj)
                b.delete()
                units = glossland.region("book", b.d, b.first, b.last)
                self.check_region(units, b.L)
                (key,) = [u["key"] for u in units for c in u["chunks"] if c["todo"]]
                j = next(c["j"] for u in units for c in u["chunks"] if c["todo"])
                r = glossland.land("book", b.d, b.first, b.last, self.chooser(units, b.old, (key, j)))
                self.assertEqual((r["written"], r["dropped"], r["kept"]), ([b.n], [], []), r)
                self.assertEqual(T.snap(b.d), b.before, "the book is itself byte for byte")

    def test_a_video(self):
        for vj in T.VIDEOS:
            with self.subTest(os.path.relpath(os.path.dirname(vj), T.FIX)):
                v = T.Video(self, vj)
                v.delete()
                units = glossland.region("video", v.d, v.frm, v.to)
                self.check_region(units, v.L)
                self.assertTrue(all("start" in u["address"] for u in units))
                r = glossland.land("video", v.d, v.frm, v.to, self.chooser(units, v.old, (v.i, v.k)))
                self.assertEqual((r["written"], r["dropped"], r["kept"]), ([[v.i, v.k]], [], []), r)
                self.assertEqual(T.snap(v.d), v.before, "the video is itself byte for byte")

    def test_the_answer_is_the_llms_form(self):
        text = glossland.answer("video", [{"i": 3, "start": 1.5, "chunks": [{"fa": "x", "en": "y"}]}])
        self.assertTrue(text.startswith("```json\n") and text.endswith("\n```"))
        self.assertEqual(T.GR.json_blocks(text), [{"captions": [{"i": 3, "start": 1.5,
                                                                 "chunks": [{"fa": "x", "en": "y"}]}]}])
        with self.assertRaises(ValueError):
            glossland.answer("video", [{"i": 3, "chunks": [{"fa": "x", "note": "no"}]}])


if __name__ == "__main__":
    unittest.main()
