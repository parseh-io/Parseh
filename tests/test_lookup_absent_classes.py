#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""One class of Persian's forms the shipped peel rules did not reach (a0.8.7, forms lane; the dict lane's read of the
forms the own dictionaries still miss, 12-25, gave the example; the forms here are written for the class): a verb with
a preverb joined to it takes no be- in the present (برگردد, never ببرگردد), and its tables list the preverb's stem
(برگرد) but no person of it, so the person's ending comes off after the preverb and leaves a verb's stem.  The new rows
carry class, safe and label, as every row of the file does.

Two more classes the read showed (and, at the end, Hindi's four-letter plural made safe) wait for resolve to ask a rule's pos (it does not: lookup does, through _route_hits):
the glide ی of be- and na- before a stem in a vowel (بیاموزید), which the fold cannot tell from the privative بی‌ before
a noun (بی‌انگیزه), and Turkish's copula after a name's apostrophe (Hindu'ydu), whose name the fold cannot tell from a
common word (Sen'dir is not sen)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import languages  # noqa: E402
import lookup  # noqa: E402


class _Any:
    """The routes to one form: its rule is the first of them whose rule is of the class asked (several rules may reach
    one form: برخیزم is برخیز by the clitic -م too)."""
    def __init__(self, rs):
        self.rs = rs

    def of(self, cls):
        return next((r for r in self.rs if (r.rule or {}).get("class") == cls), self.rs[0])


def routes(code, word):
    out = {}
    for r in lookup._routes(word, languages.get_or_default(code)):
        if r.kind != "surface":
            out.setdefault(r.form, []).append(r)
    return out


class PersianPreverb(unittest.TestCase):
    def test_a_preverb_verbs_present_gives_its_stem(self):
        for form, stem in (("برگردد", "برگرد"), ("بازگردند", "بازگرد"), ("فروریزد", "فروریز"), ("برخیزم", "برخیز"),
                           ("درآییم", "درآی"), ("برگردی", "برگرد")):
            self.assertIn(stem, routes("fa", form), form)      # -م and -ی: the clitic's rule may reach it first

    def test_the_preverb_rows_ask_for_a_verb(self):
        rows = [r for r in lookup.rules(languages.get_or_default("fa"))["affixes"] if r.get("begins") and "بر" in r["begins"]]
        self.assertEqual(sorted(r["suffix"] for r in rows), sorted(["ند", "ید", "یم", "م", "ی", "د"]))
        for r in rows:
            self.assertEqual((r.get("pos"), r.get("class"), r.get("safe")), (["verb"], "verb", False))
            self.assertTrue(r.get("label") and r.get("terminal"))

    def test_only_after_a_preverb(self):
        for form, stem in (("کنید", "کن"), ("خورد", "خور")):           # no preverb: no verb's stem (a copula
            rs = routes("fa", form).get(stem) or []                       # rule may give کن, a noun or nothing)
            self.assertFalse([r for r in rs if "verb" in ((r.rule or {}).get("pos") or ())], form)


class HindiPluralSafe(unittest.TestCase):
    """The coordinator's ruling (12-25): a rule is safe when a read says so.  Hindi's plural -ें with nothing put back and a
    stem of four letters or more read 6 of 6 right where the guard is on (the bilingual dictionary holds the form); with
    three letters, or -ा put back, 2 of 8 were verbs (जातें, दिखें) and those rows stay unsafe."""

    def test_the_four_letter_plural_is_safe_and_comes_first(self):
        rows = [r for r in lookup.rules(languages.get_or_default("hi"))["affixes"] if r.get("suffix") == "ें"]
        self.assertEqual((rows[0].get("add") or "", rows[0].get("min_stem_length"), rows[0].get("safe")), ("", 4, True))
        self.assertTrue(rows[0].get("label"))
        self.assertFalse([r for r in rows[1:] if r.get("safe")])
        got = routes("hi", "मंज़िलें")
        self.assertTrue([r for rs in got.values() for r in rs if (r.rule or {}).get("safe")])
        self.assertFalse([r for rs in routes("hi", "जातें").values() for r in rs if (r.rule or {}).get("safe")])


if __name__ == "__main__":
    unittest.main()
