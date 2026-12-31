# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.7, the local-glossing brief B, second turn: the editions after Persian, Turkish and Italian, each read by
its recipe (lib/lang/<code>.ownwiki.json) or from kaikki's extract.  The pages are as the editions write them,
copied from the dumps of 2026-12-01 and cut short."""
import gzip
import json
import os
import sqlite3
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.realpath(__file__))
import owndict
import notices                                                 # noqa: E402
from test_owndict import Own, dump                             # noqa: E402
import smallparts                                                # noqa: E402

smallparts.show()      # the dictionaries, analyses and models of tests/small: the same on every computer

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
                         ["بمعنى الذي يأتي بعد غيبة.", "في اللهجة العراقية: بمعنى الزُوَّار والضُيُوف."])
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
HI_NAAM = HI_SAGAR % (
    "नाम संज्ञा पुं॰ [सं॰ नामन्] <br><br>१. वह शब्द जिससे किसी वस्तु या व्यक्ति का बोध हो । <br><br>२. पुं । "
    "<br><br>३. कल्ला ^६ † कलाई । <br><br>४. स्त्री । नारी ।")
HI_KEVAL = HI_SAGAR % "केवल वि॰ [सं॰] <br><br>१. एकमात्र । अकेला । <br><br>२. वि सिर्फ । मात्र ।"
# the page of गायक opens its line with the sense number before the headword (hi.wiktionary 20261201)
HI_GAYAK = HI_SAGAR % "१. गायक संज्ञा पुं॰ [सं॰] [ स्त्री॰ गायकी] गानेवाला गवैया ।२. गाकर अपनी जीविका चलानेवाला व्यक्ति ।"
HI_PAGES = [("गायक", HI_GAYAK), ("फिटकार", HI_FITKAR), ("गश्त", HI_GASHT), ("घुमघु", HI_GHUMGHU), ("परेवा", HI_PAREVA),
            ("बाज़ार", HI_BAZAR), ("market", "==English==\n# a place"), ("नाम", HI_NAAM), ("केवल", HI_KEVAL)]


class Hindi(Own):
    def setUp(self):
        super().setUp()
        owndict.build("hi.wiktionary", src=self.write("hi.xml.bz2", dump(HI_PAGES)), say=lambda *a: None)

    def test_a_grammar_mark_is_no_sense_and_no_part_of_one(self):
        # the readers of 60 common words (turn 5): "पुं ।" alone is the gender, not a sense; "वि सिर्फ" starts with
        # the part of speech; "^६" and "†" are the printed dictionary's marks. "स्त्री ।" in full is a sense (woman)
        self.assertEqual([s["definition"] for s in owndict.entries("hi", "नाम")[0]["senses"]],
                         ["वह शब्द जिससे किसी वस्तु या व्यक्ति का बोध हो ।", "कल्ला कलाई ।", "स्त्री । नारी ।"])
        self.assertEqual([s["definition"] for s in owndict.entries("hi", "केवल")[0]["senses"]],
                         ["एकमात्र । अकेला ।", "सिर्फ । मात्र ।"])

    def test_a_line_that_opens_with_its_sense_number_is_the_headword_s(self):
        # «१. गायक संज्ञा ...» was the entry «१. गायक» (2 such entries in the edition, 12-25)
        e = owndict.entries("hi", "गायक")
        self.assertEqual([x["headword"] for x in e], ["गायक"])
        self.assertEqual(e[0]["pos"], "noun")
        self.assertEqual(owndict.entries("hi", "१. गायक"), [])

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


def kaikki(records):
    return gzip.compress("\n".join(json.dumps(o, ensure_ascii=False) for o in records).encode("utf-8"))


JA = [
    {"word": "保護", "lang_code": "ja", "pos": "noun", "senses": [{"glosses": ["危険などから守ること。"],
     "examples": [{"text": "自然を保護する。"}]}], "forms": [{"form": "ほご", "tags": ["transliteration"]}]},
    {"word": "かわかす", "lang_code": "ja", "pos": "verb", "senses": [{"glosses": ["濡れたものの水分をとる、乾燥させる。"]}],
     "forms": [{"form": "かわかさない", "tags": ["negative", "imperfective"]}, {"form": "kawakasu", "tags": ["romanization"]}],
     "synonyms": [{"word": "ほす"}]},
    {"word": "常用", "lang_code": "ja", "pos": "verb", "senses": [{"tags": ["no-gloss"]}]},
    {"word": "おもむろに", "lang_code": "ja", "pos": "adv", "senses": [{"glosses": ["ゆっくりと動作を始めるさま。"]}]},
    {"word": "みず", "lang_code": "ja", "pos": "noun", "senses": [{"glosses": ["水素と酸素の化合物。"]}],
     "forms": [{"form": "水", "tags": ["kanji"]}, {"form": "みづ"}]},
    {"word": "みず", "lang_code": "ja", "pos": "noun", "senses": [{"glosses": ["縫い針の糸を通す穴。"]}],
     "forms": [{"form": "針孔", "tags": ["kanji"]}, {"form": "針眼", "tags": ["kanji"]}]},
    {"word": "食べる", "lang_code": "ja", "pos": "character", "senses": [{"glosses": ["たべるの漢字表記。"]}],
     "forms": [{"form": "たべる", "tags": ["transliteration"]}]},
    {"word": "手", "lang_code": "ja", "pos": "noun", "senses": [{"glosses": ["（て）人体の一部分で、肩から先の部分。"]}],
     "forms": [{"form": "シュ", "tags": ["transliteration", "go-on"]}, {"form": "て", "tags": ["transliteration", "kun"]}]},
    {"word": "hand", "lang_code": "en", "pos": "noun", "senses": [{"glosses": ["手"]}]}]
ZH = [
    {"word": "教會", "lang_code": "zh", "pos": "noun", "senses": [{"glosses": ["基督教的組織"], "tags": ["Christian"]}],
     "sounds": [{"zh_pron": "jiàohuì", "tags": ["Mandarin", "Pinyin"]}, {"zh_pron": "gaau³ wui⁶", "tags": ["Cantonese", "Jyutping"]}]},
    {"word": "教会", "lang_code": "zh", "pos": "soft-redirect", "senses": [{"tags": ["no-gloss"]}], "redirects": ["教會"]},
    {"word": "雝", "lang_code": "zh", "pos": "unknown", "senses": [{"tags": ["no-gloss"]}]}]
ES = [
    {"word": "afloramiento", "lang_code": "es", "pos": "noun", "senses": [
        {"glosses": ["Acción o efecto de aflorar."], "sense_index": "1"},
        {"glosses": ["Espacio donde aparece de forma visible un yacimiento de minerales."], "sense_index": "2",
         "tags": ["outdated"]}],
     "sounds": [{"ipa": "[afloɾaˈmjẽn̪t̪o]"}],
     "synonyms": [{"word": "afloración", "sense_index": "1"}], "related": [{"word": "surgencia", "sense_index": "2"}]}]


class Kaikki(Own):
    def test_japanese_the_reading_as_pron_and_a_form_the_entry_lists(self):
        owndict.build("ja.wiktionary", src=self.write("ja.jsonl.gz", kaikki(JA)), say=lambda *a: None)
        e = owndict.entries("ja", "保護")
        self.assertEqual([(x["pron"], x["senses"][0]["examples"]) for x in e], [("ほご", ["自然を保護する。"])])
        self.assertEqual([(x["headword"], x["via"]) for x in owndict.entries("ja", "ほご")], [("保護", "form")])
        self.assertEqual([(x["headword"], x["via"]) for x in owndict.entries("ja", "かわかさない")], [("かわかす", "form")])
        self.assertEqual(owndict.entries("ja", "kawakasu"), [])
        self.assertEqual(owndict.entries("ja", "常用"), [])                 # no gloss, no entry
        # the kana page's entry under its kanji spelling, the kana its sound
        self.assertEqual([(x["headword"], x["pron"], x["via"]) for x in owndict.entries("ja", "水")],
                         [("水", "みず", "")])
        self.assertEqual(sorted(x["headword"] for x in owndict.entries("ja", "みず")), ["水", "針孔"])
        self.assertEqual([x["headword"] for x in owndict.entries("ja", "針眼")], ["針孔"])
        self.assertEqual(owndict.entries("ja", "食べる"), [])                # only a pointer to たべる
        self.assertEqual([x["pron"] for x in owndict.entries("ja", "手")], ["て"])     # the reading it names
        self.assertEqual(owndict.entries("ja", "hand"), [])

    def test_chinese_pinyin_and_a_simplified_spelling_sent_to_its_entry(self):
        owndict.build("zh.wiktionary", src=self.write("zh.jsonl.gz", kaikki(ZH)), say=lambda *a: None)
        e = owndict.entries("zh", "教会")
        self.assertEqual([(x["headword"], x["pron"], x["via"]) for x in e], [("教會", "jiàohuì", "redirect")])

    def test_german_one_form_row_per_form_and_lemma_with_its_readings_united(self):
        de = [{"word": "lieb", "lang_code": "de", "pos": "adj", "senses": [{"glosses": ["von Zuneigung erfüllt"]}]}] + [
            {"word": "lieben", "lang_code": "de", "pos": "adj", "senses": [
                {"glosses": ["x"], "tags": ["form-of", c, "singular"], "form_of": [{"word": "lieb"}]}]}
            for c in ("genitive", "accusative", "dative")]
        owndict.build("de.wiktionary", src=self.write("de.jsonl.gz", kaikki(de)), say=lambda *a: None)
        c = sqlite3.connect(owndict.path_for("de.wiktionary"))
        rows = c.execute("SELECT form, lemma, tags FROM form").fetchall()
        self.assertEqual([(f, l, sorted(json.loads(t))) for f, l, t in rows],
                         [("lieben", "lieb", ["accusative", "dative", "genitive", "singular"])])
        self.assertEqual(c.execute("SELECT name FROM sqlite_master WHERE name = 'form_raw'").fetchall(), [])

    def test_a_verb_of_several_words_is_a_compound_verb_only_with_a_light_verb(self):
        fr = [{"word": "demander la lune", "lang_code": "fr", "pos": "verb", "senses": [{"glosses": ["Demander l’impossible."]}]}]
        owndict.build("fr.wiktionary", src=self.write("fr.jsonl.gz", kaikki(fr)), say=lambda *a: None)
        self.assertEqual(owndict.entries("fr", "demander la lune")[0]["kind"], "idiom")
        tr = [{"word": w, "lang_code": "tr", "pos": "verb", "senses": [{"glosses": [g]}]}
              for w, g in (("yardım etmek", "Destek olmak."), ("göz atmak", "Kısaca bakmak."))]
        owndict.build("tr.wiktionary", src=self.write("tr.jsonl.gz", kaikki(tr)), say=lambda *a: None)
        self.assertEqual([owndict.entries("tr", w)[0]["kind"] for w in ("yardım etmek", "göz atmak")],
                         ["compound-verb", "idiom"])

    def test_spanish_a_synonym_by_its_sense_number(self):
        owndict.build("es.wiktionary", src=self.write("es.jsonl.gz", kaikki(ES)), say=lambda *a: None)
        s = owndict.entries("es", "afloramiento")[0]["senses"]
        self.assertEqual((s[0]["synonyms"], s[1]["labels"]), (["afloración"], ["outdated", "dated"]))


# PERSIAN: what an examples section's line with no idiom marker, and a compound verb under its noun, say by their form
FA_GHAL = """==فارسی==
===اسم===
'''قال'''
#گفتگو، سخن.
#قال گذاشتن: بیهوده منتظر گذاشتن.
چک‌دادن: چک‌کشیدن.
#[[قال کردن]] کسی را فریفتن.
#سبزی خوردن هر یک از سبزی‌هایی که خام خورده می‌شود.
====واژه‌های مشتق شده====
*[[قال زدن]]
*[[قال‌وقیل]]
====مثال‌ها====
#مثل ~ که از وسط نصف کرده باشند کنایه از: عیناً شبیه کسی.
#(عامیانه): موفق. ؛ ~ بچه کنایه از آن که با وجود جوانی بسیار شجاع است.
#بیگانه، بعید، دور.
#تو با من نسازی که از صحبت من -- ملالت فزاید شما را و تاسه. (انوری)
"""
FA_TASE = """==فارسی==
===اسم===
'''تاسه'''
#اندوه و دلتنگی.
====مثال‌ها====
#تو با من نسازی که از صحبت من -- ملالت فزاید شما را و تاسه. (انوری)
#مثال: محمد را تاسه مکه میباشد.
#دست‌داشتن دخالت داشتن.
"""


TR_BOY = [
    {"word": "boy", "lang_code": "tr", "pos": "noun", "senses": [
        {"glosses": ["eski bir ölçü"], "tags": ["obsolete"]},
        {"glosses": ["ortak bir atadan türeyen topluluk"], "topics": ["anthropology"]},
        {"glosses": ["bir şeyin tabanı ile en yüksek noktası arasındaki uzaklık"]},
        {"glosses": ["az kullanılan bir anlam"], "tags": ["rare"]},
        {"glosses": ["bir ağızda"], "tags": ["dialectal"]},
        {"glosses": ["mecazen bir anlam"], "tags": ["figuratively"]}]}]


class UsualFirst(Own):
    """The senses in the page's order by default; asked usual_first, the plain senses first and those only a
    field, a dialect, rarity or age speak for after them -- none dropped, each keeping its page number n."""

    def test_order_by_the_labels_none_dropped(self):
        owndict.build("tr.wiktionary", src=self.write("tr.jsonl.gz", kaikki(TR_BOY)), say=lambda *a: None)
        page = owndict.entries("tr", "boy")[0]["senses"]
        self.assertEqual([s["n"] for s in page], [0, 1, 2, 3, 4, 5])
        usual = owndict.entries("tr", "boy", usual_first=True)[0]["senses"]
        self.assertEqual([s["n"] for s in usual], [2, 5, 1, 4, 3, 0])
        eid = owndict.entries("tr", "boy")[0]["id"]
        self.assertEqual([s["n"] for s in owndict.entry("tr", eid, usual_first=True)["senses"]], [2, 5, 1, 4, 3, 0])
        self.assertEqual([s["n"] for s in owndict.usual_first(owndict.entry("tr", eid))["senses"]],
                         [2, 5, 1, 4, 3, 0])

    def test_the_rank_of_labels_in_each_language(self):
        r = owndict.sense_rank
        self.assertEqual([r([]), r(["figuratively"]), r(["transitive", "colloquial"])], [0, 0, 0])
        self.assertEqual([r(["medicine"]), r(["پزشکی"]), r(["köyler"]), r(["anatomia"])], [1, 1, 1, 1])
        self.assertEqual([r(["dialectal"]), r(["Cantonese"]), r(["عراقية"]), r(["valencià"])], [2, 2, 2, 2])
        self.assertEqual([r(["rare"]), r(["کمیاب"])], [3, 3])
        self.assertEqual([r(["archaic"]), r(["outdated"]), r(["قدیم"]), r(["قديم"]), r(["antic"]),
                          r(["literary"]), r(["medicine", "obsolete"])], [4, 4, 4, 4, 4, 4, 4])
        # a field beside an ordinary register is still the field's
        self.assertEqual(r(["colloquial", "medicine"]), 1)


class Persian(Own):
    def setUp(self):
        super().setUp()
        owndict.build("fa.wiktionary", src=self.write("fa.xml.bz2", dump([("قال", FA_GHAL), ("تاسه", FA_TASE)])),
                      say=lambda *a: None)

    def test_a_compound_verb_under_its_noun_is_its_own_entry(self):
        head = owndict.entries("fa", "قال")[0]
        self.assertEqual([s["definition"] for s in head["senses"]][:1], ["گفتگو، سخن."])
        self.assertNotIn("قال گذاشتن: بیهوده منتظر گذاشتن.", [s["definition"] for s in head["senses"]])
        for w, meaning in (("قال گذاشتن", "بیهوده منتظر گذاشتن."), ("قال کردن", "کسی را فریفتن.")):
            e = owndict.entries("fa", w)
            self.assertEqual([(x["kind"], x["senses"][0]["definition"], x["under"]) for x in e],
                             [("compound-verb", meaning, head["id"])], w)
        self.assertEqual(owndict.entries("fa", "چک‌دادن"), [])             # another word's compound: not this page's
        self.assertIn(("compound-verb", "قال زدن"), head["related"])       # named, defined on its own page
        self.assertIn(("derived", "قال‌وقیل"), head["related"])
        self.assertEqual(owndict.entries("fa", "سبزی خوردن"), [])          # no separator: not decided

    def test_example_lines_read_by_their_form(self):
        head = owndict.entries("fa", "قال")[0]
        self.assertEqual([x["kind"] for x in owndict.entries("fa", "مثل قال که از وسط نصف کرده باشند")], ["idiom"])
        self.assertEqual([x["senses"][0]["definition"] for x in owndict.entries("fa", "قال بچه")],
                         ["آن که با وجود جوانی بسیار شجاع است."])
        syn = [s for s in head["senses"] if s["definition"] == "بیگانه، بعید، دور"]
        self.assertEqual([s["synonyms"] for s in syn], [["بیگانه", "بعید", "دور"]])
        # a verse on a page of several senses: which sense it shows is not written, not kept
        self.assertFalse(any(s["examples"] for s in head["senses"]))
        tase = owndict.entries("fa", "تاسه")[0]
        self.assertEqual([(s["definition"], s["cited"]) for s in tase["senses"]],
                         [("اندوه و دلتنگی.", [
                             {"text": "تو با من نسازی که از صحبت من / ملالت فزاید شما را و تاسه", "ref": "انوری",
                              "trans": ""},
                             {"text": "محمد را تاسه مکه میباشد.", "ref": "", "trans": ""}])])
        y = owndict.sources("fa")[0]["yield"]
        self.assertEqual((y["example_lines_not_split"], y["example_lines_read_as_quotations"],
                          y["example_lines_read_as_senses"], y["example_lines_read_as_compound_verbs"]), (2, 2, 1, 2))


KENET = """<?xml version="1.0" encoding="UTF-8"?>
<LexicalResource xmlns:dc="https://globalwordnet.github.io/schemas/dc/">
  <Lexicon id="kenet" label="Turkish WordNet KeNet" language="tr">
    <LexicalEntry id="e1"><Lemma writtenForm="(özel isim)" partOfSpeech="n"/><Sense id="s0" synset="S0"/></LexicalEntry>
    <LexicalEntry id="e2"><Lemma writtenForm="su" partOfSpeech="n"/><Sense id="s1" synset="S1"/></LexicalEntry>
    <LexicalEntry id="e3"><Lemma writtenForm="sıcak" partOfSpeech="a"/><Sense id="s2" synset="S2"/></LexicalEntry>
    <LexicalEntry id="e4"><Lemma writtenForm="ılık" partOfSpeech="a"/><Sense id="s2b" synset="S2"/></LexicalEntry>
    <LexicalEntry id="e5"><Lemma writtenForm="soğuk" partOfSpeech="a"/><Sense id="s3" synset="S3"/></LexicalEntry>
    <LexicalEntry id="e6"><Lemma writtenForm="yardım etmek" partOfSpeech="v"/><Sense id="s4" synset="S4"/></LexicalEntry>
    <LexicalEntry id="e7"><Lemma writtenForm="göz atmak" partOfSpeech="v"/><Sense id="s5" synset="S5"/></LexicalEntry>
    <Synset id="S0" partOfSpeech="n" members="e1"><Definition>Bir özel isim</Definition></Synset>
    <Synset id="S1" partOfSpeech="n" members="e2"><Definition>Renksiz, kokusuz bir sıvı.</Definition>
      <Example>Su renksiz bir maddedir.</Example></Synset>
    <Synset id="S2" partOfSpeech="a" members="e3 e4"><Definition>Isısı yüksek olan.</Definition>
      <SynsetRelation relType="antonym" target="S3"/></Synset>
    <Synset id="S3" partOfSpeech="a" members="e5"><Definition>Isısı düşük olan.</Definition></Synset>
    <Synset id="S4" partOfSpeech="v" members="e6"><Definition>Destek olmak.</Definition></Synset>
    <Synset id="S5" partOfSpeech="v" members="e7"><Definition>Kısaca bakmak.</Definition></Synset>
  </Lexicon>
</LexicalResource>"""


class KeNet(Own):
    def test_a_wordnet_read_as_turkish_second_source(self):
        owndict.build("tr.kenet", src=self.write("kenet.xml", KENET.encode("utf-8")), say=lambda *a: None)
        self.assertEqual([x["id"] for x in owndict.sources("tr")], ["tr.wiktionary", "tr.kenet"])
        e = owndict.entries("tr", "sıcak")
        self.assertEqual([(x["source"], x["pos"], x["senses"][0]["definition"], x["senses"][0]["synonyms"],
                           x["senses"][0]["antonyms"]) for x in e],
                         [("tr.kenet", "adj", "Isısı yüksek olan.", ["ılık"], ["soğuk"])])
        self.assertEqual(owndict.entries("tr", "su")[0]["senses"][0]["examples"], ["Su renksiz bir maddedir."])
        self.assertEqual([(x["headword"], x["kind"]) for x in owndict.entries("tr", "yardım etmek")],
                         [("yardım etmek", "compound-verb")])
        self.assertEqual(owndict.entries("tr", "göz atmak")[0]["kind"], "idiom")
        self.assertEqual(owndict.entries("tr", "(özel isim)"), [])
        self.assertEqual(owndict.sources("tr")[1]["yield"]["synsets"], 6)
        self.assertIn("own:tr.kenet", notices.credits())
        # its two licence statements, both shown: the README's (followed) and the file's own header
        whose, lic = notices.own_dict_credits()["own:tr.kenet"]
        self.assertIn("CC BY-SA 4.0", lic)
        self.assertIn('license=&quot;GPL-3&quot;', whose)
        works = [w for w in notices.own_dict_works(notices.own_dict_credits()) if "KeNet" in str(w)]
        self.assertTrue(works and 'own header says license=&quot;GPL-3&quot;' in str(works[0]), works)


# ---- turn 3: what the readers of 60 common words a language found that is the build's
FA_POUL = """==فارسی==
===اسم===
'''پول'''
#شیء فلزی یا کاغذی که برای انجام معاملات بکار می‌رود.
# آن چه که معیار ارزش مادی است.
# ریشه‌شناسی واژه «پول» در زبان فارسی، به‌ویژه در پیوند با زبان‌های ایرانی باستان، از مباحث مورد اختلاف است.
"""
FA_SAL = """==فارسی==
===اسم===
'''سال'''
#واحد اندازه‌گیری [[زمان]] معادل سیصدوشصت‌و‌پنج [[شبانه روز]].
#:سال به [[زبان معیار باستان]] به دو معنی بوده که در ساختار جمله تفهیم می‌شده.
#:ریشه واژه یِ " سال" در زبانِ اوستایی به " سَرِذَ/سَرِد" برمی گردد.
#:سالِ گذشته به سفر رفتیم.
"""
FA_MAHI = """==فارسی==
===اسم===
#جانوری که در آب زندگی می‌کند.
#ماهی ممکن است در زبان معیار باستان به صورت ما - هَی قابل تجزیه باشد.
#دِیْ: در گویش گنابادی یعنی آبزی.
"""
FA_CHIZ = """==فارسی==
===اسم===
#شی ء.
#خواسته، دارایی. ؛~ خور کردن کسی مخفیانه دارو به کسی خوراندن.
#ریشه‌یابی واژه «چیز» را در اوستایی، پهلوی، فارسی باستان و سانسکریت ارائه کنیم.
"""
FA_ADAM = """==فارسی==
===اسم===
#نخستین انسان در روایات مذهبی، ابوالبشر.#واژه آدم در سنسکریت با پنج واژه آمده است.
#: انسان.
"""
FA_SHODAM = """==فارسی==
===فعل===
'''شدُم'''
#شدم
"""
FA_SHAYAD = """==فارسی==
===قید===
#ممکن است، احتمال دارد.
#(ادات احتمال.
"""
IT_READ3 = [
    {"word": "piace", "lang_code": "it", "pos": "verb", "senses": [
        {"glosses": ["terza persona singolare dell'indicativo presente di piacere"]}]},
    {"word": "piacere", "lang_code": "it", "pos": "noun", "senses": [{"glosses": ["sensazione gradevole"]}]},
    {"word": "piacere", "lang_code": "it", "pos": "verb", "senses": [
        {"glosses": ["essere gradito"]}, {"glosses": ["andare a genio"]}, {"glosses": ["attrarre"]}],
     "sounds": [{"ipa": "/pja'tʃere"}]},
    {"word": "po", "lang_code": "it", "pos": "noun", "senses": [{"glosses": ["un fiume"]}], "sounds": [{"ipa": "/,pɔ/"}]},
    {"word": "sempre", "lang_code": "it", "pos": "adv", "senses": [{"glosses": ["in ogni tempo"]}],
     "sounds": [{"ipa": "^((h muet)) /ˈsɛmpre/"}]},
    {"word": "nun", "lang_code": "it", "pos": "adv", "senses": [{"glosses": ["ora"]}], "sounds": [{"ipa": "[…]"}]},
    {"word": "Weg", "lang_code": "it", "pos": "noun", "senses": [{"glosses": ["strada"]}]},
    {"word": "weg", "lang_code": "it", "pos": "adv", "senses": [{"glosses": ["via"]}]},
    {"word": "grande", "lang_code": "it", "pos": "adj", "senses": [
        {"glosses": ["definizione mancante; se vuoi, aggiungila tu"]}, {"glosses": ["di dimensioni notevoli"]}]},
    {"word": "penso", "lang_code": "it", "pos": "noun", "senses": [
        {"glosses": ["definizione mancante; se vuoi, aggiungila tu"]}]},
    {"word": "non è sempre che sempre", "lang_code": "it", "pos": "phrase", "senses": [{"glosses": ["un modo di dire"]}]}]
TR_READ3 = [
    {"word": "yardım etmek", "lang_code": "tr", "pos": "verb", "senses": [{"glosses": ["destek olmak"]}]},
    {"word": "birlikte hareket etmek", "lang_code": "tr", "pos": "verb", "senses": [{"glosses": ["beraber davranmak"]}]},
    {"word": "anadan yeni doğmuş gibi olmak", "lang_code": "tr", "pos": "verb", "senses": [{"glosses": ["dertsiz olmak"]}]}]


class ReadThree(Own):
    def test_persian_lines_the_page_writes_as_senses_that_are_not(self):
        owndict.build("fa.wiktionary", src=self.write("fa.xml.bz2", dump([
            ("پول", FA_POUL), ("چیز", FA_CHIZ), ("شدم", FA_SHODAM), ("شاید", FA_SHAYAD), ("آدم", FA_ADAM), ("سال", FA_SAL), ("ماهی", FA_MAHI)])),
                      say=lambda *a: None)
        # a second numbered line glued to the first (".#واژه ..."): the sense ends where it starts
        self.assertEqual([s["definition"] for s in owndict.entries("fa", "آدم")[0]["senses"]][:1],
                         ["نخستین انسان در روایات مذهبی، ابوالبشر."])
        # a "sense" that names itself an etymology (ریشه‌شناسی, ریشه‌یابی) is an essay, not a sense
        self.assertEqual([s["definition"] for s in owndict.entries("fa", "پول")[0]["senses"]],
                         ["شیء فلزی یا کاغذی که برای انجام معاملات بکار می‌رود.", "آن چه که معیار ارزش مادی است."])
        # the page's etymology essays, written as a sense or as an example ("... در زبان معیار باستان ...",
        # "ریشه واژه یِ ..."), are neither; a sense in a dialect is a sense, and a real example stays
        s = owndict.entries("fa", "سال")[0]["senses"]
        self.assertEqual([(x["definition"][:9], x["examples"]) for x in s], [("واحد اندا", ["سالِ گذشته به سفر رفتیم."])])
        self.assertEqual([x["definition"] for x in owndict.entries("fa", "ماهی")[0]["senses"]],
                         ["جانوری که در آب زندگی می‌کند.", "دِیْ: در گویش گنابادی یعنی آبزی."])
        # "؛~ …" in a sense: another headword in the page's sign, not this sense's words
        self.assertEqual([s["definition"] for s in owndict.entries("fa", "چیز")[0]["senses"]],
                         ["شی ء.", "خواسته، دارایی."])
        # a sense that is its own headword defines nothing
        self.assertEqual(owndict.entries("fa", "شدم"), [])
        # a parenthesis left open, a grammar note: not a sense
        self.assertEqual([s["definition"] for s in owndict.entries("fa", "شاید")[0]["senses"]],
                         ["ممکن است، احتمال دارد."])

    @unittest.skipUnless(__import__("analyzer").available("it"), "needs the Italian analyzer installed")
    def test_kaikki_editions_with_the_analyzer(self):
        # the new lookup with the analyzer installed: its reading of piace (a verb) chooses the verb whose form it is
        owndict.build("it.wiktionary", src=self.write("it.jsonl.gz", kaikki(IT_READ3)), say=lambda *a: None)
        import resolve
        resolve._LEMMAS.clear()     # a reading made with the analyzer hidden (test_kaikki_editions) is not this one
        with resolve.reader("it", True):
            self.assertEqual([(x["headword"], x["pos"], x["via"]) for x in owndict.entries("it", "piace")],
                             [("piacere", "verb", "form")])

    def test_kaikki_editions(self):
        owndict.build("it.wiktionary", src=self.write("it.jsonl.gz", kaikki(IT_READ3)), say=lambda *a: None)
        # Italian's "terza persona ... di piacere" without its form_of: a form of piacere, not a sense of its own
        # (the established lookup reaches the page of piacere, its noun beside its verb; the new, Italian's default from
        # a0.8.7, the verb whose form piace is)
        import resolve
        with resolve.reader("it", False):
            self.assertEqual([(x["headword"], x["pos"], x["via"]) for x in owndict.entries("it", "piace")],
                             [("piacere", "noun", "form"), ("piacere", "verb", "form")])
        import analyzer
        with resolve.reader("it", True), mock.patch.object(analyzer, "available", return_value=False):
            # WITHOUT the analyzer (a bare install): the new lookup gives what the established one gives; only the
            # analyzer's reading chooses the verb (test_kaikki_editions_with_the_analyzer)
            self.assertEqual([(x["headword"], x["pos"], x["via"]) for x in owndict.entries("it", "piace")],
                             [("piacere", "noun", "form"), ("piacere", "verb", "form")])
        # pronunciations: placeholders and markup out, a slash missing put back
        self.assertEqual([x["pron"] for x in owndict.entries("it", "po")], ["/pɔ/"])
        self.assertEqual([x["pron"] for x in owndict.entries("it", "sempre", via_forms=False)], ["/ˈsɛmpre/"])
        self.assertEqual([x["pron"] for x in owndict.entries("it", "nun")], [""])
        self.assertEqual([x["pron"] for x in owndict.entries("it", "piacere") if x["pos"] == "verb"], ["/pja'tʃere/"])
        # the edition's placeholder for a sense not written yet is no sense; an entry of placeholders only is none
        self.assertEqual([s["definition"] for s in owndict.entries("it", "grande")[0]["senses"]],
                         ["di dimensioni notevoli"])
        self.assertEqual(owndict.entries("it", "penso", via_forms=False), [])
        # an entry that holds the word twice is attached once
        self.assertEqual([u["headword"] for u in owndict.units("it", "sempre")], ["non è sempre che sempre"])
        # usual_first: the spelling as written first, then the page's order
        # weg written without a capital is the adverb only: the noun Weg is not its entry (lowercase_first, 12-25)
        self.assertEqual([x["pos"] for x in owndict.entries("it", "weg", usual_first=True)], ["adv"])
        self.assertEqual([x["pos"] for x in owndict.entries("it", "Weg", usual_first=True)], ["noun", "adv"])
        self.assertEqual([x["pos"] for x in owndict.entries("it", "piacere", usual_first=True)], ["noun", "verb"])
        self.assertEqual([x["pos"] for x in owndict.entries("it", "piacere")], ["noun", "verb"])   # the page's

    def test_a_turkish_compound_verb_is_two_words(self):
        owndict.build("tr.wiktionary", src=self.write("tr.jsonl.gz", kaikki(TR_READ3)), say=lambda *a: None)
        self.assertEqual([owndict.entries("tr", w)[0]["kind"] for w in
                          ("yardım etmek", "birlikte hareket etmek", "anadan yeni doğmuş gibi olmak")],
                         ["compound-verb", "idiom", "idiom"])


# ---- Wikidata's lexemes as Arabic's second source (the owner, 2026-12-22: "allow fetching of wikidata word data")
def _lex(lid, lemma, cat, senses=(), forms=(), lang="Q13955", claims=None):
    return {"type": "lexeme", "id": lid, "lemmas": {"ar": {"language": "ar", "value": lemma}},
            "lexicalCategory": cat, "language": lang, "claims": claims or {},
            "forms": [{"id": "%s-F%d" % (lid, i + 1), "representations": {"ar": {"language": "ar", "value": f}},
                       "grammaticalFeatures": feats, "claims": {}} for i, (f, feats) in enumerate(forms)],
            "senses": [{"id": "%s-S%d" % (lid, i + 1), "glosses": g, "claims": c} for i, (g, c) in enumerate(senses)]}


def _gl(**kw):
    return {k: {"language": k, "value": v} for k, v in kw.items()}


WD_LEXEMES = [
    _lex("L1491400", "قَصَلَ", "Q24905",
         senses=[(_gl(ar="قَطَعَ الشيءَ من أصله.", en="to cut off"), {})],
         forms=[("يَقْصِلُ", ["Q192613", "Q110786"]), ("قَصَلَ", [])],
         claims={"P5831": [{"mainsnak": {"datavalue": {"value": {"text": "قَصَلَ الزرعَ.", "language": "ar"}}},
                            "qualifiers": {"P6072": [{"datavalue": {"value": {"entity-type": "sense",
                                                                              "id": "L1491400-S1"}}}]}}]}),
    _lex("L2", "جَزَّ", "Q24905",
         senses=[(_gl(ar="قَطَعَ."), {"P5973": [{"mainsnak": {"datavalue": {"value": {"entity-type": "sense",
                                                                                     "id": "L1491400-S1"}}}}]})]),
    _lex("L3", "كِتَاب", "Q1084", senses=[(_gl(en="book"), {})], forms=[("كُتُب", ["Q146786"])]),
    _lex("L4", "book", "Q1084", senses=[(_gl(en="a written work"), {})], lang="Q1860"),
    _lex("L5", "لِمَاذَا", "Q36224", forms=[("لماذا", [])])]


def wd_dump(lexemes):
    import bz2
    body = "[\n" + ",\n".join(json.dumps(x, ensure_ascii=False) for x in lexemes) + "\n]\n"
    return bz2.compress(body.encode("utf-8"))


class ArabicWikidata(Own):
    def setUp(self):
        super().setUp()
        owndict.build("ar.wikidata", src=self.write("wd.json.bz2", wd_dump(WD_LEXEMES)), say=lambda *a: None)

    def test_lexemes_of_arabic_with_their_arabic_glosses(self):
        self.assertEqual([x["id"] for x in owndict.sources("ar")], ["ar.wiktionary", "ar.wikidata"])
        e = owndict.entries("ar", "قصل")
        self.assertEqual([(x["source"], x["headword"], x["pron"], x["pos"]) for x in e],
                         [("ar.wikidata", "قَصَلَ", "قَصَلَ", "verb")])
        s = e[0]["senses"][0]
        self.assertEqual((s["definition"], s["examples"]), ("قَطَعَ الشيءَ من أصله.", ["قَصَلَ الزرعَ."]))
        # a form reaches its lemma; a synonym named by its sense is that sense's lemma
        self.assertEqual([(x["headword"], x["via"]) for x in owndict.entries("ar", "يقصل")], [("قَصَلَ", "form")])
        self.assertEqual(owndict.entries("ar", "جز")[0]["senses"][0]["synonyms"], ["قَصَلَ"])
        # a sense glossed only in English is no sense of Arabic's own dictionary; a lexeme of another language and
        # one with no sense are not entries
        self.assertEqual(owndict.entries("ar", "كتاب"), [])
        self.assertEqual(owndict.entries("ar", "كتب"), [])
        self.assertEqual(owndict.entries("ar", "book"), [])
        self.assertEqual(owndict.entries("ar", "لماذا"), [])
        y = owndict.sources("ar")[1]["yield"]
        self.assertEqual((y["lexemes"], y["with_senses"], y["senses_in_arabic"], y["senses_in_other_languages_only"],
                          y["forms_of_entries"], y["forms_all"]), (4, 2, 2, 1, 1, 4))

    def test_credited_cc0_with_its_dated_dump(self):
        whose, lic = notices.own_dict_credits()["own:ar.wikidata"]
        self.assertIn("Wikidata", whose)
        self.assertIn("CC0", lic)
        works = [str(w) for w in notices.own_dict_works(notices.own_dict_credits()) if "lexeme" in str(w)]
        self.assertTrue(works and "wikidata-20261216-lexemes.json.bz2" in works[0] and "SHA-1" in works[0], works)


ZH_SOUNDS = [
    {"word": "這隻", "lang_code": "zh", "pos": "pron", "senses": [{"glosses": ["這個"]}],
     "sounds": [{"zh_pron": "liá-chak", "tags": ["Hakka", "Sixian", "Phak-fa-su"]},
                {"ipa": "/li̯a³¹ t͡sak̚²/", "tags": ["Hakka", "Sixian"]}]},
    {"word": "法語", "lang_code": "zh", "pos": "noun", "senses": [{"glosses": ["法國的語言"]}],
     "sounds": [{"zh_pron": "fǎyǔ，fàyǔ", "tags": ["Mandarin", "Standard-Chinese", "Pinyin"]},
                {"zh_pron": "faat³ jyu⁵", "tags": ["Cantonese", "Jyutping"]}]},
    {"word": "這", "lang_code": "zh", "pos": "pron", "senses": [{"glosses": ["指較近的人或事物"]}],
     "sounds": [{"zh_pron": "ze⁴", "tags": ["Mandarin", "Chengdu", "Sichuanese", "Pinyin"]},
                {"zh_pron": "zhè", "tags": ["Mandarin", "Standard-Chinese", "Pinyin"]},
                {"zh_pron": "zhèi (zhe⁴, zhei⁴)", "tags": ["Mandarin", "Standard-Chinese", "Pinyin"]}]},
    {"word": "嗎", "lang_code": "zh", "pos": "particle", "senses": [{"glosses": ["疑問語氣詞"]}],
     "sounds": [{"zh_pron": "ma (ma⁵／ma⁰)", "tags": ["Mandarin", "Standard-Chinese", "Pinyin"]}]}]


class ChineseSounds(Own):
    """Lane sound (turn 6): Chinese `pron` is Mandarin's Pinyin only -- never another variety's (這隻's Hakka IPA)
    -- and one reading a row: several as several (`prons`), the page's first first; `pron` is that first."""

    def test_mandarin_pinyin_only_one_reading_a_row(self):
        owndict.build("zh.wiktionary", src=self.write("zh.jsonl.gz", kaikki(ZH_SOUNDS)), say=lambda *a: None)
        got = {w: [(e["pron"], e["prons"]) for e in owndict.entries("zh", w, via_forms=False)]
               for w in ("這隻", "法語", "這", "嗎")}
        self.assertEqual(got, {"這隻": [("", [])], "法語": [("fǎyǔ", ["fǎyǔ", "fàyǔ"])],
                               "這": [("zhè", ["zhè", "zhèi"])], "嗎": [("ma", ["ma"])]})
        c = sqlite3.connect(owndict.path_for("zh.wiktionary"))
        self.assertFalse(c.execute("SELECT 1 FROM entry WHERE sound LIKE '%，%' OR sound LIKE '%(%'").fetchone())


class ChineseSimplified(unittest.TestCase):
    """The bilingual dictionary (lib/getdict.py): a traditional page lists the simplified spelling of its ALTERNATIVE
    forms (媸 lists 這, an old variant, and so 这) -- lane units found 这 -> 媸, 吗 -> 咩, 没 -> 歿 (34 wrong lemmas in
    100 sentences). Such a row is written only for a spelling nothing else leads: 这 reaches 這, the page whose own
    simplified form it is."""

    def test_a_simplified_spelling_reaches_its_own_traditional_character(self):
        import getdict, lookup, tempfile, shutil
        from unittest.mock import patch
        def alt(word, simp):
            return {"word": word, "pos": "character", "lang_code": "zh", "senses": [{"glosses": ["x"]}],
                    "forms": [{"form": simp, "tags": ["alternative", "Simplified-Chinese"]}]}
        def own(word, simp, gloss):
            return {"word": word, "pos": "character", "lang_code": "zh", "senses": [{"glosses": [gloss]}],
                    "forms": [{"form": simp, "tags": ["Simplified-Chinese"]}]}
        recs = [alt("媸", "这"), alt("咩", "吗"), alt("歿", "没"), alt("氼", "没"), alt("嚟", "来"),
                own("這", "这", "this"), own("嗎", "吗", "question particle"), own("沒", "没", "not have"),
                alt("𤆍", "𬉼")]
        tmp = tempfile.mkdtemp(prefix="zh-simp-")
        self.addCleanup(shutil.rmtree, tmp, True)
        src, db = os.path.join(tmp, "zh.jsonl"), os.path.join(tmp, "zh.db")
        with open(src, "w", encoding="utf-8") as f:
            for r in recs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        getdict.convert(src, "zh", db, say=lambda *a: None)
        c = sqlite3.connect(db)
        def leads(w):
            return sorted(h for (h,) in c.execute(
                "SELECT e.headword FROM form f JOIN entry e ON e.id = f.entry_id WHERE f.form = ?", (w,)))
        self.assertEqual((leads("这"), leads("吗"), leads("没")), (["這"], ["嗎"], ["沒"]))
        # where nothing else leads the spelling, its alternative row stays: it is the only way in
        self.assertEqual(leads("𬉼"), ["𤆍"])
        self.assertEqual(getdict.rules_for("zh"), 2)       # a dict/zh.db built before is offered a rebuild



# THE POINTER TO THE PARTS (English Wiktionary's {{&lit}}, Chinese Wiktionary's 仅按字面意思): what is left of a
# line when it is taken out, "" when the line is nothing else
POINTERS = [
    ("Used other than figuratively or idiomatically: see live, in.", ""),
    ("used other than figuratively or idiomatically: see 八 (hachi “eight”) and 丁 (chō) or 丁 (-chō)", ""),
    ("Used other than as an idiom, see the individual lemmas.", ""),
    ("Used other than figuratively or idiomatically: بد (bad, “bad”) + رنگ (rang, “color”).", ""),
    ("old cow; used other than figuratively or idiomatically: see 老 (lǎo), 牛 (niú).", "old cow"),
    ("To draw inward using suction. Used other than figuratively or idiomatically: see suck, in.",
     "To draw inward using suction."),
    ("An upward location. (Used other than figuratively or idiomatically: see up, above.)", "An upward location."),
    ("quarter of a pound (pound-weight): Used other than figuratively or idiomatically: see quart, de, livre.;",
     "quarter of a pound (pound-weight)"),
    ("呼ばれる: be treated to (a meal); Used other than figuratively or idiomatically: see 呼ぶ, れる.",
     "呼ばれる: be treated to (a meal)"),
    ("Often used other than figuratively or idiomatically: an assault that is verbal.", "an assault that is verbal."),
    ("Used other than as an idiom; generally followed by of: beyond the extent or limits.",
     "beyond the extent or limits."),
    ("仅按字面意思，并无比喻或俗语义；参见人品、問題／问题 (wèntí)。", ""),
    ("僅按字面意思，並無比喻或俗語義；參見點／点、茶 (chá)。", ""),
    ("仅按字面意思，并无比喻或俗语义；参见二 (èr)、百、五 (wǔ)：二百五十", "二百五十"),
    ("To reside on the premises of one's employer.", "To reside on the premises of one's employer."),
    ("字面意思是「屋內的人」，用於對他人稱自己的妻子。", "字面意思是「屋內的人」，用於對他人稱自己的妻子。"),
]


class LiteralPointer(unittest.TestCase):
    """lane j2 (TODOs/a0.8.7-pages/j2/report.md point 4): "live in" -> in, "is it" -> lo, "I can't" -> emotivo, read
    from the line "Used other than figuratively or idiomatically: see live, in" as if it listed synonyms."""

    def test_the_pointer_is_taken_out_of_a_line(self):
        self.assertEqual([owndict.unpoint(a) for a, _b in POINTERS], [b for _a, b in POINTERS])

    def test_the_build_keeps_a_line_s_definition_and_a_pointer_alone_as_it_is(self):
        import getdict, tempfile, shutil
        recs = [{"word": "老牛", "pos": "noun", "lang_code": "zh", "senses": [
                    {"glosses": ["old cow; used other than figuratively or idiomatically: see 老 (lǎo), 牛 (niú)."],
                     "examples": [{"text": "老牛吃嫩草", "english": "an old cow eats young grass"}]},
                    {"glosses": ["old man"]}]},
                {"word": "八丁", "pos": "noun", "lang_code": "zh", "senses": [
                    {"glosses": ["Used other than figuratively or idiomatically: see 八, 丁."]}]}]
        tmp = tempfile.mkdtemp(prefix="zh-lit-")
        self.addCleanup(shutil.rmtree, tmp, True)
        src, db = os.path.join(tmp, "zh.jsonl"), os.path.join(tmp, "zh.db")
        with open(src, "w", encoding="utf-8") as f:
            for r in recs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        getdict.convert(src, "zh", db, say=lambda *a: None)
        c = sqlite3.connect(db)
        self.assertEqual(dict(c.execute("SELECT headword, sense FROM entry")),
                         {"老牛": "old cow\nold man", "八丁": "Used other than figuratively or idiomatically: see 八, 丁."})
        # the example stays on its line, found by the line's definition
        self.assertEqual(list(c.execute("SELECT sense, text FROM example")), [(0, "老牛吃嫩草")])


class ChinesePointer(Own):
    """Chinese Wiktionary's own pointer to the parts (仅按字面意思，并无比喻或俗语义；参见…, 74 senses): no sense of the
    phrase in its own dictionary; what follows its colon, a literal meaning, is kept."""

    def test_the_own_edition_s_pointer_is_no_sense(self):
        recs = [{"word": "炒魷魚", "lang_code": "zh", "pos": "verb", "senses": [
                    {"glosses": ["仅按字面意思，并无比喻或俗语义；参见炒 (chǎo)、魷魚／鱿鱼 (yóuyú)。"]},
                    {"glosses": ["解僱"]}]},
                {"word": "二百五", "lang_code": "zh", "pos": "num", "senses": [
                    {"glosses": ["仅按字面意思，并无比喻或俗语义；参见二 (èr)、百、五 (wǔ)：二百五十"]}]},
                {"word": "點茶", "lang_code": "zh", "pos": "verb", "senses": [
                    {"glosses": ["僅按字面意思，並無比喻或俗語義；參見點／点、茶 (chá)。"]}]}]
        owndict.build("zh.wiktionary", src=self.write("zh.jsonl.gz", kaikki(recs)), say=lambda *a: None)
        got = {w: [[s["definition"] for s in e["senses"]] for e in owndict.entries("zh", w, via_forms=False)]
               for w in ("炒魷魚", "二百五", "點茶")}
        self.assertEqual(got, {"炒魷魚": [["解僱"]], "二百五": [["二百五十"]], "點茶": []})


class JapaneseCharacter(unittest.TestCase):
    """lane core: on a `character` page the head template's parenthesis is the kanji's school grade (車 "First grade
    kyōiku kanji", 君 "Third grade kyōiku kanji"), 1,271 rows of dict/ja.db where a sound belongs. A label is no
    sound: such a row has no translit; the word pages beside them keep theirs (君 kimi)."""

    def test_a_grade_label_is_no_romanisation(self):
        import getdict
        def rec(word, pos, name, paren):
            return {"word": word, "pos": pos, "lang_code": "ja",
                    "head_templates": [{"name": name, "args": {}, "expansion": "%s • (%s)" % (word, paren)}]}
        got = [getdict._translit(rec("車", "character", "ja-kanji", "First grade kyōiku kanji")),
               getdict._translit(rec("庭", "character", "ja-kanji", "Third grade kyōiku kanji")),
               getdict._translit(rec("常", "character", "ja-kanji", "Jōyō kanji")),
               getdict._translit(rec("〆", "character", "ja-kanji", "shime")),
               getdict._translit(rec("君", "noun", "ja-noun", "kimi")),
               getdict._translit(rec("常用漢字", "noun", "ja-noun", "jōyō kanji"))]
        self.assertEqual(got, ["", "", "", "shime", "kimi", "jōyō kanji"])
        self.assertEqual(getdict.rules_for("ja"), 2)        # a dict/ja.db built before is offered a rebuild


class PersianRomanization(unittest.TestCase):
    """The bilingual dictionary (lib/getdict.py): a Persian page's head gives its romanization twice, the classical
    register first and Iran's second (مثل: misl-i / mesl-e); the build keeps Iran's, the register Parseh reads."""

    def test_iran_s_romanization_over_the_classical(self):
        import getdict
        prep = {"word": "مثل", "lang_code": "fa", "pos": "prep",
                "forms": [{"form": "misl-i", "tags": ["romanization"]}, {"form": "mesl-e", "tags": ["romanization"]},
                          {"form": "мисли", "tags": ["Cyrillic", "Tajik"]}],
                "head_templates": [{"name": "head", "args": {"1": "fa", "tr": "misl-i /mesl-e"}}]}
        self.assertEqual(getdict._translit(prep), "mesl-e")
        self.assertEqual(getdict._translit({"lang_code": "fa", "head_templates": [
            {"name": "head", "args": {"1": "fa", "tr": "misl-i /mesl-e"}}]}), "mesl-e")

    def test_a_persian_dictionary_built_before_it_is_offered_a_rebuild_and_no_other(self):
        # the romanization is written at the build: a user's dict/fa.db made by a0.8.6 says so in Settings
        # (Rebuild), and only Persian's -- the other ten were built by the same rules as now
        import getdict, lookup, lookuppage, tempfile, shutil
        from unittest.mock import patch
        from test_wordpack import make_dict
        self.assertEqual((getdict.rules_for("fa"), getdict.rules_for("zh"), getdict.rules_for("it")), (2, 2, 1))
        tmp = tempfile.mkdtemp(prefix="fa-rules-")
        self.addCleanup(shutil.rmtree, tmp, True)
        with patch.object(lookup, "DICT_DIR", tmp):
            for code in ("fa", "it"):
                make_dict(lookup.path_for(code), [(1, "x", "noun", "y", [])], meta={"rules": "1"})
            self.assertEqual((lookuppage.older("fa"), lookuppage.older("it")), ("rules", ""))
            make_dict(lookup.path_for("fa"), [(1, "x", "noun", "y", [])], meta={"rules": "2"})
            self.assertEqual(lookuppage.older("fa"), "")
        with open(getdict.__file__, encoding="utf-8") as f:
            self.assertIn('("rules", str(rules_for(L.code)))', f.read())
        one = {"lang_code": "fa", "forms": [{"form": "masal", "tags": ["romanization"]}]}
        self.assertEqual(getdict._translit(one), "masal")
        # another language's first romanization stays its own
        self.assertEqual(getdict._translit({"lang_code": "hi", "forms": [{"form": "gayā", "tags": ["romanization"]},
                                                                      {"form": "gaya", "tags": ["romanization"]}]}),
                         "gayā")


class English(Own):
    """English's own dictionary is its bilingual one (dict/en.db): read in place, nothing fetched for it."""

    def setUp(self):
        super().setUp()
        c = sqlite3.connect(os.path.join(self.tmp, "dict", "en.db"))
        c.executescript("""
            CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT NOT NULL, translit TEXT NOT NULL DEFAULT '',
                ipa TEXT NOT NULL DEFAULT '', reading TEXT NOT NULL DEFAULT '', pos TEXT NOT NULL DEFAULT '',
                sense TEXT NOT NULL DEFAULT '', sense_tags TEXT NOT NULL DEFAULT '', head TEXT NOT NULL DEFAULT '');
            CREATE TABLE form (form TEXT NOT NULL, entry_id INTEGER NOT NULL, note TEXT NOT NULL DEFAULT '',
                roman TEXT NOT NULL DEFAULT '', ipa TEXT NOT NULL DEFAULT '');
            CREATE TABLE example (entry_id INTEGER NOT NULL, sense INTEGER NOT NULL, text TEXT NOT NULL,
                trans TEXT NOT NULL, ref TEXT NOT NULL DEFAULT '');
            INSERT INTO meta VALUES ('entries', '4');
            INSERT INTO entry (id, headword, ipa, pos, sense, sense_tags) VALUES
                (1, 'hand', '/hænd/', 'noun', 'The part of the arm below the wrist.
A worker.', '
figuratively'),
                (2, 'give up', '', 'verb', 'To stop trying.', 'idiomatic'),
                (3, 'live in', '', 'verb', 'To reside on the premises of one''s employer.
Used other than figuratively or idiomatically: see live, in.', 'intransitive
'),
                (4, 'Christmas present', '', 'noun', 'Used other than figuratively or idiomatically: see Christmas, present.', '');
            INSERT INTO form VALUES ('hands', 1, 'plural', '', '');
            INSERT INTO example VALUES (1, 1, 'All hands on deck.', '', '');
        """)
        c.commit()
        c.close()

    def test_read_in_place_with_the_contracts_shapes(self):
        self.assertTrue(owndict.available("en"))
        e = owndict.entries("en", "Hands")
        self.assertEqual([(x["headword"], x["pron"], x["via"], x["source"]) for x in e],
                         [("hand", "/hænd/", "form", "en.bilingual")])
        s = e[0]["senses"]
        self.assertEqual([(x["definition"], x["labels"], x["examples"]) for x in s],
                         [("The part of the arm below the wrist.", [], []),
                          ("A worker.", ["figuratively", "figurative"], ["All hands on deck."])])
        # a phrase whose page only points at its parts is still a phrase of the file (its translation tables)
        self.assertEqual(list(owndict.multiword("en")), [("en.bilingual:2", "give up", "phrase"),
                                                         ("en.bilingual:3", "live in", "phrase"),
                                                         ("en.bilingual:4", "Christmas present", "phrase")])
        self.assertEqual(owndict.entry("en", "en.bilingual:1")["headword"], "hand")
        self.assertEqual(owndict.fetched("en"), [])                     # no row, no download of its own
        self.assertTrue(owndict.installed("en.bilingual"))

    def test_a_pointer_to_the_parts_is_no_sense(self):
        # "Used other than figuratively or idiomatically: see live, in" (English Wiktionary's &lit) points at the
        # parts: it is no definition of the phrase, and an entry that says nothing else has no own sense
        e = owndict.entries("en", "live in")
        self.assertEqual([[s["definition"] for s in x["senses"]] for x in e],
                         [["To reside on the premises of one's employer."]])
        self.assertEqual(owndict.entries("en", "Christmas present"), [])


if __name__ == "__main__":
    unittest.main()
