# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/glossquality.py (a0.8.7, part D): the measure said only where a row exists, and the default way from it.
The shipped file has no rows until integration; these tests read tests/fixtures/glossquality.json."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import glossquality  # noqa: E402

FIXTURE = os.path.join(HERE, "fixtures", "glossquality.json")


class Shipped(unittest.TestCase):
    def test_the_shipped_file_has_no_rows_until_integration_and_changes_nothing(self):
        with open(glossquality.FILE, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["rows"], [])
        self.assertEqual(glossquality.way("fa", "en", ["dictionary", "analyzer", "translator"]), "llm")
        self.assertIsNone(glossquality.reached("fa", "en", ["dictionary"]))


class Fixture(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(glossquality, "FILE", FIXTURE)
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


if __name__ == "__main__":
    unittest.main()
