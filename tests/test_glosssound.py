# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.7, the local glossing brief's workstream F: lib/glosssound.py, a chunk's sound from the Words line.

The line reads the WHOLE sentence and the chunks are cut out of it (an ezafe whose qualifier is in the next chunk is
still said); a gap is "…" and counted; `tr` takes the hyphens of docs/lang/fa.md; the IPA scheme; a word the source
ran together read again in pieces; one more source of sounds for a gap; Japanese through lib/fill_words.py's way.
The dictionary is made by lookup.create and INSERTs (as tests/test_words_line_ezafe.py); no real data, no network."""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import words_fixture as F                                      # noqa: E402,F401  (puts lib/ on the path)
import lookup                                                  # noqa: E402
import wordgen                                                 # noqa: E402
import glosssound as G                                         # noqa: E402

# (headword, translit, pos, sense, ipa, [(form, note, roman)])
FA = [
    ("من", "man", "pron", "I", "", []),
    ("حس", "hes", "noun", "feeling", "", []),
    ("کردن", "kardan", "verb", "to do", "", [("کردم", "past first-person singular", "kardam")]),
    ("چیز", "čiz", "noun", "thing", "", []),
    ("بین", "bayn", "noun", "separation", "[bejn]", []),
    ("بین", "bayn", "prep", "between", "[bejn]", []),
    ("ما", "mā", "pron", "we", "", []),
    ("بودن", "budan", "verb", "to be", "", [("هست", "present", "hast")]),
    ("دست", "dast", "noun", "hand", "", []),
    ("کتاب", "ketāb", "noun", "book", "", []),
    ("خوب", "xub", "adj", "good", "", []),
    ("رفتن", "raftan", "verb", "to go", "", [("رفتم", "past first-person singular", "raftam")]),
    ("شکم", "šekam", "noun", "belly", "", []),
    ("به", "be", "prep", "to", "", []),
]


def dictionary(path, entries):
    c = lookup.create(path)
    for i, (head, tr, pos, sense, ipa, forms) in enumerate(entries, 1):
        c.execute("INSERT INTO entry (id, headword, translit, pos, sense, ipa) VALUES (?,?,?,?,?,?)",
                  (i, head, tr, pos, sense, ipa))
        c.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (head, i, "", ""))
        for form, note, roman in forms:
            c.execute("INSERT INTO form (form, entry_id, note, roman) VALUES (?,?,?,?)", (form, i, note, roman))
    c.commit()
    c.close()


class Dict(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="glosssound-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for mod, name, value in ((lookup, "DICT_DIR", self.tmp),):
            p = mock.patch.object(mod, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(lookup._CONNS.__dict__.clear)
        lookup._CONNS.__dict__.clear()
        G._OWN.clear()
        dictionary(lookup.path_for("fa"), FA)
        ranks = {"من": 10, "به": 5, "کتاب": 300, "دست": 200}
        p = mock.patch.object(wordgen, "headword_rank", lambda code, w: ranks.get(w, 0))
        p.start()
        self.addCleanup(p.stop)

    def run_(self, sentence, chunks=None, **kw):
        return G.chunk_sounds("fa", sentence, chunks, analyzer=False, **kw)


class OnePath(Dict):
    def test_the_line_cut_at_the_chunks(self):
        s = "من حس کردم چیزی بین ما هست."
        said = wordgen.sentence_reading("fa", s)
        r = self.run_(s, ["من حس کردم", "چیزی بین ما هست."])
        # every word's sound is the line's; `tr` adds the hyphens of docs/lang/fa.md (the indefinite -i)
        self.assertEqual([w["sound"] for w in r["words"]],
                         [w["t"].rstrip(".") for w in said["translit_words"] if not w.get("p")])
        self.assertEqual([c["tr"] for c in r["chunks"]], ["man hes kardam", "čiz-i beyn-e mā hast."])

    def test_the_ezafe_across_a_seam(self):
        # the qualifier of بین is in the next chunk: the sentence is read whole, so the ezafe is still said
        r = self.run_("من حس کردم چیزی بین ما هست.", ["من حس کردم چیزی بین", "ما هست."])
        self.assertEqual(r["chunks"][0]["tr"], "man hes kardam čiz-i beyn-e")

    def test_a_gap_is_read_by_its_letters_as_a_guess(self):
        r = self.run_("من زرتپرت هست", ["من زرتپرت", "هست"])
        self.assertEqual(r["chunks"][0]["tr"], "man zertepret")   # turn 3: a short e between
        self.assertEqual((r["chunks"][0]["unread"], r["chunks"][0]["sure"]), (0, G.GUESS))

    def test_a_gap_is_counted_and_shown(self):
        # with no letters' reading (the rule off), a gap is "…" and counted
        self.addCleanup(setattr, G, "RULE_LETTERS_FOR_A_GAP", G.RULE_LETTERS_FOR_A_GAP)
        G.RULE_LETTERS_FOR_A_GAP = False
        r = self.run_("من زرتپرت هست", ["من زرتپرت", "هست"])
        self.assertEqual(r["chunks"][0]["tr"], "man " + G.GAP)
        self.assertEqual((r["chunks"][0]["unread"], r["chunks"][0]["sure"]), (1, G.NONE))
        self.assertEqual(r["chunks"][1]["unread"], 0)
        w = next(x for x in r["words"] if x["w"] == "زرتپرت")
        self.assertTrue(w["gap"])

    def test_a_long_sentence_is_read_to_its_end(self):
        # the look-up reads 24 words at once: a book's sentence of 30 is read in windows at its clause marks
        # (24 DIFFERENT words: the look-up counts a word once): 26 words no dictionary holds, then three it does
        letters = "بپتجچخدذرزژسشصضطظعغفقگلمنو"
        odd = ["ز" + a + "ک" for a in letters[:26]]
        s = " ".join(odd[:13]) + "، " + " ".join(odd[13:]) + "، من حس کردم."
        r = self.run_(s)
        self.assertEqual(len(r["words"]), 29)
        self.assertEqual([w["sound"] for w in r["words"][-3:]], ["man", "hes", "kardam"])
        self.assertTrue(r["chunks"][0]["tr"].endswith("man hes kardam."))

    def test_each_word_says_how_and_how_sure(self):
        r = self.run_("من حس کردم")
        for w in r["words"]:
            self.assertIn(w["sure"], (G.SURE, G.CHOSEN, G.LIKELY, G.GUESS))
            self.assertIn("source", w)
        self.assertEqual(r["levels"]["dictionary"], True)
        self.assertEqual(r["levels"]["analyzer"], False)

    def test_a_chunk_not_in_the_sentence_is_read_alone(self):
        r = self.run_("من حس کردم", ["من", "کتاب"])
        self.assertEqual(r["chunks"][1]["tr"], "ketāb")
        self.assertTrue(r["chunks"][1]["alone"])


class Panel(Dict):
    def test_a_word_as_its_sentence_reads_it(self):
        s = "من حس کردم چیزی بین ما هست."
        w = G.word_at("fa", s, s.index("بین") + 1, analyzer=False)
        self.assertEqual((w["w"], w["sound"]), ("بین", "beyn-e"))
        self.assertIsNone(G.word_at("fa", s, s.index(" "), analyzer=False))

    def test_quotation_marks_stay_out_of_tr(self):
        r = self.run_("«من حس کردم»")
        self.assertEqual(r["chunks"][0]["tr"], "man hes kardam")


class Contract(Dict):
    """docs/glossing.md's `glosssound.line`: the sentence's tr, its pieces by span, the chunks' tr asked by span."""

    def test_line(self):
        s = "من حس کردم چیزی بین ما هست."
        got = G.line("fa", s, chunks=[[0, 10], [11, len(s)]])
        self.assertEqual(got["tr"], "man hes kardam čiz-i beyn-e mā hast.")
        self.assertEqual(got["kana"], "")
        p = next(x for x in got["pieces"] if x["w"] == "بین")
        self.assertEqual((p["span"], p["sound"]), ([s.index("بین"), s.index("بین") + 3], "beyn-e"))
        self.assertEqual([c["tr"] for c in got["chunks"]], ["man hes kardam", "čiz-i beyn-e mā hast."])


class Hyphens(Dict):
    def test_clitic_and_plural(self):
        self.assertEqual(G.fa_hyphens("fa", "دستم", "dastam"), "dast-am")
        self.assertEqual(G.fa_hyphens("fa", "کتابها", "ketābhā"), "ketāb-hā")

    def test_a_headword_of_its_own_and_a_verb_keep_their_ending(self):
        self.assertEqual(G.fa_hyphens("fa", "شکم", "šekam"), "šekam")
        self.assertEqual(G.fa_hyphens("fa", "رفتم", "raftam"), "raftam")

    def test_the_ezafe_and_the_word_before_it(self):
        self.assertEqual(G.fa_hyphens("fa", "کتابهای", "ketābhā-ye"), "ketāb-hā-ye")

    def test_tr_has_them_and_the_line_keeps_its_own(self):
        r = self.run_("دستم خوب")
        self.assertEqual(r["chunks"][0]["tr"], "dast-am xub")
        self.assertEqual(r["words"][0]["sound"], "dastam")


class SplitAgain(Dict):
    def test_a_preposition_written_on(self):
        r = self.run_("بمن")
        self.assertEqual(r["chunks"][0]["tr"], "be-man")
        self.assertEqual(r["words"][0]["source"], "split")

    def test_a_mark_with_no_space_after_it(self):
        r = self.run_("رفتم:کتاب")
        self.assertEqual(r["chunks"][0]["tr"], "raftam: ketāb")

    def test_a_phrase_with_no_sound_is_cut_at_its_spaces(self):
        # the real dictionary's phrase entries (دوست دارم, یه ذره on the shelf) have no transliteration: the line takes
        # the words as one and leaves them unread; the cut is at each space (this fixture does not join a phrase:
        # driven on the shelf copy, دوست دارم -> dust dāram)
        self.assertEqual(G._cuts("fa", "دوست دارم"), [5])
        self.assertEqual(G._cuts("fa", "خیلی خیلی خوب"), [5, 10])
        self.assertEqual(G._cuts("fa", "کتاب"), [])

    def test_off(self):
        old = G.RULE_SPLIT_AGAIN
        self.addCleanup(setattr, G, "RULE_SPLIT_AGAIN", old)
        G.RULE_SPLIT_AGAIN = False
        self.addCleanup(setattr, G, "RULE_LETTERS_FOR_A_GAP", G.RULE_LETTERS_FOR_A_GAP)
        G.RULE_LETTERS_FOR_A_GAP = False
        self.assertEqual(self.run_("بمن")["chunks"][0]["tr"], G.GAP)


class MoreSources(Dict):
    def test_a_source_fills_a_gap_only(self):
        self.addCleanup(G.SOURCES.__setitem__, slice(None), list(G.SOURCES))
        G.register_source("test", lambda code, w: [{"sound": "zartopart", "source": "test"}] if w == "زرتپرت" else
                          [{"sound": "WRONG"}])
        r = self.run_("من زرتپرت")
        self.assertEqual(r["chunks"][0]["tr"], "man zartopart")
        self.assertEqual(r["words"][1]["source"], "test")
        self.assertEqual(r["words"][1]["sure"], G.LIKELY)
        self.assertIn("test", r["levels"]["sources"])

    def test_the_own_dictionary_vowelled(self):
        # the dict lane's file as it stands: entry(word, folded, pos, sound), the sound the word with its vowels
        import sqlite3
        c = sqlite3.connect(os.path.join(self.tmp, "fa.own.wiktionary.db"))
        c.execute("CREATE TABLE entry (id INTEGER PRIMARY KEY, word TEXT, folded TEXT, pos TEXT, sound TEXT)")
        c.execute("INSERT INTO entry (word, folded, pos, sound) VALUES ('زرتپرت', 'زرتپرت', 'noun', 'زِرتِپِرت')")
        c.commit()
        c.close()
        r = self.run_("من زرتپرت")
        self.assertEqual(r["chunks"][0]["tr"], "man zertepert")
        self.assertEqual(r["words"][1]["source"], "the language's own dictionary")


class OwnWitness(unittest.TestCase):
    """The own dictionary's vowels choose among a word's sounds only for a word that is no verb and has no ezafe (read
    on the shelf: کنید was made kanid, پای pāy-ye)."""

    def witness(self, item, own, code="fa"):
        with mock.patch.object(G, "own_dictionary_sounds", lambda code, w: [{"sound": x, "source": "own"} for x in own]):
            G._own_witness(code, item)
        return item

    def test_arabic_in_pause(self):
        # a0.8.7: شاهد, the own dictionary says the verb in pause (šāhad): it is found, so the noun does not win alone
        it = self.witness({"w": "شاهد", "sound": "šāhada", "how": "first", "alts": [{"sound": "šāhid"}]},
                          ["šāhid", "šāhad"], "ar")
        self.assertEqual(it["sound"], "šāhada")
        it = self.witness({"w": "بنى", "sound": "binā", "how": "first", "alts": [{"sound": "banā"}]}, ["banā"], "ar")
        self.assertEqual(it["sound"], "banā")

    def test_it_chooses(self):
        it = self.witness({"w": "چپ", "sound": "čup", "how": "first", "alts": [{"sound": "čap", "pos": "adj"}]},
                          ["čap"])
        self.assertEqual((it["sound"], it["how"]), ("čap", "own"))

    def test_never_a_verb_nor_the_ezafe(self):
        it = self.witness({"w": "کنید", "sound": "konid", "how": "first", "pos": "verb",
                           "alts": [{"sound": "kanid", "pos": "verb"}]}, ["kanid"])
        self.assertEqual(it["sound"], "konid")
        it = self.witness({"w": "پای", "sound": "pā-ye", "how": "first", "guess_end": "-ye",
                           "alts": [{"sound": "pāy", "pos": "noun"}]}, ["pāy"])
        self.assertEqual(it["sound"], "pā-ye")

    def test_a_common_verb_form_before_a_rarer_noun(self):
        # a0.8.7 (the Words line read against chunk_sounds): کرد was kord (Kurd) 13 times at the dictionary level, the
        # Persian Wiktionary knowing only the noun.  Where the spelling is a form of a verb the frequency list puts
        # among the commonest and about as common as the spelling itself, the verb's reading stays; مرد, whose verb
        # مردن is far rarer than the spelling, is left to the witness
        ranks = {"کرد": 83, "کردن": 93, "مرد": 147, "مردن": 1828}
        hits = {"کرد": [{"headword": "کردن", "pos": "verb"}], "مرد": [{"headword": "مردن", "pos": "verb"}]}
        with mock.patch.object(G, "_verb_hits", lambda code, w: hits.get(w, [])), \
                mock.patch.object(wordgen, "headword_rank", lambda code, w: ranks.get(w, 0)):
            it = self.witness({"w": "کرد", "sound": "kard", "how": "most",
                               "alts": [{"sound": "kord", "pos": "noun", "meaning": "Kurd"}]}, ["kord"])
            self.assertEqual(it["sound"], "kard")
            it = self.witness({"w": "مرد", "sound": "mord", "how": "first",
                               "alts": [{"sound": "mard", "pos": "noun", "meaning": "man"}]}, ["mard"])
            self.assertEqual((it["sound"], it["how"]), ("mard", "own"))


class PastStemFirst(unittest.TestCase):
    """A spelling that IS a common verb's past stem (its infinitive less ن) is read as that verb where nothing in the
    sentence chose (read on core's review, a0.8.7: برد bere, رفتن's contracted subjunctive, for bord, twice)."""
    ranks = {"برد": 1257, "بردن": 1819, "رفتن": 568, "مرد": 147, "مردن": 1828}
    hits = {"برد": [{"headword": "رفتن", "translit": "bere, berad", "pos": "verb"},
                    {"headword": "بردن", "translit": "bord", "pos": "verb"},
                    {"headword": "بریدن", "translit": "borad", "pos": "verb"}],
            "مرد": [{"headword": "مردن", "translit": "mord", "pos": "verb"}]}

    def first(self, item):
        with mock.patch.object(G, "_verb_hits", lambda code, w: self.hits.get(w, [])), \
                mock.patch.object(wordgen, "headword_rank", lambda code, w: self.ranks.get(w, 0)):
            G._past_stem_first("fa", item)
        return item

    def test_the_verbs_past(self):
        it = self.first({"w": "برد", "sound": "bere", "how": "most",
                         "alts": [{"sound": "bord", "pos": "verb"}, {"sound": "borad", "pos": "verb"}]})
        self.assertEqual((it["sound"], it["how"]), ("bord", "common"))
        self.assertIn("bere", [a["sound"] for a in it["alts"]])

    def test_not_a_far_rarer_verb_nor_against_the_sentence(self):
        it = self.first({"w": "مرد", "sound": "mard", "how": "most", "alts": [{"sound": "mord", "pos": "verb"}]})
        self.assertEqual(it["sound"], "mard")
        it = self.first({"w": "برد", "sound": "bere", "how": "sentence", "alts": [{"sound": "bord", "pos": "verb"}]})
        self.assertEqual(it["sound"], "bere")


class PersianLetters(unittest.TestCase):
    """Two classes of core's review (a0.8.7): the ه after ا is always said (اشتباه eštebā, دستگاه dastgā-ye: the
    dictionary's romanisation dropped it), and a sound in a romanisation not the line's (Dari's or a French one: ē ō ī
    ū, dj) is not chosen over one in the line's; alone, it is written in the line's letters."""

    def test_final_h(self):
        self.assertEqual(G._fa_final_h("اشتباه", "eštebā"), "eštebāh")
        self.assertEqual(G._fa_final_h("دستگاه", "dastgā-ye"), "dastgāh-e")
        self.assertEqual(G._fa_final_h("راه", "rāh"), "rāh")
        self.assertEqual(G._fa_final_h("خانه", "xāne"), "xāne")

    def test_foreign_romanisation(self):
        it = {"w": "می‌بایست", "sound": "mi-biīst", "how": "most", "alts": [{"sound": "mi-bāyest", "pos": "verb"}]}
        G._fa_scheme(it)
        self.assertEqual(it["sound"], "mi-bāyest")
        it = {"w": "تعجب", "sound": "ta'adjob", "how": "", "alts": []}
        G._fa_scheme(it)
        self.assertEqual(it["sound"], "ta'ajob")
        it = {"w": "اینه", "sound": "ēna", "how": "first", "alts": [{"sound": "oyne", "pos": "noun"}]}
        G._fa_scheme(it)
        self.assertEqual(it["sound"], "ina")                   # says every ا it writes: its own sound, our letters
        it = {"w": "ناامیدی", "sound": "nāumēd-i", "how": "", "alts": []}
        G._fa_scheme(it)
        self.assertEqual(it["sound"], "nāumid-i")


class EzafeNever(unittest.TestCase):
    """Core's review, the text bare (a0.8.7): words that never take the ezafe took the parse's -- an adverb in -an
    (سابقا sābeqan-e), a preposition with its clitic (برایم barāyem-e for barāyam), a sound that already ends in it (the
    list's به‌صورت besurate, then besurate-ye)."""

    def fix(self, item):
        G._fa_no_ezafe(item)
        return item["sound"]

    def test_adverb_in_an(self):
        self.assertEqual(self.fix({"w": "سابقا", "sound": "sābeqan-e", "guess_end": "-e", "alts": []}), "sābeqan")
        self.assertEqual(self.fix({"w": "واقعاً", "sound": "vāqe'an-e", "guess_end": "-e", "alts": []}), "vāqe'an")

    def test_preposition_with_its_clitic(self):
        self.assertEqual(self.fix({"w": "برایم", "sound": "barāyem-e", "how": "first",
                                   "alts": [{"sound": "barāyam", "pos": "prep"}]}), "barāyam")

    def test_an_ezafe_inside_the_sound(self):
        self.assertEqual(self.fix({"w": "به‌صورت", "sound": "besurate-ye", "guess_end": "-ye", "alts": []}),
                         "besurat-e")
        self.assertEqual(self.fix({"w": "خانه", "sound": "xāne-ye", "guess_end": "-ye", "alts": []}), "xāne-ye")
        self.assertEqual(self.fix({"w": "کتاب", "sound": "ketāb-e", "guess_end": "-e", "alts": []}), "ketāb-e")
        self.assertEqual(self.fix({"w": "برد", "sound": "bere", "alts": []}), "bere")     # a verb's own -e

    def test_spoken_clitic(self):
        self.assertTrue(G._AFTER_CLITIC.search("pesar-ešun-e"))
        self.assertTrue(G._AFTER_CLITIC.search("ketāb-am-e"))
        self.assertFalse(G._AFTER_CLITIC.search("ketāb-e"))


class NameFromTranslation(unittest.TestCase):
    """Core's review (a0.8.7): هاگرید read hāgarid from a translation that wrote «Haggard», مک‌گونگال mkgonagāl.  A
    Latin spelling whose vowels cannot be the vowel letters' (ی with no i or e in it) is not the name; a name's sound
    begins mak where the spelling begins Mc (any other cluster stays: flitvik)."""

    def test_the_vowel_letters_must_agree(self):
        self.assertEqual(G.name_from_translation("fa", "هاگرید", "Haggard"), "")
        self.assertEqual(G.name_from_translation("fa", "هاگرید", "Hagrid"), "hāgrid")

    def test_no_two_consonants_first(self):
        self.assertEqual(G.name_from_translation("fa", "مک\u200cگونگال", "McGonagall"), "makgonagāl")
        self.assertEqual(G.name_from_translation("fa", "فلیتویک", "Flitwick"), "flitvik")


class PiecesKept(unittest.TestCase):
    """Core's review (a0.8.7): کرم‌خورده was read xorde, the dictionary's sound of its second piece: a word written in
    pieces whose sound says far fewer of its consonants is read piece by piece."""

    def test_a_lost_piece(self):
        said = {"کرم": "kerm", "خورده": "xorde"}
        with mock.patch.object(G, "_piece_sound", lambda code, piece, whole=None: said.get(piece, "")):
            it = {"w": "کرم\u200cخورده", "sound": "xorde", "how": "", "alts": []}
            G._fa_pieces_lost("fa", it)
            self.assertEqual(it["sound"], "kerm-xorde")
            said.update({"مرده": "morde", "شوربرده": "šurborde"})
            it = {"w": "مرده\u200cشوربرده\u200cم", "sound": "bere", "how": "", "alts": []}
            G._fa_pieces_lost("fa", it)
            self.assertEqual(it["sound"], "morde-šurborde-m")       # the clitic, not «mim»
            it = {"w": "کتاب\u200cها", "sound": "ketābhā", "how": "", "alts": []}
            G._fa_pieces_lost("fa", it)
            self.assertEqual(it["sound"], "ketābhā")                # every consonant said: nothing to do


class TuOrTo(unittest.TestCase):
    """Core's review (a0.8.7): «تو اشتباه می‌کنی» read tu ("in"), the dictionary writing no person on می‌کنی.  A verb
    after it in the second person singular by its own ending (-i after the verb's prefix or a past stem) makes تو the
    pronoun to."""

    def choice(self, text):
        ws = [{"w": w, "p": w, "punct": False} for w in text.split(" ")]
        facts = {"اشتباه": ({"noun"}, "", None), "خونه": ({"noun"}, "", None),
                 "می\u200cکنی": ({"verb"}, "", None), "می\u200cمونم": ({"verb"}, "", None)}
        with mock.patch.object(wordgen, "_facts_of", lambda code, w: facts.get(w, (set(), "", None))):
            return wordgen._tu_choice("fa", ws, 0, None, ws[1], set(), set())["sound"]

    def test_second_person(self):
        token = wordgen.GLOSS_LINE.set(True)                   # the glosser's line, as glosssound reads
        try:
            self.assertEqual(self.choice("تو اشتباه می\u200cکنی"), "to")
            self.assertEqual(self.choice("تو خونه می\u200cمونم"), "tu")
        finally:
            wordgen.GLOSS_LINE.reset(token)

    def test_the_words_line_as_it_was(self):
        # the Words door changes only by the owner's word: its line (no GLOSS_LINE) reads تو as before
        self.assertEqual(self.choice("تو اشتباه می\u200cکنی"), "tu")


class PartOfTheVowels(unittest.TestCase):
    """Core's review (a0.8.7): أُدين, the passive the text marks with its damma alone, was the analyzer's uddīn (it reads
    the text bare); a doubling the text does not write, on a word it vowels, is not said where a sound without it agrees
    with the marks it writes.  Hindi: जातें after लिए was zāteṁ, the dictionary's Urdu loan; the passive's जाना is j."""

    def test_arabic_partial_marks(self):
        it = {"w": "أُدين", "sound": "uddīn", "how": "analyzer",
              "alts": [{"sound": "udayyin"}, {"sound": "udīn"}, {"sound": "adīn"}]}
        G._ar_partial_marks(it)
        self.assertEqual(it["sound"], "udīn")
        it = {"w": "أُدِّين", "sound": "uddīn", "how": "analyzer", "alts": [{"sound": "udīn"}]}
        G._ar_partial_marks(it)
        self.assertEqual(it["sound"], "uddīn")                 # the text writes the doubling

    def test_hindi_the_passive(self):
        with mock.patch.object(G, "_verb_hits", lambda code, w: [{"pos": "verb"}] if w == "लिए" else []):
            self.assertEqual(G._hi_letters("जातें", "zāteṁ", "लिए"), "jāteṁ")
            self.assertEqual(G._hi_letters("जातें", "zāteṁ", "नीची"), "zāteṁ")      # no verb before: the caste
            self.assertEqual(G._hi_letters("नजर", "nazar", "लिए"), "nazar")


class OwnDict(Dict):
    def test_through_the_contract_door(self):
        # docs/glossing.md B: owndict.entries(code, word) -> [Entry], `pron` as the edition writes it
        fake = mock.MagicMock()
        fake.available.return_value = True
        fake.entries.side_effect = lambda code, w, via_forms=True: [{"id": 1, "source": "fa.wiktionary", "headword": w,
                                                                     "pron": "/زِرتِپِرت/", "via": ""}] \
            if w == "زرتپرت" else []
        with mock.patch.dict(sys.modules, {"owndict": fake}):
            r = self.run_("من زرتپرت")
        self.assertEqual(r["chunks"][0]["tr"], "man zertepert")
        self.assertEqual(r["words"][1]["source"], "fa.wiktionary")

    def test_a_written_forms_lemma_is_not_its_sound(self):
        # owndict.entries via="form": the lemma's pron (dast) is never the form's (دستم)
        fake = mock.MagicMock()
        fake.available.return_value = True
        fake.entries.side_effect = lambda code, w, via_forms=True: [
            {"id": 2, "source": "fa.wiktionary", "headword": "زرت", "pron": "/زِرت/", "via": "form", "of": "زرت"}] \
            if via_forms else []
        with mock.patch.dict(sys.modules, {"owndict": fake}):
            self.assertEqual(G.own_dictionary_sounds("fa", "زرتپرت"), [])


class Vowelled(unittest.TestCase):
    def test_persian(self):
        for w, s in (("دَست", "dast"), ("خانِه", "xāne"), ("جِلَو", "jelow"), ("پِیدا", "peydā"), ("بِینِ", "beyn-e"),
                     ("تَولید", "towlid"), ("مُعَلِّم", "mo'allem"), ("نِمی‌خواهَد", "nemi-xāhad")):
            self.assertEqual(G.fa_vowelled(w), s, w)
        self.assertEqual(G.fa_vowelled("دست"), "")
        self.assertEqual(G.fa_vowelled("آب", need_marks=False), "āb")

    def test_arabic(self):
        self.assertEqual(G.from_vowelled("ar", "كِتَابٌ"), "kitāb")


class Ipa(unittest.TestCase):
    def test_persian(self):
        self.assertEqual(G.to_ipa("fa", "čiz digar-i"), "tʃiz diɡæɾ-i")
        self.assertEqual(G.to_ipa("fa", "nemi-xāhid"), "nemi-xɒːhid")

    def test_arabic(self):
        # docs/lang/ar.md's own examples
        self.assertEqual(G.to_ipa("ar", "ḏahaba ṭ-ṭullābu"), "ðahaba tˤːulːaːbu")
        self.assertEqual(G.to_ipa("ar", "ilā l-maktabati"), "ʔilaː l-maktabati")
        self.assertEqual(G.to_ipa("ar", "baʿda d-darsi"), "baʕda dːarsi")
        self.assertEqual(G.to_ipa("ar", "aš-šams"), "ʃːams")

    def test_a_gap_stays(self):
        self.assertEqual(G.to_ipa("fa", G.GAP), G.GAP)


class Danda(Dict):
    def test_a_word_repeated_before_the_last_danda(self):
        dictionary(lookup.path_for("hi"), [("यह", "yah", "pron", "this", "", []), ("है", "hai", "verb", "is", "", []),
                                           ("मेरी", "merī", "pron", "my", "", []), ("पीतल", "pītal", "noun", "brass", "", []),
                                           ("की", "kī", "post", "of", "", [])])
        s = "यह पीतल की है। यह मेरी है।"
        r = G.chunk_sounds("hi", s, ["यह पीतल की है।", "यह मेरी है।"])
        self.assertEqual([c["tr"] for c in r["chunks"]], ["yah pītal kī hai.", "yah merī hai."])

    def test_off(self):
        self.addCleanup(setattr, G, "RULE_DANDA_AS_STOP", G.RULE_DANDA_AS_STOP)
        G.RULE_DANDA_AS_STOP = False
        self.addCleanup(setattr, G, "RULE_LETTERS_FOR_A_GAP", G.RULE_LETTERS_FOR_A_GAP)
        G.RULE_LETTERS_FOR_A_GAP = False                             # the gap itself, not its letters' guess
        dictionary(lookup.path_for("hi"), [("यह", "yah", "pron", "this", "", []), ("है", "hai", "verb", "is", "", []),
                                           ("मेरी", "merī", "pron", "my", "", [])])
        r = G.chunk_sounds("hi", "यह है। यह मेरी है।", ["यह है। यह मेरी है।"])
        # a0.8.7: the look-up reads the sentence whole (units' look_up(whole=True), passed by wordgen.sentence_tokens):
        # the है written twice is read twice even with the stop rule off, where it was a gap
        self.assertEqual(r["chunks"][0]["tr"], "yah hai. yah merī hai.")


class OtherLanguages(unittest.TestCase):
    def test_latin_script_has_no_tr(self):
        r = G.chunk_sounds("it", "Io vado a casa", ["Io vado", "a casa"])
        self.assertEqual([c["tr"] for c in r["chunks"]], ["", ""])

    def test_japanese_as_fill_words(self):
        import words as wordcut
        with mock.patch.object(wordcut, "available", lambda code: True), \
                mock.patch.object(wordcut, "line", lambda text, code, said="": "私(わたし) は 行く(いく)"):
            r = G.chunk_sounds("ja", "私は行く", ["私は行く"])
        c = r["chunks"][0]
        self.assertEqual((c["kana"], c["words"], c["unread"]), ("わたしはいく", "私(わたし) は 行く(いく)", 0))

    def test_japanese_without_its_cutter(self):
        import words as wordcut
        with mock.patch.object(wordcut, "available", lambda code: False):
            r = G.chunk_sounds("ja", "私は行く", ["私は行く"])
        self.assertEqual((r["chunks"][0]["kana"], r["chunks"][0]["unread"]), ("", 1))


if __name__ == "__main__":
    unittest.main()


class LettersForAGap(unittest.TestCase):
    """a0.8.7: a word no source has is read by its letters, a guess, never "…"."""

    def test_a_name_with_no_source(self):
        self.assertEqual(G.letters_reading("fa", "اسلیترین"), "eslitrin")   # turn 3: اس at the start is es
        it = {"w": "اسلیترین", "sound": "", "gap": True}
        self.assertEqual(G._level(dict(it, sound="aslitrin", gap=False, how="letters", guess=G.GUESS_LETTERS)),
                         G.GUESS)

    def test_nothing_for_a_word_with_no_letters(self):
        self.assertEqual(G.letters_reading("fa", "۱۲۳"), "")


class NameLetters(unittest.TestCase):
    """a0.8.7, turn 3: a foreign name in Persian letters read by the language's syllable, still a guess."""

    def test_the_plural_peeled_first(self):
        self.assertEqual(G.letters_reading("fa", "دورسلی\u200cها"), "dursli-hā")

    def test_alef_with_vav_or_yeh_writes_the_vowel(self):
        self.assertEqual(G.letters_reading("fa", "ایناهاش"), "ināhāš")
        self.assertEqual(G.letters_reading("fa", "اولیواندر"), "ulyvānder")     # and never three at the end

    def test_no_two_consonants_at_the_start(self):
        self.assertEqual(G.letters_reading("fa", "سزای"), "sezāy")
        self.assertEqual(G.letters_reading("fa", "خرشید"), "xeršid")
        self.assertEqual(G.letters_reading("fa", "استودیو"), "estudyu")

    def test_the_translation_s_spelling(self):
        self.assertEqual(G.name_from_translation("fa", "اسلیترین", "Slytherin"), "esliterin")
        self.assertEqual(G.name_from_translation("fa", "دورسلی‌ها", "Dursley"), "dursli-hā")
        self.assertEqual(G.name_from_translation("fa", "کتاب", "Slytherin"), "")    # the consonants disagree

    def test_names_given_to_the_line(self):
        self.assertEqual(G._name_of({"اسلیترین": "Slytherin"}, "«اسلیترین،"), "Slytherin")
        with mock.patch.object(G, "_windows", lambda *a, **k: (
                [{"at": 0, "end": 8, "w": "اسلیترین", "sound": "aslitrin", "gap": False, "how": "letters",
                  "guess": G.GUESS_LETTERS}], {"analyzer": False})):
            got = G.chunk_sounds("fa", "اسلیترین", None, names={"اسلیترین": "Slytherin"}, analyzer=False)
        w = got["words"][0]
        self.assertEqual((w["sound"], w["how"], w["source"], w["sure"]), ("esliterin", "name", "name", G.CHOSEN))

    def test_the_written_vowels_and_the_name(self):
        self.assertEqual(G._name_vowels("mak-gunagāl", "mkgonagāl"), "mak-gonagāl")
        self.assertEqual(G._name_vowels("hermivn", "hermyun"), "hermyun")       # the consonants differ

    def test_off(self):
        self.addCleanup(setattr, G, "RULE_NAME_LETTERS", G.RULE_NAME_LETTERS)
        G.RULE_NAME_LETTERS = False
        self.assertEqual(G.letters_reading("fa", "سزای"), "szāy")


class SpokenObject(unittest.TestCase):
    """a0.8.7, turn 3: on a spoken page the object marker is said ro / -o."""

    def words(self, *pairs):
        out, at = [], 0
        for w, snd in pairs:
            out.append({"at": at, "end": at + len(w), "w": w, "sound": snd, "gap": False, "how": "first"})
            at += len(w) + 1
        return out

    def test_ro_after_a_word(self):
        ws = self.words(("حرکت", "harakat"), ("رو", "row"))
        G._spoken_object("fa", ws)
        self.assertEqual(ws[1]["sound"], "ro")

    def test_not_after_a_preposition(self):
        ws = self.words(("از", "az"), ("رو", "ru"))
        G._spoken_object("fa", ws)
        self.assertEqual(ws[1]["sound"], "ru")

    def test_mano(self):
        ws = self.words(("منو", "menu"), ("ببخش", "bebaxš"))
        G._spoken_object("fa", ws)
        self.assertEqual((ws[0]["sound"], ws[0]["alts"][0]["sound"]), ("man-o", "menu"))

    def test_a_written_page_keeps_the_dictionary(self):
        with mock.patch.object(G, "_windows", lambda *a, **k: (self.words(("منو", "menu")), {"analyzer": False})):
            self.assertEqual(G.chunk_sounds("fa", "منو", None, analyzer=False)["chunks"][0]["tr"], "menu")
            self.assertEqual(G.chunk_sounds("fa", "منو", None, analyzer=False, register="spoken")["chunks"][0]["tr"],
                             "man-o")


class PlainRead87(unittest.TestCase):
    """a0.8.7, core's first plain read of fa-en's 150 book chunks (the transliteration 141.5 right, 8.5 wrong): the
    causes that are the sound line's own."""

    def choice(self, word, hits, ways):
        import wordgen
        import wordsound
        with mock.patch.multiple(wordgen, own_sound=lambda w, h, code: h["s"], entry_stale=lambda c, e: False,
                                 entry_lines=lambda c, e: (None, 1), headword_rank=lambda c, h: 125,
                                 _entry_facts=lambda c, e: {"pos": "noun", "headword": "سر", "senses": "head"}), \
                mock.patch.object(wordsound, "affix_ways", ways):
            return wordgen.word_choice("fa", word, 0, {"word": word, "hits": hits})[0]

    def test_a_doubled_letter_the_text_does_not_write_competes_with_the_stem_and_its_ending(self):
        # 65: دور سرم پیچیدم read serram, the form of سرّ "secret" + -am, which the dictionary lists as a form; سر
        # "head" + -am (saram), its four entries, was never asked, the form's own entries holding the word
        def ways(code, word, entries=None, own_by=None):
            return {} if entries else {"saram": {"path": [{"suffix": "م", "sound": "am"}], "entries": [1, 2, 3, 4]}}
        hits = [{"entry": 9, "pos": "noun", "headword": "سر", "s": "serram", "senses": "my secret"}]
        self.assertEqual(self.choice("سرم", hits, ways), "saram")
        import wordsound
        self.assertTrue(wordsound.fa_unwritten_double("سرم", "serram"))
        self.assertFalse(wordsound.fa_unwritten_double("سرّم", "serram"), "the tashdid written")
        self.assertFalse(wordsound.fa_unwritten_double("دوست", "dust"))
        self.assertFalse(wordsound.fa_unwritten_double("ممنون", "mamnun"), "two letters written")
        single = [{"entry": 9, "pos": "noun", "headword": "کتاب", "s": "ketāb", "senses": "book"}]
        self.assertEqual(self.choice("کتاب", single, lambda *a, **k: {"x": {"path": [], "entries": [1]}}), "ketāb",
                         "a form the dictionary lists and the text writes as it is: its sound, nothing asked")

    def test_no_personal_ending_on_an_interjection(self):
        # 79: دست چپش read čup-aš: چپ is čap "left" (an adjective) and čup (an adjective, and an interjection), and
        # the interjection's entry tipped the weights; an interjection, a conjunction, a particle takes no ending
        import lookup
        rules = lookup.rules(languages_get("fa")).get("affix_sounds")
        endings = [r for r in rules if r.get("suffix") in ("م", "ت", "ش", "ام", "ات", "اش", "مان", "تان", "شان")
                   and not r.get("pos")]
        self.assertTrue(endings)
        for r in endings:
            self.assertTrue({"intj", "conj", "particle"} <= set(r.get("not_pos") or ()), r)

    def test_the_ending_is_hyphenated_where_the_sound_is_not_the_verb_s_and_the_stem_is_any_of_its_sounds(self):
        # 65 and 79 mended said saram and čapaš: سرم is also a form of سریدن (soram), whose guard took every ending
        # off; چپ alone reads čup, so čap + aš was not seen as its stem
        verb = [{"headword": "سریدن", "pos": "verb", "of_form": "soram"}]
        with mock.patch.object(G, "_verb_hits", lambda code, w: verb if w == "سرم" else []), \
                mock.patch.object(G, "_own_headword", lambda code, w: False), \
                mock.patch.object(G, "_noun_like", lambda code, w: True), \
                mock.patch.object(G, "_reads_alone", lambda code, w: {"سر": "sar", "چپ": "čup"}.get(w, "")), \
                mock.patch.object(G, "_alone_sounds", lambda code, w: {"چپ": {"čup", "čap"}}.get(w, set())):
            self.assertEqual(G.fa_hyphens("fa", "سرم", "saram"), "sar-am")
            self.assertEqual(G.fa_hyphens("fa", "سرم", "soram"), "soram", "the verb's own reading keeps its ending")
            self.assertEqual(G.fa_hyphens("fa", "چپش", "čapaš"), "čap-aš")
            self.assertEqual(G.fa_hyphens("fa", "چپش", "čupaš"), "čup-aš")
        pv = [{"headword": "پیچیدن", "pos": "verb", "of_form": "pēčīdam"}]
        with mock.patch.object(G, "_verb_hits", lambda code, w: pv), \
                mock.patch.object(G, "_own_headword", lambda code, w: False), \
                mock.patch.object(G, "_noun_like", lambda code, w: False), \
                mock.patch.object(G, "_reads_alone", lambda code, w: "pičid"):
            self.assertEqual(G.fa_hyphens("fa", "پیچیدم", "pičidam"), "pičidam", "a verb: the person is no clitic")

    def test_an_interjection_s_entry_does_not_weigh_beside_another_part_of_speech(self):
        # چپ alone read čup: čap "left" (adj) against čup (adj, and an interjection), the interjection's entry tipping
        # the sum; باشه bāša (intj) and bāše (noun) likewise. Over the shelf's three books (27,842 chunks) this changes
        # 56 choices, all باشه, each to the shelf's bāše
        import wordsound
        ids = iter(range(100))
        c = lambda snd, pos: {"sound": snd, "pos": pos, "own": True, "lines": 1, "rank": 1267,   # noqa: E731
                              "entry": next(ids)}
        self.assertEqual(wordsound.choose([c("čap", "adj"), c("čup", "adj"), c("čup", "intj")], code="fa")["sound"],
                         "čap")
        self.assertEqual(wordsound.choose([c("bāša", "intj"), c("bāše", "noun")], code="fa")["sound"], "bāše")
        self.assertEqual(wordsound.choose([c("āx", "intj"), c("ox", "intj")], code="fa")["sound"], "āx",
                         "interjections alone: as before")

    def test_a_written_page_says_the_object_marker_where_units_read_it_so(self):
        # 9: «پس حالا منو سر کن» on a book page read menu; units reads منو as مرا (me), and the line says what units
        # reads: man-o.  Where units reads it as its own headword (the noun), the dictionary's reading stays
        words = [{"at": 0, "end": 3, "w": "منو", "sound": "menu", "gap": False, "how": "sentence"}]
        unit = {"span": [0, 3], "words": ["منو"], "lemma": "مرا", "entry": {"headword": "مرا"}}
        with mock.patch.object(G, "_windows", lambda *a, **k: ([dict(x) for x in words], {"analyzer": False})):
            self.assertEqual(G.line("fa", "منو", units=[unit], analysis=False)["tr"], "man-o")
            self.assertEqual(G.line("fa", "منو", units=[dict(unit, lemma="منو", entry={"headword": "منو"})],
                                    analysis=False)["tr"], "menu")
            self.assertEqual(G.line("fa", "منو", analysis=False)["tr"], "menu", "no units: the dictionary's")


class HeadSound(unittest.TestCase):
    """a0.8.7, core's re-read after 399689f7: the vocabulary's \\dw said سر sirr while the line said sar-am (the unit's
    entry was سر "secret", 784, whose headword is written as سر "head"); جرأت had no sound at all (the dictionary has no
    row under that spelling of جرئت, which the line reads jor'at).  The head's sound is the one the line chose."""

    def setUp(self):
        import sqlite3
        import lookup
        self.db = sqlite3.connect(":memory:")
        self.db.execute("CREATE TABLE entry (id INTEGER, headword TEXT, translit TEXT, pos TEXT)")
        self.db.executemany("INSERT INTO entry VALUES (?, ?, ?, ?)", [
            (780, "سر", "sar", "noun"), (784, "سر", "sirr", "noun"), (785, "سر", "sur", "noun"),
            (196, "کردن", "kardan", "verb")])
        p = mock.patch.object(lookup, "_conn", lambda code: self.db)
        p.start()
        self.addCleanup(p.stop)

    def test_the_reading_the_line_s_piece_begins_with(self):
        self.assertEqual(G.head_sound("fa", "سر", "sar-am", "سرم"), "sar")
        self.assertEqual(G.head_sound("fa", "سر", "sirr", "سر"), "sirr")
        with mock.patch.object(G, "RULE_HEAD_BY_THE_LINE", False, create=True):
            self.assertEqual(G.head_sound("fa", "کردن", "mi-konam", "می‌کنم"), "", "no reading agrees: the caller's own")
        self.assertEqual(G.head_sound("fa", "سر", "", "سر"), "")

    def test_a_lemma_no_row_spells_is_the_line_s_word_in_another_spelling(self):
        self.assertEqual(G.head_sound("fa", "جرأت", "jor'at", "جرئت"), "jor'at")
        with mock.patch.object(G, "RULE_HEAD_BY_THE_LINE", False, create=True):
            self.assertEqual(G.head_sound("fa", "جرأت", "jor'at-aš", "جرئتش"), "", "the word is not the lemma: no guess")
            self.assertEqual(G.head_sound("fa", "بنا", "banā", "بنای"), "", "another word: no guess")


_REAL_LEMMA_READING = G._lemma_reading


class HeadByTheLine(unittest.TestCase):
    """a0.8.7, diag-c's fa-en (core 21a766a2): the vocabulary said guftan, giriftan, zindagī -- the dictionary's
    classical romanisation -- beside the line's goft, gereftan, zendegi; and پرفسور, بکلی had no sound at all.  Where no
    dictionary reading begins the line's piece, the head is the line's own reading of the lemma (the same source and
    rules), a reading of it the piece begins with first (کرد kord, not kard, where the line said kord)."""

    def setUp(self):
        import sqlite3
        import lookup
        self.db = sqlite3.connect(":memory:")
        self.db.execute("CREATE TABLE entry (id INTEGER, headword TEXT, translit TEXT, pos TEXT)")
        self.db.executemany("INSERT INTO entry VALUES (?, ?, ?, ?)", [
            (1, "گفتن", "guftan", "verb"), (2, "زندگی", "zindagī", "noun"), (3, "کرد", "kard", "noun"),
            (4, "سر", "sar", "noun"), (5, "سر", "sirr", "noun"), (6, "گرفتن", "giriftan", "verb")])
        p = mock.patch.object(lookup, "_conn", lambda code: self.db)
        p.start()
        self.addCleanup(p.stop)
        said = {"گفتن": ("goftan", []), "زندگی": ("zendegi", []), "کرد": ("kard", ["kord"]),
                "پرفسور": ("porofosor", []), "یاد گرفتن": ("yād gereftan", []), "بکلی": ("bekolli", []),
                "سر": ("sar", ["serr"])}
        p = mock.patch.object(G, "_lemma_reading", lambda code, lemma: said.get(lemma, ("", [])), create=True)
        p.start()
        self.addCleanup(p.stop)

    def test_the_line_s_reading_of_the_lemma(self):
        self.assertEqual(G.head_sound("fa", "گفتن", "goft", "گفت"), "goftan")
        self.assertEqual(G.head_sound("fa", "زندگی", "zendegi", "زندگی"), "zendegi")
        self.assertEqual(G.head_sound("fa", "یاد گرفتن", "yād mi-giran", "یاد می‌گیرن"), "yād gereftan")

    def test_the_reading_the_piece_begins_with_first(self):
        self.assertEqual(G.head_sound("fa", "کرد", "kord-hā", "کردها"), "kord")
        self.assertEqual(G.head_sound("fa", "سر", "sar-am", "سرم"), "sar", "a dictionary reading still first")

    def test_an_entry_with_no_sound_takes_the_line_s(self):
        self.assertEqual(G.head_sound("fa", "پرفسور", "porofosor", "پروفسور"), "porofosor")
        self.assertEqual(G.head_sound("fa", "بکلی", "bekolli", "به‌کلی"), "bekolli")
        self.assertEqual(G.head_sound("fa", "ناشناخته", "nāšenāxte", "ناشناخته"), "", "no reading of the lemma: none")

    def test_a_word_no_entry_heads_is_the_line_s_reading_without_its_suffix(self):
        G._LEMMA_READINGS.clear()
        self.addCleanup(G._LEMMA_READINGS.clear)
        with mock.patch.object(G, "_lemma_reading", G.__dict__["_lemma_reading"].__wrapped__
                               if hasattr(G.__dict__["_lemma_reading"], "__wrapped__") else _REAL_LEMMA_READING), \
                mock.patch("lookup.look_up", lambda code, w: {"words": []}), \
                mock.patch.object(G, "line", lambda code, w, analysis=None: {"tr": "čubdast-i"}):
            self.assertEqual(G.head_sound("fa", "چوبدستی", "čubdast-i", "چوبدستی"), "čubdasti")


def languages_get(code):
    import languages
    return languages.get_or_default(code)


class DialectVerbs(unittest.TestCase):
    """a0.8.7: a variety's verb is read through its peeled stem, the affixes in their own sounds."""

    STEMS = {"يلاقي": "yilāʾī", "أقدر": "aʾdar", "قدر": "ʾidir", "يهتم": "yihtamm", "أشوف": "ašūf"}

    def read(self, w, english=None, code="ar.egy"):
        with mock.patch.object(G, "_variety_stem", lambda code, x: self.STEMS.get(x, "")):
            return G.dialect_reading(code, w, english)

    def test_the_affixes(self):
        self.assertEqual(self.read("هيلاقيك"), "ha-yilāʾī-k")                    # future, an object pronoun
        self.assertEqual(self.read("مقدرش", "I can't live that kind of life."), "ma-ʾdar-š")    # "I"
        self.assertEqual(self.read("مقدرش", "He couldn't."), "ma-ʾidir-š")
        self.assertEqual(self.read("بيهتمّش"), "bi-yihtamm-š")                    # ما written apart
        self.assertEqual(self.read("هشوفهم", "I'll meet with them."), "ha-šūf-hum")

    def test_what_peels_to_nothing_is_left(self):
        self.assertEqual(self.read("بشويش", "Tom walks slowly."), "")
        self.assertEqual(self.read("هيلاقيك", code="ar"), "")                    # standard Arabic: no peel

    def test_g_on_an_egyptian_page(self):
        with mock.patch.object(G, "_windows", lambda *a, **k: ([{"at": 0, "end": 4, "w": "عاجب",
                                                                 "sound": "ʿājib", "gap": False}], {})), \
                mock.patch.object(G, "_installed", lambda *a: False):
            self.assertEqual(G.chunk_sounds("ar.egy", "عاجب")["chunks"][0]["tr"], "ʿāgib")
            self.assertEqual(G.chunk_sounds("ar", "عاجب")["chunks"][0]["tr"], "ʿājib")


class ArabicTextVowels(unittest.TestCase):
    """a0.8.7: the vowels an Arabic text writes (or a diacritiser wrote) are the line's first witness."""

    def item(self, w, sound, alts=(), gap=False):
        it = {"w": w, "sound": sound, "gap": gap, "alts": [{"sound": a} for a in alts]}
        G._ar_text_witness(it)
        return it

    def test_they_choose_among_the_line_s_sounds(self):
        self.assertEqual(self.item("تَجَاهُلٌ", "tajāhala", ["tajāhul"])["sound"], "tajāhul")

    def test_a_word_vowelled_whole_is_read_by_its_vowels(self):
        it = self.item("نَطَحُوا", "", gap=True)
        self.assertEqual((it["sound"], it["gap"], it["how"]), ("naṭaḥū", False, "text"))
        self.assertEqual(self.item("أَحْضَرْتُ", "aḥḍarat")["sound"], "aḥḍartu")

    def test_said_in_pause_as_the_line_says_it(self):
        self.assertEqual(self.item("تَامٌّ", "tāmmun")["sound"], "tāmm")
        self.assertEqual(self.item("حَيَاةُ", "ḥayātu")["sound"], "ḥayāh")
        self.assertEqual(self.item("المَدْرَسَةِ", "al-madrasati")["sound"], "al-madrasa")
        self.assertEqual(self.item("مِنَ", "min")["sound"], "min")                   # no tanwīn: never m
        self.assertEqual(self.item("كَأْسًا", "kaʾsan")["sound"], "kaʾsan")
        self.assertEqual(self.item("يَكْتُبُ", "yaktubu")["sound"], "yaktubu")         # a verb's -u
        self.assertEqual(self.item("يَدِهِ", "yadha")["sound"], "yadihi")              # the pronoun said

    def test_a_partly_vowelled_word_only_chooses(self):
        it = self.item("كتَب", "kutub")                                             # one mark: nothing
        self.assertEqual(it["sound"], "kutub")

    def test_off(self):
        self.addCleanup(setattr, G, "RULE_AR_TEXT_VOWELS", G.RULE_AR_TEXT_VOWELS)
        G.RULE_AR_TEXT_VOWELS = False
        with mock.patch.object(G, "_windows", lambda *a, **k: ([{"at": 0, "end": 8, "w": "تَجَاهُلٌ",
                                                                 "sound": "tajāhala", "gap": False}], {})), \
                mock.patch.object(G, "_installed", lambda *a: False):
            self.assertEqual(G.chunk_sounds("ar", "تَجَاهُلٌ")["chunks"][0]["tr"], "tajāhala")


class ArabicVocaliser(unittest.TestCase):
    """a0.8.7, turn 6: a diacritiser (the analyzer level's optional rawi-ensemble) as ONE witness of the Arabic line:
    its vowels choose among the line's sounds and read a word the line has none for; never a verb's person, voice or
    mood, never a name or a particle's rule, never over the text's own vowels; MSA only; without it, today's line."""

    def item(self, w, sound, alts=(), gap=False, **kw):
        it = dict({"w": w, "sound": sound, "gap": gap, "alts": [dict(a) for a in alts]}, **kw)
        return it

    def test_it_chooses_among_the_line_s_sounds_said_in_pause(self):
        it = self.item("آخر", "āḫar", [{"sound": "āḫir", "pos": "adj"}])
        G._ar_diacritiser_witness(it, "آخِرَ")
        self.assertEqual((it["sound"], it["how"]), ("āḫir", "vocaliser"))
        self.assertIn("āḫar", [a["sound"] for a in it["alts"]])
        it = self.item("دراجة", "darrāja", [{"sound": "darrājatan", "pos": "noun"}])
        G._ar_diacritiser_witness(it, "دَرَّاجَةً")
        self.assertEqual(it["sound"], "darrāja")                                    # never the tanwīn

    def test_never_a_verb_s_person_voice_or_mood(self):
        it = self.item("أحضرت", "aḥḍarat", [{"sound": "aḥḍartu", "pos": "verb"}], pos="verb")
        G._ar_diacritiser_witness(it, "أَحْضَرْتُ")
        self.assertEqual(it["sound"], "aḥḍarat")

    def test_never_a_name_nor_a_particle_s_rule(self):
        for how, source in (("name", "name"), ("particle", "rule")):
            it = self.item("زيري", "zīrī", [{"sound": "zayrī"}], how=how, source=source)
            G._ar_diacritiser_witness(it, "زَيْرِي")
            self.assertEqual(it["sound"], "zīrī")

    def test_a_gap_vowelled_whole_is_read(self):
        it = self.item("نطحوا", "", gap=True)
        G._ar_diacritiser_witness(it, "نَطَحُوا")
        self.assertEqual((it["sound"], it["gap"], it["how"]), ("naṭaḥū", False, "vocaliser"))
        it = self.item("نطحوا", "", gap=True)
        G._ar_diacritiser_witness(it, "نطَحوا")                                     # not whole: nothing
        self.assertTrue(it["gap"])

    def line(self, sentence, words, **kw):
        with mock.patch.object(G, "_windows", lambda *a, **k: ([dict(w) for w in words], {"analyzer": False})), \
                mock.patch.object(G, "_installed", lambda *a: False):
            return G.chunk_sounds("ar", sentence, **kw)

    WORDS = [{"at": 0, "end": 3, "w": "آخر", "sound": "āḫar", "gap": False, "alts": [{"sound": "āḫir", "pos": "adj"}]},
             {"at": 4, "end": 7, "w": "مرة", "sound": "marra", "gap": False, "alts": []}]

    def test_the_text_s_own_vowels_come_first(self):
        words = [dict(self.WORDS[0], w="آخَر", end=4)]
        got = self.line("آخَر", words, diacritised="آخِر")
        self.assertEqual(got["chunks"][0]["tr"], "āḫar")

    def test_it_is_asked_at_the_analyzer_level_and_said_in_the_levels(self):
        with mock.patch.object(G, "_vocalise", lambda code, s: "آخِرَ مَرَّةٍ") as _v:
            got = self.line("آخر مرة", self.WORDS)
        self.assertEqual(got["chunks"][0]["tr"], "āḫir marra")
        self.assertTrue(got["levels"]["vocaliser"])

    def test_without_it_the_line_is_today_s(self):
        with mock.patch.object(G, "_vocalise", lambda code, s: None):
            none = self.line("آخر مرة", self.WORDS)
        self.assertEqual(none, self.line("آخر مرة", self.WORDS, diacritised=False))
        self.assertEqual(none["chunks"][0]["tr"], "āḫar marra")
        self.assertFalse(none["levels"]["vocaliser"])

    def test_never_asked_without_the_analyzer_nor_for_a_variety(self):
        asked = []
        with mock.patch.object(G, "_vocalise", lambda code, s: asked.append(code) or "آخِرَ مَرَّةٍ"):
            self.assertEqual(self.line("آخر مرة", self.WORDS, analyzer=False)["chunks"][0]["tr"], "āḫar marra")
            with mock.patch.object(G, "_windows", lambda *a, **k: ([dict(w) for w in self.WORDS], {})), \
                    mock.patch.object(G, "_installed", lambda *a: False):
                G.chunk_sounds("ar.egy", "آخر مرة")
        self.assertEqual(asked, [])

    def test_a_text_whose_letters_differ_is_no_witness(self):
        got = self.line("آخر مرة", self.WORDS, diacritised="آخِرَ مَرَّاتٍ")
        self.assertEqual(got["chunks"][0]["tr"], "āḫar marra")

    def test_its_marks_are_carried_onto_the_sentence_s_letters(self):
        self.assertEqual(G._carry_marks("أحضرت، لي كأسا!", "أَحْضَرَتْ لِي كَأْسًا"), "أَحْضَرَتْ، لِي كَأْسًا!")
        self.assertEqual(G._carry_marks("هذا", "هَٰذَا"), "هَذَا")                      # the dagger alif is not a mark here
        self.assertEqual(G._carry_marks("آخر", ""), "آخر")

    def test_off(self):
        self.addCleanup(setattr, G, "RULE_AR_DIACRITISER", G.RULE_AR_DIACRITISER)
        G.RULE_AR_DIACRITISER = False
        with mock.patch.object(G, "_vocalise", lambda code, s: "آخِرَ مَرَّةٍ"):
            self.assertEqual(self.line("آخر مرة", self.WORDS)["chunks"][0]["tr"], "āḫar marra")


class OtherSide(unittest.TestCase):
    """`other` (a0.8.7, found by `core`): the sentence's translations in Latin letters, for a name read from them.  A
    list of them gave an empty `tr` and no error: wordnames read it as a string, the line's fault was swallowed."""

    def seen(self, other, fail_with_other=False):
        got = []

        def windows(code, text, other, *a, **k):
            got.append(other)
            if other is not None and fail_with_other:
                raise TypeError("a name's guess broke")
            return [{"at": 0, "end": 3, "w": "دست", "sound": "dast", "gap": False}], {"analyzer": False}
        with mock.patch.object(G, "_windows", windows), mock.patch.object(G, "_installed", lambda *a: False):
            r = G.chunk_sounds("fa", "دست", other=other)
        return got, r["chunks"][0]["tr"]

    def test_a_list_is_joined(self):
        got, tr = self.seen(["Harry went.", "Harry ging."])
        self.assertEqual(got[0], "Harry went. Harry ging.")
        self.assertEqual(tr, "dast")

    def test_what_is_no_text_is_dropped(self):
        self.assertEqual(self.seen({"x": 1})[0][0], None)

    def test_a_fault_of_the_name_costs_the_name_only(self):
        got, tr = self.seen("Harry went.", fail_with_other=True)
        self.assertEqual((got, tr), (["Harry went.", None], "dast"))


class VowelsMended(unittest.TestCase):
    """a0.8.7, turn 4: the vowels, by cause (the written text, the list's Tehrani vowels, the classical ezafe)."""

    def test_mend_vowels(self):
        self.assertEqual(G.mend_vowels("čašm", "češm"), "češm")
        self.assertEqual(G.mend_vowels("mi-kašidam", "mi-kešidam"), "mi-kešidam")      # the hyphen kept
        self.assertEqual(G.mend_vowels("nazar-at", "nazaret"), "nazar-et")
        self.assertEqual(G.mend_vowels("mi-afta", "mi-ofte"), "mi-ofte")              # a run's last vowel
        self.assertEqual(G.mend_vowels("xod-aš", "xudaš"), "xod-aš")                  # a long vowel never taken
        self.assertEqual(G.mend_vowels("dastgā", "dastgāh"), "dastgā")                # the consonants differ

    def test_the_text_wins(self):
        for w, snd, want in (("چِشم", "čašm", "češm"), ("نَدِه", "na-dah", "na-de"), ("بِهتَرِه", "behtar-e", "behtar-e"),
                             ("دارِه", "dāra", "dāre")):
            it = {"w": w, "sound": snd}
            G._mend_by_text(it)
            self.assertEqual(it["sound"], want, w)

    def test_the_list_s_vowels(self):
        listed = {"sound": "kešid", "alts": [], "several": False, "stem": "", "source": {"name": "KaamelDict"}}
        with mock.patch("soundlist.listed", lambda code, word, *a, **k: listed):
            it = {"w": "کشید", "sound": "košid", "how": "most"}
            G._mend_by_list("fa", it)
            self.assertEqual(it["sound"], "kešid")
            it = {"w": "کشید", "sound": "košid", "how": "particle"}                    # a rule's choice: never
            G._mend_by_list("fa", it)
            self.assertEqual(it["sound"], "košid")
        listed = {"sound": "dostān", "alts": [], "several": False, "stem": "", "source": {}}
        with mock.patch("soundlist.listed", lambda code, word, *a, **k: listed):
            it = {"w": "دوستان", "sound": "dustān", "how": ""}                         # و written: u is long
            G._mend_by_list("fa", it)
            self.assertEqual(it["sound"], "dustān")
        listed = {"sound": "mikani", "alts": [], "several": False, "stem": "", "source": {}}
        with mock.patch("soundlist.listed", lambda code, word, *a, **k: listed):
            it = {"w": "می‌کنی", "sound": "mi-koni", "how": ""}                         # never o for a, nor the end
            G._mend_by_list("fa", it)
            self.assertEqual(it["sound"], "mi-koni")

    def test_the_classical_ezafe(self):
        it = {"w": "مثل", "sound": "misl-i-ye"}
        G._classical_ezafe(it)
        self.assertEqual(it["sound"], "mesl-e")
        it = {"w": "کتابی", "sound": "ketāb-i"}                                       # the word writes its ی
        G._classical_ezafe(it)
        self.assertEqual(it["sound"], "ketāb-i")

    def test_off(self):
        for r in ("RULE_TEXT_VOWELS_MEND", "RULE_LIST_VOWELS_MEND", "RULE_CLASSICAL_EZAFE"):
            self.addCleanup(setattr, G, r, getattr(G, r))
            setattr(G, r, False)
        it = {"w": "چِشم", "sound": "čašm"}
        G._mend_by_text(it)
        G._classical_ezafe(it)
        self.assertEqual(it["sound"], "čašm")


class TextVowelsFirst(unittest.TestCase):
    """a0.8.7: where the text writes its vowels, they are the first witness."""

    def test_they_read_a_word_no_source_has(self):
        it = {"w": "اِسلیتَرین", "sound": "", "gap": True}
        G._text_witness(it)
        self.assertEqual((it["sound"], it["gap"], it["source"]), ("eslitarin", False, "text"))
        self.assertEqual(G._level(it), G.LIKELY)

    def test_they_choose_among_the_lines_sounds(self):
        it = {"w": "چَپ", "sound": "čup", "how": "first", "alts": [{"sound": "čap", "pos": "adj"}]}
        G._text_witness(it)
        self.assertEqual((it["sound"], it["how"]), ("čap", "text"))

    def test_the_lines_ezafe_is_kept(self):
        it = {"w": "دَستِ", "sound": "dost-e", "how": "first", "alts": [{"sound": "dast", "pos": "noun"}]}
        G._text_witness(it)
        self.assertEqual(it["sound"], "dast-e")

    def test_never_against_a_closed_rule(self):
        it = {"w": "چَپ", "sound": "čup", "how": "particle", "alts": [{"sound": "čap", "pos": "adj"}]}
        G._text_witness(it)
        self.assertEqual(it["sound"], "čup")


class JapaneseRomaji(unittest.TestCase):
    """a0.8.7 (eval-b's first Japanese rows): Japanese requires tr and the line gave "" on every chunk.  The rōmaji
    is walked from the line's own kana by lib/lang/ja.romaji.json (modified Hepburn, as the edition writes it)."""

    def r(self, line):
        import translit
        import wordline
        return translit.romaji("ja", wordline.parse(line))

    def test_long_vowels_particles_and_the_copula(self):
        self.assertEqual(self.r("今日(きょう) は 天気(てんき) が いいです 。"), "kyō wa tenki ga ii desu.")
        self.assertEqual(self.r("東京(とうきょう) へ 行こう(いこう) 。"), "tōkyō e ikō.")
        self.assertEqual(self.r("コーヒー を 飲みたい(のみたい)"), "kōhī o nomitai")
        self.assertEqual(self.r("学校(がっこう) で は"), "gakkō de wa")

    def test_a_verb_s_own_u_is_never_long(self):
        self.assertEqual(self.r("思う(おもう)"), "omou")
        self.assertEqual(self.r("向こう(むこう) に"), "mukō ni")

    def test_small_tsu_and_n(self):
        self.assertEqual(self.r("ちょっと 待って(まって)"), "chotto matte")
        self.assertEqual(self.r("マッチ"), "matchi")
        self.assertEqual(self.r("全員(ぜんいん) 恋愛(れんあい) 観音(かんのん)"), "zen'in ren'ai kannon")

    def test_greeting_marks_and_a_kanji_with_no_reading(self):
        self.assertEqual(self.r("こんにちは"), "konnichiwa")
        self.assertEqual(self.r("「 先生(せんせい) 」 と 言う(いう)"), '"sensei" to iu')
        self.assertEqual(self.r("三度目 に"), "")          # a reading with a kanji in it is no reading

    @unittest.skipUnless(__import__("importlib").util.find_spec("sudachipy"), "no Japanese analyzer here")
    def test_the_line_writes_tr_and_the_ordinal_counter(self):
        got = G.chunk_sounds("ja", "三度目に聴きに行った。", ["三度目に聴きに", "行った。"])["chunks"]
        self.assertEqual([c["kana"] for c in got], ["さんどめにききに", "いった。"])
        self.assertEqual([c["tr"] for c in got], ["sandome ni kiki ni", "itta."])
        for text, kana, tr in (("最初の一発で", "さいしょのいっぱつで", "saisho no ippatsu de"),
                               ("どこかに一箇所、", "どこかにいっかしょ、", "doko ka ni ikkasho,")):
            one = G.chunk_sounds("ja", text)["chunks"][0]
            self.assertEqual((one["kana"], one["tr"]), (kana, tr))
        with mock.patch.object(G, "RULE_JA_ROMAJI", False):
            self.assertEqual(G.chunk_sounds("ja", "行った。")["chunks"][0]["tr"], "")


class HeadFromCharacters(unittest.TestCase):
    """a0.8.7, diag-b's Chinese report: 32,705 of zh.db's 170,140 word entries have no transliteration, so a vocabulary
    entry for such a word had no sound.  Where no row of the word has a reading, its head is said by its characters,
    each from its own entry: the reading the analyzer gives the word, else the character's commonest; 不 and 一 changed as the line changes them; marked composed (`how`).  Words written for
    this test; the dictionary is made here."""

    def setUp(self):
        import sqlite3
        self.db = sqlite3.connect(":memory:")
        self.db.execute("CREATE TABLE entry (id INTEGER, headword TEXT, translit TEXT, pos TEXT)")
        self.db.execute("CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT, roman TEXT)")
        rows = [(1, "銀", "yín", "character"), (2, "行", "xíng", "character"), (3, "行", "háng", "character"),
                (4, "行", "xíng", "character"), (5, "家", "jiā", "character"), (6, "銀行家", "", "noun"),
                (7, "不", "bù", "character"), (8, "見", "jiàn", "character"), (9, "人", "rén", "character"),
                (10, "不見人", "", "verb"), (11, "一", "yī", "character"), (12, "路", "lù", "character"),
                (13, "一路人", "", "noun"), (14, "西", "xī", "character"), (15, "安", "ān", "character"),
                (16, "西安人", "", "noun"), (17, "鑫", "", "character"), (18, "鑫行", "", "noun"),
                (19, "銀行", "yínháng", "noun"), (20, "長", "cháng", "character"), (21, "長", "zhǎng", "character"),
                (22, "長行", "", "noun"), (23, "銀人", "", "noun"), (24, "不銀行", "", "noun"), (25, "路人", "lùrén", "noun")]
        self.db.executemany("INSERT INTO entry VALUES (?, ?, ?, ?)", rows)
        self.db.executemany("INSERT INTO form VALUES (?, ?, ?, ?)", [
            ("银", 1, "another spelling", ""), ("银行家", 6, "Simplified-Chinese", ""), ("见", 8, "another spelling", ""),
            ("长", 20, "another spelling", "")])
        for name, value in (("_conn", lambda code: self.db), ("entry_of", lambda code, head: None)):
            p = mock.patch.object(lookup, name, value)
            p.start()
            self.addCleanup(p.stop)

    def test_an_entry_without_a_sound_is_said_by_its_characters(self):
        got = G.head_sound("zh", "銀行家", "yínhángjiā", "银行家")
        self.assertEqual((got, getattr(got, "how", "")), ("yínhángjiā", "composed"))
        self.assertEqual(G.head_sound("zh", "西安人", "", "西安人"), "xī'ānrén", "an apostrophe before a, o, e")

    def test_the_analyzer_s_reading_else_the_commonest(self):
        with mock.patch("words.zh_syllables", lambda s, R=None, dictionary=True: (["zhang3", "hang2"], [[]])):
            self.assertEqual(G.head_sound("zh", "長行", "", "长行"), "zhǎngháng", "both the analyzer's")
        with mock.patch("words.zh_syllables", lambda s, R=None, dictionary=True: (["zhang4", "heng2"], [[]])):
            self.assertEqual(G.head_sound("zh", "長行", "", "长行"), "zhànghéng", "the analyzer's, though no entry holds it")
        with mock.patch("words.zh_syllables", lambda s, R=None, dictionary=True: None):
            self.assertEqual(G.head_sound("zh", "長行", "", "长行"), "chángxíng",
                             "no analyzer: the character's first, then its commonest (xíng twice)")

    def test_a_neutral_tone_the_analyzer_says_is_the_word_s(self):
        with mock.patch("words.zh_syllables", lambda s, R=None, dictionary=True: (["yin2", "de"], [[]])):
            self.assertEqual(G.head_sound("zh", "銀人", "", "銀人"), "yínde", "no entry of 人 holds de")

    def test_bu_and_yi_change_as_the_line_changes_them(self):
        self.assertEqual(G.head_sound("zh", "不見人", "", "不见人"), "bújiànrén")
        self.assertEqual(G.head_sound("zh", "一路人", "", "一路人"), "yílùrén", "before 路人 lùrén, its own entry")
        self.assertEqual(G.head_sound("zh", "不銀行", "", "不银行"), "bùyínháng", "before a piece's own second tone")

    def test_a_piece_with_its_own_sounded_entry_before_its_characters(self):
        with mock.patch("words.zh_syllables", lambda s, R=None, dictionary=True: (["yin2", "xing2", "jia1"], [[]])):
            self.assertEqual(G.head_sound("zh", "銀行家", "", "银行家"), "yínhángjiā", "銀行 yínháng, not 行 xíng")

    def test_the_lemma_s_own_characters_where_the_word_is_another(self):
        self.assertEqual(G.head_sound("zh", "一路人", "", "不见人"), "", "不见人 is no spelling of 一路人: not its sound")
        self.assertEqual(G.head_sound("zh", "一路人", "", ""), "yílùrén", "no text word: the lemma's own")

    def test_never_a_guess_and_never_over_the_dictionary_s_own(self):
        self.assertEqual(G.head_sound("zh", "鑫行", "", "鑫行"), "", "a character with no sound: no composed head")
        got = G.head_sound("zh", "銀行", "yínháng", "银行")
        self.assertEqual((got, getattr(got, "how", "")), ("yínháng", ""), "the entry's own sound, unmarked")
        with mock.patch.object(G, "RULE_HEAD_FROM_CHARACTERS", False, create=True):
            self.assertEqual(G.head_sound("zh", "銀行家", "", "银行家"), "")

    def test_only_a_language_whose_rules_say_a_character_is_one_syllable(self):
        self.assertEqual(G.head_sound("ja", "銀人", "", "銀人"), "", "Japanese readings do not compose per character")
        self.assertEqual(G.head_sound("zh", "銀人", "", "銀人"), "yínrén")
