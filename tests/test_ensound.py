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
