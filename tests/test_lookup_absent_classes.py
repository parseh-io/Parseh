#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Classes of a language's forms the shipped peel rules did not reach (a0.8.7, forms lane; the dict lane's read of the
forms the own dictionaries still miss, 12-25, gave one example of each; the forms here are written for the classes):

- Persian, a verb with a preverb joined to it takes no be- in the present (برگردد, never ببرگردد), and its tables list
  the preverb's stem (برگرد) but no person of it: the person's ending off after the preverb, a verb only (برآیند is
  never برای).
- Persian, the subjunctive be- and the negative na- before a stem that begins with a vowel: the glide ی is written
  (بیاموزم, نیفتد) and the present form is آموزم, افتد.  A verb only, nothing taken off before it: the fold drops the
  ZWNJ of the privative بی‌ (بی‌انگیزه), which only the verb's part of speech tells apart -- resolve asks it since the dict
  lane's 16600fc0.
- Turkish, a name's apostrophe followed by the copula or a tense ending (Ankara'ydı, Paris'ti, İstanbul'daydı,
  Kemal'dir): the name, asking a proper noun (pos name), so Sen'dir is never the pronoun sen.

And Hindi's plural -ें with nothing put back and a stem of five characters or more (a nuqta counts), made safe by a read."""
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


class PersianGlide(unittest.TestCase):
    def test_be_and_na_before_a_vowel_give_the_present_form(self):
        for form, present in (("بیاموزم", "آموزم"), ("بیازمایید", "آزمایید"), ("بیندازم", "اندازم"),
                              ("نیاموزد", "آموزد"), ("نیندازید", "اندازید"), ("بیفتد", "افتد")):
            got = routes("fa", form)
            self.assertIn(present, got, form)
            rule = _Any(got[present]).of("verb").rule
            self.assertEqual((rule.get("pos"), rule.get("class"), rule.get("safe")), (["verb"], "verb", False), form)
            self.assertTrue(rule.get("surface_only") and rule.get("label"), form)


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


class TurkishNameCopula(unittest.TestCase):
    def test_the_copula_after_a_names_apostrophe_gives_the_name(self):
        for form, name in (("Ankara'ydı", "Ankara"), ("Paris'ti", "Paris"), ("İstanbul'daydı", "İstanbul"),
                           ("Ali'ymiş", "Ali"), ("Kemal'dir", "Kemal"), ("Ayşe'yse", "Ayşe"), ("Tom’du", "Tom"),
                           ("Ahmet'tir", "Ahmet"), ("Londra'daymış", "Londra")):
            got = routes("tr", form)
            self.assertIn(name, got, form)
            rule = _Any(got[name]).of("name").rule
            self.assertEqual((rule.get("class"), rule.get("safe"), rule.get("pos")), ("name", True, ["name"]), form)
            self.assertTrue(rule.get("terminal") and rule.get("label"), form)

    def test_no_apostrophe_no_name(self):
        for form in ("kapıydı", "evdeydi"):
            self.assertFalse([r for rs in routes("tr", form).values() for r in rs if (r.rule or {}).get("class") == "name"],
                             form)


class HindiPluralSafe(unittest.TestCase):
    """The coordinator's ruling (12-25): a rule is safe when a read says so.  Hindi's plural -ें with nothing put back and a
    stem of four letters or more read 6 of 6 right where the guard is on (the bilingual dictionary holds the form); with
    three letters, or -ा put back, 2 of 8 were verbs (जातें, दिखें) and those rows stay unsafe."""

    def test_the_five_character_plural_is_safe_and_comes_first(self):
        rows = [r for r in lookup.rules(languages.get_or_default("hi"))["affixes"] if r.get("suffix") == "ें"]
        self.assertEqual((rows[0].get("add") or "", rows[0].get("min_stem_length"), rows[0].get("safe")), ("", 5, True))
        self.assertTrue(rows[0].get("label"))
        self.assertFalse([r for r in rows[1:] if r.get("safe")])
        got = routes("hi", "मंज़िलें")
        self.assertTrue([r for rs in got.values() for r in rs if (r.rule or {}).get("safe")])
        for verb in ("जातें", "ज़ातें", "दिखें", "रहें"):    # a verb's -ें, and जातें by the nuqta the dictionary writes (ज़ात)
            self.assertFalse([r for rs in routes("hi", verb).values() for r in rs if (r.rule or {}).get("safe")], verb)
        for form in ("दराज़ें", "आवाज़ें", "फ़िल्में"):     # a stem of four letters written with its nuqta is five characters
            self.assertTrue([r for rs in routes("hi", form).values() for r in rs if (r.rule or {}).get("safe")], form)


if __name__ == "__main__":
    unittest.main()
