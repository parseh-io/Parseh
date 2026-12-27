#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/langfile.py: a fault in a language's data file costs that fault alone, and is said (the server's log,
`newlang.py --check`).  Before (a0.8.7, 12-27) an invalid lookup.json made one lookup empty without a word and the
other raise, and one row of glosspairs.json without `pair` put every pair on the old line."""
import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

import glossing
import langfile
import lookup
import newlang
import resolve


class AFaultCostsItself(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        self.lang = os.path.join(self.root, "lang")
        shutil.copytree(os.path.join(langfile.LIB, "lang"), self.lang)
        for n in ("glosspairs.json", "letters.json"):
            shutil.copy(os.path.join(langfile.LIB, n), self.root)
        self.err = io.StringIO()
        for p in (mock.patch.object(lookup, "LANG_DIR", self.lang), mock.patch.object(resolve, "HERE", self.root),
                  mock.patch.object(glossing, "PAIRS_FILE", os.path.join(self.root, "glosspairs.json")),
                  mock.patch.dict(lookup._RULES, clear=True), mock.patch.dict(resolve._RESOLVE, clear=True),
                  mock.patch.dict(resolve._POINTERS, clear=True), mock.patch.dict(resolve._DERIVED, clear=True),
                  mock.patch.dict(glossing._PAIRS, clear=True), mock.patch.object(langfile, "_SAID", set()),
                  contextlib.redirect_stderr(self.err)):
            p.__enter__()
            self.addCleanup(p.__exit__, None, None, None)

    def edit(self, name, change):
        p = os.path.join(self.root, name)
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        change(d)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)

    def said(self, *parts):
        lines = self.err.getvalue().splitlines()
        self.assertEqual(len(lines), 1, lines)
        for x in parts:
            self.assertIn(x, lines[0])

    def test_a_file_that_is_no_json_leaves_the_language_without_it(self):
        with open(os.path.join(self.lang, "tr.lookup.json"), "a") as f:
            f.write("}")
        self.assertEqual(lookup.rules("tr")["affixes"], [])
        self.assertEqual(resolve.rules("tr"), {})
        self.assertEqual((resolve.pointers("tr"), resolve.derived("tr")), ([], []))
        self.assertTrue(lookup.rules("it")["affixes"], "another language keeps its own")
        self.said("tr.lookup.json", "cannot be read")

    def test_one_bad_row_of_the_rules_is_left_out_alone(self):
        whole = len(lookup.rules("tr")["affixes"])
        lookup._RULES.clear()
        self.edit("lang/tr.lookup.json", lambda d: d["affixes"].insert(3, {"suffx": "x", "note": "a typing slip"}))
        self.assertEqual(len(lookup.rules("tr")["affixes"]), whole)
        self.said("row 4 of `affixes`", "neither `suffix` nor `prefix`")

    def test_one_bad_pointer_is_left_out_alone(self):
        whole = len(resolve.pointers("tr"))
        self.assertTrue(whole)
        resolve._POINTERS.clear()
        self.edit("lang/tr.lookup.json", lambda d: d["pointers"].insert(0, {"pattern": "(", "why": "x"}))
        self.assertEqual(len(resolve.pointers("tr")), whole)
        self.said("row 1 of `pointers`", "no regular expression")

    def test_one_bad_pair_costs_no_other_pair_its_line(self):
        whole = dict(glossing._pair_rows())
        glossing._PAIRS.clear()
        self.edit("glosspairs.json", lambda d: d["rows"].insert(1, {"joint": True}))
        self.assertEqual(glossing._pair_rows(), whole)
        self.said("glosspairs.json", "row 2 of `rows`", "no `pair`")

    def test_the_check_names_each_fault_and_ours_have_none(self):
        self.assertEqual(langfile.faults(), [])
        self.edit("glosspairs.json", lambda d: d["rows"].append({"joint": True}))
        with open(os.path.join(self.lang, "fa.chunk.json"), "a") as f:
            f.write("}")
        got = langfile.faults(self.root)
        self.assertEqual(len(got), 2, got)
        out = io.StringIO()
        with mock.patch.object(langfile, "faults", lambda: got), contextlib.redirect_stdout(out):
            self.assertEqual(newlang.check(), 1)
        for g in got:
            self.assertIn("MISSING  " + g, out.getvalue())


if __name__ == "__main__":
    unittest.main()
