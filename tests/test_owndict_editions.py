# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.7, the local-glossing brief B, second turn: the editions after Persian, Turkish and Italian, each read by
its recipe (lib/lang/<code>.ownwiki.json) or from kaikki's extract.  The pages are as the editions write them,
copied from the dumps of 2026-12-01 and cut short."""
import json
import os
import sqlite3
import sys
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import owndict                                                 # noqa: E402
from test_owndict import Own, dump                             # noqa: E402

AR_KATABA = """== {{اللغة|عربية}} ==
{{صندوق معلومات فعل|L12100}}
=== المعاني ===
'''كَتَبَ''' فعل (المضارع [[يَكْتُب]] والمصدر [[كَتْب]] و[[كِتَاب]] و[[كِتَابَة]])
# [[خَطَّ]] الكلام. {{متعد}}
# كتَبَ الله شيئا على فلان: أي قدَّره له أو عليه أو أوجبه على الناس.
# سجّل له.
#: كتب الأب البيت لابنه.
=== التصريفات ===
{{تصريف|جذر=كتب|وزن=فعَل يفعُل}}
=== الترجمات ===
{{ترجمات|خط الكلام}}
* {{en}} {{t+|en|write}}
"""
AR_YAKTUBUNA = """== {{اللغة|عربية}} ==
{{صيغة فعل|جذر=كتب|وزن=فعَل يفعُل}}"""
AR_LOST = """== {{اللغة|عربية}} ==
{{صيغة فعل|جذر=حظر|وزن=افتعل}}"""
AR_BARE = """== {{اللغة|عربية}} ==
{{توضيح}}
هل كنت تقصد؟
* [[كَتَبَ]] ({{نصر}})
* [[كُتُب]] (جَمْعُ تَكْسِيرٍ لِ[[كِتَاب]])"""
AR_GHADIBA = """== {{اللغة|عربية}} ==
=== المعاني ===
'''غَضِبَ''' {{فعِل يفعَل}}.
# [[سَخِطَ]] عليه. {{لازم}} (يتعدى بعلى)
#: غضب الأب على ابنه.
=== المرادفات ===
* [[سَخِطَ]]، [[حَنِقَ]]
=== الأضداد ===
* [[رَضِيَ]]
"""
AR_KHUTTAR = """== {{اللغة|عربية}} ==
# {{تكسير|خَاطِر}} بمعنى الذي يأتي بعد غيبة.
# في {{عراقية}}: {{تكسير|خَاطِر}} بمعنى ال[[زُوَّار]] وال[[ضُيُوف]].
"""
AR_ENGLISH_TERM = """=== الكلمة ===
'''digitized'''
=== اللغة [[عربية|العربية]] ===
# ترقيم
"""
AR_QASALA = """== {{اللغة|عربية}} ==
{{صندوق معلومات فعل|L1491400}}
=== المعاني ===
'''قَصَلَ''' {{ضرب}}
{{معجمية|L1491400|معاني}}
=== النطق ===
* {{أصد-عر|قَصَلَ}}
=== التصريفات ===
{{تصريف|جذر=قصل|وزن=فعَل يفعِل}}"""
AR_YAQSILU = """== {{اللغة|عربية}} ==
{{صيغة فعل|جذر=قصل|وزن=فعَل يفعِل}}"""
AR_PAGES = [("قَصَلَ", AR_QASALA), ("يَقْصِلُ", AR_YAQSILU), ("كَتَبَ", AR_KATABA), ("يَكْتُبُونَ", AR_YAKTUBUNA), ("اِحْتَظَرْنَ", AR_LOST), ("كتب", AR_BARE),
            ("غَضِبَ", AR_GHADIBA), ("خُطَّار", AR_KHUTTAR), ("digitized", AR_ENGLISH_TERM)]


class Arabic(Own):
    def setUp(self):
        super().setUp()
        owndict.build("ar.wiktionary", src=self.write("ar.xml.bz2", dump(AR_PAGES)), say=lambda *a: None)

    def test_a_bare_word_meets_its_vowelled_entry_and_the_vowels_are_its_pron(self):
        e = owndict.entries("ar", "كتب")
        self.assertEqual([(x["headword"], x["pron"], x["pos"], x["via"]) for x in e],
                         [("كَتَبَ", "كَتَبَ", "verb", "")])
        self.assertEqual(e[0]["senses"][0]["definition"], "خَطَّ الكلام.")
        self.assertEqual(e[0]["senses"][0]["labels"], ["متعد", "transitive"])
        self.assertEqual(e[0]["senses"][2]["examples"], ["كتب الأب البيت لابنه."])

    def test_a_form_page_by_root_and_pattern_finds_its_lemma(self):
        e = owndict.entries("ar", "يكتبون")
        self.assertEqual([(x["headword"], x["via"], x["of"]) for x in e], [("كَتَبَ", "form", "كَتَبَ")])
        self.assertEqual(owndict.entries("ar", "احتظرن"), [])           # its lemma has no page in the dump
        # a lemma whose senses the dump does not hold (Wikidata's) is kept as a lemma: its forms reach it
        e = owndict.entries("ar", "يقصل")
        self.assertEqual([(x["headword"], x["pos"], x["pron"], x["senses"]) for x in e], [("قَصَلَ", "verb", "قَصَلَ", [])])

    def test_government_labels_synonyms_and_a_plural(self):
        s = owndict.entries("ar", "غضب")[0]["senses"][0]
        self.assertEqual((s["gov"], s["labels"], s["synonyms"], s["antonyms"]),
                         ("يتعدى بعلى", ["لازم", "intransitive"], ["سَخِطَ", "حَنِقَ"], ["رَضِيَ"]))
        e = owndict.entries("ar", "خطار")
        self.assertEqual([x["definition"] for x in e[0]["senses"]],
                         ["بمعنى الذي يأتي بعد غيبة.", "في عراقية: بمعنى الزُوَّار والضُيُوف."])
        c = sqlite3.connect(owndict.path_for("ar.wiktionary"))
        self.assertIn(("خُطَّار", "خَاطِر"), c.execute("SELECT form, lemma FROM form").fetchall())

    def test_the_yield(self):
        y = owndict.sources("ar")[0]["yield"]
        self.assertEqual({k: y[k] for k in ("pages", "understood", "lemma_only", "form", "see_also", "not_language")},
                         {"pages": 9, "understood": 3, "lemma_only": 1, "form": 3, "see_also": 1, "not_language": 1})
        self.assertEqual((y["forms_by_root_and_pattern"], y["forms_without_their_lemma_page"]), (2, 1))
        # the translations are never read; an English term defined in Arabic is not an Arabic entry
        c = sqlite3.connect(owndict.path_for("ar.wiktionary"))
        text = " ".join(str(v) for t in ("entry", "sense", "related") for r in c.execute("SELECT * FROM " + t) for v in r)
        self.assertNotIn("write", text)
        self.assertNotIn("digitized", text)


if __name__ == "__main__":
    unittest.main()
