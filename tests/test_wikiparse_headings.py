# SPDX-License-Identifier: GPL-3.0-or-later
"""The definitions an edition holds and the parser did not take (the audit of 12-25, every page of fa, ar, hi and ca
with the language's section and no sense): a heading that is the page's own word, a heading that names the word and
its part of speech, the headings the editions write that the recipes did not know, a definition written under the
pronunciation, a numbered line in a pasted dictionary's section. Each page here is shaped as the dump's are."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
import wikiparse                                                 # noqa: E402


def senses(code, title, text):
    pg = wikiparse.parse_page(title, text, wikiparse.load_recipe("%s.ownwiki.json" % code))
    return [(e["pos"], [s["gloss"] for s in e["senses"]]) for e in pg.entries]


class TheWordsOwnHeading(unittest.TestCase):
    def test_a_heading_that_is_the_page_word_keeps_its_section(self):
        # کشور: an image and the word itself as a heading between the part of speech and the definition
        got = senses("fa", "کشور", "==فارسی==\n===[[file:Nuvola apps bookcase2.svg|40px]] اسم===\n"
                                   "=== [[File:Flag of Iran.svg|40px]] کشور===\n"
                                   "#(سیاسی): سرزمینی با مرزهای مشخص، پایتخت و تشکیلات [[سیاسی]] خاص.\n")
        self.assertEqual(got, [("noun", ["سرزمینی با مرزهای مشخص، پایتخت و تشکیلات سیاسی خاص."])])

    def test_the_word_with_its_vowels_as_a_heading(self):
        got = senses("ar", "رسغ", "== {{اللغة|عربية}} ==\n=== رُسغ ===\n# عظام مفصل بين الساق والقدم.\n")
        self.assertEqual([g for _p, g in got], [["عظام مفصل بين الساق والقدم."]])

    def test_a_heading_of_the_word_and_its_part_of_speech(self):
        self.assertEqual(senses("ar", "فقه", "== {{اللغة|عربية}} ==\n=== فِقْه (اِسْمٌ) ===\n"
                                             "# الفَهْم الْعَميق والفطنة.\n"),
                         [("noun", ["الفَهْم الْعَميق والفطنة."])])
        self.assertEqual(senses("hi", "साँझ", "== हिन्दी ==\n=== साँझ; संज्ञा; स्त्रीलिंग ===\n# सूरज डूबने का वक़्त\n"),
                         [("noun", ["सूरज डूबने का वक़्त"])])
        self.assertEqual(senses("hi", "चमकीला", "== हिन्दी ==\n=== चमकीला (camkīlā) ; विशेषण ===\n# जिसमें चमक हो ।\n"),
                         [("adj", ["जिसमें चमक हो ।"])])

    def test_markup_in_a_heading_is_not_its_text(self):
        self.assertEqual(senses("fa", "نعیم", "==فارسی==\n===<big>اسم</big>===\n# فراوانی نعمت و مال.\n"),
                         [("noun", ["فراوانی نعمت و مال."])])

    def test_an_example_under_the_word_as_a_heading_is_not_a_sense(self):
        # यादृच्छिक: the word as a heading over a sentence that uses it in bold
        got = senses("hi", "यादृच्छिक", "== हिन्दी ==\n=== विशेषण ===\n# [[क्रमरहित]], [[बेतरतीब]]\n=== यादृच्छिक ===\n"
                                        "# मैंने '''यादृच्छिक''' किसी लेख को पढ़ने लगा।\n")
        self.assertEqual(got, [("adj", ["क्रमरहित, बेतरतीब"])])

    def test_a_line_of_marks_left_by_a_comment_is_no_sense(self):
        # الشن: "# # <!--...-->", the definition left in a comment
        self.assertEqual(senses("fa", "الشن", "==فارسی==\n===الشن ===\n# # <!--نامی با ریشه ی ترکی است-->\n"), [])

    def test_a_section_name_in_bold_is_not_the_headword(self):
        # کافی: '''ریشه‌شناسی''' above the definitions, a heading written in bold
        pg = wikiparse.parse_page("کافی", "==فارسی==\n'''ریشه‌شناسی''' \nفارسی \n#بس کننده، بی نیازکننده.\n",
                                  wikiparse.load_recipe("fa.ownwiki.json"))
        self.assertEqual([(e["word"], [s["gloss"] for s in e["senses"]]) for e in pg.entries],
                         [("کافی", ["بس کننده، بی نیازکننده."])])

    def test_a_page_whose_word_is_a_section_name_keeps_it(self):
        self.assertEqual(senses("fa", "ترجمه", "==فارسی==\n===اسم===\n'''ترجمه'''\n# برگرداندن گفتار از زبانی به زبان دیگر.\n"),
                         [("noun", ["برگرداندن گفتار از زبانی به زبان دیگر."])])

    def test_another_word_as_a_heading_still_ends_the_section(self):
        self.assertEqual(senses("fa", "کشور", "==فارسی==\n===اسم===\n# سرزمین.\n===دیگری===\n# چیز دیگر.\n"),
                         [("noun", ["سرزمین."])])


class TheEditionsHeadings(unittest.TestCase):
    def test_persian(self):
        self.assertEqual(senses("fa", "پیهودن", "==فارسی==\n===کارواژه===\n# باطل کردن، لغو کردن.\n"),
                         [("verb", ["باطل کردن، لغو کردن."])])
        self.assertEqual(senses("fa", "ناجا", "==فارسی==\n===سرنام===\n# نیروی انتظامی جمهوری اسلامی ایران.\n")[0][0],
                         "abbrev")
        self.assertEqual(senses("fa", "خطرساز", "==فارسی==\n===تعریف===\n# چیزی که باعث ایجاد خطر می‌شود.\n"),
                         [("", ["چیزی که باعث ایجاد خطر می‌شود."])])

    def test_arabic(self):
        self.assertEqual(senses("ar", "حالا", "== {{اللغة|عربية}} ==\n=== ظرف ===\n# مباشرةً، فوراً، دون تأخير\n"),
                         [("adv", ["مباشرةً، فوراً، دون تأخير"])])
        self.assertEqual(senses("ar", "زمن", "== {{اللغة|عربية}} ==\n=== لغويا ===\n# الزمان والوقت\n"),
                         [("", ["الزمان والوقت"])])

    def test_hindi(self):
        self.assertEqual(senses("hi", "आज्ञायी", "== हिन्दी ==\n=== सरल अर्थ ===\n# ज्ञान रखने वाला।\n"),
                         [("", ["ज्ञान रखने वाला।"])])
        self.assertEqual(senses("hi", "हेलो", "== हिन्दी ==\n=== विस्मयादि बोधक ===\n# अभिवादन का शब्द\n")[0][0], "intj")

    def test_catalan(self):
        self.assertEqual(senses("ca", "-iss-", "== {{-ca-}} ==\n=== Infix ===\n"
                                               "# Infix que afegeix un matís diminutiu.\n")[0][1],
                         ["Infix que afegeix un matís diminutiu."])


class UnderThePronunciation(unittest.TestCase):
    def test_a_definition_with_no_part_of_speech_heading(self):
        got = senses("fa", "بچه", "==فارسی==\n===آوایش===\n*/بَچ/چِه/\n'''بچه'''\n"
                                  "#انسان یا حیوانی که هنوز بالغ نشده یا رشد نکرده است.\n#کودک، طفل، فرزند انسان.\n")
        self.assertEqual([g for _p, g in got], [["انسان یا حیوانی که هنوز بالغ نشده یا رشد نکرده است.",
                                                 "کودک، طفل، فرزند انسان."]])

    def test_the_entry_is_the_page_word_not_a_bold_line_before_it(self):
        pg = wikiparse.parse_page("عشق", "==فارسی==\n'''گونه‌های دیگر نوشتاری'''\n[[عاشق]]\n===آوایش===\n*/عِشق/\n"
                                         "#شیفتگی؛ دلدادگی؛ دلبستگی و دوستی مفرط.\n", wikiparse.load_recipe("fa.ownwiki.json"))
        self.assertEqual([(e["word"], [s["gloss"] for s in e["senses"]]) for e in pg.entries],
                         [("عشق", ["شیفتگی؛ دلدادگی؛ دلبستگی و دوستی مفرط."])])

    def test_syllables_and_a_romanisation_are_not_definitions(self):
        for line in ("#لُ", "#خَ جِ", "#زَ مِ", "#howleki", "#ثُ رَیْ یا", "#پَس پرَنَ"):
            self.assertEqual(senses("fa", "زخمه", "==فارسی==\n===آوایش===\n%s\n" % line), [], line)


def prose_recipe():
    rx = wikiparse.load_recipe("ar.ownwiki.json")       # off in the edition's recipe (the read of 12-25): on here
    rx.prose_defs = True
    return rx


class ADefinitionWrittenAsProse(unittest.TestCase):
    def test_off_for_arabic_after_the_read(self):
        self.assertFalse(wikiparse.load_recipe("ar.ownwiki.json").prose_defs)

    def test_the_first_sentence_labelled_prose(self):
        pg = wikiparse.parse_page("كم", "== [[عربية]] ==\n'''كم''' هو اسم استفهام يستفهم به عن أي عدد: كم بلدا زرت؟ "
                                       "و تكون خبرية بمعنى كثير.\n\n[[تصنيف:استفهام]]",
                                  prose_recipe())
        self.assertEqual([(e["word"], [(s["gloss"], s["labels"]) for s in e["senses"]]) for e in pg.entries],
                         [("كم", [("كم هو اسم استفهام يستفهم به عن أي عدد: كم بلدا زرت؟", [wikiparse.PROSE])])])

    def test_a_numbered_definition_wins_and_a_translation_line_is_no_prose(self):
        rx = prose_recipe()
        pg = wikiparse.parse_page("حقيبة", "== [[عربية]] ==\nالحقيبة هي شيء تحفظ فيه الكتب.\n# وعاء للسفر.\n", rx)
        self.assertEqual([s["gloss"] for s in pg.entries[0]["senses"]], ["وعاء للسفر."])
        pg = wikiparse.parse_page("طويل", "== {{اللغة|عربية}} ==\n'''صفة'''\n* طويل\n\nترجمة إنجلزية:[[long]]\n", rx)
        self.assertEqual(pg.entries, [])

    def test_the_headword_line_its_restatement_and_an_etymology_are_no_definition(self):
        rx = prose_recipe()
        for title, line in (("إيقاع", "إيقَاع (اسم مفرد، جمعه إيقَاعَات)"), ("حادثة", "الحادثة ."),
                            ("أشرار", "مشتقة من الجذر ش ر ر.")):
            pg = wikiparse.parse_page(title, "== [[عربية]] ==\n%s\n" % line, rx)
            self.assertEqual(pg.entries, [], line)
        pg = wikiparse.parse_page("إيقاع", "== [[عربية]] ==\nإيقَاع (اسم مفرد، جمعه إيقَاعَات)\n"
                                          "الإيقاع هو تتابع الأصوات على نظام معين.\n", rx)
        self.assertEqual([s["gloss"] for s in pg.entries[0]["senses"]], ["الإيقاع هو تتابع الأصوات على نظام معين."])

    def test_only_an_edition_that_says_so(self):
        pg = wikiparse.parse_page("کشور", "==فارسی==\nکشور سرزمینی با مرزهای مشخص است.\n",
                                  wikiparse.load_recipe("fa.ownwiki.json"))
        self.assertEqual(pg.entries, [])


class APastedDictionarysSection(unittest.TestCase):
    def test_a_numbered_line_in_it_is_a_sense(self):
        got = senses("hi", "तंबोलिन", "== हिन्दी ==\n=== शब्दसागर ===\n# पान बेचनेवाली स्त्री।\n")
        self.assertEqual([g for _p, g in got], [["पान बेचनेवाली स्त्री।"]])


class TheInventedDialect(unittest.TestCase):
    """Persian: a sense that says it is the invented "Bahari" dialect or the "Kuti" language is no sense, on any page
    (52 senses on 47 pages outside the categories that leave a page out whole: the coordinator's ruling of 12-25)."""

    def test_a_sense_of_the_dialect_is_not_a_sense(self):
        got = senses("fa", "دام", "==فارسی==\n===اسم===\n'''دام'''\n# بند، تله، تور ماهیگیری.\n"
                                  "# دام در [[زبان بهاری]] به معنی بام است.\n# در زبان کوتی به معنی حاکم.\n")
        self.assertEqual(got, [("noun", ["بند، تله، تور ماهیگیری."])])

    def test_another_dialects_sense_is_a_sense(self):
        self.assertEqual(senses("fa", "تاک", "==فارسی==\n===اسم===\n# در گویش گنابادی یعنی تنها.\n"),
                         [("noun", ["در گویش گنابادی یعنی تنها."])])

    def test_a_page_in_the_categories_stays_out_though_it_cites_a_dictionary(self):
        pg = wikiparse.parse_page("تاک", "==فارسی==\n===اسم===\n# درخت انگور.\n====منابع====\n*فرهنگ لغت معین\n"
                                        "[[رده:اسم‌های زبان بهاری]]\n", wikiparse.load_recipe("fa.ownwiki.json"))
        self.assertEqual(pg.outcome, "excluded")


if __name__ == "__main__":
    unittest.main()


class APersianPageWithoutItsOwnPart(unittest.TestCase):
    """M7 (round one of the owner's order, 2026-12-25 evening): Persian Wiktionary pages whose definitions stand
    outside the language's part -- Moin's lines pasted under the heading of the language the word came from, beside a
    Persian part that holds only its etymology, or a page with no language heading at all.  Read as the language's
    where its own part gives no definition and the page names one of the language's dictionaries, or has no heading
    of the level a language's takes; everything else stays as it was."""

    def outcome(self, title, text):
        pg = wikiparse.parse_page(title, text, wikiparse.load_recipe("fa.ownwiki.json"))
        return pg.outcome, [(e["pos"], [s["gloss"] for s in e["senses"]]) for e in pg.entries]

    def test_definitions_under_the_origins_heading_beside_an_empty_persian_part(self):
        got = self.outcome("قرمز", "(قِ مِ)\n\n==سنسکریت==\n\n===صفت===\n# سرخ، یکی از رنگ‌های سه گانة اصلی.\n"
                                   "====منابع====\n* فرهنگ لغت معین\n\n==فارسی==\n'''ریشه‌شناسی'''\n\nپهلوی\n")
        self.assertEqual(got, ("understood", [("adj", ["سرخ، یکی از رنگ‌های سه گانة اصلی."])]))

    def test_a_page_with_no_language_heading(self):
        got = self.outcome("نظر", "(نَ ظَ)\n\n* [[عربی]]\n\n===اسم===\n# فکر، اندیشه، رأی.\n#جهت، جنبه.\n"
                                  "====برگردان‌ها====\n*{{انگلیسی}}:[[thought]]\n")
        self.assertEqual(got, ("understood", [("noun", ["فکر، اندیشه، رأی.", "جهت، جنبه."])]))

    def test_a_page_read_whole_gives_no_form_rows(self):
        # ذخیره's page lists پول under its plural heading: read whole, such a row made پول a plural of ذخیره (12-25)
        pg = wikiparse.parse_page("ذخیره", "===اسم===\n# پس انداز، اندوخته.\n===جمع===\n# پول\n",
                                  wikiparse.load_recipe("fa.ownwiki.json"))
        self.assertEqual((pg.outcome, pg.forms), ("understood", []))

    def test_a_persian_part_with_its_own_definition_is_read_alone(self):
        got = self.outcome("دست", "==عربی==\n===اسم===\n# تعریف دیگر.\n====منابع====\n* فرهنگ لغت معین\n"
                                  "==فارسی==\n===اسم===\n# عضوی از بدن.\n")
        self.assertEqual(got, ("understood", [("noun", ["عضوی از بدن."])]))

    def test_another_languages_entry_that_names_no_persian_dictionary_stays_out(self):
        got = self.outcome("شک", "==عربی==\n===اسم===\n# تردید.\n==لارستانی==\n===اسم===\n# چیز دیگر.\n")
        self.assertEqual(got[0], "not_language")

    def test_translations_only_stay_without_a_definition(self):
        got = self.outcome("چقدر", "==فارسی==\n====برگردان‌ها====\n;{{ایتالیایی}}:[[quanto]]\n;{{انگلیسی}}: [[what]]\n")
        self.assertEqual(got, ("no_definition", []))

    def test_a_page_the_categories_leave_out_stays_out(self):
        got = self.outcome("بور", "===اسم===\n# سرخ.\n* فرهنگ لغت معین\n[[رده:زبان بهاری]]\n")
        self.assertEqual(got[0], "excluded")


class APersianSenseThatIsNoDefinition(unittest.TestCase):
    """M7's read (60 pages it lets in, two readers): a sense cut to a letter or a pointer to one (خ, نک ز), or one
    written without a Persian letter (Cousin, CABIN , CABANA) is no definition.  The recipe's gloss_drop, on every
    page at the build; a two-letter synonym (سر) stays."""

    def kept(self, glosses):
        rx = wikiparse.load_recipe("fa.ownwiki.json")
        e = {"senses": [{"gloss": g} for g in glosses]}
        wikiparse._clean_glosses(e, rx, {})
        return [s["gloss"] for s in e["senses"]]

    def test_dropped(self):
        self.assertEqual(self.kept(["خ", "نک ز", "نک خ", "Cousin", "CABIN , CABANA", "ز."]), [])

    def test_kept(self):
        self.assertEqual(self.kept(["سر", "فکر، اندیشه، رأی.", "نک عاطفت.", "حریص، طما"]),
                         ["سر", "فکر، اندیشه، رأی.", "نک عاطفت.", "حریص، طما"])


class APersianBoldLineThatVowelsTheTitle(unittest.TestCase):
    """M19 (the read of seed 1233, typed alone: تو showed the verb, never the pronoun): the تو page writes its pronoun
    under ===ضمیر=== with the bold line '''تُ''', the word's vowel without its last letter, as به writes '''بِ''' and
    زنده '''زَندِ'''.  A bold line that carries marks and is the title less its last letter is the title's vowelling:
    the entry is the title's, the bold line its hint.  A bold line of no marks (انگلیس on انگلیسی) or the whole word
    (دست‌افشاندن under دست) stays the headword."""

    PAGE = ("==فارسی==\n===ضمیر===\n'''%s'''\n#ضمیر شخصی منفصل، دوم شخص مفرد.\n"
            "===مصدر لازم===\n#پر ریختن مرغ در فصل معینی از سال.\n[[رده:واژه‌های فارسی]]\n")

    def words(self, title, bold):
        rx = wikiparse.load_recipe("fa.ownwiki.json")
        pg = wikiparse.parse_page(title, self.PAGE % bold, rx)
        return [(e["word"], e["pos"]) for e in pg.entries]

    def test_the_vowelled_start_is_the_title(self):
        self.assertEqual(self.words("تو", "تُ"), [("تو", "pron"), ("تو", "verb")])

    def test_a_bold_line_of_no_marks_stays(self):
        self.assertEqual(self.words("انگلیسی", "انگلیس")[0], ("انگلیس", "pron"))

    def test_the_whole_word_vowelled_stays(self):
        self.assertEqual(self.words("تو", "تُو")[0], ("تُو", "pron"))


class APersianLineOfSynonymsUnderItsPartOfSpeech(unittest.TestCase):
    """M23 (round three, the raw pages of the no_definition class): عزیز writes under ===صفت=== the line
    [[گرامی]]، [[نازنین]]، [[دوست‌داشتنی]] with no #, عدد under ===نام=== [[شمار]] ،[[شماره]]: a definition by
    synonyms.  A bare line of links in the language's script under a part of speech that has no numbered definition is
    that sense; a category link, a link in another script, or a line after a numbered definition is not."""

    def senses(self, title, body):
        rx = wikiparse.load_recipe("fa.ownwiki.json")
        pg = wikiparse.parse_page(title, "==فارسی==\n" + body + "\n====برگردان‌ها====\n* {{انگلیسی}}: [[dear]]\n", rx)
        return [(e["pos"], [s["gloss"] for s in e["senses"]]) for e in pg.entries]

    def test_a_line_of_synonyms_is_the_sense(self):
        self.assertEqual(self.senses("عزیز", "===صفت===\n\n[[گرامی]]، [[نازنین]]، [[دوست‌داشتنی]]\n"),
                         [("adj", ["گرامی، نازنین، دوست‌داشتنی"])])
        self.assertEqual(self.senses("عدد", "===نام===\n[[شمار]] ،[[شماره]]\n\n[[ماره]]\n"),
                         [("propn", ["شمار، شماره"])])          # the recipe reads نام as a name

    def test_not_a_category_another_script_or_after_a_definition(self):
        self.assertEqual(self.senses("حبشه", "===اسم===\n[[رده:اسم‌های فارسی]]\n"), [])
        self.assertEqual(self.senses("علامت", "===اسم===\n[[segnale]]\n"), [])
        self.assertEqual(self.senses("کاکه", "===اسم===\n# جوانمرد.\n[[راد]]\n"), [("noun", ["جوانمرد."])])


class ACatalanDefinitionThatMentionsAWord(unittest.TestCase):
    """M24 (round three, the raw pages of the no_definition class): pel and pels, the contractions of per with el and
    els, define themselves in {{def-meta|Contracció entre la preposició {{m|ca|per}} i l'article {{m|ca|el}}.}}: the
    mention {{m|ca|X}} inside is the word X, and the definition is read (113 such definitions in the dump)."""

    def test_the_mention_inside_a_definition(self):
        got = senses("ca", "pel", "== {{-ca-}} ==\n=== Contracció ===\n{{entrada|ca|contracció|g=m|plural|pels}}\n\n"
                                  "# {{def-meta|Contracció entre la preposició {{m|ca|per}} i l'article {{m|ca|el}}.}}\n")
        self.assertEqual(got, [("adp", ["Contracció entre la preposició per i l'article el."])])


class APersianBoldLineThatIsNoSpellingOfThePage(unittest.TestCase):
    """M39 (round four, point 2: آوردن, a page of seven numbered definitions, was built as «می ایستد», a stray bold
    line under its part of speech; 36 such entries, فیزیک for شم, عربی for مغلوط): a bold line under a part of
    speech names the entry only where it is a spelling of the page's word (the one holds the other, or they share
    45% of their letters in order: آلوده‌کردن on آلودگی‌کردن, آکادمی on آدکامی); otherwise the entry is the page's word (rules' bold_headword_related)."""

    def heads(self, title, body):
        rx = wikiparse.load_recipe("fa.ownwiki.json")
        pg = wikiparse.parse_page(title, "==فارسی==\n" + body + "\n", rx)
        return [(e["word"], e["pos"]) for e in pg.entries]

    def test_the_pages_word(self):
        self.assertEqual(self.heads("آوردن", "===مصدر فعل متعدی===\n'''می ایستد'''\n\n#کسی یا چیزی را آوردن.\n"),
                         [("آوردن", "verb")])

    def test_a_spelling_of_it(self):
        self.assertEqual(self.heads("آلودگی‌کردن", "===مصدر===\n'''آلوده‌کردن'''\n#آلوده ساختن.\n"),
                         [("آلوده‌کردن", "verb")])
        self.assertEqual(self.heads("آدکامی", "===اسم===\n'''آکادمی'''\n#فرهنگستان.\n"), [("آکادمی", "noun")])
