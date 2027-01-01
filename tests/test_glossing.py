#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The chooser and the chunk's phrase (lib/glossing.py, docs/glossing.md sections E and G).

    python3 -m unittest discover -s tests -p test_glossing.py

A Persian dictionary of a few words made here: شیر is lion and milk.  Each witness is seen to decide where it alone
speaks (the words beside it in a pack's human translations; the sentence's translation), the record of evidence says
what chose and whether it was weak, and the seam's answer has glossland's shape.  No analyzer, no translator, no
model: the levels are what a temporary tree holds.  Standard library only.
"""
import os
import re
import sqlite3
import sys
import tempfile
import json
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import corpus                 # noqa: E402
import glosslevels            # noqa: E402
import glosslexicon as LX     # noqa: E402
from installed import needs_dictionaries, needs_git, needs_lexicon, needs_writer  # noqa: E402
import glossing as G          # noqa: E402
import lookup                 # noqa: E402
import wordpack               # noqa: E402
from test_glosslexicon import PACK   # noqa: E402
import smallparts                                                # noqa: E402

smallparts.show()      # the dictionaries, analyses and models of tests/small: the same on every computer

WORDS = [(1, "شیر", "noun", "lion\nmilk", "shir"), (2, "جنگل", "noun", "forest", "jangal"),
         (3, "نوشیدن", "verb", "to drink", "nušidan"), (4, "در", "prep", "in", "dar"),
         (5, "بزرگ", "adj", "big", "bozorg"), (6, "جا", "noun", "place", "jā"), (7, "با", "prep", "bah!\nwith", "bā"),
         (8, "بودن", "verb", "to exist\nto be", "budan"), (9, "راه", "noun", "path\nway", "rāh"),
         (10, "راه", "adj", "contiguous", "rāh")]
FORMS = [("شیر", 1, ""), ("جنگل", 2, ""), ("نوشیدن", 3, ""), ("نوشیدم", 3, "past first-person singular"),
         ("در", 4, ""), ("بزرگ", 5, ""), ("جا", 6, ""), ("جای", 6, ""), ("با", 7, ""), ("بودن", 8, ""),
         ("بود", 8, "past third-person singular"), ("راه", 9, ""), ("راه", 10, "")]


def own_folder(test):
    """A folder of this test's own, gone when it ends."""
    folder = tempfile.TemporaryDirectory()
    test.addCleanup(folder.cleanup)
    return folder.name


# sentences of these tests' own, and what their human translations made of the word: what a pack of words counts.
# Which of two right meanings Parseh prefers hangs on such counts (ترسناک scary or frightening, زدن beat, strike or
# play), so a test that wants one of them plants the pack that gives it, and asks nothing of any other
SAID = {"کوچک": ("small", "small", ("خانه کوچک است", "یک باغ کوچک", "میز کوچک")),
        "زرد": ("yellow", "yellow", ("برگ زرد است", "یک گل زرد", "کاغذ زرد")),
        "زدن": ("strike", "to strike", ("در زدن", "به پنجره زدن", "توپ زدن"))}
FEARFUL = ("فیلم ترسناک", "یک شب ترسناک", "خواب ترسناک")


def own_pack(test, fearful=None, **said):
    """A Persian-English pack of words of this test's own, SAID and what ترسناک was made of (`fearful`), or only what the
    test says (`said`), and a lexicon of its own compiled with it: whatever packs the computer has, this test sees this one."""
    folder = own_folder(test)
    at = os.path.join(folder, "fa-en.words.db")
    c = sqlite3.connect(at)
    c.executescript(PACK)
    made = dict(SAID, **{"ترسناک": fearful}) if fearful else said
    for key, trans, shown, sentences in [(k, *x) for k, v in made.items() for x in (v if isinstance(v, list) else [v])]:
        c.execute("INSERT INTO trans VALUES (?, ?, ?, ?, -1, 0)", (key, trans, shown, len(sentences)))
        c.executemany("INSERT INTO sent (key, trans, src, at, len) VALUES (?, ?, ?, ?, ?)",
                      [(key, trans, s, s.index(key), len(key)) for s in sentences])
    c.commit()
    c.close()
    real = wordpack.path_for
    LX.close_all()
    for p in (mock.patch.object(wordpack, "path_for", lambda k, g: at if (k, g) == ("fa", "en") else real(k, g)),
              mock.patch.object(LX, "LEXICON_DIR", os.path.join(folder, "lexicon"))):
        p.start()
        test.addCleanup(p.stop)
    test.addCleanup(LX.close_all)


def the_noun_making_endings(test, levels):
    """Persian's ی that makes a noun of an adjective (key ness): smallness, never "the small"; a word whose own entry
    is the noun keeps it (بلندی height); English says "being …" where -ness does not go on the word, and -ness where it
    does, whichever meaning the sentences prefer; Italian says it "l'essere …"."""
    def en(s, g="en"):
        w = s.split()[0]
        got = G.read_sentence("fa", g, s, [[0, len(w)], [len(w) + 1, len(s)]], levels=levels)["chunks"][0]["en"]
        return re.sub(r"^(the|la|il|lo|l') ?", "", got) if not got.startswith("l'essere") else got
    own_pack(test, fearful=("frighten", "frightening", FEARFUL))
    test.assertEqual(en("کوچکی او را دیدم."), "smallness")
    test.assertEqual(en("زردی او را دیدم."), "yellowness")
    test.assertEqual(en("ترسناکی او را دیدم."), "being frightening")
    test.assertEqual(en("بلندی او را دیدم."), "height")
    test.assertEqual(en("کوچکی او را دیدم.", "it"), "l'essere piccolo")
    own_pack(test, fearful=("scari", "scary", FEARFUL))
    clear_read_caches()
    test.assertEqual(en("ترسناکی او را دیدم."), "scariness")


def a_unit_split_over_two_chunks(test, levels):
    """گردن … زد over two chunks: the unit's meaning on its first chunk ("beheaded"), the verb's own form on the second
    ("struck"), as an LLM writes it; never a chunk of a to-do sentence with no en."""
    import glossunits
    own_pack(test, fearful=("scari", "scary", FEARFUL))
    s = "جلاد وزیر را گردن زد."
    a, b = s.index("گردن"), s.index("زد")
    real = glossunits.units

    def units(code, sentence, **k):
        us = real(code, sentence, **{x: v for x, v in k.items() if x != "bounds"})
        if sentence != s:
            return us
        return [u for u in us if u["span"][0] < a] + [
            {"span": [a, b + 2], "pieces": [[a, a + 4], [b, b + 2]], "kind": "compound-verb", "lemma": "گردن زدن",
             "entry": None, "words": ["گردن", "زد"], "sort": "compound-verb", "sure": True, "source": "dictionary",
             "relation": "", "attested": True, "checked": "dictionary"}]
    with mock.patch.object(glossunits, "units", units):
        r = G.read_sentence("fa", "en", s, [[0, b - 1], [b, len(s)]], levels=levels)
    first, second = r["chunks"]
    test.assertIn("behead", first["en"])
    test.assertIn("struck", second["en"])
    test.assertNotIn("behead", second["en"])
    piece = [w for w in r["words"] if w["evidence"].get("piece_of")]
    test.assertEqual([w["evidence"]["piece_of"] for w in piece], ["گردن زدن"])
    test.assertTrue(second["voc"])


class Chooser(unittest.TestCase):
    def setUp(self):
        # the old line's rules (lib/glosspairs.json reads fa-en by the joint division where its two translators are
        # installed; TheLinePerPairIsData tests that): these tests pin the old line, whatever is installed
        p = mock.patch.object(G, "JOINT", False)
        p.start()
        self.addCleanup(p.stop)
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        d, cor = os.path.join(td.name, "dict"), os.path.join(td.name, "corpus")
        os.makedirs(d)
        os.makedirs(cor)
        for p in (mock.patch.object(lookup, "DICT_DIR", d), mock.patch.object(corpus, "CORPUS_DIR", cor),
                  mock.patch.object(wordpack, "CORPUS_DIR", cor),
                  mock.patch.object(LX, "LEXICON_DIR", os.path.join(td.name, "lexicon")),
                  mock.patch.dict(glosslevels.PROBES, {"analyzer": lambda code: False,
                                                       "translator": lambda code, gloss: False,
                                                       "labse": lambda code: False}),
                  mock.patch.dict(sys.modules, {"glossmodel": None})):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(LX.close_all)
        self.addCleanup(LX._EN_CACHE.clear)
        self.addCleanup(setattr, lookup._CONNS, "map", {})
        lookup._CONNS.map = {}
        c = sqlite3.connect(os.path.join(d, "fa.db"))
        c.executescript(lookup.SCHEMA)
        c.executemany("INSERT INTO entry (id, headword, pos, sense, translit) VALUES (?, ?, ?, ?, ?)", WORDS)
        c.executemany("INSERT INTO form (form, entry_id, note) VALUES (?, ?, ?)", FORMS)
        c.commit()
        c.close()
        self.cor = cor

    def pack(self):
        c = sqlite3.connect(os.path.join(self.cor, "fa-en.words.db"))
        c.executescript(PACK)
        c.executemany("INSERT INTO trans VALUES ('شیر', ?, ?, ?, ?, 0)", [("lion", "lion", 3, 0), ("milk", "milk", 3, 1)])
        c.executemany("INSERT INTO meaning VALUES ('شیر', ?, 1, ?, '', '', 'gloss')", [("lion", 0), ("milk", 1)])
        c.executemany("INSERT INTO sent (key, trans, src, at, len) VALUES ('شیر', ?, ?, ?, 3)",
                      [("lion", "شیر جنگل غرید", 0), ("lion", "یک شیر در جنگل", 3),
                       ("milk", "شیر نوشیدم", 0), ("milk", "کمی شیر نوشیدم", 4)])
        c.commit()
        c.close()

    def word(self, r, text):
        return next(w for w in r["words"] if w["lemma"] == text or w["unit"]["words"] == [text])

    def more_words(self):
        """The words of the two tests below, in the made-up Persian dictionary, and a made-up English one that says them
        in Italian and gives its verbs' past."""
        folder = lookup.DICT_DIR
        c = sqlite3.connect(os.path.join(folder, "fa.db"))
        words = [(20, "کوچک", "adj", "small\nyoung", "kučak"), (21, "زرد", "adj", "yellow", "zard"),
                 (22, "ترسناک", "adj", "scary\nfrightening", "tarsnāk"), (23, "بلند", "adj", "tall\nhigh", "boland"),
                 (24, "بلندی", "noun", "height", "bolandi"), (25, "گردن", "noun", "neck", "gardan"),
                 (26, "زدن", "verb", "to beat, hit, strike\nto play (an instrument)", "zadan"),
                 (27, "گردن زدن", "verb", "to behead", "gardan zadan"), (28, "جلاد", "noun", "executioner", "jallād"),
                 (29, "وزیر", "noun", "minister", "vazir"), (30, "دیدن", "verb", "to see", "didan")]
        c.executemany("INSERT INTO entry (id, headword, pos, sense, translit) VALUES (?, ?, ?, ?, ?)", words)
        c.executemany("INSERT INTO form (form, entry_id, note) VALUES (?, ?, ?)",
                      [(w[1], w[0], "") for w in words] + [("زد", 26, "past third-person singular"),
                                                           ("دیدم", 30, "past first-person singular")])
        c.commit()
        c.close()
        c = sqlite3.connect(os.path.join(folder, "en.db"))
        c.executescript(lookup.SCHEMA)
        c.executemany("INSERT INTO entry (id, headword, pos, sense) VALUES (?, ?, ?, ?)",
                      [(1, "small", "adj", "not large"), (2, "strike", "verb", "to hit"),
                       (3, "behead", "verb", "to cut off the head of")])
        c.executemany("INSERT INTO form (form, entry_id, note) VALUES (?, ?, ?)",
                      [("small", 1, ""), ("strike", 2, ""), ("struck", 2, "past"), ("behead", 3, ""),
                       ("beheaded", 3, "past")])
        c.executemany("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) "
                      "VALUES (1, 0, 0, 'not large', ?, ?, ?)", [("it", "piccolo", "piccolo"), ("fa", "کوچک", "کوچک")])
        c.commit()
        c.close()
        lookup._CONNS.map = {}
        clear_read_caches()

    def test_the_noun_making_endings(self):
        self.more_words()
        the_noun_making_endings(self, ["dictionary"])

    def test_a_unit_split_over_two_chunks_leaves_neither_empty(self):
        self.more_words()
        a_unit_split_over_two_chunks(self, ["dictionary"])

    def test_with_nothing_to_tell_the_first_sense_and_weak(self):
        r = G.read_sentence("fa", "en", "شیر نوشیدم")
        w = self.word(r, "شیر")
        self.assertEqual(w["equivalent"], "lion")
        self.assertTrue(w["evidence"]["weak"], w["evidence"])
        self.assertEqual(r["level"], ["dictionary"])

    def test_the_words_beside_it_in_human_translations(self):
        self.pack()
        for sentence, meant in (("شیر نوشیدم", "milk"), ("شیر در جنگل", "lion")):
            r = G.read_sentence("fa", "en", sentence)
            w = self.word(r, "شیر")
            self.assertEqual(w["equivalent"], meant, sentence)
            self.assertIn("neighbours", [x["w"] for x in w["evidence"]["witnesses"]])
            self.assertFalse(w["evidence"]["weak"], w["evidence"])
        self.assertEqual(r["level"], ["dictionary", "corpus"])

    def test_the_sentences_translation(self):
        r = G.read_sentence("fa", "en", "شیر بزرگ", context={"translation": "The milk is big."})
        w = self.word(r, "شیر")
        self.assertEqual(w["equivalent"], "milk")
        self.assertIn("translation", [x["w"] for x in w["evidence"]["witnesses"]])
        self.assertEqual(self.word(G.read_sentence("fa", "en", "شیر بزرگ"), "شیر")["equivalent"], "lion",
                         "without it, the first sense")
        self.assertIn("the translation uses it", w["how"])

    def test_the_chunks_phrase_and_vocabulary(self):
        s = "شیر در جنگل"
        r = G.read_sentence("fa", "en", s, [[0, 3], [4, len(s)]])
        first, second = r["chunks"]
        self.assertEqual(second["en"], "in forest")
        self.assertEqual(second["voc"], "\\dw{جنگل}{jangal} forest", "a grammar word gets no entry")
        self.assertEqual(first["evidence"]["en"]["from"], "composed")

    def test_a_vowelled_sentence_is_read_bare(self):
        # a book's fa may carry the vowelled pass's marks (جایِ بزرگ): the readers read the bare form, so the kasra
        # of the ezafe is not taken for an ending, and the words' spans come back in the sentence as it was given
        s = "جایِ بزرگ"
        r = G.read_sentence("fa", "en", s, [[0, len(s)]])
        place = self.word(r, "جا")
        self.assertEqual(s[place["span"][0]:place["span"][1]], "جایِ")
        self.assertEqual(r["chunks"][0]["voc"], G.read_sentence("fa", "en", "جای بزرگ")["chunks"][0]["voc"])

    def test_units_and_sound_read_the_sentence_as_written(self):
        # a reading edition's kasra is the ezafe: units and the sound line are given the vowelled sentence, and the
        # spans they give come back on the words as the rest reads them
        import glossunits
        import glosssound
        s = "جایِ بزرگ"
        seen = {"units": [], "line": []}
        real_u, real_l = glossunits.units, glosssound.line

        def units(code, sentence, **kw):
            seen["units"].append(sentence)
            return real_u(code, sentence, **kw)

        def line(code, sentence, **kw):
            seen["line"].append(sentence)
            return real_l(code, sentence, **kw)
        with mock.patch.object(glossunits, "units", units), mock.patch.object(glosssound, "line", line):
            r = G.read_sentence("fa", "en", s, [[0, len(s)]])
        self.assertIn(s, seen["units"])
        self.assertIn(s, seen["line"])
        self.assertEqual(s[self.word(r, "جا")["span"][0]:self.word(r, "جا")["span"][1]], "جایِ")

    def test_the_line_gets_the_translations_spelling_and_the_pages_register(self):
        # گرنجر: the sound line is given {word as written: the translation's spelling}; a video's line is spoken
        import glossunits
        import glosssound
        s = "هرمیون گرنجر به هری نگاه کرد."
        seen = []
        real_l, real_u = glosssound.line, glossunits.units

        def line(code, sentence, **kw):
            seen.append(kw)
            return real_l(code, sentence, **kw)

        def units(code, sentence, **kw):
            us = real_u(code, sentence, **kw)
            return [dict(u, kind="name", entry=None) if sentence[u["span"][0]:u["span"][1]] == "گرنجر" else u
                    for u in us]
        ctx = {"translation": {s: "Hermione Granger looked at Harry."}, "surface": "video"}
        with mock.patch.object(glosssound, "line", line), mock.patch.object(glossunits, "units", units):
            G.read_sentence("fa", "en", s, [[0, len(s)]], context=ctx, levels=["dictionary"])
        self.assertEqual((seen[0].get("names") or {}).get("گرنجر"), "Granger")
        self.assertEqual(seen[0].get("register"), "spoken")

    def test_a_name_the_region_repeats_is_given_to_units(self):
        # a word units guess is a name in two sentences of a region is given back as names=, so it is sure everywhere
        import glossunits
        got = []
        real = glossunits.units

        def units(code, sentence, **kw):
            got.append(kw.get("names"))
            out = real(code, sentence, **kw)
            return out
        region = [{"key": "a", "address": "1", "sentence": "زرتپرت آمد", "chunks": [
                      {"j": 0, "fa": "زرتپرت آمد", "span": [0, 10], "todo": True}]},
                  {"key": "b", "address": "2", "sentence": "زرتپرت رفت", "chunks": [
                      {"j": 0, "fa": "زرتپرت رفت", "span": [0, 10], "todo": True}]}]
        with mock.patch.object(glossunits, "units", units):
            G.gloss_units("fa", "en", region, levels=["dictionary"])
        self.assertTrue(any(n and "زرتپرت" in n for n in got), got)

    def test_an_ezafe_group_the_parse_alone_gives_is_not_sure(self):
        # a group with sure false makes the composed chunk weak: never written as sure
        import glossunits

        def weak(sure):
            with mock.patch.object(glossunits, "groups", lambda *a, **k: [{"kind": "ezafe", "units": [0, 1],
                                                                             "sure": sure, "span": [0, 8]}]), \
                    mock.patch.object(G, "_choose", self._strong(G._choose)):
                return G.read_sentence("fa", "en", "شیر بزرگ", levels=["dictionary"])["chunks"][0]["evidence"]["weak"]
        self.assertFalse(weak(True))
        self.assertTrue(weak(False))

    def test_a_genitive_in_the_translation_still_witnesses_the_word(self):
        # "Sami's birthday": the translation's "Sami's" names Sami (the dictionary's own meaning), not "Semitic"
        r = G.read_sentence("fa", "en", "شیر بزرگ", context={"translation": "The lion's cage is big."})
        self.assertEqual(self.word(r, "شیر")["equivalent"], "lion")
        self.assertIn("translation", [x["w"] for x in self.word(r, "شیر")["evidence"]["witnesses"]])

    def test_a_word_the_translation_spells_as_a_name_is_a_name(self):
        # سامي has an entry ("Semitic"); the translation says "Sami" and none of its meanings: a name, said as spelt;
        # with NAME_STRICT (the coordinator, 2026-12-24: 40 مشنگ "Ming") a word with an ordinary entry is made a name
        # only by the dictionary's name entry or the analyzer, never by the translation's capital alone
        from unittest import mock
        with mock.patch.object(G, "NAME_STRICT", False):
            r = G.read_sentence("fa", "en", "شیر آمد", [[0, 3], [4, 7]], context={"translation": "Shir came."})
            self.assertEqual(self.word(r, "شیر")["evidence"]["chose"], "name")
            self.assertEqual(r["chunks"][0]["en"], "Shir")
        r = G.read_sentence("fa", "en", "شیر آمد", [[0, 3], [4, 7]], context={"translation": "Shir came."})
        self.assertNotEqual(self.word(r, "شیر")["evidence"]["chose"], "name")
        # هری has only a name's English (Harry): the translation's Harry, whose consonants agree, makes it one
        r = G.read_sentence("fa", "en", "هری آمد", [[0, 3], [4, 7]], context={"translation": "Harry came."})
        self.assertEqual(self.word(r, "هری")["evidence"]["chose"], "name")
        r = G.read_sentence("fa", "en", "شیر آمد", [[0, 3], [4, 7]], context={"translation": "The lion came."})
        self.assertEqual(self.word(r, "شیر")["equivalent"], "lion")
        # a word only roughly like a name of the translation keeps its meaning: حضور is no Harry, بیات no TV
        cand = [{"eq": {"text": "presence"}, "witnesses": []}]
        self.assertFalse(G._spelt_as_name("حضور", {"words": ["حضور"], "kind": "word"}, cand,
                                          "They forgot about Dudley and Harry."))
        self.assertTrue(G._name_like("فوجي", "Fuji", strict=True))      # و a vowel, as in the loose test
        self.assertTrue(G._name_like("ليلى", "Layla", strict=True))     # ى the alif maqsura, a vowel
        cand = [{"eq": {"text": "stale"}, "witnesses": []}]
        self.assertFalse(G._spelt_as_name("بیات", {"words": ["بیات"], "kind": "word"}, cand, "Harry watched TV."))

    def test_a_name_claims_the_translations_word_most_like_it(self):
        # مشنگ said mašang, the translation "Many of the best were from Ming families": Ming, not "Many Ming"
        w = {"unit": {"_links": set(), "kind": "word", "words": ["مشنگ"]}, "evidence": {"chose": "name"},
             "equivalent": "", "said": "mašang"}
        tcase = ["Many", "of", "the", "best", "were", "from", "Ming", "families"]
        self.assertEqual(G._claims("en", w, [t.casefold() for t in tcase], tcase), {6})

    @staticmethod
    def _strong(choose):
        def chosen(*a, **k):
            w, end = choose(*a, **k)
            w["evidence"] = dict(w["evidence"], weak=False)
            return w, end
        return chosen

    def test_a_unit_of_words_no_source_explains_is_read_in_its_words(self):
        # the units lane may match a phrase in an own dictionary whose entry gives no short meaning (it.wiktionary's
        # «un giorno»): the chunk is then not left empty but read word by word, as each word reads alone
        import glossunits
        s = "شیر بزرگ"
        real = glossunits.units

        def units(code, sentence, **kw):
            if sentence == s:
                return [{"span": [0, len(s)], "pieces": [[0, 3], [4, len(s)]], "kind": "idiom", "lemma": s,
                         "entry": None, "words": s.split(), "sort": "idiom", "sure": False}]
            return real(code, sentence, **kw)
        with mock.patch.object(glossunits, "units", units):
            r = G.read_sentence("fa", "en", s)
        self.assertEqual([w["lemma"] for w in r["words"]], ["شیر", "بزرگ"])
        self.assertEqual(r["words"][0]["evidence"]["split"], s)
        self.assertTrue(r["chunks"][0]["en"].endswith("big"), r["chunks"][0]["en"])

    def test_the_part_of_the_translation_that_answers_a_chunk(self):
        # a translation is a witness: the part of it a chunk's words claim is the chunk's en (from "span") only where
        # every content word in it is one the lexicon holds for the chunk; else the composed phrase stands
        s = "شیر در جنگل"
        ch = [[0, 3], [4, len(s)]]
        r = G.read_sentence("fa", "en", s, ch, context={"translation": "The lion was in the forest."})
        self.assertEqual([c["en"] for c in r["chunks"]], ["The lion", "in the forest"])
        self.assertEqual([c["evidence"]["en"]["from"] for c in r["chunks"]], ["span", "span"])
        r = G.read_sentence("fa", "en", s, ch, context={"translation": "A cat sleeps in the dark forest."})
        self.assertEqual([c["en"] for c in r["chunks"]], ["lion", "in forest"], "a word nothing explains: composed")
        self.assertEqual([c["evidence"]["en"]["from"] for c in r["chunks"]], ["composed", "composed"])

    def test_a_span_is_never_smoothed(self):
        # the writing model's smooth is asked only of a chunk that stays composed (or part): a span is the
        # translation's own words and costs no question
        s = "شیر در جنگل"
        ch = [[0, 3], [4, len(s)]]
        asked = []
        with mock.patch.object(G, "_smooth", lambda c, g, en: asked.append(en)), \
                mock.patch.dict(G.SMOOTH_BY_SOURCE, {}, clear=True), \
                mock.patch.object(G, "_levels", lambda c, g, v, lv, _o=G._levels: (lambda got: (got[0], got[1] | {"writing"}))(_o(c, g, v, lv))):
            r = G.read_sentence("fa", "en", s, ch, context={"translation": "The lion was in the forest."})
            self.assertEqual([c["evidence"]["en"]["from"] for c in r["chunks"]], ["span", "span"])
            self.assertEqual(asked, [])
            r = G.read_sentence("fa", "en", s, ch, context={"translation": "A cat sleeps in the dark forest."})
            self.assertEqual(asked, ["lion", "in forest"])

    def test_a_persian_phrase_is_never_smoothed(self):
        # the five-level review: smooth made a Persian source worse at every size, and the gate "every unit sure"
        # too (fa-en 3 better, 8 worse; fa-it 3 better, 5 worse): it is off for Persian, the job earned or not
        s = "شیر در جنگل"
        asked = []
        with mock.patch.object(G, "_smooth", lambda c, g, en: asked.append(en)), \
                mock.patch.object(G, "_levels", lambda c, g, v, lv, _o=G._levels: (lambda got: (got[0], got[1] | {"writing"}))(_o(c, g, v, lv))):
            G.read_sentence("fa", "en", s, [[0, 3], [4, len(s)]], context={"translation": "A cat sleeps in the dark forest."})
            G.read_sentence("fa", "it", s, [[0, 3], [4, len(s)]], context={"translation": "Un gatto dorme."})
        self.assertEqual(asked, [])

    def test_the_translation_in_its_forms(self):
        # the learner's language's forms count: "lions" names lion, "drank" (listed in en.db or not) is no milk
        r = G.read_sentence("fa", "en", "شیر بزرگ", context={"translation": "The lions are big."})
        self.assertEqual(self.word(r, "شیر")["equivalent"], "lion")
        self.assertIn("translation", [x["w"] for x in self.word(r, "شیر")["evidence"]["witnesses"]])

    def test_the_sentence_models_links(self):
        # both meanings stand in the translation; the sentence model links شیر to "milk": the links decide
        fake = os.path.join(self.cor, "fake_sentmodel.py")
        with open(fake, "w", encoding="utf-8") as f:
            f.write("def status():\n    return {'installed': True, 'pin': 'x'}\n"
                    "def knows(code):\n    return True\n"
                    "class M:\n"
                    "    def links(self, items, layer):\n"
                    "        return [[[0, 4, 0.9]] for _ in items]\n"
                    "    def close(self):\n        pass\n"
                    "def open(say=None, cancel=None):\n    return M()\n")
        import glosstranslate
        with mock.patch.dict(os.environ, {"PARSEH_SENTMODEL_FAKE": fake}), \
                mock.patch.dict(glosslevels.PROBES, {"labse": lambda code: True}), \
                mock.patch.object(glosstranslate, "path_for", lambda c, g: os.path.join(self.cor, "t.mt.db")):
            self.addCleanup(glosstranslate.close_all)
            r = G.read_sentence("fa", "en", "شیر نوشیدم", context={"translation": "The lion and the milk."})
            self.assertIn("sentence", r["level"])
            w = self.word(r, "شیر")
        self.assertEqual(w["equivalent"], "milk")
        self.assertIn("links", [x["w"] for x in w["evidence"]["witnesses"]])

    def test_a_grammar_word_from_the_closed_list(self):
        # با: the dictionary's first short equivalent is "bah!"; the closed list of Persian's grammar words says "with"
        r = G.read_sentence("fa", "en", "با شیر")
        self.assertEqual(r["chunks"][0]["en"], "with lion")

    def test_the_copula_is_a_verb_not_a_word(self):
        # بود is "was" by its endings, never the dictionary's "to exist" nor "being"
        r = G.read_sentence("fa", "en", "شیر بزرگ بود")
        self.assertIn("was", r["chunks"][0]["en"].split())
        self.assertNotIn("exist", r["chunks"][0]["en"])

    def test_the_part_of_speech_alone_keeps_the_dictionarys_order(self):
        # the analyzer says ADJ and nothing else speaks: a late adjective sense (راه "contiguous") does not win over
        # the dictionary's first senses (path)
        with mock.patch.object(G, "_upos_at", lambda analysis, span: "ADJ"):
            r = G.read_sentence("fa", "en", "راه")
        self.assertEqual(self.word(r, "راه")["equivalent"], "path")

    def test_an_auxiliary_is_taken_into_its_verb(self):
        # a verb group (the participle and بودن): one verb said by template, the auxiliary glossed as nothing
        import glossunits
        s = "نوشیده بود"
        units = [{"span": [0, 6], "pieces": [[0, 6]], "kind": "word", "lemma": "نوشیدن", "entry": None,
                  "words": ["نوشیده"], "sort": "", "sure": True},
                 {"span": [7, 10], "pieces": [[7, 10]], "kind": "grammar", "lemma": "بودن", "entry": None,
                  "words": ["بود"], "sort": "", "sure": True}]
        ends = {"نوشیدن": [{"key": "form", "name": "he, she, perfect"}], "بودن": [{"key": "form", "name": "past"}]}
        import glossendings
        with mock.patch.object(glossunits, "units", lambda *a, **k: [dict(u) for u in units]), \
                mock.patch.object(glossunits, "groups", lambda *a, **k: [{"kind": "verb-group", "units": [0, 1]}]), \
                mock.patch.object(glossendings, "endings", lambda code, gloss, u, **k: ends.get(u["lemma"], [])), \
                mock.patch.object(G, "_form", lambda gloss, lemma, pos, want, default="": {
                    ("drink", frozenset({"past", "participle"})): "drunk"}.get((lemma, frozenset(want)),
                                                                               lemma if default == "" else default)):
            r = G.read_sentence("fa", "en", s)
        self.assertEqual(r["chunks"][0]["en"], "had drunk")

    def test_the_seams_answer_lands_as_glossland_takes_it(self):
        s = "شیر در جنگل"
        units = [{"key": "ch1:1", "address": {"at": "ch1:1"}, "sentence": s,
                  "chunks": [{"j": 0, "fa": "شیر", "words": "", "span": [0, 3], "todo": None, "vals": {}},
                             {"j": 1, "fa": "در جنگل", "words": "", "span": [4, len(s)], "todo": ["en"],
                              "vals": {}}]}]
        got = G.gloss_units("fa", "en", units)
        self.assertEqual(got[0]["chunks"][0], {"j": 0, "fa": "شیر"}, "a chunk not to do carries its text only")
        self.assertEqual(set(got[0]["chunks"][1]), {"j", "fa", "en", "evidence"}, "per field: only what was asked")
        self.assertEqual(G.landable(got), [{"at": "ch1:1", "chunks": [{"fa": "شیر"}, {"fa": "در جنگل",
                                                                                       "en": "in forest"}]}])

    def test_a_vocabulary_tool_asks_one_word(self):
        w = G.choose_at("fa", "en", "شیر در جنگل", [9, 10])
        self.assertEqual((w["lemma"], w["equivalent"], w["voc"]), ("جنگل", "forest", "\\dw{جنگل}{jangal} forest"))
        self.assertIsNone(G.choose_at("fa", "en", "شیر در جنگل", [3, 4]), "a space is no word")



def _read_caches():
    """The modules' caches: their dictionaries and sets named _UPPER that are EMPTY when the module is loaded
    (a table filled at load, like glossing._LATIN, is not one)."""
    import importlib
    out = []
    for name in ("glossunits", "glossendings", "lookup", "glossing"):
        fresh = importlib.util.find_spec(name)
        m = importlib.util.module_from_spec(fresh)
        fresh.loader.exec_module(m)
        for k, v in vars(m).items():
            if k.startswith("_") and k[1:2].isupper() and isinstance(v, (dict, set)) and not v:
                out.append((name, k))
    return out


_CACHES = []


# what is made from the dictionary's and the frequency list's files ALONE, whatever is read after (the list of the
# entries of several words, seconds to make for one language; the headwords; the ranks): made once for the class.  The
# engine empties them itself where a file changes (glossunits._fresh_dictionaries)
FROM_THE_FILES = {("glossunits", "_ENTRIES"), ("glossunits", "_FA_HEADS"), ("lookup", "_FREQ")}


def clear_read_caches(files=False):
    """Everything a sentence read before left behind; with `files`, also the tables made from the files."""
    import sys
    if not _CACHES:
        _CACHES.extend(_read_caches())
    import importlib
    for name, k in _CACHES:
        if files or (name, k) not in FROM_THE_FILES:
            getattr(importlib.import_module(name), k).clear()
    sys.modules["lookup"]._CONNS.__dict__.clear()


class OnTheInstalledDictionary(unittest.TestCase):
    """choose_at on the Persian dictionary installed in the checkout, as the pages lane drives it."""
    @classmethod
    def setUpClass(cls):
        # another suite's tests (test_glossunits) read a temporary dictionary and leave what they read in the
        # modules' caches: this class reads the installed one, so it starts from empty caches
        clear_read_caches(files=True)

    def setUp(self):
        clear_read_caches()             # and each test from none of another's sentences
        # the old line's rules (lib/glosspairs.json reads fa-en by the joint division where its two translators are
        # installed; TheLinePerPairIsData tests that): these tests pin the old line, whatever is installed
        p = mock.patch.object(G, "JOINT", False)
        p.start()
        self.addCleanup(p.stop)

    def test_a_two_tense_verb_takes_the_tense_the_translation_reads(self):
        # units name نمی‌خورد, می‌رسید "he, she, present or past continuous" where no verb beside settles it; the
        # sentence's translation does (fa-en 118 "It seemed difficult": the note was "you (pl.), present or he, she,
        # past continuous"): the note, the composed gloss and the model's question take the one form it reads
        needs_dictionaries(self, "en", "fa")
        def note(s, t, lemma):
            r = G.read_sentence("fa", "en", s, [[0, len(s)]], levels=["dictionary", "analyzer"],
                                context={"translation": t} if t is not None else None)
            w = next(w for w in r["words"] if w["lemma"].split()[-1:] == [lemma])   # به نظر رسیدن, table heads on
            return [e["name"] for e in w["endings"] if e.get("key") == "form"], r["chunks"][0]["en"]
        s = "او غذا نمی‌خورد."
        got, en = note(s, "He was not eating food.", "خوردن")
        self.assertEqual(got, ["he, she, past continuous"])
        self.assertIn("was not eating", en)
        got, en = note(s, "He does not eat food.", "خوردن")
        self.assertEqual(got, ["he, she, present"])
        # units name the likelier tense first (units 698477b6: past continuous)
        self.assertEqual(note(s, "", "خوردن")[0], ["he, she, past continuous or present"], "nothing settles it")
        self.assertEqual(note(s, "He was hungry but he does not eat.", "خوردن")[0],
                         ["he, she, past continuous or present"], "a translation of both tenses settles nothing")
        # an alternative of another person is taken only where the translation's subject agrees with it: a wrong
        # person is worse than both (harry-potter-1 «می‌لرزید» "Hagrid's shoulders are shaking." took "you (pl.)")
        both = ["he, she, past continuous or you (pl.), present"]
        self.assertEqual(note("شانه‌های هاگرید می‌لرزید.", "Hagrid's shoulders are shaking.", "لرزیدن")[0], both)
        self.assertEqual(note("«چیزی از چرخ‌دستی من نمی‌خرید؟»", "Didn't you buy anything from my cart?",
                              "خریدن")[0], both)
        self.assertEqual(note("«چیزی از چرخ‌دستی من نمی‌خرید؟»", "Won't you buy anything from my cart?",
                              "خریدن")[0], ["you (pl.), present"])
        s = "آن روز بعد از ظهر تمرکز روی کارش دشوار به نظر می‌رسید."
        self.assertEqual(note(s, "It seemed difficult to concentrate on her work that afternoon.", "رسیدن")[0],
                         ["he, she, past continuous"])

    def test_a_table_head_joins_only_where_a_translation_says_one_of_its_meanings(self):
        # dict's translation-table heads joined wrongly (نمایش دادن "flaunt" in "was screened"): a table head is kept
        # only where a translation of the sentence holds every word of one of its meanings, by lemma ("seemed":
        # seem); else it is read as its words; with no translation at all it is never joined
        needs_dictionaries(self, "en", "fa")
        import tableheads
        keep = tableheads.TABLE_HEADS
        tableheads.TABLE_HEADS = True
        self.addCleanup(setattr, tableheads, "TABLE_HEADS", keep)

        def lemmas(s, t, levels=("dictionary", "analyzer")):
            r = G.read_sentence("fa", "en", s, [[0, len(s)]], levels=list(levels),
                                context={"translation": t} if t is not None else None)
            return [w["lemma"] for w in r["words"]]
        s = "دشوار به نظر می‌رسید."
        self.assertIn("به نظر رسیدن", lemmas(s, "It seemed difficult."))
        self.assertNotIn("به نظر رسیدن", lemmas(s, "It was difficult."))
        self.assertNotIn("به نظر رسیدن", lemmas(s, None), "no translation: no table head")
        import glossunits
        self.assertNotIn("به نظر رسیدن", [u["lemma"] for u in glossunits.units("fa", "دشوار به نظر می‌رسید.")],
                         "a bare call of units, which confirms nothing, joins no table head")
        s = "فیلم دیروز نمایش داده شد."
        got = lemmas(s, "The film was screened yesterday.")
        self.assertNotIn("نمایش دادن", got)
        self.assertIn("نمایش", got, "read as its words")
        self.assertIn("به اسم", lemmas("و به اسم تحصیل", "And in the name of education"))

    def test_a_table_meaning_is_matched_through_hyphens_possessives_and_contractions(self):
        # dict's German run: three refusals were the matcher's (nonrenewable / non-renewable, eat one's fill / ate his
        # fill, can't wait / couldn't wait)
        needs_dictionaries(self, "de", "en")
        from unittest import mock
        for m, t in (("nonrenewable", "It is a non-renewable resource."), ("eat one's fill", "He ate his fill."),
                     ("can't wait", "She couldn't wait any longer."), ("to look after oneself", "He looks after himself."),
                     ("nonrenewable", "It is a non renewable resource."), ("non-renewable", "a nonrenewable fuel"),
                     ("lose one's temper", "They lost their temper.")):
            with mock.patch.object(G, "_table_meanings", return_value=[m]):
                self.assertEqual(G._table_confirmed("de", "en", "x y", [t]), m, (m, t))
        with mock.patch.object(G, "_table_meanings", return_value=["can't wait"]):
            self.assertIsNone(G._table_confirmed("de", "en", "x y", ["She could wait."]), "the negation is a word")

    def test_no_word_is_dropped_from_a_composed_gloss(self):
        # «آنگاه به سوی پروفسور مک‌گونگال و هاگرید بازگشت.»: a name of a sign stands in its own sound (Mekgungāl, by
        # its title); since the ruling of 2026-12-24 (SOUND_NEVER_MEANING) a word nothing explains and no sign
        # makes a name says nothing ("porofosor" is no meaning), and a name the translation says is heard (Hagrid)
        needs_dictionaries(self, "en", "fa")
        s = "آنگاه به سوی پروفسور مک‌گونگال و هاگرید بازگشت."
        en = G.read_sentence("fa", "en", s, [[0, len(s)]], levels=["dictionary", "analyzer"])["chunks"][0]["en"]
        self.assertIn("Mekgungāl", en)
        if G.SOUND_NEVER_MEANING:
            self.assertNotIn("porofosor", en)
            self.assertIn("[…]", en)            # a0.8.10: and its place is shown, never closed up in silence
        r = G.read_sentence("fa", "en", s, [[0, len(s)]], levels=["dictionary", "analyzer"],
                            context={"translation": "Then he went back to Professor McGonagall and Hagrid."})
        self.assertIn("Hagrid", r["chunks"][0]["en"])

    def test_a_book_keeps_its_names_and_spells_each_as_its_commonest_rendering(self):
        # the owner, 2026-12-24: "a book should keep a own list of names and reuse it across that book" -- the
        # translator wrote Hagrid twice and Haggard once (fa-en 108): Hagrid everywhere in that book, with no
        # translation too; a word the book repeats and no dictionary has is a name by that sign
        needs_dictionaries(self, "en", "fa")
        units = [{"key": "k%d" % n, "address": {}, "sentence": s, "chunks": [{"j": 0, "fa": s, "span": [0, len(s)],
                                                                          "todo": True}]}
                 for n, s in enumerate(("هاگرید آمد.", "هاگرید رفت.", "هاگرید خندید."))]
        tr = {"هاگرید آمد.": "Hagrid came.", "هاگرید رفت.": "Hagrid left.", "هاگرید خندید.": "Haggard laughed."}
        book = G.book_names("fa", "en", units, translation=tr)
        self.assertEqual(book, {"هاگرید": "Hagrid"})
        r = G.read_sentence("fa", "en", "هاگرید خندید.", [[0, 13]], levels=["dictionary", "analyzer"],
                            context={"translation": "Haggard laughed.", "names": ["هاگرید"], "book_names": book})
        self.assertIn("Hagrid", r["chunks"][0]["en"])
        self.assertNotIn("Haggard", r["chunks"][0]["en"])
        r = G.read_sentence("fa", "en", "چشم هاگرید", [[0, 10]], levels=["dictionary", "analyzer"],   # fa-en 12:
                            context={"translation": "Haggard's eye", "names": ["هاگرید"], "book_names": book})
        self.assertIn("Hagrid's", r["chunks"][0]["en"])          # "Filch's eyes", never "Filch eyes"
        w = next(x for x in r["words"] if x["unit"].get("words") == ["هاگرید"])
        self.assertEqual((w["evidence"]["chose"], w.get("name_sign"), w.get("spelt")), ("name", "book", "Hagrid"))
        r = G.read_sentence("fa", "en", "هاگرید آمد", [[0, 6], [7, 10]], levels=["dictionary", "analyzer"],
                            context={"names": ["هاگرید"], "book_names": book})
        self.assertEqual(r["chunks"][0]["en"], "Hagrid")
        from unittest import mock
        with mock.patch.object(G, "NAME_BOOK", False):
            r = G.read_sentence("fa", "en", "هاگرید آمد", [[0, 6], [7, 10]], levels=["dictionary", "analyzer"],
                                context={"names": ["هاگرید"], "book_names": book})
            self.assertEqual(r["chunks"][0]["en"], "Hāgrid")

    def test_a_grammar_word_takes_the_meaning_the_translation_confirms_before_the_lists_word(self):
        # fa-en 87 «بعد با حالت» "after with the state", the translation "And then I'd say it": glossphrase's one
        # word (بعد after, دیگر other) is a fallback; a listed meaning the translation confirms comes first
        needs_dictionaries(self, "en", "fa")
        s = "بعد با حالت شمرده و بلند می‌گفتم"
        r = G.read_sentence("fa", "en", s, [[0, len(s)]], levels=["dictionary", "analyzer"],
                            context={"translation": "And then I'd say it out loud"})
        w = next(x for x in r["words"] if x["lemma"] == "بعد")
        self.assertEqual((w.get("marker"), w["equivalent"]), (None, "then"))
        self.assertNotIn("\\dw{بعد}", r["chunks"][0]["voc"])         # a grammar word's vocabulary line: as before
        s = "دیگر همه‌چیز تمام شده بود."                                # nothing confirms a meaning: the list's word
        r = G.read_sentence("fa", "en", s, [[0, len(s)]], levels=["dictionary", "analyzer"],
                            context={"translation": "It was all over."})
        self.assertEqual(next(x for x in r["words"] if x["lemma"] == "دیگر").get("marker"), "other")

    def test_a_word_said_twice_is_claimed_inside_its_own_chunks_piece(self):
        # fa-en 58 «و یک دستگاه ویدئو», the translation "… a video camera, … and a video machine were among …":
        # ویدئو claimed the first "video" too, and the chunk's span ran from it over three other chunks
        tw = ["a", "chair", "bike", "a", "video", "camera"] + ["x"] * 8 + ["and", "a", "video", "machine", "were"]
        claimed = {4: {21}, 16: {21}, 17: {20}}
        got = G._settled(claimed, {1: (3, 5), 6: (14, 17)}, {20: 6, 21: 6, 5: 1}, tw)
        self.assertEqual(sorted(got), [16, 17])
        claimed = {4: {21}, 17: {20}}       # said once, outside every piece: kept as before
        self.assertEqual(sorted(G._settled(claimed, {6: (14, 17)}, {20: 6, 21: 6}, tw)), [4, 17])

    def test_a_span_holds_a_meaning_of_several_words_whole_and_the_chunks_modal(self):
        # fa-en 29 «الان باید» glossed "right" (the translation's "…, right?"): "right now" is not "right"; and
        # the translation's "must" (باید) belongs in the chunk's span
        now = {"equivalent": "now", "alts": [{"equivalent": "right now"}], "evidence": {"chose": "sense"}}
        must = {"equivalent": "to must", "aux": "باید", "evidence": {"chose": "grammar"}}
        tw = ["he", "must", "be", "the", "same", "age", "as", "dudley", "right"]
        self.assertFalse(G._span_whole("en", [now, must], [0, 1], 8, 8, tw))
        self.assertFalse(G._span_whole("en", [now], [0], 8, 8, tw))
        self.assertTrue(G._span_whole("en", [now, must], [0, 1], 0, 9, tw + ["now"]))
        tw2 = ["it", "must", "be", "right", "now"]
        self.assertTrue(G._span_whole("en", [now, must], [0, 1], 1, 4, tw2))
        # de-en 23.2 «Ihnen auf allen Ihren Wegen nachzulaufen»: «alle»'s "all and sundry" is no reason to refuse
        # "to follow you in all your ways", where its "all" is one word of five; 120.0 «der» "that one" likewise
        alle = {"equivalent": "everybody", "alts": [{"equivalent": "all and sundry"}], "evidence": {"chose": "sense"}}
        tw3 = ["to", "follow", "you", "in", "all", "your", "ways"]
        self.assertTrue(G._span_whole("en", [alle], [0], 0, 6, tw3))
        der = {"equivalent": "the", "alts": [{"equivalent": "that one"}], "evidence": {"chose": "sense"}}
        self.assertTrue(G._span_whole("en", [der], [0], 0, 4, ["the", "second", "one", "was", "sam"]))
        if G.WHOLE_MEANING:
            words = [dict(now, unit={"kind": "word"}, span=[0, 4]), dict(must, unit={"kind": "grammar"}, span=[5, 9])]
            self.assertIsNone(G._span_accept("en", words, [0, 1], 0, 8, 8, {}, " ".join(tw),
                                             [(0, 1)] * len(tw), tw))

    def test_a_negative_meaning_wants_a_negated_sentence_and_a_negated_one_its_negative_meaning(self):
        # fa-en 24 «اصلا به‌کلی» "not at all completely", the translation "I had completely forgotten": nothing
        # negates the sentence, so "not at all" gives way to "at all"; دیگر beside a negated verb (نمی‌کرد, the
        # endings' negative) is "anymore", where it stands alone "other"
        needs_dictionaries(self, "en", "fa")
        s = "من اصلا به‌کلی فراموش کرده بودم."
        r = G.read_sentence("fa", "en", s, [[0, len(s)]], levels=["dictionary", "analyzer"],
                            context={"translation": "I had completely forgotten."})
        self.assertEqual(next(w for w in r["words"] if w["lemma"] == "اصلا")["equivalent"], "at all")
        s = "عمو ورنون دیگر او را زندانی نمی‌کرد."
        r = G.read_sentence("fa", "en", s, [[0, len(s)]], levels=["dictionary", "analyzer"])
        self.assertIn(next(w for w in r["words"] if w["lemma"] == "دیگر")["equivalent"],
                      ("anymore", "any longer", "no more"))
        self.assertTrue(G.NEG_EQ.search("not at all") and G.NEG_EQ.search("never") and G.NEG_EQ.search("can't"))
        self.assertFalse(G.NEG_EQ.search("at all") or G.NEG_EQ.search("notably") or G.NEG_EQ.search("know"))

    def test_the_parses_part_of_speech_beats_a_sense_with_none_and_the_line_gives_a_missing_sound(self):
        # fa-en 95 «دایم چشم به‌راه» "permanent waited": the own dictionary's first line of دایم has no part of
        # speech ("permanent"), the parse says ADV, and the adverb's "always" is listed; its head sound is under دائم
        needs_dictionaries(self, "en", "fa")
        s = "دراین اطاق که هردم برای من تنگ‌تر و تاریک‌تر از قبر می‌شد دایم چشم به‌راه زنم بودم؛ ولی او هرگز نمی‌آمد."
        r = G.read_sentence("fa", "en", s, None, levels=["dictionary", "analyzer"])
        self.assertEqual(next(w for w in r["words"] if w["lemma"] == "دایم")["equivalent"], "always")
        self.assertIn("\\dw{دایم}{dāyem} always", r["chunks"][0]["voc"])

    def test_the_pieces_of_a_join_no_dictionary_lists_are_marked_one_unit(self):
        # fa-en 119 «دست کردم»: units join دست + کردن, no dictionary has دست کردن; its pieces are read alone and
        # marked `joined`, for the writer to be told they are one unit with no listed meaning
        needs_dictionaries(self, "en", "fa")
        s = "دست کردم جیبم کرایۀ کالسکه‌چی را بپردازم، دوقران و یک‌عباسی بیشتر توی جیبم نبود."
        r = G.read_sentence("fa", "en", s, [[0, 8], [9, len(s)]], levels=["dictionary", "analyzer"])
        self.assertEqual([w.get("joined") for w in r["words"][:3]], ["دست کردن", "دست کردن", None])

    def test_a_composed_gloss_has_no_label_of_ours_and_keeps_a_compound_nouns_plural(self):
        # fa-en 45, 74 "… self (obj.)"; 103 «چوب‌دستی‌های» "walking stick": the label is no English, the endings'
        # plural is said on the compound's last word
        needs_dictionaries(self, "en", "fa")
        r = G.read_sentence("fa", "en", "او کتاب را خواند.", None, levels=["dictionary", "analyzer"])
        self.assertNotIn("(obj.)", r["chunks"][0]["en"])
        r = G.read_sentence("fa", "en", "وسط همه‌ی چوب‌دستی‌های اولیواندر", None, levels=["dictionary", "analyzer"])
        self.assertIn("walking sticks", r["chunks"][0]["en"])

    def test_a_pronoun_the_object_marker_follows_is_said_as_an_object_and_the_marker_takes_no_sense(self):
        # fa-en 89 «دیگر او را»: "him", never "he" (the marker unsaid in the meaning line still marks the object);
        # 50, 102: را is a label of ours, never its dictionary sense "about"
        needs_dictionaries(self, "en", "fa")
        r = G.read_sentence("fa", "en", "دیگر او را زندانی نمی‌کردند.", None, levels=["dictionary", "analyzer"],
                            context={"translation": "They no longer imprisoned him."})
        self.assertRegex(r["chunks"][0]["en"], r"\bhim\b")
        self.assertNotRegex(r["chunks"][0]["en"], r"\bhe\b")
        r = G.read_sentence("fa", "en", "گویی حضور دادلی و هری را", None, levels=["dictionary", "analyzer"],
                            context={"translation": "as if about Dudley and Harry"})
        self.assertNotIn("about", r["chunks"][0]["en"])

    def test_an_unconfirmed_grammar_word_is_offered_to_the_writer_with_its_senses(self):
        own_pack(self, **{"دیگر": [("other", "other", ("یک روز دیگر", "کتاب دیگر را بده", "راه دیگر")),
                                   ("anymor", "anymore", ("دیگر نمی‌آید", "دیگر او را ندیدم"))]})
        # fa-en 129 «دیگر همه‌چیز»: nothing confirms a sense of دیگر; the arm says no word of ours ("other") and
        # gives the writer the listed senses
        needs_dictionaries(self, "en", "fa")
        needs_writer(self)
        with mock.patch.object(G, "GRAMMAR_TO_WRITER", True), mock.patch.object(G, "_ask_writing",
                                                                               lambda *a: (a[4], a[5])):
            r = G.read_sentence("fa", "en", "دیگر همه‌چیز تمام شد.", None,
                                levels=["dictionary", "analyzer", "writing"],
                                context={"translation": "It was all over."})
        w = r["words"][0]
        self.assertEqual(w["equivalent"], "")
        self.assertTrue(w.get("offered"))
        self.assertIn("anymore", [a["equivalent"] for a in w["alts"]])

    def test_a_gloss_against_the_verbs_endings_is_composed_from_the_chunks_own_words(self):
        # fa-en 25 «انداخته اند؟» (they, perfect): never the translation's "have we been thrown?" nor its borrowed
        # "been thrown", whether a span or a composed gloss carries it
        needs_dictionaries(self, "en", "fa")
        s = "چرا ما را به این زندان مرگ انداخته اند؟"
        i = s.index("انداخته")
        tr = "Why have we been thrown into this prison of death?"
        real = G._borrow

        def borrow(gloss, words, k, *a):            # the sentence model's links borrow the translation's verb
            if words[k]["lemma"] == "انداختن" and G.BORROW:
                return "been thrown", (tr.index("been"), tr.index("into") - 1)
            return real(gloss, words, k, *a)
        with mock.patch.object(G, "_borrow", borrow), mock.patch.object(G, "VERB_FITS", True):   # off by default
            r = G.read_sentence("fa", "en", s, [[0, i], [i, len(s)]], levels=["dictionary", "analyzer"],
                                context={"translation": tr})
        self.assertNotIn("been", r["chunks"][1]["en"])
        self.assertIn("thrown", r["chunks"][1]["en"])

    def test_a_span_whose_subject_the_verbs_endings_deny_is_refused(self):
        # Design 1 switch 2 (PERSON_AGREES), fa-en 25 «انداخته اند؟» (they): never the translation's "have we been
        # thrown?"; the refusal alone, without VERB_FITS's composed retry; the voice is not its check
        s = "چرا ما را به این زندان مرگ انداخته اند؟"
        i = s.index("انداخته")
        r = G.read_sentence("fa", "en", s, [[0, i], [i, len(s)]], levels=["dictionary", "analyzer", "sentence"],
                            context={"translation": "Why have we been thrown into this prison of death?"})
        self.assertNotRegex(r["chunks"][1]["en"], r"\bwe\b")
        f = lambda t: [{"endings": [{"key": "they"}], "unit": {"kind": "word"}, "equivalent": "to throw",
                        "upos": "VERB", "absorbed": None, "marker": None, "aux": None}]
        with mock.patch("glossphrase.features", lambda e: {"p": 3, "num": "pl"}):
            self.assertTrue(G._verb_fits("en", f(0), [0], "have been thrown".split(), person_only=True),
                            "the voice is not the person's check")
            self.assertFalse(G._verb_fits("en", f(0), [0], "have we been thrown".split(), person_only=True))

    def test_a_span_ends_on_the_chunks_own_words_not_the_next_clauses_first(self):
        # fa-en 126 «آهنگ پرمعنی که»: "a meaningful song in" (in which ...): the "in" is the next clause's
        self.assertEqual(G._span_end_trim("a meaningful song in", ["song", "full of meaning", "that"]),
                         "a meaningful song")
        self.assertIsNone(G._span_end_trim("a song that", ["song", "that"]), "a word the chunk says stays")
        w = lambda eq, marker=None: {"equivalent": eq, "marker": marker, "alts": []}
        self.assertIn("that", G._own_said([w("to believe"), w("", "that")], [0, 1]),
                      "57 «معتقد بود که»: که's that is the chunk's own")
        self.assertIn("who", G._own_said([w("", "that")], [0]), "109 «هری، که»: Even Harry, who")

    def test_a_dictionary_word_the_books_translations_spell_as_one_name_is_a_name_of_that_book(self):
        # fa-en 134 ران: "thigh" in the dictionary, Ron in harry-potter-1; at least 3 sentences, 2 in 3 of its
        # uses, and once capitalised away from a sentence's start
        needs_dictionaries(self, "en", "fa")
        S = ["ران گفت نه.", "هری و ران رفتند.", "ران خندید.", "ران خسته بود.", "ران آمد.", "پای ران درد می‌کرد."]
        T = ["Ron said no.", "Harry and Ron went.", "Ron laughed.", "Ron was tired.", "Ron came.", "His thigh hurt."]
        units = [{"sentence": x, "key": str(i), "chunks": []} for i, x in enumerate(S)]
        book = G.book_names("fa", "en", units, translation=dict(zip(S, T)), region=[])
        self.assertEqual(book.get("ران"), "Ron")
        T2 = ["Ron said no.", "Then they went.", "Ron laughed.", "Ron was tired.", "Ron came.", "His thigh hurt."]
        self.assertNotIn("ران", G.book_names("fa", "en", units, translation=dict(zip(S, T2)), region=[]),
                         "a capital only at a sentence's head is no name")
        r = G.read_sentence("fa", "en", "ران خندید.", [[0, 3]], levels=["dictionary", "analyzer"],
                            context={"translation": "Ron laughed.", "book_names": book})
        self.assertEqual(r["words"][0]["evidence"]["chose"], "name")
        for w, spelt in (("عربی", "Arabic"), ("شیخ", "Sheikh"), ("ماما", "Mama")):   # English capitalises these
            S4 = ["%s گفت نه." % w, "هری و %s رفتند." % w, "%s خندید." % w]
            T4 = ["%s said no." % spelt, "Harry and %s went." % spelt, "%s laughed." % spelt]
            self.assertNotIn(w, G.book_names("fa", "en", [{"sentence": x, "key": str(i), "chunks": []} for i, x in
                                                          enumerate(S4)], translation=dict(zip(S4, T4)), region=[]),
                             "%s: one of its own meanings, capitalised" % spelt)
        S5 = ["بیل گفت نه.", "هری و بیل رفتند.", "بیل خندید."]     # Bill stays: a name sense is no ordinary meaning
        T5 = ["Bill said no.", "Harry and Bill went.", "Bill laughed."]
        self.assertEqual(G.book_names("fa", "en", [{"sentence": x, "key": str(i), "chunks": []} for i, x in
                                                   enumerate(S5)], translation=dict(zip(S5, T5)), region=[]).get("بیل"),
                         "Bill")
        S7 = ["در خیابان پریوت درایو.", "خانه پریوت درایو بود.", "او به درایو رفت.", "لی آمد.", "لی رفت.", "لی خندید."]
        T7 = ["On Privet Drive.", "The house was on Privet Drive.", "He went to Privet Drive.",
              "Lee Jordan came.", "Then Lee Jordan left.", "Lee laughed."]
        got = G.book_names("fa", "en", [{"sentence": x, "key": str(i), "chunks": []} for i, x in enumerate(S7)],
                           translation=dict(zip(S7, T7)), region=["پریوت"])
        self.assertNotIn("درایو", got, "Drive: always second in Privet Drive, part of a place's name")
        self.assertEqual(got.get("لی"), "Lee", "Lee Jordan: Lee stands first, a name")
        S6 = ["خانم هوچ گفت نه.", "خانم هوچ رفت.", "هوچ خندید.", "هوچ آمد.", "هوچ نشست.", "هوچ دوید."]
        T6 = ["Mrs. Hutch said no.", "Mrs. Hutch left.", "Hutch laughed.", "Hooch came.", "Hooch sat.", "Hutch ran."]
        got = G.book_names("fa", "en", [{"sentence": x, "key": str(i), "chunks": []} for i, x in enumerate(S6)],
                           translation=dict(zip(S6, T6)), region=["هوچ"])
        self.assertEqual(got.get("هوچ"), "Hooch", "harry-potter-1 16: the spelling nearest huč, not the commonest")
        S3 = ["رون گفت نه.", "هری و رون رفتند.", "رون خندید."]      # harry-potter-1 رون: a form with no head sound
        T3 = ["Ron said no.", "Harry and Ron went.", "Ron laughed."]
        self.assertEqual(G.book_names("fa", "en", [{"sentence": x, "key": str(i), "chunks": []} for i, x in
                                                   enumerate(S3)], translation=dict(zip(S3, T3)), region=[]).get("رون"),
                         "Ron")

    def test_the_grammar_rule_speaks_over_the_dictionary_for_one_word_never_for_a_piece(self):
        # the coordinator 12-25: the rule's reading for a ONE-word function word beats the dictionary's equivalent (hi
        # इतना "so", de dergleichen: entries the readers called wrong); a unit of several pieces whose first piece the
        # parse tags (ب جريمة) keeps its own meaning, and a Never gloss answer for it removes nothing
        def w(words, lemma, eq, rule, upos="DET"):
            return {"unit": {"kind": "word", "lemma": lemma, "words": words, "span": [0, 5]}, "lemma": lemma,
                    "upos": upos, "equivalent": eq, "endings": [], "sound": "", "senses_any": [{"text": eq}],
                    "voc_rule": rule, "evidence": {"chose": "none"}}
        rule = lambda g: {"gloss": g, "base": None, "label": ""}
        self.assertEqual(G._voc("hi", w(["इतना"], "इतना", "so much", rule("so")), "itnā"), "\\dw{इतना}{itnā} so")
        self.assertEqual(G._voc("de", w(["dergleichen"], "dergleichen", "the like", rule("such")), ""),
                         "\\dw{dergleichen}{} such")
        self.assertEqual(G._voc("hi", w(["इतना"], "इतना", "so much", None), "itnā"), "")
        clitic = w(["ب", "جريمة"], "جريمة", "crime", rule("with"), upos="ADP")
        self.assertEqual(G._voc("ar", clitic, "jarīma"), "\\dw{جريمة}{jarīma} crime")
        self.assertEqual(G._voc("ar", dict(clitic, voc_rule=None), "jarīma"), "\\dw{جريمة}{jarīma} crime")

    def test_the_grammar_rule_never_gives_a_name_an_entry(self):
        # grammar's NameNoEntry (ca «si en Tom»: en + Tom tagged a function word took "tome" under GRAMMAR_VOC): the
        # rule is never asked for a word the engine calls a name; a function word that is no name keeps it
        u = {"kind": "word", "lemma": "Tom", "words": ["en", "Tom"], "span": [9, 15]}
        w = lambda chose: {"unit": u, "lemma": "Tom", "upos": "DET", "equivalent": "", "endings": [], "sound": "",
                           "senses_any": [{"text": "tome"}], "voc_rule": {"gloss": None, "base": None, "label": ""},
                           "evidence": {"chose": chose}}
        self.assertEqual(G._voc("ca", w("name"), ""), "")
        self.assertEqual(G._voc("ca", w("none"), ""), "\\dw{Tom}{} tome")

    def test_a_number_stays_in_the_line_as_written_and_gets_no_entry(self):
        # the names measure (2026-12-25): with NAMES_BY_SIGN a digit is no name any more, and «如果一个人有11只羊» lost
        # its 11 ("be but caprine"; both readers: wrong); a number is said as written, with no vocabulary entry
        needs_dictionaries(self, "zh", "en")
        for s in ("如果一个人有11只羊。", "预定于 11 月 6 日推出。"):
            c = G.read_sentence("zh", "en", s, [[0, len(s)]], levels=["dictionary"])["chunks"][0]
            self.assertIn("11", c["en"], s)
            self.assertNotIn("\\dw{11}", c["voc"], s)
        # its edges (the coordinator): Persian or Arabic digits into English as 12; a time or a date with its
        # separators kept whole; a number with a letter glued on (2006م) or written in characters (十一) is no number
        number = lambda code, s: [s[w["span"][0]:w["span"][1]] for w in G.read_sentence(
            code, "en", s, [[0, len(s)]], levels=["dictionary"])["words"] if w["evidence"]["chose"] == "number"]
        needs_dictionaries(self, "fa", "en")
        s = "او ۱۲ کتاب دارد."
        self.assertIn("12", G.read_sentence("fa", "en", s, [[0, len(s)]], levels=["dictionary"])["chunks"][0]["en"])
        self.assertEqual(number("fa", "ساعت 10:30 است."), ["10:30"])
        self.assertEqual(number("zh", "他有十一只羊。"), [])
        needs_dictionaries(self, "ar", "en")
        self.assertEqual(number("ar", "وُلد في 2006م."), [])

    def test_a_chosen_sense_says_where_in_which_dictionary_it_stands(self):
        # pages' keep-list (2026-12-25): a stored word keeps its sense by source, entry and line -- the id is this
        # lexicon's row, renumbered when a head is compiled again and different on every install
        needs_dictionaries(self, "fa", "en")
        import glosslexicon
        w = G.read_sentence("fa", "en", "کتاب خوبی است.", [[0, 14]], levels=["dictionary"])["words"][0]
        row = next(s for s in glosslexicon.senses("fa", "en", w["lemma"]) if s["id"] == w["sense"]["id"])
        self.assertEqual((w["sense"]["source"], w["sense"]["entry"], w["sense"]["line"]),
                         (row["origin"], row["entry"], row["line"]))

    def test_a_grammar_word_a_digit_or_a_common_word_is_no_name_of_the_book_by_repetition(self):
        # the coordinator, 2026-12-25: repetition is no name's evidence on its own.  A grammar word of the language is
        # never a name of the book, whether a name of several words holds it (Catalan «en Tom»: the article) or the
        # dictionary has no entry for it (Spanish «tus»); a digit never (Chinese 9); a word with a common meaning is
        # no name on units' guess and repetition alone (دیگران «others»); a list handed in keeps none of them
        needs_dictionaries(self, "ca", "es", "zh", "fa")

        def units(S):
            return [{"key": "s%d" % k, "address": {}, "sentence": s,
                     "chunks": [{"j": 0, "fa": s, "span": [0, len(s)], "todo": True}]} for k, s in enumerate(S)]
        S = ["En Tom va arribar tard.", "Ahir vaig parlar amb en Tom.", "La Maria i en Tom són amics."]
        ca = G._repeated_names("ca", None, units(S))
        self.assertIn("Tom", ca)
        self.assertFalse({"en", "la"} & {x.casefold() for x in ca}, ca)
        self.assertNotIn("En", G.book_names("ca", "en", units(S), translation=dict.fromkeys(S, ""),
                                            region=["En", "Tom"]))
        self.assertNotIn("tus", G._repeated_names("es", None, units(["Dame tus libros.", "¿Dónde están tus llaves?"])))
        self.assertNotIn("9", G._repeated_names("zh", None, units(["我有9个苹果。", "他有9本书。"])))
        self.assertNotIn("دیگران", G._repeated_names("fa", None, units(["دیگران آمدند.", "دیگران رفتند.",
                                                                          "او با دیگران حرف زد."])))

    def test_a_true_name_that_is_also_a_common_word_stays_a_name_on_a_sure_sign(self):
        # تام (تا + م by the dictionary) is Tom where the translation says Tom; Rose, a flower, is a name where it
        # stands capitalised inside the sentence
        needs_dictionaries(self, "fa", "en")

        def units(S):
            return [{"key": "s%d" % k, "address": {}, "sentence": s,
                     "chunks": [{"j": 0, "fa": s, "span": [0, len(s)], "todo": True}]} for k, s in enumerate(S)]
        S = ["تام به خانه آمد.", "من تام را دیدم."]
        T = ["Tom came home.", "I saw Tom."]
        self.assertIn("تام", G._repeated_names("fa", None, units(S), dict(zip(S, T)), "en"))
        self.assertIn("Rose", G._repeated_names("en", None, units(["Then Rose said hello.", "We saw Rose today."]),
                                                None, "fa"))

    def test_a_book_spells_a_name_only_by_a_close_sound_a_capital_inside_and_a_second_witness(self):
        # the coordinator, 2026-12-25 (Persian lists held عیسی "Israel", قرون "Charlemagne"): a spelling holds the
        # name's consonants and adds at most max(1, half their number) of its own (isā is no Israel; lī is Lee); a
        # capital first in its sentence is no witness unless the book writes it capitalised inside a sentence too;
        # a spelling given once is kept only where the second translator gives it too, else none
        needs_dictionaries(self, "fa", "en")

        def units(S):
            return [{"key": "s%d" % k, "address": {}, "sentence": s,
                     "chunks": [{"j": 0, "fa": s, "span": [0, len(s)], "todo": True}]} for k, s in enumerate(S)]
        with mock.patch.object(G, "_second_spellings", lambda *a: {}):
            S = ["عیسی آمد.", "او عیسی را دید."]
            self.assertNotIn("عیسی", G.book_names("fa", "en", units(S), translation=dict(zip(S, [
                "Israel came.", "He saw Israel."])), region=["عیسی"]))
            S = ["لی آمد.", "او لی را دید."]
            self.assertEqual(G.book_names("fa", "en", units(S), translation=dict(zip(S, [
                "Lee came.", "He saw Lee."])), region=["لی"]).get("لی"), "Lee")
            S = ["زرتپرت آمد.", "زرتپرت رفت."]
            self.assertNotIn("زرتپرت", G.book_names("fa", "en", units(S), translation=dict(zip(S, [
                "Zartopart came.", "He left."])), region=["زرتپرت"]), "a capital only at a sentence's head")
            S = ["زرتپرت آمد.", "او زرتپرت را دید."]
            T = dict(zip(S, ["He came.", "He saw Zartopart."]))
            self.assertNotIn("زرتپرت", G.book_names("fa", "en", units(S), translation=T, region=["زرتپرت"]),
                             "given once, by one translator")
        with mock.patch.object(G, "_second_spellings", lambda c, g, u, names, L: dict(names)):
            self.assertEqual(G.book_names("fa", "en", units(S), translation=T, region=["زرتپرت"]).get("زرتپرت"),
                             "Zartopart", "given once, and the second translator gives it too")

    def test_with_no_dictionary_of_the_language_repetition_names_nothing(self):
        # eval-a's tool read Turkish as Persian: every word found no entry, so every repeated word was a "name" (ve
        # "We", ile "Ali"); with no dictionary of the language installed the pass makes no list by repetition, and
        # in a cased script a word written small is no name in any case
        needs_dictionaries(self, "fa")
        import lookup
        S = ["Bu sene onu gördüm ve ona dair bir şey söyledim.", "Ali ile geldim ve onu gördüm.",
             "Bu sene ne dedi ve ne yaptı?"]
        units = [{"key": "s%d" % k, "address": {}, "sentence": s,
                  "chunks": [{"j": 0, "fa": s, "span": [0, len(s)], "todo": True}]} for k, s in enumerate(S)]
        got = G._repeated_names("fa", None, units)
        self.assertFalse({"ve", "onu", "sene", "bu"} & {x.casefold() for x in got}, got)
        import glosslevels
        with mock.patch.dict(glosslevels.PROBES, bilingual=lambda *a: False, own=lambda *a: False):
            self.assertFalse(G._has_dictionary("fa"))
            self.assertEqual(G._repeated_names("fa", None, units), [])

    def test_the_parses_features_decide_a_pronouns_meaning_before_any_count(self):
        # de-en 3.3 «fragte er ihn» "ask it it" -> he asked him; 147.0 «Er trug» "it wore"; 78.1 «hatte sich»
        # "each other" -> himself
        self.assertEqual(G._parse_wants("PRON", {"PronType": "Prs", "Person": "3", "Number": "Sing",
                                                 "Gender": "Masc", "Case": "Nom"}), {"he"})
        self.assertEqual(G._parse_wants("PRON", {"PronType": "Prs", "Person": "3", "Number": "Sing",
                                                 "Gender": "Masc", "Case": "Acc"}), {"him"})
        self.assertIn("himself", G._parse_wants("PRON", {"PronType": "Prs", "Person": "3", "Reflex": "Yes"}))
        self.assertEqual(G._parse_wants("DET", {"PronType": "Art", "Definite": "Def"}), {"the"})
        self.assertIsNone(G._parse_wants("NOUN", {"Gender": "Masc"}))
        r = G.read_sentence("de", "en", "Ich spiele gegen ihn.", None, levels=["dictionary", "analyzer"])
        if r["words"] and any(w["lemma"] == "er" for w in r["words"]):
            self.assertIn("him", r["chunks"][0]["en"])
            self.assertNotIn(" it", r["chunks"][0]["en"])

    def test_in_a_language_that_capitalises_nouns_the_parses_propn_alone_names_no_dictionary_word(self):
        # de-en: Schach "chess" and irgendwo kept as names by the analyzer's PROPN; Singer beside Mendel stays a name
        r = G.read_sentence("de", "en", "Sie spielten Schach.", None, levels=["dictionary", "analyzer"])
        w = next((w for w in r["words"] if w["lemma"] == "Schach"), None)
        if w is None or w["upos"] != "PROPN":
            self.skipTest("the parse does not call Schach a name here")
        self.assertNotEqual(w["evidence"]["chose"], "name")
        r = G.read_sentence("de", "en", "Mendel Singer kam.", None, levels=["dictionary", "analyzer"])
        self.assertEqual([w["evidence"]["chose"] for w in r["words"][:2]], ["name", "name"])

    def test_a_completed_span_puts_the_chunks_small_word_where_english_puts_it(self):
        # the evaluation's A2 faults: tr-en 59 «seni affeder» "you he forgives.", 99 «bana döndü» "me turned to",
        # 76 "A week ago, my mother before", 147 "a an urge to"; it-en 14 "the his her forehead.", 36 "from the to
        # my lawful wife?", 116 "that What does he want?", 101 "me She said she was old"
        U = lambda *ps: [{"unit": {"kind": k}, "phrase": ph} for k, ph in ps]
        cases = [("he forgives.", U(("word", "you"), ("word", "he forgives")), "he forgives you."),
                 ("turned to", U(("word", "me"), ("word", "turned")), "turned to me"),
                 ("A week ago, my mother", U(("word", "my mother"), ("word", "a week"), ("grammar", "before")),
                  "A week ago, my mother"),
                 ("an urge to", U(("grammar", "a"), ("word", "urge")), "an urge to"),
                 ("her forehead.", U(("grammar", "the"), ("word", "his"), ("word", "forehead")), "her forehead."),
                 ("to my lawful wife?", U(("grammar", "from the"), ("word", "my"), ("word", "wife")),
                  "to my lawful wife?"),
                 ("What does he want?", U(("grammar", "that"), ("word", "want")), "What does he want?"),
                 ("She said she was old", U(("word", "me"), ("word", "answered"), ("word", "old")),
                  "She said she was old")]
        for en, us, want in cases:
            self.assertEqual(G._complete_span("en", en, us), want)
        # kept: fa-en 30 «فیلچ آن‌ها را» (no verb in the chunk: "Filch them"), it-en 108 "you have a nice beast"
        self.assertEqual(G._complete_span("en", "Filch", [{"unit": {"kind": "name"}, "phrase": "Filch"},
                                                          {"unit": {"kind": "grammar"}, "phrase": "them"}]),
                         "Filch them")
        self.assertEqual(G._complete_span("en", "a nice beast", [{"unit": {"kind": "word"}, "phrase": "you have",
                                                                  "verb": True},
                                                                 {"unit": {"kind": "word"}, "phrase": "a nice"},
                                                                 {"unit": {"kind": "word"}, "phrase": "beast"}]),
                         "you have a nice beast")

    def test_a_word_of_one_meaning_is_no_span_of_the_translators_other_word(self):
        # tr-en 139 «Kaşağıyı ben kırmıştım»: kaşağı "currycomb" (and "curry comb"), its one meaning; the
        # translator's "spoon" claimed for it is no span
        w = {"unit": {"kind": "word"}, "evidence": {"chose": "sense:1"}, "equivalent": "currycomb",
             "alts": [{"equivalent": "curry comb", "sense": 2}]}
        tw = ["i", "broke", "the", "spoon"]
        self.assertTrue(G._only_sense_lost([w], [0], 0, 3, {3: {0}}, tw))
        self.assertFalse(G._only_sense_lost([w], [0], 0, 3, {3: {0}}, ["i", "broke", "the", "currycomb"]))
        two = dict(w, alts=[{"equivalent": "spoon", "sense": 2}])
        self.assertFalse(G._only_sense_lost([two], [0], 0, 3, {3: {0}}, tw), "two meanings: the translation chooses")

    def test_english_as_the_text_says_its_sound_in_the_vocabulary(self):
        # sound's aab88c5a gives English a sound line from en.db's IPA: the vocabulary line says it (door: dɔr)
        r = G.read_sentence("en", "fa", "She opened the door.", None, levels=["dictionary", "analyzer"])
        if not r["chunks"][0]["tr"]:
            self.skipTest("no English sound line installed")
        self.assertRegex(r["chunks"][0]["voc"], r"\\dw\{door\}\{[^}]+\}")

    def test_in_a_script_with_no_capitals_the_parses_propn_alone_names_no_dictionary_word(self):
        # hi-en 108 «सामान स्टेशन पर ही छोड़कर»: "Leaving Sāmān on the station" (PROPN): सामान "luggage"
        r = G.read_sentence("hi", "en", 'सामान स्टेशन पर ही छोड़कर, स्टेशन मास्टर की साइकिल लेकर विश्वमोहन घर पहुँचे ।', None, levels=["dictionary", "analyzer"])
        w = next((w for w in r["words"] if w["lemma"] == "सामान"), None)
        if w is None or w["upos"] != "PROPN":
            self.skipTest("the parse does not call सामान a name here")
        self.assertNotEqual(w["evidence"]["chose"], "name")
        self.assertEqual(w["equivalent"], "luggage")

    def test_a_span_holds_the_chunks_verb_not_only_a_piece_of_it(self):
        # Design 1 switch 3, en-de 20: «sie überrascht aus.» holds ausrufen's aus and not its rief
        s = "“With me?” she exclaimed in surprise."
        a = s.index("she")
        r = G.read_sentence("en", "de", s, [[0, a], [a, len(s)]],
                            levels=["dictionary", "analyzer", "translator", "sentence"],
                            context={"translation": '"Mit mir?" rief sie überrascht aus.'})
        c = r["chunks"][1]
        if not any(w["lemma"] == "exclaim" and w["equivalent"] == "ausrufen" for w in r["words"]):
            self.skipTest("exclaim is not ausrufen in the installed dictionary")
        self.assertRegex(c["en"], r"(?i)ruf", "the chunk's verb is in its gloss")

    def test_a_span_stays_in_the_chunks_clause(self):
        # Design 1 switch 1: de-en 82.0 «Wir konnten» took "knew" from the translation's next sentence; 47.6 «auch
        # fror er sehr» grew onto the next clause's "and"
        s = "Wir konnten es nicht. Jeder wusste es."
        def w(a, b, eq):
            return {"span": [a, b], "unit": {"words": [s[a:b]], "kind": "word"}, "equivalent": eq}
        words = [w(0, 3, "we"), w(4, 11, "can"), w(12, 14, "it"), w(15, 20, "not"), w(22, 27, "each"),
                 w(28, 34, "to know"), w(35, 37, "it")]
        with mock.patch.object(G, "SAME_CLAUSE", True):
            G._mark_clause_ends(s, words)
            t = "We could not. Each knew it."
            tspans = [(m.start(), m.end()) for m in re.finditer(r"\w+", t)]
            tw = [t[a:b].casefold() for a, b in tspans]
            self.assertFalse(G._same_clause("en", words, [0, 1], 4, 4, t, tspans, tw), "knew: the next sentence's")
            self.assertTrue(G._same_clause("en", words, [0, 1], 0, 1, t, tspans, tw), "We could")
            t2 = "Mrs. Hooch blew hard."           # fa-en 16: the dot of an abbreviation ends no sentence
            sp2 = [(m.start(), m.end()) for m in re.finditer(r"\w+", t2)]
            self.assertTrue(G._same_clause("en", words, [0, 1], 0, 1, t2, sp2, [t2[a:b].casefold() for a, b in sp2]))
            self.assertEqual(G._no_lead_conj("en", "and he was freezing", words, [0, 1]), "he was freezing")
            self.assertEqual(G._no_lead_conj("en", "and he", [w(0, 3, "and")], [0]), "and he", "the chunk's and")

    def test_a_word_standing_as_itself_in_a_gloss_of_its_own_script_is_spelt_not_sounded(self):
        # en-tr 67 «ˈbruərz çok anlatmak mektubu», 97 «ˈwɑrən smɪθ»: English into Turkish shares its script, so
        # a word that stands as itself stands by its spelling, never by its sound in IPA
        needs_dictionaries(self, "en", "tr")
        for s, c, t, want in (("Brewer’s very generously worded letter.", "Brewer’s very generously worded letter.",
                               "Brewer'ın mektubu çok cömertçe yazılmış.", "Brewer"),
                              ("Warren Smith,” he said, “where we will teach you to rest.”", "Warren Smith,”",
                               'Warren Smith, dedi, "Sana dinlenmeyi öğreteceğiz".', "Warren Smith")):
            a = s.index(c)
            spans = [x for x in ([0, a], [a, a + len(c)], [a + len(c), len(s)]) if x[1] > x[0]]
            j = spans.index([a, a + len(c)])
            r = G.read_sentence("en", "tr", s, spans, levels=["dictionary", "analyzer", "translator", "sentence"],
                                context={"translation": t})
            en = r["chunks"][j]["en"]
            self.assertNotRegex(en, "[ˈðɛɪəʊɑθʃʒŋ]", c)
            self.assertIn(want, en)

    def test_an_english_auxiliary_of_several_words_takes_its_table_word(self):
        # entext's periphrastic(): "used to" is one auxiliary, its table word «eskiden» final -- never the vote's
        # «alışkın» (accustomed) that the translation happens to hold (en-tr 9, 138: «kalkış» for "going to")
        needs_dictionaries(self, "en", "tr")
        import glossphrase
        if not hasattr(glossphrase, "periphrastic"):
            self.skipTest("no periphrastic() in glossphrase")
        r = G.read_sentence("en", "tr", "We used to play here.", None, levels=["dictionary", "analyzer"],
                            context={"translation": "Burada oynamaya alışkındık."})
        w = next(w for w in r["words"] if w["lemma"] == "used to")
        self.assertEqual(w.get("marker"), "eskiden")

    def test_english_as_the_text_agrees_its_small_words_and_joins_an_apostrophe(self):
        # entext's agreement.md (en-fr group A): glossphrase.agree after the verb groups -- the article takes its
        # noun's gender, the possessive its number -- and «l'» joins the next word («l' orchestre» before)
        import glossphrase
        if not hasattr(glossphrase, "agree"):
            self.skipTest("no agree() in glossphrase")
        r = G.read_sentence("en", "fr", "The orchestra played her songs.", None, levels=["dictionary", "analyzer"])
        en = r["chunks"][0]["en"]
        if "orchestre" not in en:
            self.skipTest("orchestra is not orchestre in the installed dictionary")
        self.assertIn("l'orchestre", en)
        self.assertIn("ses", en.split())

    def test_a_candidate_of_several_words_wins_the_vote_only_standing_together(self):
        # en-de 48: «aber nicht», a real row of `but` ("except"), won because the translation holds «Aber» and,
        # far off, «nicht»; apart they say no "but not": the table's «aber» stands
        self.assertEqual(G._found_together("de", "aber nicht", ["aber", "ich", "nicht"]), [])
        self.assertEqual(G._found_together("de", "aber nicht", ["ja", "aber", "nicht"]), [1, 2])
        s = "“But I swore I wouldn’t tell it and here I am tantalizing you.”"
        c = "“But I swore"
        r = G.read_sentence("en", "de", s, [[0, len(c)], [len(c), len(s)]],
                            levels=["dictionary", "analyzer", "translator", "sentence"],
                            context={"translation": "Aber ich habe geschworen, es nicht zu erzählen, und jetzt "
                                                    "versuche ich, dich zu verführen."})
        self.assertNotIn("nicht", r["chunks"][0]["en"])

    def test_a_hindi_auxiliary_says_the_note_units_give_it(self):
        # hi-en 50 «दोनों तैरने लगे।»: units' auxiliary -ने लगना carries the note "begin"; the vote over लगना's own
        # senses said "to seem" ("swim seemed both")
        r = G.read_sentence("hi", "en", "दोनों तैरने लगे।", None, levels=["dictionary", "analyzer"])
        w = next((w for w in r["words"] if w["unit"].get("note")), None)
        if w is None:
            self.skipTest("units give no auxiliary with a note here")
        self.assertNotIn("seem", r["chunks"][0]["en"])
        self.assertIn("began", r["chunks"][0]["en"])

    def test_the_spans_rules_refuse_no_whole_german_span_for_a_piece_of_another_meaning(self):
        # de-en (58eb337a -> b875b8a4) four spans lost to a part: 23.2 «alle» "all and sundry" (WHOLE_MEANING),
        # nachlaufen's one sense "to run after" said as "follow" (ONLY_SENSE), 120.0 sein "to be" claimed by
        # nothing, its "be" a small word (VERB_CLAIMED)
        needs_dictionaries(self, "de", "en")
        for s, c, t, want in (
                ("Ich werde nicht müde werden, Ihnen auf allen Ihren Wegen nachzulaufen.",
                 "Ihnen auf allen Ihren Wegen nachzulaufen.",
                 "I will not tire to follow you in all your ways.", "follow you in all your ways"),
                ("Der erste sprach. Der zweite aber war Sam.", "Der zweite aber war Sam.",
                 "The first one spoke. The second one was Sam.", "second one was Sam"),
                # 117.1 «seiner» parsed DET: the entry's "his", never the verb's "to be" ("with is his old voice")
                ("Der erste sprach mit seiner alten Stimme – nur die Stimme.", "mit seiner alten Stimme – ",
                 "The first one spoke in his old voice, only the voice.", "his old voice"),
                # 105.1 «elektrisch» "electric", one sense: the translation's "electrically" is a form of it
                ("Weil er ist nur elektrisch beleuchtet.", "ist nur elektrisch beleuchtet.",
                 "Because it's only electrically lit.", "only electrically lit")):
            a = s.index(c)
            spans = [x for x in ([0, a], [a, a + len(c)], [a + len(c), len(s)]) if x[1] > x[0]]
            j = spans.index([a, a + len(c)])
            r = G.read_sentence("de", "en", s, spans, levels=["dictionary", "analyzer", "translator", "sentence"],
                                context={"translation": t})
            self.assertIn(want, r["chunks"][j]["en"])
            self.assertNotIn(" is ", " " + r["chunks"][j]["en"] + " ") if "seiner" in c else None

    def test_completing_a_span_adds_no_pronoun_another_of_its_meanings_says(self):
        # de-en 118.5 «und jetzt erst hörten sie»: the span "and now only they heard" says sie as "they"; A2 added
        # its composed "she" ("they heard she")
        sie = {"upos": "PRON", "alts": [{"equivalent": "they"}, {"equivalent": "her"}], "unit": {"kind": "word"}}
        units = [{"unit": {"kind": "word"}, "phrase": p, "word": {"upos": "X", "unit": {"kind": "word"}}}
                 for p in ("and", "now", "only", "heard")] + [{"unit": {"kind": "word"}, "phrase": "she", "word": sie}]
        self.assertEqual(G._complete_span("en", "and now only they heard", units), "and now only they heard")
        # 131.0 «Denn er hatte übertrieben.» "Because he overreacted had."
        units = [{"unit": {"kind": "word"}, "phrase": p, "word": {"upos": "X", "unit": {"kind": "word"}},
                  "verb": p in ("had", "exaggerated")} for p in ("because", "he", "had", "exaggerated")]
        self.assertEqual(G._complete_span("en", "Because he overreacted", units), "Because he overreacted")

    def test_an_x_shodan_without_its_own_entry_is_its_x_kardan_made_passive(self):
        # units 96634926: مجبور شدن, no entry of its own, beside مجبور کردن «to force» (passive_of): "was forced",
        # never مجبور "forced" + شدن "became" nor the کردن headword's active "to force"
        needs_dictionaries(self, "en", "fa")
        self.assertEqual(G._passive("to turn off"), "to be turned off")
        self.assertIsNone(G._passive("silent"))
        r = G.read_sentence("fa", "en", "او مجبور شد برود.", None, levels=["dictionary", "analyzer"])
        if not any(w["lemma"] == "مجبور شدن" or w["unit"].get("passive_of") for w in r["words"]) and \
                not any(w["lemma"] == "مجبور" for w in r["words"]):
            self.skipTest("no analyzer: units make no X شدن")
        self.assertIn("forced", r["chunks"][0]["en"])
        self.assertNotIn("became", r["chunks"][0]["en"])

    def test_english_into_another_script_spells_a_word_standing_as_itself_never_its_ipa(self):
        # en-fa 97 «ˈwɑrən smɪθ مذکور نه»: a name with no equivalent stood in by its IPA; in Persian, Arabic,
        # Hindi letters too it is written as the English writes it (Warren Smith), never ˈwɑrən
        needs_dictionaries(self, "en", "fa")
        s = "Warren Smith,” he said, “where we will teach you to rest.”"
        c = "Warren Smith,”"
        r = G.read_sentence("en", "fa", s, [[0, len(c)], [len(c), len(s)]],
                            levels=["dictionary", "analyzer"])
        self.assertNotRegex(r["chunks"][0]["en"], "[ˈðɛɪəʊɑθʃʒŋ]")
        self.assertIn("Warren", r["chunks"][0]["en"])

    def test_english_into_another_script_takes_the_translations_spelling_of_a_name(self):
        # (a) en-fa 97: with a translation, the name is the translation's own Persian spelling, matched by sound
        needs_dictionaries(self, "en", "fa")
        s = "Warren Smith,” he said, “where we will teach you to rest.”"
        c = "Warren Smith,”"
        r = G.read_sentence("en", "fa", s, [[0, len(c)], [len(c), len(s)]], levels=["dictionary", "analyzer"],
                            context={"translation": "وارن اسمیت گفت: «جایی که به تو یاد می‌دهیم استراحت کنی.»"})
        self.assertIn("وارن اسمیت", r["chunks"][0]["en"])

    def test_a_borrowed_part_keeps_the_verbs_person(self):
        # fa-en 121 «دوست دارن» (they love): the translation's "Everybody loves them" lent "loves"; the span's
        # person check (PERSON_AGREES) refused it as a span, but the borrowed part took it all the same
        s = "همه اونا رو دوست دارن چون زیاد شوخی می‌کنن."
        c = "دوست دارن"
        a = s.index(c)
        r = G.read_sentence("fa", "en", s, [[0, a], [a, a + len(c)], [a + len(c), len(s)]],
                            levels=["dictionary", "analyzer", "corpus", "translator", "sentence"],
                            context={"translation": "Everybody loves them because they joke a lot."})
        self.assertNotIn("loves", r["chunks"][1]["en"])

    def test_a_words_sound_never_stands_for_its_meaning(self):
        # fa-en 105 «روی این گودیهای براق پرمعنی» "on this godihā these shiny meaningful": گودیها, no source
        # explains it, stood in by its sound; en-fa: an English word with no Persian row by its IPA
        s = "و پرتوهای زندگیم در این گودیهای براق پرمعنی آمیخته شد."
        c = "در این گودیهای براق پرمعنی"
        a = s.index(c)
        r = G.read_sentence("fa", "en", s, [[0, a], [a, a + len(c)], [a + len(c), len(s)]],
                            levels=["dictionary", "analyzer"])
        self.assertNotIn("god", r["chunks"][1]["en"].casefold())
        self.assertIn("[…]", r["chunks"][1]["en"])
        self.assertTrue(r["chunks"][1]["evidence"]["weak"])
        s = "He smiled generously at her."
        r = G.read_sentence("en", "fa", s, None, levels=["dictionary", "analyzer"])
        if any(w["lemma"] == "generously" and not w["equivalent"] for w in r["words"]):
            self.assertNotRegex(r["chunks"][0]["en"], "[ˈðɛɪəʊɑθʃʒŋ]|generously")

    def test_the_persian_future_is_will_and_no_want(self):
        # a0.8.10: «خواهد انجامید» "will want to complete", «خواهم رفت» "will want to go", in every composed future
        needs_dictionaries(self, "en", "fa")
        for s, c in (("من فردا به مدرسه خواهم رفت.", "خواهم رفت."), ("آن‌ها فردا به خانه نخواهند رفت.", "نخواهند رفت.")):
            a = s.index(c)
            en = G.read_sentence("fa", "en", s, [[0, a], [a, len(s)]], levels=["dictionary", "analyzer"])["chunks"][1]["en"]
            self.assertIn("will", en)
            self.assertIn("go", en)
            self.assertNotIn("want", en)
        s = "او می‌خواهد به خانه برود."
        en = G.read_sentence("fa", "en", s, [[0, len(s)]], levels=["dictionary", "analyzer"])["chunks"][0]["en"]
        self.assertIn("want", en)

    def test_a_closed_lists_word_the_translation_confirms_stays_a_meaning(self):
        # en-fr 75 «she said.» → «dit.», 95 «For there was» → «il y avait», 0 «my curiosity.» → «curiosité.»: the
        # list's word equal to the confirmed sense became a bare marker, and the span lost «elle», «Car», «ma»
        needs_dictionaries(self, "en", "fr")
        for s, c, t, want in (
                ("But he did not mean it, she said.", "she said.", "Mais il ne le pensait pas, dit-elle.", "elle"),
                ("For there was in him a natural respect.", "For there was",
                 "Car il y avait en lui un respect naturel.", "Car")):
            a = s.index(c)
            spans = [x for x in ([0, a], [a, a + len(c)], [a + len(c), len(s)]) if x[1] > x[0]]
            j = spans.index([a, a + len(c)])
            r = G.read_sentence("en", "fr", s, spans, levels=["dictionary", "analyzer", "translator", "sentence"],
                                context={"translation": t})
            self.assertIn(want.casefold(), r["chunks"][j]["en"].casefold())

    def test_a_meaning_the_translation_uses_by_its_lemma_is_its_witness(self):
        # en-fa 57 «It took half»: the translation's «طول کشيد» (Arabic yeh, a past stem) is طول کشیدن; the vote
        # matched «رو» as رفتن's stem and said "go" (glossuses.uses, entext; a weak match never votes)
        def cand(text, n):
            return {"sense": {"pos": "verb", "origin": "bilingual", "entry": "x", "n": n, "share": 0, "labels": "",
                              "neighbours": {}},
                    "eq": {"text": text, "trust": 4, "agree": 1, "rank": n, "proof": []}}
        cands = [cand("رفتن", 0), cand("طول کشیدن", 1)]
        t = "نصف وقتش طول کشيد تا اشتباهاتشون رو اصلاح کنه"
        G._vote(cands, {"lemma": "take", "words": ["took"]}, "VERB", set(), t.split(), {}, None, "fa", t)
        self.assertGreater(cands[1]["score"], cands[0]["score"])

    def test_every_word_carries_its_language_and_every_candidate_for_the_span_rules(self):
        # the span lane's seams: w["code"], w["senses_any"] uncapped and as written (a grammar word returned with a
        # marker keeps its candidates: en-fr «my» mon / ma / mes), w["span_word"] on the vocabulary line
        needs_dictionaries(self, "en", "fr")
        r = G.read_sentence("en", "fr", "my curiosity.", None, levels=["dictionary", "analyzer"])
        my = next(w for w in r["words"] if w["lemma"].casefold() == "my")
        self.assertEqual(my["code"], "en")
        self.assertTrue({"mon", "ma", "mes"} & {c["text"] for c in my["senses_any"]}, my["senses_any"])
        cur = next(w for w in r["words"] if w["lemma"] == "curiosity")
        self.assertGreaterEqual(len(cur["senses_any"]), len(cur["alts"]) + 1)
        self.assertTrue(all({"text", "source", "sense"} <= set(c) for c in cur["senses_any"]))
        w = dict(cur, span_word="curiosité")
        self.assertEqual(G._voc_meaning("fr", w, "", [], []), "curiosité")

    def test_a_chunk_that_took_no_span_says_why_in_its_record(self):
        # the coordinator's section 15: 93 wrong chunks could not be told apart because the reasons were only
        # counted per run; the chunk's evidence keeps them
        s = "Most of the remaining women were quarrelling."
        r = G.read_sentence("en", "fa", s, [[0, 27], [27, len(s)]], levels=["dictionary", "analyzer", "translator"],
                            context={"translation": "بيشتر زن هاي باقيمانده با هم دعوا ميکردن"})
        for ch in r["chunks"]:
            ev = ch["evidence"]["en"]
            if ev["from"] != "span":
                self.assertIn("no_span", ev)
                self.assertIsInstance(ev["no_span"]["why"], dict)
                self.assertIn("second", ev["no_span"])

    def test_an_english_texts_words_reach_the_forms_lanes_apply_after_agree(self):
        # forms 2c701aca: agree stands down for there is / was where glossforms.apply serves the gloss language
        # (FORMS, APPLY), so apply must be called, once per sentence, after agree, with the page's chunks
        needs_dictionaries(self, "en", "fr")
        import glossforms
        from unittest import mock
        seen = []
        s = "There was a cat in the garden."
        with mock.patch.object(glossforms, "apply", lambda g, words, analysis, chunks=None, translation=None:
                               seen.append((g, [w["lemma"] for w in words], chunks)) or 0):
            G.read_sentence("en", "fr", s, [[0, 13], [13, len(s)]], levels=["dictionary", "analyzer"])
        self.assertEqual(len(seen), 1, seen)
        self.assertEqual(seen[0][0], "fr")
        self.assertEqual(seen[0][2], [(0, 13), (13, len(s))])
        self.assertIn("cat", seen[0][1])

    def test_the_joint_division_gives_each_chunk_its_share_and_keeps_a_doubt_record(self):
        # the seam page (TODOs/a0.8.7-lanes/SEAM-joint-division.md): with JOINT on, lane A's division is asked once
        # for the sentence; a chunk's share stands (no judge yet), an unexpressed chunk falls to the written or the
        # composed gloss; each chunk keeps the doubt record; JOINT off asks nothing and records nothing
        import sys, types
        from unittest import mock
        s = "Most of the remaining women were quarrelling."
        tr = "بيشتر زن هاي باقيمانده با هم دعوا ميکردن"
        asked = []

        def distribute(code, gloss, sentence, chunks, translations, votes=None, **k):
            asked.append((sentence, chunks, sorted(translations)))
            assert votes is None or set(votes) == set(translations), "a table of votes per translation"
            return {"per": {}, "proposals": [
                {"provider": "nllb", "text": "بيشتر زن هاي باقيمانده", "stretches": [[0, 22]], "strength": 0.8,
                 "agreed": False, "unexpressed": False},
                {"provider": None, "text": "", "stretches": [], "strength": 0.0, "agreed": False,
                 "unexpressed": True}]}
        fake = types.ModuleType("glossdistribute")
        fake.distribute = distribute
        read = lambda: G.read_sentence("en", "fa", s, [[0, 27], [27, len(s)]],
                                       levels=["dictionary", "analyzer", "translator"], context={"translation": tr})
        with mock.patch.dict(sys.modules, {"glossdistribute": fake}):
            off = read()
            self.assertEqual(asked, [], "JOINT off asks nothing")
            self.assertTrue(all("doubt" not in c["evidence"]["en"] for c in off["chunks"]))
            with mock.patch.object(G, "JOINT", True), mock.patch.object(G, "JUDGE", False):   # the no-judge path
                on = read()
        self.assertEqual(len(asked), 1, "once per sentence")
        a, b = on["chunks"]
        self.assertEqual(a["en"].rstrip("."), "بيشتر زن هاي باقيمانده")
        self.assertEqual(a["evidence"]["en"]["from"], "span")
        self.assertEqual(a["evidence"]["en"]["doubt"]["spoke"], "share")
        self.assertEqual(a["evidence"]["en"]["doubt"]["joint"], "whole")
        self.assertIn(b["evidence"]["en"]["doubt"]["spoke"], ("written", "composed"))
        self.assertTrue(b["evidence"]["en"]["doubt"]["share"]["unexpressed"])
        fake.distribute = lambda *x, **k: 1 / 0          # a failure falls back to the old path, and says so
        with mock.patch.dict(sys.modules, {"glossdistribute": fake}), mock.patch.object(G, "JOINT", True), \
                mock.patch.object(G, "JUDGE", False):
            failed = read()
        self.assertEqual([c["en"] for c in failed["chunks"]], [c["en"] for c in off["chunks"]])
        self.assertEqual(failed["chunks"][0]["evidence"]["en"]["doubt"], {"joint": "fell back: ZeroDivisionError"})
        # what glossing.json keeps (the contract, dv 1): the share, the chunk the share left to the old path, the
        # chunk the division did not make (fell back), and none at all with JOINT off
        sa, sb = (G.evidence_stored(c["evidence"])["en"]["doubt"] for c in on["chunks"])
        self.assertEqual((sa["dv"], sa["joint"], sa["spoke"], sa["share"]["by"]), (1, "whole", "share", "nllb"))
        self.assertIn(sb["spoke"], ("written", "composed"))
        self.assertTrue(sb["share"]["unexpressed"])
        self.assertEqual(G.evidence_stored(failed["chunks"][0]["evidence"])["en"]["doubt"],
                         {"dv": 1, "joint": "fell back", "fell": "ZeroDivisionError"})
        self.assertTrue(all("doubt" not in G.evidence_stored(c["evidence"])["en"] for c in off["chunks"]))
        for c in on["chunks"] + failed["chunks"]:
            json.dumps(G.evidence_stored(c["evidence"]))

    def test_a_unit_the_cut_parted_is_in_both_chunks_doubt(self):
        # the doubt's "links": glossunits.unit_links' rows, filled at the read under JOINT (rief ... an: one verb)
        import analyzer
        if not analyzer.available("de", syntax=True):
            self.skipTest("no German parse here")
        from unittest import mock
        s = "Er rief mich gestern Abend an."
        with mock.patch.object(G, "JOINT", True):
            r = G.read_sentence("de", "en", s, [[0, 13], [13, len(s)]], levels=["dictionary", "analyzer", "translator"])
        got = [G.evidence_stored(c["evidence"])["en"].get("doubt") for c in r["chunks"]]
        if any(d is None or d.get("joint") != "whole" for d in got):
            self.skipTest("no division here (no translator)")
        self.assertEqual([[x["with"] for x in d.get("links") or () if "rufen" in x["lemma"]] for d in got],   # rufen, or anrufen (units b98d8042)
                         [[[1]], [[0]]])

    def test_a_grammar_words_vocabulary_line_follows_the_never_gloss_list(self):
        # coordinator 12-24: with the grammar lane's tables on, the rule "a grammar word has no vocabulary line" dropped
        # 83 entries, 73 right (de falls, ca quan, res).  GRAMMAR_VOC: none only for the language's Never gloss list
        from unittest import mock
        try:
            import glossgrammar
        except ImportError:
            self.skipTest("no grammar tables")
        import analyzer
        if not (analyzer.available("ca", syntax=True) and analyzer.available("de", syntax=True)):
            self.skipTest("no parse here")
        self.assertFalse(G.GLOSSGRAMMAR, "the tables' marks off by default")
        self.assertTrue(G.GRAMMAR_VOC, "the vocabulary rule on by default (the coordinator, 12-25)")
        voc = lambda code, s: G.read_sentence(code, "en", s, [[0, len(s)]], levels=["dictionary", "analyzer"])[
            "chunks"][0]["voc"]
        ca, de = "Quan arribis, no diguis res.", "Niemand kam, falls er nicht rief."
        with mock.patch.object(G, "GLOSSGRAMMAR", True), mock.patch.object(G, "GRAMMAR_VOC", False):
            self.assertNotIn("\\dw{quan}", voc("ca", ca))            # the tables alone: no entry, as before
        with mock.patch.object(G, "GLOSSGRAMMAR", True):
            with mock.patch.object(G, "GRAMMAR_VOC", True):
                v_ca, v_de = voc("ca", ca), voc("de", de)
        self.assertIn("\\dw{quan}{} when", v_ca)
        self.assertIn("\\dw{res}{}", v_ca)
        self.assertNotIn("\\dw{no}", v_ca)                         # on Catalan's Never gloss list
        self.assertIn("\\dw{falls}{} in case", v_de)               # the table's gloss
        self.assertNotIn("\\dw{er}", v_de)
        self.assertNotIn("\\dw{und}", v_de)

    def test_the_vocabulary_rule_speaks_for_a_function_word_only_and_keeps_its_endings(self):
        # the grammar lane's sample at 035c2122 (coordinator 12-24): the GRAMMAR_VOC line dropped the named endings and
        # reached content words whose unit holds a clitic (ar جريمة with ب, fa دانستن with نمی): 24 entries, the old
        # one better.  A content word's entry is built as before; a function word's keeps what was stripped
        ends = [{"label": "ـها", "name": "plural", "key": "pl"}]
        content = {"unit": {"kind": "word"}, "lemma": "دانستن", "equivalent": "to know", "endings": [
            {"label": "نمی", "name": "negative present", "key": "neg"}],
                   "voc_rule": {"gloss": None, "base": None, "label": ""}}
        before = dict(content); before.pop("voc_rule")
        self.assertEqual(G._voc("fa", content, "dānestan"), G._voc("fa", before, "dānestan"))
        self.assertIn("\\textit{-نمی} negative present", G._voc("fa", content, "dānestan"))
        function = {"unit": {"kind": "grammar"}, "lemma": "بعضی", "equivalent": "", "endings": ends,
                    "voc_rule": {"gloss": "some", "base": None, "label": ""}}
        self.assertEqual(G._voc("fa", function, "ba'zi"), "\\dw{بعضی}{ba'zi} some; \\textit{-ـها} plural")
        self.assertEqual(G._voc("fa", dict(function, voc_rule=None), "ba'zi"), "")     # on the Never gloss list
        self.assertEqual(G._voc("fa", {k: v for k, v in function.items() if k != "voc_rule"}, "ba'zi"), "")  # off

    def test_a_form_of_a_headword_with_marks_is_the_same_word(self):
        # a04284d9 (core): _same unaccented the headword BEFORE reading its forms, so «açmak» was asked as "acmak"
        # and none of its 977 forms were read (the span lane, 12-24); glossagree._is_form had the same order.  Now
        # one function, _form_of, reads the forms by the word as written first, then by the unaccented key
        needs_dictionaries(self, "ca", "de", "es", "fr", "hi", "it", "tr")
        import glossagree
        rows = [("tr", "açmak", "açtı"), ("de", "öffnen", "öffnete"), ("fr", "écrire", "écrivit"),
                ("es", "señalar", "señaló"), ("ca", "començar", "començà"), ("hi", "पढ़ना", "पढ़ा")]
        import lookup
        for g, a, b in rows:
            if lookup._conn(g) is None:
                continue
            self.assertTrue(G._same(g, a, b), (g, a, b))
            self.assertTrue(glossagree._is_form(g, a, b), (g, a, b))
            self.assertTrue(G._form_of(g, a, b), (g, a, b))
        self.assertTrue(G._same("it", "dire", "dìssi") or G._same("it", "dire", "dissi"))   # unaccented key kept

    def test_a_sentence_read_twice_in_one_process_reads_the_same_and_a_name_has_no_ending(self):
        # the grammar lane, fa 1442 (12-25): «-am my» after تام on the first read only. The endings read the sentence's
        # words before units had kept the read that knows the translation's names (Tom), and found the name only
        # on a later read of the same sentence
        needs_dictionaries(self, "fa", "en")
        import analyzer
        if not analyzer.available("fa", syntax=True):
            self.skipTest("no Persian parse here")
        s = "پلیسها ساعتها اقامتگاه تام را گشتند، امّا نتوانستند چیزی بیابند."
        c0 = "پلیسها ساعتها اقامتگاه تام را گشتند،"
        spans = [[0, len(c0)], [len(c0) + 1, len(s)]]
        ctx = {"translation": "The police searched Tom's residence for hours, but they couldn't find anything."}
        read = lambda: G.read_sentence("fa", "en", s, spans, levels=["dictionary", "analyzer"], context=ctx)
        first, second = read(), read()
        tom = lambda r: [w.get("endings") for w in r["words"] if s[w["span"][0]:w["span"][1]] == "تام"]
        self.assertEqual(tom(first), [[]], "a name has no ending (تام is Tom: no تا + -am)")
        self.assertEqual(first["chunks"], second["chunks"])

    def test_every_language_with_marks_finds_its_headwords_forms(self):
        # the standing red for this class: per language whose headwords carry a mark before the last letter, a
        # sample of real headwords from the installed dictionary; each listed one-word form is the same word
        import lookup
        tried = 0
        for g in ("tr", "de", "fr", "es", "ca", "it", "hi", "ar", "fa", "ja"):
            c = lookup._conn(g)
            if c is None:
                continue
            heads = [h for (h,) in c.execute("SELECT DISTINCT e.headword FROM entry e JOIN form f ON f.entry_id = e.id "
                                             "WHERE f.note NOT LIKE '%auxiliary%' AND f.form NOT LIKE '% %' "
                                             "AND f.form != e.headword ORDER BY e.headword")
                     if h and G._unaccent(h.casefold()) != h.casefold()]
            for h in heads[::max(1, len(heads) // 25)][:25]:
                f = c.execute("SELECT f.form FROM form f JOIN entry e ON e.id = f.entry_id WHERE e.headword = ? AND "
                              "f.note NOT LIKE '%auxiliary%' AND f.form NOT LIKE '% %' AND f.form != ? ORDER BY f.rowid "
                              "LIMIT 1", (h, h)).fetchone()
                if f:
                    tried += 1
                    self.assertTrue(G._same(g, h, f[0]), (g, h, f[0]))
        if not tried:
            self.skipTest("no dictionary with marks installed")

    def test_the_forms_never_take_a_word_out_of_the_translations_span(self):
        # c530a466 (FORMS_SEAM): glossforms.apply's markers made the span rules read a formed verb or noun as a
        # grammar word, so a span lost its verb (the forms lane's tr rows 1, 78, 90, 111) or the line left the
        # translation (de, es, fr below).  The mend (coordinator 2026-12-24): the line's source is chosen on the words
        # as agree left them; only a composed line, the vocabulary and the existential take the formed markers
        import glossforms
        if not getattr(G, "FORMS_SEAM", False) or not hasattr(glossforms, "apply"):
            self.skipTest("no forms seam")
        import analyzer
        if not analyzer.available("en", syntax=True):
            self.skipTest("no English parse here")
        lv = ["dictionary", "analyzer", "translator", "sentence"]     # the forms lane's levels for these rows

        def line(s, g, spans, t, j=0, forms=True):
            old = glossforms.FORMS
            glossforms.FORMS = forms
            try:
                c = G.read_sentence("en", g, s, spans, levels=lv, context={"translation": t})["chunks"][j]
            finally:
                glossforms.FORMS = old
            return c["en"], c["evidence"]["en"]["from"]
        rows = [("I called Gatsby’s house a few minutes later, but the line was busy.",
                 [[0, 23], [24, 44], [45, 57], [58, 67]], 0,
                 "Birkaç dakika sonra Gatsby'nin evini aradım ama hat meşguldü."),
                ("The solitary traveller, haunter of lanes, disturber of ferns, and devastator of great hemlock "
                 "plants, looking up, suddenly sees the giant figure at the end of the ride.",
                 [[0, 23], [24, 41], [42, 61], [62, 76], [77, 101], [102, 113], [114, 144], [145, 155], [156, 168]], 4,
                 "Tek başına yolculuk eden, sokaklarda dolaşan, papağanları rahatsız eden ve büyük hemlock bitkilerinin "
                 "yıkıcısı, yukarı bakınca, gezinin sonunda aniden dev bir figür görür."),
                ("Dalloway would marry Clarissa.", [[0, 30]], 0, "Dalloway Clarissa ile evlenecekti."),
                ("I remember the old beer, the good Thames Valley beer that used to have a bit of taste in it because "
                 "it was made out of chalky water.",
                 [[0, 24], [25, 33], [34, 52], [53, 70], [71, 85], [86, 91], [92, 115], [116, 132]], 0,
                 "Eski birayı hatırlıyorum, Thames Vadisi'ndeki iyi birayı. İçinde biraz tadı vardı çünkü tencere "
                 "suyuyla yapılıyordu.")]
        for s, spans, j, t in rows:
            off = line(s, "tr", spans, t, j, forms=False)
            self.assertEqual(off[1], "span", (s, off))
            self.assertEqual(line(s, "tr", spans, t, j), off, s)
        s = "We waited for him in the kitchen."
        whole = [[0, len(s)]]
        for g, t in (("de", "Wir haben in der Küche auf ihn gewartet."), ("es", "Lo esperamos en la cocina."),
                     ("fr", "Nous l'avons attendu dans la cuisine.")):
            off = line(s, g, whole, t, forms=False)
            self.assertEqual(off[1], "span", (g, off))
            self.assertEqual(line(s, g, whole, t), off, g)
        fa_t = "ما توي آشپزخونه منتظرش بوديم"
        fa = line(s, "fa", whole, fa_t)
        self.assertEqual(fa[1], line(s, "fa", whole, fa_t, forms=False)[1], fa)   # the forms never move the source
        if fa[1] == "composed":         # (which source the lexicon's state gives: composed on a grown lexicon, a
            self.assertIn("منتظر بودیم", fa[0])     # span on a fresh one) a composed line keeps the formed verb
        self.assertEqual(line(s, "tr", whole, "Onu mutfakta bekledik.")[1],
                         line(s, "tr", whole, "Onu mutfakta bekledik.", forms=False)[1])
        ex = "There was a cat in the garden."                              # the existential stands, every line
        old = glossforms.FORMS
        glossforms.FORMS = True
        try:
            got = G.read_sentence("en", "fr", ex, [[0, len(ex)]], levels=["dictionary", "analyzer"])["chunks"][0]["en"]
        finally:
            glossforms.FORMS = old
        self.assertTrue(got.startswith("il y avait "), got)

    def test_a_joint_line_ending_in_its_own_mark_gets_the_chunks_mark_once(self):
        # 8f9bf1f9 driven en-tr: glossown's «ve gözlerine inanamadı.» came out «… inanamadı..»: the chunk loop adds
        # the chunk's own end mark, so a share, a judged or an own line keeps none of its own
        import sys, types
        from unittest import mock
        s = "Most of the remaining women were quarrelling."
        tr = "بيشتر زن هاي باقيمانده با هم دعوا ميکردن."
        fake = types.ModuleType("glossdistribute")
        fake.distribute = lambda *x, **k: {"per": {}, "proposals": [
            {"provider": "nllb", "text": "بيشتر زن هاي باقيمانده با هم دعوا ميکردن.", "stretches": [[0, 41]],
             "strength": 0.8, "agreed": False, "unexpressed": False}]}
        own = types.ModuleType("glossown")
        own.own = lambda *x, **k: {"line": "دعوا ميکردن!", "way": "mark", "by": "nllb"}
        read = lambda: G.read_sentence("en", "fa", s, [[0, len(s)]], levels=["dictionary", "analyzer", "translator"],
                                       context={"translation": tr})["chunks"][0]["en"]
        with mock.patch.dict(sys.modules, {"glossdistribute": fake, "glossown": own}), \
                mock.patch.object(G, "JOINT", True), mock.patch.object(G, "JUDGE", False):
            self.assertEqual(read(), "بيشتر زن هاي باقيمانده با هم دعوا ميکردن.")
            fake.distribute = lambda *x, **k: {"per": {}, "proposals": [
                {"provider": None, "text": "", "stretches": [], "strength": 0.0, "agreed": False, "unexpressed": True}]}
            self.assertEqual(read(), "دعوا ميکردن.")

    def test_under_joint_the_writer_is_asked_only_where_the_line_needs_it(self):
        # eval-a 12-24: with JOINT on the writer was asked for 325 chunks and one line of 150 was its answer; it is
        # asked now only where the share and the own step leave the chunk (unexpressed, refused), same lines
        needs_dictionaries(self, "en", "fa")
        needs_writer(self)
        import sys, types
        from unittest import mock
        s = "Most of the remaining women were quarrelling."
        tr = "zzz qqq"
        fake = types.ModuleType("glossdistribute")
        fake.distribute = lambda *x, **k: {"per": {}, "proposals": [
            {"provider": "nllb", "text": "SHARE", "stretches": [[0, 3]], "strength": 0.8, "agreed": False,
             "unexpressed": False},
            {"provider": None, "text": "", "stretches": [], "strength": 0.0, "agreed": False, "unexpressed": True}]}
        asked = []
        spy = lambda *x, **k: asked.append(x[3]) or "WRITTEN"
        read = lambda: G.read_sentence("en", "fa", s, [[0, 27], [27, len(s)]],
                                       levels=["dictionary", "analyzer", "translator", "writing"],
                                       context={"translation": tr})["chunks"]
        with mock.patch.dict(sys.modules, {"glossdistribute": fake}), mock.patch.object(G, "JOINT", True), \
                mock.patch.object(G, "JUDGE", False), mock.patch.object(G, "_written", spy):
            got = read()
        self.assertEqual([c["en"].rstrip(".") for c in got], ["SHARE", "WRITTEN"])
        self.assertEqual(asked, [s[27:].strip()], "the expressed chunk asks no writer")

    def test_the_span_lanes_judge_speaks_only_under_its_own_switch(self):
        # judge() (span e9bd4a97, placed by the coordinator 2026-12-24) is asked under JOINT while JUDGE is on (the
        # default); JUDGE = False never asks it, and the raw share stands
        import sys, types
        from unittest import mock
        s = "Most of the remaining women were quarrelling."
        tr = "بيشتر زن هاي باقيمانده با هم دعوا ميکردن"
        fake = types.ModuleType("glossdistribute")
        fake.distribute = lambda *x, **k: {"per": {}, "proposals": [
            {"provider": "nllb", "text": "بيشتر زن هاي باقيمانده", "stretches": [[0, 22]], "strength": 0.8,
             "agreed": False, "unexpressed": False}]}
        judged = []
        judge = lambda *x: judged.append(x) or {"line": "JUDGED", "outcome": "repair"}
        read = lambda: G.read_sentence("en", "fa", s, [[0, len(s)]], levels=["dictionary", "analyzer", "translator"],
                                       context={"translation": tr})["chunks"][0]
        with mock.patch.dict(sys.modules, {"glossdistribute": fake}), mock.patch.object(G, "JOINT", True), \
                mock.patch.dict(G.__dict__, {"judge": judge}):
            with mock.patch.object(G, "JUDGE", False):
                raw = read()
            self.assertEqual(judged, [], "JUDGE off never asks the judge")
            self.assertEqual(raw["en"].rstrip("."), "بيشتر زن هاي باقيمانده")
            got = read()
        self.assertEqual(len(judged), 1)
        self.assertEqual(got["en"].rstrip("."), "JUDGED")
        self.assertEqual(got["evidence"]["en"]["doubt"]["judgement"]["outcome"], "repair")
        self.assertTrue(G.JUDGE)

    def test_a_books_own_names_list_reaches_every_sentence(self):
        # units 7add2d18 (glossunits.book_names): सोना is Sona through the whole story, never "gold"; the list is
        # made once for the book from its sentences and their translations, and given to every units(names=)
        import analyzer
        if not analyzer.available("hi", syntax=True):
            self.skipTest("no Hindi analyzer here")
        import json
        from unittest import mock
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "hi-book-names.json"),
                  encoding="utf-8") as f:
            book = [tuple(x) for x in json.load(f)["sentences"]]
        units = [{"key": "k%d" % n, "address": {}, "sentence": s,
                  "chunks": [{"j": 0, "fa": s, "span": [0, len(s)], "todo": True}]} for n, (s, _t) in enumerate(book)]
        seen = []
        with mock.patch.object(G, "read_sentence", lambda *a, **k: seen.append(k.get("context") or a[5]) or
                               {"chunks": [], "words": []}):
            G.gloss_units("hi", "en", units, levels=["dictionary", "analyzer"],
                          context={"translation": dict(book)})
        self.assertTrue(seen)
        self.assertTrue(all("सोना" in (c.get("names") or ()) for c in seen), [c.get("names") for c in seen])
        self.assertIn("सोना", G.NAMES_USED)            # the list it used, for the page to keep with the book

    def test_a_closed_class_takes_no_plural_ending(self):
        # de-en 23.2 «Ihren Wegen» "yous your ways", 90.6 «deren» "for whos": the endings' plural on a pronoun
        needs_dictionaries(self, "en")
        for core in ("you", "who"):
            w = {"equivalent": core, "endings": [{"span": [0, 1], "piece": "", "name": "plural", "key": "plural"}],
                 "unit": {"kind": "word"}, "lemma": core, "upos": "PRON"}
            self.assertEqual(G._phrase("en", w), core)
        w = {"equivalent": "way", "endings": [{"span": [0, 1], "piece": "", "name": "plural", "key": "plural"}],
             "unit": {"kind": "word"}, "lemma": "Weg", "upos": "NOUN"}
        self.assertEqual(G._phrase("en", w), "ways")

    def test_a_span_keeps_the_chunks_negation(self):
        # Design 1 switch 4, en-tr 50: «artık genç» for "no longer young" reversed the meaning; the translation's
        # «değildi» right after the span is taken into it
        s = "Sir William himself was no longer young."
        a = s.index("himself")
        r = G.read_sentence("en", "tr", s, [[0, a], [a, len(s)]],
                            levels=["dictionary", "analyzer", "translator", "sentence"],
                            context={"translation": "Sör William'ın kendisi artık genç değildi."})
        c = r["chunks"][1]
        if c["evidence"]["en"]["from"] != "span":
            self.skipTest("no span for the chunk with the installed dictionary")
        self.assertIn("değil", c["en"])

    def test_a_span_says_the_chunks_verb_as_its_endings_name_it(self):
        # fa-en 25 «انداخته اند؟» "have we been thrown?" (they, active, perfect); 121 «دوست دارن» "loves" (they);
        # 49 «راه می‌افته» "has started" (a present)
        needs_dictionaries(self, "en")
        def verb(*endings):
            return {"lemma": "x", "unit": {"kind": "word", "words": ["x"]}, "equivalent": "to x", "aux": None,
                    "endings": [{"key": k, "name": n} for k, n in endings], "evidence": {"chose": "sense"},
                    "upos": "VERB"}
        they_perf = verb(("form", "they, perfect"))
        they_pres = verb(("form", "they, present"))
        he_pres = verb(("form", "he, she, present"))
        if not G._verbish(they_perf):
            self.skipTest("a word with a verb's endings is no verb here")
        self.assertFalse(G._verb_fits("en", [they_perf], [0], "have we been thrown".split()))
        self.assertTrue(G._verb_fits("en", [they_perf], [0], "they have thrown".split()))
        self.assertFalse(G._verb_fits("en", [they_pres], [0], ["loves"]))
        self.assertTrue(G._verb_fits("en", [they_pres], [0], ["love"]))
        self.assertFalse(G._verb_fits("en", [he_pres], [0], "has started".split()))
        self.assertTrue(G._verb_fits("en", [he_pres], [0], ["starts"]))

    def test_a_name_is_a_capitalised_translation_word_whose_consonants_agree_with_its_sound(self):
        # fa-en 40 «از خانواده‌های مشنگ» "from Ming families.": مشنگ (dumb; the book's Muggle) was made a name by its
        # letters being like "Ming"; a name's consonants agree with its sound (hāgrid ~ Hagrid), not merely near
        needs_dictionaries(self, "en", "fa")
        for said, word in (("hāgrid", "Hagrid"), ("makgonagāl", "McGonagall"), ("flitvik", "Fleetwick"),
                           ("dādli", "Dudley"), ("suren", "Soren"), ("hermyun", "Hermione")):
            self.assertTrue(G._sound_agrees(said, word), (said, word))
        for said, word in (("mašang", "Ming"), ("hāgrid", "Hager"), ("dādli", "Daly")):
            # every consonant of the sound, in order, in the capitalised word (the coordinator, 2026-12-24)
            self.assertFalse(G._sound_agrees(said, word), (said, word))
        s = "خیلی از بهترین جادوگرا از خانواده‌های مشنگ بودن."
        r = G.read_sentence("fa", "en", s, [[0, len(s)]], levels=["dictionary", "analyzer"],
                            context={"translation": "Many of the best magicians were from Ming families."})
        w = next(w for w in r["words"] if w["lemma"] == "مشنگ")
        self.assertNotEqual(w["evidence"]["chose"], "name")
        # fa-en 113 «نقشه یا تابلو بخونن» "maps or Tāblo": units guessed تابلو a name beside the analyzer's reading, with
        # no sign of one (no name entry, no title, no PROPN, no translation's word): it is the word it is
        s = "ولی گربه‌ها که نمی‌تونن نقشه یا تابلو بخونن.»"
        r = G.read_sentence("fa", "en", s, [[0, len(s)]], levels=["dictionary", "analyzer"])
        w = next(w for w in r["words"] if w["lemma"] == "تابلو")
        self.assertNotEqual(w["evidence"]["chose"], "name")
        self.assertNotIn("Tāblo", r["chunks"][0]["en"])
        # a name with a sign keeps it, and says which
        s = "آنگاه به سوی پروفسور مک‌گونگال و هاگرید بازگشت."
        r = G.read_sentence("fa", "en", s, [[0, len(s)]], levels=["dictionary", "analyzer"],
                            context={"translation": "Then he went back to Professor McGonagall and Hagrid."})
        signs = {w["lemma"]: w.get("name_sign") for w in r["words"] if w["evidence"]["chose"] == "name"}
        self.assertEqual(signs.get("هاگرید") and signs.get("مک‌گونگال") and True, True, signs)

    def test_how_never_contradicts_the_choice(self):
        # بود "to be (past)" was "nothing in the dictionaries": a grammar word or an auxiliary says it is one, a meaning
        # chosen by nothing but the dictionary says so in a reader's words
        needs_dictionaries(self, "en", "fa")
        s = "هری آنجا بود."
        w = G.choose_at("fa", "en", s, [s.index("بود"), len(s) - 1], levels=["dictionary"])
        self.assertEqual(w["equivalent"], "to be")
        self.assertEqual(w["how"], "an auxiliary")
        s = "کتاب را خواند."
        w = G.choose_at("fa", "en", s, [s.index("را"), s.index("را") + 2], levels=["dictionary"])
        self.assertEqual(w["how"], "a grammar word")
        for w in G.read_sentence("fa", "en", "شیر آمد", [[0, 7]], levels=["dictionary"])["words"]:
            if w["equivalent"]:
                self.assertNotIn("nothing", w["how"])
                self.assertIn(w["how"].split(";")[0], ("the dictionary's usual meaning", "its only meaning",
                                                      "the unit's own entry", "its part of speech",
                                                      "the commonest in human translations"))

    def test_the_word_as_written_before_a_peel(self):
        # چای "tea" never چا with no meaning; درود the greeting, never "to reap" by its verb; a verb's living form stays
        # the verb (کرد: did, never Kurd), and the translation still decides where it speaks
        needs_dictionaries(self, "en", "fa")
        def at(s, word, lv=("dictionary",), ctx=None):
            return G.choose_at("fa", "en", s, [s.index(word), s.index(word) + len(word)], levels=list(lv), context=ctx)
        self.assertEqual(at("چای را خورد.", "چای")["equivalent"], "tea")
        self.assertEqual(at("چای را خورد.", "چای")["lemma"], "چای")
        self.assertIn(at("درود!", "درود")["equivalent"], ("hail", "hello", "greeting", "salutation"))
        self.assertIn(at("او آن را کرد.", "کرد")["equivalent"], ("to do", "to make"))
        self.assertIn(at("او رفت.", "رفت")["equivalent"], ("to go", "to leave"))

    def en(self, code, s, translation=None, levels=("dictionary", "analyzer")):
        r = G.read_sentence(code, "en", s, context={"translation": translation} if translation else None,
                            levels=None if translation else list(levels))
        return r["chunks"][0]

    def test_a_possessive_compound_in_the_learners_order(self):
        # the ezafe's name keeps its "of" and its head "the" (the book of Parviz, never "book Parviz"); a pronoun in
        # an ezafe is the head's possessive (my house); Turkish's owner said after what it owns, the case first
        needs_dictionaries(self, "en", "fa", "tr")
        self.assertEqual(self.en("fa", "کتابِ پرویز")["en"], "the book of Parviz")
        self.assertEqual(self.en("fa", "خانه‌ی من")["en"], "my house")
        self.assertEqual(self.en("tr", "evin kapısına")["en"], "to the door of the house")
        self.assertEqual(self.en("tr", "okul bahçesinde")["en"], "in the garden of the school")

    def test_a_pronoun_in_its_object_form_and_the_reflexive(self):
        # after a preposition, or marked as the object: with us, from them; خودت yourself, never "self"
        needs_dictionaries(self, "en", "fa")
        self.assertIn("with us", self.en("fa", "او با ما آمد.")["en"])
        self.assertEqual(self.en("fa", "برای شما و از آنها")["en"], "for you and from them")
        self.assertEqual(self.en("fa", "به خودت")["en"], "to yourself")
        self.assertTrue(self.en("fa", "او گلبپخ را دید.")["en"].startswith("he/she "))   # a dropped word between

    def test_one_possessive_over_a_coordination(self):
        # پدر و مادرش: his father and mother, composed or with the translation's words (the borrowed "his
        # father" is never dropped beside the composed "his mother")
        needs_dictionaries(self, "en", "fa")
        self.assertEqual(self.en("fa", "پدر و مادرش")["en"], "his father and mother")
        self.assertIn("father", self.en("fa", "به پدر و مادرش", "He wrote a letter to his father and mother.")["en"])

    def test_a_word_nothing_reads_is_left_out_and_the_chunk_weak(self):
        needs_dictionaries(self, "en", "fa")
        c = self.en("fa", "او گلبپخ را دید.")
        self.assertEqual(re.findall(r"\b[A-Z]\w+", c["en"]), [])     # never its letters ("Gelbepx") as English
        self.assertTrue(c["evidence"]["weak"])
        self.assertIn("Parviz", self.en("fa", "کتابِ پرویز")["en"])     # a name is said

    def test_the_verb_never_lost_and_an_adverb_before_it(self):
        # a verb whose borrowed words would be only its person (they) keeps its own meaning
        needs_dictionaries(self, "en", "fa", "tr")
        c = self.en("fa", "از مدرسه خارج شدند.", "Then they came out of the school.")
        self.assertRegex(c["en"], r"\b(came|exit|exited|left|went)\b")
        self.assertEqual(self.en("fa", "حالا باید")["en"], "now must")
        self.assertEqual(self.en("fa", "چرا باید")["en"], "why must")
        # an infinitive said after the finite verb it completes: "I wanted to read", never "to read I wanted"
        self.assertIn("I wanted to read", self.en("tr", "Kitabı okumak istedim.")["en"])
        self.assertTrue(self.en("tr", "Onu görmek istedik.")["en"].startswith("we wanted to see"))

    def test_the_catalan_past_as_the_units_name_it_now(self):
        # the merged units name va "3sg past" (the periphrasis known): still one past verb, never "went died"
        needs_dictionaries(self, "ca", "en")
        en = self.en("ca", "La nena va trencar el got.")["en"]
        self.assertIn("broke", en)
        self.assertNotIn("went", en)

    def test_the_article_english_wants(self):
        # (پسر is boy and son: this pack's sentences say boy)
        own_pack(self, **{"پسر": ("boy", "boy", ("یک پسر آمد", "پسر کوچک", "آن پسر کیست"))})
        # a bare subject, or an object marked as one (-I, را), is a known one; a name, a word with its own
        # possessive or determiner, and "something" take none
        needs_dictionaries(self, "en", "fa", "tr")
        self.assertEqual(self.en("tr", "Doktor geldi.")["en"], "the doctor came.")
        self.assertEqual(self.en("tr", "Kapıyı açtım.")["en"], "I opened the door.")
        self.assertEqual(self.en("fa", "پسر آمد.")["en"], "the boy came.")
        self.assertEqual(self.en("tr", "Sonra Ayşe geldi.")["en"], "then Ayşe came.")
        self.assertEqual(self.en("tr", "Annem rafları aradı.")["en"].split()[:2], ["my", "mother"])

    def test_a_character_row_gives_no_sound(self):
        # ja.db's character rows hold "First grade kyōiku kanji" where a sound goes: never a sound; the lemma's other
        # entries say it (君 kimi, 庭 niwa, 猫 neko); a sound that is no reading is none
        needs_dictionaries(self, "en", "ja")
        for lemma, sound in (("君", "kimi"), ("庭", "niwa"), ("猫", "neko")):
            self.assertEqual(G._head_sound("ja", lemma), sound)
        self.assertEqual(G._head_sound("ja", "車"), "kuruma")
        s = "猫が好きです。"
        voc = G.read_sentence("ja", "en", s, [[0, len(s)]], levels=["dictionary"])["chunks"][0]["voc"]
        self.assertIn("\\dw{猫}{neko}", voc)
        self.assertNotIn("kanji", voc)
        # nor a meaning where the lemma has a word's entry: 君 never "king" (the character's), 本 book (never
        # "falcons", the counter's)
        for s, bad, good in (("君は誰ですか。", "king", "{kimi}"), ("私は本を読みます。", "falcons", "book")):
            voc = G.read_sentence("ja", "en", s, [[0, len(s)]], levels=["dictionary"])["chunks"][0]["voc"]
            self.assertNotIn(bad, voc)
            self.assertIn(good, voc)

    def test_the_working_samples_regressions(self):
        # #113: a modal with its verb a few words on (نمی‌تونن نقشه یا تابلو بخونن: cannot … read), never "does not
        # can"; #14: a participle units read as its own lemma before بود is the pluperfect (had stood up / got up)
        needs_dictionaries(self, "en", "fa", "tr")
        def en(s, spans=None, lv=("dictionary", "analyzer")):
            return G.read_sentence("fa", "en", s, spans or [[0, len(s)]], levels=list(lv))["chunks"]
        got = en("گربه‌ها نمی‌تونن نقشه یا تابلو بخونن.")[0]["en"]
        self.assertNotIn("does not can", got)
        self.assertRegex(got, r"cannot .*read|cannot read", got)
        s = "دین توماس که از روی صندلی‌اش برخاسته بود دوباره نشست."
        a = s.index("برخاسته")
        got = en(s, [[0, a - 1], [a, a + len("برخاسته بود")], [a + len("برخاسته بود") + 1, len(s)]])[1]["en"]
        self.assertRegex(got, r"^had (stood|got) up", got)
        # #61: a subject's name stays with it (Aunt Petunia wanted), the verb after both
        s = ("یک بار دیگر خاله پتونیا می‌خواست پلیور زشت دادلی را که قهوه‌ای‌رنگ بود و منگوله‌های نارنجی داشت به زور"
             " تن هری بپوشاند.")
        a, b = s.index("خاله"), s.index("می‌خواست") + len("می‌خواست")
        got = G.read_sentence("fa", "en", s, [[0, a - 1], [a, b], [b + 1, len(s)]], levels=["dictionary", "analyzer"],
                              context={"translation": "Once again, Aunt Petunia tried to force Harry to wear "
                                                      "Dudley's ugly brown plover with orange sleeves."})[
            "chunks"][1]["en"]
        self.assertTrue(got.startswith("Aunt Petunia"), got)
        # a word hangs on the subject only when the parse says so: Hasan'ın is yanına's, after the verb
        s = "— Ben Hasan'ın yanına gideceğim, dedim."
        got = G.read_sentence("tr", "en", s, [[0, 32], [33, len(s)]], levels=["dictionary", "analyzer"])
        self.assertNotIn("I to the side", got["chunks"][0]["en"], got["chunks"][0]["en"])

    def test_the_voc_line_says_what_its_meaning_is(self):
        # a compound verb's head has its sound, made of its words' own (گردن زدن gardan zadan); a verb's form is
        # never named beside a noun's meaning (درود "greeting", never "greeting (he, she, past)")
        needs_dictionaries(self, "en", "fa")
        def voc(s):
            return G.read_sentence("fa", "en", s, [[0, len(s)]], levels=["dictionary"])["chunks"][0]["voc"]
        got = voc("او را گردن زدند.")
        self.assertRegex(got, r"\\dw\{گردن زدن\}\{\w+ \w+\} to kill", got)
        self.assertNotIn("past", voc("درود بر شما."))
        self.assertIn("(he, she, past)", voc("او کتاب را خواند."))

    def test_the_voc_line_shows_the_sense_the_gloss_used_and_a_verbs_dictionary_form(self):
        # fa-en 17 «و زود» glossed "and soon" said زود "early"; 120 «چاشت مرا» "my breakfast" said "morning"; 35
        # اشتباه کردن said "wrong", 86 خارج شدن "left" (two readers, 2026-12-23): the line takes the sense the
        # chunk's gloss used when the word's sources list it, and a verb's line its dictionary form -- never a word
        # the sources do not give
        def w(lemma, eq, kind="word", upos="NOUN"):
            return {"lemma": lemma, "equivalent": eq, "unit": {"kind": kind}, "upos": upos, "feats": None,
                    "sense": None, "endings": []}
        lem = {"left": "leave", "came": "come"}.get
        m = lambda x, en, listed, others=(): G._voc_meaning("en", x, en, others, listed, lambda t: lem(t, t))
        self.assertEqual(m(w("زود", "early"), "and soon", ["early", "quickly", "soon"]), "soon")
        self.assertEqual(m(w("چاشت", "morning"), "my breakfast", ["morning", "noon", "breakfast"]), "breakfast")
        self.assertEqual(m(w("درست", "right"), "just like Filch's eyes.", ["right", "exact"]), "right",
                         "just is no meaning درست's sources list")
        self.assertEqual(m(w("دست", "hand"), "his hand and soon", ["hand", "soon"]), "hand",
                         "the meaning the gloss already says stays")
        self.assertEqual(m(w("زود", "early"), "and soon", ["early", "soon"], others=["soon"]), "early",
                         "another word's meaning in the gloss is not this word's")
        cv = lambda lemma, eq: w(lemma, eq, "compound-verb", "VERB")
        self.assertEqual(m(cv("اشتباه کردن", "wrong"), "you are wrong.", ["to make a mistake", "err", "wrong"]),
                         "to make a mistake")
        self.assertEqual(m(cv("خارج شدن", "left"), "they left Gringotts.", ["exit", "went out", "left"]),
                         "to leave")
        self.assertEqual(m(cv("درآمدن", "came out"), "came out", ["came out"]), "to come out")
        self.assertEqual(m(cv("کردن", "to do"), "did it", ["to do"]), "to do")
        self.assertEqual(m(w("کتاب", "book"), "the book", ["book"]), "book")

    def test_the_vocabulary_line_and_a_tap_say_the_sound_the_line_chose(self):
        # sound's 5388b9ae (fa-en 65 سر sirr -> sar; 127 جرئت no sound -> jor'at): the entry's sound is the one the
        # line said, glosssound.head_sound first, the dictionary's head sound after; a tap says the same
        import glosssound
        from unittest import mock
        w = {"lemma": "سر", "said": "sar-am", "unit": {"words": ["سرم"], "kind": "word", "pieces": []}, "span": [0, 3],
             "equivalent": "head", "endings": [], "upos": "NOUN", "feats": None, "sense": None, "evidence": {}}
        with mock.patch.object(glosssound, "head_sound", return_value="sar") as hs, \
                mock.patch.object(G, "_head_sound", return_value="sirr"):
            self.assertEqual(G._word_sound("fa", w), "sar")
            hs.assert_called_with("fa", "سر", "sar-am", "سرم")
            with mock.patch.object(G, "read_sentence", return_value={"words": [dict(w)], "chunks": []}):
                self.assertEqual(G.choose_at("fa", "en", "سرم", [0, 3])["sound"], "sar")
        with mock.patch.object(glosssound, "head_sound", return_value=""), \
                mock.patch.object(G, "_head_sound", return_value="sirr"):
            self.assertEqual(G._word_sound("fa", w), "sirr", "no sound from the line: the dictionary's")

    def test_a_joined_head_with_vowel_marks_has_its_pieces_sounds(self):
        # table heads (fa-en 57 مُعْتَقِد بودَن, 132 به اسمِ) went out with no sound: a head of several words takes its
        # words' own sounds, each looked up without its vowel marks
        import lookup
        from unittest import mock
        heads = {"به": "be", "اسم": "esm", "معتقد": "mo'taqed", "بودن": "budan"}
        with mock.patch.object(lookup, "entry_of", side_effect=lambda c, x: {"head_sound": heads[x]} if x in heads
                               else None), mock.patch.object(lookup, "_conn", side_effect=RuntimeError):
            self.assertEqual(G._head_sound("fa", "به اسمِ"), "be esm")
            self.assertEqual(G._head_sound("fa", "مُعْتَقِد بودَن"), "mo'taqed budan")
            self.assertEqual(G._head_sound("fa", "به چیزِ"), "", "a piece with no sound: no sound for the head")

    def test_a_unit_whose_piece_is_a_form_takes_the_forms_sound(self):
        # dict, 12-25 (both blind readers): the written unit «अच्छी तरह» went out as \dw{अच्छी तरह}{} -- अच्छी is no
        # headword, only a form of अच्छा, and its sound is the form row's roman (acchī)
        import lookup
        import sqlite3
        from unittest import mock
        c = sqlite3.connect(":memory:")
        c.execute("CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT, translit TEXT)")
        c.execute("CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT, roman TEXT, ipa TEXT)")
        c.execute("INSERT INTO entry VALUES (1, 'अच्छा', 'adj', 'acchā'), (2, 'तरह', 'noun', 'tarah')")
        c.execute("INSERT INTO form VALUES ('अच्छी', 1, 'direct feminine singular', 'acchī', ''),"
                  " ('बिना', 9, 'x', '', '')")
        with mock.patch.object(lookup, "entry_of", return_value=None), mock.patch.object(lookup, "_conn", return_value=c):
            self.assertEqual(G._head_sound("hi", "अच्छी तरह"), "acchī tarah")
            self.assertEqual(G._head_sound("hi", "बिना तरह"), "", "a form row with no sound: no sound for the head")
            self.assertEqual(G._head_sound("hi", "अच्छी"), "", "one word: the form's sound is not the head's")

    def test_no_function_of_the_module_is_defined_twice(self):
        # 339dd57b defined a second _content, which replaced the first for the whole module (fa-en 45 "each other" ->
        # "other", 55 "to grow up" -> "to grow", 96 a span refused): a name is defined once
        import ast
        import collections
        tree = ast.parse(open(G.__file__, encoding="utf-8").read())
        n = collections.Counter(x.name for x in tree.body if isinstance(x, (ast.FunctionDef, ast.ClassDef)))
        self.assertEqual([k for k, v in n.items() if v > 1], [])

    def test_a_span_with_no_content_word_never_glosses_a_chunk_with_a_content_unit(self):
        # fa-en 49 «ساعت یازده راه می‌افته.»: NLLB "It's 11 o'clock in the morning." gave the chunk «راه می‌افته.» the
        # span "it's.", though the chunk holds راه افتادن (start); quickmt said "It leaves at eleven o'clock."
        unit = {"equivalent": "start", "unit": {"kind": "compound-verb"}}
        grammar = {"equivalent": "", "unit": {"kind": "grammar"}}
        g = G._empty_span
        self.assertEqual(g("en", "it's.\u201d", "leaves", [unit], [0]), "second")
        self.assertEqual(g("en", "it's.", "it is", [unit], [0]), "composed", "the second says no more: compose")
        self.assertEqual(g("en", "it's.", None, [unit], [0]), "composed")
        self.assertIsNone(g("en", "it leaves", "leaves", [unit], [0]), "a span with a content word stands")
        self.assertIsNone(g("en", "it's", None, [grammar], [0]), "a chunk of grammar words only: the span stands")
        self.assertIsNone(g("it", "è", None, [unit], [0]))

    def test_a_meaning_vulgar_in_every_sense_is_never_chosen_unless_the_translation_says_it(self):
        # آمدن: a bilingual source lists "to arrive / cum / to come"; the vocabulary line said "cum" (two readers)
        needs_dictionaries(self, "en", "fa")
        s = "انگار همین دیروز بود که مامانت برای خریدن اولین چوب‌دستیش به اینجا اومده بود."
        t = "It seems like only yesterday that your mother came here to buy her first wand."
        w = G.choose_at("fa", "en", s, [s.index("اومده"), s.index("اومده") + len("اومده")],
                        levels=["dictionary", "analyzer", "corpus"], context={"translation": t})
        self.assertNotEqual(w["equivalent"], "cum")
        self.assertNotIn("cum", [a["text"] for a in w.get("alternatives") or ()])

    def test_the_writers_forms_on_the_installed_dictionaries(self):
        # units name the group on its participle (شده بود: he, she, pluperfect) and the progressive's verb
        needs_dictionaries(self, "en", "fa", "it", "tr")
        self.assertEqual(self.en("fa", "ما نامه را نوشته بودیم.")["en"],         # (8): no label of ours inside
                         "we had written the letter." if G.COMPOSED_CLEAN else "we had written the letter (obj.).")
        from unittest import mock
        with mock.patch.object(G, "COMPOSED_CLEAN", False):
            self.assertEqual(self.en("fa", "ما نامه را نوشته بودیم.")["en"], "we had written the letter (obj.).")
        self.assertRegex(self.en("fa", "داره شروع می‌شه.")["en"], r"\bis (beginning|starting)\b")
        self.assertRegex(self.en("fa", "هوا تاریک شده بود.")["en"], r"\bhad become\b")
        it = lambda code, s: G.read_sentence(code, "it", s, levels=["dictionary", "analyzer"])["chunks"][0]["en"]
        self.assertIn("era diventato", it("fa", "هوا تاریک شده بود."))
        self.assertIn("sta cominciando", it("fa", "فیلم داره شروع می‌شه."))
        self.assertIn("aveva letto", it("fa", "او کتاب را خوانده بود."))     # the pack's «legge»: leggere's form
        self.assertIn("giocavano", it("fa", "بچه‌ها داشتند بازی می‌کردند."))
        # the progressive's داشتن has no می- and never takes a verb past its clause (fa-en 128: «کندشده می‌داشتم؛ بدون
        # زحمت نفس می‌کشیدم» left the chunk empty)
        s = "کندشده می‌داشتم؛ بدون زحمت نفس می‌کشیدم."
        a = s.index("؛") + 1
        first = G.read_sentence("fa", "en", s, [[0, a], [a + 1, len(s)]], levels=["dictionary", "analyzer"])["chunks"][0]
        self.assertTrue(first["en"], first)
        # Turkish: the optative's let, the conditional's if (once after eğer), the copula of a noun or adjective
        self.assertEqual(self.en("tr", "Bakayım.")["en"], "let me look.")
        self.assertEqual(self.en("tr", "Gidelim.")["en"], "let's go.")
        self.assertEqual(self.en("tr", "Eğer söylersem kızar.")["en"], "if I say get hot.")
        self.assertEqual(self.en("tr", "Ben çok yorgundum.")["en"], "I was very tired.")
        self.assertEqual(self.en("tr", "O bir doktordu.")["en"], "he/she was a doctor.")
        self.assertIn("apparently ill", self.en("tr", "Adam hastaymış.")["en"])
        self.assertIn("if in", self.en("tr", "Ali evdeyse gel.")["en"])
        # çok: the readers chose "molto" WITH pivotrank's order; today's default (pivotrank off, e5cea479) gives
        # "estremamente": the Italian block decides the default. Each compiled into its own folder, never the
        # worktree's lexicon/ (a stale compile once hid the change)
        import glosslexicon
        keep = (glosslexicon.LEXICON_DIR, glosslexicon.PIVOTRANK)
        self.addCleanup(lambda: (setattr(glosslexicon, "LEXICON_DIR", keep[0]),
                                 setattr(glosslexicon, "PIVOTRANK", keep[1])))
        for pivot, want in ((True, "ero molto stanco"), (False, "ero estremamente stanco")):
            glosslexicon.LEXICON_DIR, glosslexicon.PIVOTRANK = own_folder(self), pivot
            clear_read_caches()
            self.assertIn(want, it("tr", "Ben çok yorgundum."), "pivotrank %s" % pivot)
        glosslexicon.LEXICON_DIR, glosslexicon.PIVOTRANK = keep
        clear_read_caches()
        self.assertEqual(self.en("tr", "Gelmişti.")["en"], "had come.")

    def chunks(self, code, s, spans, translation):
        r = G.read_sentence(code, "en", s, spans, context={"translation": translation})
        return [(c["en"], c["evidence"]["en"]["from"]) for c in r["chunks"]]

    def test_a_span_takes_the_small_word_its_chunk_carries(self):
        # onu (him, its object ending), او را (him): the translation's pronoun just after the span goes with it
        needs_dictionaries(self, "fa", "tr")
        self.assertEqual(self.chunks("tr", "Kapıyı açarken onu gördüm.", [[0, 14], [15, 26]],
                                     "While opening the door, I saw him.")[1], ("I saw him.", "span"))
        self.assertEqual(self.chunks("fa", "وقتی او را دیدم خندیدم.", [[0, 15], [16, 23]],
                                     "When I saw him, I laughed.")[0], ("When I saw him", "span"))

    def test_the_translation_divided_among_the_chunks(self):
        # L1: the translation decided for the sentence as a whole, every word in one piece or left over; a word said
        # twice (came … came) goes to the chunk it completes, where chunk by chunk the first chunk's window swallowed
        # the second's; at dictionary level, with no sentence model's links; on by default since the ruling after
        # turn 11 (window mode); no translation, nothing
        needs_dictionaries(self, "en", "tr")
        self.assertTrue(G.DIVIDE)
        self.assertEqual(G.DIVIDE_MODE, "window")
        keep = G.DIVIDE
        G.DIVIDE = True
        try:
            s = "Ali geldi, Ayşe de geldi."
            got = G.read_sentence("tr", "en", s, [[0, 10], [11, len(s)]], levels=["dictionary"],
                                  context={"translation": "Ali came, and Ayşe came too."})["chunks"]
            self.assertEqual([(c["en"], c["evidence"]["en"]["from"]) for c in got],
                             [("Ali came", "span"), ("Ayşe came.", "span")])
            self.assertTrue(got[1]["evidence"]["en"].get("divided"))
            s = "Kitabı aldım, defteri de aldım."
            got = G.read_sentence("tr", "en", s, [[0, 12], [13, len(s)]], levels=["dictionary"],
                                  context={"translation": "I took the book, and I took the notebook too."})["chunks"]
            self.assertEqual(got[1]["en"], "I took the notebook.")
            got = G.read_sentence("tr", "en", s, [[0, 12], [13, len(s)]], levels=["dictionary"])["chunks"]
            self.assertNotIn("divided", got[1]["evidence"]["en"])
            self.assertEqual(got[1]["evidence"]["en"]["from"], "composed")
        finally:
            G.DIVIDE = keep

    def test_a_piece_on_two_confirmations(self):
        # 6.M.3: "volume" is no listed equivalent of kitap; the translator's own attribution (a plug-in aligner) and
        # the chunk translated alone both give it to Kitabı: two kinds, the piece is written and says why; one kind
        # alone (the attribution, the chunk alone saying something else) is not enough
        needs_dictionaries(self, "en", "tr")
        import sys
        import types
        import glosstranslate
        s = "Kitabı aldım."
        alone = {"Kitabı": "the volume"}
        fake = types.ModuleType("glossscore")
        fake.attribute = lambda code, gloss, sentence, chunks, translation, tspans: {
            "strength": [[0.0, 1.0], [0.0, 1.0], [0.9, 0.1], [0.9, 0.1]], "unexpressed": []}
        fake.ATTRIBUTE_STRONG = 0.5       # the real module's threshold (A1 reads it)
        keep = (glosstranslate.translate, glosstranslate.others, sys.modules.get("glossscore"), G.DIVIDE, G.CONFIRM,
                dict(G.ALIGNERS), G._agree_for)
        G._agree_for = lambda gloss, words, mine: None     # the witnesses of this test only, not pages' glossagree
        keep_agree = G._agreed_claims
        G._agreed_claims = lambda *a: None
        glosstranslate.translate = lambda c, g, ss, provider=None, **k: [
            alone.get(x, "I bought the volume.") for x in ss]
        glosstranslate.others = lambda c, g, besides=None: []
        sys.modules["glossscore"] = fake
        G.DIVIDE, G.CONFIRM, G.ALIGNERS["attribute"] = True, True, True
        read = lambda: G.read_sentence("tr", "en", s, [[0, 6], [7, len(s)]],
                                       levels=["dictionary", "analyzer", "translator"])["chunks"][0]
        try:
            c = read()
            alone["Kitabı"] = "the book"
            one = read()
        finally:
            glosstranslate.translate, glosstranslate.others = keep[0], keep[1]
            if keep[2] is None:
                sys.modules.pop("glossscore", None)
            else:
                sys.modules["glossscore"] = keep[2]
            G.DIVIDE, G.CONFIRM, G._agree_for = keep[3], keep[4], keep[6]
            G._agreed_claims = keep_agree
            G.ALIGNERS.clear()
            G.ALIGNERS.update(keep[5])
        self.assertEqual((c["en"], c["evidence"]["en"]["from"]), ("the volume", "span"))
        self.assertEqual(c["evidence"]["en"]["confirmed"], {"volume": ["alone", "attribute"]})
        self.assertNotEqual(one["evidence"]["en"]["from"], "span")

    def test_a_written_gloss_takes_no_word_attribute_gives_another_chunk(self):
        # 128 «کندشده می‌داشتم؛» was written "that I could have my thoughts and emotions": thoughts and emotions are the
        # chunk before's (attribute gives them to it strongly), so they are another chunk's words for the guard
        tw = ["i", "wished", "my", "thoughts", "and", "emotions", "dulled"]
        got = {"strength": [[0.9, 0.1]] * 6 + [[0.2, 0.8]], "unexpressed": []}
        self.assertEqual(G._attributed_elsewhere(got, tw, 1), {"i", "wished", "my", "thoughts", "and", "emotions"})
        self.assertEqual(G._attributed_elsewhere(got, tw, 0), {"dulled"})
        self.assertEqual(G._attributed_elsewhere(None, tw, 1), set())
        self.assertTrue(G.WRITE_OTHERS_BY_ATTRIBUTE, "on: 1 better, 1 the same of 2 (blind A/B 2026-12-23)")
        self.assertIsNone(G.REFUSE_FLAGGED, "off: composed lost 16.5 to 4.5, shorter 11.5 to 3.5, words 28 to 2")
        self.assertIn("another chunk's word", G._written_guards(
            "en", "that I could have my thoughts and emotions", "dulled had", [{"kind": "word", "meanings": ["dull"]}],
            G._attributed_elsewhere(got, tw, 1), None))

    def test_a_flagged_span_refused_three_ways(self):
        # 1(d): a span attribute flags (its words for the chunk are not the span's) refused to the composed gloss, to
        # the words both give (a shorter span), or to the units' own first meanings side by side
        import glosstranslate
        t = "We'll get there, he said, it leaves at eleven."
        tsp = [list(x) for x in glosstranslate.words(t)]
        words = [{"equivalent": "road", "unit": {"kind": "word"}}, {"equivalent": "to fall", "unit": {"kind": "word"}},
                 {"equivalent": "", "unit": {"kind": "grammar"}}]
        S, A = [5, 6, 7, 8], [6, 7]          # the span "it leaves at eleven"; attribute: "leaves at"
        f = lambda mode, A=A: G._refuse_flagged(mode, t, tsp, A, S, words, [0, 1, 2], "road falls")
        self.assertEqual(f("composed"), ("road falls", "composed"))
        self.assertEqual(f("shorter"), ("leaves at", "span"))
        self.assertEqual(f("shorter", A=[2, 3]), ("road falls", "composed"), "both give nothing: the composed gloss")
        self.assertEqual(f("words"), ("road · to fall", "words"))
        self.assertIsNone(f(None))

    def test_a_page_asks_each_translator_once(self):
        # the owner's speed item (2026-12-23): a page's sentences go to the second translator in one call, as to the
        # first, never one call a sentence; what each sentence reads is the same
        needs_dictionaries(self, "en", "fa")
        import glosstranslate
        import translators
        asked = []
        keep = (translators.translate, glosstranslate.others, glosstranslate.translator, LX.LEXICON_DIR)
        LX.LEXICON_DIR = own_folder(self)
        glosstranslate.translator = lambda code, gloss: "one"
        glosstranslate.others = lambda code, gloss, besides=None: ["two"]
        translators.translate = lambda provider, a, b, texts: asked.append((provider, list(texts))) or [
            ("The lion is big." if provider == "one" else "The lion is large.") for _ in texts]
        units = [{"key": "s%d" % k, "address": {"at": "p:%d" % k}, "sentence": s,
                  "chunks": [{"j": 0, "fa": s, "words": s.split(), "span": [0, len(s)], "todo": True, "vals": {}}]}
                 for k, s in enumerate(["شیر بزرگ است.", "شیر بزرگ بود."])]
        try:
            G.gloss_units("fa", "en", units, levels=["dictionary", "translator"])
        finally:
            translators.translate, glosstranslate.others, glosstranslate.translator, LX.LEXICON_DIR = keep
        self.assertEqual([p for p, t in asked if len(t) > 1 or p == "two"], ["one", "two"], asked)

    def test_a_chunk_still_composed_is_written_and_checked(self):
        # 6.L: glossmodel.compose writes a chunk still composed (where the writing model earned it); the written gloss
        # is kept only where every word of meaning in it is one the composed gloss, a unit's meanings or the
        # translation say ("opened the door" kept; "slammed the door" thrown, counted in WRITE_THROWN)
        needs_dictionaries(self, "en", "tr")
        needs_writer(self)
        import glossmodel
        said = []
        keep = (glossmodel.compose, G.WRITE)
        glossmodel.compose = lambda code, gloss, sentence, translation, chunk, units, composed: said[0]
        G.WRITE = True
        read = lambda: G.read_sentence("tr", "en", "Kapıyı açtı.", None,
                                       levels=["dictionary", "analyzer", "writing"])["chunks"][0]
        try:
            said[:] = ["he opened the door."]
            ok = read()
            G.WRITE_THROWN.clear()
            said[:] = ["he slammed the door."]
            thrown = read()
        finally:
            glossmodel.compose, G.WRITE = keep
        self.assertEqual((ok["en"], ok["evidence"]["en"]["from"]), ("he opened the door.", "written"))
        self.assertNotEqual(thrown["evidence"]["en"]["from"], "written")
        self.assertEqual([x[1] for x in G.WRITE_THROWN], ["he slammed the door."])

    def test_a_name_of_several_words_is_never_read_word_by_word(self):
        # هرمیون گرنجر: units read a name (the translation says Hermione Granger); no dictionary explains it, and the
        # chooser's split of a unit nothing explains made it هر "every" + میون "muon"
        u = {"words": ["هرمیون", "گرنجر"], "lemma": "هرمیون گرنجر", "kind": "name", "sort": "name", "entry": None,
             "span": [0, 12], "pieces": [[0, 6], [7, 12]]}
        self.assertEqual(G._split("fa", "en", None, u, {"sentence": "هرمیون گرنجر", "use": set(), "analysis": None,
                                                      "folds": G._content_folds("fa", "هرمیون گرنجر"), "translation": "",
                                                      "tw": [], "earlier": {}}), [])

    def test_a_spelling_units_resolved_keeps_its_entry(self):
        # منو is the colloquial مرا ("me", obj.): units read it so, with its entry; the word as written has a headword
        # of its own (menu) that must not take the unit's place.  The written form's candidates are for a peel only
        # (چای "tea" beside the peel چا), never for a word units spelled again
        u = {"words": ["منو"], "lemma": "مرا", "kind": "word", "entry": {"dict": "bilingual", "id": 6114}}
        self.assertEqual(G._written_candidates("fa", "en", None, u, []), [])

    def test_inside_a_sense_its_order_stands_over_trust(self):
        # a sense the lexicon ranked (pivotrank: çok "very, too" molto, troppo, estremamente) keeps its first word
        # where nothing in the sentence argues: a later word's better trust never passes it (troppo, "too tired");
        # read blind on the 11 fa-it units where it did, the first won 5 to 3.5
        sense = {"origin": "bilingual", "entry": "1", "pos": "adv", "share": 0, "n": 0, "labels": ""}
        cands = [{"sense": sense, "eq": {"text": t, "trust": tr, "agree": 1, "rank": r, "proof": []}}
                 for r, (t, tr) in enumerate((("molto", 4), ("troppo", 3)))]
        G._vote(cands, {"lemma": "çok", "kind": "word"}, None, set(), None, {}, set(), "it")
        self.assertGreater(cands[0]["score"], cands[1]["score"])

    def test_a_written_gloss_says_its_own_chunk_and_no_other_s(self):
        # 6.L, step 4c: a written gloss is refused where a content word of it is a translation word the division gives
        # to another chunk and no unit of this chunk has (sakın bunu: "don't bring it in here again"), where it drops
        # the chunk's negation (bir daha buraya sokma.: "bring it in here again"), a content unit ("have to explain"
        # for باید همۀ اینها را), or is much shorter than the composed gloss; one that says the chunk is kept
        units = [{"kind": "word", "meanings": ["all"]}, {"kind": "word", "meanings": ["these", "this"]},
                 {"kind": "grammar", "meanings": ["must"]}]
        others = {"explain", "bring"}
        keep = dict(G.WRITE_GUARDS)
        self.assertEqual(keep, {"negation": True, "other": True, "units": False, "shorter": False, "names": True,
                                "vulgar": True},
                         "measured on step 4's readers: units and shorter refused more good written glosses than bad")
        G.WRITE_GUARDS.update(units=True, shorter=True)
        self.addCleanup(G.WRITE_GUARDS.update, keep)
        g = lambda written, composed="must all these", us=units, chunk="": G._written_guards(
            "en", written, composed, us, others, None, chunk)
        self.assertIsNone(g("all of these have to"))
        self.assertIn("another chunk's word", g("all these have to explain"))
        self.assertIn("a unit not said", g("have to explain these"))
        self.assertIn("a negation dropped", g("bring it here again", "not insert again to here",
                                              [{"kind": "word", "meanings": ["insert", "put in"]}]))
        self.assertIsNone(g("don't put it in here again", "not insert again to here",
                            [{"kind": "word", "meanings": ["insert", "put in"]}]))
        self.assertIn("much shorter", g("all", "must all these of the people here", units[:1]))
        # Italian's expletive non (finché non, non vedo l'ora) negates nothing: "until I went" keeps
        it = lambda written, composed, chunk: G._written_guards("en", written, composed, [], set(), None, chunk)
        self.assertIsNone(it("until I went", "until not went", "finché non sono andato"))
        self.assertIsNone(it("look forward to", "not see the hour", "Non vedo l'ora"))
        self.assertIn("a negation dropped", it("I see", "not I see", "Non vedo"))

    def test_a_span_attribute_flags_is_written_from_attribute_s_words(self):
        # 5b, the coordinator's ruling: where glossscore.attribute gives the chunk other words of the translation
        # than its span (با خودم حرف می‌زدم: span "I was talking", attribute "I was talking to myself"), the writing
        # model writes the chunk given attribute's run as its translation; where attribute agrees the span stands;
        # the model's pick chooses among span, run and written only where the pair earned "pick".  Off by default
        import glossscore
        import glossmodel
        self.assertFalse(G.FLAGGED_WRITE)
        t = "I was talking to myself and nobody heard."
        import glosstranslate
        tsp = [list(x) for x in glosstranslate.words(t)]
        tw = [t[a:b].casefold() for a, b in tsp]
        strong = [[1.0, 0.0]] * 5 + [[0.0, 1.0]] * 3      # the first five words the first chunk's
        keep = (glossscore.attribute, glossmodel.write, glossmodel.earned_jobs, glossmodel.pick, glossmodel.write_units)
        self.addCleanup(lambda: (setattr(glossscore, "attribute", keep[0]), setattr(glossmodel, "write", keep[1]),
                                 setattr(glossmodel, "earned_jobs", keep[2]), setattr(glossmodel, "pick", keep[3]),
                                 setattr(glossmodel, "write_units", keep[4])))
        asked = []
        glossscore.attribute = lambda *a, **k: {"strength": strong, "unexpressed": []}
        glossmodel.write_units = lambda s, w, i, g=None, translation=None: [{"text": "خودم", "meanings": ["myself", "self"]}]
        glossmodel.write = lambda c, g, s, tr, ch, us: asked.append((tr, us[0]["meanings"][0])) or "I was talking to myself"
        earned = {"write"}
        glossmodel.earned_jobs = lambda c, g=None: set(earned)
        glossmodel.pick = lambda c, g, s, span, opts: 0
        f = lambda en: G._flagged_written("fa", "en", "با خودم حرف می‌زدم و کسی نشنید.", "با خودم حرف می‌زدم",
                                          [[0, 18], [19, 31]], 0, t, tsp, tw, en, [], [], {})
        self.assertEqual(f("I was talking"), "I was talking to myself")
        self.assertEqual(asked, [("I was talking to myself", "myself")], "attribute's run as the translation, its word first")
        self.assertIsNone(f("I was talking to myself"), "attribute agrees: the span stands")
        earned.add("pick")
        self.assertEqual(f("I was talking"), "I was talking", "pick earned: its choice (the span, here) stands")

    def test_a_span_grows_to_its_own_edge_words(self):
        # A1: with خودم حرف می‌زدم the span "I was talking" stops short of "to myself", which attribute gives this chunk
        # and no neighbour's unit claims; a word another chunk's unit claims is never taken
        t = "I was talking to myself and nobody heard."
        import glosstranslate
        tsp = [list(x) for x in glosstranslate.words(t)]
        tw = [t[a:b].casefold() for a, b in tsp]
        got = {"strength": [[1.0, 0.0]] * 5 + [[0.0, 1.0]] * 3, "unexpressed": []}
        memo = {"got": got}
        self.assertTrue(G.EDGE_GROW, "A1 on: accepted on fa-en (blind A/B 2026-12-23)")
        self.assertEqual(G._grow_span(t, tsp, tw, 0, "I was talking", {}, {0, 1, 2}, memo), "I was talking to myself")
        self.assertEqual(G._grow_span(t, tsp, tw, 0, "I was talking", {3: {7}}, {0, 1, 2}, memo), None,
                         "'to' is another chunk's unit's: the span stops there")
        self.assertIsNone(G._grow_span(t, tsp, tw, 0, "I was talking to myself", {}, {0, 1, 2}, memo))
        # an interjection or a vocative no unit of the chunk means is never taken in ("man, take", "Oh, yeah")
        t2 = "Oh, yeah, man, take it."
        sp2 = [list(x) for x in glosstranslate.words(t2)]
        tw2 = [t2[a:b].casefold() for a, b in sp2]
        m2 = {"got": {"strength": [[1.0, 0.0]] * 5, "unexpressed": []}}
        self.assertEqual(G._grow_span(t2, sp2, tw2, 0, "take", {}, {0}, m2, meant={"take", "grab"}), "take it",
                         "'man' no unit means stays out; 'it', a pronoun beside the span, comes in")
        self.assertEqual(G._grow_span(t2, sp2, tw2, 0, "take", {}, {0}, m2, meant={"take", "man"}), "man, take it",
                         "a word a unit can mean, and a pronoun beside the span")
        # a pronoun a neighbour's verb ending names is the neighbour's ("...suitcase he" where the next chunk's verb is
        # "he came")
        t3 = "with a big suitcase he came"
        sp3 = [list(x) for x in glosstranslate.words(t3)]
        tw3 = [t3[a:b].casefold() for a, b in sp3]
        m3 = {"got": {"strength": [[1.0, 0.0]] * 5 + [[0.0, 1.0]], "unexpressed": []}}
        self.assertIsNone(G._grow_span(t3, sp3, tw3, 0, "with a big suitcase", {}, {0}, m3, meant=set(),
                                       neighbour_persons={"he"}))
        self.assertEqual(G._grow_span(t3, sp3, tw3, 0, "with a big suitcase", {}, {0}, m3, meant=set()),
                         "with a big suitcase he")
        # a name of the chunk grows to the translation's whole name (Hermione -> Hermione Granger), no unit meaning it
        t4 = "Hermione Granger did it."
        sp4 = [list(x) for x in glosstranslate.words(t4)]
        tw4 = [t4[a:b].casefold() for a, b in sp4]
        m4 = {"got": {"strength": [[1.0, 0.0]] * 2 + [[0.0, 1.0]] * 2, "unexpressed": []}}
        self.assertEqual(G._grow_span(t4, sp4, tw4, 0, "Hermione", {}, {0}, m4, meant=set(), names=True),
                         "Hermione Granger")
        # a small word attribute gives no chunk, between the span and a word of the chunk, is the chunk's (fa-en 69:
        # "she was waiting" + "for" (nobody's) + "someone" (the chunk's) -> "she was waiting for someone")
        t5 = "Like she was waiting for someone."
        sp5 = [list(x) for x in glosstranslate.words(t5)]
        tw5 = [t5[a:b].casefold() for a, b in sp5]
        m5 = {"got": {"strength": [[1.0, 0.0]] + [[0.0, 1.0]] * 3 + [[0.0, 0.0], [0.0, 1.0]], "unexpressed": []}}
        self.assertEqual(G._grow_span(t5, sp5, tw5, 1, "she was waiting", {}, {1}, m5, meant={"someone"}),
                         "she was waiting for someone")
        # a form of "be" or an auxiliary only where the chunk has a verb (شیر در جنگل: "in the forest", not "was in")
        t7 = "The lion was in the forest."
        sp7 = [list(x) for x in glosstranslate.words(t7)]
        tw7 = [t7[a:b].casefold() for a, b in sp7]
        m7 = {"got": {"strength": [[1.0, 0.0]] * 2 + [[0.0, 1.0]] * 4, "unexpressed": []}}
        self.assertIsNone(G._grow_span(t7, sp7, tw7, 1, "in the forest", {}, {1}, m7, meant={"forest"}, verb=False))
        self.assertEqual(G._grow_span(t7, sp7, tw7, 1, "in the forest", {}, {1}, m7, meant={"forest"}, verb=True),
                         "was in the forest")
        m5b = {"got": {"strength": [[1.0, 0.0]] + [[0.0, 1.0]] * 3 + [[0.0, 0.0], [1.0, 0.0]], "unexpressed": []}}
        self.assertIsNone(G._grow_span(t5, sp5, tw5, 1, "she was waiting", {}, {1}, m5b, meant={"someone"}),
                          "no word of the chunk after it: the small word stays nobody's")
        # the chunk's own person: a reflexive where the chunk has خود, a possessive where it has the ending, taken
        # though attribute gives it to another chunk or to none (fa-en 11: talking -> talking to myself)
        t6 = "I was tired, talking to myself."
        sp6 = [list(x) for x in glosstranslate.words(t6)]
        tw6 = [t6[a:b].casefold() for a, b in sp6]
        m6 = {"got": {"strength": [[1.0, 0.0]] * 3 + [[0.0, 1.0]] + [[0.0, 0.0]] + [[1.0, 0.0]], "unexpressed": []}}
        self.assertEqual(G._grow_span(t6, sp6, tw6, 1, "talking", {}, {1}, m6, meant=set(), own={"myself"}),
                         "talking to myself")
        self.assertIsNone(G._grow_span(t6, sp6, tw6, 1, "talking", {}, {1}, m6, meant=set()))

    def test_a_second_translation_s_span_is_completed_too(self):
        # A2 needs no translation: a span the second translator gave is completed like the first's (fa-en 104: "the
        # mysteries" from quickmt lost its "to")
        needs_dictionaries(self, "en", "tr")
        import glosstranslate
        keep = (glosstranslate.translate, glosstranslate.others, G.COMPLETE, G._complete_span)
        self.addCleanup(lambda: (setattr(glosstranslate, "translate", keep[0]), setattr(glosstranslate, "others", keep[1]),
                                 setattr(G, "COMPLETE", keep[2]), setattr(G, "_complete_span", keep[3])))
        glosstranslate.translate = lambda c, g, ss, provider=None, **k: [
            ("I bought the book." if provider == "two" else "It was done.") for _ in ss]
        glosstranslate.others = lambda c, g, besides=None: ["two"]
        seen = []
        G._complete_span = lambda gloss, text, units: seen.append(text) or text
        G.COMPLETE = True
        s = "Kitabı aldım."
        got = G.read_sentence("tr", "en", s, [[0, 6], [7, len(s)]], levels=["dictionary", "analyzer", "translator"])
        two = [c for c in got["chunks"] if c["evidence"]["en"].get("translator") == "two"]
        self.assertTrue(two, [c["evidence"]["en"] for c in got["chunks"]])
        self.assertIn(two[0]["en"], seen)

    def test_an_idiom_keeps_its_own_entry_s_form_of_the_word_the_collections_chose(self):
        # fa-en 95 «دایم چشم به‌راه»: the collections' "waited" (a word as it stood in another sentence) beat the own
        # entry's "waiting"; the same English word, so the idiom's own entry gives its form. Another word stands.
        needs_dictionaries(self, "fa")
        c = lambda t, w: {"eq": {"text": t}, "witnesses": w, "sense": {"n": 0}}
        best, own = c("waited", [("frequency", 2.0)]), c("waiting", [("unit", 1.0)])
        self.assertEqual(G._own_form({"kind": "idiom"}, best, [best, own])["eq"]["text"], "waiting")
        other = c("expecting", [("unit", 1.0)])
        self.assertEqual(G._own_form({"kind": "idiom"}, best, [best, other])["eq"]["text"], "waited")
        self.assertEqual(G._own_form({"kind": "word"}, best, [best, own])["eq"]["text"], "waited",
                         "a one-word unit is put in its form by its endings")

    def test_a_word_says_when_its_meaning_is_confirmed(self):
        # models' WRITE_MEANINGS "confirmed": a unit whose chosen meaning the translation (or the sentence model's
        # links) supports, a unit of one sense, a compound's own entry, is listed to the model with that meaning alone
        def c(t, sid, w):
            return {"eq": {"text": t, "trust": 1, "proof": [{"kind": "own"}]}, "sense": {"id": sid, "definition": "",
                    "labels": [], "origin": "own", "n": 0}, "witnesses": w, "score": 1.0}
        u = {"span": [0, 1], "lemma": "x", "kind": "word"}
        a, b = c("face", 1, [("translation", 1.0, "")]), c("hundred", 2, [("first", 0.5, "")])
        self.assertTrue(G._word(u, a, [a, b], "sense", [], None)["confirmed"])
        self.assertFalse(G._word(u, b, [b, a], "sense", [], None)["confirmed"])
        one = c("eleven", 3, [("first", 0.5, "")])
        self.assertTrue(G._word(u, one, [one], "sense", [], None)["confirmed"], "one sense")
        cv = dict(u, kind="compound-verb")
        own = c("start", 4, [("unit", 1.0, "")])
        self.assertTrue(G._word(cv, own, [own, b], "unit", [], None)["confirmed"], "a compound's own entry")

    def test_a_sentence_reads_with_the_span_switches_on(self):
        # the first fa-en pass with A1's guards failed on every chunk (a loop name took the chunk's end): read a
        # sentence with every span switch on and keep each chunk's own text
        needs_dictionaries(self, "en", "tr")
        import glosstranslate
        keep = (glosstranslate.translate, glosstranslate.others, G.EDGE_GROW, G.COMPLETE)
        self.addCleanup(lambda: (setattr(glosstranslate, "translate", keep[0]), setattr(glosstranslate, "others", keep[1]),
                                 setattr(G, "EDGE_GROW", keep[2]), setattr(G, "COMPLETE", keep[3])))
        glosstranslate.translate = lambda c, g, ss, provider=None, **k: ["I bought the book." for _ in ss]
        glosstranslate.others = lambda c, g, besides=None: []
        G.EDGE_GROW = G.COMPLETE = True
        s = "Kitabı aldım."
        got = G.read_sentence("tr", "en", s, [[0, 6], [7, len(s)]], levels=["dictionary", "analyzer", "translator"])
        self.assertEqual(len(got["chunks"]), 2)
        self.assertTrue(all(c["en"] for c in got["chunks"]))

    def test_a_span_is_completed_by_the_chunk_s_small_words(self):
        # A2: a grammar unit of the chunk the span does not say is added from the composed gloss, at the edge it
        # stands at in the source; a preposition before the word its object reads as; "self" after a possessive is
        # "own"; nothing the span says in another form (I / I'm), and a content unit never
        g = lambda ws: [{"unit": {"kind": k}, "phrase": p} for k, p in ws]
        c = G._complete_span
        self.assertEqual(c("en", "Now I know", g([("grammar", "now"), ("word", "I know"), ("grammar", "they")])),
                         "Now I know they")
        self.assertEqual(c("en", "between me", g([("grammar", "between"), ("grammar", "I"), ("grammar", "and")])),
                         "between me and")
        self.assertEqual(c("en", "the mysteries", g([("grammar", "to"), ("word", "mysteries")])),
                         "to the mysteries")
        self.assertEqual(c("en", "I was talking to myself",
                           g([("grammar", "with"), ("grammar", "self"), ("compound-verb", "was talking")])),
                         "I was talking to myself", "the object's preposition is said: never 'with ... to'")
        self.assertEqual(c("en", "her life", g([("word", "life"), ("grammar", "self"), ("grammar", "(obj.)")])),
                         "her own life")
        self.assertEqual(c("en", "I'm going", g([("grammar", "I"), ("word", "going")])), "I'm going")
        self.assertEqual(c("en", "the house", g([("word", "house"), ("word", "big")])), "the house",
                         "a content unit is never added")
        # what the first fa-en pass of A2 got wrong, read before any reader: each the same mistake no more
        self.assertEqual(c("en", "her life", g([("word", "life"), ("grammar", "himself/herself"), ("grammar", "(obj.)")])),
                         "her own life")
        self.assertEqual(c("en", "It's Monday", g([("word", "today"), ("word", "Monday"), ("grammar", "is")])),
                         "It's Monday", "a copula is said by the verb's form, never added")
        self.assertEqual(c("en", "life, it's death", g([("word", "life"), ("word", "death"), ("grammar", "he/she is")])),
                         "life, it's death")
        self.assertEqual(c("en", "Even Harry, who", g([("grammar", "even"), ("word", "Harry"), ("grammar", "that")])),
                         "Even Harry, who", "that / which / who say the same")
        self.assertEqual(c("en", "which the students", g([("grammar", "that"), ("word", "students")])),
                         "which the students")
        self.assertEqual(c("en", "were sitting around it", g([("grammar", "around"), ("grammar", "that"),
                                                             ("compound-verb", "were sitting")])),
                         "were sitting around it", "a demonstrative said as it")
        self.assertEqual(c("en", "looked at the board", g([("grammar", "to"), ("word", "board"),
                                                          ("compound-verb", "looked")])),
                         "looked at the board", "a preposition where one stands before its object already")
        self.assertEqual(c("en", "gasped in amazement", g([("grammar", "from"), ("word", "surprise"),
                                                          ("compound-verb", "gasped")])),
                         "gasped in amazement", "never before a verb")
        self.assertEqual(c("en", "that comforted me", g([("grammar", "from"), ("grammar", "I"),
                                                        ("compound-verb", "comforted")])),
                         "that comforted me", "never before a pronoun")
        self.assertEqual(c("en", "And that silence, to me", g([("grammar", "and"), ("grammar", "this"),
                                                              ("word", "silence"), ("word", "for")])),
                         "And that silence, to me", "a trailing preposition where the span has one")
        self.assertEqual(c("en", "in the back seat of the car", g([("grammar", "on"), ("word", "seat"),
                                                                  ("word", "back"), ("word", "car")])),
                         "in the back seat of the car")
        self.assertEqual(c("en", "in the master's eyes", g([("grammar", "in"), ("word", "look"), ("grammar", "that"),
                                                          ("word", "master")])),
                         "in the master's eyes", "a demonstrative is never added with no noun after it")
        self.assertEqual(c("en", "were healthy", g([("grammar", "that"), ("word", "healthy"), ("word", "be")])),
                         "that were healthy", "a relative that opens its clause is added before it")
        self.assertEqual(c("en", "wasn't much better", g([("word", "much"), ("word", "better"), ("grammar", "lakh")])),
                         "wasn't much better", "only words of the learner's small words")
        self.assertTrue(G.COMPLETE, "A2 on: accepted on fa-en (blind A/B 2026-12-23)")
        self.assertTrue(G.WRITE, "a composed chunk written where writing is earned: accepted")

    def test_a_written_gloss_spells_names_as_the_translation_and_says_no_obscenity(self):
        # B1: "every Granjer", "Haggard", "Hari" where the translation writes Hermione Granger, Hagrid, Harry: a name
        # the written gloss spells otherwise is refused (the composed gloss stands).  B2: «بدعنق، written "Fuck," from
        # the translator's own "Fuck, I'm serious" where the chunk's unit means peeves: a word the learner's
        # dictionary labels vulgar in every sense is never written, spanned or offered unless a unit means it
        needs_dictionaries(self, "en")
        tr = "Percy said angrily, \"Fuck, I'm serious. Hagrid and Hermione Granger know it.\""
        g = lambda w, us=(): G._written_guards("en", w, "", list(us), set(), None, "", tr)
        self.assertIn("a name", g("every Granjer"))
        self.assertIn("a name", g("Haggard and"))
        self.assertIsNone(g("Hermione Granger"))
        # a name the model misspelt is put as the translation writes it, the gloss kept ("Hari didn't dare to
        # comment": refusing it let a worse composed gloss stand); one like no name of the translation is refused
        self.assertEqual(G._names_as_translation("Hari didn't dare to comment", "Harry did not dare to comment."),
                         "Harry didn't dare to comment")
        self.assertEqual(G._names_as_translation("every Granjer", tr), "every Granger")
        self.assertIsNone(g("Now I know", [{"kind": "word", "meanings": ["now"]}]), "a capital that is no name")
        self.assertIn("vulgar", g("Fuck,", [{"kind": "word", "meanings": ["peeves"]}]))
        self.assertIsNone(g("peeves", [{"kind": "word", "meanings": ["peeves"]}]))
        self.assertIsNone(g("shit", [{"kind": "word", "meanings": ["shit", "crap"]}]), "a unit that means it")
        self.assertTrue(G._vulgar("en", "fuck"))
        self.assertFalse(G._vulgar("en", "bloody"), "a word with senses that are not vulgar")
        self.assertEqual(G._decent("en", ["shit", "manure"], "it smelled of manure"), ["manure"],
                         "a vulgar meaning is not offered to the model unless the translation says it")

    def test_the_meaning_the_translation_supports_leads_the_written_units(self):
        # B3: دیگر او را "other him" where the translation's words for the chunk say "any more": among a unit's
        # meanings the one attribute's words for the chunk say (or a form of it) goes first to the writing model
        units = [{"text": "دیگر", "meanings": ["other", "another", "any more"]}, {"text": "او", "meanings": ["he"]}]
        self.assertFalse(G.LEAD_BY_ATTRIBUTE)
        got = G._lead_units("en", units, {"him", "any", "more"})
        self.assertEqual([u["meanings"][0] for u in got], ["any more", "he"])
        self.assertEqual(G._lead_units("en", units, set())[0]["meanings"][0], "other", "no words: the order stands")

    def test_a_flagged_span_takes_the_second_translation_s_span_its_own_attribute_confirms(self):
        # (iv): where attribute flags the first translation's span and, run on the second translation, gives the
        # chunk exactly that translation's span, the chunk takes the second's span; otherwise nothing changes
        import glossscore
        import glosstranslate
        keep = glossscore.attribute
        self.addCleanup(setattr, glossscore, "attribute", keep)
        t1, t2 = "I was talking and nobody heard.", "I talked to myself and no one heard."
        sp1, sp2 = [list(x) for x in glosstranslate.words(t1)], [list(x) for x in glosstranslate.words(t2)]
        tw1, tw2 = [t1[a:b].casefold() for a, b in sp1], [t2[a:b].casefold() for a, b in sp2]
        rows = {t1: [[1.0, 0.0]] * 2 + [[0.0, 1.0]] * 4, t2: [[1.0, 0.0]] * 4 + [[0.0, 1.0]] * 4}
        glossscore.attribute = lambda c, g, s, ch, t, ts, **k: {"strength": rows[t], "unexpressed": []}
        two = {"t": t2, "spans": sp2, "tw": tw2}
        f = lambda en, got2: G._second_confirms("fa", "en", "x", [[0, 1], [2, 3]], 0, t1, sp1, tw1, en, two, got2,
                                                {}, {})
        self.assertFalse(G.FLAGGED_SECOND)
        self.assertTrue(f("I was talking", "I talked to myself"), "flagged, and the second's own attribute agrees")
        self.assertFalse(f("I was", "I talked to myself"), "attribute agrees with the first span: it stands")
        self.assertFalse(f("I was talking", "I talked"), "the second's attribute does not confirm its span")

    def test_glossagree_s_kinds_confirm_a_piece(self):
        # 6.M.3 with pages' glossagree: "volume" agrees with kitap's listed "book" by `same` (alone enough), or by
        # two kinds of its own (defined and synonym); `defined` alone with nothing else is not enough
        needs_dictionaries(self, "en", "tr")
        import glossagree
        import glosstranslate
        s = "Kitabı aldım."
        answer = []
        keep = (glosstranslate.translate, glosstranslate.others, glossagree.agree, G.DIVIDE, G.CONFIRM)
        glosstranslate.translate = lambda c, g, ss, provider=None, **k: [
            "the item" if x == "Kitabı" else "I bought the volume." for x in ss]
        glosstranslate.others = lambda c, g, besides=None: []
        glossagree.agree = lambda gloss, word, eqs, pos=None, **k: [
            {"kind": x, "with": eqs[0], "proof": "test"} for x in answer] if word == "volume" else []
        G.DIVIDE, G.CONFIRM = True, True
        read = lambda: G.read_sentence("tr", "en", s, [[0, 6], [7, len(s)]],
                                       levels=["dictionary", "analyzer", "translator"])["chunks"][0]
        got = {}
        try:
            for name, kinds in (("same", ["same"]), ("two", ["defined", "synonym"]), ("one", ["defined"])):
                answer[:] = kinds
                got[name] = read()
        finally:
            glosstranslate.translate, glosstranslate.others, glossagree.agree = keep[0], keep[1], keep[2]
            G.DIVIDE, G.CONFIRM = keep[3], keep[4]
        self.assertEqual((got["same"]["en"], got["same"]["evidence"]["en"]["from"]), ("the volume", "span"))
        self.assertEqual(got["same"]["evidence"]["en"]["confirmed"], {"volume": ["same"]})
        self.assertEqual(got["two"]["evidence"]["en"]["confirmed"], {"volume": ["defined", "synonym"]})
        self.assertNotEqual(got["one"]["evidence"]["en"]["from"], "span")

    def test_the_writing_model_s_division_is_one_witness_in_the_seam(self):
        # 6.M.2: glossmodel.divide's answer ({"pieces", "left", "words", "chunk_of"}) read as an aligner: with the
        # chunk translated alone it is the second kind that writes "the volume"; an empty line is no evidence, and a
        # division not earned for the language is not asked
        needs_dictionaries(self, "en", "tr")
        import glossmodel
        import glosstranslate
        s = "Kitabı aldım."
        t = "I bought the volume."
        words = [[0, 1], [2, 8], [9, 12], [13, 19]]
        asked = []

        def divide(code, gloss, sentence, translation, chunks, meanings=None):
            asked.append((chunks, meanings))
            return {"pieces": answer[0], "left": [], "words": words,
                    "chunk_of": {i: j for j, p in enumerate(answer[0]) for i in p}}
        answer = [[[2, 3], [0, 1]]]
        keep = (glosstranslate.translate, glosstranslate.others, glossmodel.divide, glossmodel.earned_jobs, G.DIVIDE,
                G.CONFIRM, dict(G.ALIGNERS), G._agree_for)
        G._agree_for = lambda gloss, words, mine: None     # the witnesses of this test only, not pages' glossagree
        keep_agree = G._agreed_claims
        G._agreed_claims = lambda *a: None
        glosstranslate.translate = lambda c, g, ss, provider=None, **k: [
            "the volume" if x == "Kitabı" else t for x in ss]
        glosstranslate.others = lambda c, g, besides=None: []
        glossmodel.divide = divide
        earned = []
        glossmodel.earned_jobs = lambda code, gloss=None, record=None: list(earned)
        G.DIVIDE, G.CONFIRM, G.ALIGNERS["copier"] = True, True, True
        read = lambda: G.read_sentence("tr", "en", s, [[0, 6], [7, len(s)]],
                                       levels=["dictionary", "analyzer", "translator"])["chunks"][0]
        try:
            unearned = read()
            n_unearned = len(asked)
            earned.append("divide")
            c = read()
            answer[0] = [[], [0, 1]]
            empty = read()
        finally:
            glosstranslate.translate, glosstranslate.others = keep[0], keep[1]
            glossmodel.divide, glossmodel.earned_jobs = keep[2], keep[3]
            G.DIVIDE, G.CONFIRM, G._agree_for = keep[4], keep[5], keep[7]
            G._agreed_claims = keep_agree
            G.ALIGNERS.clear()
            G.ALIGNERS.update(keep[6])
        self.assertEqual(n_unearned, 0, "not earned for Turkish: not asked")
        self.assertNotEqual(unearned["evidence"]["en"]["from"], "span")
        self.assertEqual((c["en"], c["evidence"]["en"]["from"]), ("the volume", "span"))
        self.assertEqual(c["evidence"]["en"]["confirmed"], {"volume": ["alone", "copier"]})
        self.assertEqual(asked[0][0], ["Kitabı", "aldım."])
        self.assertTrue(asked[0][1][0], "the chunks' dictionary meanings go with the question")
        self.assertNotEqual(empty["evidence"]["en"]["from"], "span", "an empty line confirms nothing")

    def test_the_pool_takes_a_piece_from_the_clauses_translation(self):
        # 6.M.1: the whole sentence's translation merges the chunk's verb away; translated clause by clause (units'
        # clauses, cut only at the chunks' boundaries) it says it, and the chunk takes its piece from there, naming
        # how it was made; with the pool off, it stays composed
        needs_dictionaries(self, "en", "tr")
        import glosstranslate
        import glossunits
        s = "Kapıyı açtım ve kediyi gördüm."
        said = {s: "I opened the door and saw.", "Kapıyı açtım": "I opened the door",
                "ve kediyi gördüm.": "and I saw the cat."}
        asked = []
        keep = (glosstranslate.translate, glosstranslate.others, glossunits.clauses, G.DIVIDE, G.POOL)
        glosstranslate.translate = lambda c, g, ss, provider=None, **k: [said.get(x, "") for x in ss]
        glosstranslate.others = lambda c, g, besides=None: []
        glossunits.clauses = lambda c, t, cuts=None, **k: (asked.append(cuts), [(0, 12), (13, len(t))])[1]
        G.DIVIDE = True
        read = lambda: G.read_sentence("tr", "en", s, [[0, 12], [13, len(s)]],
                                       levels=["dictionary", "analyzer", "translator"])["chunks"][1]
        try:
            G.POOL = False
            off = read()
            G.POOL = True
            on = read()
        finally:
            glosstranslate.translate, glosstranslate.others, glossunits.clauses, G.DIVIDE, G.POOL = keep
        self.assertNotEqual(off["evidence"]["en"]["from"], "span")
        self.assertEqual((on["en"], on["evidence"]["en"]["from"]), ("and I saw the cat.", "span"))
        self.assertTrue(on["evidence"]["en"]["translator"].endswith(":clauses"), on["evidence"]["en"])
        self.assertIn([0, 12, 13, len(s)], asked)

    def test_the_pool_takes_sound_s_segmented_translation_only_where_its_meaning_is_kept(self):
        # step 5: glossscore.segmented (quickmt, the slash) as a pool member, kept only where glossscore.keeps says
        # ok; with no sentence model keeps answers ok None, and nothing is kept
        needs_dictionaries(self, "en", "tr")
        import glossscore
        import glosstranslate
        import glossunits
        s = "Kapıyı açtım ve kediyi gördüm."
        said = {s: "I opened the door and saw."}
        asked = []
        kept = [None]
        keep = (glosstranslate.translate, glosstranslate.others, glossunits.clauses, glossscore.segmented,
                glossscore.keeps, G.POOL_SEGMENTED, glossscore.providers)
        glosstranslate.translate = lambda c, g, ss, provider=None, **k: [said.get(x, "") for x in ss]
        glosstranslate.others = lambda c, g, besides=None: []
        glossunits.clauses = lambda c, t, cuts=None, **k: None
        # the translators installed for the pair, as the registry gives them: the member asks the one whose own sign
        # between chunks is the slash (quickmt's descriptor), never a name of its own
        glossscore.providers = lambda code, gloss: ["quickmt"]
        glossscore.segmented = lambda code, gloss, sentence, cuts, provider=None, sign=None, cancel=None: (
            asked.append((provider, sign, cuts)), ["I opened the door", "and I saw the cat."])[1]
        glossscore.keeps = lambda code, gloss, sentence, translation, reshaped, provider=None, cancel=None: {
            "ok": kept[0], "margin": 0.1, "near": None if kept[0] is None else 0.98}
        G.POOL_SEGMENTED = True
        read = lambda: G.read_sentence("tr", "en", s, [[0, 12], [13, len(s)]],
                                       levels=["dictionary", "analyzer", "translator"])["chunks"][1]
        try:
            none = read()
            kept[0] = True
            on = read()
        finally:
            (glosstranslate.translate, glosstranslate.others, glossunits.clauses, glossscore.segmented,
             glossscore.keeps, G.POOL_SEGMENTED, glossscore.providers) = keep
        self.assertNotEqual(none["evidence"]["en"].get("translator"), "quickmt:segmented")
        self.assertEqual((on["en"], on["evidence"]["en"]["translator"]), ("and I saw the cat.", "quickmt:segmented"))
        self.assertEqual(asked[0][:2], ("quickmt", "slash"))
        self.assertEqual(asked[0][2], [[0, 12], [13, len(s)]])

    def test_a_second_translator_is_a_spans_witness(self):
        # the first translation merges the chunk's word away (no "him"); another translator's has it: the chunk takes
        # its span from that one, and says which; a span the two say alike is marked agreed
        needs_dictionaries(self, "en", "tr")
        import glosstranslate
        said = {None: "While opening the door, I saw.", "quickmt": "While opening the door, I saw him."}
        keep = glosstranslate.translate, glosstranslate.others
        glosstranslate.translate = lambda c, g, ss, provider=None, **k: [said.get(provider, said[None]) for _ in ss]
        glosstranslate.others = lambda c, g, besides=None: ["quickmt"]
        read = lambda: G.read_sentence("tr", "en", "Kapıyı açarken onu gördüm.", [[0, 14], [15, 26]],
                                       levels=["dictionary", "analyzer", "translator"])["chunks"][1]
        try:
            c = read()
            said.update({None: "While opening the door, I saw him.", "quickmt": "As I opened the door, I saw him."})
            alike = read()
        finally:
            glosstranslate.translate, glosstranslate.others = keep
        self.assertEqual((c["en"], c["evidence"]["en"]["from"]), ("I saw him.", "span"))
        self.assertEqual(c["evidence"]["en"].get("translator"), "quickmt")
        self.assertEqual(alike["en"], "I saw him.")
        self.assertTrue(alike["evidence"]["en"].get("agreed"), alike["evidence"]["en"])
        self.assertIsNone(alike["evidence"]["en"].get("translator"))

    def test_the_translations_names_go_to_units(self):
        # units hears a Latin name of the translation in the sentence (Tom: تام): without it تام mid-sentence is
        # تا + م, "until my"
        needs_dictionaries(self, "en", "fa", "tr")
        for s, t in (("دیروز تام آمد.", "Yesterday Tom came."), ("کتاب تام را خواندم.", "I read Tom's book.")):
            r = G.read_sentence("fa", "en", s, [[0, len(s)]], context={"translation": t},
                                levels=["dictionary", "analyzer"])
            self.assertNotIn("\\dw{تا}", r["chunks"][0]["voc"], (s, r["chunks"][0]["voc"]))
            unit = [w["unit"] for w in r["words"] if w["unit"]["words"] == ["تام"]][0]
            self.assertEqual((unit["kind"], unit["lemma"]), ("name", "تام"), (s, unit))
        # a sentence's first word is capitalised, no name for it ("Poor guy…", "All right!"); Tom stays one; a
        # source in Latin letters hears only the names it writes itself (Hasan'ın)
        self.assertEqual(G._latin_names("en", "Poor guy didn't know anything. All right!"), set())
        self.assertEqual(G._latin_names("en", "Tom came yesterday."), {"Tom"})
        self.assertEqual(G._latin_names("en", "Poor guy didn't know anything.", "tr",
                                        "Zavallının bir şeyden haberi yoktu."), set())
        self.assertEqual(G._latin_names("en", "I'll go to Hasan.", "tr", "Ben Hasan'ın yanına gideceğim."),
                         {"Hasan"})

    def test_a_grammar_word_says_its_name_never_a_sense(self):
        # units names the grammar words of Chinese and Japanese by what they do (的 of, 's; 了 done; は (topic));
        # the writer says that name, never a dictionary's sense (的 "bright", 了 "to end", は "what about")
        needs_dictionaries(self, "en", "it", "ja", "zh")
        def en(c, s, g="en"):
            return G.read_sentence(c, g, s, [[0, len(s)]], levels=["dictionary"])["chunks"][0]["en"]
        for c, s, bad in (("zh", "我的书在桌子上。", "bright"), ("zh", "他吃了饭。", "end"), ("zh", "书被他拿走了。", "bedding"),
                          ("ja", "私は本を読みます。", "what about"), ("ja", "猫が好きです。", "but")):
            self.assertNotIn(bad, en(c, s), (s, en(c, s)))
        self.assertIn("of", en("zh", "我的书在桌子上。"))
        self.assertIn("(topic)", en("ja", "私は本を読みます。"))
        self.assertIn("di", en("zh", "我的书在桌子上。", "it"))

    def test_the_noun_making_endings(self):
        needs_dictionaries(self, "en", "fa", "it")
        the_noun_making_endings(self, ["dictionary", "analyzer"])

    def test_a_converb_says_its_subordinator(self):
        needs_dictionaries(self, "en", "tr")
        self.assertEqual(self.en("tr", "Kapıyı sormadan açtı.")["en"], "opened the door without asking.")
        self.assertIn("while sleeping", self.en("tr", "Kediyi uyurken gördüm.")["en"])
        got = G.read_sentence("tr", "en", "Annem uyurken ben geldim.", [[0, 13], [14, 25]],
                              levels=["dictionary", "analyzer"])["chunks"][0]["en"]
        self.assertTrue(got.startswith("while my mother"), got)
        # which of the two words is the dictionary's day or the model's, and not this test's
        self.assertIn(self.chunks("tr", "Kapıyı açarken onu gördüm.", [[0, 14], [15, 26]],
                                  "While opening the door, I saw him.")[0][0].casefold(), ("while opening the door", "when opening the door"))

    def test_a_writing_that_drops_the_subordinator_is_refused(self):
        # the writer's check, with NOTHING installed (no dictionary, no model): a writing whose words do not say the
        # subordinator the composed gloss opens with (SUB_WORDS, the span rule's own test, glossing._says_sub) is
        # refused; one that says it, or a composed gloss that opens with none, is not refused for it
        t = "While opening the door, I saw him."
        self.assertEqual(G._written_keeps("en", "opening the door", "while opening the door", [], t),
                         "the subordinator the composed gloss opens with not said")
        self.assertIsNone(G._written_keeps("en", "While opening the door", "while opening the door", [], t))
        self.assertIsNone(G._written_keeps("en", "opening the door", "opening the door", [], t))
        self.assertEqual(G._written_keeps("it", "aprendo la porta", "mentre apriva la porta", [],
                                          "Mentre apriva la porta, lo vide."),
                         "the subordinator the composed gloss opens with not said")

    def test_a_writing_never_drops_the_subordinator_the_composed_gloss_says(self):
        # the Python release run of 69dc18a3, full set-up with a writer that earned write for tr-en: Kapıyı açarken,
        # composed "while opening the door", was written "opening the door" and kept, the converb's subordinator
        # lost.  A writing is refused by the span rule's own test (a subordinator the composed gloss opens with, said
        # by the words): the composed gloss stands.  SET-UP: the dictionaries en and tr and the analyzer (without it
        # the converb is not read and the chunk is a span: no writer is asked); a fixture writer (glossmodel.compose
        # answers a set text, "writing" among the levels in use), whatever model is installed.  The refusal itself,
        # with nothing installed: test_a_writing_that_drops_the_subordinator_is_refused
        needs_dictionaries(self, "en", "tr")
        import glossmodel
        real = G._levels

        def levels(*a):
            got, use = real(*a)
            return got, set(use) | {"writing"}

        def chunk(written):
            with mock.patch.object(G, "_levels", levels), mock.patch.object(G, "WRITE", True), \
                    mock.patch.object(glossmodel, "compose", lambda *a: written):
                return G.read_sentence("tr", "en", "Kapıyı açarken onu gördüm.", [[0, 14], [15, 26]],
                                       levels=["dictionary", "analyzer", "writing"],
                                       context={"translation": "While opening the door, I saw him."})["chunks"][0]
        got = chunk("opening the door")
        self.assertEqual((got["en"], got["evidence"]["en"]["from"]), ("while opening the door", "composed"))

    def test_a_turkish_pronoun_in_its_case_after_its_verb(self):
        needs_dictionaries(self, "en", "tr")
        self.assertEqual(self.en("tr", "O geldi.")["en"], "he/she came.")
        self.assertEqual(self.en("tr", "Onu gördüm.")["en"], "I saw him/her.")
        self.assertEqual(self.en("tr", "Ona verdim.")["en"], "I gave to him/her.")
        self.assertEqual(self.en("tr", "Ali onu gördü.")["en"], "Ali saw him/her.")

    def test_a_part_never_loses_a_word_to_a_borrowing(self):
        # the borrowed words say a split word once (کرم‌خورده: worm-eaten, never "he has eaten … worm-eaten"); a
        # borrowed article stands alone (never "this these"); a borrowing of small words only never stands for a
        # word with a meaning (kuzu gibi "obediently", never "like")
        needs_dictionaries(self, "fa", "tr")
        self.assertEqual(self.chunks("fa", "سه سیب کرم‌خورده", None, "three worm-eaten apples")[0][0],
                         "three worm-eaten apples")
        self.assertNotIn("this these", self.chunks("fa", "روی این صندلی‌های قرمز", None, "on these red chairs")[0][0])
        got = self.chunks("tr", "Çocuk kuzu gibi oturdu.", [[0, 15], [16, 23]], "The child sat like a lamb.")[0][0]
        self.assertIn("obediently", got)

    def test_the_verb_first_where_the_chunk_has_no_subject(self):
        # the object before the rest (filling grass into the feeders); a converb is no second verb
        needs_dictionaries(self, "en", "tr")
        got = G.read_sentence("tr", "en", "Kutulara kitap koymak zor.", [[0, 20], [21, 25]],
                              levels=["dictionary", "analyzer"])["chunks"][0]["en"]
        self.assertTrue(got.startswith("to put book"), got)
        self.assertEqual(self.chunks("tr", "Ayşe'yi gülerken gördük.", None, "We saw Ayşe laughing.")[0][0][:6].casefold(), "we saw")

    def test_he_or_she_as_the_translation_says(self):
        # neither Persian nor Turkish says which: the translation's one, where it says one only
        self.assertEqual(G._third_person("he/she saw him/her.", "She saw him at last.", False), "he/she saw him/her.")
        self.assertEqual(G._third_person("he/she came.", "She came home.", False), "she came.")
        self.assertEqual(G._third_person("his book (obj.)", "She read her book.", True), "her book (obj.)")
        self.assertEqual(G._third_person("his book (obj.)", "She read his book.", True), "his book (obj.)")


    def test_a_unit_split_over_two_chunks_leaves_neither_empty(self):
        needs_dictionaries(self, "en", "fa")
        a_unit_split_over_two_chunks(self, ["dictionary", "analyzer"])


class DoubtStored(unittest.TestCase):
    """THE STORED FORM OF THE DOUBT RECORD (TODOs/a0.8.7-lanes/SEAM-joint-division.md): what a book's glossing.json
    keeps of the memory doubt, by the accepted contract (dv 1)."""

    SHARE = {"share": {"provider": "nllb", "text": "the door", "stretches": [[0, 8]], "strength": 0.81234,
                       "agreed": True, "unexpressed": False,
                       "doubt": {"margin": 0.4, "sources": {"falls": 1.0, "links": 0.5}, "translators": "agree",
                                 "per": {"nllb": {}, "quickmt": {}}}},
             "by": "nllb", "certainty": {3: "exact", 5: "parse"},
             "judgement": {"outcome": "stand", "by": "nllb", "share": "the door", "strength": 0.8, "silent": False,
                           "unnamed": [{"lemma": "در", "upos": "NOUN", "certainty": "exact",
                                        "meanings": [{"text": "door", "source": "bilingual"}]}],
                           "repairs": [], "why": ["names every unit"], "blamed": []},
             "spoke": "share", "joint": "whole"}

    def test_a_share_keeps_only_the_contracts_keys(self):
        d = G.doubt_stored(self.SHARE, [3, 5])
        self.assertEqual(d["dv"], 1)
        self.assertEqual((d["spoke"], d["joint"]), ("share", "whole"))
        self.assertNotIn("fell", d)
        self.assertEqual(d["share"], {"by": "nllb", "strength": 0.8123, "margin": 0.4, "stretches": 1,
                                      "unexpressed": False, "translators": "agree",
                                      "sources": {"falls": 1.0, "links": 0.5}})
        self.assertEqual(d["judge"], {"outcome": "stand", "silent": False, "repairs": [], "why": ["names every unit"],
                                      "unnamed": [{"lemma": "در", "upos": "NOUN", "certainty": "exact"}]})
        self.assertEqual(d["certainty"], {"0": "exact", "1": "parse"})     # the record's own words, not the sentence's
        self.assertNotIn("own", d)
        flat = json.dumps(d, ensure_ascii=False)
        for gone in ("the door", "meanings", "per", "blamed", "text"):
            self.assertNotIn('"%s"' % gone, flat)

    def test_the_shares_orphan_and_doubled_words_are_kept(self):
        # lane A eb0db457: a chunk with an orphan is wrong or missing a word in 50 % of the reads (21 % without)
        mem = json.loads(json.dumps(self.SHARE, ensure_ascii=False))
        mem["share"]["doubt"].update(orphan=["door"], doubled=[], hidden=["has not spoken"])
        d = G.doubt_stored(mem, [3, 5])
        self.assertEqual((d["share"]["orphan"], d["share"]["doubled"], d["share"]["hidden"]),
                         (["door"], [], ["has not spoken"]))
        self.assertNotIn("orphan", G.doubt_stored(self.SHARE, [3, 5])["share"])   # absent: not known when written

    def test_the_words_said_by_a_written_sense_alone_are_kept_by_their_place(self):
        # dict 49380a57: written_sense, the words whose chosen equivalent's only proof is a written sense, keyed like
        # certainty by the place in the words kept; absent: not known when written, [] none
        mem = json.loads(json.dumps(self.SHARE, ensure_ascii=False))
        mem["written_sense"] = [5, 9]
        self.assertEqual(G.doubt_stored(mem, [3, 5])["written_sense"], [1])
        mem["written_sense"] = []
        self.assertEqual(G.doubt_stored(mem, [3, 5])["written_sense"], [])
        self.assertNotIn("written_sense", G.doubt_stored(self.SHARE, [3, 5]))
        words = [{"unit": {}, "evidence": {"proofs": p}} for p in (["written"], ["dictionary", "written"], [])]
        import written
        with mock.patch.multiple(written, WRITTEN_ENTRIES=True, BESIDE_SOURCES=True):
            self.assertEqual(G._written_sense("fa", "en", words, [0, 1, 2]), [0])
        with mock.patch.object(written, "WRITTEN_ENTRIES", False):
            self.assertIsNone(G._written_sense("fa", "en", words, [0, 1, 2]))

    def test_a_chunk_that_fell_back_and_one_the_division_did_not_make(self):
        d = G.doubt_stored({"joint": "fell back: no division"}, [])
        self.assertEqual(d, {"dv": 1, "joint": "fell back", "fell": "no division"})
        d = G.doubt_stored(dict(self.SHARE, spoke="composed", judgement=None), [3])
        self.assertEqual(d["spoke"], "composed")
        self.assertNotIn("judge", d)
        self.assertEqual(d["certainty"], {"0": "exact"})
        self.assertIsNone(G.doubt_stored(None, [1]))       # JOINT off: no doubt at all, never "sure"
        own = dict(self.SHARE, spoke="own", judgement=None,
                   own={"way": "aligned", "by": "quickmt", "strength": 0.6, "agree": 2, "why": [], "candidates": [1]})
        self.assertEqual(G.doubt_stored(own, [])["own"], {"way": "aligned", "by": "quickmt", "strength": 0.6})

    def test_the_evidence_stored_carries_the_doubt_and_the_links(self):
        rows = [{"lemma": "توضیح دادن", "kind": "verb", "certainty": "exact", "chunks": [0, 1],
                 "head": {"chunk": 1, "span": [9, 13], "word": 5}, "others": [{"chunk": 0}], "source": "units"},
                {"lemma": "x", "kind": "bound", "chunks": [2, 3], "head": {"chunk": 3}, "others": [{"chunk": 2}]}]
        self.assertEqual(G._links_of(rows, 1), [{"lemma": "توضیح دادن", "kind": "verb", "with": [0], "head": 1}])
        self.assertEqual(G._links_of(rows, 4), [])
        mem = dict(self.SHARE, links=G._links_of(rows, 1))
        ev = {"v": 1, "words": [3, 5], "en": {"from": "span", "agree": 2, "doubt": mem}}
        st = G.evidence_stored(ev)
        self.assertEqual(st["en"]["doubt"]["links"], [{"lemma": "توضیح دادن", "kind": "verb", "with": [0], "head": 1}])
        self.assertEqual(st["en"]["doubt"]["share"]["by"], "nllb")
        self.assertEqual(st["en"]["doubt"]["certainty"], {"0": "exact", "1": "parse"})
        self.assertIs(ev["en"]["doubt"], mem)                         # the memory form is left as it was
        self.assertEqual((st["v"], st["words"], st["en"]["from"]), (1, [3, 5], "span"))
        self.assertEqual(G.evidence_stored({"en": {"from": "composed"}}), {"en": {"from": "composed"}})
        json.dumps(st)                                                # stored as JSON: no int keys, no sets

    def test_a_reviewed_chunk_is_skipped_by_a_second_pass(self):
        rec = {"fa": "x", "evidence": {"en": {"from": "span", "doubt": {"dv": 1, "spoke": "share"}}}}
        self.assertTrue(G.review_pending(rec))
        kept = G.reviewed(rec, "a reader", "kept")
        self.assertEqual(kept["evidence"]["en"]["reviewed"], {"by": "a reader", "outcome": "kept", "dv": 1})
        self.assertIn("doubt", kept["evidence"]["en"])               # kept: the doubt stays beside the mark
        self.assertFalse(G.review_pending(kept))
        self.assertTrue(G.review_pending(kept, again=True))
        changed = G.reviewed(rec, "a reader", "changed")
        self.assertNotIn("doubt", changed["evidence"]["en"])          # changed: a write, its doubt dropped
        self.assertFalse(G.review_pending(changed))
        self.assertIn("doubt", rec["evidence"]["en"])                # the record given is not touched
        self.assertFalse(G.review_pending({"fa": "x", "evidence": {"en": {"from": "composed"}}}))   # nothing to read


class WritersForms(unittest.TestCase):
    """Every form name the units give is read by the writer (glossphrase), and said in English and Italian."""
    def names(self):
        import glossendings as E
        import glossphrase as P
        out = []
        persons = {"en": ["I", "you", "he, she", "we", "you (pl.)", "they"],
                   "it": ["io", "tu", "lui, lei", "noi", "voi", "loro"]}
        for g, table in E.NAMES.items():
            forms = [v for k, v in table.items() if k not in P.NOT_A_FORM]
            out += forms
            for p in persons.get(g, ()):
                out += ["%s, %s" % (p, v) for v in forms] + ["%s, %s; %s" % (p, v, table.get("colloquial", "coll."))
                                                            for v in forms]
        whos = [k for _a, _b, k in E.IT_NOTE_PERSON]
        whats = sorted({k for _t, k in E.IT_NOTE_TENSE} | set(E.IT_FORM.values()))
        out += whats + ["pres. part.", "gerund"]
        out += ["%s %s" % (who, what) for who in whos for what in whats]
        out += ["%s/%s %s" % (a, b, what) for a in whos[:3] for b in whos[:3] if a < b for what in whats]
        out += ["%s past" % v for v in set(E.CA_PERIPHRASTIC.values())]
        out += ["passive", "fut.", "3sg pres. passive", "3sg fut.", "2sg imper.", "1pl imper.", "2pl imper."]
        return out

    def test_every_form_name_units_give_is_read_by_the_writer(self):
        import glossendings as E
        import glossphrase as P
        for g, table in E.NAMES.items():
            for k, v in table.items():
                if k in P.NOT_A_FORM:
                    continue
                self.assertTrue(P._read(k) is not None or not P.unread(v), "%s: %r (%r) is unknown to the writer: "
                                "read it in glossphrase or say it is no form (NOT_A_FORM)" % (g, k, v))
        missing = sorted({(n, tuple(P.unread(n))) for n in self.names() if P.unread(n)})
        self.assertEqual(missing, [])

    def test_a_form_name_of_two_tenses_is_written_by_its_first(self):
        # units name a shape of two tenses "he, she, present or past continuous" (نمی‌خورد with no one-shape verb
        # beside it): the writer composes the first, never a mix of both (you (pl.) with she, past continuous)
        import glossphrase as P
        self.assertEqual(P._pieces("he, she, present or past continuous"), ["he", "she", "present"])
        self.assertEqual(P._pieces("you (pl.), present or he, she, past continuous"), ["you (pl.)", "present"])
        self.assertEqual(P._pieces("lui, lei, presente o imperfetto"), ["lui", "lei", "presente"])
        self.assertEqual(P._pieces("his or object"), ["his or object"], "an or that joins no second form stays")
        self.assertEqual(P.unread("he, she, present or past continuous"), [])

    def test_the_keys_that_are_no_form_are_said(self):
        # units' keys that name no verb form but a word's job: each is said by the composition, in every learner's
        # language the endings name (ness: smallness, l'essere piccolo; with: "with him"; grammar: its own name)
        needs_dictionaries(self, "en", "it", "tr", "zh")
        import glossendings as E
        for g in ("en", "it"):
            for k in ("ness", "with"):
                self.assertTrue(E.NAMES[g].get(k), (g, k))

        def word(eq, key, name, lemma="x", kind="word"):
            return {"equivalent": eq, "endings": [{"key": key, "name": name}], "lemma": lemma, "upos": "ADJ",
                    "unit": {"kind": kind, "words": ["y"]}, "feats": None}
        self.assertEqual(G._phrase("en", word("small", "ness", "-ness")), "smallness")
        self.assertEqual(G._phrase("it", word("piccola", "ness", "-ità")), "l'essere piccolo")
        self.assertEqual(G._grammar_name("zh", "en", {"kind": "grammar", "words": ["的"]},
                                         [{"key": "grammar", "name": "of, 's"}]), "of")
        self.assertEqual(G._grammar_name("zh", "it", {"kind": "grammar", "words": ["的"]},
                                         [{"key": "grammar", "name": "of, 's"}]), "di")
        got = G.read_sentence("tr", "en", "Onunla geldim.", [[0, 14]], levels=["dictionary"])["chunks"][0]["en"]
        self.assertIn("with him/her", got)

    def test_a_pronoun_after_its_preposition_is_the_object(self):
        # the composed English line: a pronoun a preposition governs takes its object form, whether the preposition
        # is a word of its own or the pronoun's own ending (benimle: with me, never «with I») (the coordinator's rule,
        # 12-25; onlarla «with ten», onlar read as on + -lar, is left: its plural needs the form row's note)
        needs_dictionaries(self, "en", "tr")
        for s, said in (("Benimle geldi.", "with me"), ("Bizimle geldi.", "with us"), ("Onunla geldim.", "with him/her"),
                        ("Ben onunla geldim.", "with him/her")):
            got = G.read_sentence("tr", "en", s, [[0, len(s)]], levels=["dictionary"])["chunks"][0]["en"]
            self.assertIn(said, got, s)

    def test_a_comitative_pronoun_opening_the_sentence_is_no_name(self):
        # Onunla, Seninle, Bununla opening a sentence: the units' pronoun table names the word whole (o + with), so a
        # look-up that reaches it by taking off the comitative is no reason to read it as a name (core's red, 12-25:
        # «Onunla I came.» once tr's reduction rules peeled -nunla)
        needs_dictionaries(self, "en", "tr")
        for s, said in (("Onunla geldim.", "with him/her"), ("Seninle geldim.", "with you"),
                        ("Bununla geldim.", "with this"), ("Sizinle geldim.", "with you")):
            got = G.read_sentence("tr", "en", s, [[0, len(s)]], levels=["dictionary"])["chunks"][0]["en"]
            self.assertIn(said, got, s)
            self.assertNotIn(s.split()[0], got, s)

    def test_the_writers_forms_in_english(self):
        needs_dictionaries(self, "en")
        import glossphrase as P

        def say(name, base, gloss="en"):
            return P.verb(gloss, base, P.features([{"key": "form", "name": name}]), True, G._form)
        self.assertEqual(say("he, she, pluperfect", "go"), "he/she had gone")
        self.assertEqual(say("we, past progressive", "write"), "we were writing")
        self.assertEqual(say("should", "go"), "should go")
        self.assertEqual(say("could", "swim"), "could swim")
        self.assertEqual(say("would have", "arrive"), "would have arrived")
        self.assertEqual(say("having …", "take"), "having taken")
        self.assertEqual(say("let's, imperative", "go"), "let's go")
        self.assertEqual(say("make …, if", "go"), "if make go")
        self.assertEqual(say("-te (and, …ing)", "run"), "running")
        self.assertEqual(say("I, want to", "eat"), "I want to eat")
        self.assertEqual(say("3sg pres. passive", "build"), "he/she is built")
        self.assertEqual(say("lui, lei, trapassato", "go"), "he/she had gone")      # the Italian names, read back


class Phrase(unittest.TestCase):
    """A unit's part of `en` from its equivalent and its endings (section G), as the Turkish endings give them."""
    def w(self, eq, endings, upos="NOUN", **kw):
        d = {"equivalent": eq, "unit": {"kind": "suffix-chain"}, "endings": [{"key": k, "name": n} for k, n in endings],
             "sense": None, "upos": upos, "has_subject": False, "parsed": False}
        d.update(kw)
        return d

    def test_the_endings_nearest_the_stem_are_said_nearest_the_word(self):
        self.assertEqual(G._phrase("en", self.w("edge", [("his", "his, her"), ("to", "to")])), "to his edge")

    def test_a_past_named_inside_the_form(self):
        # Italian's endings name the passato remoto inside the form ("3sg p.r."): trovò is found, not find
        w = self.w("to find", [("form", "3sg p.r.")], "VERB")
        with mock.patch.object(G, "_form", lambda gloss, lemma, pos, want, default="": "found" if "past" in want else (
                lemma if default == "" else default)):
            self.assertEqual(G._phrase("en", w), "found")

    def test_no_english_in_another_learners_language(self):
        # Persian into Italian: the subject is said in Italian and a modal keeps the dictionary's word (never "to must",
        # "they avere")
        import glossphrase
        out = glossphrase.verb("it", "bombardare", {"person": "they"}, True)
        self.assertNotIn("they", out.split())
        self.assertEqual(out.split()[0], "loro")
        self.assertEqual(glossphrase.aux_equivalent("fa", "it", "بایستن"), "dovere")     # Italian's own word
        self.assertEqual(glossphrase.aux_equivalent("fa", "en", "بایستن"), "to must")

    def _tw(self, translation):
        import glosstranslate
        ts = glosstranslate.words(translation)
        return ts, [translation[a:b].casefold() for a, b in ts]

    def test_a_word_the_translation_says_takes_its_words(self):
        # (b) نامه "letter", the translation "Harry was opening the letters": the word takes "the letters", its
        # number and article; a verb takes its auxiliaries
        t = "Harry was opening the letters."
        ts, tw = self._tw(t)
        noun = {"equivalent": "letter", "unit": {"kind": "word"}, "evidence": {"chose": "sense"}, "endings": [],
                "upos": "NOUN", "feats": None}
        verb = {"equivalent": "to open", "unit": {"kind": "compound-verb"}, "evidence": {"chose": "sense"},
                "endings": [], "upos": "VERB", "feats": {"tense": "past"}}
        words = [verb, noun]
        claimed = {2: {0}, 4: {1}}
        self.assertEqual(G._borrow("en", words, 1, t, ts, tw, claimed, "letter")[0], "the letters")
        self.assertEqual(G._borrow("en", words, 0, t, ts, tw, claimed, "was opening")[0], "was opening")
        # what the endings said stays: "his letter" never becomes "the letters"
        self.assertIsNone(G._borrow("en", words, 1, t, ts, tw, claimed, "his letter"))

    def test_a_borrowed_word_takes_no_genitive_its_endings_do_not_say(self):
        # Doktor geldi., "The doctor's here.": doktor never becomes "The doctor's"
        t = "The doctor's here."
        ts, tw = self._tw(t)
        noun = {"equivalent": "doctor", "unit": {"kind": "word"}, "evidence": {"chose": "sense"}, "endings": [],
                "upos": "NOUN", "feats": None}
        self.assertIsNone(G._borrow("en", [noun], 0, t, ts, tw, {1: {0}}, "doctor"))

    def test_two_borrowed_words_said_together_are_one_part(self):
        # (a) the translation says them together, nothing of another chunk between
        t = "He went to the kitchen."
        ts, tw = self._tw(t)
        self.assertTrue(G._joinable("en", (1, 1), (4, 4), t, ts, tw, {1: {0}, 4: {1}}, {0, 1}))
        self.assertFalse(G._joinable("en", (1, 1), (4, 4), t, ts, tw, {1: {0}, 3: {5}, 4: {1}}, {0, 1}))

    def test_a_word_a_part_says_is_not_said_again(self):
        # "went to Istanbul again" borrowed, the name beside it not said a second time
        import glosstranslate
        t = "Mother went to Istanbul again."
        words = [{"equivalent": "", "unit": {"kind": "name", "words": ["İstanbul'a"]}, "evidence": {"chose": "name",
                  "weak": False}, "endings": [], "upos": "PROPN", "feats": None, "lemma": "İstanbul", "said": "",
                  "span": [0, 10], "marker": None, "sense": None, "alts": []},
                 {"equivalent": "to go", "unit": {"kind": "word", "words": ["gitti"]}, "evidence": {"chose": "sense",
                  "weak": False}, "endings": [], "upos": "VERB", "feats": {"tense": "past"}, "lemma": "gitmek",
                  "said": "", "span": [11, 16], "marker": None, "sense": None, "alts": []}]
        with mock.patch.object(G, "_borrow", lambda gloss, ws, i, *a: ("went to Istanbul again", (1, 4)) if i == 1
                               else None):
            ts = glosstranslate.words(t)
            parts, changed = G._compose_parts("tr", "en", [0, 1], words, [0, 1], {0: "Istanbul", 1: "went"}, t, ts,
                                              [t[a:b].casefold() for a, b in ts], {})
        self.assertEqual(parts, ["went to Istanbul again"])
        self.assertTrue(changed)

    def test_a_verb_final_chunk_keeps_its_order_when_some_words_are_composed(self):
        # Annemin bir hafta önce: "my mother" and "a week" borrowed, "before" composed -> never "a week my mother
        # before"; the composed order stands
        import glosstranslate
        t = "I knew a week ago that my mother had died."
        w = lambda eq, up: {"equivalent": eq, "unit": {"kind": "word", "words": []}, "evidence": {"chose": "sense",
                            "weak": False}, "endings": [], "upos": up, "feats": None, "lemma": eq, "said": "",
                            "span": [0, 1], "marker": None, "sense": None, "alts": []}
        words = [w("mother", "NOUN"), w("week", "NOUN"), w("before", "ADV")]
        got = {0: ("my mother", (7, 8)), 1: ("a week", (2, 3))}
        with mock.patch.object(G, "_borrow", lambda gloss, ws, i, *a: got.get(i)), \
                mock.patch.object(G, "_joinable", lambda *a: False):
            ts = glosstranslate.words(t)
            parts, _changed = G._compose_parts("tr", "en", [0, 1, 2], words, [0, 1, 2],
                                               {0: "of my mother", 1: "one week", 2: "before"}, t, ts,
                                               [t[a:b].casefold() for a, b in ts], {})
        self.assertEqual(parts, ["my mother", "a week", "before"])

    def test_a_span_never_loses_the_chunks_verb(self):
        # Doktor geldi., "The doctor's here.": the verb's unit is not in the span -> no span
        import glosstranslate
        t = "The doctor's here."
        ts = glosstranslate.words(t)
        tw = [t[a:b].casefold() for a, b in ts]
        words = [{"equivalent": "doctor", "unit": {"kind": "word"}, "evidence": {"chose": "sense"}, "alts": [],
                  "marker": None, "absorbed": None, "upos": "NOUN", "endings": [], "feats": None},
                 {"equivalent": "to come", "unit": {"kind": "word"}, "evidence": {"chose": "sense"}, "alts": [],
                  "marker": None, "absorbed": None, "upos": "VERB", "endings": [], "feats": {"tense": "past"}}]
        with mock.patch.object(G, "_second_agrees", lambda *a: True):
            got = G._span_en("en", words, [0, 1], None, 0, t, ts, tw, composed="doctor came.")
        self.assertIsNone(got)

    def test_two_chunks_never_say_the_same_words_of_the_translation(self):
        # وضعت ليلى يدها / على يد سامي, "Layla put her hand on Sami's.": both chunks hold "hand"; the first chunk's
        # span says it, so the second's may not say "her hand" again
        import glosstranslate
        t = "Layla put her hand on Sami's."
        ts = glosstranslate.words(t)
        tw = [re.sub(r"['’]s$", "", t[a:b].casefold()) for a, b in ts]

        def w(eq, upos, feats=None):
            return {"equivalent": eq, "unit": {"kind": "word"}, "evidence": {"chose": "sense"}, "alts": [],
                    "marker": None, "absorbed": None, "upos": upos, "endings": [], "feats": feats}
        words = [w("to put", "VERB", {"tense": "past"}), w("Layla", "PROPN"), w("hand", "NOUN"),
                 {**w("on", "ADP"), "unit": {"kind": "grammar"}, "marker": "on"}, w("hand", "NOUN"), w("Sami", "PROPN")]
        taken = set()
        with mock.patch.object(G, "_second_agrees", lambda *a: True):
            first = G._span_en("en", words, [0, 1, 2], None, 0, t, ts, tw, composed="Layla put hand", taken=taken)
            second = G._span_en("en", words, [3, 4, 5], None, 1, t, ts, tw, composed="on hand Sami", taken=taken)
        self.assertEqual(first, "Layla put her hand")
        self.assertIsNone(second)

    def test_two_witnesses_give_a_word_the_lexicon_lacks(self):
        # عصبانیت "anger" in the lexicon, the translation "angrily", linked by the sentence model, and the chunk alone
        # says "angrily" too: the unit claims it, marked learned; a name the links point to (Dean) is never learned
        t = "He shouted angrily at Dean."
        ts, tw = self._tw(t)
        tcase = [t[a:b] for a, b in ts]
        unit = lambda links: {"equivalent": "anger", "unit": {"kind": "word", "_links": links},
                              "evidence": {"chose": "sense"}, "marker": None, "absorbed": None}
        words = [unit({2}), unit({4})]
        claimed = {}
        G._learn_claims("en", words, [0, 1], claimed, tw, tcase, G._stop("en"), lambda: "Angrily, at Dean")
        self.assertEqual(claimed, {2: {0}})
        self.assertEqual(words[0]["learned"], ["angrily"])
        claimed = {}
        G._learn_claims("en", [unit({2})], [0], claimed, tw, tcase, G._stop("en"), lambda: "he shouted")
        self.assertEqual(claimed, {})       # the chunk alone does not say it: one witness is not enough
        t2 = "I couldn't."
        ts2, tw2 = self._tw(t2)
        claimed = {}
        G._learn_claims("en", [unit({1})], [0], claimed, tw2, [t2[a:b] for a, b in ts2], G._stop("en"),
                        lambda: "I couldn't")
        self.assertEqual(claimed, {})       # an auxiliary or a negation is never learned

    def test_a_learned_word_never_reaches_the_lexicon(self):
        # the owner, on the learned equivalent: "Keep it out". The word the translation and the chunk alone both give is
        # that chunk's en only: no lexicon row, no sense of the word, nothing a later chunk could take from memory
        needs_dictionaries(self, "en", "fa")
        import glosslexicon
        real = G._learn_claims

        def learn(gloss, words, mine, claimed, tw, tcase, stop, second):
            real(gloss, words, mine, claimed, tw, tcase, stop, second)
            for i in mine:
                if words[i]["lemma"] == "شیر" and "couch" in tw:
                    k = tw.index("couch")
                    claimed.setdefault(k, set()).add(i)
                    words[i].setdefault("learned", []).append(tcase[k])
        with mock.patch.object(G, "_learn_claims", learn):
            r = G.read_sentence("fa", "en", "شیر آمد", [[0, 7]], context={"translation": "The couch came."})
        self.assertTrue(any(w.get("learned") for w in r["words"]) or "learned" in r["chunks"][0]["evidence"]["en"])
        said = lambda: {e["text"].casefold() for s in glosslexicon.senses("fa", "en", "شیر") for e in s["equivalents"]}
        self.assertNotIn("couch", said())
        c = glosslexicon._open("fa", "en")
        self.assertIsNone(c.execute("SELECT 1 FROM equivalent e JOIN sense s ON e.sense_id = s.id JOIN head h ON "
                                    "s.head_id = h.id WHERE h.text = 'شیر' AND lower(e.text) = 'couch'").fetchone())
        r = G.read_sentence("fa", "en", "شیر آمد", [[0, 7]], context={"translation": "It came."})
        self.assertNotIn("couch", r["chunks"][0]["en"].casefold())    # never reused from memory

    def test_the_chunk_translated_alone_agrees(self):
        # (c) a second witness: the chunk alone says the span's content words, every one, and the lexicon agrees with
        # half the chunk at least
        self.assertTrue(G._second_agrees("en", lambda: "the ice cream", "the ice cream", {0}, [0, 1]))
        self.assertFalse(G._second_agrees("en", lambda: "the cake", "the ice cream", {0}, [0, 1]))
        self.assertFalse(G._second_agrees("en", lambda: "the ice cream", "the ice cream", set(), [0, 1, 2]))

    IT_FORMS = {("dire", frozenset({"historic", "past", "third-person", "singular"})): "dìsse",
                ("andare", frozenset({"auxiliary"})): "èssere", ("andare", frozenset({"participle", "past"})): "andàto",
                ("avere", frozenset({"present", "third-person", "plural"})): "hànno",
                ("essere", frozenset({"present", "third-person", "plural"})): "sòno",
                ("aprire", frozenset({"imperfect", "third-person", "singular"})): "aprìva",
                ("potere", frozenset({"imperfect", "first-person", "singular"})): "potévo",
                ("essere", frozenset({"historic", "past", "third-person", "singular"})): "fù"}

    def _it_form(self, gloss, lemma, pos, want, default="", avoid=()):
        return self.IT_FORMS.get((lemma, frozenset(want)), default if default != "" else lemma)

    def test_a_learners_italian_verb_is_conjugated(self):
        # Persian into Italian: the verb from Italian's own forms by the feature bundle, no subject pronoun, the
        # stress marks off; essere's participle agrees with a plural
        import glossphrase as P
        v = lambda base, f: P.verb("it", base, P.Feats(f), True, self._it_form)
        self.assertEqual(v("dire", {"p": 3, "num": "sg", "person": "he/she", "tense": "past"}), "disse")
        self.assertEqual(v("andare", {"p": 3, "num": "pl", "person": "they", "aspect": "perfect",
                                      "tense": "present"}), "sono andati")
        self.assertEqual(v("aprire", {"p": 3, "num": "sg", "tense": "past-continuous"}), "apriva")
        self.assertEqual(v("dormire", {"p": 1, "num": "sg", "able": "cannot", "tense": "past"}), "non potevo dormire")
        self.assertEqual(v("essere", {"p": 3, "num": "sg", "tense": "past"}), "fu")     # a stress mark Italian does not write

    def test_the_passive_in_english(self):
        import glossphrase as P
        with mock.patch.object(G, "_form", lambda gloss, lemma, pos, want, default="": {
                ("dismiss", frozenset({"past", "participle"})): "dismissed"}.get((lemma, frozenset(want)),
                                                                                lemma if default == "" else default)):
            v = lambda f: P.verb("en", "dismiss", P.Feats(f), False, G._form)
            self.assertEqual(v({"voice": "passive", "tense": "past"}), "was dismissed")
            self.assertEqual(v({"voice": "passive", "aspect": "perfect", "tense": "present"}), "has been dismissed")

    def test_an_article_never_before_a_possessive(self):
        # i suoi amici: "his friends"
        self.assertEqual(re.sub(r"\b(?:[Tt]he|[Aa]n?) (my|your|his|her|its|our|their|his/her)\b", r"\1",
                                "with the his friends"), "with his friends")
        self.assertTrue(G.NOTE_NOT_MEANING.search("unhamzated form of الآن"))
        self.assertFalse(G.NOTE_NOT_MEANING.search("now"))

    def test_an_idiom_takes_the_stretch_its_words_are_linked_to(self):
        # a multiword unit whose entry's words the translation does not say: the linked stretch is its meaning here
        w = {"equivalent": "to carry sleep", "unit": {"kind": "compound-verb", "_links": {1, 2}},
             "evidence": {"chose": "sense"}, "alts": []}
        tw = ["i", "fell", "asleep"]
        self.assertEqual(G._claims("en", w, tw, ["I", "fell", "asleep"]), {1, 2})

    def test_the_learners_italian_forms_count_in_the_translation(self):
        # dire is found as "disse", "detto": the forms of the learner's language's own dictionary, accents folded
        self.assertEqual(G._unaccent("dìssi"), "dissi")
        self.assertEqual(G._unaccent("andò"), "andò")

    def test_units_and_groups_keep_inside_the_pages_chunks(self):
        # «portare a casa» across the page's cut: units and groups are given the chunks as bounds, no chunk is empty
        needs_dictionaries(self, "en", "it")
        import glossunits
        s = "Puoi portare a casa il gioco da tavolo?"
        a, b = s.index("a casa"), s.index("il gioco")
        chunks = [[0, a - 1], [a, b - 1], [b, len(s)]]
        seen = {"units": [], "groups": []}
        real_u, real_g = glossunits.units, glossunits.groups

        def units(code, sentence, **kw):
            seen["units"].append(kw.get("bounds"))
            return real_u(code, sentence, **kw)

        def groups(code, sentence, **kw):
            seen["groups"].append(kw.get("bounds"))
            return real_g(code, sentence, **kw)
        with mock.patch.object(glossunits, "units", units), mock.patch.object(glossunits, "groups", groups):
            r = G.read_sentence("it", "en", s, chunks, levels=["dictionary"])
        self.assertIn([tuple(c) for c in chunks], [list(map(tuple, x)) for x in seen["units"] if x])
        self.assertIn([tuple(c) for c in chunks], [list(map(tuple, x)) for x in seen["groups"] if x])
        self.assertTrue(all(c["en"] for c in r["chunks"]))

    def _cand(self, text, score, witnesses):
        return {"eq": {"text": text, "trust": 3, "agree": 1, "rank": 0, "proof": []},
                "sense": {"id": 1, "n": 0, "definition": "", "labels": "", "origin": ""},
                "score": score, "witnesses": witnesses}

    def test_the_writing_model_orders_only_where_nothing_decided(self):
        import glossmodel
        a, b = self._cand("bank", 1.0, [("first", 0.3, "")]), self._cand("shore", 0.9, [])
        asked = []

        def order(code, gloss, sentence, span, options):
            asked.append([o["equivalent"] for o in options])
            return [1, 0]
        with mock.patch.object(glossmodel, "order", order), \
                mock.patch.object(G, "glosslevels_jobs", lambda c, g: {"order", "pick"}):
            best, cands = G._ask_writing("it", "en", "la riva del fiume", {"span": [3, 7]}, a, [a, b], set())
            self.assertEqual(best["eq"]["text"], "shore")
            self.assertEqual(asked, [["bank", "shore"]])
            # a meaning a witness decided, ahead by more than the tie: the model is not asked
            c, d = self._cand("bank", 3.0, [("translation", 2.5, "")]), self._cand("shore", 0.9, [])
            best, _ = G._ask_writing("it", "en", "x", {"span": [0, 1]}, c, [c, d], {"translation"})
            self.assertEqual(best["eq"]["text"], "bank")
            self.assertEqual(len(asked), 1)

    def test_the_writing_models_choice_alone_is_not_sure(self):
        u = {"span": [0, 4], "lemma": "riva", "kind": "word"}
        alone = self._cand("shore", 0.9, [("model", 0.01, "")])
        self.assertTrue(G._word(u, alone, [alone], "sense", [], "NOUN")["evidence"]["weak"])
        agreed = self._cand("shore", 0.9, [("translation", 2.5, ""), ("model", 0.01, "")])
        rival = self._cand("bank", 1.0, [("first", 0.3, "")])
        self.assertFalse(G._word(u, agreed, [agreed, rival], "sense", [], "NOUN")["evidence"]["weak"])

    def test_a_smoothed_phrase_keeps_its_words(self):
        import glossmodel
        with mock.patch.object(G, "glosslevels_jobs", lambda c, g: {"smooth"}):
            with mock.patch.object(glossmodel, "smooth", lambda c, g, p, meanings=None: "were of the same shape"):
                # "of" is not one of English's small words (glossmodelwrite.SMALL): a word of meaning came in
                self.assertIsNone(G._smooth("fa", "en", "were to the same shape."))
            with mock.patch.object(glossmodel, "smooth", lambda c, g, p, meanings=None: "a week before my mother"):
                self.assertEqual(G._smooth("tr", "en", "a week my mother before"), "a week before my mother")
            with mock.patch.object(glossmodel, "smooth", lambda c, g, p, meanings=None: "a week before my father"):
                self.assertIsNone(G._smooth("tr", "en", "a week my mother before"))

    def test_a_negative_chunk_keeps_its_negation(self):
        # Non penso, "I don't think": the span is never "think"; "don't" leads a verb's span as "do" does
        self.assertTrue(G.NEGATION.search("I do not think") and G.NEGATION.search("I don't think"))
        self.assertFalse(G.NEGATION.search("think"))
        self.assertIn("don't", G.VERB_LEADS["en"])

    def test_the_verb_by_its_feature_bundle(self):
        with mock.patch.object(G, "_form", lambda gloss, lemma, pos, want, default="": {
                ("go", frozenset({"past", "participle"})): "gone", ("sleep", frozenset({"past"})): "slept",
                ("open", frozenset({"present", "participle"})): "opening"}.get(
                    (lemma, frozenset(want)), lemma if default == "" else default)):
            said = lambda eq, e: G._phrase("en", self.w(eq, e, "VERB", parsed=True))
            self.assertEqual(said("to go down", [("reported", "past, reported"), ("plural", "plural"),
                                                 ("past", "past")]), "they had gone down")      # inmişlerdi
            self.assertEqual(said("to sleep", [("cannot", "cannot"), ("past", "past"), ("I", "I")]),
                             "I could not sleep")                                               # uyuyamadım
            self.assertEqual(said("to remove", [("cannot", "cannot"), ("aorist", "aorist"), ("past", "past"),
                                                ("I", "I")]), "I could not remove")             # çıkaramazdım
            self.assertEqual(said("to say", [("aorist", "aorist"), ("past", "past")]), "would say")  # derdi
            self.assertEqual(said("to do", [("will", "will"), ("I", "I")]), "I will do")        # yapacağım
            self.assertEqual(said("to open", [("form", "he, she, past continuous")]), "he/she was opening")
            self.assertEqual(said("to think", [("negative", "not"), ("form", "I, present")]), "I do not think")

    def test_italian_compound_tenses(self):
        # the auxiliary's tense makes the tense of avere / essere + participle: ha finito, aveva finito, avrà finito
        import glossphrase as P
        form = lambda gloss, lemma, pos, want, default="": "finished" if "past" in want else (
            lemma if default == "" else default)
        for aux, said in (("3sg pres.", "has finished"), ("3sg imperfect", "had finished"),
                          ("3sg fut.", "will have finished"), ("1sg pres.", "have finished")):
            f = P.combine(P.features([]), P.features([{"key": "form", "name": aux}]), "it")
            self.assertEqual(P.verb("en", "finish", f, False, form), said, aux)

    def test_a_name_found_in_the_translation_by_its_letters(self):
        # a name the sound line cannot say is matched to the translation's capitalised word by its letters
        self.assertTrue(G._name_like("فلیتویک", "Flitwick"))
        self.assertTrue(G._name_like("hari", "Harry"))
        self.assertFalse(G._name_like("فلیتویک", "Hooch"))

    def test_two_verbs_in_a_chunk_keep_their_order(self):
        # انداخت و گفت (threw and said): coordinated verbs are not reordered as one verb after its subject
        def w(eq, marker=None, deprel="", feats=None, kind="word"):
            return {"equivalent": eq, "marker": marker, "deprel": deprel, "feats": feats, "upos": "VERB" if feats
                    else "", "unit": {"kind": kind}, "evidence": {"chose": "sense"}, "endings": []}
        words = [w("to throw", deprel="root", feats={"tense": "past"}), w("and", marker="and", kind="grammar"),
                 w("to say", deprel="conj", feats={"tense": "past"})]
        self.assertEqual(G._english_order("fa", "en", [0, 1, 2], words, {0: "threw", 1: "and", 2: "said"}),
                         [0, 1, 2])

    def test_a_romance_negation_is_the_verbs_own(self):
        # Ne touche pas: "does not touch", never "not he/she touches don't"; no és: "is not"; non paga: "does not pay"
        def w(lemma, eq, endings=(), upos="VERB", kind="word", marker=None, surface=None):
            return {"lemma": lemma, "equivalent": eq, "upos": upos, "span": [0, 1], "alts": [], "marker": marker,
                    "endings": [{"name": n, "piece": "", "key": "", "feature": "", "span": [0, 0]} for n in endings],
                    "unit": {"kind": kind, "span": [0, 1], "words": [surface or lemma]},
                    "evidence": {"chose": "sense", "witnesses": [], "weak": False}}
        for code, words in (
                ("fr", [w("ne", "", upos="ADV", kind="grammar", marker="not"), w("toucher", "to touch", ["3sg pres."],
                        surface="touche"), w("pas", "", upos="ADV", kind="grammar", marker="don't")]),
                ("ca", [w("no", "", upos="ADV", kind="grammar", marker="not"),
                        w("ser", "to be", ["3sg pres."], surface="és")]),
                ("it", [w("non", "", upos="ADV", kind="grammar", marker="not"),
                        w("pagare", "to pay", ["3sg pres."], surface="paga")])):
            G._verb_groups(code, "en", "", words, [], {"analysis": None, "sentence": "", "use": set()})
            verb = next(x for x in words if x["upos"] == "VERB")
            self.assertTrue(verb["feats"].get("negative"), code)
            self.assertTrue(all(x.get("absorbed") is not None for x in words if x is not verb), code)

    def _rw(self, lemma, eq, endings=(), upos="VERB", kind="word", marker=None, surface=None):
        return {"lemma": lemma, "equivalent": eq, "upos": upos, "span": [0, 1], "alts": [], "marker": marker,
                "endings": [{"name": n, "piece": "", "key": "", "feature": "", "span": [0, 0]} for n in endings],
                "unit": {"kind": kind, "span": [0, 1], "words": [surface or lemma]},
                "evidence": {"chose": "sense", "witnesses": [], "weak": False}}

    def test_a_negation_beside_a_verb_without_endings_and_never_on_a_phrase(self):
        w = self._rw
        words = [w("être", "to be", surface="suis"), w("pas", "", upos="ADV", kind="grammar", marker="not")]
        G._verb_groups("fr", "en", "", words, [], {"analysis": None, "sentence": "", "use": set()})
        self.assertTrue(words[0]["feats"].get("negative"))        # suis pas: written unlike its lemma, a verb
        words = [w("c'est", "it is", ["3sg pres."]), w("pas", "", upos="ADV", kind="grammar", marker="not")]
        G._verb_groups("fr", "en", "", words, [], {"analysis": None, "sentence": "", "use": set()})
        self.assertIsNone(words[1].get("absorbed"))                # "it is" is no verb to negate: pas stays "not"
        import glossphrase
        self.assertEqual(glossphrase.grammar("fr", "en", "pas", "pas"), "not")
        self.assertEqual(glossphrase.grammar("fr", "en", "ne", "ne"), "")

    def test_a_negated_modal_can_is_cannot(self):
        # Mary non può essere: "cannot be", never "does not can be"
        needs_dictionaries(self, "en", "it")
        w = self._rw
        words = [w("non", "", upos="ADV", kind="grammar", marker="not"),
                 w("potere", "to be able", ["3sg pres."], upos="AUX", surface="può"),
                 w("essere", "to be", surface="essere")]
        words[1]["aux"] = "potere"
        G._verb_groups("it", "en", "", words, [], {"analysis": None, "sentence": "", "use": set()})
        modal = words[1]
        self.assertEqual(modal["feats"].get("able"), "cannot")
        self.assertFalse(modal["feats"].get("negative"))
        # the modal before a verb the units call an auxiliary (può essere): the modal by its lemma
        words = [w("non", "", upos="ADV", kind="grammar", marker="not"),
                 w("potere", "to can", ["3sg pres."], upos="AUX", surface="può"),
                 w("essere", "to be", upos="AUX", surface="essere")]
        words[1]["aux"], words[2]["aux"] = "potere", "essere"
        G._verb_groups("it", "en", "", words, [], {"analysis": None, "sentence": "", "use": set()})
        self.assertEqual(words[1]["feats"].get("able"), "cannot")
        r = G.read_sentence("it", "en", "Mary non può essere qui.", [[0, 23]], levels=["dictionary"])
        self.assertIn("cannot be", r["chunks"][0]["en"])
        self.assertNotIn("can is", r["chunks"][0]["en"])
        # non … mai is "never": the negation is left as it was, for the translation to say
        words = [w("non", "", upos="ADV", kind="grammar", marker="not"),
                 w("ascoltare", "to listen to", ["3sg pres."], surface="ascolta"),
                 w("mai", "", upos="ADV", kind="grammar", marker="ever")]
        G._verb_groups("it", "en", "", words, [], {"analysis": None, "sentence": "", "use": set()})
        self.assertIsNone(words[0].get("absorbed"))

    def test_the_catalan_past_and_the_romance_perfect(self):
        w = self._rw
        words = [w("anar", "to go", ["3sg pres."], surface="va"), w("enviar", "to send", surface="enviar")]
        G._verb_groups("ca", "en", "", words, [], {"analysis": None, "sentence": "", "use": set()})
        self.assertEqual(words[0].get("absorbed"), 1)               # va enviar: sent, never "goes sent"
        self.assertEqual((words[1]["feats"].get("tense"), words[1]["feats"].get("p")), ("past", 3))
        words = [w("avoir", "to have", ["3sg pres."], surface="a"), w("faire", "to do", surface="fait")]
        G._verb_groups("fr", "en", "", words, [], {"analysis": None, "sentence": "", "use": set()})
        self.assertEqual(words[0].get("absorbed"), 1)               # a fait: has done, never "has do"
        self.assertEqual(words[1]["feats"].get("aspect"), "perfect")
        words = [w("ne", "", upos="ADV", kind="grammar", marker="", surface="n'"),
                 w("avoir", "to have", ["3sg pres."], surface="a"),
                 w("pas", "", upos="ADV", kind="grammar", marker="not"), w("faire", "to do", surface="fait")]
        G._verb_groups("fr", "en", "", words, [], {"analysis": None, "sentence": "", "use": set()})
        self.assertTrue(words[3]["feats"].get("negative"))         # n'a pas fait: has not done
        self.assertEqual([x.get("absorbed") for x in words[:3]], [3, 3, 3])
        words = [w("avoir", "to have", ["3sg pres."], surface="a"), w("faim", "hunger", upos="NOUN")]
        G._verb_groups("fr", "en", "", words, [], {"analysis": None, "sentence": "", "use": set()})
        self.assertIsNone(words[0].get("absorbed"))                 # a faim: no participle, avoir stays itself

    def test_the_hindi_progressive_says_rahna_nothing(self):
        # खा रहा हूँ: the units name the progressive on खाना itself; रहा after it is that progressive, never "stay"
        def w(lemma, eq, endings=()):
            return {"lemma": lemma, "equivalent": eq, "upos": "VERB", "span": [0, 1], "alts": [], "marker": None,
                    "endings": [{"name": n, "piece": "", "key": "", "feature": "", "span": [0, 0]} for n in endings],
                    "unit": {"kind": "word", "span": [0, 1], "words": [lemma]},
                    "evidence": {"chose": "sense", "witnesses": [], "weak": False}}
        words = [w("खाना", "to eat", ["progressive"]), w("रहना", "to stay"), w("होना", "to be", ["1sg pres."])]
        G._verb_groups("hi", "en", "", words, [], {"analysis": None, "sentence": "", "use": set()})
        self.assertEqual(words[1].get("absorbed"), 0)
        words = [w("यहाँ", "here"), w("रहना", "to live", ["present"])]      # रहते हैं: to live, said
        G._verb_groups("hi", "en", "", words, [], {"analysis": None, "sentence": "", "use": set()})
        self.assertIsNone(words[1].get("absorbed"))

    def test_a_hindi_postposition_is_said_before_its_noun(self):
        # घर पर (house on): "on house"; भारत की (India of): "of India"; never across a verb or another postposition
        def w(eq, marker=None, upos="", feats=None, kind="word"):
            return {"equivalent": eq, "marker": marker, "deprel": "", "feats": feats, "upos": upos,
                    "unit": {"kind": kind}, "evidence": {"chose": "sense"}, "endings": []}
        words = [w("house", upos="NOUN"), w("on", marker="on", upos="ADP", kind="grammar"),
                 w("to be", upos="AUX", feats={"tense": "present"})]
        self.assertEqual(G._postpositions("hi", "en", [0, 1, 2], words, {0: "house", 1: "on", 2: "is"}), [1, 0, 2])
        words = [w("big", upos="ADJ"), w("house", upos="NOUN"), w("in", marker="in", upos="ADP", kind="grammar")]
        self.assertEqual(G._postpositions("hi", "en", [0, 1, 2], words, {0: "big", 1: "house", 2: "in"}), [2, 0, 1])
        self.assertEqual(G._postpositions("fa", "en", [0, 1, 2], words, {0: "big", 1: "house", 2: "in"}), [0, 1, 2])

    def test_hindi_grammar_words_and_its_auxiliary(self):
        import glossphrase
        self.assertEqual(glossphrase.grammar("hi", "en", "मेरी", "मैं"), "my")      # never "Mary"
        self.assertEqual(glossphrase.grammar("hi", "en", "पर", "पर"), "on")
        self.assertEqual(glossphrase.grammar("hi", "en", "ने", "ने"), "")
        self.assertIn("होना", glossphrase.AUX["hi"])
        self.assertEqual(glossphrase.aux_equivalent("hi", "en", "होना"), "to be")

    def test_a_name_with_no_sound_is_written_as_it_is(self):
        w = self.w("", [], "PROPN", unit={"kind": "word", "words": ["Tom"]})
        w["evidence"] = {"chose": "name"}
        self.assertEqual(G._phrase("en", w), "Tom")

    def test_the_verb_after_its_subject_in_a_verb_final_language(self):
        # inside one chunk only, where the parse names the subject: "Ali to school went" -> "Ali went to school"
        def w(eq, marker=None, deprel="", feats=None, kind="word"):
            return {"equivalent": eq, "marker": marker, "deprel": deprel, "feats": feats, "upos": "",
                    "unit": {"kind": kind}, "evidence": {"chose": "sense"}, "endings": []}
        words = [w("Ali", deprel="nsubj"), w("to", marker="to", kind="grammar"), w("school", deprel="obl"),
                 w("to go", deprel="root", feats={"tense": "past"})]
        parts = {0: "Ali", 1: "to", 2: "school", 3: "went"}
        self.assertEqual(G._english_order("fa", "en", [0, 1, 2, 3], words, parts), [0, 3, 1, 2])
        for x in words:
            x["deprel"] = ""
        self.assertEqual(G._english_order("fa", "en", [0, 1, 2, 3], words, parts), [0, 1, 2, 3], "no parse")

    def test_a_person_ending_of_its_own_says_the_subject(self):
        needs_dictionaries(self, "en")
        self.assertEqual(G._phrase("en", self.w("to put", [("past", "past"), ("I", "I")], "VERB")), "I put")
        self.assertEqual(G._phrase("en", self.w("to put", [("past", "past"), ("I", "I")], "VERB", has_subject=True)),
                         "put", "a sentence that says its subject does not get it twice")


class RepeatedNamesLeaveCommonWords(unittest.TestCase):
    """The names pass (_repeated_names) leaves out a word units mark `common` (a word no look-up finds whose parse
    reads a content word with a lemma the dictionary has: الفضائل, فضيلة), and asks the parse for it only in a script
    without capitals: in a cased one the parse adds wrong names (Catalan Vatua, French Maître) (coordinator 12-25)."""

    def names(self, code, units_out):
        seen = []

        def units(c, s, **kw):
            seen.append(kw.get("analysis"))
            return units_out

        sentences = [{"key": "s1", "sentence": "one"}, {"key": "s2", "sentence": "two"}]
        with mock.patch.object(G, "NAMES_BY_SIGN", False), mock.patch("glossunits.units", side_effect=units):
            return G._repeated_names(code, None, sentences), seen

    def test_a_common_word_is_no_name(self):
        word = {"kind": "word", "words": ["الفضائل"], "entry": None}
        self.assertEqual(self.names("ar", [word])[0], ["الفضائل"])               # unmarked: repeated, so a name
        self.assertEqual(self.names("ar", [dict(word, common=True)])[0], [])     # common: never

    def test_the_parse_is_asked_only_without_capitals(self):
        self.assertEqual(self.names("ar", [])[1], ["auto", "auto"])
        self.assertEqual(self.names("fa", [])[1], ["auto", "auto"])
        self.assertEqual(self.names("ca", [])[1], [None, None])
        self.assertEqual(self.names("fr", [])[1], [None, None])


class ANameInTheSameScriptIsTheBooks(unittest.TestCase):
    """Where the text's script and the gloss language's are the same, a book's name is carried as the book writes it
    (Pere stays Pere, Tereseta stays Tereseta; never the translation's Peter, Teresita), since a gloss shows the
    learner the word; across scripts the translation's spelling that agrees with the sound stands (coordinator
    12-25)."""

    def units(self, sentences):
        return [{"key": "k%d" % n, "address": {}, "sentence": s, "chunks": [{"j": 0, "fa": s, "span": [0, len(s)],
                                                                         "todo": True}]}
                for n, s in enumerate(sentences)]

    def test_the_same_script_keeps_the_book_s_spelling(self):
        needs_dictionaries(self, "ca", "en")
        tr = {"Pere va venir.": "Peter came.", "Pere va marxar.": "Peter left.", "Pere va riure.": "Peter laughed.",
              "Tereseta canta.": "Teresita sings.", "Tereseta dorm.": "Teresita sleeps."}
        book = G.book_names("ca", "en", self.units(tr), translation=tr, region=["Pere", "Tereseta"])
        self.assertEqual(book.get("Pere"), "Pere", book)
        self.assertEqual(book.get("Tereseta"), "Tereseta", book)

    def test_across_scripts_the_translation_s_spelling_stands(self):
        needs_dictionaries(self, "en", "fa")
        tr = {"هاگرید آمد.": "Hagrid came.", "هاگرید رفت.": "Hagrid left.", "هاگرید خندید.": "Hagrid laughed."}
        self.assertEqual(G.book_names("fa", "en", self.units(tr), translation=tr), {"هاگرید": "Hagrid"})


class WhatAShareLoses(unittest.TestCase):
    """a0.8.10, the owner: a word "perfectly well-known, simply was dropped from the gloss".  Two signs, no more: most
    shares that leave a unit unnamed are right."""

    def word(self, upos, eq, negative=False, kind="word"):
        return {"upos": upos, "equivalent": eq, "unit": {"kind": kind}, "endings": [{"key": "negative"}] if negative else []}

    def lost(self, words, line, composed, gloss="en"):
        return G._lost(gloss, words, range(len(words)), line, composed)

    def test_a_lost_not(self):
        live = [self.word("VERB", "to live", True)]                                    # زندگی نکرد
        self.assertEqual(self.lost(live, "lived", "did not live"), "negation")
        for said in ("didn't live", "didn\u2019t live", "never lived", "was unable to live", "failed to live"):
            self.assertIsNone(self.lost(live, said, "did not live"), said)
        self.assertEqual(self.lost(live, "lived until then", "did not live"), "negation", "until says no not")
        self.assertIsNone(self.lost([self.word("VERB", "to live")], "lived", "lived"))
        self.assertIsNone(self.lost(live, "lived", "live"), "the composed line does not say it either")

    def test_a_lost_word(self):
        father = [self.word("CCONJ", "and"), self.word("NOUN", "father")]              # و پدر
        self.assertEqual(self.lost(father, "and", "and father"), "word")
        self.assertIsNone(self.lost(father, "and his dad", "and father"), "said in another word")

    def test_what_is_right_with_a_unit_unnamed_stays(self):
        self.assertIsNone(self.lost([self.word("NOUN", "payment"), self.word("VERB", "to do")], "paid", "did payment"))
        self.assertIsNone(self.lost([self.word("PRON", "what"), self.word("NOUN", "to work", kind="compound-verb")],
                                    "what to do", "what to work"), "a verb said by a small word: چه کار کند")
        self.assertIsNone(self.lost([self.word("PRON", "he")], "him", "he"), "a pronoun has no content to lose")
        self.assertIsNone(self.lost([self.word("NOUN", "")], "and", "and […]"), "nothing knows the word")
        self.assertIsNone(self.lost([self.word("DET", "that"), self.word("NOUN", "reason")], "That's why", "that is the reason"),
                          "quella è la ragione")


class TheLinePerPairIsData(unittest.TestCase):
    """THE NEW LINE PER PAIR, AS DATA (lib/glosspairs.json, the coordinator 12-25): a row per pair says whether the
    joint division runs ("joint", only where a translator of the pair is installed) and whether the chunk is held
    against each share by the sentence model ("similar"); a pair not named keeps the old line; G.JOINT and
    G.SIMILAR_CHOICE are only a test's or a tool's override (None: the file decides)."""

    def line(self, code, gloss, two=True, **over):
        import glosstranslate
        # the installed server translators (glosstranslate.server_providers, the one source line_for reads)
        with mock.patch.object(glosstranslate, "server_providers", lambda c, g: [
                    {"id": "nllb", "have": True}, {"id": "quickmt", "have": two}]), \
                mock.patch.object(G, "JOINT", over.get("joint")), \
                mock.patch.object(G, "SIMILAR_CHOICE", over.get("similar")), \
                mock.patch.dict(os.environ, {"PARSEH_JOINT": "", "PARSEH_SIMILAR_CHOICE": ""}):
            got = G.line_for(code, gloss)
            self.short = got.pop("short")
            return got

    def test_the_shipped_rows(self):
        rows = {r["pair"]: r for r in json.load(open(G.PAIRS_FILE, encoding="utf-8"))["rows"]}
        for r in rows.values():
            self.assertLessEqual({"pair", "joint", "similar", "why", "measured"}, set(r), r)
            self.assertLessEqual(set(r), {"pair", "joint", "similar", "why", "measured", "translators", "doubt", "written"}, r)
            if r.get("written"):        # a pair that reads its written entries has their file
                self.assertTrue(os.path.isfile(os.path.join(ROOT, "data", "written", r["pair"] + ".written.tsv")), r)
            self.assertLessEqual(set(r.get("doubt") or ()), set(G.OLD_DOUBT), r)
            self.assertNotEqual(r["joint"], bool(r.get("doubt")), r)    # the old line's doubt, where that line is kept
        self.assertEqual(self.line("fa", "en"), {"joint": True, "similar": True})
        self.assertEqual(self.line("fr", "en"), {"joint": True, "similar": False})       # wrong rose 4 -> 5
        self.assertEqual(self.line("en", "fa"), {"joint": True, "similar": False})       # until eval-c's row
        self.assertEqual(self.line("ca", "en"), {"joint": False, "similar": False})      # one translator measured
        self.assertEqual(self.line("en", "it"), {"joint": False, "similar": False})

    def test_a_pair_not_named_keeps_the_old_line(self):
        self.assertEqual(self.line("xx", "en"), {"joint": False, "similar": False})

    def test_one_translator_runs_the_joint_line_and_says_it_is_one_short(self):
        # a0.8.10: with NLLB alone fa-en fell to the old line, which glossed «پشت‌صحنه قبل» "before"
        self.assertEqual(self.line("fa", "en", two=False), {"joint": True, "similar": True})
        self.assertEqual(self.short, 1)
        self.line("fa", "en")
        self.assertEqual(self.short, 0)

    def test_no_translator_keeps_the_old_line(self):
        import glosstranslate
        with mock.patch.object(glosstranslate, "server_providers", lambda c, g: [{"id": "nllb", "have": False}]), \
                mock.patch.object(G, "JOINT", None), mock.patch.dict(os.environ, {"PARSEH_JOINT": ""}):
            self.assertEqual(G.line_for("fa", "en"), {"joint": False, "similar": False, "short": 2})

    def test_spanish_to_english_is_on_the_joint_line(self):
        with open(G.PAIRS_FILE, encoding="utf-8") as f:
            rows = {r["pair"]: r for r in json.load(f)["rows"]}
        self.assertEqual((rows["es-en"]["joint"], rows["es-en"]["similar"]), (True, False))

    def test_the_light_rule_for_english_as_text(self):
        with open(G.PAIRS_FILE, encoding="utf-8") as f:
            rows = {r["pair"]: r for r in json.load(f)["rows"]}
        self.assertTrue(rows["en-tr"]["similar"])
        for pair in ("en-fa", "en-es", "en-ar"):
            self.assertFalse(rows[pair]["similar"], pair)
            self.assertIn("LaBSE margin 0.02", rows[pair]["measured"], "measured, so nobody measures it again by mistake")

    def test_a_row_measured_with_one_translator_takes_it_alone(self):
        # en-ca was measured with NLLB alone (no second translator has Catalan): its row says "translators": 1
        self.assertEqual(self.line("en", "ca", two=False), {"joint": True, "similar": False})
        self.assertEqual(self.short, 0)
        rows = {r["pair"]: r for r in json.load(open(G.PAIRS_FILE, encoding="utf-8"))["rows"]}
        self.assertEqual(rows["en-ca"]["translators"], 1)
        for r in rows.values():                         # every other joint row: both, and says so to a person
            if r["joint"] and r["pair"] != "en-ca":
                self.assertNotIn("translators", r, r)
                self.assertIn("measured with both translators", r["why"], r)

    def test_the_constants_override(self):
        self.assertEqual(self.line("fa", "en", joint=False), {"joint": False, "similar": False})
        self.assertEqual(self.line("xx", "en", joint=True, similar=True), {"joint": True, "similar": True})
        self.assertEqual(self.line("fa", "en", similar=False), {"joint": True, "similar": False})


if __name__ == "__main__":
    unittest.main()


class ASilentShareDoesNotStand(unittest.TestCase):
    """SILENT_SHARE (a0.8.7, the coordinator 12-26): the judge lets a share stand that names none of the chunk's
    content units ("silent": the Dictionary's پی افکندن read "They'll find out", بناکردن "Build it up.").  "broad": a
    silent share never stands where the chunk has a content unit with a dictionary meaning; "narrow": only where the
    whole sentence is that one unit; "off": as before.  Refused, the chunk falls to glossown.own, then the composed
    line, as any refused share.  Nothing installed: the judge, glossown and the words are stand-ins."""

    def chunk(self, mode, sentence, words, mine, s, e):
        import glossown
        joint = {"proposals": [{"provider": "nllb", "text": "They'll find out"}],
                 "per": {"nllb": {"chunks": [{"text": "They'll find out", "strength": 0.9}]}}, "translations": {}}
        judged = {"line": "They'll find out", "outcome": "stand", "silent": True, "why": ["no unit of the chunk named"]}
        with mock.patch.object(G, "SILENT_SHARE", mode), mock.patch.object(G, "JUDGE", True), \
                mock.patch.object(G, "judge", lambda *a, **k: dict(judged), create=True), \
                mock.patch.object(G, "_similar_wanted", lambda c, g: False), mock.patch.object(G, "CHOOSER", False), \
                mock.patch.object(glossown, "own", lambda *a, **k: {}, create=True):
            return G._joint_chunk("fa", "en", sentence, 0, s, e, words, mine, joint, "", "", "to lay a foundation",
                                  "composed")

    @staticmethod
    def word(lemma, eq, unit, upos="VERB"):
        return {"lemma": lemma, "equivalent": eq, "upos": upos, "unit": dict(unit)}

    def one_unit(self):
        u = {"kind": "compound", "words": ["پی", "افکندن"], "lemma": "پی افکندن"}
        return "پی افکندن.", [self.word("پی افکندن", "to lay a foundation", u), self.word("پی افکندن", "to lay a foundation", u)]

    def test_off_the_silent_share_stands_as_before(self):
        s, ws = self.one_unit()
        en, by, doubt = self.chunk("off", s, ws, [0, 1], 0, len(s))
        self.assertEqual((en, by), ("They'll find out", "span"))

    def test_narrow_and_broad_refuse_it_where_the_sentence_is_one_unit(self):
        s, ws = self.one_unit()
        for mode in ("narrow", "broad"):
            with self.subTest(mode=mode):
                en, by, doubt = self.chunk(mode, s, ws, [0, 1], 0, len(s))
                self.assertEqual((en, by), ("to lay a foundation", "composed"))
                self.assertEqual(doubt["judgement"].get("silent_refused"), mode)

    def test_narrow_keeps_a_silent_share_of_a_longer_sentence_broad_does_not(self):
        s = "او خانه را ساخت."
        ws = [self.word("او", "he", {"lemma": "او"}, "PRON"), self.word("خانه", "house", {"lemma": "خانه"}, "NOUN"),
              self.word("را", "", {"lemma": "را"}, "ADP"), self.word("ساختن", "to build", {"lemma": "ساختن"})]
        self.assertEqual(self.chunk("narrow", s, ws, [0, 1, 2, 3], 0, len(s))[1], "span")
        self.assertEqual(self.chunk("broad", s, ws, [0, 1, 2, 3], 0, len(s))[1], "composed")

    def test_narrow_wants_the_sentence_written_as_its_headword(self):
        # the coordinator's ruling, 12-26: the class is a dictionary's own forms; a line of dialogue inflects them
        # ("— İyi olmayacak.": the entry iyi olmak, judged worse when refused)
        head = {"kind": "compound", "words": ["iyi", "olmak"], "lemma": "iyi olmak"}
        s = "iyi olmak."
        ws = [self.word("iyi", "to get well", head, "ADJ"), self.word("olmak", "to get well", head)]
        self.assertEqual(self.chunk("narrow", s, ws, [0, 1], 0, len(s))[1], "composed", "a headword sentence")
        s = "— iyi olmayacak."
        self.assertEqual(self.chunk("narrow", s, ws, [0, 1], 0, len(s))[1], "span", "an inflected line keeps its share")

    def test_a_chunk_with_no_dictionary_meaning_keeps_its_share(self):
        s = "زرپلوک."
        ws = [self.word("زرپلوک", "", {"lemma": "زرپلوک"}, "NOUN")]
        self.assertEqual(self.chunk("broad", s, ws, [0], 0, len(s))[1], "span")


class AWordTakenOffTheNamesIsNoName(unittest.TestCase):
    """context["not_names"] (a0.8.7, the names page): the words as written the person took off a book's list of
    names.  None is taken as a name by any path -- the list handed in, the book's names, the translation's names, the
    parse's PROPN, the capital -- and each is glossed as an ordinary word.  Empty or absent: nothing changes."""

    def test_the_lists_handed_in_lose_them(self):
        ctx = {"names": ["Rose", "Tom"], "book_names": {"Rose": "Rose", "Tom": "Tom"}, "not_names": ["rose"]}
        got = G._without_not_names("en", ctx)
        self.assertEqual((got["names"], got["book_names"]), (["Tom"], {"Tom": "Tom"}))
        same = {"names": ["Rose"]}
        self.assertIs(G._without_not_names("en", same), same, "absent: the very context, untouched")

    def test_a_unit_named_so_becomes_an_ordinary_word(self):
        us = [{"kind": "name", "words": ["Rose"], "sort": "name"}, {"kind": "word", "words": ["bought"]}]
        G._mark_not_names("en", us, G._not_names("en", {"not_names": ["Rose"]}))
        self.assertEqual(us[0]["kind"], "word")
        self.assertNotIn("sort", us[0])
        self.assertTrue(us[0]["not_name"])
        self.assertNotIn("not_name", us[1])

    def test_the_parse_and_the_capital_never_make_it_a_name(self):
        needs_dictionaries(self, "en", "fr")
        s = "Rose bought a rose."
        plain = G.read_sentence("en", "fr", s, None, levels=["dictionary", "analyzer"], context={"names": ["Rose"]})
        off = G.read_sentence("en", "fr", s, None, levels=["dictionary", "analyzer"],
                              context={"names": ["Rose"], "not_names": ["Rose"]})
        first = [w for w in off["words"] if w["span"][0] == 0][0]
        self.assertTrue(any(w["span"][0] == 0 and G._name_said(w) for w in plain["words"]), "a name before")
        self.assertFalse(G._name_said(first), first)
        self.assertTrue(first.get("equivalent"), "glossed as the ordinary word")
