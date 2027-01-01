# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.3, the fixes of the Words evaluation (TODOs/PROMPT-a0.8.3-words-fixes.md), lane 1: the build.  One class
per entry of the evaluation's fixes.md, named by its key, each at the rule it changes, on a corpus and a dictionary
made here (tests/test_wordpack.py's Tree); nothing is downloaded.

    python3 -m unittest tests.test_words_fixes_build
"""
import contextlib
import json
import os
import sys
import unittest
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
from test_wordpack import CANE, FILLER_IT, ITALIAN_DICT, PIANO_PLAN, Tree   # noqa: E402
from test_outside_pack import COVOST_CREDIT, GV_CREDIT, TATOEBA_FORNO, add_outside   # noqa: E402
import wordpack      # noqa: E402

PARSEH_TIER = "full"   # PROVISIONAL (the coordinator, 2026-12-25): past the gate's minutes, at the runner's 900 s
                       # under load ~30 while every test passed; the quiet run's time confirms or returns it
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

GV_COLL = ("globalvoices", 2, "Global Voices", "CC BY 3.0", "pairs", {"name": "Global Voices",
                                                                       "licence": "CC BY 3.0"})
COVOST_COLL = ("covost", 0, "CoVoST 2", "CC0", "pairs", COVOST_CREDIT)


class Built(Tree):
    def setUp(self):
        super().setUp()
        net = patch("urllib.request.urlopen", side_effect=OSError("no network in this test"))
        net.start()
        self.addCleanup(net.stop)

    def outside(self, xpairs, tatoeba=TATOEBA_FORNO, colls=(GV_COLL, COVOST_COLL), code="it", gloss="en",
                filler=FILLER_IT):
        self.corpus(code, gloss, list(tatoeba) + list(filler), solos=[])
        add_outside(code, gloss, xpairs, colls)

    def refs(self, key, **kw):
        return [s["ref"] for s in self.sents(self.build(**kw), key)]


class Unquote(Built):
    """fixes.md 22 unquote: a CoVoST field the corpus kept wrapped in quotation marks is unquoted in the pack."""

    @patch.object(wordpack, "RULE_NO_MEANING_FEW", False)   # (fixes.md 28: its words have no meaning and few sentences)
    def test_a_quoted_field_in_a_corpus_fetched_before_is_unquoted(self):
        self.outside([("La nonna dice: il forno è caldo, sì.", '"Grandma says ""the oven is hot"", yes."',
                       "covost", 0, "covost:it_en:q1", None, 0)], tatoeba=TATOEBA_FORNO[:1])
        got = {s["ref"]: s for s in self.sents(self.build(), "forno")}
        self.assertEqual(got["covost:it_en:q1"]["dst"], 'Grandma says "the oven is hot", yes.')


class GlobalVoicesCut(Built):
    """fixes.md 20 gv-cut: a Global Voices pair that ends in a colon or a comma is ranked last (RULE_GV_CUT), taken
    only while the word has fewer than three sentences; the split apostrophe is closed."""
    # (the other rules that rank or leave out off: the fixture's words have no meaning of their own and few
    # sentences, which fixes.md 28 leaves out, and this class measures its own rule alone)
    ISOLATE = ('RULE_NO_MEANING_FEW', 'RULE_LEVEL1_LENGTH')

    def setUp(self):
        super().setUp()
        for name in self.ISOLATE:
            p = patch.object(wordpack, name, False)
            p.start()
            self.addCleanup(p.stop)

    CUT = ("Il forno della casa nuova è grande e dice:", "The oven of the new house is big and says:")

    def test_ranked_last_while_the_word_has_three(self):
        self.outside([self.CUT + ("globalvoices", 2, "globalvoices:a:1", GV_CREDIT, 0)])
        self.assertNotIn("globalvoices:a:1", self.refs("forno"))
        with patch.object(wordpack, "RULE_GV_CUT", False):
            self.assertIn("globalvoices:a:1", self.refs("forno"))

    def test_kept_for_a_word_it_would_leave_short_of_three(self):
        self.outside([self.CUT + ("globalvoices", 2, "globalvoices:a:1", GV_CREDIT, 0)], tatoeba=TATOEBA_FORNO[:1])
        self.assertIn("globalvoices:a:1", self.refs("forno"))

    def test_the_split_apostrophe_is_closed(self):
        from outside import globalvoices
        self.assertEqual(globalvoices.close_apostrophe("It didn’ t last for Syria’ s sake"),
                         "It didn’t last for Syria’s sake")
        self.assertEqual(globalvoices.close_apostrophe("dicendo ‘mondo’ sto"), "dicendo ‘mondo’ sto")
        self.assertTrue(globalvoices.cut_off("他的故事也没有被拍成好莱坞电影（当然，"))
        self.assertTrue(globalvoices.cut_off('He said: "'))
        self.assertFalse(globalvoices.cut_off("He said."))
        self.outside([("Il forno di mia nonna non è caldo oggi.", "Grandma’ s oven isn’ t hot today.",
                       "globalvoices", 2, "globalvoices:a:2", GV_CREDIT, 0)], tatoeba=TATOEBA_FORNO[:1])
        got = {s["ref"]: s for s in self.sents(self.build(), "forno")}
        self.assertEqual(got["globalvoices:a:2"]["dst"], "Grandma’s oven isn’t hot today.")

    def test_an_english_sentence_is_read_again_and_no_piece_of_a_contraction_is_a_word(self):
        filler = [(d, s) for s, d in FILLER_IT]
        tat = [("The old oven isn't hot now.", "Il vecchio forno non è caldo ora."),
               ("My mother's oven is very old.", "Il forno di mia madre è molto vecchio."),
               ("The oven is in the kitchen.", "Il forno è in cucina.")]
        self.outside([("Grandma’ s oven isn’ t hot today at all.", "Il forno della nonna non è caldo oggi.",
                       "globalvoices", 2, "globalvoices:e:1", GV_CREDIT, 0)], tatoeba=tat, code="en", gloss="it",
                     filler=filler)
        c = self.build("en", "it")
        self.assertIsNone(c.execute("SELECT 1 FROM word WHERE key = 'isn'").fetchone())
        srcs = [r[0] for r in c.execute("SELECT src FROM sent WHERE ref = 'globalvoices:e:1'")]
        self.assertTrue(srcs and all(s == "Grandma’s oven isn’t hot today at all." for s in srcs), srcs)



class DatedExamples(Built):
    """fixes.md 23 dated-examples: an example dated before 1900 is ranked last (RULE_DATED_EXAMPLES); Wiktionary's
    placeholder is no translation (getdict.placeholder), here and in a dictionary built before."""
    # (the other rules that rank or leave out off: the fixture's words have no meaning of their own and few
    # sentences, which fixes.md 28 leaves out, and this class measures its own rule alone)
    ISOLATE = ('RULE_NO_MEANING_FEW', 'RULE_EXAMPLE_LEVEL')

    def setUp(self):
        super().setUp()
        for name in self.ISOLATE:
            p = patch.object(wordpack, name, False)
            p.start()
            self.addCleanup(p.stop)

    EX = [(1, 0, "Il mio cane corre sempre dietro ai gatti.", "My dog always runs after cats.",
           "1321, Dante Alighieri, La divina commedia"),
          (1, 0, "Il cane del nonno dorme vicino al fuoco.", "(please add an English translation of this quotation)",
           "2001, Someone, A novel"),
          (1, 0, "Quel cane nero abbaia a tutti i passanti.", "That black dog barks at everyone passing.",
           "2010, Someone, A newspaper")]

    def refs_of(self, tatoeba, **kw):
        self.corpus("it", "en", PIANO_PLAN + FILLER_IT + list(tatoeba))
        self.dictionary("it", ITALIAN_DICT, examples=self.EX)
        return self.refs("cane", **kw)

    def test_the_date_and_the_placeholder_are_read(self):
        import getdict
        self.assertTrue(getdict.dated("1321, Dante Alighieri"))
        self.assertTrue(getdict.dated("The Analects of Confucius, c. 475 – 221 BCE"))
        self.assertTrue(getdict.dated("c. 1260s, Rumi"))
        self.assertFalse(getdict.dated("2010, Der Spiegel"))
        self.assertFalse(getdict.dated("Justice Bao"))                   # no date: not refused (Cantonese's)
        self.assertTrue(getdict.placeholder("(please add an English translation of this example)"))
        o = {"senses": [{"glosses": ["dog"], "examples": [
            {"text": "Il cane dorme.", "english": "(please add an English translation of this example)"},
            {"text": "Il cane abbaia.", "english": "The dog barks."}]}]}
        ex, _top = getdict._sense_extras(o, [("dog", "")])
        self.assertEqual([e[1] for e in ex], ["Il cane abbaia."])

    def test_ranked_last_while_the_word_has_three_and_the_placeholder_never_used(self):
        refs = self.refs_of(CANE)
        self.assertNotIn("wiktionary:cane:0:0", refs, refs)              # dated, and the word has three
        self.assertNotIn("wiktionary:cane:0:1", refs, refs)              # the placeholder
        self.assertIn("wiktionary:cane:0:2", refs, refs)                 # refs never move
        with patch.object(wordpack, "RULE_DATED_EXAMPLES", False):
            self.assertIn("wiktionary:cane:0:0", self.refs("cane"))

    def test_kept_for_a_word_it_would_leave_short_of_three(self):
        refs = self.refs_of(CANE[:1])
        self.assertIn("wiktionary:cane:0:0", refs, refs)
        self.assertNotIn("wiktionary:cane:0:1", refs, refs)



class Credits(Built):
    """fixes.md 11 credits (a) and (b): CoVoST's credit the right way round for the half whose studied side is its
    translation; a Global Voices original no longer credited with the other side's translator."""
    # (the other rules that rank or leave out off: the fixture's words have no meaning of their own and few
    # sentences, which fixes.md 28 leaves out, and this class measures its own rule alone)
    ISOLATE = ('RULE_NO_MEANING_FEW',)

    def setUp(self):
        super().setUp()
        for name in self.ISOLATE:
            p = patch.object(wordpack, name, False)
            p.start()
            self.addCleanup(p.stop)


    def test_covost_says_which_side_is_its_translation(self):
        import outside
        from outside import covost
        self.assertTrue(covost.studied_is_translation("fa", "en", "covost:en_fa:common_voice_en_1"))
        self.assertFalse(covost.studied_is_translation("fa", "en", "covost:fa_en:common_voice_fa_1"))
        self.assertTrue(covost.studied_is_translation("en", "fa", "covost:fa_en:common_voice_fa_1"))
        rows = {"ca_en": [], "en_ca": [{"file": "common_voice_en_9.mp3", "sentence": "I like tea.",
                                        "translation": "M'agrada el te."}]}
        own = {"ca_en": {}, "en_ca": {"common_voice_en_9.mp3": "M'agrada el te."}}
        got = list(covost.pairs("ca", "en", lambda cfg: iter(rows[cfg]), lambda cfg: own[cfg]))
        self.assertEqual(outside.origin_fields(got[0].credit)["credit"], outside.COVOST_CREDIT_TRANSLATED)
        # and in the pack, from a corpus whose collection row holds the old credit for every row
        self.outside([("La nonna mette la torta nel forno caldo.", "Grandma puts the cake in the hot oven.",
                       "covost", 0, "covost:en_it:x1", None, 0),
                      ("Il forno della cucina è sempre caldo.", "The kitchen oven is always hot.",
                       "covost", 0, "covost:it_en:x2", None, 0)], tatoeba=TATOEBA_FORNO[:1])
        with patch("outside.covost.configs", lambda c, g: [("it_en", "sentence"), ("en_it", "translation")]):
            got = {s["ref"]: json.loads(s["origin"]) for s in self.sents(self.build(), "forno")}
        self.assertEqual(got["covost:en_it:x1"]["credit"], outside.COVOST_CREDIT_TRANSLATED)
        self.assertEqual(got["covost:it_en:x2"]["credit"], outside.COVOST_CREDIT)

    def test_a_global_voices_original_names_no_translator(self):
        from outside import globalvoices
        old = ("“Il forno”, by Cy, translated by Di — “The oven”, by Cy, translated by Di; Global Voices, CC BY 3.0")
        self.assertEqual(globalvoices.mend_credit(old),
                         "“Il forno”, by Cy — “The oven”, by Cy, translated by Di; Global Voices, CC BY 3.0")
        right = "“Il forno”, by Cy, translated by Di — “The oven”, by Cy; Global Voices, CC BY 3.0"
        self.assertEqual(globalvoices.mend_credit(right), right)
        cred = {"name": "Global Voices", "credit": old, "licence": "CC BY 3.0"}
        self.outside([("Il forno della cucina è sempre caldo.", "The kitchen oven is always hot.",
                       "globalvoices", 2, "globalvoices:a:1", cred, 0)], tatoeba=TATOEBA_FORNO[:1])
        got = {s["ref"]: json.loads(s["origin"]) for s in self.sents(self.build(), "forno")}
        self.assertNotIn("Cy, translated by Di —", got["globalvoices:a:1"]["credit"])
        # and the reader no longer writes it: the translator of this side only
        story = '<text><TITLE><s id="t"><w>T</w></s></TITLE><AUTHOR name="Cy"/><P><s id="1"><w>Ciao</w></s></P></text>'
        other = ('<text><TITLE><s id="t"><w>T</w></s></TITLE><AUTHOR name="Cy"/><TRANSLATOR name="Di"/>'
                 '<P><s id="1"><w>Hello</w></s></P></text>')
        docs = {"it": {"it/a.xml.gz": globalvoices.story(story.encode())},
                "en": {"en/a.xml.gz": globalvoices.story(other.encode())}}
        links = ('<cesAlign><linkGrp fromDoc="en/a.xml.gz" toDoc="it/a.xml.gz"><link xtargets="1;1"/>'
                 '</linkGrp></cesAlign>').encode()
        got = globalvoices.candidates("it", "en", links, lambda lang, names: docs.get(lang, {}))
        self.assertEqual((got[0][3]["translator"], got[0][3]["translator_other"]), ("", "Di"))



class CovostRank(Built):
    """fixes.md 2 covost-rank: the half of CoVoST whose studied side is its translation is a group of its own, after
    Global Voices (RULE_COVOST_RANK); the other half stays level with Tatoeba's."""

    def test_the_translated_half_comes_after_everything_written_in_the_language(self):
        import corpus
        gv = ("Oggi il forno è molto caldo e bello.", "Today the oven is very hot and nice.")
        self.outside([gv + ("globalvoices", 2, "globalvoices:a:1", GV_CREDIT, 0),
                      ("La nonna mette la torta nel forno caldo.", "Grandma puts the cake in the hot oven.",
                       "covost", 0, "covost:en_it:x1", None, 0),
                      ("Il forno della cucina è sempre caldo.", "The kitchen oven is always hot.",
                       "covost", 0, "covost:it_en:x2", None, 0)], tatoeba=TATOEBA_FORNO[:1])
        cfg = patch("outside.covost.configs", lambda c, g: [("it_en", "sentence"), ("en_it", "translation")])
        with cfg:
            got = self.sents(self.build(), "forno")
        refs = [s["ref"] for s in got]
        self.assertLess(refs.index("covost:it_en:x2"), refs.index("globalvoices:a:1"), refs)
        self.assertLess(refs.index("globalvoices:a:1"), refs.index("covost:en_it:x1"), refs)
        groups = {s["ref"]: json.loads(s["origin"]).get("group") for s in got}
        self.assertEqual((groups["covost:en_it:x1"], groups["covost:it_en:x2"]),
                         (corpus.COVOST_TRANSLATED_GROUP, 0))
        with cfg, patch.object(wordpack, "RULE_COVOST_RANK", False):
            refs = self.refs("forno")
        self.assertLess(refs.index("covost:en_it:x1"), refs.index("globalvoices:a:1"), refs)



class CompoundVerb(unittest.TestCase):
    """fixes.md 10 compound-verb: an aligned phrase that is a verb of two words in the gloss language keeps both
    (wordpack aligned_for, gloss_verb): English for Persian speakers' climb is بالا رفتن, not بالا "up"."""

    class Gx:
        def __init__(self, english, closed):
            self.english, self._closed = english, frozenset(closed)

        def noise(self):
            return frozenset()

        def closed(self):
            return self._closed

        def tokens(self, text):
            return [(w, w.lower()) for w in text.split()]

    class Model:
        def __init__(self, links):
            self.links = links

        def align(self, src, dst):
            return self.links

    def builder(self, gloss, closed, forms, links):
        import sqlite3
        import tempfile
        import wordsense
        from test_wordpack import make_dict
        td = tempfile.mkdtemp(prefix="words-fixes-cv-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(__import__("shutil").rmtree, td, True)
        make_dict(os.path.join(td, "g.db"), [(i + 1, head, "verb", "x", fs) for i, (head, fs) in enumerate(forms)])
        b = object.__new__(wordpack._Builder)
        b.model, b.al, b.ws = self.Model(links), {}, wordsense
        b.gx, b.form_key = self.Gx(gloss == "en", closed), {}
        b._gdict = sqlite3.connect(os.path.join(td, "g.db"))
        self.addCleanup(b._gdict.close)
        return b

    def test_the_light_verb_stays_and_the_dictionary_writes_the_verb(self):
        dst = "از آن بالا بروید و بخوابید"
        toks = [(w, w) for w in dst.split()]
        b = self.builder("fa", {"از", "آن", "بروید", "و"}, [("رفتن", ["بروید", "رفت"])], [(0, 2), (0, 3)])
        s = {"pid": 1, "dst": dst}
        b.al[1] = (["climb", "into", "it"], toks)
        w = type("W", (), {"multi": 0, "key": "climb"})()
        keys, phrases, written = b.aligned_for(s, w)
        self.assertEqual(phrases, {"بالا بروید"})
        self.assertEqual(written["بالا بروید"], "بالا بروید")
        # where the dictionary's table holds the compound verb, it is the meaning as the dictionary writes it
        b = self.builder("fa", {"از", "آن", "بروید", "و"}, [("رفتن", ["بروید"]), ("بالا رفتن", ["بالا بروید"])],
                         [(0, 2), (0, 3)])
        b.al[1] = (["climb", "into", "it"], toks)
        keys, phrases, written = b.aligned_for(s, w)
        # (keyed by the dictionary's verb, every form of it one meaning; highlighted as the sentence writes it)
        self.assertEqual((phrases, written["بالا رفتن"]), ({"بالا رفتن"}, "بالا بروید"))
        with patch.object(wordpack, "RULE_COMPOUND_VERB", False):
            b = self.builder("fa", {"از", "آن", "بروید", "و"}, [("رفتن", ["بروید"])], [(0, 2), (0, 3)])
            b.al[1] = (["climb", "into", "it"], toks)
            self.assertEqual(b.aligned_for(s, w)[1], frozenset())          # a0.8.2: بالا alone

    def test_an_english_particle_verb_is_the_dictionarys(self):
        dst = "He gave up smoking"
        b = self.builder("en", {"he", "up"}, [("give up", ["gave up", "gives up"])], [(0, 1), (0, 2)])
        b.al[1] = (["aufgeben"], [(x, x.lower()) for x in dst.split()])
        w = type("W", (), {"multi": 0, "key": "aufgeben"})()
        _k, phrases, written = b.aligned_for({"pid": 1, "dst": dst}, w)
        self.assertEqual((phrases, written.get("give up")), ({"give up"}, "gave up"))
        # and an English auxiliary is still no part of a phrase
        b = self.builder("en", {"very", "is"}, [("be", ["is"])], [(0, 1), (0, 2)])
        dst = "very tired is"
        b.al[1] = (["aufgeben"], [(x, x.lower()) for x in dst.split()])
        self.assertEqual(b.aligned_for({"pid": 1, "dst": dst}, w)[1], frozenset())



class Sorter(unittest.TestCase):
    """fixes.md 1 sorter: (A) a sentence whose highlighted word is not its meaning's own, (B) a meaning only the
    sentences gave, (C) a meaning that is one of the gloss language's commonest words -- each on its constant; a
    sentence touched is kept, unsorted."""

    class Gx:
        english = True

        def noise(self):
            return frozenset(("the", "a"))

        def stop(self):
            return frozenset(("the", "a", "out", "of"))

        def fold(self, w):
            return w.lower()

        def tokens(self, text):
            return [(w, w.lower()) for w in text.split()]

    def sort(self, **rules):
        import wordsense
        T = wordsense.Translation
        trs = [T("make", 0), T("joy", 1), T("money", -1), T("out", 2)]
        cands = [{"dst": "I make bread", "trans": "make", "hit": "make"},
                 {"dst": "I do my bed", "trans": "make", "hit": "do"},          # (A) another word stood for it
                 {"dst": "They want joy", "trans": "joy", "hit": "joy"},
                 {"dst": "pocket money", "trans": "money", "hit": "money"},     # (B) only the sentences gave it
                 {"dst": "come out", "trans": "out", "hit": "out"}]             # (C) a commonest word
        import contextlib
        with patch.multiple(wordsense, **rules) if rules else contextlib.nullcontext():
            kept = wordsense.strict_sort(cands, trs, self.Gx())
        return [t.trans for t in kept], [(c["trans"], c["hit"]) for c in cands]

    def test_each_rule_and_its_constant(self):
        # (B on: the rule as built, off by default since 2026-12-11)
        kept, sents = self.sort(RULE_SORT_DICTIONARY_ONLY=True)
        self.assertEqual(kept, ["make", "joy"])
        self.assertEqual(sents, [("make", "make"), ("", ""), ("joy", "joy"), ("", ""), ("", "")])
        self.assertEqual(len(sents), 5, "a sentence touched is kept")
        kept, sents = self.sort(RULE_SORT_HIGHLIGHT=False, RULE_SORT_DICTIONARY_ONLY=False, RULE_SORT_NOT_COMMON=False)
        self.assertEqual((kept, sents[1]), (["make", "joy", "money", "out"], ("make", "do")))
        self.assertEqual(self.sort(RULE_SORT_HIGHLIGHT=False)[1][1], ("make", "do"))
        self.assertIn("money", self.sort(RULE_SORT_DICTIONARY_ONLY=False)[0])
        self.assertIn("out", self.sort(RULE_SORT_NOT_COMMON=False, RULE_SORT_DICTIONARY_ONLY=True)[0])

    def test_b_is_off_by_default_and_a_and_c_stay_on(self):
        # The owner's decision of 2026-12-11: a word whose dictionary names a meaning the sentences have (make, joy)
        # keeps the meaning only the sentences gave (money), and its sentence stays filed under it
        import wordsense
        self.assertFalse(wordsense.RULE_SORT_DICTIONARY_ONLY)
        self.assertTrue(wordsense.RULE_SORT_HIGHLIGHT and wordsense.RULE_SORT_NOT_COMMON)
        kept, sents = self.sort()
        self.assertEqual(kept, ["make", "joy", "money"])
        self.assertEqual(sents, [("make", "make"), ("", ""), ("joy", "joy"), ("money", "money"), ("", "")])

    def test_a_compound_verb_is_its_own_word_and_a_gloss_with_no_stemmer_keeps_its_ending(self):
        import wordsense
        gx = self.Gx()
        gx.english = False
        self.assertTrue(wordsense.own_hit("بالا رفتن", "بالا بروید", gx, lambda h: "بالا رفتن"))
        self.assertFalse(wordsense.own_hit("بالا رفتن", "بالا بروید", gx))
        self.assertTrue(wordsense.own_hit("riempire", "riempi", gx))



class SorterBuilt(Built):
    def test_the_build_keeps_a_touched_sentence_unsorted(self):
        # (B) on a built pack: the dictionary names piano "plan" and not "floor"; the meaning only the sentences
        # gave (floor) is not kept, and its sentences stay, unsorted.  A word whose dictionary names no meaning
        # the sentences have is not touched (as the dry run measured B)
        import wordsense
        from test_wordpack import PIANO_FLOOR
        self.corpus("it", "en", PIANO_PLAN + PIANO_FLOOR + FILLER_IT)
        self.dictionary("it", [d for d in ITALIAN_DICT if d[1] != "piano"] + [(4, "piano", "noun", "plan, project", ["piani"])])
        c = self.build()
        before = {s["src"]: s["trans"] for s in self.sents(c, "piano")}
        rows = {t for (t,) in c.execute("SELECT trans FROM trans WHERE key = 'piano'")}
        self.assertIn("floor", rows, "B is off by default: the meaning only the sentences gave stays")
        self.assertIn("floor", set(before.values()))
        with patch.object(wordsense, "RULE_SORT_DICTIONARY_ONLY", True):
            c = self.build()
            after = {s["src"]: s["trans"] for s in self.sents(c, "piano")}
            self.assertEqual(set(after), set(before))
            self.assertEqual({t for t in after.values()} - {""}, {"plan"})
            self.assertNotIn("floor", {t for (t,) in c.execute("SELECT trans FROM trans WHERE key = 'piano'")})
            # no dictionary: B touches nothing
            self.tearDown()
            self.setUp()
            self.corpus("it", "en", PIANO_PLAN + PIANO_FLOOR + FILLER_IT)
            self.assertIn("floor", {s["trans"] for s in self.sents(self.build(), "piano")})

    def test_progress_survives_the_meanings_that_come_back(self):
        # A store written against a pack assembled with B on (piano's "floor" sentences unsorted, the word one unit),
        # opened against the pack assembled with B off (floor is a meaning again, and the word splits): no card is
        # orphaned or doubled, the parts inherit the word's state, the history and its refs stay
        import wordsense
        import wordstore
        from datetime import datetime, timedelta, timezone
        from test_wordpack import PIANO_FLOOR
        now = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc)
        self.corpus("it", "en", PIANO_PLAN + PIANO_FLOOR + FILLER_IT)
        self.dictionary("it", [d for d in ITALIAN_DICT if d[1] != "piano"] + [(4, "piano", "noun", "plan, project", ["piani"])])
        wordstore._SCHED.clear()
        wordstore._PACKS.clear()
        with patch.object(wordsense, "RULE_SORT_DICTIONARY_ONLY", True):
            c = self.build()
            floor_refs = [s["ref"] for s in self.sents(c, "piano") if s["src"] in dict(PIANO_FLOOR)]
            self.assertTrue(floor_refs)
            self.assertEqual({s["trans"] for s in self.sents(c, "piano") if s["ref"] in floor_refs}, {""})
            c.close()
        wordstore.answer("it", "en", "piano", {"form": 1, "result": "right", "ref": floor_refs[0]}, now)
        wordstore.answer("it", "en", "piano", {"form": 1, "result": "right", "ref": floor_refs[1]},
                         now + timedelta(days=2))
        d = wordstore.pair_dir("it", "en")
        before = wordstore._read_sched(d, "piano")
        # the pack assembled again with B off (its default)
        c = self.build()
        self.assertEqual({s["trans"] for s in self.sents(c, "piano") if s["ref"] in floor_refs}, {"floor"})
        c.close()
        wordstore._SCHED.clear()
        wordstore._PACKS.clear()
        later = now + timedelta(days=30)
        wordstore.answer("it", "en", "piano", {"form": 1, "result": "right", "ref": floor_refs[2]}, later)
        page = wordstore.word_page("it", "en", "piano")
        scheds = {k: v for k, v in wordstore._schedules(d).items() if k.split("|")[0] == "piano"}
        active = {k: v for k, v in scheds.items() if not v.get("retired")}
        trans = {v.get("trans", "") for v in active.values()}
        self.assertEqual(len(trans), len(active), "two live cards for one meaning: %s" % sorted(active))
        self.assertTrue(before["state"])
        if "piano" in active:
            self.assertEqual(set(active), {"piano"})
        else:
            self.assertEqual(scheds["piano"].get("retired"), "split")
            self.assertEqual({k for k in active}, {"piano|plan", "piano|floor"})
        self.assertEqual([h["ref"] for h in scheds["piano"]["history"]][:2], floor_refs[:2])
        self.assertIn(floor_refs[2], [h["ref"] for v in scheds.values() for h in v.get("history") or []])
        self.assertTrue(page["units"])



class InterjectionFallback(Built):
    """fixes.md 21 interjection-fallback: an interjection left out leaves its form under the other word it is a form
    of (RULE_INTERJECTION_FALLBACK), never a name's or an abbreviation's."""
    DICT = ITALIAN_DICT + [(9, "dai", "intj", "come on!", []), (10, "dare", "verb", "to give", ["dai"]),
                           (11, "eh", "intj", "eh?", []), (12, "EH", "abbrev", "a road sign", ["eh"])]
    ROWS = [("Dai, vieni con noi al mare oggi!", "Come on, come with us to the sea today!"),
            ("Dai il libro a tuo fratello adesso.", "Give the book to your brother now."),
            ("Tu dai sempre una mano agli amici.", "You always give a hand to your friends."),
            ("Eh, non lo so davvero, amico mio.", "Eh, I really don't know, my friend."),
            ("Eh, che cosa hai detto prima?", "Eh, what did you say before?"),
            ("Mio padre dà il pane al cane.", "My father gives the bread to the dog.")]

    def form_of(self, form, **kw):
        self.corpus("it", "en", self.ROWS + FILLER_IT)
        self.dictionary("it", self.DICT)
        r = self.build(**kw).execute("SELECT key FROM form WHERE form = ?", (form,)).fetchone()
        return r[0] if r else None

    def test_the_form_stays_the_other_words(self):
        self.assertEqual(self.form_of("dai"), "dare")
        with patch.object(wordpack, "RULE_INTERJECTION_FALLBACK", False):
            self.assertIsNone(self.form_of("dai"))

    def test_never_an_abbreviations(self):
        self.assertIsNone(self.form_of("eh"))



class Helps(Tree):
    """fixes.md 17 helps: on a sentence with no translation only its one harder word is helped (RULE_SOLO_ONE_HELP),
    and never a form with a capital in mid-sentence nor a word of a closed class."""

    def tearDown(self):
        wordpack.TRACE = None
        super().tearDown()

    def helps(self, ref, **kw):
        from test_wordpack import Solo
        c = Solo.build_solo(self, **kw)
        s = next(s for s in self.sents(c, "forno") if s["ref"] == ref)
        return {s["src"][h["at"]:h["at"] + h["len"]]: h["gloss"] for h in json.loads(s["help"] or "[]")}

    def test_one_harder_word_not_every_word(self):
        self.assertEqual(self.helps("solo:7002"), {"Metto": "to put"})    # the harder word only, not torta
        self.assertEqual(self.helps("solo:7001"), {})                     # nonna, vecchio: none is harder

    def test_no_capital_in_mid_sentence_and_no_closed_class(self):
        import types
        b = object.__new__(wordpack._Builder)
        b.words = {"la": types.SimpleNamespace(pos="det"), "torta": types.SimpleNamespace(pos="noun")}
        src = "Ieri Tom ha messo la torta nel forno. Metto"
        self.assertTrue(b.no_help_here(src, {"at": src.index("Tom"), "key": "tom"}))
        self.assertTrue(b.no_help_here(src, {"at": src.index("la "), "key": "la"}))
        self.assertFalse(b.no_help_here(src, {"at": src.index("torta"), "key": "torta"}))
        self.assertFalse(b.no_help_here(src, {"at": src.index("Metto"), "key": "mettere"}))  # after a full stop
        self.assertFalse(b.no_help_here("Metto la torta.", {"at": 0, "key": "mettere"}))



class Level1Length(Built):
    """fixes.md 9 level1-length: at level 1 a sentence of more than eight different words is ranked last
    (RULE_LEVEL1_LENGTH, LEVEL1_MAX_WORDS), and a dictionary example is held to its word's level
    (RULE_EXAMPLE_LEVEL); a word they would leave with fewer than three keeps them."""
    # (the other rules that rank or leave out off: the fixture's words have no meaning of their own and few
    # sentences, which fixes.md 28 leaves out, and this class measures its own rule alone)
    ISOLATE = ('RULE_NO_MEANING_FEW',)

    def setUp(self):
        super().setUp()
        for name in self.ISOLATE:
            p = patch.object(wordpack, name, False)
            p.start()
            self.addCleanup(p.stop)

    SHORT = [("Il forno è caldo oggi.", "The oven is hot today."),
             ("Il forno è molto vecchio.", "The oven is very old."),
             ("Apri il forno adesso, per favore.", "Open the oven now, please.")]
    LONG = [("Mia madre ha messo la torta di mele nel forno caldo stamattina.",
             "My mother put the apple cake in the hot oven this morning.")]

    def test_ranked_last_at_level_1(self):
        self.corpus("it", "en", self.SHORT + self.LONG + FILLER_IT)
        c = self.build()
        self.assertEqual(c.execute("SELECT level FROM word WHERE key = 'forno'").fetchone()[0], 1)
        srcs = [s["src"] for s in self.sents(c, "forno")]
        self.assertNotIn(self.LONG[0][0], srcs)
        with patch.object(wordpack, "RULE_LEVEL1_LENGTH", False):
            self.assertIn(self.LONG[0][0], [s["src"] for s in self.sents(self.build(), "forno")])
        with patch.object(wordpack, "LEVEL1_MAX_WORDS", 12):
            self.assertIn(self.LONG[0][0], [s["src"] for s in self.sents(self.build(), "forno")])

    def test_kept_for_a_word_it_would_leave_short_of_three(self):
        self.corpus("it", "en", self.SHORT[:1] + self.LONG + FILLER_IT)
        self.assertIn(self.LONG[0][0], [s["src"] for s in self.sents(self.build(), "forno")])

    def test_the_limit_is_the_languages_own(self):
        """Japanese prefers nine words and more (lens), and level 1 took eight at most: no sentence fitted both, and its
        commonest words had three each (a0.8.11, RULE_LEVEL1_OWN_LENGTH)."""
        import types
        b = object.__new__(wordpack._Builder)
        w = types.SimpleNamespace(level=1, forms={"本"})
        said = {}
        for shortest in (5, 6, 7, 9):
            b.lens = {"min": shortest}
            said[shortest] = [n for n in range(5, 15) if not b.too_hard({"source": 1, "n": n}, w)][-1]
        self.assertEqual(said, {5: 8, 6: 8, 7: 9, 9: 11})

    def test_an_example_is_held_to_its_words_level(self):
        import types
        b = object.__new__(wordpack._Builder)
        b.flevel = {"cane": 1, "rarissimo": 5, "arcaico": 6, "il": 1}
        w = types.SimpleNamespace(level=1, forms={"cane"})
        ex = {"source": wordpack.SOURCE_EXAMPLE, "n": 4, "words": ["il", "cane", "rarissimo", "arcaico"]}
        self.assertEqual(b.too_hard(ex, w), "example-level")
        self.assertEqual(b.too_hard(dict(ex, words=["il", "cane", "rarissimo"]), w), "")   # one harder: glossed
        with patch.object(wordpack, "RULE_EXAMPLE_LEVEL", False):
            self.assertEqual(b.too_hard(ex, w), "")
        self.assertEqual(b.too_hard({"source": 3, "n": 20}, w), "")                       # the learner's own text



class PictureMatch(Tree):
    """fixes.md 6 picture-match: E, F, G, I and J, each on its constant (pictograms_of)."""
    ROWS = [("Il mio cane corre sempre nel parco.", "My dog always runs in the park."),
            ("Il cane della nonna dorme sul divano.", "Grandma's dog sleeps on the sofa."),
            ("Tom corre nel parco ogni mattina presto.", "Tom runs in the park every morning early."),
            ("Mio fratello corre molto veloce oggi.", "My brother runs very fast today."),
            ("Resto a casa perché piove molto forte.", "I stay home because it is raining hard."),
            ("Mangio perché ho molta fame stasera.", "I eat because I am very hungry tonight."),
            ("Il gatto è sul tetto della casa.", "The cat is on the roof of the house."),
            ("Il gatto dorme sempre sul divano.", "The cat always sleeps on the sofa."),
            ("Il tè è caldo e buono oggi.", "The tea is hot and good today."),
            ("Bevo il tè ogni mattina con la nonna.", "I drink tea every morning with grandma.")]
    DICT = [(1, "cane", "noun", "dog, male dog", []), (2, "correre", "verb", "to run", ["corre"]),
            (3, "perché", "conj", "because", []), (4, "gatto", "noun", "cat", []),
            (5, "tè", "noun", "tea", []), (6, "Tom", "name", "Tom (a name)", [])]

    def arasaac(self, locale, words, facts):
        with open(os.path.join(self.dirs["arasaac"], "index.%s.json" % locale), "w", encoding="utf-8") as f:
            json.dump({"format": 1, "locale": locale, "words": words}, f)
        with open(os.path.join(self.dirs["arasaac"], "pictograms.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 1, "pictograms": facts}, f)

    def test_e_is_off_by_default(self):
        self.assertFalse(wordpack.RULE_PICT_EN_PLAIN_NOUN)
        got = self.picts()
        self.assertEqual((got["cane"], got["correre"]), ([10], [11]))

    def picts(self, **off):
        self.corpus("it", "en", self.ROWS + FILLER_IT)
        self.dictionary("it", self.DICT)
        facts = {str(n): {"f": 0} for n in range(10, 100)}
        # the own list: gatto (a noun, and the verb's picture of the same spelling), te (a pronoun, not tè), perché
        self.arasaac("it", {"20": [{"k": "gatto", "t": 2}], "21": [{"k": "gatto", "t": 3}],
                            "22": [{"k": "te", "t": 2}], "23": [{"k": "tè", "t": 2}],
                            "24": [{"k": "perché", "t": 6}], "25": [{"k": "gatto", "t": 6}]}, facts)
        self.arasaac("en", {"10": [{"k": "dog", "t": 2}], "11": [{"k": "run", "t": 3}],
                            "12": [{"k": "because", "t": 6}]}, facts)
        with contextlib.ExitStack() as st:
            for name, value in off.items():
                st.enter_context(patch.object(wordpack, name, value))
            c = self.build()
        return {k: sorted(p for (p,) in c.execute("SELECT pid FROM pict WHERE key = ?", (k,)))
                for k in ("cane", "correre", "perché", "gatto", "tè")}

    def test_a_built_pack_says_spelled_fits_first(self):
        """The pack's pict rows carry what wordgen's order R reads (fixes.md 6): the keyword met is the word as
        written, the type fits the part of speech, the word is the pictogram's first keyword."""
        self.corpus("it", "en", self.ROWS + FILLER_IT)
        self.dictionary("it", self.DICT)
        facts = {str(n): {"f": 0} for n in range(10, 100)}
        self.arasaac("it", {"20": [{"k": "gatto", "t": 2}], "21": [{"k": "gatto", "t": 3}],
                            "26": [{"k": "micio", "t": 2}, {"k": "gatto", "t": 2}],
                            "22": [{"k": "te", "t": 2}], "23": [{"k": "tè", "t": 2}]}, facts)
        self.arasaac("en", {"10": [{"k": "dog", "t": 2}]}, facts)
        # (G, F and E off: te and the verb's picture are kept, and cane's two-sense gloss goes through English)
        with patch.object(wordpack, "RULE_PICT_AS_WRITTEN", False), patch.object(wordpack, "RULE_PICT_OWN_POS", False), \
                patch.object(wordpack, "RULE_PICT_EN_PLAIN_NOUN", False):
            c = self.build()
        self.assertEqual({"spelled", "fits", "first"} - {r[1] for r in c.execute("PRAGMA table_info(pict)")}, set())
        got = {(k, p): (sp, fi, fr) for k, p, sp, fi, fr in c.execute("SELECT key, pid, spelled, fits, first FROM pict")}
        self.assertEqual(got[("gatto", 20)], (1, 1, 1))
        self.assertEqual(got[("gatto", 21)], (1, 0, 1))        # a verb's picture: the type does not fit a noun
        self.assertEqual(got[("gatto", 26)], (1, 1, 0))        # gatto is its second keyword
        self.assertEqual(got[("tè", 23)], (1, 1, 1))
        self.assertEqual(got[("tè", 22)], (0, 1, 1))           # te met by the fold, not as written
        self.assertEqual(got[("cane", 10)], (1, 1, 1))         # through the English gloss's head, dog

    def test_each_rule(self):
        on = self.picts(RULE_PICT_EN_PLAIN_NOUN=True)      # E is built but off by default (the owner, 2026-12-10)
        self.assertEqual(on["cane"], [])          # E: "dog, male dog" is no plain sense
        self.assertEqual(on["correre"], [])       # E: a verb does not go through English
        self.assertEqual(on["perché"], [])        # I: a conjunction
        self.assertEqual(on["gatto"], [20])       # F: not the verb's 21; J: not 25, of type 6 only
        self.assertEqual(on["tè"], [23])          # G: tè, not te

    def test_each_rule_off(self):
        got = self.picts(RULE_PICT_EN_PLAIN_NOUN=False)
        self.assertEqual((got["cane"], got["correre"]), ([10], [11]))
        self.assertEqual(self.picts(RULE_PICT_FUNCTION_WORDS=False, RULE_PICT_TYPE56=False)["perché"], [24])
        self.assertEqual(self.picts(RULE_PICT_OWN_POS=False)["gatto"], [20, 21])
        self.assertEqual(self.picts(RULE_PICT_TYPE56=False)["gatto"], [20, 25])
        self.assertEqual(self.picts(RULE_PICT_AS_WRITTEN=False)["tè"], [22, 23])



class SoloCue(Tree):
    """fixes.md 16 cue, the pack's side: a sentence with no translation filed under a translation only where its
    sentences named it three times (RULE_SOLO_CUE_FROM_DICT), and admitted only for a form no other headword and
    no name shares (RULE_SOLO_OWN_FORM)."""

    def tearDown(self):
        wordpack.TRACE = None
        super().tearDown()

    def solo(self, *a, **kw):
        from test_wordpack import Solo
        return Solo.build_solo(self, *a, **kw)

    def test_a_translation_of_one_sentence_is_no_meaning_to_file_it_under(self):
        forno = [s for s in self.sents(self.solo(), "forno") if s["source"] == 5]
        self.assertEqual([s["trans"] for s in forno], ["", "", ""])       # oven: one translated sentence
        self.assertEqual({json.loads(s["origin"])["sense"] for s in forno}, {"one"})
        with patch.object(wordpack, "SOLO_CUE_MIN", 1):
            forno = [s for s in self.sents(self.solo(), "forno") if s["source"] == 5]
            self.assertEqual([s["trans"] for s in forno], ["oven"] * 3)

    def test_a_word_with_no_gloss_and_few_sentences_has_none(self):
        meaning = wordpack._Builder.solo_meaning
        import types
        few = [types.SimpleNamespace(trans="oven", n=1)]
        self.assertIsNone(meaning(few, []))
        self.assertEqual(meaning(few, [("x", "oven")]), ("one", ""))
        self.assertEqual(meaning([types.SimpleNamespace(trans="oven", n=3)], []), ("one", "oven"))
        with patch.object(wordpack, "RULE_SOLO_CUE_FROM_DICT", False):
            self.assertEqual(meaning(few, []), ("one", "oven"))

    def test_only_a_form_nobody_else_has(self):
        from test_wordpack import SOLOS
        solos = [s for s in SOLOS if s[1] != 7008] + [
            {"src": "Le chiese sono molto vecchie.", "src_no": None, "coll": "treebank", "grp": 3,
             "ref": "ud:it_isdt:42", "licence": "CC BY-NC-SA 3.0",
             "ana": json.dumps([["Le", "il", "DET"], ["chiese", "chiesa", "NOUN"]])}]
        c = self.solo(solos)
        self.assertNotIn(5, {s["source"] for s in self.sents(c, "chiesa")})
        self.assertGreaterEqual(wordpack.TRACE["chiesa"]["solo: a form another word or a name shares"], 1)
        with patch.object(wordpack, "RULE_SOLO_OWN_FORM", False):
            self.tearDown()
            self.setUp()
            c = self.solo(solos)
            self.assertIn(5, {s["source"] for s in self.sents(c, "chiesa")})



class Matcher(Built):
    """fixes.md 26 matcher: an expression that is no verb only where its pieces stand side by side
    (RULE_EXPRESSION_ADJACENT); a name told in each sentence (RULE_NAME_PER_SENTENCE)."""
    APART = [("Non ho tanto tempo, figurati meno soldi.", "I have little time, let alone money."),
             ("Lui non ha tanto pane, figurati meno vino.", "He has little bread, let alone wine."),
             ("Non ho tanto sonno, figurati meno fame.", "I am not sleepy, let alone hungry.")]
    VERB = [("Tom diede tutto via ai poveri.", "Tom gave everything away to the poor."),
            ("Lei diede subito via la bici.", "She gave away the bike at once."),
            ("Mio nonno diede via la sua casa al mare.", "My grandfather gave away his house by the sea.")]
    DICT = ITALIAN_DICT + [(30, "tanto meno", "adv", "let alone", []), (31, "tanto", "adv", "so much", []),
                           (32, "meno", "adv", "less", [])]

    def found(self, key, **kw):
        self.corpus("it", "en", self.APART + self.VERB + FILLER_IT)
        self.dictionary("it", self.DICT)
        with contextlib.ExitStack() as st:
            for name, value in kw.items():
                st.enter_context(patch.object(wordpack, name, value))
            return [s["src"] for s in self.sents(self.build(), key)]

    def test_an_expression_that_is_no_verb_only_side_by_side(self):
        self.assertEqual(self.found("tanto meno"), [])
        self.assertTrue(self.found("tanto meno", RULE_EXPRESSION_ADJACENT=False))

    def test_a_verbs_pieces_may_stand_apart(self):
        self.assertIn(self.VERB[0][0], self.found("dare via"))

    def test_a_name_in_one_sentence(self):
        import types
        b = object.__new__(wordpack._Builder)
        b.L = types.SimpleNamespace(re_chars=None, noun_capitals=False)
        w = types.SimpleNamespace(multi=0, key="ester", head="ester", pos="verb")

        def at(src, form, dst=""):
            return {"src": src, "at": src.index(form), "len": len(form), "dst": dst}
        self.assertTrue(b.name_here(at("Margarita Ester Zavala era candidata.", "Ester"), w))
        self.assertFalse(b.name_here(at("Ester è un verbo raro.", "Ester"), w))                  # a sentence's start
        self.assertFalse(b.name_here(at("Mi piace ester qui.", "ester"), w))
        do = types.SimpleNamespace(multi=0, key="do", head="do", pos="verb")
        self.assertTrue(b.name_here(at("Festa a Natal, Rio Grande do Norte.", "do",
                                       "A party in Natal, Rio Grande do Norte."), do))
        self.assertFalse(b.name_here(at("Ti do il libro.", "do", "I give you the book."), do))
        noun = types.SimpleNamespace(multi=0, key="frau", head="frau", pos="noun")
        b.L.noun_capitals = True
        self.assertFalse(b.name_here(at("Die alte Frau schläft.", "Frau"), noun))

    def test_a_name_in_one_sentence_is_not_used(self):
        rows = [("Margarita Ester Zavala era candidata alle elezioni.", "Margarita Ester Zavala was a candidate."),
                ("Bisogna ester pronti a tutto oggi.", "One must be ready for anything today."),
                ("Voglio ester qui con te domani.", "I want to be here with you tomorrow."),
                ("Puoi ester sicuro di questo, amico.", "You can be sure of this, friend.")]
        self.corpus("it", "en", rows + FILLER_IT)
        self.dictionary("it", ITALIAN_DICT + [(40, "ester", "verb", "to be", [])])
        self.assertNotIn(rows[0][0], [s["src"] for s in self.sents(self.build(), "ester")])
        with patch.object(wordpack, "RULE_NAME_PER_SENTENCE", False):
            self.assertIn(rows[0][0], [s["src"] for s in self.sents(self.build(), "ester")])



class NoMeaningWords(Built):
    """fixes.md 28 no-meaning-words: a word with no meaning and fewer than three sentences is left out
    (RULE_NO_MEANING_FEW)."""
    ROWS = [("Lo zeppelin vola sopra la città.", "The airship flies over the city.")]

    def keys(self, **kw):
        self.corpus("it", "en", PIANO_PLAN + self.ROWS + FILLER_IT)
        self.dictionary("it", ITALIAN_DICT + [(50, "zeppelin", "noun", "", [])])
        with contextlib.ExitStack() as st:
            for name, value in kw.items():
                st.enter_context(patch.object(wordpack, name, value))
            c = self.build()
        return {k for (k,) in c.execute("SELECT key FROM word")}, c

    def test_left_out(self):
        keys, c = self.keys()
        self.assertIn("piano", keys)
        self.assertNotIn("zeppelin", keys)
        keys, c = self.keys(RULE_NO_MEANING_FEW=False)
        self.assertIn("zeppelin", keys)
        self.assertEqual(c.execute("SELECT gloss FROM word WHERE key='zeppelin'").fetchone()[0], "")
        self.assertIsNone(c.execute("SELECT 1 FROM trans WHERE key='zeppelin'").fetchone())



class BlockList(Built):
    """fixes.md 29 block-list: the listed sentences never used (RULE_BLOCK_LIST, lib/words-blocked.json), the
    dictionary's register tags in the pack (RULE_REGISTER_TAGS, table `register`), ARASAAC's categories joined to its
    flags (RULE_PICT_CATEGORY_FLAGS)."""

    def setUp(self):
        super().setUp()
        self.listed = os.path.join(self.tmp.name, "blocked.json")
        with open(self.listed, "w", encoding="utf-8") as f:
            json.dump({"format": 1, "sentences": [{"lang": "it", "src": PIANO_PLAN[1][0].upper()},
                                                  {"lang": "fr", "src": PIANO_PLAN[2][0]}]}, f)
        p = patch.object(wordpack, "BLOCKED_FILE", self.listed)
        p.start()
        self.addCleanup(p.stop)

    def srcs(self, **kw):
        self.corpus("it", "en", PIANO_PLAN + FILLER_IT)
        with contextlib.ExitStack() as st:
            for name, value in kw.items():
                st.enter_context(patch.object(wordpack, name, value))
            return [s["src"] for s in self.sents(self.build(), "piano")]

    def test_a_listed_sentence_is_never_used_whatever_its_case_and_spaces(self):
        got = self.srcs()
        self.assertNotIn(PIANO_PLAN[1][0], got)            # listed for Italian (in capitals)
        self.assertIn(PIANO_PLAN[2][0], got)               # listed for another language only
        self.assertIn(PIANO_PLAN[1][0], self.srcs(RULE_BLOCK_LIST=False))
        self.assertEqual(wordpack.blocked_key("  Il  CANE\u00a0dorme "), "il cane dorme")

    def test_the_repos_list(self):
        with open(os.path.join(ROOT, "lib", "words-blocked.json"), encoding="utf-8") as f:
            rows = json.load(f)["sentences"]
        self.assertEqual(len(rows), 36)
        self.assertEqual(len({(r["lang"], wordpack.blocked_key(r["src"])) for r in rows}), 36)

    def test_register_tags(self):
        import sqlite3
        import lookup
        self.corpus("it", "en", PIANO_PLAN + FILLER_IT)
        self.dictionary("it", ITALIAN_DICT)
        self.dictionary("en", [(1, "plan", "noun", "A drawing\nA scheme\nA rude word", [])])
        for code, head, tags in (("it", "piano", "\nvulgar\n"), ("en", "plan", "\n\nderogatory,vulgar")):
            d = sqlite3.connect(lookup.path_for(code))
            d.execute("UPDATE entry SET sense_tags = ? WHERE headword = ?", (tags, head))
            d.commit()
            d.close()
        c = self.build()
        got = {(k, t): (tags, every) for k, t, tags, every in c.execute("SELECT key, trans, tags, every FROM register")}
        self.assertEqual(got.get(("piano", "")), ("vulgar", 0))
        self.assertEqual(got.get(("piano", "plan")), ("derogatory,vulgar", 0))
        with patch.object(wordpack, "RULE_REGISTER_TAGS", False):
            self.assertEqual(self.build().execute("SELECT COUNT(*) FROM register").fetchone()[0], 0)

    def test_arasaacs_categories_join_its_flags(self):
        b = object.__new__(wordpack._Builder)
        b.pfacts = {"4714": {"f": 24, "c": ["verb", "gender violence"]}, "1": {"f": 0, "c": ["sexual practice"]},
                    "2": {"f": 0, "c": ["animal"]}}
        self.assertEqual(b.flags_of(4714), 24 | 32)
        self.assertEqual(b.flags_of(1), 64)
        self.assertEqual(b.flags_of(2), 0)
        with patch.object(wordpack, "RULE_PICT_CATEGORY_FLAGS", False):
            self.assertEqual(b.flags_of(4714), 24)



class VulgarGloss(Built):
    """fixes.md 29, the owner's answer of 2026-12-12 ("hide vulgar meanings", the word kept): the gloss the pack writes
    loses the items its own dictionary took from a line tagged vulgar, offensive or a slur, and those the gloss
    language's dictionary so tags on every sense (RULE_GLOSS_ITEM_TAGS); a row from such a line is hidden by trans_ok."""

    def tag(self, code, rows):
        """sense_tags per entry id: {id: "tags of line 0\ntags of line 1 ..."}."""
        import sqlite3
        import lookup
        d = sqlite3.connect(lookup.path_for(code))
        d.executemany("UPDATE entry SET sense_tags = ? WHERE id = ?", [(t, i) for i, t in rows.items()])
        d.commit()
        d.close()

    def gloss(self, c, key):
        r = c.execute("SELECT gloss FROM word WHERE key = ?", (key,)).fetchone()
        return r[0] if r else None

    def both(self, key, code, gloss):
        """(gloss with the rule, gloss without it, the pack with it)."""
        on = self.build(code, gloss)
        got = self.gloss(on, key)
        with patch.object(wordpack, "RULE_GLOSS_ITEM_TAGS", False):
            off = self.gloss(self.build(code, gloss), key)
        return got, off, self.build(code, gloss)

    COCK = [("The cock is big and strong today.", "Il cazzo è grande e forte oggi."),
            ("He showed his cock to everyone.", "Ha mostrato il suo cazzo a tutti."),
            ("What a cock he has there.", "Che cazzo ha lì."),
            ("The children run quickly to the school.", "I bambini corrono veloci a scuola."),
            ("We walk every morning in the park.", "Camminiamo ogni mattina nel parco.")]

    def test_a_table_under_a_vulgar_line_loses_its_items_one_also_under_a_plain_line_stays(self):
        from test_wordpack import add_tables
        import lookup
        self.corpus("en", "it", self.COCK)
        self.dictionary("en", [(3, "cock", "noun", "A male chicken\nA penis\nA bird", ["cocks"])])
        self.tag("en", {3: "\nvulgar\n"})
        add_tables(lookup.path_for("en"), [(3, 0, 0, "chicken", "it", "gallo"),
                                           (3, 1, 1, "penis", "it", "cazzo"), (3, 1, 1, "penis", "it", "uccello"),
                                           (3, 2, 2, "bird", "it", "uccello")])
        got, off, c = self.both("cock", "en", "it")
        self.assertEqual(off, "cazzo, uccello")
        self.assertEqual(got, "uccello")
        # the row the sentences give from the vulgar line: hidden by trans_ok, whatever its threshold
        rows = {t: (tags, every, share, own) for t, tags, every, share, own in
                c.execute("SELECT trans, tags, every, share, own FROM register WHERE key = 'cock'")}
        self.assertEqual(rows.get("cazzo"), ("vulgar", 1, 1.0, 1))
        import wordgen
        cazzo = [t for t in wordgen._trans(c, "cock") if t["trans"] == "cazzo"]
        self.assertTrue(cazzo)
        for th in ("any", "half", "every"):
            with patch.object(wordgen, "TRANS_TAGGED_SENSES", th):
                self.assertFalse(wordgen.trans_ok(cazzo[0]), th)

    def test_a_row_of_a_clean_own_line_is_kept_whatever_the_gloss_word_says_elsewhere(self):
        # the owner, 2026-12-12: buono keeps "good" though English "good" has a tagged sense; the pack says which
        # own line each row is (register.own: 0 read and clean, 1 tagged), and trans_ok reads that alone
        import wordgen
        rows = [("Il pane è buono oggi.", "The bread is good today."), ("Un buono amico aiuta.", "A good friend helps."),
                ("Questo vino è buono davvero.", "This wine is really good.")]
        self.corpus("it", "en", rows + FILLER_IT)
        self.dictionary("it", [(1, "buono", "adj", "good\nkind", [])])
        self.dictionary("en", [(1, "good", "adj", "Of high quality\nA slur, in one place\nUseful\nKind", [])])
        self.tag("en", {1: "\nslur,offensive\n\n"})
        c = self.build("it", "en")
        reg = {t: (share, own) for t, share, own in c.execute("SELECT trans, share, own FROM register WHERE key='buono'")}
        self.assertEqual(reg.get("good"), (0.25, 0))
        good = [t for t in wordgen._trans(c, "buono") if t["shown"] == "good"][0]
        self.assertGreaterEqual(good["dict_sense"], 0)
        for th in ("any", "half", "every"):
            with patch.object(wordgen, "TRANS_TAGGED_SENSES", th):
                self.assertTrue(wordgen.trans_ok(good), th)
        with patch.object(wordgen, "RULE_TRANS_OWN_SENSE", False), patch.object(wordgen, "TRANS_TAGGED_SENSES", "any"):
            self.assertFalse(wordgen.trans_ok(good))                        # the rule before his answer
        self.assertEqual(self.gloss(c, "buono"), "good")

    def test_a_table_under_the_pages_heading_whose_entry_is_tagged_on_every_line_goes_and_the_word_stays(self):
        from test_wordpack import add_tables
        import lookup
        rows = [("He called him a fag yesterday.", "Lo ha chiamato frocio ieri."),
                ("Do not say fag to anyone.", "Non dire frocio a nessuno."),
                ("That fag is my neighbour.", "Quel frocio è il mio vicino."),
                ("The children run quickly to the school.", "I bambini corrono veloci a scuola.")]
        self.corpus("en", "it", rows)
        self.dictionary("en", [(5, "fag", "noun", "A cigarette", ["fags"]),
                               (6, "fag", "noun", "A homosexual man\nAn effeminate man", [])])
        self.tag("en", {6: "offensive\nvulgar,offensive"})
        add_tables(lookup.path_for("en"), [(5, 0, 0, "cigarette", "it", "sigaretta"),
                                           (6, -1, 1, "homosexual man", "it", "frocio")])
        got, off, c = self.both("fag", "en", "it")
        self.assertEqual(off, "frocio")
        self.assertEqual(got, "")
        # the word stays, with its sentences: asked as a word whose gloss is withheld
        self.assertEqual(len(self.sents(c, "fag")), 3)
        # an entry tagged on SOME lines only does not hide its heading's table
        self.tag("en", {6: "offensive\n"})
        self.assertEqual(self.gloss(self.build("en", "it"), "fag"), "frocio")

    def test_a_gloss_item_the_gloss_dictionary_tags_on_every_sense_goes_one_on_some_stays(self):
        rows = [("Questo fottuto computer non va.", "This bloody computer does not work."),
                ("Il fottuto treno è in ritardo.", "The bloody train is late."),
                ("Quel fottuto cane abbaia sempre.", "That bloody dog always barks.")]
        self.corpus("it", "en", rows + FILLER_IT)
        self.dictionary("it", [(1, "fottuto", "adj", "bloody, fucking", ["fottuta"])])
        self.dictionary("en", [(1, "fucking", "adj", "Used as an intensifier\nCopulating", []),
                               (2, "bloody", "adj", "Covered in blood\nUsed as an intensifier", [])])
        self.tag("en", {1: "vulgar\nvulgar", 2: "\nvulgar"})
        got, off, _c = self.both("fottuto", "it", "en")
        self.assertEqual(off, "bloody, fucking")
        self.assertEqual(got, "bloody")
        # (b)'s threshold is GLOSS_ITEM_TAGGED_SENSES: at "half", bloody (one sense of two) goes too
        with patch.object(wordpack, "GLOSS_ITEM_TAGGED_SENSES", "half"):
            self.assertEqual(self.gloss(self.build("it", "en"), "fottuto"), "")

    def test_an_x_en_gloss_from_a_line_its_own_dictionary_tags_goes(self):
        rows = [("La puttana ride sempre.", "The whore always laughs."),
                ("Quella puttana è qui.", "That whore is here."),
                ("La puttana dorme ora.", "The whore sleeps now.")]
        self.corpus("it", "en", rows + FILLER_IT)
        self.dictionary("it", [(1, "puttana", "noun", "whore, slut\nbitch", [])])
        self.tag("it", {1: "vulgar\nvulgar"})
        got, off, c = self.both("puttana", "it", "en")
        self.assertEqual(off, "whore, slut")
        self.assertEqual(got, "")
        self.assertEqual(len(self.sents(c, "puttana")), 3)

    PRICK = [("He felt the prick of a needle.", "او سوزش سوزن را حس کرد."),
             ("The prick hurt a little.", "سوزن کمی درد داشت."),
             ("A small prick on the finger.", "یک سوزن کوچک روی انگشت."),
             ("The dog is big.", "سگ بزرگ است.")]

    def test_a_backward_reading_from_a_tagged_line_goes(self):
        from test_wordpack import add_tables
        import lookup
        self.corpus("en", "fa", self.PRICK)
        self.dictionary("en", [(1, "prick", "noun", "A small hole made by a point", ["pricks"]),
                               (4, "dog", "noun", "A mammal", [])])
        add_tables(lookup.path_for("en"), [(4, 0, 0, "animal", "fa", "سگ")])
        self.dictionary("fa", [(1, "کیر", "noun", "penis, cock, prick", []),
                               (2, "سوزن", "noun", "needle\nprick", [])])
        self.tag("fa", {1: "vulgar"})
        got, off, _c = self.both("prick", "en", "fa")
        self.assertEqual(set(off.split(", ")), {"کیر", "سوزن"})
        self.assertEqual(got, "سوزن")
        self.tag("fa", {1: "vulgar", 2: "\nvulgar"})
        self.assertEqual(self.gloss(self.build("en", "fa"), "prick"), "")

    def test_a_harder_word_whose_gloss_went_helps_with_nothing_tagged(self):
        # a sentence with one harder word taps it for its meaning (help_glosses): a word whose gloss lost items helps
        # with the gloss written, else with a translation trans_ok shows, never with its early (whole) gloss
        b = object.__new__(wordpack._Builder)
        b.out = wordpack.create(os.path.join(self.tmp.name, "help.db"))
        self.addCleanup(b.out.close)
        b.solo_need, b.has, b.lost = {}, {}, lambda *_a, **_k: None
        b._early = {"zep": "zeppelin, airship", "bum": "ass", "nut": "nut, ball"}
        b.gloss_cut = {"zep": "", "nut": "nut"}
        o = b.out
        o.executemany("INSERT INTO word VALUES (?,?,'noun',?,?,0,?,1)", [("piano", "piano", 1, 1, "plan"),
                                                                         ("zep", "zep", 9, 2, ""),
                                                                         ("nut", "nut", 9, 2, "nut")])
        o.executemany("INSERT INTO trans (key, trans, shown, n, dict_sense, split) VALUES (?,?,?,?,0,0)",
                      [("zep", "airship", "airship", 5), ("zep", "blimp", "blimp", 2)])
        o.execute("INSERT INTO register VALUES ('zep', 'airship', 'vulgar', 1, 1.0, 1)")
        for i, k in enumerate(("zep", "nut"), 1):
            o.execute("INSERT INTO sent (id, key, trans, source, src, dst, form, at, len, hit, level, words, whole, ref, "
                      "origin, others, help) VALUES (?, 'piano', 'plan', 2, 'x', 'y', 'piano', 0, 5, 'plan', 1, 1, 1, "
                      "?, '{}', '[]', ?)", (i, "r%d" % i, json.dumps([{"key": k, "at": 0, "len": 3}])))
        b.help_glosses()
        got = {r[0]: json.loads(r[1])[0]["gloss"] for r in o.execute("SELECT id, help FROM sent WHERE help != ''")}
        self.assertEqual(got, {1: "blimp", 2: "nut"})

    def test_the_switch_off_writes_the_whole_gloss_and_no_new_register_row(self):
        rows = [("La puttana ride sempre.", "The whore always laughs."),
                ("Quella puttana è qui.", "That whore is here."),
                ("La puttana dorme ora.", "The whore sleeps now.")]
        self.corpus("it", "en", rows + FILLER_IT)
        self.dictionary("it", [(1, "puttana", "noun", "whore, slut", [])])
        with patch.object(wordpack, "RULE_GLOSS_ITEM_TAGS", False):
            self.tag("it", {1: "vulgar"})
            c = self.build("it", "en")
        self.assertEqual(self.gloss(c, "puttana"), "whore, slut")


class SpokenCandidate(Built):
    """fixes.md 27 spoken-candidate: a Persian form the dictionary does not hold is the word the reader's spoken pass
    reads it as, before the affix rules peel endings (RULE_SPOKEN_CANDIDATE)."""
    ROWS = [("بیا امروز دیر نشیم و زود برویم.", "Let's not be late today and go early."),
            ("اگر زود برویم دیر نشیم.", "If we go early we won't be late."),
            ("امشب خسته نشیم بهتر است.", "Better we don't get tired tonight."),
            ("ما امروز زود به خانه برویم.", "Let's go home early today.")]
    DICT = [(1, "شدن", "verb", "to become", ["نشویم", "شد", "شوید"]), (2, "نشی", "noun", "north-east wind", []),
            (3, "رفتن", "verb", "to go", ["برویم"]), (4, "امروز", "adv", "today", []), (5, "زود", "adv", "early", []),
            (6, "دیر", "adj", "late", []), (7, "خسته", "adj", "tired", []), (8, "خانه", "noun", "house", [])]

    def form(self, **kw):
        import spoken
        spoken.forget()
        self.corpus("fa", "en", self.ROWS)
        self.dictionary("fa", self.DICT)
        with contextlib.ExitStack() as st:
            for name, value in kw.items():
                st.enter_context(patch.object(wordpack, name, value))
            r = self.build("fa", "en").execute("SELECT key FROM form WHERE form = 'نشیم'").fetchone()
        return r[0] if r else None

    def test_the_spoken_reading_before_the_affix_rules(self):
        self.assertEqual(self.form(), "شدن")
        self.assertNotEqual(self.form(RULE_SPOKEN_CANDIDATE=False), "شدن")    # (نشی + م, or nothing)


if __name__ == "__main__":
    unittest.main()
