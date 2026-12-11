# SPDX-License-Identifier: GPL-3.0-or-later
"""The translations of a word, from the sentences people translated
(lib/wordsense.py).

    python3 -m unittest tests.test_wordsense

Pure: a GlossIndex is fed sentences made here, and no file is read.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import wordsense as ws     # noqa: E402

BACKGROUND_EN = (["The weather is nice today.", "My brother works in a big city.",
                  "We eat pasta at lunch.", "The train leaves at eight.",
                  "She reads a book every evening.", "They bought a new car.",
                  "I like music very much.", "He is very tired tonight."] * 5)

BANK_MONEY = ["I need to go to the bank today.", "The bank is closed on Sunday.",
              "She works at a bank in town.", "He robbed a bank last year."]
BANK_RIVER = ["We sat on the bank of the river.", "The river overflowed its banks.",
              "Fish swim near the bank."]


def index(lang, texts):
    gx = ws.GlossIndex(lang)
    for t in texts:
        gx.add(t)
    return gx


class Folding(unittest.TestCase):
    def test_english_forms_of_one_translation_are_one(self):
        gx = ws.GlossIndex("en")
        self.assertEqual(gx.fold("dogs"), gx.fold("dog"))
        self.assertEqual(gx.fold("went"), "go")
        self.assertEqual(gx.fold("Was"), "be")
        self.assertEqual(gx.fold("isn't"), "be")
        self.assertEqual([s for s, _k in gx.tokens("Tom's dog, isn't it?")], ["Tom's", "dog", "isn't", "it"])

    def test_another_gloss_language_folds_without_a_stemmer(self):
        gx = ws.GlossIndex("fr")
        self.assertEqual(gx.fold("Chien,"), "chien")
        self.assertEqual(gx.fold("chiens"), "chiens")      # merged later, by _prefix_merge


class UnspacedMemo(unittest.TestCase):
    def test_an_unspaced_translation_is_cut_once_and_kept_small(self):
        # brief 7.3: en-ja keeps some 280,000 cut Japanese translations; as tuples of (surface, key)
        # pairs they were most of its 1,281 MB.  One string each, split again on a hit
        import corpus                                                     # noqa: E402
        from unittest.mock import patch
        gx = ws.GlossIndex("ja")
        cuts = []

        def words_of(code, text):
            cuts.append(text)
            return ["東京", "に", "Ｔｏｍ", "と", "行く"]
        with patch.object(corpus, "words_of", words_of):
            first = gx.tokens("東京にＴｏｍと行く。")
            again = gx.tokens("東京にＴｏｍと行く。")
        self.assertEqual(cuts, ["東京にＴｏｍと行く。"])                    # cut once
        self.assertEqual(again, first)
        self.assertEqual([s for s, _k in first], ["東京", "に", "Ｔｏｍ", "と", "行く"])
        self.assertNotEqual(dict(first)["Ｔｏｍ"], "Ｔｏｍ")                  # a key apart from its surface
        kept = gx._cut["東京にＴｏｍと行く。"]
        self.assertIsInstance(kept, str)
        self.assertLess(sys.getsizeof(kept), 200)

    def test_the_memo_keeps_at_most_token_memo_translations(self):
        # brief 7.3: the memo is bounded; past TOKEN_MEMO a translation is cut each time it is read, never kept
        import corpus                                                     # noqa: E402
        from unittest.mock import patch
        gx = ws.GlossIndex("ja")
        cuts = []

        def words_of(code, text):
            cuts.append(text)
            return [text[:1], text[1:]]
        texts = ["猫が寝る", "犬が走る", "鳥が鳴く", "魚が泳ぐ"]
        with patch.object(corpus, "words_of", words_of), patch.object(ws, "TOKEN_MEMO", 2):
            first = [gx.tokens(t) for t in texts]
            again = [gx.tokens(t) for t in texts]
        self.assertEqual(sorted(gx._cut), sorted(texts[:2]))              # two kept, no more
        self.assertEqual(cuts, texts + texts[2:])                         # the others cut again
        self.assertEqual(again, first)


class CorpusLed(unittest.TestCase):
    def test_two_translations_and_every_sentence_to_the_one_it_holds(self):
        # Italian `riva` and `banca` are both English bank; here the other way
        # round: a word of the learnt language translated two ways
        dsts = ["The dog sleeps on the sofa.", "Our dog barks at night.", "The dog is hungry.",
                "A hound followed the hunter.", "The hound ran away.", "That hound is old.",
                "It is raining."]
        gx = index("en", BACKGROUND_EN + dsts)
        trs = ws.find(dsts, gx)
        self.assertEqual([t.trans for t in trs], ["dog", "hound"])
        self.assertEqual([ws.assign(d, trs, gx) for d in dsts],
                         [("dog", "dog")] * 3 + [("hound", "hound")] * 3 + [("", "")])
        self.assertTrue(all(t.dict_sense == -1 for t in trs))

    def test_a_collocate_is_not_a_sense(self):
        dsts = ["The dog barked at the cat.", "Our dog barked all night.", "The dog barked loudly.",
                "A dog barked outside.", "The dog sleeps.", "My dog eats meat."]
        gx = index("en", BACKGROUND_EN + dsts)
        self.assertEqual([t.trans for t in ws.find(dsts, gx)], ["dog"])

    def test_a_name_is_never_a_translation(self):
        # Tatoeba's translators send Tom to Australia in every other sentence
        dsts = ["Tom lives in Australia.", "Tom is in Australia now.", "Mary loves Australia.",
                "Australia is far.", "We went home.", "She went out.", "I went to school."]
        gx = index("en", BACKGROUND_EN + dsts)
        got = [t.trans for t in ws.find(dsts, gx)]
        self.assertNotIn("australia", got)
        self.assertIn("go", got)

    def test_a_gloss_language_without_a_stemmer_merges_endings(self):
        dsts = ["Le chien dort.", "Les chiens aboient la nuit.", "Mon chien mange.", "Ton chien court vite."]
        gx = index("fr", ["Il fait beau aujourd'hui.", "Mon frère travaille en ville.",
                          "Nous mangeons des pâtes.", "Le train part à huit heures."] * 10 + dsts)
        trs = ws.find(dsts, gx)
        self.assertEqual([t.trans for t in trs], ["chien"])
        self.assertEqual(ws.assign("Les chiens aboient la nuit.", trs, gx), ("chien", "chiens"))

    def test_the_sample_counts_but_only_the_sentences_are_assigned(self):
        # the kept sentences are all alike; the wider sample shows the word
        dsts = ["Tom went to Paris.", "I went to Paris.", "We went to Paris."]
        sample = ["She goes to school.", "They go home.", "He went out.", "Go away!"]
        gx = index("en", BACKGROUND_EN + dsts + sample + ["Paris is big."] * 3)
        got = [t.trans for t in ws.find(dsts, gx, sample=sample)]
        self.assertEqual(got[0], "go")
        self.assertNotIn("pari", got)


    def test_a_function_word_names_a_sense_only_as_a_gloss_of_its_own(self):
        # lane G, on the owner's Italian: mi was taught as "not" (its sense "the third note" stems to
        # "not") and piacere as "be" ("to be pleasing to"); quello's "that, those" keeps "that"
        big = (BACKGROUND_EN + ["I do not know.", "It is not here.", "That is good.", "Do you see that?",
                                "You are not alone.", "Is that yours?"]) * 60
        mi = ["It is not what he told me.", "He did not tell me.", "Do not leave me alone.",
              "Tell me it is not true."]
        gx = index("en", big + mi)
        self.assertGreater(gx.n, ws.STOP_MIN_CORPUS)
        got = [t.trans for t in ws.find(mi, gx, senses=[(0, "the third note, mi"), (1, "E (musical note or key)")])]
        self.assertNotIn("not", got)
        piacere = ["I like it here.", "Did you like the film?", "We like to be here.", "It would be nice."]
        got = [t.trans for t in ws.find(piacere, gx, senses=[(0, "to be pleasing to"), (1, "to be fond of")])]
        self.assertNotIn("be", got)
        quello = ["That is my car.", "Is that true?", "I want that one.", "That is not mine."]
        got = [t.trans for t in ws.find(quello, gx, senses=[(0, "that, those")])]
        self.assertEqual(got[:1], ["that"])

    def test_the_hit_is_the_translations_own_word_and_not_a_contraction(self):
        # lane G: کردن's hint bolded "don't" in "I don't like what she has done."; که's bolded "me"
        gx = index("en", BACKGROUND_EN)
        self.assertEqual(ws.assign("I don't like what she has done.", [ws.Translation("do", -1, {"do"})], gx),
                         ("do", "done"))
        self.assertEqual(ws.assign("Tom told me that they were working.",
                                   [ws.Translation("that", -1, {"that", "me"})], gx), ("that", "that"))

class DictionaryLed(unittest.TestCase):
    def test_senses_named_by_the_dictionary_and_merged_on_one_translation(self):
        senses = [(0, "bank (financial institution)"), (1, "bank, shore (of a river)"),
                  (2, "bench")]
        gx = index("en", BACKGROUND_EN + BANK_MONEY + BANK_RIVER)
        trs = ws.find(BANK_MONEY + BANK_RIVER, gx, senses)
        # two senses, one translation: one unit (recalling them is one task)
        self.assertEqual([(t.trans, t.dict_sense) for t in trs], [("bank", 0)])
        self.assertEqual(ws.assign("The river overflowed its banks.", trs, gx), ("bank", "banks"))

    def test_synonyms_widen_a_sense_and_the_shown_spelling(self):
        senses = [(0, "car, automobile"), (1, "carriage (of a train)")]
        dsts = ["My automobile is red.", "The automobile broke down.", "He sold his car.",
                "The last carriage was empty.", "Our carriage was full.", "The carriage is new."]
        gx = index("en", BACKGROUND_EN + dsts)
        trs = ws.find(dsts, gx, senses, synonyms={"car": ["auto"], "carriag": ["coach"]})
        # a sense's translation is the word of it the translators use most
        self.assertEqual([(t.trans, t.dict_sense) for t in trs], [("automobil", 0), ("carriag", 1)])
        hits = [ws.assign(d, trs, gx) for d in dsts]
        self.assertEqual(hits[0], ("automobil", "automobile"))
        self.assertEqual(hits[2], ("automobil", "car"))
        ws.shown_forms(hits, trs, gx)
        self.assertEqual([t.shown for t in trs], ["automobile", "carriage"])
        coach = ws.assign("The coach was late.", trs, gx)
        self.assertEqual(coach, ("carriag", "coach"))

    def test_be_is_shown_as_be(self):
        senses = [(0, "to be"), (1, "to exist")]
        dsts = ["I am tired.", "She is here.", "They were late.", "It isn't true."]
        gx = index("en", BACKGROUND_EN + dsts)
        trs = ws.find(dsts, gx, senses)
        hits = [ws.assign(d, trs, gx) for d in dsts]
        ws.shown_forms(hits, trs, gx)
        self.assertEqual([(t.trans, t.shown) for t in trs], [("be", "be")])
        self.assertEqual(hits[3], ("be", "isn't"))

    def test_the_corpus_adds_a_sense_only_on_plain_evidence(self):
        senses = [(0, "shore, bank")]
        dsts = ["We walked along the shore.", "The shore was rocky.", "Let's go to the shore.",
                "The lake is calm.", "A boat on the lake.", "Near the shore of the lake.",
                "Swans on the lake.", "The lake froze.", "The lake is deep.", "The shore is far."]
        gx = index("en", BACKGROUND_EN + dsts)
        self.assertEqual([t.trans for t in ws.find(dsts[:5], gx, senses)], ["shore"])
        got = [t.trans for t in ws.find(dsts, gx, senses)]
        self.assertEqual(sorted(got), ["lake", "shore"])  # most of the sentences: a sense


class Trust(unittest.TestCase):
    """The checks that keep a wrong translation out (2026-12-03)."""

    def test_a_sense_of_two_words_is_one_translation(self):
        # sfiga is "bad luck": taught as `luck`, the meaning turned round
        dsts = ["This is really bad luck!", "What bad luck we had yesterday.", "Bad luck, Tom.",
                "It was just bad luck."]
        gx = index("en", BACKGROUND_EN + dsts + ["Good luck with the exam.", "I wish you luck."] * 3)
        trs = ws.find(dsts, gx, [(0, "(slang) bad luck")])
        self.assertEqual([(t.trans, t.dict_sense) for t in trs], [("bad luck", 0)])
        hits = [ws.assign(d, trs, gx) for d in dsts]
        self.assertEqual(hits[0], ("bad luck", "bad luck"))
        self.assertEqual(hits[2], ("bad luck", "Bad luck"))
        ws.shown_forms(hits, trs, gx)
        self.assertEqual(trs[0].shown, "bad luck")

    def test_a_phrase_the_sentences_do_not_write_leaves_the_word(self):
        # telecomando is "remote control", and the sentences mostly say "the remote"
        dsts = ["Where is the remote?", "Give me the remote.", "The remote is broken.",
                "The remote control is on the sofa."]
        gx = index("en", BACKGROUND_EN + dsts)
        trs = ws.find(dsts, gx, [(0, "remote control, clicker")])
        self.assertEqual([t.trans for t in trs], ["remot"])

    def test_a_translation_another_word_of_the_sentence_names_is_dropped(self):
        # novello got `beach` from spiaggia, which every one of its sentences held
        dsts = ["We spent our honeymoon at the beach.", "The beach was new to us.",
                "A new hotel on the beach.", "They went to the beach in May."]
        gx = index("en", BACKGROUND_EN + dsts)
        senses = [(0, "new, early")]
        self.assertIn("beach", [t.trans for t in ws.find(dsts, gx, senses)])
        explained = {d: frozenset(("beach",)) for d in dsts}
        self.assertNotIn("beach", [t.trans for t in ws.find(dsts, gx, senses, explained=explained)])
        # the word's own sense is never explained away
        explained = {d: frozenset(("beach", "new")) for d in dsts}
        self.assertIn("new", [t.trans for t in ws.find(dsts, gx, senses, explained=explained)])


class Persian(unittest.TestCase):
    def test_a_persian_gloss_with_zwnj(self):
        dsts = ["کتاب‌ها روی میز هستند.", "این کتاب خوب است.", "کتابها را خواندم.", "یک کتاب خریدم."]
        gx = index("fa", ["هوا امروز خوب است.", "برادرم در شهر کار می‌کند.", "ما ناهار ماکارونی می‌خوریم."] * 10 + dsts)
        trs = ws.find(dsts, gx)
        self.assertEqual(trs[0].trans, "کتاب")
        self.assertEqual(ws.assign(dsts[0], trs, gx), ("کتاب", "کتاب‌ها"))


class UnspacedCutOnce(unittest.TestCase):
    """An unspaced translation is cut once: a pack reads the same Japanese translations many times,
    and en-ja spent 1,012 of its 1,065 s cutting them again."""

    def test_the_same_translation_is_cut_once(self):
        from unittest import mock
        import corpus
        gx = ws.GlossIndex("ja")
        calls = []

        def cut(code, text):
            calls.append(text)
            return ["私", "は", "猫"]
        with mock.patch.object(corpus, "words_of", cut):
            a = gx.tokens("私は猫")
            b = gx.tokens("私は猫")
            a.append(("x", "x"))                 # a caller's list is its own
            c = gx.tokens("私は猫")
        self.assertEqual(calls, ["私は猫"])
        self.assertEqual(b, c)
        self.assertEqual([k for _s, k in c], [k for _s, k in b])


if __name__ == "__main__":
    unittest.main()
