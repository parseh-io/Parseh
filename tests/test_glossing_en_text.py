#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""English as the text, glossed in the learner's language (a0.8.7, lane entext).

    python3 -m unittest discover -s tests -p test_glossing_en_text.py

G1: the translation's words (lib/glosstranslate.words) for every script: a combining mark stays inside its word, a
half space joins a Persian word, and a script without spaces is cut into words by Parseh's own cutter (lib/words.py:
SudachiPy for Japanese, spacy-pkuseg for Chinese), or by its letters where the cutter is not installed.

G3: the compiled lexicon of an English word (lib/glosslexicon.py, its English branches): the article's entry before a
preposition's (the: not "For each; per."), an entry's own translation-table rows before the words a pivot through a
definition gives (explain: توضیح دادن, not مانیفست), and a table's English note never an equivalent.
"""
import os
import re
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import glosstranslate         # noqa: E402

# the words() of a0.8.6 and before, which every translation written in English must still get exactly
_OLD = re.compile(r"[^\W_]+(?:['’][^\W_]+)?", re.UNICODE)


def cut(text):
    return [text[a:b] for a, b in glosstranslate.words(text)]


def can_cut(code):
    try:
        import words
        return words.available(code)
    except Exception:
        return False


class TranslationWords(unittest.TestCase):
    def test_english_is_cut_as_before(self):
        for t in ("The old man opened the door slowly.", "If you don't hurry up, we'll miss the last train to London.",
                  "rock'n'roll, well-known — Harry’s 2nd café at 10:30; O'Brien's", "naïve résumé (1999) _x_ a_b",
                  "", "   ", "Mr. Gatsby’s—“ah!”"):
            self.assertEqual(glosstranslate.words(t), [[m.start(), m.end()] for m in _OLD.finditer(t)], t)

    def test_a_vowel_sign_stays_in_its_hindi_word(self):
        t = "\u092c\u0942\u0922\u093c\u0947 \u0906\u0926\u092e\u0940 \u0928\u0947 \u0927\u0940\u0930\u0947-" \
            "\u0927\u0940\u0930\u0947 \u0926\u0930\u0935\u093e\u091c\u093e \u0916\u094b\u0932\u093e\u0964"
        self.assertEqual(cut(t), t.rstrip("\u0964").replace("-", " ").split())

    def test_a_short_vowel_and_a_half_space_stay_in_their_word(self):
        fa = "\u0644\u064f\u063a\u064e\u062a \u062e\u0627\u0646\u0647\u200c\u0627\u0634 \u0645\u06cc\u200c\u0631\u0648\u0645."
        self.assertEqual(cut(fa), ["\u0644\u064f\u063a\u064e\u062a", "\u062e\u0627\u0646\u0647\u200c\u0627\u0634",
                                   "\u0645\u06cc\u200c\u0631\u0648\u0645"])
        ar = "\u0641\u064e\u062a\u064e\u062d\u064e \u0627\u0644\u0652\u0628\u064e\u0627\u0628\u064e"
        self.assertEqual(cut(ar), ar.split())

    def test_japanese_is_cut_into_words(self):
        if not can_cut("ja"):
            self.skipTest("SudachiPy is not installed in this Python")
        t = "\u5f7c\u5973\u306f\u5bdd\u308b\u524d\u306b\u8f9e\u66f8\u3067\u305d\u306e\u8a00\u8449\u3092\u8abf\u3079\u305f\u3002"
        got = cut(t)
        for w in ("\u5f7c\u5973", "\u8f9e\u66f8", "\u8a00\u8449", "\u8abf\u3079\u305f"):
            self.assertIn(w, got)
        self.assertNotIn("\u3002", "".join(got))

    def test_chinese_is_cut_into_words_and_latin_apart(self):
        if not can_cut("zh"):
            self.skipTest("spacy-pkuseg is not installed in this Python")
        t = "\u8001\u4eba\u5728\u8f66\u7ad9\u7b49\u5f85\u4e86\u8fd1\u4e24\u4e2a\u5c0f\u65f6\u3002"
        got = cut(t)
        for w in ("\u8001\u4eba", "\u8f66\u7ad9", "\u7b49\u5f85", "\u5c0f\u65f6"):
            self.assertIn(w, got)
        got = cut("\u4ed6\u53bb\u4e86London 2\u6b21\u3002")
        self.assertIn("London", got)
        self.assertNotIn("\u53bb\u4e86London", got)

    def test_without_the_cutter_an_unspaced_script_is_still_more_than_one_word(self):
        import words
        with mock.patch.object(words, "available", return_value=False):
            glosstranslate._words.cache_clear()
            try:
                zh = cut("\u8001\u4eba\u5728\u8f66\u7ad9")
                ja = cut("\u5f7c\u5973\u306f\u8f9e\u66f8\u3067")
            finally:
                glosstranslate._words.cache_clear()
        self.assertEqual(zh, list("\u8001\u4eba\u5728\u8f66\u7ad9"))
        self.assertEqual(ja, ["\u5f7c\u5973", "\u306f", "\u8f9e\u66f8", "\u3067"])

    def test_spans_are_in_order_and_never_cross(self):
        for t in ("\u5f7c\u5973\u306f Harry \u3068\u8a71\u3057\u305f\u3002", "\u0917\u092f\u093e \u0939\u0948",
                  "\u8001\u4eba\u5728\u8f66\u7ad9"):
            last = 0
            for a, b in glosstranslate.words(t):
                self.assertTrue(last <= a < b <= len(t), (t, a, b))
                last = b


class EnglishLexicon(unittest.TestCase):
    """A small en.db, shaped as the English Wiktionary's dump gives it (rows from the installed one)."""

    def setUp(self):
        import corpus
        import glosslexicon as LX
        import lookup
        import wordpack
        self.LX = LX
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        d, cor = os.path.join(td.name, "dict"), os.path.join(td.name, "corpus")
        os.makedirs(d)
        os.makedirs(cor)
        for p in (mock.patch.object(lookup, "DICT_DIR", d), mock.patch.object(corpus, "CORPUS_DIR", cor),
                  mock.patch.object(wordpack, "CORPUS_DIR", cor),
                  mock.patch.object(LX, "LEXICON_DIR", os.path.join(td.name, "lexicon"))):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(LX.close_all)
        self.addCleanup(LX._EN_CACHE.clear)
        LX._EN_CACHE.clear()
        c = sqlite3.connect(os.path.join(d, "en.db"))
        c.executescript(lookup.SCHEMA)
        c.executemany("INSERT INTO entry (id, headword, pos, sense) VALUES (?, ?, ?, ?)", [
            (633, "the", "article", "Used before a noun phrase, including a simple noun\nThe definite grammatical "
                                    "article that shows that the noun phrase that immediately follows it is definite."),
            (634, "the", "adv", "With a comparative or with more and a verb phrase, establishes a correlation."),
            (635, "the", "prep", "For each; per."),
            (700, "per", "prep", "For each."),
            (26412, "explain", "verb", "To make plain, manifest, or intelligible; to clear of obscurity.\n"
                                       "To give the reason for, justification for, or cause of."),
            (10644, "manifest", "noun", "A list of cargo."),
            (10645, "manifest", "verb", "To show plainly."),
            (900, "door", "noun", "A portal of entry into a building."),
            (950, "go", "verb", "To move.\nTo leave; to move away."), (951, "move", "verb", "To change place."),
            (2591, "would", "verb", "Wished, desired (something).\nA modal verb, the subjunctive of will; usually followed "
                                    "by a bare infinitive."),
            (2600, "modal verb", "noun", "A verb whose function is to express mood."),
            (2601, "desire", "verb", "To want."),
            (901, "portal", "noun", "An entrance."),
            (4656, "they", "det", "The, those.\nTheir."),
            (4655, "they", "pron", "A group of entities previously mentioned."),
            (4646, "he", "pron", "A male person or animal.\nThey; he or she (a person whose gender is unknown)."),
            (4610, "us", "pron", "Me and at least one other person.\nMe and the person addressed.\nWe, as me for I.\n"
                                 "Any entity the speaker is part of.\nPeople in general.\nThe person addressed.\n"
                                 "Used to imply connection.\nMe.\nMe (in all contexts).")])
        c.executemany("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) "
                      "VALUES (?, ?, 0, ?, ?, ?, ?)", [
                          (633, -1, "this", "fa", "\u0627\u06cc\u0646", "\u0627\u06cc\u0646"),
                          (633, -1, "article", "fa", "\u0631\u0627 for definite direct object",
                           "\u0631\u0627 for definite direct object"),
                          (700, 0, "for each", "fa", "\u0628\u0631\u0627\u06cc \u0647\u0631",
                           "\u0628\u0631\u0627\u06cc \u0647\u0631"),
                          (700, 0, "for each", "tr", "ba\u015f\u0131na", "ba\u015f\u0131na"),
                          (26412, -1, "to make intelligible", "fa", "\u062a\u0648\u0636\u06cc\u062d \u062f\u0627\u062f\u0646",
                           "\u062a\u0648\u0636\u06cc\u062d \u062f\u0627\u062f\u0646"),
                          (26412, -1, "to make intelligible", "fa", "\u0634\u0631\u062d \u062f\u0627\u062f\u0646",
                           "\u0634\u0631\u062d \u062f\u0627\u062f\u0646"),
                          (26412, -1, "to make intelligible", "tr", "a\u00e7\u0131klamak", "a\u00e7\u0131klamak"),
                          (10644, 0, "list of cargo", "fa", "\u0645\u0627\u0646\u06cc\u0641\u0633\u062a",
                           "\u0645\u0627\u0646\u06cc\u0641\u0633\u062a"),
                          (10645, 0, "to show plainly", "tr", "belli etmek", "belli etmek"),
                          (900, 0, "portal of entry", "fa", "\u062f\u0631", "\u062f\u0631"),
                          (2591, -1, "a possible future action", "de", "ob der Bus diesmal zu sp\u00e4t k\u00e4me.",
                           "ob der bus diesmal zu sp\u00e4t k\u00e4me."),
                          (2591, 2, "an action in the past that happened repeatedly", "de", "In the winters",
                           "in the winters"),
                          (2600, 0, "a verb expressing mood", "de", "Modalverb", "modalverb"),
                          (2601, 0, "to want", "de", "w\u00fcnschen", "w\u00fcnschen"),
                          (950, -1, "to depart", "fa", "\u0631\u0641\u062a\u0646", "\u0631\u0641\u062a\u0646"),
                          (951, 0, "to change place", "fa", "\u062d\u0631\u06a9\u062a \u06a9\u0631\u062f\u0646",
                           "\u062d\u0631\u06a9\u062a \u06a9\u0631\u062f\u0646"),
                          (901, 0, "entrance", "fa", "\u062f\u0631\u0648\u0627\u0632\u0647",
                           "\u062f\u0631\u0648\u0627\u0632\u0647"),
                          (4655, -1, "third-person plural pronoun", "es", "ellos", "ellos"),
                          (4655, -1, "third-person plural pronoun", "es", "elle", "elle"),
                          (633, 0, "definite article", "es", "el", "el"),
                          (4646, 3, 'personal pronoun "he"', "es", "\u00e9l", "\u00e9l"),
                          (4610, 7, "colloquial: me", "de", "mich", "mich"),
                          (4610, 8, 'objective case of "we"', "de", "uns", "uns")])
        c.executemany("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (?, ?, ?, ?, ?)", [
            (5383, "jerk", "noun", "A sudden movement.\nMasturbation.", "\nslang"),
            (5384, "jerk", "verb", "To pull.\nTo masturbate.", "transitive\nUS,slang,vulgar"),
            (5390, "masturbation", "noun", "Stimulation.", ""), (5391, "masturbate", "verb", "To stimulate.", ""),
            (5392, "pull", "verb", "To draw toward.", ""),
            (5393, "movement", "noun", "A change of place.", ""),
            (5394, "attract", "verb", "To pull toward without touching.", "transitive"),
            (5395, "wallop", "noun", "A heavy blow, a punch.", ""),
            (5396, "blow", "noun", "A strike.", ""),
            (5397, "twitch", "verb", "To make a sudden movement.", ""),
            (5398, "vest", "noun", "A sleeveless garment.", ""), (5399, "confer", "verb", "To grant.", ""),
            (5401, "garment", "noun", "A piece of clothing.", ""), (5402, "vest", "verb", "To clothe.", ""),
            (5403, "shirt", "noun", "A garment.", ""), (5404, "shirt", "verb", "To clothe.", ""),
            (5405, "robe", "verb", "To dress; to shirt.", ""),
            (5408, "open the door", "verb", "To allow access or facilitate.", ""),
            (5409, "allow", "verb", "To permit.", ""),
            (5406, "our", "determiner", "Of, from, or belonging to us.", ""), (5407, "from", "prep", "Away.", ""),
            (5400, "attach", "verb", "To come into legal operation; to vest.", "")])
        c.executemany("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) "
                      "VALUES (?, 0, 0, ?, 'fa', ?, ?)", [
                          (5390, "stimulation", "\u062c\u0644\u0642", "\u062c\u0644\u0642"),
                          (5391, "to stimulate", "\u062c\u0644\u0642 \u0632\u062f\u0646", "\u062c\u0644\u0642 \u0632\u062f\u0646"),
                          (5392, "to draw toward", "\u06a9\u0634\u06cc\u062f\u0646", "\u06a9\u0634\u06cc\u062f\u0646"),
                          (5393, "a change of place", "حرکت", "حرکت"), (5396, "a strike", "ضربه", "ضربه"),
                          (5398, "garment worn over a shirt", "جلیقه", "جلیقه"),
                          (5398, "confer/give property or power", "واگذار کردن", "واگذار کردن"),
                          (5403, "garment worn on top", "پیراهن", "پیراهن"), (5407, "away", "از", "از"),
                          (5409, "to permit", "اجازه دادن", "اجازه دادن")])
        c.executemany("INSERT INTO entry (id, headword, pos, sense) VALUES (?, ?, ?, ?)", [
            (6001, "more", "adv", "To a greater degree."), (6002, "would", "verb", "Wished."),
            (6003, "speak", "verb", "To talk.")])
        c.executemany("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) "
                      "VALUES (?, ?, 0, ?, ?, ?, ?)", [
                          (6001, 0, "comparative degree", "de", "-er", "-er"),
                          (6001, 0, "comparative degree", "de", "mehr", "mehr"),
                          (6001, 0, "comparative degree", "fa", "\u0640\u062a\u0631", "\u0640\u062a\u0631"),
                          (6001, 0, "comparative degree", "fa", "\u0628\u06cc\u0634\u062a\u0631",
                           "\u0628\u06cc\u0634\u062a\u0631"),
                          (6002, 0, "conditional", "es", "conditional tense", "conditional tense"),
                          (6002, 0, "conditional", "fr", "modal", "modal"),
                          (6002, 0, "conditional", "es", "querer", "querer"),
                          (6003, 0, "to talk", "es", "-ar/-ir", "-ar/-ir"),
                          (6003, 0, "to talk", "es", "hablar", "hablar"),
                          (6003, 0, "to talk", "fr", "Il parle très bien le français", "il parle très bien le français"),
                          (6003, 0, "to talk", "de", "Fels in der Brandung", "fels in der brandung"),
                          (6004, 0, "to enjoy", "fa", "از ... خوش... آمدن", "از ... خوش... آمدن"),
                          (6004, 0, "to enjoy", "es", "caer bien [with le and a]", "caer bien [with le and a]"),
                          (6005, 0, "possessive", "fr", "ton m ta f tes", "ton m ta f tes"),
                          (6005, 0, "possessive", "fr", "ton", "ton"),
                          (6005, 0, "possessive", "ja", "...の", "...の"),
                          (6005, 0, "possessive", "ja", "あなたの", "あなたの")])
        c.executemany("INSERT INTO entry (id, headword, pos, sense) VALUES (?, ?, ?, ?)", [
            (6004, "like", "verb", "To enjoy."), (6005, "thy", "det", "Your.")])
        c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (5000, 'what', 'pron', 'Which thing.')")
        c.executemany("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded, tags) "
                      "VALUES (5000, 0, 0, 'which thing', 'zh', ?, ?, ?)", [
                          ("\u4ec0\u9ebc", "\u4ec0\u9ebc", "Chinese Mandarin,Traditional-Chinese"),
                          ("\u4ec0\u4e48", "\u4ec0\u4e48", "Chinese Mandarin,Simplified-Chinese")])
        c.commit()
        c.close()

    def first(self, gloss, word):
        ss = self.LX.senses("en", gloss, word)
        return next((e["text"] for s in ss for e in s["equivalents"]), None), ss

    def test_a_pronoun_s_own_row_before_a_pointer_to_another_word(self):
        # en-es «they» -> el ("The, those." via the), «he» -> elle (via they): the pronoun's own row first
        first, ss = self.first("es", "they")
        self.assertEqual(first, "ellos", [(s["definition"], [e["text"] for e in s["equivalents"]]) for s in ss])
        first, ss = self.first("es", "he")
        self.assertEqual(first, "\u00e9l", [(s["definition"], [e["text"] for e in s["equivalents"]]) for s in ss])

    def test_a_register_s_row_after_the_plain_rows(self):
        # en-de «us» -> mich ("colloquial: me", line 7) before «uns» ('objective case of "we"', line 8)
        first, ss = self.first("de", "us")
        self.assertEqual(first, "uns", [(s["definition"], [e["text"] for e in s["equivalents"]]) for s in ss])

    def test_a_slang_vulgar_or_obsolete_sense_is_never_first(self):
        # en-fa 119 «The line jerking» -> جلق زدن: the vulgar verb sense, or the slang noun's جلق, first; a learner
        # must never get a vulgar word first while a plain sense has an equivalent
        first, ss = self.first("fa", "jerk")
        self.assertNotIn(first, ("\u062c\u0644\u0642", "\u062c\u0644\u0642 \u0632\u062f\u0646"),
                         [(s["definition"], s["labels"], [e["text"] for e in s["equivalents"]]) for s in ss])
        self.LX.EN_PIVOT_HEAD, was = False, self.LX.EN_PIVOT_HEAD
        try:
            self.LX.close_all()
            import shutil
            shutil.rmtree(self.LX.LEXICON_DIR, ignore_errors=True)
            first, ss = self.first("fa", "jerk")
            self.assertEqual(first, "\u06a9\u0634\u06cc\u062f\u0646")     # the plain verb's, never the vulgar
        finally:
            self.LX.EN_PIVOT_HEAD = was

    def test_a_preposition_alone_is_no_meaning_of_a_word_that_is_none(self):   # eval-c en-fr 146 our -> «de»
        ss = self.LX.senses("en", "fa", "our")
        self.assertNotIn("از", [e["text"] for s in ss for e in s["equivalents"]])

    def test_a_pivot_takes_the_table_of_the_sense_s_part_of_speech(self):   # attach «to vest» -> yelek, Unterhemd:
        # en.db files vest's verb table (confer/give property) under the noun
        ss = self.LX.senses("en", "fa", "attach")
        self.assertEqual([e["text"] for s in ss for e in s["equivalents"]], ["واگذار کردن"])
        # a verb with only the noun's table gives nothing (attach in tr, es, fa: yelek, camiseta, ژیلت)
        ss = self.LX.senses("en", "fa", "robe")
        self.assertNotIn("پیراهن", [e["text"] for s in ss for e in s["equivalents"]])

    def test_a_sense_with_nothing_is_pivoted_through_its_head_word(self):   # diag-d S-sense-pivot-head
        # off by default (the coordinator, 12-24: until its first meanings are read); the rule itself, on
        self.assertFalse(self.LX.EN_PIVOT_HEAD)
        self.assertEqual([e["text"] for s in self.LX.senses("en", "fa", "wallop") for e in s["equivalents"]], [])
        self.LX.close_all()
        import shutil
        shutil.rmtree(self.LX.LEXICON_DIR, ignore_errors=True)
        self.LX.EN_PIVOT_HEAD = True
        self.addCleanup(setattr, self.LX, "EN_PIVOT_HEAD", False)
        # en-fa 10 attract -> تعمیر کردن (via "to fix"), 119 jerk, 139 wallop -> آبجو, 112 twitch
        sense = lambda g, w, d: next(([e["text"] for e in s["equivalents"]] for s in self.LX.senses("en", g, w)
                                      if s["definition"] == d), None)
        self.assertEqual(sense("fa", "jerk", "A sudden movement."), ["حرکت"])
        self.assertEqual(sense("fa", "attract", "To pull toward without touching."), ["\u06a9\u0634\u06cc\u062f\u0646"])
        self.assertEqual(sense("fa", "wallop", "A heavy blow, a punch."), ["ضربه"])
        self.assertEqual(sense("fa", "twitch", "To make a sudden movement."), [])       # make: no head of its own
        # behind every sense with an equivalent of its own: the first meaning never comes by a head word
        first, ss = self.first("fa", "jerk")
        self.assertEqual(first, "\u06a9\u0634\u06cc\u062f\u0646", [(s["definition"], [e["text"] for e in s["equivalents"]])
                                                              for s in ss])
        self.assertIsNone(self.LX._definition_head("Plural of year.", "noun"))       # years: never «ساعت»
        # an idiom's meaning is never its definition's head word (open the door «To allow access»: اجازه دادن)
        self.assertEqual([e["text"] for s in self.LX.senses("en", "fa", "open the door") for e in s["equivalents"]],
                         [])
        self.assertIsNone(self.LX._definition_head("Simple past of make.", "verb"))

    def test_no_affix_label_or_example_is_an_equivalent(self):    # diag-d S-equiv-clean, S-no-affix-gloss
        # en-de 45 «-ster», en-es 82 «rehusarse -ir», 77 «conditional tense ser», en-fr 70 «il modal parlerait»
        eqs = lambda g, w: [e["text"] for s in self.LX.senses("en", g, w) for e in s["equivalents"]]
        self.assertEqual(eqs("de", "more"), ["mehr"])
        self.assertEqual(eqs("fa", "more"), ["\u0628\u06cc\u0634\u062a\u0631"])
        self.assertEqual(eqs("es", "would"), ["querer"])
        self.assertEqual(eqs("fr", "would"), [])
        self.assertEqual(eqs("es", "speak"), ["hablar"])
        self.assertEqual(eqs("fr", "speak"), [])
        self.assertEqual(eqs("de", "speak"), ["Fels in der Brandung"])   # German writes its nouns with a capital
        self.assertEqual(eqs("fa", "like"), ["از ... خوش... آمدن"])      # a frame of words is a meaning
        self.assertEqual(eqs("es", "like"), ["caer bien"])               # its English note cut, the words kept
        self.assertEqual(eqs("fr", "thy")[0], "ton")                     # the forms with their genders: words
        self.assertNotIn("ton m ta f tes", eqs("fr", "thy"))
        self.assertEqual(eqs("ja", "thy"), ["あなたの"])                  # a lone particle in a frame is none

    def test_chinese_is_the_simplified_row(self):
        # the rebuilt en.db (dict, 2026-12-24) keeps Traditional and Simplified apart: 799 of the 2,000 commonest
        # heads came out 什麼, and Parseh's zh teaches the simplified characters (docs/languages.md)
        first, ss = self.first("zh", "what")
        self.assertEqual(first, "\u4ec0\u4e48")
        self.assertNotIn("\u4ec0\u9ebc", [e["text"] for s in ss for e in s["equivalents"]])

    def test_the_is_the_article_not_for_each(self):
        for g in ("fa", "tr"):
            first, ss = self.first(g, "the")
            self.assertEqual(ss[0]["pos"], "article", (g, ss[0]))
        # Persian's table has a row for the article; Turkish's none, so its "the" is the grammar table's (G2)
        self.assertNotEqual(self.first("fa", "the")[0], "\u0628\u0631\u0627\u06cc \u0647\u0631")

    def test_an_entry_s_own_table_row_before_a_definition_s_pivot(self):
        self.assertEqual(self.first("fa", "explain")[0], "\u062a\u0648\u0636\u06cc\u062d \u062f\u0627\u062f\u0646")
        self.assertEqual(self.first("tr", "explain")[0], "a\u00e7\u0131klamak")

    def test_a_table_s_english_note_is_no_equivalent(self):
        _first, ss = self.first("fa", "the")
        eqs = [e["text"] for s in ss for e in s["equivalents"]]
        self.assertFalse([e for e in eqs if re.search("[A-Za-z]", e)], eqs)

    def test_an_entry_s_sense_with_its_own_row_before_a_sense_of_pivots(self):
        # go: sense 0 reaches حرکت کردن only through "move"; the table's own رفتن (line -1, no label shared) first
        self.assertEqual(self.first("fa", "go")[0], "\u0631\u0641\u062a\u0646")

    def test_a_grammar_term_in_a_definition_is_no_meaning(self):
        # en-de 70, 77: would -> "Modalverb", through "A modal verb, the subjunctive of will"'s words pivoted
        eqs = [e["text"] for s in self.LX.senses("en", "de", "would") for e in s["equivalents"]]
        self.assertNotIn("Modalverb", eqs)

    def test_an_example_sentence_of_the_table_is_no_meaning(self):
        # the dump left a table's example in a row of "would" (ob der Bus diesmal zu spät käme., In the winters)
        eqs = [e["text"] for s in self.LX.senses("en", "de", "would") for e in s["equivalents"]]
        self.assertFalse([e for e in eqs if e.endswith(".") or "the" in e.casefold().split()], eqs)
        # an interjection's and an abbreviation's rows stay words; "an auxiliary" is a helper
        self.assertFalse(self.LX._table_example("hallo!"))
        self.assertFalse(self.LX._table_example("Dr."))
        self.assertFalse(self.LX._grammar_term("an auxiliary"))
        self.assertTrue(self.LX._grammar_term("an auxiliary verb"))

    def test_a_sense_s_own_table_row_keeps_its_place(self):
        # door: the table row under its sense (en-tables) stays first, the pivot through "portal" after it
        self.assertEqual(self.first("fa", "door")[0], "\u062f\u0631")


class EnglishGrammarWords(unittest.TestCase):
    """en-tr's group A (REPORT.md): the -> başına, of -> beri, to -> -mek, be -> var, have -> sahip olmak; and
    en-fa's the -> برای هر, to -> ـدن, had been -> داشتن بودن, will -> خواستن (en-AS-THE-TEXT.md)."""

    SAY_NOTHING = ("the", "The", "to", "of", "had", "been", "be", "was", "are", "were", "is", "have", "has", "will",
                   "would", "did", "do", "does", "it", "It", "there")

    def g(self, gloss, word, lemma=None, upos=None):
        import glossphrase
        return glossphrase.grammar("en", gloss, word, lemma or word.casefold(), upos=upos)

    def test_a_grammar_word_that_says_nothing_is_marked_so(self):
        for gloss in ("fa", "tr"):
            for w in self.SAY_NOTHING:
                self.assertEqual(self.g(gloss, w), "", (gloss, w))

    def test_a_grammar_word_with_a_word_of_its_own(self):
        for gloss, w, said in (("fa", "in", "\u062f\u0631"), ("fa", "and", "\u0648"), ("fa", "a", "\u06cc\u06a9"),
                               ("fa", "we", "\u0645\u0627"), ("tr", "with", "ile"), ("tr", "and", "ve"),
                               ("tr", "a", "bir"), ("tr", "we", "biz"), ("fa", "don't", "\u0646\u0647"),
                               ("tr", "didn't", "de\u011fil"), ("tr", "didn’t", "de\u011fil")):
            self.assertEqual(self.g(gloss, w), said, (gloss, w))

    def test_the_part_of_speech_decides_where_it_is_given(self):
        self.assertEqual(self.g("fa", "to", upos="PART"), "")
        self.assertEqual(self.g("fa", "to", upos="ADP"), "\u0628\u0647")
        self.assertEqual(self.g("fa", "there", upos="ADV"), "\u0622\u0646\u062c\u0627")
        self.assertEqual(self.g("tr", "that", upos="DET"), "o")

    def test_every_learner_s_language_has_its_table(self):
        # not Italian now (the owner, 2026-12-24); the core set in each: the articles, to, of, the auxiliaries
        import glossphrase
        self.assertEqual(sorted(glossphrase.GRAMMAR["en"]), sorted("fa tr ar hi de fr es ca ja zh".split()))
        for gloss, table in glossphrase.GRAMMAR["en"].items():
            for w in ("the", "a", "to", "to|PART", "to|ADP", "of", "had", "been", "will", "do", "it", "there", "not",
                      "don't", "and", "in", "i", "we"):
                self.assertIn(w, table, (gloss, w))
            for w in (("the",) if gloss not in ("de", "fr", "es", "ca") else ()) + ("had", "been", "do", "did",
                                                                              "there") + \
                    (("to|PART",) if gloss != "de" else ()):
                self.assertEqual(table[w], "", (gloss, w))      # German writes zu before its infinitive; an
                #                                                 article where the language has one
            self.assertTrue(table["not"] and table["and"] and table["we"], gloss)

    def test_would_is_not_will_in_german(self):
        # en-de 77 «would be perfectly looked after» -> «werden perfekt sich kümmern um» (b875b8a4): würde, its own form
        self.assertEqual(self.g("de", "would"), "w\u00fcrde")
        self.assertEqual(self.g("de", "will"), "werden")

    def test_it_is_said_where_the_language_writes_it(self):
        # UDPipe on 1,813 paragraphs (gatsby, dalloway): it PRON 1114, expl 45 -- 96 % a thing referred to
        self.assertEqual(self.g("zh", "it"), "\u5b83")
        self.assertEqual(self.g("hi", "it"), "\u092f\u0939")
        self.assertEqual(self.g("tr", "it"), "")       # Turkish, Persian, Spanish drop it

    def test_a_word_not_listed_is_the_lexicon_s(self):
        self.assertIsNone(self.g("fa", "door"))
        self.assertIsNone(self.g("tr", "slowly"))

    def test_the_text_s_own_lists_into_english_unchanged(self):
        import glossphrase
        self.assertEqual(glossphrase.grammar("fa", "en", "\u0631\u0627", "\u0631\u0627"), "(obj.)")
        self.assertEqual(glossphrase.grammar("it", "en", "della", "della"), "of the")
        self.assertIsNone(glossphrase.grammar("fa", "it", "\u0631\u0627", "\u0631\u0627"))


class EnglishPeriphrasticAuxiliaries(unittest.TestCase):
    """en-tr #9 «are going to play» and #138 «and was going to tell»: going -> kalkış (the noun).  An auxiliary of
    several words, read as one unit, is one grammar word: its key the phrase's lemma (be going to), or its surface
    with the auxiliary's form (are going to, 'd rather, gonna)."""

    PHRASES = ("be going to", "have to", "used to", "be able to", "ought to", "would rather", "be about to")

    def g(self, gloss, surface, lemma=None, upos=None):
        import glossphrase
        return glossphrase.grammar("en", gloss, surface, lemma, upos=upos)

    def test_every_table_holds_the_phrases(self):
        import glossphrase
        for gloss, table in glossphrase.GRAMMAR["en"].items():
            for p in self.PHRASES:
                self.assertIn(p, table, (gloss, p))

    def test_going_to_is_the_future_never_a_departure(self):
        for surface in ("are going to", "was going to", "is going to", "'s going to", "\u2019re going to",
                        "gonna", "going to"):
            self.assertEqual(self.g("tr", surface), "", surface)              # Turkish says it by -(y)AcAk
            self.assertEqual(self.g("de", surface), "werden", surface)
            self.assertEqual(self.g("fr", surface), "aller", surface)
        self.assertEqual(self.g("tr", "are going to", "be going to"), "")
        self.assertEqual(self.g("tr", "going to", "go"), "")

    def test_the_forms_of_each_phrase(self):
        self.assertEqual(self.g("de", "had to"), "müssen")
        self.assertEqual(self.g("de", "has to"), "müssen")
        self.assertEqual(self.g("tr", "had to", "have to"), "zorunda")
        self.assertEqual(self.g("de", "used to"), "früher")
        self.assertEqual(self.g("de", "was able to"), "können")
        self.assertEqual(self.g("de", "ought to"), "sollen")
        self.assertEqual(self.g("de", "'d rather"), "lieber")
        self.assertEqual(self.g("de", "would rather"), "lieber")
        self.assertEqual(self.g("de", "were about to"), "gleich")

    def test_one_word_is_no_phrase(self):
        self.assertIsNone(self.g("tr", "going", "go", "VERB"))           # he is going home: the lexicon's
        self.assertIsNone(self.g("de", "rather"))
        self.assertIsNone(self.g("de", "going to the station"))          # going to + a noun: no unit is asked

    def test_the_key_for_a_unit(self):
        import glossphrase
        self.assertEqual(glossphrase.periphrastic("were about to", "about to"), "be about to")
        self.assertEqual(glossphrase.periphrastic("are going to", "be going to"), "be going to")
        self.assertEqual(glossphrase.periphrastic("had to"), "have to")
        self.assertIsNone(glossphrase.periphrastic("go back", "go back"))


class EnglishGrammarKeys(unittest.TestCase):
    """diag-d S-grammar-keys (en-fa 46, 109 «about an hour», 133 «much doubt», 137 «we were out», 46 «Why,», 54 «How
    long»; en-tr, en-fr, en-es the same chunks): the words' own keys, in all ten languages."""

    GLOSSES = ("fa", "tr", "ar", "hi", "de", "fr", "es", "ca", "ja", "zh")

    def g(self, gloss, w, upos=None):
        import glossphrase
        return glossphrase.grammar("en", gloss, w, w, upos=upos)

    def test_about_before_a_number_is_about_so_many(self):
        want = dict(fa="حدود", tr="yaklaşık", de="etwa", fr="environ", es="unos", zh="大约")
        for gloss, word in want.items():
            self.assertEqual(self.g(gloss, "about", "ADV"), word, gloss)
        self.assertEqual(self.g("fa", "about", "ADP"), "درباره")      # about the war: as before

    def test_a_relative_which_is_not_the_question_s(self):   # census en-es 15 «which attracted so»: que, not cuál
        import glossphrase as G
        rel = {"PronType": "Rel"}
        for gloss, want in (("es", "que"), ("fr", "qui"), ("ca", "que"), ("fa", "که"), ("de", "der"), ("ar", "الذي"),
                            ("hi", "जो"), ("tr", ""), ("ja", ""), ("zh", "的")):
            self.assertEqual(G.grammar("en", gloss, "which", "which", "PRON", rel), want, gloss)
        self.assertEqual(G.grammar("en", "es", "which", "which", "PRON"), "cuál")             # no feats: as before
        self.assertEqual(G.grammar("en", "es", "which", "which", "PRON", {"PronType": "Int"}), "cuál")

    def test_spanish_on_is_en(self):            # census en-es 34 «on clean», 145 «on the water»: en, not sobre
        self.assertEqual(self.g("es", "on", "ADP"), "en")

    def test_most_of_and_the_most(self):         # eval-c en-fr 31 «Most of the remaining women» -> «meilleur»
        for gloss in self.GLOSSES:
            self.assertTrue(self.g(gloss, "most", "ADJ"), gloss)
            self.assertTrue(self.g(gloss, "most", "ADV"), gloss)
        self.assertEqual(self.g("fr", "most", "ADJ"), "la plupart")
        self.assertEqual(self.g("fr", "most", "ADV"), "le plus")

    def test_since_while_next_in_every_language(self):      # diag-d S-pos-sense: en-fa 131 «since» -> کی, 117 next
        for gloss in self.GLOSSES:
            for w, upos in (("since", "SCONJ"), ("since", "ADP"), ("while", "SCONJ"), ("next", "ADJ")):
                self.assertTrue(self.g(gloss, w, upos), (gloss, w, upos))
        self.assertEqual(self.g("fa", "since", "SCONJ"), "از وقتی که")
        self.assertEqual(self.g("de", "since", "ADP"), "seit")
        self.assertEqual(self.g("fa", "next", "ADJ"), "بعدی")

    def test_much_out_why_how_long_in_every_language(self):
        for gloss in self.GLOSSES:
            for w, upos in (("much", "ADJ"), ("much", "ADV"), ("out", "ADV"), ("how long", None)):
                self.assertTrue(self.g(gloss, w, upos), (gloss, w))
            self.assertEqual(self.g(gloss, "why", "INTJ"), "", gloss)   # «Why, about an hour.»: no question
        self.assertEqual(self.g("fa", "out", "ADV"), "بیرون")
        self.assertEqual(self.g("fr", "much", "ADJ"), "beaucoup de")
        self.assertEqual(self.g("de", "how long"), "wie lange")
        self.assertEqual(self.g("fa", "why", "ADV"), "چرا")              # a question's why: as before


class _PW:
    def __init__(self, id, word, lemma, upos, head, relation, feats=None):
        self.id, self.word, self.lemma, self.upos, self.head, self.relation = id, word, lemma, upos, head, relation
        self.feats = feats or {}


class _Tok:
    def __init__(self, start, end, pw):
        self.start, self.end, self._pw = start, end, pw

    def parsed(self):
        return [self._pw]


class _Analysis:
    def __init__(self, rows):
        self.tokens, at = [], 0
        for pw in rows:
            self.tokens.append(_Tok(at, at + len(pw.word), pw))
            at += len(pw.word) + 1


def _words(rows, said):
    """glossing's words for a parse: each word's unit, its parse id, and what it says (marker for grammar words)."""
    out, at = [], 0
    for pw in rows:
        w = {"span": [at, at + len(pw.word)], "unit": {"words": [pw.word], "kind": "word"}, "_ud": [[pw.id], []],
             "equivalent": ""}             # glossing's words carry "marker" only where one was given
        x = said.get(pw.word)
        if isinstance(x, tuple):
            w["marker"] = x[0]
        elif x is not None:
            w["equivalent"] = x
        out.append(w)
        at += len(pw.word) + 1
    return out


class EnglishAgreement(unittest.TestCase):
    """en-fr's group A (REPORT.md): «le salle» (34), «les orchestre» (40), «un heure» (46), «les docteur» (69),
    «être» unconjugated (15, 34), «y avoir» (98), «avoir» for were (137); en-de's «der Orchester» (6), «im der»
    (71), «der Schläge» (139).  The article from the gender English Wiktionary's tables tag on the noun's row."""

    def setUp(self):
        import glosslexicon as LX
        import lookup
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        d = os.path.join(td.name, "dict")
        os.makedirs(d)
        p = mock.patch.object(lookup, "DICT_DIR", d)
        p.start()
        self.addCleanup(p.stop)
        LX.gender.cache_clear()
        self.addCleanup(LX.gender.cache_clear)
        c = sqlite3.connect(os.path.join(d, "en.db"))
        c.executescript(lookup.SCHEMA)
        c.executemany("INSERT INTO entry (id, headword, pos, sense) VALUES (?, ?, 'noun', ?)", [
            (1, "hall", "A corridor."), (2, "orchestra", "A group of musicians."), (3, "hour", "Sixty minutes."),
            (4, "doctor", "A physician."), (5, "book", "A written work."), (6, "pound", "A unit of mass."),
            (7, "room", "A part of a building."), (8, "question", "A sentence that asks."), (9, "law", "A rule."),
            (10, "wallop", "A blow."), (11, "world", "The earth."), (12, "singing", "Song."),
            (13, "malevolence", "Ill will.")])
        rows = [(1, "fr", "salle", "feminine"), (1, "de", "Halle", "feminine"), (2, "fr", "orchestre", "masculine"),
                (2, "de", "Orchester", "neuter"), (3, "fr", "heure", "feminine"), (4, "fr", "docteur", "masculine"),
                (4, "fr", "docteure", "feminine"), (5, "fr", "livre", "masculine"), (6, "fr", "livre", "feminine"),
                (6, "fr", "livre", "feminine"), (7, "de", "Raum", "masculine"), (8, "de", "Frage", "feminine"),
                (8, "fr", "question", "feminine"), (9, "de", "Gesetz", "neuter"), (9, "fr", "loi", "feminine"),
                (10, "de", "Schlag", "masculine"), (10, "fr", "coup", "masculine"), (3, "es", "hora", "feminine"),
                (11, "es", "mundo", "masculine"), (12, "es", "canto", "masculine"),
                (13, "fr", "malveillance", "feminine"), (10, "es", "zurra", "feminine")]
        c.executemany("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded, tags) "
                      "VALUES (?, 0, 0, '', ?, ?, ?, ?)", [(e, g, w, w.casefold(), t) for e, g, w, t in rows])
        c.commit()
        c.close()

    def test_a_noun_s_gender_from_the_tables(self):
        import glosslexicon as LX
        self.assertEqual(LX.gender("fr", "salle"), "f")
        self.assertEqual(LX.gender("de", "Orchester"), "n")
        self.assertEqual(LX.gender("fr", "livre", "book"), "m")          # the English word's own rows first
        self.assertEqual(LX.gender("fr", "livre", "pound"), "f")
        self.assertIsNone(LX.gender("fr", "chose"))                       # no row: never guessed

    def test_the_article_agrees(self):
        import glossphrase as G
        self.assertEqual(G.determiner("fr", "the", "f", "sg", before="salle"), "la")
        self.assertEqual(G.determiner("fr", "the", "m", "sg", before="orchestre"), "l'")
        self.assertEqual(G.determiner("fr", "the", "m", "sg", before="docteur"), "le")
        self.assertEqual(G.determiner("fr", "an", "f", "sg", before="heure"), "une")
        self.assertEqual(G.determiner("fr", "the", None, "pl"), "les")       # the plural says no gender
        self.assertEqual(G.determiner("fr", "the", None, "sg"), "le")        # unknown: the masculine, never nothing
        self.assertEqual(G.determiner("es", "the", None, "pl"), "los")
        self.assertEqual(G.determiner("es", "the", "f", "pl"), "las")
        self.assertEqual(G.determiner("ca", "the", "f", "sg", before="hora"), "l'")
        self.assertEqual(G.determiner("de", "the", "n", "sg"), "das")
        self.assertEqual(G.determiner("de", "the", "m", "sg", "acc"), "den")
        self.assertEqual(G.determiner("de", "the", "n", "sg", "dat"), "dem")
        self.assertEqual(G.determiner("de", "a", "f", "sg", "dat"), "einer")
        self.assertEqual(G.determiner("de", "the", None, "sg"), "der")

    def test_a_possessive_or_demonstrative_agrees_or_keeps_its_word(self):
        import glossphrase as G
        self.assertEqual(G.determiner("fr", "my", "f", "sg", before="maison"), "ma")
        self.assertEqual(G.determiner("fr", "my", "f", "sg", before="heure"), "mon")
        self.assertEqual(G.determiner("fr", "this", "m", "sg", before="homme"), "cet")
        self.assertEqual(G.determiner("fr", "these", None, "sg"), "ces")
        self.assertEqual(G.determiner("es", "my", None, "sg"), "mi")           # one form for both genders
        self.assertIsNone(G.determiner("fr", "my", None, "sg"))                # the table's mon stays
        self.assertEqual(G.determiner("de", "her", "f", "sg", "acc"), "ihre")
        self.assertEqual(G.determiner("de", "our", "m", "sg", "dat"), "unserem")
        self.assertEqual(G.determiner("de", "this", "n", "sg"), "dieses")
        self.assertEqual(G.determiner("ar", "this", "f", "sg"), "\u0647\u0630\u0647")
        self.assertIsNone(G.determiner("ar", "the", "f", "sg"))                # Arabic's article: the table's

    def test_be_and_have_of_their_own_are_conjugated(self):
        import glossphrase as G
        self.assertEqual(G.conjugate("fr", "be", "Past", 3, "sg"), "\u00e9tait")
        self.assertEqual(G.conjugate("fr", "be", "Past", 3, "sg", there=True), "il y avait")
        self.assertEqual(G.conjugate("de", "be", "Past", 3, "sg", there=True), "es gab")
        self.assertEqual(G.conjugate("fr", "have", "Past", 1, "pl"), "avions")
        self.assertEqual(G.conjugate("de", "be", "Past", 1, "pl"), "waren")
        self.assertIsNone(G.conjugate("es", "be", "Past", 3, "sg"))             # ser or estar: not guessed
        self.assertEqual(G.conjugate("es", "be", "Past", 3, "sg", there=True), "hab\u00eda")

    def _agree(self, gloss, rows, said, translation=None):
        import glossphrase as G
        words = _words(rows, said)
        G.agree(gloss, words, _Analysis(rows), translation=translation)
        return [w["marker"] if w.get("marker") is not None else w["equivalent"] for w in words]

    def test_the_parse_s_ids_are_ordered_as_numbers(self):
        # UDPipe's ids are "s0.w10": as text s0.w10 sorts before s0.w2, and the nouns of words 10-19 stood "between"
        # the article and its noun (census en-fr «le corde», en-es «el nota», «unos halcón»)
        def pw(n, *a, **k):
            return _PW("s0.w%d" % n, *a, **k)
        pad = [pw(n, "x%d" % n, "x", "NOUN", "s0.w2", "nmod") for n in range(3, 12)]
        rows = [pw(1, "The", "the", "DET", "s0.w2", "det"), pw(2, "line", "line", "NOUN", None, "root",
                                                                {"Number": "Sing"})] + pad
        self.assertEqual(self._agree("fr", rows, {"The": ("le",), "line": "corde"},
                                      "La corde se tire")[:2], ["la", "corde"])
        rows = [pw(n, "y%d" % n, "y", "VERB", None, "dep") for n in range(1, 9)] + [
            pw(9, "the", "the", "DET", "s0.w10", "det"), pw(10, "notes", "note", "NOUN", "s0.w8", "obj",
                                                        {"Number": "Plur"})]
        rows[2] = pw(3, "suggestion", "suggestion", "NOUN", None, "nsubj", {"Number": "Sing"})
        self.assertEqual(self._agree("es", rows, {"the": ("el",), "notes": "nota"},
                                      "que ella cantara las notas")[8:], ["las", "nota"])

    def _gloss_dict(self, gloss, rows):
        """A gloss language's own dictionary (kaikki's entry table) for `gloss` alone."""
        import sqlite3, glossphrase
        db = sqlite3.connect(":memory:", check_same_thread=False)
        db.execute("CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT, sense TEXT, sense_tags TEXT)")
        db.executemany("INSERT INTO entry (headword, pos, sense_tags, sense) VALUES (?, ?, ?, ?)",
                       [tuple(r) + ("",) * (4 - len(r)) for r in rows])
        p = mock.patch.object(glossphrase, "_gloss_conn", lambda g: db if g == gloss else None)
        p.start(); self.addCleanup(p.stop)

    def test_a_noun_s_gender_by_its_own_dictionary_first(self):
        # census en-es «el solicitud»: en.db's tables disagree; the Spanish dictionary's entry says feminine
        import glossphrase as G
        self._gloss_dict("es", [("solicitud", "noun", "feminine\nfeminine"), ("halcón", "noun", "masculine")])
        rows = [_PW(1, "the", "the", "DET", 2, "det"), _PW(2, "request", "request", "NOUN", 0, "root",
                                                          {"Number": "Sing"})]
        with mock.patch("glosslexicon.gender", return_value="m"):
            self.assertEqual(self._agree("es", rows, {"the": ("el",), "request": "solicitud"}), ["la", "solicitud"])
        self.assertEqual(G._noun_gender("es", "solicitud", "request", "")[1], "dictionary")
        # no entry: the translation's article, then the lexicon's tables, then the masculine
        self.assertEqual(G._noun_gender("es", "mesa", "table", "en la mesa")[:2], ("f", "translation"))
        with mock.patch("glosslexicon.gender", return_value="f"):
            self.assertEqual(G._noun_gender("es", "mesa", "table", "")[:2], ("f", "tables"))
        with mock.patch("glosslexicon.gender", return_value=None):
            self.assertEqual(G._noun_gender("es", "mesa", "table", "")[:2], (None, None))

    def test_with_its_switch_off_the_gender_and_the_number_are_as_before(self):
        # EN_G2_EVIDENCE (entext 53921ebc) is off until its rereads on the head are in: one count over every entry's
        # lines (Gang: 8 masculine lines against 1 feminine, so m whatever the translation says), the parse's noun's
        # number (Rolls Plur)
        import glossphrase as G
        self.assertFalse(G.EN_G2_EVIDENCE)
        self._gloss_dict("de", [("Gang", "noun", "masculine,strong\n" * 7 + "masculine,strong", "hallway, corridor"),
                                ("Gang", "noun", "feminine", "gang (group of criminals)")])
        self.assertEqual(G._noun_gender("de", "Gang", "gang", "und die Gang mit ihren Haken"), ("m", "dictionary", {}))
        rows = [_PW(1, "his", "he", "PRON", 2, "nmod:poss"), _PW(2, "Rolls", "roll", "NOUN", 0, "root", {"Number": "Plur"}),
                _PW(3, "-", "-", "PUNCT", 2, "punct"), _PW(4, "Royce", "Royce", "PROPN", 2, "appos", {"Number": "Sing"})]
        self._gloss_dict("fr", [("Rolls-Royce", "name", "feminine")])
        words = _words(rows, {"his": ("son",), "Rolls": "Rolls-Royce", "-": "", "Royce": ""})
        G.agree("fr", words, _Analysis(rows))
        self.assertEqual(words[0]["agreed"]["number"], "pl")

    def test_a_noun_of_several_entries_takes_the_gender_of_the_entry_the_evidence_picks(self):
        import glossphrase
        p = mock.patch.object(glossphrase, "EN_G2_EVIDENCE", True)   # its switch, off by default
        p.start(); self.addCleanup(p.stop)
        # fresh 60, de «und der Gang» (the translation: «die Gang»): de.db holds Gang m. (motion, hallway, 8 senses) and
        # Gang f. (gang, criminals); a line majority took the corridor.  The coordinator, 12-24: by evidence -- one
        # gender in the dictionary stands (a disagreeing article goes to the doubt record); several entries of
        # different genders: the translation's article says which entry is meant, then the entry whose meaning
        # holds the English word; the gender follows the entry chosen, with its meaning
        import glossphrase as G
        self._gloss_dict("de", [("Gang", "noun", "masculine,strong\n" * 7 + "masculine,strong",
                                 "motion, movement\ngait\ncourse (of events)\nhallway, corridor"),
                                ("Gang", "noun", "feminine", "gang (group of criminals)"),
                                ("Tisch", "noun", "masculine", "table")])
        got = G._noun_gender("de", "Gang", "gang", "und die Gang mit ihren Haken")
        self.assertEqual(got[:2], ("f", "translation"))
        self.assertIn("gang", got[2]["entry"])
        got = G._noun_gender("de", "Gang", "gang", "")                 # no article: the entry the meaning names
        self.assertEqual(got[:2], ("f", "meaning"))
        got = G._noun_gender("de", "Gang", "corridor", "")
        self.assertEqual(got[:2], ("m", "meaning"))
        rows = [_PW(1, "and", "and", "CCONJ", 3, "cc"), _PW(2, "the", "the", "DET", 3, "det"),
                _PW(3, "gang", "gang", "NOUN", 0, "root", {"Number": "Sing"})]
        self.assertEqual(self._agree("de", rows, {"and": ("und",), "the": ("der",), "gang": "Gang"},
                                     "und die Gang mit ihren Haken"), ["und", "die", "Gang"])
        # one gender: the dictionary stands, the translation's other article in the doubt record
        got = G._noun_gender("de", "Tisch", "table", "an die Tisch")
        self.assertEqual(got[:2], ("m", "dictionary"))
        self.assertEqual(got[2]["doubt"], {"translation": "f"})
        words = _words(rows, {"and": ("und",), "the": ("der",), "gang": "Tisch"})
        G.agree("de", words, _Analysis(rows), translation="und die Tisch")
        self.assertEqual(words[1]["marker"], "der")
        self.assertEqual(words[1]["agreed"]["doubt"], {"translation": "f"})

    def test_the_dictionary_s_gender_is_not_said_of_the_translation_s_longer_word(self):
        import glossphrase
        p = mock.patch.object(glossphrase, "EN_G2_EVIDENCE", True)   # its switch, off by default
        p.start(); self.addCleanup(p.stop)
        # fresh 60 on 035c2122, de «a foreigner» (his wife, ... a foreigner): the gloss word Ausländer is m. in de.db,
        # the translation says «eine Ausländerin», a word of its own with no entry; the dictionary speaks of
        # Ausländer, not of Ausländerin, so the translation's article stands (077c95f7 wrote «ein», and the
        # translation's line then dropped the article: «Ausländerin», worse by both readers)
        import glossphrase as G
        self._gloss_dict("de", [("Ausländer", "noun", "masculine,strong", "foreigner"),
                                ("Tisch", "noun", "masculine", "table")])
        got = G._noun_gender("de", "Ausländer", "foreigner", "ein hübsches Mädchen, eine Ausländerin, nicht wahr?")
        self.assertEqual(got[:2], ("f", "translation"))
        self.assertEqual(got[2]["doubt"], {"dictionary": "m", "word": "ausländerin"})
        # the same word with its plural's ending is still the dictionary's word: the dictionary stands
        got = G._noun_gender("de", "Tisch", "table", "an die Tische")
        self.assertEqual(got[:2], ("m", "dictionary"))
        rows = [_PW(1, "a", "a", "DET", 2, "det"), _PW(2, "foreigner", "foreigner", "NOUN", 0, "root",
                                                       {"Number": "Sing"})]
        words = _words(rows, {"a": ("ein",), "foreigner": "Ausländer"})
        G.agree("de", words, _Analysis(rows), translation="eine Ausländerin, nicht wahr?")
        self.assertEqual(words[0]["marker"], "eine")

    def test_a_possessive_s_number_is_its_noun_s_whole_name(self):
        import glossphrase
        p = mock.patch.object(glossphrase, "EN_G2_EVIDENCE", True)   # its switch, off by default
        p.start(); self.addCleanup(p.stop)
        # fresh 60 «On weekends his Rolls-Royce» -> fr «ses», de «seine», es «sus»: the parse cuts Rolls-Royce into
        # «Rolls» (Plur, the head) - «Royce»; the name is one word of the gloss, its number its last word's
        rows = [_PW(1, "On", "on", "ADP", 2, "case"), _PW(2, "weekends", "weekend", "NOUN", 7, "nmod", {"Number": "Plur"}),
                _PW(3, "his", "he", "PRON", 4, "nmod:poss"), _PW(4, "Rolls", "roll", "NOUN", 7, "nsubj", {"Number": "Plur"}),
                _PW(5, "-", "-", "PUNCT", 4, "punct"), _PW(6, "Royce", "Royce", "PROPN", 4, "appos", {"Number": "Sing"}),
                _PW(7, "became", "become", "VERB", 0, "root", {"Tense": "Past", "VerbForm": "Fin"})]
        import glossphrase as G
        self._gloss_dict("fr", [("Rolls-Royce", "name", "feminine")])
        for one_unit in (True, False):
            words = _words(rows, {"On": ("sur",), "weekends": "week-end", "his": ("son",), "Rolls": "Rolls-Royce",
                                  "-": "", "Royce": "", "became": "devenir"})
            if one_unit:                    # the gloss's one word for the name
                words[3]["_ud"] = [[4, 5, 6], []]
                words[3]["unit"]["words"] = ["Rolls-Royce"]
                del words[4:6]
            G.agree("fr", words, _Analysis(rows))
            self.assertEqual(words[2]["marker"], "sa", one_unit)
            self.assertEqual(words[2]["agreed"]["number"], "sg", one_unit)

    def test_a_name_s_article_by_the_dictionary_word_in_the_translation(self):
        # census en-fr «in the War» -> «dans le»: the name says nothing; war's word in the translation is «la guerre»
        import glossphrase as G
        self._gloss_dict("fr", [("guerre", "noun", "feminine")])
        rows = [_PW(1, "in", "in", "ADP", 3, "case"), _PW(2, "the", "the", "DET", 3, "det"),
                _PW(3, "War", "war", "PROPN", 0, "root", {"Number": "Sing"})]
        with mock.patch.object(G, "_dictionary_words", lambda g, lemma: ["guerre", "conflit"] if lemma == "war" else []):
            got = self._agree("fr", rows, {"in": ("dans",), "the": ("le",)}, "servi dans la guerre ?")
        self.assertEqual(got[:2], ["dans", "la"])

    def test_an_article_already_said_by_the_next_word_is_not_said_again(self):
        # eval-c en-es 45 at 2c8b «la el/la/lo más asombroso cosa»: most's own entry says the article
        rows = [_PW(1, "the", "the", "DET", 4, "det"), _PW(2, "most", "most", "ADV", 3, "advmod"),
                _PW(3, "amazing", "amazing", "ADJ", 4, "amod"), _PW(4, "thing", "thing", "NOUN", 0, "root",
                                                                  {"Number": "Sing"})]
        self._gloss_dict("es", [("cosa", "noun", "feminine")])
        self.assertEqual(self._agree("es", rows, {"the": ("el",), "most": "el/la/lo más", "amazing": "asombroso",
                                                  "thing": "cosa"})[0], "")
        self._gloss_dict("fr", [("chose", "noun", "feminine")])
        self.assertEqual(self._agree("fr", rows, {"the": ("le",), "most": "le plus", "amazing": "incroyable",
                                                  "thing": "chose"})[0], "")
        # a word that only begins like an article stays: «el» before «ella» is said
        rows2 = [_PW(1, "the", "the", "DET", 2, "det"), _PW(2, "lady", "lady", "NOUN", 0, "root", {"Number": "Sing"})]
        self._gloss_dict("es", [("señora", "noun", "feminine")])
        self.assertEqual(self._agree("es", rows2, {"the": ("el",), "lady": "señora"}), ["la", "señora"])

    def test_spanish_a_is_un_never_unos(self):     # census en-es «unos halcón»: the table's «uno» before a noun
        import glossphrase as G
        rows = [_PW(1, "a", "a", "DET", 2, "det"), _PW(2, "hawk", "hawk", "NOUN", 0, "root", {"Number": "Sing"})]
        self._gloss_dict("es", [("halcón", "noun", "masculine")])
        self.assertEqual(self._agree("es", rows, {"a": ("uno",), "hawk": "halcón"}), ["un", "halcón"])
        self.assertEqual(G.grammar("en", "es", "a", "a", "DET"), "un")

    def test_the_hall_was_crowded(self):        # en-fr 34: «le salle être»
        rows = [_PW(1, "The", "the", "DET", 2, "det"), _PW(2, "hall", "hall", "NOUN", 4, "nsubj", {"Number": "Sing"}),
                _PW(3, "was", "be", "AUX", 4, "cop", {"Tense": "Past", "Person": "3", "Number": "Sing",
                                                      "VerbForm": "Fin"}),
                _PW(4, "crowded", "crowded", "ADJ", 0, "root")]
        self.assertEqual(self._agree("fr", rows, {"The": ("",), "hall": "salle", "was": ("",), "crowded": "bondé"}),
                         ["la", "salle", "\u00e9tait", "bond\u00e9"])

    def test_an_auxiliary_of_another_verb_says_nothing(self):     # en-fr 15: «être tirer»
        rows = [_PW(1, "He", "he", "PRON", 3, "nsubj"), _PW(2, "was", "be", "AUX", 3, "aux",
                                                             {"Tense": "Past", "VerbForm": "Fin"}),
                _PW(3, "attaching", "attach", "VERB", 0, "root")]
        self.assertEqual(self._agree("fr", rows, {"He": ("il",), "was": ("",), "attaching": "attacher"}),
                         ["il", "", "attacher"])

    def test_there_was_and_we_had(self):         # en-fr 98 «y avoir», 146-like «avoir»
        import glossphrase
        p = mock.patch.object(glossphrase, "_forms_apply", lambda g: False)    # agree's own: no forms apply
        p.start(); self.addCleanup(p.stop)
        rows = [_PW(1, "there", "there", "PRON", 2, "expl"), _PW(2, "was", "be", "VERB", 0, "root",
                                                                  {"Tense": "Past", "Number": "Sing",
                                                                   "Person": "3", "VerbForm": "Fin"})]
        self.assertEqual(self._agree("fr", rows, {"there": ("",), "was": ("",)}), ["", "il y avait"])
        self.assertEqual(self._agree("de", rows, {"there": ("",), "was": ("",)}), ["", "es gab"])
        rows = [_PW(1, "We", "we", "PRON", 2, "nsubj", {"Person": "1", "Number": "Plur"}),
                _PW(2, "had", "have", "VERB", 0, "root", {"Tense": "Past", "VerbForm": "Fin"}),
                _PW(3, "dinner", "dinner", "NOUN", 2, "obj")]
        self.assertEqual(self._agree("fr", rows, {"We": ("nous",), "had": ("avoir",), "dinner": "d\u00eener"}),
                         ["nous", "avions", "d\u00eener"])

    def test_the_existential_is_the_forms_lane_s_where_its_apply_runs(self):
        # the coordinator, 12-24: forms' glossforms.apply writes there is / was (vardı, yoktu, il y a, es gibt) after
        # agree, and only where no marker is set; agree stands down for a gloss language apply serves
        import sys, types
        rows = [_PW(1, "there", "there", "PRON", 2, "expl"), _PW(2, "was", "be", "VERB", 0, "root",
                                                                  {"Tense": "Past", "Number": "Sing",
                                                                   "Person": "3", "VerbForm": "Fin"})]
        fake = types.ModuleType("glossforms")
        fake.FORMS, fake.APPLY = True, {"tr", "fr"}
        with mock.patch.dict(sys.modules, {"glossforms": fake}):
            words = _words(rows, {"there": ("",), "was": ("",)})
            import glossphrase as G
            G.agree("fr", words, _Analysis(rows))
            self.assertEqual([w.get("agreed") for w in words], [None, None])      # nothing agreed: forms' to say
            self.assertEqual(self._agree("de", rows, {"there": ("",), "was": ("",)}), ["", "es gab"])   # not served
            fake.FORMS = False
            self.assertEqual(self._agree("fr", rows, {"there": ("",), "was": ("",)}), ["", "il y avait"])

    def test_a_language_with_articles_always_says_one(self):     # eval-c en-fr at 3f54: tier W 13, 30, 89, 111, 120, 141
        import glossphrase as G
        for g in ("fr", "es", "ca", "de"):          # the table itself never says nothing for the / a / an
            for w in ("the", "a", "an"):
                self.assertTrue(G.grammar("en", g, w, w, "DET"), (g, w))
        for g in ("fa", "tr", "hi", "ja", "zh", "ar"):
            self.assertEqual(G.grammar("en", g, "the", "the", "DET"), "", g)
        man = [_PW(1, "with", "with", "ADP", 3, "case"), _PW(2, "a", "a", "DET", 3, "det"),
               _PW(3, "man", "man", "NOUN", 0, "root", {"Number": "Sing"})]
        # 30 «avec homme»: homme's gender from the translation's article beside it
        self.assertEqual(self._agree("fr", man, {"with": ("avec",), "a": ("",), "man": "homme"}, "avec un homme"),
                         ["avec", "un", "homme"])
        fish = [_PW(1, "the", "the", "DET", 2, "det"), _PW(2, "fish", "fish", "NOUN", 0, "root", {"Number": "Sing"})]
        self.assertEqual(self._agree("fr", fish, {"the": ("",), "fish": "poisson"}, "et le poisson"), ["le", "poisson"])
        victim = [_PW(1, "the", "the", "DET", 2, "det"), _PW(2, "victim", "victim", "NOUN", 0, "root",
                                                          {"Number": "Sing"})]
        self.assertEqual(self._agree("fr", victim, {"the": ("",), "victim": "victime"}, "la victime exposée"),
                         ["la", "victime"])
        self.assertEqual(self._agree("es", victim, {"the": ("",), "victim": "víctima"}, "la víctima expuesta"),
                         ["la", "víctima"])
        self.assertEqual(self._agree("de", fish, {"the": ("",), "fish": "Fisch"}, "und der Fisch"), ["der", "Fisch"])
        # no witness and no gender: the masculine, never nothing
        self.assertEqual(self._agree("fr", fish, {"the": ("",), "fish": "poisson"}), ["le", "poisson"])
        self.assertEqual(self._agree("fr", man, {"with": ("avec",), "a": ("",), "man": "homme"}),
                         ["avec", "un", "homme"])
        # a noun between: the article still said (the orchestra leader)
        lead = [_PW(1, "the", "the", "DET", 3, "det"), _PW(2, "orchestra", "orchestra", "NOUN", 3, "compound"),
                _PW(3, "leader", "leader", "NOUN", 0, "root", {"Number": "Sing"})]
        self.assertEqual(self._agree("fr", lead, {"the": ("",), "orchestra": "orchestre", "leader": "chef"},
                                     "le chef d'orchestre")[0], "l'")         # l'orchestre
        # the article's noun outside the chunk: the next noun said agrees, elided and joined (census en-fr «of the
        # orchestra [leader]» -> «de le orchestre»); none said: the masculine, joined (to the other: au)
        out = [_PW(1, "of", "of", "ADP", 4, "case"), _PW(2, "the", "the", "DET", 4, "det"),
               _PW(3, "orchestra", "orchestra", "NOUN", 4, "compound"), _PW(4, "leader", "leader", "NOUN", 0, "root")]
        words = _words(out[:3], {"of": ("de",), "the": ("",), "orchestra": "orchestre"})
        G.agree("fr", words, _Analysis(out))
        self.assertEqual([w["marker"] if w.get("marker") is not None else w["equivalent"] for w in words],
                         ["de", "l'", "orchestre"])
        other = [_PW(1, "to", "to", "ADP", 3, "case"), _PW(2, "the", "the", "DET", 3, "det"),
                 _PW(3, "other", "other", "ADJ", 0, "root")]
        self.assertEqual(self._agree("fr", other, {"to": ("à",), "the": ("",), "other": "autre"}), ["à", "l'", "autre"])
        self.assertEqual(self._agree("fr", other, {"to": ("à",), "the": ("",), "other": "deuxième"}),
                         ["au", "", "deuxième"])
        # a plural indefinite in German stays unsaid: Fische
        fishes = [_PW(1, "the", "the", "DET", 2, "det"), _PW(2, "fish", "fish", "NOUN", 0, "root", {"Number": "Plur"})]
        self.assertEqual(self._agree("fr", fishes, {"the": ("",), "fish": "poissons"}), ["les", "poissons"])

    def test_spanish_del_al_no_and_such(self):      # diag-d S-article-agree: es 12, 104 «de el», 16 «ninguno», fr 41
        rows = [_PW(1, "of", "of", "ADP", 3, "case"), _PW(2, "the", "the", "DET", 3, "det"),
                _PW(3, "world", "world", "NOUN", 0, "root", {"Number": "Sing"})]
        self.assertEqual(self._agree("es", rows, {"of": ("de",), "the": ("",), "world": "mundo"}), ["del", "", "mundo"])
        rows[0] = _PW(1, "to", "to", "ADP", 3, "case")
        self.assertEqual(self._agree("es", rows, {"to": ("a",), "the": ("",), "world": "mundo"}), ["al", "", "mundo"])
        rows = [_PW(1, "of", "of", "ADP", 3, "case"), _PW(2, "the", "the", "DET", 3, "det"),
                _PW(3, "wallops", "wallop", "NOUN", 0, "root", {"Number": "Sing"})]
        self.assertEqual(self._agree("es", rows, {"of": ("de",), "the": ("",), "wallops": "zurra"}),
                         ["de", "la", "zurra"])
        rows = [_PW(1, "no", "no", "DET", 2, "det"), _PW(2, "singing", "singing", "NOUN", 0, "root",
                                                          {"Number": "Sing"})]
        self.assertEqual(self._agree("es", rows, {"no": ("ninguno",), "singing": "canto"}), ["ningún", "canto"])
        rows = [_PW(1, "such", "such", "DET", 2, "det"), _PW(2, "malevolence", "malevolence", "NOUN", 0, "root",
                                                              {"Number": "Sing"})]
        self.assertEqual(self._agree("fr", rows, {"such": ("tel",), "malevolence": "malveillance"}),
                         ["telle", "malveillance"])

    def test_there_is_in_every_language_and_its_negation(self):   # diag-d S-there-is
        # agree's own existential, for a head where the forms lane's apply does not run (where it runs, the next test)
        import glossphrase
        p = mock.patch.object(glossphrase, "_forms_apply", lambda g: False)
        p.start(); self.addCleanup(p.stop)
        was = {"Tense": "Past", "Number": "Sing", "Person": "3", "VerbForm": "Fin"}
        rows = [_PW(1, "there", "there", "PRON", 2, "expl"), _PW(2, "was", "be", "VERB", 0, "root", was)]
        said = {"there": ("",), "was": ("",)}
        for gloss, form in (("tr", "vardı"), ("fa", "بود"), ("ja", "あった"), ("zh", "有"), ("es", "había")):
            self.assertEqual(self._agree(gloss, rows, said), ["", form], gloss)
        rows = [_PW(1, "There", "there", "PRON", 2, "expl"), _PW(2, "was", "be", "VERB", 0, "root", was),
                _PW(3, "n't", "not", "PART", 2, "advmod", {"Polarity": "Neg"})]
        said = {"There": ("",), "was": ("",), "n't": ("değil",)}
        self.assertEqual(self._agree("tr", rows, said), ["", "yoktu", ""])        # en-tr 133 «değil sık şüphe»
        self.assertEqual(self._agree("fa", rows, dict(said, **{"n't": ("نه",)})), ["", "نبود", ""])
        self.assertEqual(self._agree("fr", rows, dict(said, **{"n't": ("ne pas",)})), ["", "il y avait", "ne pas"])
        # the vote's word for the expletive says nothing once be says there is (en-fr 98 «et y il y avait»)
        rows = [_PW(1, "there", "there", "PRON", 2, "expl"), _PW(2, "was", "be", "VERB", 0, "root", was)]
        for gloss, form in (("fr", "il y avait"), ("es", "había"), ("tr", "vardı")):
            self.assertEqual(self._agree(gloss, rows, {"there": "y", "was": ("",)}), ["", form], gloss)

    def test_a_reflexive_object(self):                              # diag-d S-reflexive: en-fa 83, en-es 83, 113
        rows = [_PW(1, "He", "he", "PRON", 2, "nsubj"), _PW(2, "kill", "kill", "VERB", 0, "root"),
                _PW(3, "himself", "himself", "PRON", 2, "obj", {"Reflex": "Yes"})]
        said = {"He": ("",), "kill": "x", "himself": ("",)}
        for gloss, form in (("fa", "خودش را"), ("tr", "kendini"), ("es", "se"), ("fr", "se"), ("de", "sich"),
                            ("ca", "es")):
            self.assertEqual(self._agree(gloss, rows, said)[2], form, gloss)
        rows = [_PW(1, "I", "I", "PRON", 2, "nsubj"), _PW(2, "hold", "hold", "VERB", 0, "root"),
                _PW(3, "myself", "myself", "PRON", 2, "obj", {"Reflex": "Yes"})]
        said = {"I": ("",), "hold": "x", "myself": ("",)}
        self.assertEqual(self._agree("es", rows, said)[2], "me")
        self.assertEqual(self._agree("tr", rows, said)[2], "kendimi")
        rows = [_PW(1, "He", "he", "PRON", 0, "root"), _PW(2, "himself", "himself", "PRON", 1, "appos")]
        self.assertEqual(self._agree("es", rows, {"He": ("él",), "himself": ("él mismo",)}), ["él", "él mismo"])

    def test_a_pro_verb_do_says_nothing(self):                      # diag-d S-pro-verb: «he did,» -> «او کردن»
        import glossphrase as G
        rows = [_PW(1, "he", "he", "PRON", 2, "nsubj"), _PW(2, "did", "do", "VERB", 0, "root",
                                                            {"Tense": "Past", "VerbForm": "Fin"})]
        # off (the coordinator, 12-24: «il» / «él» / «er» worse by every reader): the line keeps its verb
        self.assertFalse(G.EN_PRO_VERB)
        self.assertEqual(self._agree("fr", rows, {"he": ("il",), "did": ("faire",)})[1], "faire")
        G.EN_PRO_VERB = True
        self.addCleanup(setattr, G, "EN_PRO_VERB", False)
        for gloss in ("fa", "tr", "de", "fr", "es", "ca", "ar", "hi", "ja", "zh"):
            self.assertEqual(self._agree(gloss, rows, {"he": ("x",), "did": ("y",)})[1], "", gloss)
        rows = [_PW(1, "he", "he", "PRON", 2, "nsubj"), _PW(2, "did", "do", "VERB", 0, "root"),
                _PW(3, "it", "it", "PRON", 2, "obj")]
        self.assertEqual(self._agree("fr", rows, {"he": ("il",), "did": ("faire",), "it": ("le",)})[1], "faire")

    def test_no_plain_person_no_form(self):        # en-fr 132 «'What are you boys doing»: the parse's are, no subject
        rows = [_PW(1, "What", "what", "PRON", 0, "root"),
                _PW(2, "are", "be", "AUX", 1, "cop", {"Tense": "Pres", "VerbForm": "Fin"})]
        self.assertEqual(self._agree("fr", rows, {"What": ("ce que",), "are": ("",)}), ["ce que", ""])

    def test_have_to_is_no_have_of_its_own(self):   # en-de 143 «had to go back»
        rows = [_PW(1, "boy", "boy", "NOUN", 2, "nsubj", {"Number": "Sing"}),
                _PW(2, "had", "have", "VERB", 0, "root", {"Tense": "Past", "VerbForm": "Fin"}),
                _PW(3, "to", "to", "PART", 4, "mark"), _PW(4, "go", "go", "VERB", 2, "xcomp", {"VerbForm": "Inf"})]
        self.assertEqual(self._agree("de", rows, {"boy": "Junge", "had": ("",), "to": ("",), "go": "gehen"}),
                         ["Junge", "", "", "gehen"])

    def test_an_article_before_another_noun_agrees_with_the_next_noun(self):   # en-de 6 «of the orchestra [leader]»
        rows = [_PW(1, "of", "of", "ADP", 4, "case"), _PW(2, "the", "the", "DET", 4, "det"),
                _PW(3, "orchestra", "orchestra", "NOUN", 4, "compound", {"Number": "Sing"}),
                _PW(4, "leader", "leader", "NOUN", 0, "root", {"Number": "Sing"})]
        self.assertEqual(self._agree("de", rows, {"of": ("von",), "the": ("",), "orchestra": "Orchester",
                                                  "leader": "Leiter"}), ["von", "dem", "Orchester", "Leiter"])

    def test_german_case_and_the_preposition_that_holds_the_article(self):   # en-de 6, 71
        rows = [_PW(1, "of", "of", "ADP", 3, "case"), _PW(2, "the", "the", "DET", 3, "det"),
                _PW(3, "orchestra", "orchestra", "NOUN", 0, "root", {"Number": "Sing"})]
        self.assertEqual(self._agree("de", rows, {"of": ("von",), "the": ("",), "orchestra": "Orchester"}),
                         ["von", "dem", "Orchester"])
        rows = [_PW(1, "in", "in", "ADP", 4, "case"), _PW(2, "the", "the", "DET", 4, "det"),
                _PW(3, "next", "next", "ADJ", 4, "amod"), _PW(4, "room", "room", "NOUN", 0, "root",
                                                             {"Number": "Sing"})]
        self.assertEqual(self._agree("de", rows, {"in": ("im",), "the": ("",), "next": "n\u00e4chst",
                                                  "room": "Raum"}), ["im", "", "n\u00e4chst", "Raum"])

    def test_french_de_le_is_du_and_the_plural_needs_no_gender(self):        # en-fr 139: «depuis le un grand coup»
        rows = [_PW(1, "of", "of", "ADP", 3, "case"), _PW(2, "the", "the", "DET", 3, "det"),
                _PW(3, "law", "law", "NOUN", 0, "root", {"Number": "Sing"})]
        self.assertEqual(self._agree("fr", rows, {"of": ("de",), "the": ("",), "law": "loi"}), ["de", "la", "loi"])
        rows[2] = _PW(3, "wallops", "wallop", "NOUN", 0, "root", {"Number": "Plur"})
        self.assertEqual(self._agree("fr", rows, {"of": ("de",), "the": ("",), "wallops": "coup"}),
                         ["des", "", "coup"])
        rows[2] = _PW(3, "things", "thing", "NOUN", 0, "root", {"Number": "Sing"})
        self.assertEqual(self._agree("fr", rows, {"of": ("de",), "the": ("",), "things": "chose"}, "de la chose"),
                         ["de", "la", "chose"])                     # chose: no tagged row, the translation's la
        self.assertEqual(self._agree("fr", rows, {"of": ("de",), "the": ("",), "things": "chose"}),
                         ["du", "", "chose"])                       # no witness: the masculine, never nothing


class TranslationUses(unittest.TestCase):
    """en-fa group B (TODOs/a0.8.7-eval/en-fa/REPORT.md): the translation holds the right word, written otherwise than
    the equivalent: «طول کشيد» (Arabic yeh, a past stem) for طول کشیدن (57), «يکي» for یکی (96), «ضربه ها» (a plural
    written apart) for ضربه (139), «جلب کرد» for جلب کردن (10), «همدردی می کردند» for همدردی کردن (35).  Matched by
    lemma; here the built-in rules, as where no Persian dictionary is installed."""

    def setUp(self):
        import lookup
        p = mock.patch.object(lookup, "available", lambda code, *a, **k: False)
        p.start()
        self.addCleanup(p.stop)

    def test_better_never_replaces_a_grammar_word(self):   # en-fr had -> avoir, to -> à la (read worse twice)
        import glossuses
        t = "nous avions dîné à la maison"
        self.assertIsNone(glossuses.better("fr", "have", "AUX", "", ["avoir", "dîner"], t))
        self.assertIsNone(glossuses.better("fr", "to", "PART", "", ["à la"], t))

    def test_better_takes_only_an_equivalent_of_the_parse_s_part_of_speech(self):
        # en-de 1 «she exclaimed in surprise»: the noun's Überraschung kept, never the verb's überraschen
        import glossuses
        t = "rief sie überrascht aus, sie wollte ihn überraschen"
        eqs = [("Überraschung", "noun"), ("überraschen", "verb")]
        self.assertIsNone(glossuses.better("de", "surprise", "NOUN", "Überraschung", eqs, t))
        self.assertEqual(glossuses.better("de", "surprise", "VERB", "Überraschung", eqs, t)["equivalent"],
                         "überraschen")
        # a sense with no part of speech stays a candidate; plain strings as before
        self.assertEqual(glossuses.better("de", "surprise", "NOUN", "Staunen", [("überrascht", "")], t)["equivalent"],
                         "überrascht")
        self.assertEqual(glossuses.better("de", "surprise", "NOUN", "Staunen", ["überrascht"], t)["equivalent"],
                         "überrascht")

    def uses(self, gloss, eqs, translation):
        import glossuses
        return [e for e, _span in glossuses.uses(gloss, eqs, translation)]

    def test_a_past_stem_in_arabic_letters(self):            # 57 «It took half»
        t = "نصف وقتش طول کشيد"
        self.assertEqual(self.uses("fa", ["گرفتن", "طول کشیدن"], t),
                         ["طول کشیدن"])

    def test_arabic_yeh_and_kaf(self):                         # 96 «One of my homes»
        t = "يکي از خونه هاي من"
        self.assertEqual(self.uses("fa", ["هر", "یکی"], t), ["یکی"])

    def test_a_plural_written_apart(self):                      # 139 «of the wallops»
        t = "بیشتر ضربه ها روی من"
        self.assertEqual(self.uses("fa", ["آبجو", "ضربه"], t),
                         ["ضربه"])

    def test_a_light_verb_conjugated(self):                     # 10 «which attracted», 35 «were sympathizing»
        t = "توجه زیادی را به خود جلب کرد"
        self.assertEqual(self.uses("fa", ["تعمیر کردن",
                                          "جلب کردن"], t),
                         ["جلب کردن"])
        t = "با یکدیگر همدردی می کردند"
        self.assertEqual(self.uses("fa", ["داشتن", "همدردی کردن"], t),
                         ["همدردی کردن"])

    def test_the_span_is_the_translation_s(self):
        import glossuses
        t = "نصف وقتش طول کشيد"
        (e, (a, b)), = glossuses.uses("fa", ["طول کشیدن"], t)
        self.assertEqual(t[a:b], "طول کشيد")

    def test_other_languages_by_their_words(self):
        import glossuses
        got = glossuses.uses("de", ["Haken", "Last"], "Der Fisch war vom Haken gerutscht.")
        self.assertEqual([e for e, _ in got], ["Haken"])
        self.assertEqual(glossuses.uses("fa", [], "پر"), [])


class LearnerDictionaryBackwards(unittest.TestCase):
    """The learner language's own dictionary read backwards (en-fa group B: in 12 of 16 wrong senses the
    translation's word was no meaning of the head at all): its heads whose English gloss IS the lemma, a whole gloss
    or a whole item, the part of speech agreeing -- GUARDED: offered only where the translation uses it, never first
    by itself."""

    ROWS = [  # headword, pos, sense lines, tags
        ("جلب کردن", "verb", "to attract\nto draw (attention)", ""),
        ("جلب", "noun", "attraction", ""),
        ("گیج", "adj", "dizzy\nconfused, bewildered", ""),
        ("تکان", "noun", "jerk, jolt\nshake", ""),
        ("تکان دادن", "verb", "to shake; to jerk", ""),
        ("پر کردن", "verb", "to fill\nto fill up", ""),
        ("جاذبه", "noun", "the force that tends to attract bodies", ""),   # a word inside a definition: never
    ]

    def setUp(self):
        import sqlite3
        import lookup
        import glossback
        db = sqlite3.connect(":memory:", check_same_thread=False)
        db.execute("CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT, sense TEXT, sense_tags TEXT)")
        db.executemany("INSERT INTO entry (headword, pos, sense, sense_tags) VALUES (?, ?, ?, ?)", self.ROWS)
        for p in (mock.patch.object(glossback, "_conn", lambda gloss: db if gloss == "fa" else None),
                  mock.patch.object(lookup, "available", lambda code, *a, **k: False)):
            p.start()
            self.addCleanup(p.stop)
        glossback.index.cache_clear()
        self.addCleanup(glossback.index.cache_clear)

    def better(self, lemma, upos, chosen, eqs, translation, gloss="fa"):
        import glossuses
        got = glossuses.better(gloss, lemma, upos, chosen, eqs, translation)
        return got and got["equivalent"]

    def test_attract(self):                                      # 10: تعمیر کردن (via "to fix")
        t = "توجه زیادی را به خود جلب کرد"
        self.assertEqual(self.better("attract", "VERB", "تعمیر کردن", ["تعمیر کردن", "درست کردن"], t), "جلب کردن")

    def test_confused(self):                                     # 24: مشنگ, en.db's only row
        t = "صداهای گیج کننده و جذاب"
        self.assertEqual(self.better("confused", "ADJ", "مشنگ", ["مشنگ"], t), "گیج")

    def test_jerk(self):                                         # 119: جلق زدن
        t = "طناب داره تکون ميخوره"
        self.assertEqual(self.better("jerk", "NOUN", "جلق زدن", ["جلق", "جلق زدن", "زدن"], t), "تکان")

    def test_fill(self):                                         # 28: وارد کردن (via "to enter")
        t = "او آن را با تنفس پر کرد"
        self.assertEqual(self.better("fill", "VERB", "وارد کردن", ["وارد کردن", "قانع کردن"], t), "پر کردن")

    def test_guarded_never_without_the_translation(self):
        self.assertIsNone(self.better("attract", "VERB", "تعمیر کردن", ["تعمیر کردن"], "او را دید"))
        self.assertIsNone(self.better("attract", "VERB", "تعمیر کردن", ["تعمیر کردن"], ""))

    def test_the_chosen_kept_where_the_translation_uses_it(self):
        self.assertIsNone(self.better("fill", "VERB", "پر کردن", ["پر کردن"], "او آن را پر کرد"))

    def test_a_whole_gloss_never_a_word_inside_a_definition(self):
        import glossback
        self.assertNotIn("جاذبه", [c["head"] for c in glossback.candidates("fa", "attract", "VERB")])
        self.assertNotIn("جاذبه", [c["head"] for c in glossback.candidates("fa", "attract", "NOUN")])

    def test_the_part_of_speech_agrees(self):
        import glossback
        self.assertEqual([c["head"] for c in glossback.candidates("fa", "attract", "VERB")], ["جلب کردن"])
        # a set of learner languages, as the readers found it: de out
        self.assertEqual(glossback.BACKWARDS, frozenset(("fa", "tr", "es")))
        for g in ("de", "fr"):
            self.assertEqual(glossback.candidates(g, "attract", "VERB"), [], g)
        self.assertEqual([c["head"] for c in glossback.candidates("fa", "jerk", "NOUN")], ["تکان"])
        self.assertEqual([c["head"] for c in glossback.candidates("fa", "jerk", "VERB")], ["تکان دادن"])

    def test_a_language_without_one_says_nothing(self):
        self.assertIsNone(self.better("attract", "VERB", "çözmek", ["çözmek"], "dikkat çekti", gloss="tr"))

    def test_a_dictionary_got_again_is_read_again(self):
        # tests-py (12-25, test_caches_see_a_changed_file.glossback_index): the index was kept by the gloss language
        # alone, so a dictionary got again from Settings while the server ran was never read; it is kept by the
        # file's stamp now, as lookup._conn keeps its connection
        import glossback, lookup
        d = tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))
        self.addCleanup(__import__("shutil").rmtree, d, True)
        path = os.path.join(d, "it.db")

        def install(rows, n):
            tmp = os.path.join(d, "new%d.db" % n)
            db = sqlite3.connect(tmp)
            db.execute("CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT, sense TEXT, "
                       "sense_tags TEXT)")
            db.executemany("INSERT INTO entry (headword, pos, sense, sense_tags) VALUES (?, ?, ?, '')", rows)
            db.commit(); db.close()
            os.replace(tmp, path)
            st = os.stat(path)
            os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + n * 10 ** 9))    # a later install, a later stamp

        for p_ in (mock.patch.object(glossback, "_conn", lambda gloss: sqlite3.connect(path) if gloss == "it" else None),
                   mock.patch.object(lookup, "path_for", lambda code: path)):
            p_.start(); self.addCleanup(p_.stop)
        glossback.index.cache_clear(); self.addCleanup(glossback.index.cache_clear)
        install([("casa", "noun", "house")], 1)
        self.assertEqual(sorted(glossback.index("it")), ["house"])
        install([("casa", "noun", "house"), ("cane", "noun", "dog")], 2)
        self.assertEqual(sorted(glossback.index("it")), ["dog", "house"])

    def test_the_chosen_is_not_kept_by_a_short_form(self):     # 57: the dictionary reads «رو» as رفتن's stem
        import lookup
        t = "نصف وقتش طول کشيد تا اشتباهاتشون رو اصلاح کنه"
        i = t.index("\u0631\u0648 ")

        def look_up(code, text, *a, **k):
            return {"words": [{"word": "\u0631\u0648", "hits": [{"headword": "\u0631\u0641\u062a\u0646"}]}]}
        with mock.patch.object(lookup, "available", lambda code, *a, **k: True), \
                mock.patch.object(lookup, "look_up", look_up):
            self.assertEqual(t[i:i + 2], "\u0631\u0648")
            self.assertEqual(self.better("take", "VERB", "رفتن", ["گرفتن", "طول کشیدن", "رفتن"], t), "طول کشیدن")

    def test_never_another_word_s_stretch(self):            # en-fa 15 «drawn … tight»: tight -> کشیده, drawn's
        t = "پوست مشکی او به صورتش کشیده شده بود"
        import glossuses
        got = glossuses.better("fa", "tight", "ADJ", "تنگ", ["تنگ", "کشیده"], t, others=["کشیده"])
        self.assertIsNone(got)

    def test_an_equivalent_is_not_peeled(self):              # en-fa 24 «some time»: یکی found as «از یک اتاق»
        t = "برای برخی از زمان صداهای گیج کننده از یک اتاق طولانی"
        self.assertIsNone(self.better("some", "DET", "تقریبا", ["تقریبا", "یکی"], t))

    def test_a_light_verb_never_replaces(self):
        # en-fa 89 «they returned … exposed»: go -> شدن because «افشا شد» stands elsewhere in the translation
        t = "آنها بازگشتند؛ قربانی که در بلندی ها افشا شد"
        self.assertIsNone(self.better("go", "VERB", "رفتن", ["رفتن", "شدن"], t))
        self.assertIsNone(self.better("go", "VERB", "aller", ["aller", "être"], "ils sont revenus", gloss="fr"))

    def test_a_whole_compound_beats_a_short_form(self):         # 57: رفتن through «رو» (the colloquial را)
        t = "نصف وقتش طول کشيد تا اشتباهاتشون رو اصلاح کنه"
        self.assertEqual(self.better("take", "VERB", "رفتن", ["گرفتن", "طول کشیدن", "رفتن"], t), "طول کشیدن")


if __name__ == "__main__":
    unittest.main()
