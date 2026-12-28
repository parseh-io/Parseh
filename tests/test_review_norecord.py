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

    def write(self, doubts, line=False):
        doc = {"v": 1, "chapters": {}, "chunks": {}}
        for (u, c), d in zip(self.chunks, doubts):
            doc["chunks"]["%s#%s" % (u["key"], c["j"])] = dict(D.record(c, d), **({"en": c["vals"]["en"]} if line else {}))
        with open(os.path.join(self.d, glossjob.RECORD), "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False)

    def rows(self, joint):
        return mock.patch.object(glossing, "_pair_rows", lambda: {"fa-en": {"pair": "fa-en", "joint": joint}})

    def test_glossed_on_the_old_line_says_nothing_was_recorded(self):
        # the old line: no doubt at all, or the division's "fell back" (which the review never reads)
        self.write([None, D.doubt(joint="fell back"), None], line=True)
        with self.rows(True):
            got = glossreview.line_said("book", self.d)
            sel = glossreview.select("book", self.d, count=10)
        self.assertEqual(sel["doubtful"], 0)
        self.assertEqual(got, {"recorded": 0, "own": 3, "pair_joint": True, "pair_doubt": False, "pair_key": "fa-en"})

    def test_glosses_parseh_did_not_write_are_said_so(self):
        # a video an AI assistant glossed was told its meanings came from the dictionaries alone (the Android app, 12-27)
        with self.rows(True):
            self.assertEqual(glossreview.line_said("book", self.d)["own"], 0, "no record at all")
            self.write([None, None], line=True)
            u, c = self.chunks[0]
            path = os.path.join(self.d, glossjob.RECORD)
            doc = json.load(open(path, encoding="utf-8"))
            doc["chunks"]["%s#%s" % (u["key"], c["j"])]["en"] = "a line somebody wrote over it"
            with open(path, "w", encoding="utf-8") as f:
                json.dump(doc, f)
            self.assertEqual(glossreview.line_said("book", self.d)["own"], 1)
        with open(os.path.join(ROOT, "lib", "glossreview.js"), encoding="utf-8") as f:
            self.assertIn("if (!st.own && !st.older) {", f.read())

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

    def test_a_pair_kept_on_the_old_line_records_what_that_line_knows(self):
        import glossdoubt
        kinds = glossing._pair_rows()["en-it"]["doubt"]
        self.assertEqual({p for p, r in glossing._pair_rows().items() if r and not r["joint"] and not r.get("doubt")}, set())
        self.assertLessEqual(set(kinds), set(glossing.OLD_DOUBT))
        words = [{"lemma": "fond"}, {"lemma": "xyz", "unread": True}]

        def stored(en_from, why, weak=False, mine=(0, 1), tl=""):
            return glossing.doubt_stored(glossing._old_doubt(kinds, words, mine, en_from, {"why": why}, weak, tl), mine)
        sure = stored("span", {})
        refused = stored("composed", {"much shorter": 1, "nothing of the chunk found": 1}, mine=(0,))
        unfound = stored("composed", {"nothing of the chunk found": 2}, tl="Era affezionato.")
        thin = stored("span", {}, weak=True)
        self.assertEqual(sure, {"dv": 1, "old": {"refused": False, "unfound": False, "left": [], "thin": False},
                                "page": ["unfound", "left"]})
        self.assertEqual((unfound["old"]["left"], unfound["tl"]), (["xyz"], {"translator": "Era affezionato."}))
        said = lambda d: glossdoubt.reasons(d, None)
        S = glossdoubt.SAY
        self.assertEqual([said(d) for d in (sure, refused, unfound, thin)],
                         [[], [], [S["unfound"], S["left"]], []], "the page: only the kinds the row sets true")
        self.write([sure, refused, unfound, thin])
        with mock.patch.object(glossing, "_pair_rows", lambda: {"fa-en": {"joint": False, "doubt": kinds}}):
            got = glossreview.line_said("book", self.d)
            sel = glossreview.select("book", self.d, count=10, level="odd")
            low = glossreview.select("book", self.d, count=10)
        self.assertEqual((got["recorded"], got["pair_doubt"]), (4, True))
        self.assertEqual([[k for k, _w in c["why"]] for c in sel["chunks"]], [["refused"], ["unfound", "left"], ["thin"]],
                         "in the text's order")
        # the first level is what the page marks; the kinds it does not mark are a smaller sign, the second level's
        self.assertEqual([[k for k, _w in c["why"]] for c in low["chunks"]], [["unfound", "left"]])
        self.assertEqual((sel["marked"], sel["doubtful"]), (len(glossdoubt.marks("book", self.d)["chunks"]), 3))
        self.assertEqual(sel["marked"], 1)

    def test_the_dialog_says_which(self):
        with open(os.path.join(ROOT, "lib", "glossreview.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn("if (st.glossed && !st.marked && st.recorded === 0) main.appendChild(noRecord(st));", js)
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
