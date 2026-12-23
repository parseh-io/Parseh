#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/pivotrank.py: the order of a word's senses and equivalents in a pair reached through English.

A small en.db and it.db are made here.  L2's counts are a stand-in, so what is tested is the ranking: the pivot's
choice of a table, the labels, the part of speech, the agreement and the order of the senses."""
import collections
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import lookup                                                   # noqa: E402
import pivotrank                                                # noqa: E402

SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT NOT NULL, translit TEXT NOT NULL DEFAULT '',
  ipa TEXT NOT NULL DEFAULT '', reading TEXT NOT NULL DEFAULT '', pos TEXT NOT NULL DEFAULT '',
  sense TEXT NOT NULL DEFAULT '', sense_tags TEXT NOT NULL DEFAULT '', head TEXT NOT NULL DEFAULT '');
CREATE TABLE form (form TEXT NOT NULL, entry_id INTEGER NOT NULL, note TEXT NOT NULL DEFAULT '',
  roman TEXT NOT NULL DEFAULT '', ipa TEXT NOT NULL DEFAULT '');
CREATE TABLE example (entry_id INTEGER NOT NULL, sense INTEGER NOT NULL, text TEXT NOT NULL, trans TEXT NOT NULL,
  ref TEXT NOT NULL DEFAULT '');
CREATE TABLE topic (entry_id INTEGER NOT NULL, sense INTEGER NOT NULL, topic TEXT NOT NULL);
CREATE TABLE translation (entry_id INTEGER NOT NULL, line INTEGER NOT NULL, heading INTEGER NOT NULL,
  sense TEXT NOT NULL, lang TEXT NOT NULL, word TEXT NOT NULL, folded TEXT NOT NULL, roman TEXT NOT NULL DEFAULT '',
  tags TEXT NOT NULL DEFAULT '');
CREATE INDEX form_ix ON form(form);
CREATE INDEX entry_ix ON entry(headword);
"""

# English: (id, headword, pos, senses, tags, [(line, heading, Italian word)])
EN = [
    (1, "do", "verb", "A syntactic marker.\nTo perform, execute.", "\n",
     [(-1, "fare", "andare"), (1, "perform, execute", "fare")]),
    (2, "by", "prep", "Near, or next to.\nBy means of.", "\n", [(0, "near, or next to", "vicino"),
                                                              (-1, "indicates a means", "con")]),
    (3, "by", "adv", "Nearby.", "", [(0, "nearby", "accanto")]),
    (4, "fuck", "verb", "To have sex with.", "vulgar", [(0, "to have sex with", "scopare")]),
    (5, "make", "verb", "To create.", "", [(0, "create", "fare"), (0, "create", "creare")]),
    (6, "build", "verb", "To construct.", "", [(0, "construct", "costruire"), (0, "construct", "creare")]),
    (8, "to", "particle", "Infinitive marker.", "", [(0, "infinitive-marker", "-are"), (0, "infinitive-marker", "-ere")]),
    (9, "very", "adv", "To a high degree.", "", [(0, "to a high degree", "molto"), (0, "to a high degree", "estremamente")]),
    (10, "too", "adv", "Likewise.\nMore than enough.", "\n", [(0, "(focus) likewise", "anche"), (0, "(focus) likewise", "pure"),
                                                             (1, "(degree) more than enough", "troppo")]),
    (11, "plenty", "noun", "A more-than-adequate amount.", "", [(0, "a more-than-adequate amount", "cuccagna")]),
    (12, "plenty", "adv", "More than sufficiently.", "", [(0, "more than sufficiently", "abbondantemente")]),
    (7, "create", "verb", "To bring into being.", "", [(0, "bring into being", "creare")]),
    (13, "wrap", "verb", "To enclose.", "", [(0, "enclose", "avvolgere")]),
    (14, "turn", "verb", "To rotate.", "", [(0, "rotate", "girare")]),
    (15, "you", "pron", "The person addressed.", "", [(-1, "", "te"), (-1, "", "tu")]),
    (16, "thou", "verb", "To address as thou.", "", [(0, "address as thou", "dare del tu")]),
    (17, "neighborhood", "noun", "A district.\nClose proximity.", "\n",
     [(0, "district", "quartiere"), (1, "close proximity", "intorno")]),
    (18, "around", "adv", "Approximately.", "", []),
]
EN_FORMS = [("wrapped", 13, "past")]
IT = [(1, "fare", "verb", "to do\nto make"), (2, "andare", "verb", "to go"), (3, "con", "prep", "with\nby means of"),
      (4, "vicino", "adv", "near"), (5, "accanto", "adv", "nearby"), (6, "scopare", "verb", "to sweep\nto fuck"),
      (7, "creare", "verb", "to create\nto build"), (9, "molto", "adv", "very\nmuch"),
      (10, "anche", "adv", "also, too"), (11, "troppo", "adv", "excessively, too much"), (12, "cuccagna", "noun", "land of plenty"), (8, "costruire", "verb", "to build"),
      (13, "avvolgere", "verb", "to wrap"), (14, "girare", "verb", "to turn"), (15, "te", "pron", "you, thee"),
      (16, "tu", "pron", "you (singular); thou"), (17, "quartiere", "noun", "district, area"),
      (18, "intorno", "adv", "around, round")]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pivotrank-")
        for code, rows in (("en", EN), ("it", IT)):
            c = sqlite3.connect(os.path.join(self.tmp, "%s.db" % code))
            c.executescript(SCHEMA)
            for r in rows:
                if code == "en":
                    eid, head, pos, sense, tags, tr = r
                    c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (?, ?, ?, ?, ?)",
                              (eid, head, pos, sense, tags))
                    for line, heading, word in tr:
                        c.execute("INSERT INTO translation VALUES (?, ?, 0, ?, 'it', ?, ?, '', '')",
                                  (eid, line, heading, word, word))
                else:
                    c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?, ?, ?, ?)", r)
            if code == "en":
                c.executemany("INSERT INTO form (form, entry_id, note) VALUES (?, ?, ?)", EN_FORMS)
            c.commit()
            c.close()
        self.old = lookup.DICT_DIR
        lookup.DICT_DIR = self.tmp
        self.counts = {}
        self.old_l2 = pivotrank._l2
        pivotrank._l2 = lambda code, gloss, word: self.counts.get((code, gloss, word), {})
        for cache in (pivotrank._ROWS, pivotrank._TAGS, pivotrank._BACK, pivotrank._L2, pivotrank._LINE,
                      pivotrank._FOLD):
            cache.clear()

    def tearDown(self):
        lookup.DICT_DIR = self.old
        pivotrank._l2 = self.old_l2
        shutil.rmtree(self.tmp, ignore_errors=True)


def sense(pos, definition, items, labels="", origin="bilingual", n=0):
    """A compiled bilingual sense as glosslexicon gives it: each English item's words by the old pivot."""
    s = dict(origin=origin, entry="9", line=n, pos=pos, definition=definition, labels=labels, eq=collections.OrderedDict())
    for item, words in items:
        for w in words:
            s["eq"].setdefault(w.casefold(), {"text": w, "proof": []})["proof"].append(
                ("bilingual", "fa:9:%d via %s" % (n, item), 1, None))
    return s


class Word(object):
    def __init__(self, senses):
        self.senses = senses


class Pivot(Base):
    def test_the_way_back_picks_the_table(self):
        # "do": the dump's unplaced row gives andare first; Italian's own fare says "to do", andare "to go"
        got = [w for w, _s in pivotrank.pivot("to do", "it", "to do", "verb")]
        self.assertEqual(got, ["fare"])

    def test_a_preposition_reaches_a_preposition(self):
        got = [w for w, _s in pivotrank.pivot("by", "it", "by means of", "prep")]
        self.assertNotIn("accanto", got)          # the adverb's table, never the preposition's
        self.assertEqual(got[0], "con")

    def test_an_affix_is_never_an_equivalent(self):
        self.assertEqual(pivotrank.pivot("to", "it", "", "particle"), [])
        w = Word([sense("postp", "object marker", [("to", ["-are", "-ere"])])])
        pivotrank.order("fa", "it", "ra", w)
        self.assertEqual(list(w.senses[0]["eq"]), [])

    def test_a_modifier_never_reaches_a_noun(self):
        # "much, plenty" of a determiner: plenty has a noun's table (cuccagna, land of plenty) and an adverb's
        got = [w for w, _s in pivotrank.pivot("plenty", "it", "much, plenty", "det")]
        self.assertNotIn("cuccagna", got)

    def test_the_count_english_to_italian_witnesses(self):
        self.counts[("en", "it", "make")] = {"creare": 40, "fare": 2}
        self.assertEqual(pivotrank.pivot("to make", "it", "to make", "verb")[0][0], "creare")

    def test_the_sense_named_by_the_way_back(self):
        # تو "you, thou (informal, singular)": te and tu both say "you"; tu's own line says "singular; thou"
        got = [w for w, _s in pivotrank.pivot("you", "it", "you, thou (informal, singular)", "pron")]
        self.assertEqual(got[0], "tu")

    def test_a_modifier_never_reaches_a_verb(self):
        # a pronoun's "thou": the verb "to thou" (dare del tu) is not a pronoun
        self.assertEqual(pivotrank.pivot("thou", "it", "you, thou", "pron"), [])


class Order(Base):
    def test_a_marked_sense_never_first(self):
        w = Word([sense("verb", "to fuck", [("to fuck", ["scopare"])], labels="vulgar", n=0),
                  sense("verb", "to do", [("to do", ["andare"])], n=1)])
        self.counts[("fa", "en", "kar")] = {"fuck": 900, "do": 3}
        pivotrank.order("fa", "it", "kar", w)
        self.assertEqual(w.senses[0]["definition"], "to do")
        self.assertEqual(list(w.senses[0]["eq"]), ["fare"])     # re-pivoted: andare is gone

    def test_the_first_english_item_names_the_sense(self):
        # çok "very, too": degree, never addition; "too" is read in the table that shares the first item's degree
        w = Word([sense("adv", "very, too", [("very", ["molto"]), ("too", ["anche", "pure"])])])
        pivotrank.order("tr", "it", "cok", w)
        got = list(w.senses[0]["eq"])
        self.assertEqual(got[0], "molto")
        self.assertIn("troppo", got)
        self.assertNotIn("anche", got[:2])
        # "too" is a word of two senses read in one: its troppo stands after every word "very" gives
        w.senses[0]["eq"]["estremamente"] = {"text": "estremamente", "proof": [("en-tables", "en:9:0 very", 1, None)]}
        w.senses[0].pop("ranked")
        pivotrank.order("tr", "it", "cok", w)
        got = list(w.senses[0]["eq"])
        self.assertLess(got.index("estremamente"), got.index("troppo"))

    def test_two_english_routes_agree(self):
        # "to make, to create": creare is reached through both, fare through one
        w = Word([sense("verb", "to make, to create", [("to make", ["fare"]), ("to create", ["creare"])])])
        pivotrank.order("fa", "it", "saxt", w)
        self.assertEqual(list(w.senses[0]["eq"])[0], "creare")

    def test_counts_move_a_content_sense_up(self):
        w = Word([sense("verb", "to build", [("to build", ["costruire"])], n=0),
                  sense("verb", "to make", [("to make", ["fare"])], n=1)])
        self.counts[("fa", "en", "saxt")] = {"make": 2000, "build": 3}
        pivotrank.order("fa", "it", "saxt", w)
        self.assertEqual(w.senses[0]["definition"], "to make")
        self.assertTrue(all(s["ranked"] for s in w.senses))

    def test_a_function_word_keeps_the_dictionary_order(self):
        w = Word([sense("prep", "by means of", [("by", ["vicino", "con"])], n=0),
                  sense("adj", "better", [("better", [])], n=1)])
        w.senses[1]["eq"]["meglio"] = {"text": "meglio", "proof": [("corpus", "corpus:fa-it", 1000, 0.7)]}
        self.counts[("fa", "it", "be")] = {"meglio": 1000}
        pivotrank.order("fa", "it", "be", w)
        self.assertEqual(w.senses[0]["pos"], "prep")
        self.assertEqual(list(w.senses[0]["eq"])[0], "con")

    def test_english_forms_count_for_their_sense(self):
        # پیچیدن: "wrapped" 900 is the sense "to wrap", not a word the counts know nothing of
        w = Word([sense("verb", "to wrap", [("to wrap", ["avvolgere"])], n=0),
                  sense("verb", "to turn", [("to turn", ["girare"])], n=1)])
        self.counts[("fa", "en", "pich")] = {"wrapped": 900, "turn": 93}
        pivotrank.order("fa", "it", "pich", w)
        self.assertEqual(w.senses[0]["definition"], "to wrap")

    def test_the_sentences_english_keeps_and_lifts_a_word(self):
        # حدود "neighborhood, vicinity" read in sentences as "around": intorno, never quartiere first
        w = Word([sense("noun", "neighborhood, vicinity", [("neighborhood", ["quartiere", "intorno"])])])
        self.counts[("fa", "en", "hodud")] = {"about": 304, "around": 23}
        pivotrank.order("fa", "it", "hodud", w)
        self.assertEqual(list(w.senses[0]["eq"])[0], "intorno")

    def test_english_on_either_side_is_left_alone(self):
        s = sense("verb", "to do", [("to do", ["andare"])])
        w = Word([s])
        pivotrank.order("fa", "en", "kar", w)
        pivotrank.order("en", "it", "do", w)
        self.assertEqual(list(s["eq"]), ["andare"])
        self.assertNotIn("ranked", s)


if __name__ == "__main__":
    unittest.main()
