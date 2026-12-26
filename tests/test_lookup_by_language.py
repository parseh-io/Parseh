# SPDX-License-Identifier: GPL-3.0-or-later
"""THE LOOKUP, LANGUAGE BY LANGUAGE (a0.8.7, docs/lookup-by-language.md): every language of lib/languages.json has a
record (tools/lookup/state/<code>.record.json) that says what is on, the measures that WERE made (each with its set,
date and commit, and its counts), the mends since, the causes still open with an example, and what to do next.
A language whose row turns the new lookup on by default ("new_lookup": true) must have, in its record, a count of
what is LOST (tools/lookup/lost.py, the 2,000 forms at the door: a form left with no answer OR a headword the
established lookup gives that the new one does not; and --page, a dictionary's entry the established page showed
that the new one does not) at 0, or every loss named fair by its class, with the analyzer installed AND absent
(a row "with analyzer" is held to it only where the analyzer is installed), and a four-way read (tools/lookup/fourway.py: 60 words of prose, each answered on the reader's path and
the Dictionary door's, under the established lookup and the new) that passes THE RULE OF 12-25 in each path: the new
lookup's strict wrong does not rise against the established one's, and among the answers that differ, better >= 2x
worse (a path where nothing differs passes).  Its word: "complete" under 3 strict wrong of 60 in both paths, else
"the default, with open causes", the causes in the record.  Reads the files; runs nothing."""


def path_passes(p):
    """The rule of 12-25 for one path of a four-way read."""
    return p["new_wrong"] <= p["established_wrong"] and (p["differ"] == 0 or p["better"] >= 2 * p["worse"])
import json
import os
import unittest

# a row's "new_lookup": true (on), "with analyzer" (on only where the language's analyzer is installed: the
# coordinator's ruling of 12-26, a language whose new lookup is weaker without its analyzer), else off
DEFAULT = {True: "on", "with analyzer": "with analyzer"}
ON = (True, "with analyzer")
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
            self.assertEqual(r["default"], DEFAULT.get(row.get("new_lookup"), "off"), code)
            for k in ("choice", "rule", "next"):
                self.assertTrue(r.get(k), (code, k))

    def test_no_measure_is_claimed_that_was_not_made(self):
        for code in self.rows:
            for m in record(code)["measures"]:
                for k in ("what", "date", "commit"):
                    self.assertTrue(m.get(k), (code, k, m))
                if "paths" in m:            # a four-way read
                    self.assertGreaterEqual(m["items"], 60, code)
                    for name in ("reader", "door"):
                        p = m["paths"][name]
                        self.assertEqual(p["better"] + p["same"] + p["worse"], p["differ"], (code, name))
                        self.assertLessEqual(max(p["new_wrong"], p["established_wrong"], p["differ"]), m["items"])
                        self.assertEqual(p["passes"], path_passes(p), (code, name))
                    ok = all(m["paths"][x]["passes"] for x in ("reader", "door"))
                    self.assertEqual(m["passes"], ok, code)
                    complete = ok and all(m["paths"][x]["new_wrong"] < 3 for x in ("reader", "door"))
                    self.assertEqual(m["word"], ("complete" if complete else "the default, with open causes")
                                     if ok else "off", code)
                    self.assertTrue(m.get("seed") and m.get("set") and m.get("checked"), code)
                elif "seed" in m:
                    self.assertGreater(m["items"], 0, code)
                    self.assertEqual(m["wrong"] + m["right"] + m["unsure"], m["items"], code)
                    self.assertEqual(m["passes"], m["wrong"] * 20 < m["items"] and m["items"] >= 60, code)
                    self.assertTrue(m.get("when") and m.get("checked"), code)
                elif m.get("tool") == "tools/lookup/lost.py":
                    self.assertTrue(m.get("set") and m.get("dictionaries"), code)
                    self.assertLessEqual(m["lost"], m["answered"], code)
                    self.assertLessEqual(m["answered"], m["forms"], code)
                    self.assertEqual(len(m.get("fair") or ()), m["lost"] - m["unfair"], code)
                else:                       # a reach: "lost" was never counted there (left without an answer only)
                    self.assertTrue(m.get("set") and m.get("dictionaries"), code)
                    self.assertNotIn("lost", m, code)
                    self.assertLessEqual(m["gained"] + m["left_without_answer"] + m["other"], m["changed"], code)
            for m in record(code)["mends"]:
                self.assertTrue(m.get("commit") and m.get("measured"), (code, m))
            for o in record(code)["open"]:
                self.assertTrue(o.get("cause") and o.get("example"), (code, o))

    def test_a_language_on_by_default_has_a_passing_measure(self):
        for code, row in self.rows.items():
            if row.get("new_lookup") not in ON:
                continue
            r = record(code)
            ms = r["measures"]
            four = [m for m in ms if "paths" in m]
            self.assertTrue(four and four[-1]["passes"], code)          # the latest four-way read decides
            lost = [m for m in ms if m.get("tool") == "tools/lookup/lost.py"]
            self.assertTrue(lost and lost[-1]["unfair"] == 0 or row.get("new_lookup") == "with analyzer", code)
            # IN BOTH STATES (the coordinator's ruling of 12-26): lost.py per headword and per dictionary (--page),
            # with the analyzer installed and with it absent, each its latest; nothing lost but what is named fair --
            # except, for a row on only where its analyzer is installed, with it absent (why the row says so)
            for state in ("installed", "absent"):
                for page in (False, True):
                    got = [m for m in lost if m.get("analyzer", "installed") == state and bool(m.get("page")) == page]
                    self.assertTrue(got, (code, state, page))
                    if state == "installed" or row.get("new_lookup") is True:
                        self.assertEqual(got[-1]["unfair"], 0, (code, state, page))
            if four[-1]["word"] != "complete":
                self.assertTrue(r["open"], code)                         # the causes, named

    def test_every_language_with_a_dictionary_has_its_loss_counted(self):
        for code in self.rows:
            ms = record(code)["measures"]
            if any("changed" in m for m in ms):
                self.assertTrue(any(m.get("tool") == "tools/lookup/lost.py" for m in ms), code)

    def test_a_language_that_fails_the_rule_stays_off(self):
        for code, row in self.rows.items():
            four = [m for m in record(code)["measures"] if "paths" in m]
            if four and not four[-1]["passes"]:
                self.assertNotIn(row.get("new_lookup"), ON, code)


if __name__ == "__main__":
    unittest.main()
