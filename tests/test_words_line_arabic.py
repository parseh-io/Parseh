#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE ARABIC TRANSLITERATION LINE (a0.8.5, TODOs/PROMPT-a0.8.5-seven-line-arabic.md): the seven proposals of the
investigation of 2,000 Tatoeba sentences, each on the sentence it was found in.

Stand-in dictionaries and a stand-in analyzer: no test reads a real pack, the network or an installed analyzer."""
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
sys.path.insert(0, HERE)

import lookup                                                    # noqa: E402
import wordgen                                                   # noqa: E402
import wordsound                                                 # noqa: E402

V = "active indicative past perfective "
RASAD = [("رصدت", V + "first-person masculine singular", "raṣadtu"),
         ("رصدت", V + "masculine second-person singular", "raṣadta"),
         ("رصدت", V + "feminine second-person singular", "raṣadti"),
         ("رصدت", V + "feminine singular third-person", "raṣadat"),
         ("رصدت", "first-person indicative masculine passive past perfective singular", "ruṣidtu")]
KANA = [("يكن", "active jussive masculine singular third-person", "yakun"),
        ("يكن", "active energetic masculine singular third-person", "yakunna"),
        ("يكن", "active feminine indicative jussive plural subjunctive third-person", "yakunna"),
        ("تكون", "active imperfective indicative masculine non-past second-person singular", "takūnu"),
        ("تكون", "active masculine second-person singular subjunctive", "takūna")]
AR = [("لم", "lamma", "verb", "to gather", []),
      ("لم", "lam", "particle", "not", []),
      ("رصد", "raṣada", "verb", "to watch", RASAD),
      ("هدد", "haddada", "verb", "to threaten", [("هدد", "active past perfective third-person masculine singular",
                                                    "haddada"),
                                                   ("هدد", "passive past perfective third-person masculine singular",
                                                    "huddida")]),
      ("قال", "qāla", "verb", "to say", [("قلت", V + "first-person masculine singular", "qultu"),
                                         ("قلت", V + "masculine second-person singular", "qulta")]),
      ("قال", "qāla", "verb", "to take a midday nap", [("قلت", V + "first-person masculine singular", "qiltu"),
                                                        ("قلت", V + "masculine second-person singular", "qilta")]),
      ("كان", "kāna", "verb", "to be", KANA),
      ("تكون", "takawwana", "verb", "to be formed", []),
      ("أكتب", "aktaba", "verb", "to dictate", []),
      ("كتب", "kataba", "verb", "to write", [("أكتب", "active first-person imperfective indicative non-past singular",
                                              "aktubu")]),
      ("شرطة", "šurṭa", "noun", "police", [("الشرطة", "definite", "aš-šurṭa")]),
      ("منطقة", "minṭaqa", "noun", "region", []),
      ("قبائل", "qabāʾil", "noun", "tribes", [("القبائل", "definite", "al-qabāʾil")]),
      ("سيارة", "sayyāra", "noun", "car", []),
      ("فاضل", "fāḍil", "name", "Fadil", []),
      ("في", "fī", "prep", "in", []),
      ("إلى", "ilā", "prep", "to", []),
      ("بيت", "bayt", "noun", "house", [("البيت", "definite", "al-bayt")]),
      ("شمس", "šams", "noun", "sun", [("الشمس", "definite", "aš-šams")]),
      ("مزيد", "mazīd", "noun", "more", []),
      ("عمل", "ʿamal", "noun", "work", []),
      ("شرب", "šurb", "noun", "drinking", []),
      ("مهمة", "muhimma", "noun", "task", []),
      ("حياة", "ḥayāh", "noun", "life", []),
      ("متوقع", "mutawaqqaʿ", "adj", "expected", []),
      ("نائم", "nāʾim", "adj", "asleep", []),
      ("صديق", "ṣadīq", "noun", "friend", [("صديقي", "dual construct oblique", "ṣadīqay")]),
      ("أم", "umm", "noun", "mother", []),
      ("أمي", "ummiyy", "adj", "illiterate", []),
      ("كم", "kam", "particle", "how much", []),
      ("هاتف", "hātif", "noun", "telephone", []),
      ("على", "ʿalā", "prep", "on", []),
      ("أنا", "ana", "pron", "I", []),
      ("هل", "hal", "particle", "whether", []),
      ("أخ", "aḫ", "noun", "brother", [("أخي", "construct", "aḫī")])]


def dictionary(path, entries):
    c = lookup.create(path)
    for i, (head, tr, pos, sense, forms) in enumerate(entries, 1):
        c.execute("INSERT INTO entry (id, headword, translit, pos, sense) VALUES (?,?,?,?,?)", (i, head, tr, pos, sense))
        for form, note, roman in [(head, "", "")] + list(forms):
            c.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (form, i, note, roman))
    c.commit()
    c.close()


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="parseh-arline-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(__import__("shutil").rmtree, self.tmp, True)
        p = mock.patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(lookup._CONNS.__dict__.clear)
        lookup._CONNS.__dict__.clear()
        p = mock.patch.object(wordgen, "line_parse", lambda code, src: None, create=True)
        p.start()
        self.addCleanup(p.stop)
        dictionary(lookup.path_for("ar"), AR)

    def line(self, text, **kw):
        return wordgen.sentence_reading("ar", text, **kw)

    def word(self, said, text):
        for w in said.get("translit_words") or ():
            if w["t"].rstrip(".,?!؟") == text:
                return w
        raise AssertionError("no word %r in %r" % (text, [w["t"] for w in said.get("translit_words") or ()]))


class Particles(Tmp):
    """1: a particle's own sound wins over the dictionary's first entry; the page's marks beat a sound they contradict."""

    def test_lam_not_lamma(self):
        self.assertEqual(self.line("لم يكن")["translit"], "lam yakun")

    def test_the_written_kasra_says_ki(self):
        self.assertEqual(self.line("على هاتِفِكِ")["translit"], "ʿalā hātif-ki")


class Names(Tmp):
    """2: the corpus's names read; a name only the English side shows read from its letters, marked a guess."""

    def test_tom(self):
        self.assertEqual(self.line("هل أنا توم؟")["translit"], "hal ana tūm?")

    def test_a_name_from_the_english_side_is_a_guess(self):
        said = self.line("أنا كريمو", english="I am Karimo.")
        w = self.word(said, "karīmū")
        self.assertTrue(w.get("guess"))


class ArticleAndEndings(Tmp):
    """3: the article and li-l- on a word the dictionary holds bare, the sun letter assimilated; تك تي, -āh, the
    feminine, the plural."""

    def test_article(self):
        self.assertEqual(self.line("المزيد")["translit"], "al-mazīd")

    def test_li_l_and_the_sun_letter(self):
        self.assertEqual(self.line("للعمل للشرب")["translit"], "li-l-ʿamal li-š-šurb")

    def test_marbuta_before_ka_and_an_ah_stem(self):
        self.assertEqual(self.line("مهمتك حياته")["translit"], "muhimmat-ka ḥayāt-hu")

    def test_feminine_and_plural(self):
        self.assertEqual(self.line("متوقعة نائمون")["translit"], "mutawaqqaʿa nāʾimūn")


class Linking(Tmp):
    """4: the tā' marbūṭa said -at before the article or a name; -iyy is -ī; the dual -ay loses to -ī."""

    def test_construct(self):
        self.assertEqual(self.line("منطقة القبائل")["translit"], "minṭaqat al-qabāʾil")
        self.assertEqual(self.line("سيارة فاضل")["translit"], "sayyārat fāḍil")

    def test_i_not_iyy_nor_ay(self):
        self.assertEqual(self.line("كم أمي صديقي")["translit"], "kam ummī ṣadīq-ī")


class Elision(Tmp):
    """5: the article after a vowel is elided (the owner's choice: fī l-bayt); another spelling of a word read."""

    def test_after_a_vowel(self):
        self.assertEqual(self.line("في البيت إلى الشمس")["translit"], "fī l-bayt ilā š-šams")

    def test_not_after_a_pause(self):
        self.assertEqual(self.line("في، البيت")["translit"], "fī, al-bayt")

    def test_hamza_left_off(self):
        self.assertEqual(self.line("انا اخي")["translit"], "ana aḫī")


class Verbs(Tmp):
    """6: every person's sound of a form kept and chosen by the sentence; a form chosen with nothing deciding is a
    guess; Farahidi's lemma, and the person among its analyses by the same cues."""

    def test_a_feminine_subject_after_it(self):
        w = self.word(self.line("رصدت الشرطة"), "raṣadat")
        self.assertIn("raṣadtu", [a["sound"] for a in w["alts"]])

    def test_the_pronoun_says_the_person(self):
        self.assertEqual(self.line("أنا رصدت")["translit"], "ana raṣadtu")

    def test_the_english_side(self):
        self.assertEqual(self.line("هل رصدت", english="Did you watch?")["translit"], "hal raṣadta")

    def test_nothing_deciding_is_a_guess(self):
        w = self.word(self.line("رصدت"), "raṣadtu")
        self.assertTrue(w.get("guess"))
        self.assertEqual({a["sound"] for a in w["alts"]} >= {"raṣadta", "raṣadti", "raṣadat"}, True)

    def test_lam_yakun_not_they_women(self):
        self.assertEqual(self.line("لم يكن")["translit"], "lam yakun")

    def test_a_pronoun_before_chooses_another_verb(self):
        self.assertEqual(self.line("أنا أكتب")["translit"], "ana aktubu")

    def test_the_analyzer_chooses_the_dictionary_says_it(self):
        # Farahidi's own vowels, written by a program (la-li-ʿamal), give way to the dictionary's sound it is nearest
        said = self.line("للعمل", choice={0: {"sound": "la-li-ʿamal", "how": wordsound.HOW_ANALYZER, "pos": "noun"}})
        self.assertEqual(said["translit"], "li-l-ʿamal")

    def test_the_analyzer_s_full_form_first(self):
        # its line's sound may be another form of the dictionary's (aḥḍur, a jussive): its full form is the one meant
        said = self.line("رصدت", choice={0: {"sound": "raṣadat", "full": "raṣadtu", "how": wordsound.HOW_ANALYZER}})
        self.assertEqual(said["translit"], "raṣadtu")

    def test_a_lemma_only_choice_leaves_the_form_to_the_sentence(self):
        # a0.8.7, eval-a's ar-en read: Farahidi chose the lemma قال only ("say" and "nap" alike); its first analysis
        # qilta "you napped" is an order, not a choice: the dictionary's cue says the form (qultu)
        # (a cue the sentence or the English decided: "I said"; the dictionary's first form alone decides nothing)
        ch = {0: {"sound": "qilt", "full": "qilta", "how": wordsound.HOW_ANALYZER}}
        en = "I said sharply"
        self.assertEqual(self.line("قلت بحدة", choice=ch, english=en)["translit"].split()[0], "qilta",
                         "a chosen analysis stands")
        ch[0]["lemma_only"] = True
        self.assertEqual(self.line("قلت بحدة", choice=ch, english=en)["translit"].split()[0], "qultu")
        self.assertEqual(self.line("قلت بحدة", choice=ch)["translit"].split()[0], "qilta",
                         "no cue but the dictionary's first form: the analyzer's stands")

    def test_the_text_s_own_vowels_overrule_the_analyzer(self):
        # a0.8.7 (diag-b's S-ar-text-vowels; held out on Tatoeba's marked words): هُدّد written with its damma is the
        # passive; the analyzer's active haddada, snapped to the dictionary, is a sound the page contradicts
        ch = {0: {"sound": "haddada", "how": wordsound.HOW_ANALYZER, "alts": [{"sound": "huddida", "pos": "verb"}]}}
        self.assertEqual(self.line("هُدّد", choice=ch)["translit"], "huddida")
        self.assertEqual(self.line("هدد", choice=ch)["translit"], "haddada", "no mark written: the analyzer's")
        ch = {0: {"sound": "huddid", "full": "huddida", "how": wordsound.HOW_ANALYZER}}
        self.assertEqual(self.line("هُدّد", choice=ch)["translit"], "huddid",
                         "the analyzer's own where the dictionary has nothing the marks allow")

    def test_the_analyzer_s_jussive_nothing_asks_for(self):
        said = self.line("هل تكون", choice={3: {"sound": "takūna", "how": wordsound.HOW_ANALYZER}})
        self.assertEqual(said["translit"], "hal takūnu")

    def test_subjunctive_after_an_not_the_form_v_headword(self):
        self.assertEqual(self.line("أن تكون")["translit"], "an takūna")

    def test_farahidi_chooses_the_lemma_the_cues_the_person(self):
        import analyzer
        c1 = analyzer.Candidate(source="farahidi", rank=0, lemma="رصد", vocalized="رَصَدْتُ", upos="VERB",
                                feats={"Person": "1", "Number": "Sing", "Voice": "Act", "Tense": "Past"})
        c2 = analyzer.Candidate(source="farahidi", rank=1, lemma="رصد", vocalized="رَصَدَتْ", upos="VERB",
                                feats={"Person": "3", "Number": "Sing", "Gender": "Fem", "Voice": "Act",
                                       "Tense": "Past"})
        tok = analyzer.Token(id="1", start=0, end=4, surface="رصدت", sentence="1", candidates=(c1, c2),
                             selection=analyzer.Selection(source="farahidi", lemma="رصد",
                                                          lemma_status=analyzer.CONTEXTUAL))
        res = mock.Mock(ok=True, tokens=[tok])
        got = wordsound.analyzer_choices("ar", "رصدت الشرطة", res)
        self.assertEqual(got[(0, 4)]["sound"], "raṣadat")

    def test_this_computer_s_farahidi_for_a_sentence_no_pack_parsed(self):
        import wordarabic
        res = mock.Mock(ok=True, tokens=[])
        fake = mock.Mock(available=lambda code: True, analyze=lambda code, src: res)
        with mock.patch.dict(sys.modules, {"analyzer": fake}), \
                mock.patch.object(wordsound, "analyzer_choices",
                                  lambda code, src, r: {(0, 4): {"sound": "raṣadat", "how": "analyzer", "alts": []}}):
            wordarabic._CHOICES.clear()
            self.assertEqual(wordarabic.line_choice("ar", "رصدت الشرطة")[0]["sound"], "raṣadat")


class Varieties(Tmp):
    """7: a variety's sentence read by its own dictionary first, a word it lacks by the standard one."""

    def setUp(self):
        super().setUp()
        dictionary(lookup.path_for("ar"), AR + [("مش", "mašša", "verb", "to walk", [])])
        lookup._CONNS.__dict__.clear()
        dictionary(os.path.join(self.tmp, "ar.egy.db"), [("مش", "miš", "particle", "not", [])])

    def test_egyptian_first_standard_after(self):
        self.assertEqual(wordgen.sentence_reading("ar.egy", "مش في البيت")["translit"], "miš fī l-bayt")


if __name__ == "__main__":
    unittest.main()


class VocalisedAtAssembly(Tmp):
    """a0.8.7 (tests-py's stage 3, through core): an Arabic pack built with the vocaliser stored no `reading` row and
    counted no gap for the words only the vocaliser read, so a device without it (every phone) found them unread with
    nothing stored.  At assembly a word read only by the vocaliser is still a gap, like one read only by its letters
    or only by the analyzer: the vocaliser is this computer's, as the analyzer is."""

    def gaps(self, how):
        import glosssound
        real = glosssound.words_sounds

        def ws(code, text, *a, **kw):
            got = real(code, text, *a, **kw)
            for span, g in got.items():
                if text[span[0]:span[1]] == "الولد":
                    got[span] = dict(g, how=how, sound="al-waladu", gap=False)
            return got
        with mock.patch.object(glosssound, "words_sounds", ws):
            return wordgen.line_gaps("ar", "في الولد", listed=wordgen.NO_LIST)[0]

    def test_a_word_only_the_vocaliser_read_is_a_gap_at_assembly(self):
        self.assertEqual(self.gaps("letters"), [(3, 8)], "read only by its letters: a gap (as before)")
        self.assertEqual(self.gaps("vocaliser"), [(3, 8)])
        self.assertEqual(self.gaps("dictionary"), [], "a word the dictionary reads is no gap")
