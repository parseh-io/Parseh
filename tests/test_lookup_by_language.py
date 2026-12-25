# SPDX-License-Identifier: GPL-3.0-or-later
"""THE LOOKUP, LANGUAGE BY LANGUAGE (a0.8.7, docs/lookup-by-language.md): every language of lib/languages.json has a
record (tools/lookup/state/<code>.record.json) that says what is on, the measures that WERE made (each with its set,
date and commit, and its counts), the mends since, the causes still open with an example, and what to do next.
A language whose row turns the new lookup on by default ("new_lookup": true) must have, in its record, a read of at
least 60 under 1 in 20 wrong and a reach with nothing lost.  Reads the files; runs nothing."""
import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
STATE = os.path.join(ROOT, "tools", "lookup", "state")


def record(code):
    with open(os.path.join(STATE, "%s.record.json" % code), encoding="utf-8") as fh:
        return json.load(fh)


class EveryLanguageHasARecord(unittest.TestCase):

    def setUp(self):
        with open(os.path.join(ROOT, "lib", "languages.json"), encoding="utf-8") as fh:
            d = json.load(fh)
        self.rows = {k: v for k, v in d.items() if not k.startswith("_")}

    def test_a_record_for_every_language_and_its_default_as_the_row_says(self):
        for code, row in self.rows.items():
            self.assertTrue(os.path.exists(os.path.join(STATE, "%s.record.json" % code)), code)
            r = record(code)
            self.assertEqual(r["code"], code)
            self.assertEqual(r["default"], "on" if row.get("new_lookup") is True else "off", code)
            for k in ("choice", "rule", "next"):
                self.assertTrue(r.get(k), (code, k))

    def test_no_measure_is_claimed_that_was_not_made(self):
        for code in self.rows:
            for m in record(code)["measures"]:
                for k in ("what", "date", "commit"):
                    self.assertTrue(m.get(k), (code, k, m))
                if "seed" in m:
                    self.assertGreater(m["items"], 0, code)
                    self.assertEqual(m["wrong"] + m["right"] + m["unsure"], m["items"], code)
                    self.assertEqual(m["passes"], m["wrong"] * 20 < m["items"] and m["items"] >= 60, code)
                    self.assertTrue(m.get("when") and m.get("checked"), code)
                else:
                    self.assertTrue(m.get("set") and m.get("dictionaries"), code)
                    self.assertLessEqual(m["gained"] + m["lost"] + m["other"], m["changed"], code)
            for m in record(code)["mends"]:
                self.assertTrue(m.get("commit") and m.get("measured"), (code, m))
            for o in record(code)["open"]:
                self.assertTrue(o.get("cause") and o.get("example"), (code, o))

    def test_a_language_on_by_default_has_a_passing_measure(self):
        for code, row in self.rows.items():
            if row.get("new_lookup") is not True:
                continue
            ms = record(code)["measures"]
            self.assertTrue(any(m.get("passes") for m in ms if "seed" in m), code)
            self.assertTrue(any(m.get("lost") == 0 for m in ms if "seed" not in m), code)


if __name__ == "__main__":
    unittest.main()
