#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TRANSLITERATION LINE GIVES ITS MOST PLAUSIBLE READING, THE OTHERS ON THE WORD, AND THE SPOKEN FORM (a0.8.5,
TODOs/PROMPT-a0.8.5-words-transliteration.md).

The owner's card: «با این کار احساس می‌کنم کنارت هستم.», کنارت in colour, its line "… mi-konam … hastam.".  His
dictionary holds four entries under کنار -- side, next to, aside (kenār) and the jujube tree (konār) --, so the table of
affix sounds gave two sounds and the line a gap.  Now: the studied entry, the analyzer by the sentence, the sound most
entries share, then the first entry choose; the others are on the word; the spoken sound beside it.

Stand-in dictionaries and a stand-in analyzer: no test reads a real pack, the network or an installed analyzer."""
import json
import os
import sqlite3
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

SENTENCE = "با این کار احساس می‌کنم کنارت هستم."
AT = SENTENCE.index("کنارت")

# the four entries of کنار as his dictionary has them (2026-12-16), in his order, and the sentence's other words
FA = [("کنار", "kenār", "noun", "side; edge; shore", []),                   # 1
      ("کنار", "kenār", "prep", "next to, besides", []),                    # 2
      ("کنار", "kenār", "adv", "aside", []),                                # 3
      ("کنار", "konār", "noun", "Ziziphus, the jujube tree", []),           # 4
      ("با", "bā", "prep", "with", []),
      ("این", "in", "det", "this", []),
      ("کار", "kār", "noun", "work", []),
      ("احساس", "ehsās", "noun", "feeling", []),
      ("کردن", "kardan", "verb", "to do", [("می‌کنم", "present, first-person", "mi-konam"),
                                            ("می‌کند", "present, third-person", "mi-konad"),
                                            ("کرد", "past stem", "kard")]),
      ("هستن", "hastan", "verb", "to be", [("هستم", "present, first-person", "hastam")]),
      ("بودن", "budan", "verb", "to be", [("هستند", "present", "")]),
      ("خوب", "xub", "adj", "good", []),
      ("است", "ast", "verb", "is", []),
      ("کتاب", "ketāb", "noun", "book", []),
      ("را", "rā", "postp", "the object's mark", []),
      ("خانه", "xāne", "noun", "house", []),
      ("آن", "ān", "det", "that", []),
      ("نان", "nān", "noun", "bread", [])]
PREP, JUJUBE = 2, 4


def dictionary(path, entries):
    """A dictionary file of lookup's schema: entries = [(headword, translit, pos, sense, [(form, note, roman)])]."""
    c = lookup.create(path)
    for i, (head, tr, pos, sense, forms) in enumerate(entries, 1):
        c.execute("INSERT INTO entry (id, headword, translit, pos, sense) VALUES (?,?,?,?,?)", (i, head, tr, pos, sense))
        for form, note, roman in [(head, "", "")] + list(forms):
            c.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (form, i, note, roman))
    c.commit()
    c.close()


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="parseh-translit-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(__import__("shutil").rmtree, self.tmp, True)
        p = mock.patch.object(lookup, "DICT_DIR", self.tmp)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(lookup._CONNS.__dict__.clear)
        lookup._CONNS.__dict__.clear()
        # no analyzer is asked where the line is made unless a test gives its parse
        p = mock.patch.object(wordgen, "line_parse", lambda code, src: None, create=True)
        p.start()
        self.addCleanup(p.stop)
        # and NONE IS INSTALLED, whatever the computer running the tests has: the line's other doors to it
        # (wordsound's choices by the sentence, wordarabic's) ask analyzer.available.  Without this, on a computer with
        # the analyzer installed, a lone كتب was read kutub by the real one, not the first entry kataba the test holds
        import analyzer
        p = mock.patch.object(analyzer, "available", lambda *_a, **_k: False)
        p.start()
        self.addCleanup(p.stop)


def word(said, text):
    """The line's word whose printed text begins with `text`."""
    for w in said.get("translit_words") or ():
        if w["t"].startswith(text):
            return w
    raise AssertionError("no word %r in %r" % (text, [w["t"] for w in said.get("translit_words") or ()]))


class Persian(Tmp):
    def setUp(self):
        super().setUp()
        dictionary(lookup.path_for("fa"), FA)

    def test_his_sentence_studied_reads_the_preposition_and_lists_the_jujube(self):
        said = wordgen.sentence_reading("fa", SENTENCE, studied=(AT, AT + 5, {PREP}))
        self.assertEqual(said["translit"], "bā in kār ehsās mi-konam kenārat hastam.")
        w = word(said, "kenārat")
        self.assertEqual(w["how"], wordsound.HOW_STUDIED)
        self.assertEqual(w["said"], "the word you are studying")
        self.assertEqual([(a["sound"], a["meaning"], a["pos"]) for a in w["alts"]],
                         [("konārat", "Ziziphus, the jujube tree", "noun")])

    def test_studied_as_the_jujube_reads_konarat(self):
        said = wordgen.sentence_reading("fa", SENTENCE, studied=(AT, AT + 5, {JUJUBE}))
        self.assertEqual(word(said, "konārat")["alts"][0]["sound"], "kenārat")

    def test_not_studied_the_analyzer_s_preposition_chooses(self):
        said = wordgen.sentence_reading("fa", SENTENCE, parse={AT: ("ADP", "کنار")})
        w = word(said, "kenārat")
        self.assertEqual((w["how"], w["said"]), (wordsound.HOW_SENTENCE, "chosen by the sentence: a preposition"))
        self.assertEqual([a["sound"] for a in w["alts"]], ["konārat"])

    def test_not_studied_without_an_analyzer_most_entries_choose(self):
        said = wordgen.sentence_reading("fa", SENTENCE)
        self.assertEqual(said["translit"], "bā in kār ehsās mi-konam kenārat hastam.")
        w = word(said, "kenārat")
        self.assertEqual((w["how"], w["said"]), (wordsound.HOW_MOST, "what most of the dictionary says"))

    def test_the_pack_s_choice_is_drawn_on_a_device_with_no_analyzer(self):
        # what wordpack.choices kept: the analyzer chose the jujube's noun here (a stand-in)
        said = wordgen.sentence_reading("fa", SENTENCE, choice={AT: {"sound": "konārat", "how": "sentence", "pos": "noun",
                                                                     "alts": [], "full": ""}})
        w = word(said, "konārat")
        self.assertEqual((w["how"], w["said"]), ("sentence", "chosen by the sentence: a noun"))
        self.assertEqual([a["sound"] for a in w["alts"]], ["kenārat"])
        # ... and the studied entry still comes first
        said = wordgen.sentence_reading("fa", SENTENCE, studied=(AT, AT + 5, {PREP}),
                                        choice={AT: {"sound": "konārat", "how": "sentence", "pos": "noun"}})
        self.assertEqual(word(said, "kenārat")["how"], wordsound.HOW_STUDIED)

    def test_a_cloze_s_blank_opens_nothing_and_says_nothing(self):
        said = wordgen.sentence_reading("fa", SENTENCE, (AT, 5), studied=(AT, AT + 5, {PREP}))
        self.assertEqual(said["translit"], "bā in kār ehsās mi-konam ___ hastam.")
        blanks = [w for w in said["translit_words"] if w.get("blank")]
        self.assertEqual(blanks, [{"t": "___", "blank": True}])
        whole = json.dumps(said, ensure_ascii=False)
        for gives in ("kenār", "konār", "Ziziphus", "next to"):
            self.assertNotIn(gives, whole)

    def test_a_word_with_one_sound_has_no_mark(self):
        said = wordgen.sentence_reading("fa", SENTENCE)
        for t in ("bā", "in", "kār", "ehsās"):
            self.assertEqual(set(word(said, t)) - {"t"}, set(), t)

    def test_the_guards_stay(self):
        # a peeled word never says its stem's sound, a form never its lemma's
        self.assertNotIn("kard", wordgen.sentence_reading("fa", "نکرد کتاب.").get("translit", "").split())
        self.assertNotIn("budan", wordgen.sentence_reading("fa", "هستند کتاب.").get("translit", ""))

    def test_the_spoken_form(self):
        said = wordgen.sentence_reading("fa", SENTENCE)
        self.assertEqual(word(said, "kenārat")["s"], "kenāret")
        self.assertEqual(said["translit_spoken"], "bā in kār ehsās mi-konam kenāret hastam.")
        # is after a word: -e, said with it; -kone; ān > un only from the list (fa.spoken.words.tsv)
        self.assertEqual(wordgen.sentence_reading("fa", "خوب است.")["translit_spoken"], "xub-e.")
        self.assertEqual(wordgen.sentence_reading("fa", "خوب است.")["translit_words"][1], {"t": "ast.", "s": "",
                                                                                          "lean": True})
        self.assertEqual(word(wordgen.sentence_reading("fa", "کتاب می‌کند."), "mi-konad")["s"], "mi-kone.")
        self.assertEqual(word(wordgen.sentence_reading("fa", "آن نان."), "ān")["s"], "un")
        self.assertEqual(word(wordgen.sentence_reading("fa", "آن نان."), "nān")["s"], "nun.")
        # را after a consonant -o, after a vowel -ro
        self.assertEqual(wordgen.sentence_reading("fa", "کتاب را.")["translit_spoken"], "ketāb-o.")
        self.assertEqual(wordgen.sentence_reading("fa", "خانه را.")["translit_spoken"], "xune-ro.")
        # a word nothing gives a spoken form: said as written, no mark
        self.assertNotIn("s", word(wordgen.sentence_reading("fa", "احساس کار."), "ehsās"))

    def test_a_contraction_is_no_spoken_form(self):
        # the reader, 2026-12-18: 32 of 100 spoken forms said به "bešun" (بشون, "to them", read backwards)
        dictionary(lookup.path_for("fa"), FA + [("به", "be", "prep", "to", [])])
        lookup._CONNS.__dict__.clear()
        self.assertNotIn("s", word(wordgen.sentence_reading("fa", "به کار."), "be"))

    def test_the_pack_keeps_the_analyzer_s_choices(self):
        import wordpack
        got = wordpack._Builder._choices_by_parse("fa", SENTENCE, {AT: ("ADP", "کنار")})
        self.assertEqual(got, {(AT, AT + 5): {"sound": "kenārat", "how": "sentence", "pos": "prep"}})
        # what the device reads back
        db = os.path.join(self.tmp, "p.db")
        c = sqlite3.connect(db)
        c.executescript(wordpack.SCHEMA)
        h = wordgen.sentence_hash(SENTENCE)
        c.executemany("INSERT INTO choice VALUES (?,?,?,?,?,?,?,?)",
                      [(h, -1, 0, "", "", "", "[]", ""), (h, AT, 5, "kenārat", "sentence", "prep", "[]", "")])
        self.assertEqual(wordgen.pack_choice(c, SENTENCE)[AT]["sound"], "kenārat")
        self.assertEqual(wordgen.pack_choice(c, "another sentence"), None)     # not parsed: this computer's analyzer
        c.execute("DELETE FROM choice WHERE at >= 0")
        self.assertEqual(wordgen.pack_choice(c, SENTENCE), {})                 # parsed, nothing to choose
        c.execute("DROP TABLE choice")
        self.assertEqual(wordgen.pack_choice(c, SENTENCE), None)               # an older pack: the rules alone
        c.close()


class Arabic(Tmp):
    """An unvowelled word with two readings: the analyzer's choice is shown, the other listed."""

    def setUp(self):
        super().setUp()
        dictionary(lookup.path_for("ar"), [("كتب", "kataba", "verb", "to write", []),
                                           ("كتب", "kutub", "noun", "books", []),
                                           ("في", "fī", "prep", "in", [])])

    def test_the_analyzer_s_choice_and_the_other_reading(self):
        text = "في كتب"
        at = text.index("كتب")
        said = wordgen.sentence_reading("ar", text, choice={at: {"sound": "kutub", "how": "analyzer", "pos": "noun",
                                                                 "alts": [], "full": "kutubin"}})
        w = word(said, "kutub")
        self.assertEqual((w["how"], w["said"]), ("analyzer", "chosen by the sentence: a noun"))
        self.assertEqual([a["sound"] for a in w["alts"]], ["kataba"])
        self.assertEqual(w["full"], "kutubin")                                  # the full form, the written one
        # without the analyzer (a0.8.5, the seven points for Arabic, 6): a preposition before it asks for the noun
        w = word(wordgen.sentence_reading("ar", text), "kutub")
        self.assertEqual((w["how"], [a["sound"] for a in w["alts"]]), (wordsound.HOW_SENTENCE, ["kataba"]))
        # and with nothing before it, the first entry, marked a guess (a verb among its readings)
        w = word(wordgen.sentence_reading("ar", "كتب"), "kataba")
        self.assertEqual((w["how"], [a["sound"] for a in w["alts"]], bool(w.get("guess"))),
                         (wordsound.HOW_FIRST, ["kutub"], True))

    def test_farahidi_s_contextual_choice_even_where_the_candidates_differ(self):
        import analyzer
        c1 = analyzer.Candidate(source="farasa", rank=0, lemma="كتاب", vocalized="كُتُبٍ", upos="NOUN")
        c2 = analyzer.Candidate(source="farasa", rank=1, lemma="كتب", vocalized="كَتَبَ", upos="VERB")
        tok = analyzer.Token(id="1", start=3, end=6, surface="كتب", sentence="1", candidates=(c1, c2),
                             selection=analyzer.Selection(source="farasa", lemma="كتاب",
                                                          lemma_status=analyzer.CONTEXTUAL, analysis=0))
        res = mock.Mock(ok=True, tokens=[tok])
        got = wordsound.analyzer_choices("ar", "في كتب", res)
        self.assertEqual(got[(3, 6)]["sound"], "kutub")
        self.assertEqual([a["sound"] for a in got[(3, 6)]["alts"]], ["katab"])            # a verb at a pause
        self.assertEqual(got[(3, 6)]["full"], "kutubin")


class ArabicTable(Tmp):
    """The table of affix sounds since a0.8.5: -ka and -ki both (the line shows one, the other on the word); the marks
    the page writes off before the table; the dictionary's order where nothing decides (أنا ana, never unnā)."""

    def setUp(self):
        super().setUp()
        dictionary(lookup.path_for("ar"), [("اسم", "ism", "noun", "name", []),
                                           ("كل", "kull", "det", "all", []),
                                           ("أنا", "ana", "pron", "I", []),
                                           ("أنا", "unnā", "verb", "to be patient; to wait; to delay; to linger", [])])

    def test_ka_shown_ki_listed(self):
        w = word(wordgen.sentence_reading("ar", "اسمك"), "ism-ka")
        self.assertEqual([a["sound"] for a in w["alts"]], ["ism-ki"])

    def test_the_page_s_marks_come_off_before_the_table(self):
        self.assertEqual(wordgen.sentence_reading("ar", "بكلّ")["translit"], "bi-kull")

    def test_the_dictionary_s_order_decides(self):
        # a0.8.5 (the seven points for Arabic, 1): أنا is a word of the closed list of particles and pronouns
        w = word(wordgen.sentence_reading("ar", "أنا"), "ana")
        self.assertEqual((w["how"], [a["sound"] for a in w["alts"]]), ("particle", ["unnā"]))


class Hindi(Tmp):
    def setUp(self):
        super().setUp()
        dictionary(lookup.path_for("hi"), [("तुम्हारा", "tumhārā", "pron", "your", []),
                                           ("वहाँ", "vahā̃", "adv", "there", []),
                                           ("हमें", "hameṁ", "pron", "us", []),
                                           ("हम", "ham", "pron", "we", [])])

    def test_an_ending_the_dictionary_does_not_hold(self):
        self.assertEqual(wordgen.sentence_reading("hi", "तुम्हारे तुम्हारी")["translit"], "tumhāre tumhārī")
        # the anusvara where the dictionary writes the candrabindu: वहाँ's own sound, as the line writes it
        self.assertEqual(wordgen.sentence_reading("hi", "वहां")["translit"],
                         wordgen.sentence_reading("hi", "वहाँ")["translit"])
        self.assertTrue(wordgen.sentence_reading("hi", "वहां")["translit"].startswith("vahā"))

    def test_one_sound_written_two_ways_is_no_alternative(self):
        w = wordgen.sentence_reading("hi", "हमें")["translit_words"][0]
        self.assertEqual((w["t"], w.get("alts")), ("hameṁ", None))


class Japanese(Tmp):
    def setUp(self):
        super().setUp()
        import words
        if not words.available("ja"):
            self.skipTest("SudachiPy is not here")
        c = lookup.create(lookup.path_for("ja"))
        for i, (head, reading, pos, sense) in enumerate([("今日", "きょう", "noun", "today"),
                                                         ("今日", "こんにち", "noun", "these days"),
                                                         ("学校", "がっこう", "noun", "school")], 1):
            c.execute("INSERT INTO entry (id, headword, reading, pos, sense) VALUES (?,?,?,?,?)",
                      (i, head, reading, pos, sense))
            c.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (head, i, "", ""))
        c.commit()
        c.close()

    def test_the_particles_said_wa_e_and_today_s_other_reading(self):
        said = wordgen.sentence_reading("ja", "今日は学校へ行きます。")
        ws = {w["t"].rstrip("。"): w for w in said["reading_words"]}
        self.assertEqual((ws["は"].get("s"), ws["へ"].get("s")), ("わ", "え"))
        self.assertIn("きょう わ がっこう え", said["reading_spoken"])
        self.assertIn("こんにち", [a["sound"] for a in ws["きょう"]["alts"]])
        self.assertNotIn("s", ws["がっこう"])

    def test_a_reading_the_lexicon_does_not_hold_is_not_offered(self):
        # the reader, 2026-12-18: 17 of 100 popovers listed a dialect's or a rare reading (手紙 てがん)
        c = sqlite3.connect(lookup.path_for("ja"))
        for i, (head, reading) in enumerate([("手紙", "てがみ"), ("手紙", "てがん")], 10):
            c.execute("INSERT INTO entry (id, headword, reading, pos, sense) VALUES (?,?,?,?,?)",
                      (i, head, reading, "noun", "a letter"))
            c.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (head, i, "", ""))
        c.commit()
        c.close()
        lookup._CONNS.__dict__.clear()
        said = wordgen.sentence_reading("ja", "手紙を書きます。")
        w = next(x for x in said["reading_words"] if x["t"].startswith("てがみ"))
        self.assertNotIn("てがん", [a["sound"] for a in w.get("alts") or ()])


class Chinese(Tmp):
    def setUp(self):
        super().setUp()
        import words
        if not words.available("zh"):
            self.skipTest("pkuseg is not here")

    def test_citation_tones_written_the_changes_spoken(self):
        said = wordgen.sentence_reading("zh", "我不去。")
        self.assertEqual(said["translit"], "wǒ bù qù.")
        self.assertEqual(said["translit_spoken"], "wǒ bú qù.")
        said = wordgen.sentence_reading("zh", "你好。")
        self.assertEqual((said["translit"], said["translit_spoken"]), ("nǐhǎo.", "níhǎo."))

    def test_a_reading_no_word_uses_is_not_offered(self):
        self.assertEqual(wordgen.sentence_reading("zh", "他")["translit_words"][0].get("alts"), None)   # not tuó

    def test_a_change_the_word_list_writes_is_not_written(self):
        said = wordgen.sentence_reading("zh", "一百")
        self.assertEqual((said["translit"], said["translit_spoken"]), ("yībǎi", "yìbǎi"))

    def test_a_character_alone_lists_its_readings(self):
        w = wordgen.sentence_reading("zh", "行")["translit_words"][0]
        self.assertIn("háng", [a["sound"] for a in w["alts"]] + [w["t"]])
        self.assertIn("xíng", [a["sound"] for a in w["alts"]] + [w["t"]])


class HowSaid(unittest.TestCase):
    """The sheet's "This reading: …" (the look-and-use review): each reason one plain sentence, one colon at most,
    the one the sheet puts before it"""

    def test_one_sentence_each(self):
        for how, said in wordsound.HOW_SAID.items():
            self.assertNotIn(":", said, "%s: %r" % (how, said))
        self.assertEqual(wordsound.HOW_SAID[wordsound.HOW_STANDARD],
                         "the standard language's (the others are a dialect's, an old one's or another spelling's)")


class LatinScript(unittest.TestCase):
    def test_no_line_for_a_latin_script_language(self):
        import languages
        for code in ("it", "fr", "de", "tr", "en", "es", "ca"):
            self.assertEqual(languages.get_or_default(code).script, "latin", code)


if __name__ == "__main__":
    unittest.main()
