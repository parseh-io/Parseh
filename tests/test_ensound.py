# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.7, English as the text: the English sound line (lib/ensound.py, glosssound.line("en", ...)), docs/lang/en.md
§Transliteration: IPA, General American, lower case, no punctuation, weak forms for function words, the endings as
they are said; en.db's Wiktionary IPA read into the house style.  A small en.db stands in for the real one."""
import os
import sqlite3
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import words_fixture as F                                      # noqa: E402,F401  (puts lib/ on the path)
import ensound                                                 # noqa: E402
import glosssound                                              # noqa: E402

ENTRIES = [  # id, headword, pos, ipa
    (1, "door", "noun", "/doɹ/"), (2, "the", "article", "/ði/ [ðɪj]"), (3, "open", "verb", "/ˈoʊ.pən/"),
    (4, "read", "verb", "/ɹid/"), (5, "record", "noun", "/ˈɹɛk.ɚd/"), (6, "record", "verb", "/ɹɪˈkɔɹd/"),
    (7, "dictionary", "noun", "/ˈdɪk.ʃə.nə.ɹi/"), (8, "look", "verb", "/lʊk/"), (9, "cat", "noun", "/kæt/"),
    (10, "box", "noun", "/bɑks/"), (11, "want", "verb", "/wɑnt/"), (12, "play", "verb", "/pleɪ/"),
    (13, "Harry", "name", "/ˈhæɹi/"), (14, "Dursley", "name", ""), (15, "to", "particle", "/tuː/"),
    (16, "of", "prep", "/ɒv/"), (17, "a", "article", "/eɪ/"), (18, "and", "conj", "/ænd/"),
    (19, "you", "pron", "/juː/"), (20, "can", "verb", "/kæn/"), (21, "for", "prep", "/fɔɹ/"),
    (22, "window", "noun", "/ˈwɪn.dəʊ/"), (23, "better", "adj", "[ˈbɛɾ.ɚ]"), (24, "they're", "contraction", "/ðɛə/"),
    (25, "after", "prep", "/ˈæf.tɚ/"), (26, "button", "noun", "/ˈbʌt.n̩/"), (27, "child", "noun", "/t͡ʃaɪld/"),
    (28, "was", "verb", "/wɒz/"), (29, "help", "verb", "/hɛlp/"), (30, "hair", "noun", "/hɛə(ɹ)/"), (31, "an", "article", "/æn/"),
]
FORMS = [  # form, entry_id, note, ipa
    ("read", 4, "participle, past", "/ɹɛd/"), ("read", 4, "past", ""), ("looked", 8, "past", ""),
    ("looked", 8, "participle, past", "/lʊkt/"), ("children", 27, "plural", "/ˈt͡ʃɪldɹən/"),
    ("looks", 8, "present singular third-person", ""), ("wanted", 11, "past", ""), ("opened", 3, "past", ""),
]


def fake_db():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE entry (id INTEGER, headword TEXT, translit TEXT, ipa TEXT, pos TEXT)")
    db.execute("CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT, roman TEXT, ipa TEXT)")
    db.executemany("INSERT INTO entry VALUES (?, ?, '', ?, ?)", [(i, h, ipa, p) for i, h, p, ipa in ENTRIES])
    db.executemany("INSERT INTO form VALUES (?, ?, ?, '', ?)", FORMS)
    return db


class Base(unittest.TestCase):
    def setUp(self):
        self.db = fake_db()
        p = mock.patch.object(ensound, "_conn", lambda: self.db)
        p.start()
        self.addCleanup(p.stop)
        q = mock.patch.object(ensound, "_cmu_conn", lambda: None)   # en.db alone unless a test gives the pack
        q.start()
        self.addCleanup(q.stop)
        ensound._memo.clear()
        self.addCleanup(ensound._memo.clear)


class HouseStyle(Base):
    def test_wiktionary_ipa_in_the_house_style(self):
        h = ensound.house
        self.assertEqual(h("/ˈdɪk.ʃə.nə.ɹi/"), "ˈdɪkʃənəri", "no syllable dots, r for ɹ")
        self.assertEqual(h("/ˈɹɛk.ɚd/"), "ˈrɛkərd", "ɚ is ər")
        self.assertEqual(h("/kæt/"), "kæt")
        self.assertEqual(h("/ˈkæt/"), "kæt", "one syllable: no stress mark")
        self.assertEqual(h("/ði/ [ðɪj]"), "ði", "the phonemic one, not the phonetic")
        self.assertEqual(h("[ˈbɛɾ.ɚ]"), "ˈbɛtər", "the flap written t")
        self.assertEqual(h("/t͡ʃaɪld/"), "tʃaɪld", "no tie bar")
        self.assertEqual(h("/ˈbʌt.n̩/"), "ˈbʌtən", "a syllabic n is ən")
        self.assertEqual(h("/doɹ/"), "dɔr", "o before r is ɔ")
        self.assertEqual(h("/ˈɡoʊ/"), "goʊ", "g the ordinary letter")
        self.assertEqual(h("/ˈdɹɔ.ɪŋ/"), "ˈdrɔɪŋ", "a syllable dot keeps two vowels apart: no diphthong")
        self.assertEqual(h("/ˈdɹɑ.ɪŋ/"), "ˈdrɑɪŋ")

    def test_a_british_romanisation_made_general_american(self):
        h = ensound.house
        self.assertEqual(h("/ˈwɪn.dəʊ/"), "ˈwɪndoʊ")
        self.assertEqual(h("/wɒz/"), "wɑz")
        self.assertEqual(h("/tuː/"), "tu", "no length")
        self.assertEqual(h("/hɛə(ɹ)/", "hair"), "hɛr", "the r the spelling writes is said")
        self.assertEqual(h("/ðɛə/", "they're"), "ðɛr")
        self.assertEqual(h("/ˈwɒn.tɪd/"), "ˈwɑntɪd")


class Words(Base):
    def s(self, word, upos=None, tag=None, lemma=None):
        return ensound.word(word, upos=upos, tag=tag, lemma=lemma)[0]

    def test_a_word_s_own_entry_and_its_part_of_speech(self):
        self.assertEqual(self.s("door"), "dɔr")
        self.assertEqual(self.s("record", "NOUN", "NN"), "ˈrɛkərd")
        self.assertEqual(self.s("record", "VERB", "VB"), "rɪˈkɔrd")
        self.assertEqual(self.s("Dictionary"), "ˈdɪkʃənəri", "a capital is looked up in lower case")

    def test_a_form_s_own_sound_by_its_tense(self):
        self.assertEqual(self.s("read", "VERB", "VBD", "read"), "rɛd", "the past's own sound")
        self.assertEqual(self.s("read", "VERB", "VB", "read"), "rid")
        self.assertEqual(self.s("children", "NOUN", "NNS", "child"), "ˈtʃɪldrən")

    def test_the_regular_ending_on_the_lemma_s_sound(self):
        self.assertEqual(self.s("cats", "NOUN", "NNS", "cat"), "kæts")
        self.assertEqual(self.s("doors", "NOUN", "NNS", "door"), "dɔrz")
        self.assertEqual(self.s("boxes", "NOUN", "NNS", "box"), "ˈbɑksɪz")
        self.assertEqual(self.s("helped", "VERB", "VBD", "help"), "hɛlpt")
        self.assertEqual(self.s("played", "VERB", "VBD", "play"), "pleɪd")
        self.assertEqual(self.s("wanted", "VERB", "VBD", "want"), "ˈwɑntɪd")
        self.assertEqual(self.s("opened", "VERB", "VBD", "open"), "ˈoʊpənd")
        self.assertEqual(self.s("looking", "VERB", "VBG", "look"), "ˈlʊkɪŋ")
        self.assertEqual(self.s("Harry's", "PROPN", "NNP"), "ˈhæriz", "the possessive 's")

    def test_a_contraction_is_one_word(self):
        self.assertEqual(self.s("they're"), "ðɛr")
        self.assertEqual(self.s("They’re"), "ðɛr", "the typographic apostrophe")

    def test_nothing_known_is_left_out_never_guessed(self):
        self.assertEqual(self.s("Dursley", "PROPN", "NNP"), "")
        self.assertEqual(self.s("zorbled", "VERB", "VBD", "zorble"), "")
        self.assertEqual(ensound.word("Dursley")[1], "unknown")
        self.db.execute("INSERT INTO form VALUES ('2', 15, 'alternative form', '', '/tuː/')")
        self.assertEqual(self.s("2"), "", "a number is no form of a word: left out until a rule says it")


class Line(Base):
    def line(self, text):
        return ensound.line(text, analysis=False)

    def test_the_function_words_weak_in_running_text(self):
        self.assertEqual(self.line("You can open the door for a cat.")["tr"], "jə kən ˈoʊpən ðə dɔr fər ə kæt")
        self.assertEqual(self.line("the window and the door")["tr"], "ðə ˈwɪndoʊ ən ðə dɔr")
        self.assertEqual(self.line("a box of cats")["tr"], "ə bɑks əv kæts")
        self.assertEqual(self.line("an open box")["tr"], "ən ˈoʊpən bɑks", "an: the a before a vowel, weak")

    def test_the_before_a_vowel_and_a_word_strong_at_the_end(self):
        self.assertEqual(self.line("the open door")["tr"], "ði ˈoʊpən dɔr")
        self.assertEqual(self.line("I want to.")["tr"].split()[-1], "tu", "strong where the sentence ends on it")
        self.assertEqual(self.line("Was it for you?")["tr"], "wəz fər ju")

    def test_lower_case_and_no_punctuation_and_a_word_left_out(self):
        got = self.line("Harry, the Dursley door!")
        self.assertEqual(got["tr"], "ˈhæri ðə dɔr")
        self.assertEqual(got["unread"], 1)
        self.assertEqual([w["sound"] for w in got["words"]], ["ˈhæri", "ðə", "", "dɔr"])

    def test_a_hyphenated_word_is_one(self):
        self.assertEqual(self.line("door-cat")["tr"], "dɔrkæt")


class Seam(Base):
    def test_glosssound_line_in_english(self):
        with mock.patch.object(glosssound, "_installed", lambda code, what: True):
            got = glosssound.line("en", "You can open the door.", chunks=[[0, 7], [8, 22]], analysis=False)
        self.assertEqual(got["tr"], "jə kən ˈoʊpən ðə dɔr")
        self.assertEqual([c["tr"] for c in got["chunks"]], ["jə kən", "ˈoʊpən ðə dɔr"])
        self.assertEqual([p["sound"] for p in got["pieces"]][:2], ["jə", "kən"])

    def test_the_vocabulary_head_and_the_principal_parts(self):
        self.assertEqual(glosssound.head_sound("en", "record", "", "record"), "ˈrɛkərd")
        self.assertEqual(glosssound.head_sound("en", "look after", "", "look after"), "lʊk ˈæftər")
        self.assertEqual(ensound.parts("look"), [("look", "lʊk"), ("looked", "lʊkt"), ("looked", "lʊkt")])
        self.assertEqual(ensound.parts("read"), [("read", "rid"), ("read", "rɛd"), ("read", "rɛd")])
        self.assertEqual(ensound.parts("look after"),
                         [("look after", "lʊk ˈæftər"), ("looked after", "lʊkt ˈæftər"),
                          ("looked after", "lʊkt ˈæftər")])


if __name__ == "__main__":
    unittest.main()


CMU = [("read", 1, "R IY1 D"), ("read", 2, "R EH1 D"), ("record", 1, "R AH0 K AO1 R D"),
       ("record", 2, "R EH1 K ER0 D"), ("secondary", 1, "S EH1 K AH0 N D EH2 R IY0"),
       ("pollution", 1, "P AH0 L UW1 SH AH0 N"), ("window", 1, "W IH1 N D OW0"), ("liter", 1, "L IY1 T ER0"),
       ("kilometers", 1, "K AH0 L AA1 M AH2 T ER0 Z"), ("either", 1, "IY1 DH ER0"), ("either", 2, "AY1 DH ER0"),
       ("strength", 1, "S T R EH1 NG K TH"), ("interactive", 1, "IH2 N T ER0 AE1 K T IH0 V"),
       ("bird", 1, "B ER1 D"), ("butter", 1, "B AH1 T ER0"), ("about", 1, "AH0 B AW1 T"),
       ("the", 1, "DH AH0"), ("the", 2, "DH AH1"), ("they're", 1, "DH EH1 R")]


class FromCMU(Base):
    def setUp(self):
        super().setUp()
        self.cmu = sqlite3.connect(":memory:")
        self.cmu.execute("CREATE TABLE pron (word TEXT, n INTEGER, arpabet TEXT)")
        self.cmu.executemany("INSERT INTO pron VALUES (?, ?, ?)", CMU)
        p = mock.patch.object(ensound, "_cmu_conn", lambda: self.cmu)
        p.start()
        self.addCleanup(p.stop)

    def test_arpabet_in_the_house_style(self):
        a = ensound.arpabet
        self.assertEqual(a("S EH1 K AH0 N D EH2 R IY0"), "ˈsɛkənˌdɛri")
        self.assertEqual(a("P AH0 L UW1 SH AH0 N"), "pəˈluʃən", "the stress before its syllable's onset")
        self.assertEqual(a("S T R EH1 NG K TH"), "strɛŋkθ", "one syllable: no mark")
        self.assertEqual(a("IH2 N T ER0 AE1 K T IH0 V"), "ˌɪntəˈræktɪv", "the r begins the syllable: inter- is no unit here")
        self.assertEqual(a("B ER1 D"), "bərd", "ER stressed or not is ər")
        self.assertEqual(a("B AH1 T ER0"), "ˈbʌtər", "AH stressed ʌ, unstressed ə")
        self.assertEqual(a("AH0 B AW1 T"), "əˈbaʊt")
        self.assertEqual(a("K AH0 L AA1 M AH2 T ER0 Z"), "kəˈlɑmətərz", "AH2 is ə: a secondary on a schwa is none")
        self.assertEqual(a("IH0 V AE2 P ER0 EY1 SH AH0 N"), "ɪˌvæpəˈreɪʃən", "ER before a vowel: ə, the r begins the next")
        self.assertEqual(a("IH2 N K L UW1 D"), "ɪnˈklud", "a secondary beside the primary is not written")
        self.assertEqual(a("R EY1 N F AO2 L"), "ˈreɪnfɔl")
        self.assertEqual(a("D AW1 N S T R IY1 M"), "daʊnˈstrim", "two primaries: the last stands")
        self.assertEqual(a("AH2 N D ER0 S T AE1 N D"), "ˌʌndərˈstænd", "en.md's own example keeps its secondary")

    def test_the_american_form_replaces_a_british_only_entry(self):
        s = lambda *a: ensound.word(*a)[0]                     # noqa: E731
        self.assertEqual(s("window"), "ˈwɪndoʊ")
        self.assertEqual(ensound.word("window")[1], "cmu")
        self.assertEqual(s("liter"), "ˈlitər", "an American spelling en.db has no sound for")
        self.assertEqual(s("kilometers", "NOUN", "NNS", "kilometer"), "kəˈlɑmətərz", "an inflected form CMU holds")

    def test_en_db_says_which_cmu_says_how(self):
        s = lambda *a: ensound.word(*a)[0]                     # noqa: E731
        self.assertEqual(s("record", "NOUN", "NN"), "ˈrɛkərd")
        self.assertEqual(s("record", "VERB", "VB"), "rəˈkɔrd")
        self.assertEqual(s("read", "VERB", "VBD", "read"), "rɛd")
        self.assertEqual(s("read", "VERB", "VB", "read"), "rid")

    def test_without_the_pack_the_line_is_as_before(self):
        with mock.patch.object(ensound, "_cmu_conn", lambda: None):
            ensound._memo.clear()
            self.assertEqual(ensound.word("window")[0], "ˈwɪndoʊ")
            self.assertEqual(ensound.word("window")[1], "entry")

    def test_the_weak_forms_stay(self):
        self.assertEqual(ensound.line("the window", analysis=False)["tr"], "ðə ˈwɪndoʊ")


class Getter(unittest.TestCase):
    def test_parse_and_build_from_a_local_copy_with_its_licence(self):
        import tempfile
        import getcmudict
        self.assertEqual(list(getcmudict.parse("read R IY1 D\nread(2) R EH1 D # past\n;;; x\n")),
                         [("read", 1, "R IY1 D"), ("read", 2, "R EH1 D")])
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "cmudict.dict")
            open(src, "w").write("door D AO1 R\n")
            target = os.path.join(d, "dict", "en.sounds.cmudict.db")
            with mock.patch.object(getcmudict, "path", lambda: __import__("pathlib").Path(target)):
                with self.assertRaises(ValueError):
                    getcmudict.build(src, say=lambda *a: None)          # no licence beside it: refused
                open(os.path.join(d, "LICENSE"), "w").write("Copyright (C) 1993-2015 Carnegie Mellon University")
                self.assertEqual(getcmudict.build(src, say=lambda *a: None), 1)
                db = sqlite3.connect(target)
                import json
                meta = json.loads(db.execute("SELECT value FROM meta").fetchone()[0])
                self.assertIn("Carnegie Mellon", meta["notices"]["LICENSE"])
                self.assertEqual(db.execute("SELECT arpabet FROM pron WHERE word='door'").fetchone()[0], "D AO1 R")
                db.close()
                getcmudict.remove()
                self.assertFalse(os.path.exists(target))


class Numbers(Base):
    """a0.8.7: a number said the usual way (cardinals, years, ordinals, decimals, a range), a unit abbreviation after
    a number said as its word; the number words from ensound's own table, the unit's from the dictionaries."""
    def setUp(self):
        super().setUp()
        self.db.executemany("INSERT INTO entry VALUES (?, ?, '', ?, ?)", [
            (90, "kilometer", "/kɪˈlɑm.ɪ.tɚ/", "noun"), (91, "meter", "/ˈmi.tɚ/", "noun"),
            (92, "kilogram", "/ˈkɪl.ə.ɡɹæm/", "noun"), (93, "milligram", "/ˈmɪl.ɪ.ɡɹæm/", "noun"),
            (94, "liter", "/ˈli.tɚ/", "noun"), (95, "per", "/pɝ/", "prep"), (96, "percent", "/pɚˈsɛnt/", "noun"),
            (97, "m", "/ɛm/", "letter"), (98, "in", "/ɪn/", "prep")])

    def tr(self, text):
        return ensound.line(text, analysis=False)["tr"]

    def test_cardinals(self):
        self.assertEqual(ensound.number("7"), "ˈsɛvən")
        self.assertEqual(ensound.number("15"), "fɪfˈtin")
        self.assertEqual(ensound.number("31"), "ˈθərti wʌn")
        self.assertEqual(ensound.number("109"), "wʌn ˈhʌndrəd naɪn")
        self.assertEqual(ensound.number("70,000"), "ˈsɛvənti ˈθaʊzənd")
        self.assertEqual(ensound.number("1,250,000"), "wʌn ˈmɪljən tu ˈhʌndrəd ˈfɪfti ˈθaʊzənd")
        self.assertEqual(ensound.number("2.5"), "tu pɔɪnt faɪv")
        self.assertEqual(ensound.number("0.05"), "ˈzɪroʊ pɔɪnt ˈzɪroʊ faɪv")

    def test_years(self):
        self.assertEqual(ensound.number("1981", year=True), "naɪnˈtin ˈeɪti wʌn")
        self.assertEqual(ensound.number("1905", year=True), "naɪnˈtin oʊ faɪv")
        self.assertEqual(ensound.number("1900", year=True), "naɪnˈtin ˈhʌndrəd")
        self.assertEqual(ensound.number("2017", year=True), "ˈtwɛnti sɛvənˈtin")
        self.assertEqual(ensound.number("2005", year=True), "tu ˈθaʊzənd faɪv")
        self.assertEqual(self.tr("In 1981 the dam"), "ɪn naɪnˈtin ˈeɪti wʌn ðə", "a year in running text")
        self.assertEqual(self.tr("1500 m"), "wʌn ˈθaʊzənd faɪv ˈhʌndrəd ˈmitərz", "a measure is no year")

    def test_ordinals(self):
        self.assertEqual(ensound.number("1st"), "fərst")
        self.assertEqual(ensound.number("2nd"), "ˈsɛkənd")
        self.assertEqual(ensound.number("3rd"), "θərd")
        self.assertEqual(ensound.number("12th"), "twɛlfθ")
        self.assertEqual(ensound.number("20th"), "ˈtwɛntiəθ")
        self.assertEqual(ensound.number("21st"), "ˈtwɛnti fərst")

    def test_a_unit_after_a_number_is_its_word(self):
        self.assertEqual(self.tr("lowered 15 m"), "fɪfˈtin ˈmitərz")
        self.assertEqual(self.tr("1 km"), "wʌn kɪˈlɑmɪtər")
        self.assertEqual(self.tr("30 mg/L"), "ˈθərti ˈmɪlɪgræmz pər ˈlitər")
        self.assertEqual(self.tr("15m deep"), "fɪfˈtin ˈmitərz")
        self.assertEqual(self.tr("the letter m"), "ðə ɛm", "a letter, no number before it")
        self.assertEqual(self.tr("31%"), "ˈθərti wʌn pərˈsɛnt")
        self.assertEqual(self.tr("75–120 m"), "ˈsɛvənti faɪv tu wʌn ˈhʌndrəd ˈtwɛnti ˈmitərz", "a range")
        self.db.executemany("INSERT INTO entry VALUES (?, ?, '', ?, ?)", [
            (99, "Figure", "/ˈfɪɡ.jɚ/", "noun"), (100, "megagram", "/ˈmɛɡ.ə.ɡɹæm/", "noun")])
        self.assertEqual(self.tr("Figure 7–22"), "ˈfɪgjər ˈsɛvən ˈtwɛnti tu", "a reference's dash is no range")
        self.assertEqual(self.tr("11,000 Mg"), "ɪˈlɛvən ˈθaʊzənd ˈmɛgəgræmz")
        self.db.execute("INSERT INTO entry VALUES (101, 'Equations', '', '/ɪˈkweɪ.ʒənz/', 'noun')")
        self.db.execute("INSERT INTO entry VALUES (103, 'DOs', '', '/dɑs/', 'noun')")
        self.assertEqual(self.tr("Equations 10–16"), "ɪˈkweɪʒənz tɛn sɪksˈtin", "a plural reference word too")
        self.db.execute("INSERT INTO entry VALUES (102, 'ca', '', '/kɑ/', 'noun')")
        got = ensound.line("excess of Ca(OH)2 and CaCO3 and Ca2", analysis=False)
        self.assertEqual(got["tr"], "əv ən ən", "a chemical formula is left out whole, never read by its pieces")
        self.assertEqual(self.tr("of (DOs)"), "əv dɑs", "an abbreviation in brackets is no formula")

    def test_what_is_no_number_stays_out(self):
        self.assertEqual(self.tr("CaCO3"), "")
        self.assertEqual(ensound.line("Figure 23a", analysis=False)["unread"], 2)


class EnTrReread(Base):
    """a0.8.7, eval-c's en-tr reread: I sounded æj (en.db's phonetic [aj]), the titles Mr. Dr. dropped or misread,
    a regular comparative whose lemma has a sound (hungrier) left out."""
    def setUp(self):
        super().setUp()
        self.db.executemany("INSERT INTO entry VALUES (?, ?, '', ?, ?)", [
            (200, "I", "[aj]", "pron"), (201, "hungry", "/ˈhʌŋ.ɡɹi/", "adj"), (202, "big", "/bɪɡ/", "adj"),
            (203, "happy", "/ˈhæp.i/", "adj"), (204, "Dr", "/dɹaɪv/", "noun"), (205, "Gatsby", "", "name"),
            (206, "Paul", "/pɔl/", "name")])

    def tr(self, text):
        return ensound.line(text, analysis=False)["tr"]

    def test_a_phonetic_glide_is_the_diphthong(self):
        h = ensound.house
        self.assertEqual(h("[aj]"), "aɪ")
        self.assertEqual(h("[ej]"), "eɪ")
        self.assertEqual(h("[bɔj]"), "bɔɪ")
        self.assertEqual(h("[haw]"), "haʊ")
        self.assertEqual(h("[gow]"), "goʊ")
        self.assertEqual(h("[sɪj]"), "si")
        self.assertEqual(h("[juw]"), "ju", "a j before a vowel begins the syllable")
        self.assertEqual(ensound.word("I")[0], "aɪ")

    def test_the_titles(self):
        self.assertEqual(self.tr("Mr. Paul"), "ˈmɪstər pɔl")
        self.assertEqual(self.tr("Mrs. Paul"), "ˈmɪsɪz pɔl")
        self.assertEqual(self.tr("Dr. Paul"), "ˈdɑktər pɔl", "a title, not the dictionary's Dr (drive)")
        self.assertEqual(self.tr("St. Paul"), "seɪnt pɔl")
        self.assertEqual(self.tr("Ms. Paul"), "mɪz pɔl")

    def test_a_regular_comparative_takes_the_regular_ending(self):
        self.assertEqual(ensound.word("hungrier")[0], "ˈhʌŋgriər")
        self.assertEqual(ensound.word("hungriest", "ADJ", "JJS", "hungry")[0], "ˈhʌŋgriɪst")
        self.assertEqual(ensound.word("bigger")[0], "ˈbɪgər")
        self.assertEqual(ensound.word("happiest")[0], "ˈhæpiɪst")


class EnFaRead(Base):
    """a0.8.7, eval-c's en-fa read: did said dud (the lemma do + a regular -d), couldn't said with a t."""
    def setUp(self):
        super().setUp()
        self.db.executemany("INSERT INTO entry VALUES (?, ?, '', ?, ?)", [
            (300, "do", "/duː/", "verb"), (301, "could", "/kʊd/", "verb"), (302, "walk", "/wɔk/", "verb")])
        self.db.execute("INSERT INTO form VALUES ('did', 300, 'past', '', '')")

    def test_an_irregular_form_takes_no_regular_ending(self):
        self.assertEqual(ensound.word("did", "VERB", "VBD", "do")[0], "", "did is not do + d")
        self.assertEqual(ensound.word("walked", "VERB", "VBD", "walk")[0], "wɔkt")

    def test_the_flap_of_a_contraction_with_d(self):
        self.assertEqual(ensound.house("[ˈkʊɾ.n̩ʔ]", "couldn't"), "ˈkʊdənt")
        self.assertEqual(ensound.house("[ˈbɛɾ.ɚ]", "better"), "ˈbɛtər")
