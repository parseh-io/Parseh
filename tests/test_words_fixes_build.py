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
sys.path.insert(0, HERE)
from test_wordpack import CANE, FILLER_IT, ITALIAN_DICT, PIANO_PLAN, Tree   # noqa: E402
from test_outside_pack import COVOST_CREDIT, GV_CREDIT, TATOEBA_FORNO, add_outside   # noqa: E402
import wordpack      # noqa: E402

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

    def test_a_quoted_field_in_a_corpus_fetched_before_is_unquoted(self):
        self.outside([("La nonna dice: il forno è caldo, sì.", '"Grandma says ""the oven is hot"", yes."',
                       "covost", 0, "covost:it_en:q1", None, 0)], tatoeba=TATOEBA_FORNO[:1])
        got = {s["ref"]: s for s in self.sents(self.build(), "forno")}
        self.assertEqual(got["covost:it_en:q1"]["dst"], 'Grandma says "the oven is hot", yes.')


class GlobalVoicesCut(Built):
    """fixes.md 20 gv-cut: a Global Voices pair that ends in a colon or a comma is ranked last (RULE_GV_CUT), taken
    only while the word has fewer than three sentences; the split apostrophe is closed."""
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
        kept, sents = self.sort()
        self.assertEqual(kept, ["make", "joy"])
        self.assertEqual(sents, [("make", "make"), ("", ""), ("joy", "joy"), ("", ""), ("", "")])
        self.assertEqual(len(sents), 5, "a sentence touched is kept")
        kept, sents = self.sort(RULE_SORT_HIGHLIGHT=False, RULE_SORT_DICTIONARY_ONLY=False, RULE_SORT_NOT_COMMON=False)
        self.assertEqual((kept, sents[1]), (["make", "joy", "money", "out"], ("make", "do")))
        self.assertEqual(self.sort(RULE_SORT_HIGHLIGHT=False)[1][1], ("make", "do"))
        self.assertIn("money", self.sort(RULE_SORT_DICTIONARY_ONLY=False)[0])
        self.assertIn("out", self.sort(RULE_SORT_NOT_COMMON=False)[0])

    def test_a_compound_verb_is_its_own_word_and_a_gloss_with_no_stemmer_keeps_its_ending(self):
        import wordsense
        gx = self.Gx()
        gx.english = False
        self.assertTrue(wordsense.own_hit("بالا رفتن", "بالا بروید", gx, lambda h: "بالا رفتن"))
        self.assertFalse(wordsense.own_hit("بالا رفتن", "بالا بروید", gx))
        self.assertTrue(wordsense.own_hit("riempire", "riempi", gx))



class SorterBuilt(Built):
    def test_the_build_keeps_a_touched_sentence_unsorted(self):
        # (B) on a built pack, no dictionary: every meaning is one the sentences gave; none is kept, and the
        # word keeps its sentences, unsorted
        import wordsense
        from test_wordpack import PIANO_FLOOR
        self.corpus("it", "en", PIANO_PLAN + PIANO_FLOOR + FILLER_IT)
        with patch.object(wordsense, "RULE_SORT_DICTIONARY_ONLY", False):
            c = self.build()
            before = [s["trans"] for s in self.sents(c, "piano")]
            rows = c.execute("SELECT COUNT(*) FROM trans WHERE key = 'piano'").fetchone()[0]
        self.assertTrue(rows and any(before), before)
        c = self.build()
        after = [s["trans"] for s in self.sents(c, "piano")]
        self.assertEqual(len(after), len(before))
        self.assertFalse(any(after), after)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM trans WHERE key = 'piano'").fetchone()[0], 0)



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

    def test_each_rule(self):
        on = self.picts()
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


if __name__ == "__main__":
    unittest.main()
