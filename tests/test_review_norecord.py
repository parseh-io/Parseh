# SPDX-License-Identifier: GPL-3.0-or-later
"""NOTHING RECORDED IS NOT NOTHING DOUBTFUL (a0.8.7, lib/glossreview.py line_said, lib/glossreview.js): the old line
keeps no doubt, so a text glossed on it gives the review nothing and the quiet mark nothing.  The review's state says
how many glossed chunks hold a doubt the joint line kept, and whether the pair's row has the joint line at all, so the
dialog says which: glossed on the line that keeps none (and the way to the pair's parts), or a pair Parseh records no
doubt for yet.

    python3 -m unittest discover -s tests -p test_review_norecord.py

SET-UP: no dictionary, analyzer or model; a scratch copy of the Persian fixture book, glossing.json written in the
stored doubt's form (test_glossdoubt's records); lib/glosspairs.json's rows stood in for.  Standard library only.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import glossing                   # noqa: E402
import glossjob                   # noqa: E402
import glossland                  # noqa: E402
import glossreview                # noqa: E402
import test_glossdoubt as D       # noqa: E402


class LineSaid(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="parseh-norecord-")
        self.addCleanup(shutil.rmtree, self.td, True)
        self.d = os.path.join(self.td, "mini-fa")
        shutil.copytree(D.FA, self.d, ignore=shutil.ignore_patterns("reader", "*.pdf", "*.aux", "*.log", "*.toc"))
        first, last = glossjob.whole("book", self.d)
        _ctx, units = glossland._units("book", self.d, first, last)
        self.chunks = [(u, c) for u in units for c in u["chunks"] if c["fa"].strip() and c["vals"]["en"].strip()]

    def write(self, doubts):
        doc = {"v": 1, "chapters": {}, "chunks": {}}
        for (u, c), d in zip(self.chunks, doubts):
            doc["chunks"]["%s#%s" % (u["key"], c["j"])] = D.record(c, d)
        with open(os.path.join(self.d, glossjob.RECORD), "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False)

    def rows(self, joint):
        return mock.patch.object(glossing, "_pair_rows", lambda: {"fa-en": {"pair": "fa-en", "joint": joint}})

    def test_glossed_on_the_old_line_says_nothing_was_recorded(self):
        # the old line: no doubt at all, or the division's "fell back" (which the review never reads)
        self.write([None, D.doubt(joint="fell back"), None])
        with self.rows(True):
            got = glossreview.line_said("book", self.d)
            sel = glossreview.select("book", self.d, count=10)
        self.assertEqual(sel["doubtful"], 0)
        self.assertEqual(got, {"recorded": 0, "pair_joint": True, "pair_key": "fa-en"})

    def test_a_pair_kept_on_the_old_line_by_measure(self):
        self.write([None, None])
        with self.rows(False):
            self.assertEqual(glossreview.line_said("book", self.d)["pair_joint"], False)
        with mock.patch.object(glossing, "_pair_rows", lambda: {}):
            self.assertEqual(glossreview.line_said("book", self.d)["pair_joint"], False, "a pair with no row")

    def test_the_joint_line_s_doubts_are_counted_sure_or_not(self):
        # a sure gloss the joint line kept is recorded (nothing to review, but the line keeps doubts here)
        self.write([D.doubt(strength=0.95), D.doubt(silent=True), None])
        with self.rows(True):
            self.assertEqual(glossreview.line_said("book", self.d)["recorded"], 2)

    def test_the_dialog_says_which(self):
        with open(os.path.join(ROOT, "lib", "glossreview.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn("if (st.glossed && !st.doubtful && st.recorded === 0) main.appendChild(noRecord(st));", js)
        self.assertIn("Parseh records no doubt for this pair yet", js)
        self.assertIn("glossed with each meaning taken from the dictionaries alone", js)
        # said as what happens, never by the engine's names for its ways (the coordinator, 2026-12-26)
        self.assertNotRegex(js.split("function noRecord", 1)[1].split("return p;\n    }", 2)[0] + "",
                            r"\b(old|new|joint) line\b|on the line that")
        self.assertIn("'/settings/reading-help/#glossing-'", js)
        with open(os.path.join(ROOT, "serve.py"), encoding="utf-8") as f:
            self.assertIn("**glossreview.line_said(surface, where, part=part)", f.read())


if __name__ == "__main__":
    unittest.main()
