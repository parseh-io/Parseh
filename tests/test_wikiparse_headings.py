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


def page(code, title, text):
    return wikiparse.parse_page(title, text, wikiparse.load_recipe("%s.ownwiki.json" % code))


SALAM = """==فارسی==
===[[file:Nuvola apps bookcase2.png|40px]]  اسم===
#{{sense|احوال‌پرسی}} واژه‌ای که بر زبان آورده می‌شود. {{l|fa|تحیت}} و {{l|fa|درود}}، {{l|fa|حبیب}}.
#{{sense|فقه}} سه {{l|fa|جمله}}‌ای که با سلام آغاز می‌شود.
#{{sense|قدیمی}} {{l|fa|پاکی}} {{l|fa|رهایی}} از {{l|fa|عیب}} و {{l|fa|آفت}}
====متضاد====
* {{l|fa|خدانگهدار}}، {{l|fa|خداحافظ}}، {{l|fa|بدرود}}
====واژه‌های مشتق‌شده====
* {{l|fa|سلام کردن}}: (مصدر لازم) {{l|fa|درود گفتن}} به کسی؛ {{l|fa|سلام‌علیک}}.
*{{انگلیسی}}: [[hello]]
* ترکی: {{l|tr|selam}}
"""


class TemplatesInsideALine(unittest.TestCase):
    """a0.8.8: the owner's screenshot of سلام, whose sense ended in «و ، .»."""

    def test_salam_is_whole(self):
        es = page("fa", "سلام", SALAM).entries
        self.assertEqual([(s["gloss"], s["labels"]) for s in es[0]["senses"]], [
            ("واژه‌ای که بر زبان آورده می‌شود. تحیت و درود، حبیب.", ["احوال‌پرسی"]),
            ("سه جمله‌ای که با سلام آغاز می‌شود.", ["فقه"]),
            ("پاکی رهایی از عیب و آفت", ["قدیمی"])])
        self.assertEqual(es[0]["senses"][0]["ant"], ["خدانگهدار", "خداحافظ", "بدرود"])
        self.assertIn(("compound-verb", "سلام کردن"), es[0]["related"])
        # the translations are no words of Persian's list
        self.assertFalse({"hello", "selam"} & {w for _k, w in es[0]["related"]})
        self.assertEqual([(e["word"], e["kind"], e["senses"][0]["gloss"]) for e in es[1:]],
                         [("سلام کردن", "compound-verb", "(مصدر لازم) درود گفتن به کسی؛ سلام‌علیک.")])

    def one(self, code, line, title="چیز"):
        head = {"fa": "==فارسی==\n===اسم===\n", "ar": "== {{اللغة|عربية}} ==\n=== المعاني ===\n",
                "ca": "== {{-ca-}} ==\n=== Nom ===\n", "hi": "== हिन्दी ==\n=== संज्ञा ===\n"}[code]
        pg = page(code, title, head + line + "\n")
        return pg, [(s["gloss"], s["labels"]) for e in pg.entries for s in e["senses"]]

    def test_labels(self):
        self.assertEqual(self.one("fa", "#{{قدیم}}: ذکر نام.")[1], [("ذکر نام.", ["قدیم"])])
        self.assertEqual(self.one("hi", "# {{विषय|hi|गणित}} [[चौकोर]]", "वर्ग")[1], [("चौकोर", ["गणित"])])
        self.assertEqual(self.one("ca", "# {{marca|ca|antic}} Cosa.", "cosa vella")[1], [("Cosa.", ["antic"])])

    def test_a_template_that_is_a_word_of_the_sentence(self):
        self.assertEqual(self.one("ar", "# في {{لهجة خليجية}} و{{لهجة عراقية|بصراوية}}: [[ربان]].", "سردال")[1][0][0],
                         "في اللهجة الخليجية واللهجة العراقية (بصراوية): ربان.")
        self.assertEqual(self.one("ca", "# {{cognom|ca|toponímic}}", "Barcelona")[1],
                         [("Cognom d’origen toponímic.", ["cognom"])])

    def test_a_form_is_a_form_row(self):
        self.assertEqual(self.one("ar", "# {{مع-ض-م-ذ-غ|سَيَّرَ}}", "يُسَيِّرُ")[0].forms,
                         [("يُسَيِّرُ", "سَيَّرَ", ["verb-form"])])
        self.assertEqual(self.one("ca", "# {{forma-|diminutiva|ca|plana}}", "planeta")[0].forms,
                         [("planeta", "plana", ["diminutive"])])
        # an English word under the Persian heading by mistake is no form of a Persian one
        self.assertEqual(self.one("fa", "# {{گذشته|abandon}}", "abandoned")[0].forms, [])

    def test_a_quotation_and_the_synonyms_of_a_sense(self):
        pg, _s = self.one("ca", "# Paraula.\n#: {{ex-cit|ca|El '''mot''' just.|ref=Brossa, 1978, {{ISBN|97}}.}}", "mot")
        self.assertEqual(pg.entries[0]["senses"][0]["examples"], [{"text": "El mot just.", "ref": "Brossa, 1978"}])
        pg, _s = self.one("hi", "# दिन का अंत\n#: {{syn|hi|शाम|संध्या}}", "साँझ")
        self.assertEqual(pg.entries[0]["senses"][0]["syn"], ["शाम", "संध्या"])

    def test_a_form_with_a_remark_keeps_both(self):
        pg, got = self.one("ca", "# {{forma-a|ca|marrà}} {{q|mascle d'ovella}}", "mardà")
        self.assertEqual((pg.forms, got), ([("mardà", "marrà", ["form"])], [("(mascle d'ovella)", [])]))

    def test_a_line_that_is_only_grammar_goes_and_its_synonyms_stay(self):
        pg, _s = self.one("ar", "# {{مبالغة|حَمّ}}.\n# القرب والود.\n# غضب:\n=== مرادفات ===\n* [[قَرِيْب]]", "حَمِيْم")
        e = pg.entries[0]
        wikiparse._clean_glosses(e, wikiparse.load_recipe("ar.ownwiki.json"), {})
        self.assertEqual([(s["gloss"], s.get("syn")) for s in e["senses"]], [("القرب والود.", ["قَرِيْب"]), ("غضب:", None)])

    def test_the_word_that_announces_a_field_goes_with_the_template_only(self):
        rx = wikiparse.load_recipe("fa.ownwiki.json")
        for line, want in (("# حوزه: {{ورزش}}: نوعی برف‌سُره.", ("نوعی برف‌سُره.", ["ورزش"])),
                           ("# حوزه: [پزشکی] دارویی آرام‌بخش.", ("حوزه: [پزشکی] دارویی آرام‌بخش.", []))):
            pg, _s = self.one("fa", line, "نمونه")
            e = pg.entries[0]
            wikiparse._clean_glosses(e, rx, {})
            self.assertEqual([(s["gloss"], s["labels"]) for s in e["senses"]], [want])

    def test_a_headword_and_its_part_of_speech_alone_are_no_sense(self):
        pg, _s = self.one("ar", "# أَسْوَأُ: {{اسم}}", "أَسْوَأ")
        e = pg.entries[0]
        wikiparse._clean_glosses(e, wikiparse.load_recipe("ar.ownwiki.json"), {})
        self.assertEqual(e["senses"], [])

    def test_a_verse_is_an_example_and_its_place_alone_is_not(self):
        pg, _s = self.one("ar", "# نقبها.\n#: {{قرآن|الفجر|9|النص=جَابُوا الصَّخْرَ}}\n#: {{قرآن|الأعراف|57}}", "جَابَ")
        self.assertEqual([x["text"] for x in pg.entries[0]["senses"][0]["examples"]], ["«جَابُوا الصَّخْرَ» (الفجر: 9)"])

    def test_a_name_is_labelled_and_keeps_the_pages_order(self):
        _pg, got = self.one("ca", "# [[ciutat|Ciutat]] del món.\n# {{cognom|ca|toponímic}}\n# {{prenom|ca|f}}", "Barcelona")
        self.assertEqual(got, [("Ciutat del món.", []), ("Cognom d’origen toponímic.", ["cognom"]),
                               ("Prenom femení.", ["prenom"])])

    def test_the_recipes_rule_wins_over_the_shared_table(self):
        rx = {"ca": wikiparse.load_recipe("ca.ownwiki.json")}
        # Catalan's {{e}} links a word with its language, by its recipe; {{m}} is the shared one
        self.assertEqual(self.one("ca", "# Conjunt de {{e|ca|casa|cases}}.", "mot")[1], [("Conjunt de cases.", [])])
        self.assertIs(wikiparse.template_rule("m", ["ca", "casa"], rx["ca"]), wikiparse.COMMON["m"])
        # a recipe that gives a shared name another meaning is obeyed
        rx["ca"].templates["q"] = {"text": "«{1}»"}
        self.assertEqual(wikiparse.read_line("# Diu {{q|hola}}.", rx["ca"])[0], "# Diu «hola».")

    def test_a_remark_before_a_list_is_no_word_of_it(self):
        pg = page("ca", "cagada", "== {{-ca-}} ==\n=== Nom ===\n# Acció.\n{{-comp-}}\n* {{q|errada}}: [[cagada l'hemus]], [[cagada pastoret]]\n")
        self.assertEqual([(e["word"], e["related"]) for e in pg.entries],
                         [("cagada", [("idiom", "cagada l'hemus"), ("idiom", "cagada pastoret")])])

    def test_a_template_nobody_knows(self):
        pg, got = self.one("fa", "#{{نشناخته}}: ذکر نام.")
        self.assertEqual((got, pg.unknown_templates), ([("ذکر نام.", [])], ["نشناخته"]))      # at the head: a label
        self.assertEqual(self.one("fa", "#پاکی، {{نشناخته}} و {{نشناخته|فا}}.")[1], [("پاکی.", [])])      # items of a list
        # a word of the sentence is gone: the sentence goes, the one before it stays
        self.assertEqual(self.one("fa", "#ذکر نام خدا. رهایی از {{نشناخته}} بزرگ.")[1], [("ذکر نام خدا.", [])])
        self.assertEqual(self.one("fa", "#رهایی از {{نشناخته}} بزرگ. ذکر نام خدا.")[1], [])        # what follows leans on it
        pg, got = self.one("fa", "#رهایی از {{نشناخته}} و {{نشناخته}}")
        self.assertEqual((got, pg.lines_read["lost_to_an_unknown_template"]), ([], 1))

    def test_a_reference_goes_without_a_trace(self):
        self.assertEqual(self.one("ar", "# كلُّ رائحة ({{مرجع:العين}}).<ref>{{استشهاد ويب|عنوان=س}}</ref>", "بُخَار")[1],
                         [("كلُّ رائحة.", [])])

    def test_a_picture_is_no_word(self):
        self.assertEqual(self.one("ar", "# يفرز البول[[ملف:Gray1120.png|تصغير]]", "كُلْيَة")[1], [("يفرز البول", [])])

    def test_a_long_text_is_cut_after_a_word_and_says_so(self):
        import owndict
        self.assertEqual(owndict._cut("una frase curta", 15), "una frase curta")
        self.assertEqual(owndict._cut("una frase, curta de debò", 12), "una frase…")

    def test_a_line_with_no_template_is_read_as_it_was(self):
        self.assertEqual(self.one("fa", "#پاکی ، رهایی ( ) از عیب")[1], [("پاکی ، رهایی ( ) از عیب", [])])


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
