#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""lookup._routes takes affix rules in strictly rising "slot" (a0.8.7, forms lane): a word is peeled from the
outside in, so a case ending never comes off after another case ending (Turkish takuya: -ya then -u gave «tak»).
A rule set with no slot is peeled as before."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import lookup  # noqa: E402


class L:
    key = code = "xx"
    _strip_re = None
    script = ""


TR = {"max_peel": 3, "affixes": [
    {"suffix": "ya", "add": "", "note": "dative -ya", "class": "case", "slot": 2},
    {"suffix": "u", "add": "", "note": "accusative -u", "class": "case", "slot": 2},
    {"suffix": "nu", "add": "", "note": "accusative -nu", "class": "case", "slot": 2},
    {"suffix": "su", "add": "", "note": "his -su", "class": "possessive", "slot": 3},
    {"suffix": "lar", "add": "", "note": "plural -lar", "class": "plural", "slot": 4},
    {"suffix": "dı", "add": "", "note": "was -dı", "class": "copula", "slot": 1}]}


def forms(word, spec):
    with mock.patch.object(lookup, "rules", lambda _L: spec):
        return [r.form for r in lookup._routes(word, L)]


class Slot(unittest.TestCase):
    def test_a_case_never_after_a_case(self):           # takuya -> tak (-ya, then -u)
        got = forms("takuya", TR)
        self.assertIn("taku", got)
        self.assertNotIn("tak", got)

    def test_inward_in_rising_slot(self):               # kolları-nu? the possessive inside the case, the plural inside
        got = forms("adamlarsunu", TR)
        self.assertEqual(got[:1], ["adamlarsunu"])
        self.assertIn("adamlarsu", got)                 # the case off
        self.assertIn("adamlar", got)                   # then the possessive
        self.assertIn("adam", got)                      # then the plural
        self.assertNotIn("adamlars", got)               # never a second case (-u) after -nu

    def test_outside_first_only(self):                  # a copula outside a case: evdeydı-like
        got = forms("taksudı", TR)
        self.assertIn("taksu", got)
        self.assertIn("tak", got)
        self.assertNotIn("taksudı"[:-2] + "x", got)
        self.assertEqual(forms("takdısu", TR).count("takdı"), 1)
        self.assertNotIn("tak", forms("takdısu", TR))   # the copula inside the possessive: never

    def test_no_slot_peels_as_before(self):             # rules without a slot: any order, as today
        bare = {"max_peel": 3, "affixes": [{k: v for k, v in r.items() if k not in ("slot", "class")}
                                          for r in TR["affixes"]]}
        self.assertIn("tak", forms("takuya", bare))


if __name__ == "__main__":
    unittest.main()
