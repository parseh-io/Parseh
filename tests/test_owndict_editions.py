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


HI_SAGAR = "= {{हिन्दी}} =\n\n== प्रकाशितकोशों से अर्थ ==\n\n=== शब्दसागर ===\n%s\n\n[[श्रेणी: हिन्दी-प्रकाशितकोशों से अर्थ-शब्दसागर]]"
HI_FITKAR = HI_SAGAR % (
    "फिटकार संज्ञा पुं॰ [हिं॰ फिट + कार] <br><br>१. धिक्कार । लानत । उ॰—काफिरों को सदा फिटकार मुबारक होए ।—भारतेंदु "
    "ग्रं॰, भा॰ १, पृ॰ ५४२ । क्रि॰ प्र॰—खाना ।—देना । मुहा॰—मुँह पर फिटकार बरसना = फिट्टा मुँह होना । चेहरा फीका या उतरा "
    "हुआ होना । <br><br>२. शाप । कोसना । बददुआ । मुहा॰—फिटकार लगना = शाप लगना । <br><br>३. हलकी मिलावट । बास । भावना । "
    "जैसे,—इसमें केवड़े की फिटकार है ।")
HI_GASHT = HI_SAGAR % (
    "गश्त संज्ञा पुं॰ फ़ा॰ [ वि॰ गश्ती] <br><br>१. टहलना । घूमना । फिरना । मुहा॰—गश्त मारना या लगाना = चक्कर देना ।"
    "\nचारों ओर फिरना । <br><br>२. पुलिस आदि के कर्मचारियों का पहरे के लिये घूमना ।\n\n"
    "गश्त सलामी संज्ञा स्त्री॰ [फ़ा॰ गश्ती + अ॰ सलाम] वह भेंट या नजर जो पहले दौरे पर गए हुए हाकिमों को मिला करती थी ।")
HI_GHUMGHU = HI_SAGAR % "घुमघु † संज्ञा स्त्री॰[हिं॰] दे॰ 'घुमड़' ।"
HI_PAREVA = "{{-hi-}}\n\n=== शब्दसागर ===\nपरेवा पु संज्ञा पुं॰ [सं॰ पारावत] परेवा । पक्षी ।"
HI_BAZAR = """==हिन्दी==
===संज्ञा===
# वह स्थान जहाँ विभिन्न प्रकार की चीज़ें बिकती हों।
{{-trans-}}
*{{en}}:[[market]]
"""
HI_PAGES = [("फिटकार", HI_FITKAR), ("गश्त", HI_GASHT), ("घुमघु", HI_GHUMGHU), ("परेवा", HI_PAREVA),
            ("बाज़ार", HI_BAZAR), ("market", "==English==\n# a place")]


class Hindi(Own):
    def setUp(self):
        super().setUp()
        owndict.build("hi.wiktionary", src=self.write("hi.xml.bz2", dump(HI_PAGES)), say=lambda *a: None)

    def test_a_shabdsagar_line_senses_quotations_and_examples(self):
        e = [x for x in owndict.entries("hi", "फिटकार") if x["kind"] == "word"][0]
        self.assertEqual((e["pos"], e["labels"]), ("noun", ["पुं॰", "masculine"]))
        self.assertEqual([s["definition"] for s in e["senses"]],
                         ["धिक्कार । लानत ।", "शाप । कोसना । बददुआ ।", "हलकी मिलावट । बास । भावना ।"])
        self.assertEqual(e["senses"][0]["cited"], [{"text": "काफिरों को सदा फिटकार मुबारक होए ।",
                                                    "ref": "भारतेंदु ग्रं॰, भा॰ १, पृ॰ ५४२", "trans": ""}])
        self.assertEqual(e["senses"][2]["examples"], ["इसमें केवड़े की फिटकार है ।"])

    def test_idioms_their_meanings_and_the_verbs_a_word_is_used_with(self):
        e = owndict.entries("hi", "मुँह पर फिटकार बरसना")
        self.assertEqual([(x["kind"], x["senses"][0]["definition"]) for x in e],
                         [("idiom", "फिट्टा मुँह होना । चेहरा फीका या उतरा हुआ होना ।")])
        self.assertEqual(owndict.entry("hi", e[0]["under"])["headword"], "फिटकार")
        self.assertEqual([(x["kind"], x["senses"]) for x in owndict.entries("hi", "फिटकार देना")],
                         [("compound-verb", [])])
        # "गश्त मारना या लगाना": the second is गश्त लगाना; a line the paste broke goes on with the first
        self.assertEqual([x["senses"][0]["definition"] for x in owndict.entries("hi", "गश्त लगाना")],
                         ["चक्कर देना । चारों ओर फिरना ।"])
        g = [x for x in owndict.entries("hi", "गश्त") if x["kind"] == "word"][0]
        self.assertEqual(len(g["senses"]), 2)                 # फ़ा॰ alone is the etymology, not a sense
        self.assertEqual([x["kind"] for x in owndict.entries("hi", "गश्त सलामी")], ["phrase"])

    def test_see_another_word_a_mark_and_the_modern_pages(self):
        self.assertEqual([(x["headword"], x["via"]) for x in owndict.entries("hi", "घुमघु")], [])
        c = sqlite3.connect(owndict.path_for("hi.wiktionary"))
        self.assertIn(("घुमघु", "घुमड़"), c.execute("SELECT page, target FROM redirect").fetchall())
        p = owndict.entries("hi", "परेवा")
        self.assertEqual((p[0]["headword"], p[0]["labels"]), ("परेवा", ["पुं॰", "पु", "masculine", "archaic"]))
        self.assertEqual(owndict.entries("hi", "बाज़ार")[0]["senses"][0]["definition"],
                         "वह स्थान जहाँ विभिन्न प्रकार की चीज़ें बिकती हों।")
        self.assertEqual(owndict.entries("hi", "market"), [])


CA_MA = """{{vegeu|ma|MA|mä}}

== {{-ca-}} ==
{{ca-pron
|f-centr=LL-Q7026 (cat)-Unjoanqualsevol-mà.wav
}}
=== Nom ===
{{ca-nom|f}}

# {{marca|ca|anatomia}} Part final del [[braç]], dividida en [[dits]].
# En alguns mamífers destinats a ser cuinats, part final de qualsevol de les quatre potes.
#: ''Aquesta mà de porc és exquisida.''
# {{marca|ca|petanca|botxes}} [[jugada]]

{{-sin-}}
* [[extremitat]], [[grapa]]

{{-comp-}}
* [[picar]] de mans = [[aplaudir]]
* Posar la mà a sobre = [[pegar]]
* [[mà de morter]]

{{-trad-}}
{{t-inici|Part final del braç}}
* {{en}}: {{trad|en|hand}}
{{t-final}}

=== Miscel·lània ===
* {{anagrames|ca|am}}
"""
CA_FER = """== {{-ca-}} ==
=== Verb ===
{{ca-verb|t-p-i-m|id=1}}

# [[formar]], [[construir]]
#: {{ex-us|ca|Faré un vaixell.}}
# {{marca|ca|impersonal}} Expressar el temps transcorregut.
#: {{ex-us|ca|Fa tres dies, demà farà dos anys…}}
"""
CA_FEIEN = """== {{-ca-}} ==
=== Verb ===
{{ca-verb-forma}}

# {{ca-forma-conj|fer|6|imperf|ind}}
"""
CA_MANS = """== {{-ca-}} ==
=== Nom ===
{{ca-nom-forma|fp}}

# {{forma-p|ca|mà}}
"""
CA_PAGES = [("mà", CA_MA), ("fer", CA_FER), ("feien", CA_FEIEN), ("mans", CA_MANS),
            ("hand", "== {{-en-}} ==\n=== Noun ===\n# mà")]


class Catalan(Own):
    def setUp(self):
        super().setUp()
        owndict.build("ca.wiktionary", src=self.write("ca.xml.bz2", dump(CA_PAGES)), say=lambda *a: None)

    def test_senses_labels_examples_and_forms(self):
        e = owndict.entries("ca", "mà")[0]
        self.assertEqual([(s["definition"], s["labels"]) for s in e["senses"]],
                         [("Part final del braç, dividida en dits.", ["anatomia"]),
                          ("En alguns mamífers destinats a ser cuinats, part final de qualsevol de les quatre potes.", []),
                          ("jugada", ["petanca", "botxes"])])
        self.assertEqual(e["senses"][1]["examples"], ["Aquesta mà de porc és exquisida."])
        self.assertEqual(e["senses"][0]["synonyms"], ["extremitat", "grapa"])
        f = owndict.entries("ca", "feien")
        self.assertEqual([(x["headword"], x["via"]) for x in f], [("fer", "form")])
        self.assertEqual(f[0]["senses"][0]["examples"], ["Faré un vaixell."])
        self.assertEqual([x["headword"] for x in owndict.entries("ca", "mans")], ["mà"])

    def test_set_phrases_with_their_meanings_and_the_yield(self):
        self.assertEqual([(x["kind"], x["senses"][0]["definition"]) for x in owndict.entries("ca", "posar la mà a sobre")],
                         [("idiom", "pegar")])
        head = owndict.entries("ca", "mà")[0]
        self.assertIn(("idiom", "mà de morter"), head["related"])      # a link to its own page, not defined here
        y = owndict.sources("ca")[0]["yield"]
        self.assertEqual({k: y[k] for k in ("pages", "understood", "form", "not_language")},
                         {"pages": 5, "understood": 2, "form": 2, "not_language": 1})
        self.assertEqual(owndict.entries("ca", "hand"), [])


if __name__ == "__main__":
    unittest.main()
