#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/glossagree.py: do two words of the learner's language agree in meaning (a0.8.7, the brief's 6.M.3).

Every source is a small one made here: an English dictionary (entries with their senses, forms, translation rows),
an Italian own dictionary's entries, WordNet's synonym table, a sentence model that answers what it is told."""
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import glossagree as A  # noqa: E402
import glossing  # noqa: E402

# headword, pos, senses (one a line), their tags (one a line)
EN = [
    ("glance", "verb", "To look briefly at (something).\nTo cause (light) to gleam.", "transitive\ntransitive"),
    ("look", "verb", "To try to see, to pay attention to with one's eyes.", "intransitive"),
    ("say", "verb", "To pronounce.\nTo tell, either verbally or in writing.", "transitive\ntransitive"),
    ("tell", "verb", "To count, reckon.", "obsolete"),
    ("shout", "noun", "A call-out for an emergency services team.", ""),
    ("cry", "verb", "To shed tears; to weep.", ""),
    ("dog", "noun", "A mammal, Canis familiaris.", ""),
    ("kick", "verb", "To strike with the foot.", ""),
    ("make", "verb", "To create.", ""),
    ("build", "verb", "To make (something) by putting parts together.", ""),
    ("colour", "noun", "Alternative spelling of color", ""),
    ("color", "noun", "The spectral composition of visible light.", ""),
    ("begin", "verb", "To come into existence.", ""),
    ("start", "verb", "To set off.", ""),
    ("weep", "verb", "To cry.", "obsolete"),
    ("summer", "noun", "One of four seasons, traditionally the warmest of the year.", ""),
    ("year", "noun", "The time it takes the Earth to go round the Sun.", ""),
    ("stand", "noun", "The platform on which a witness testifies in court.", ""),
    ("glow", "verb", "To give off light, as a ghostly figure does.", ""),
]
FORMS = [("glanced", "glance", "past"), ("said", "say", "past"), ("shouted", "shout", "past"), ("began", "begin", "past"),
         ("looked", "look", "past"), ("box", "stand", ""), ("witness boxes", "stand", "abbreviation spelling")]
# English headword -> {lang: [words]}
ROWS = {
    "glance": {"it": ["occhiata", "sguardo"], "fr": ["coup d'œil", "regarder"], "de": ["blicken"], "es": ["mirar"]},
    "look": {"it": ["guardare", "sguardo"], "fr": ["regarder"], "de": ["blicken"], "es": ["mirar"]},
    "say": {"it": ["dire"], "fr": ["dire"], "de": ["sagen"]},
    "tell": {"it": ["dire", "raccontare"], "fr": ["dire"], "de": ["erzählen"]},
    "dog": {"it": ["cane"], "fr": ["chien"], "de": ["Hund"]},
    "begin": {"it": ["cominciare"], "fr": ["commencer"]},
    "start": {"it": ["cominciare", "avviare"], "de": ["anfangen"]},
    "watch": {"it": ["guardare", "sguardo"]},
}
SYN = {"begin": ["start"], "start": ["begin"], "say": ["tell"], "tell": ["say"], "away": ["off"], "off": ["away"]}
IT = {
    "occhiata": [{"headword": "occhiata", "pos": "noun", "related": [["syn", "sguardo"]],
                  "senses": [{"definition": "veloce sguardo", "labels": [], "synonyms": []},
                             {"definition": "definizione mancante; se vuoi, aggiungila tu", "labels": []}]}],
    "sguardo": [{"headword": "sguardo", "pos": "noun", "related": [],
                 "senses": [{"definition": "atto del guardare", "labels": [], "synonyms": ["occhiata"]}]}],
    "abitazione": [{"headword": "abitazione", "pos": "noun", "related": [],
                    "senses": [{"definition": "casa dove si risiede", "labels": [], "synonyms": []}]}],
    "casa": [{"headword": "casa", "pos": "noun", "related": [],
              "senses": [{"definition": "edificio", "labels": [], "synonyms": []}]}],
    "cane": [{"headword": "cane", "pos": "noun", "related": [],
              "senses": [{"definition": "mammifero domestico", "labels": [], "synonyms": []}]}],
    "notte": [{"headword": "notte", "pos": "noun", "related": [],
               "senses": [{"definition": "periodo compreso tra il tramonto e l'alba", "labels": [], "synonyms": []}]}],
    "guardava": [{"headword": "guardare", "pos": "verb", "related": [], "senses": []}],
    "sarà": [{"headword": "essere", "pos": "verb", "related": [],
              "senses": [{"definition": "esistere, trovarsi", "labels": [], "synonyms": ["esistere"]}]}],
    "dimora": [{"headword": "dimora", "pos": "noun", "related": [],
                "senses": [{"definition": "abitazione, residenza", "labels": [], "synonyms": []}]}],
}


class Model:
    """A sentence model that gives what the test sets for each pair of texts it is asked about."""
    def __init__(self, scores):
        self.scores = scores
        self.asked = []

    def score(self, pairs):
        self.asked.append(list(pairs))
        return [self.scores.get(tuple(p), 0.0) for p in pairs]


class Base(unittest.TestCase):
    def setUp(self):
        A.clear()
        self.tmp = tempfile.mkdtemp(prefix="glossagree-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        c = sqlite3.connect(os.path.join(self.tmp, "en.db"), check_same_thread=False)
        c.executescript(
            "CREATE TABLE entry (id INTEGER PRIMARY KEY, headword TEXT, pos TEXT, sense TEXT, sense_tags TEXT);"
            "CREATE TABLE form (form TEXT, entry_id INTEGER, note TEXT DEFAULT '');"
            "CREATE TABLE translation (entry_id INTEGER, line INTEGER, heading INTEGER, sense TEXT, lang TEXT, "
            "word TEXT, folded TEXT);")
        for h, pos, sense, tags in EN:
            c.execute("INSERT INTO entry (headword, pos, sense, sense_tags) VALUES (?, ?, ?, ?)", (h, pos, sense, tags))
        for h in ROWS:
            if not c.execute("SELECT 1 FROM entry WHERE headword = ?", (h,)).fetchone():
                c.execute("INSERT INTO entry (headword, pos, sense, sense_tags) VALUES (?, 'verb', '', '')", (h,))
        for f, h, note in FORMS:
            c.execute("INSERT INTO form (form, entry_id, note) VALUES (?, (SELECT id FROM entry WHERE headword = ?), ?)",
                      (f, h, note))
        for h, by in ROWS.items():
            eid = c.execute("SELECT id FROM entry WHERE headword = ?", (h,)).fetchone()[0]
            for lang, ws in by.items():
                for w in ws:
                    c.execute("INSERT INTO translation VALUES (?, 0, 0, '', ?, ?, ?)", (eid, lang, w, w.casefold()))
        c.commit()
        self.c = c
        for p in (patch.object(A, "_en_conn", lambda: self.c),
                  patch.object(A, "_own_entries", lambda gloss, word: IT.get(word, []) if gloss == "it" else []),
                  patch.object(A, "_syn_table", lambda: SYN),
                  patch.object(A, "_stem", lambda w: w)):
            p.start()
            self.addCleanup(p.stop)
        # the matcher's own forms come from the dictionary too: keep its cache from earlier tests out
        glossing._VARS.clear()
        self.addCleanup(A.clear)

    def kinds(self, gloss, word, eqs, **kw):
        return {x["kind"]: x for x in A.agree(gloss, word, eqs, **kw)}


class Same(Base):
    def test_a_form_of_the_equivalent_is_same_by_the_matchers_own_rule(self):
        with patch.object(glossing, "_same", wraps=glossing._same) as same:
            k = self.kinds("en", "looked", ["to look"])
        self.assertIn("same", k)
        self.assertTrue(same.called, "same is the matcher's own _same, called")
        self.assertEqual(k["same"]["with"], "to look")

    def test_another_word_is_not_same(self):
        self.assertNotIn("same", self.kinds("en", "glanced", ["to look"]))


class Defined(Base):
    def test_the_translations_word_defined_by_the_equivalent(self):
        k = self.kinds("en", "glanced", ["to look"])
        self.assertIn("defined", k)
        self.assertIn("glance", k["defined"]["proof"])

    def test_the_equivalent_defined_by_the_translations_word(self):
        # say: "To tell, either verbally or in writing." -- the equivalent "to say", the translation "told"? the
        # other way round: the translation says "say", the lexicon "to tell": tell's own line is obsolete
        self.assertIn("defined", self.kinds("en", "said", ["to tell"]))
        self.assertNotIn("defined", self.kinds("en", "counted", ["to tell"]), "an obsolete sense gives nothing")

    def test_never_through_a_grammar_or_light_word_nor_a_particle(self):
        # build: "To make (something) by putting parts together": make is a light word
        self.assertNotIn("defined", self.kinds("en", "build", ["to make"]))
        # shout: "A call-out for an emergency": "out" of "cry out" is a particle
        self.assertNotIn("defined", self.kinds("en", "shouted", ["to cry out"]))

    def test_a_form_line_gives_nothing(self):
        self.assertNotIn("defined", self.kinds("en", "colour", ["light"]))
        self.assertNotIn("defined", self.kinds("en", "colour", ["color"]), "Alternative spelling of: a form")

    def test_italian_through_its_own_dictionary_placeholders_skipped(self):
        k = self.kinds("it", "occhiata", ["sguardo"])
        self.assertIn("defined", k)
        self.assertIn("veloce sguardo", k["defined"]["proof"])
        self.assertIn("defined", self.kinds("it", "casa", ["abitazione"]))
        self.assertNotIn("defined", self.kinds("it", "cane", ["sguardo"]))

    def test_only_the_head_of_a_definition(self):
        # summer: "One of four seasons, traditionally the warmest of the year": year is not the summer
        self.assertNotIn("defined", self.kinds("en", "summer", ["year"]))
        self.assertEqual(A._en_lemmas("box"), ["box"], "a row of the form table that names no inflection is no lemma")
        self.assertNotIn("defined", self.kinds("en", "box", ["platform"]), "box is not a form of stand")

    def test_by_listed_forms_only(self):
        # glow: "To give off light, as a ghostly figure does": ghost is not ghostly (and is past the head anyway)
        with patch.object(A, "HEAD_WORDS", 99):
            A.clear()
            self.assertNotIn("defined", self.kinds("en", "glow", ["ghost"]))

    def test_a_definition_that_explains_gives_nothing(self):
        # notte: "periodo compreso tra il tramonto e l'alba": night is a period, period is not night
        self.assertNotIn("defined", self.kinds("it", "notte", ["periodo"]))

    def test_a_light_words_form_agrees_by_nothing_but_same(self):
        self.assertEqual(A.agree("it", "sarà", ["esistere"]), [], "sarà is essere's")

    def test_depth_one(self):
        # dimora: "abitazione, residenza"; abitazione: "casa dove ...": casa and dimora are two steps apart
        self.assertNotIn("defined", self.kinds("it", "casa", ["dimora"]))


class Synonym(Base):
    def test_english_wordnet(self):
        k = self.kinds("en", "began", ["to start"])
        self.assertIn("synonym", k)
        self.assertNotIn("synonym", self.kinds("en", "dog", ["to start"]))

    def test_never_a_particle(self):
        self.assertNotIn("synonym", self.kinds("en", "away", ["to stop off"]))

    def test_english_without_the_table_none(self):
        with patch.object(A, "_syn_table", lambda: {}):
            A.clear()
            self.assertNotIn("synonym", self.kinds("en", "began", ["to start"]))

    def test_italian_entry_and_sense_synonyms(self):
        self.assertIn("synonym", self.kinds("it", "occhiata", ["sguardo"]))     # the entry's related syn
        self.assertIn("synonym", self.kinds("it", "sguardo", ["occhiata"]))     # the sense's synonyms
        self.assertNotIn("synonym", self.kinds("it", "cane", ["occhiata"]))


class Shared(Base):
    def test_two_english_words_that_translate_alike_in_two_languages(self):
        k = self.kinds("en", "glanced", ["to look"])      # de blicken, es mirar (it sguardo too)
        self.assertIn("shared", k)
        self.assertNotIn("shared", self.kinds("en", "began", ["to start"]), "cominciare alone: one language")
        self.assertNotIn("shared", self.kinds("en", "dog", ["to look"]))

    def test_multiword_rows_do_not_count(self):
        # glance and look share fr "regarder" (one word) but not "coup d'œil"
        both = A._rows_en("glance") & A._rows_en("look")
        self.assertNotIn(("fr", "coup d'œil"), both)

    def test_another_learner_through_its_rows(self):
        k = self.kinds("it", "occhiata", ["sguardo"])     # sguardo in glance's, look's and watch's rows; occhiata only glance's
        self.assertNotIn("shared", k, "one English headword is not two")
        k = self.kinds("it", "guardare", ["sguardo"])     # look and watch hold both
        self.assertIn("shared", k)
        self.assertIn("look", k["shared"]["proof"])

    def test_another_learner_asks_the_rows_with_the_words_lemmas(self):
        # the rows hold guardare, the translation says guardava: its own dictionary gives the lemma
        k = self.kinds("it", "guardava", ["sguardo"])
        self.assertIn("shared", k)
        self.assertIn("look", k["shared"]["proof"])


class Near(Base):
    def test_absent_with_no_model(self):
        self.assertNotIn("near", self.kinds("en", "glanced", ["to look"]))

    def test_the_bare_words_above_the_learners_threshold_only(self):
        m = Model({("glanced", "look"): A.NEAR["en"] + 0.01})
        k = self.kinds("en", "glanced", ["to look"], model=m)
        self.assertIn("near", k)
        self.assertEqual(m.asked[0], [("glanced", "look")], "the word and the equivalent's content words, alone")
        A.clear()
        m = Model({("glanced", "look"): A.NEAR["en"] - 0.01})
        self.assertNotIn("near", self.kinds("en", "glanced", ["to look"], model=m))

    def test_italian_and_an_unmeasured_language_are_stricter(self):
        m = Model({("occhiata", "sguardo"): 0.7})
        self.assertNotIn("near", self.kinds("it", "occhiata", ["sguardo"], model=m), "0.7 < Italian's 0.85")
        self.assertGreater(A.NEAR["it"], A.NEAR["en"])
        m = Model({("blickte", "blicken"): 0.8})
        self.assertNotIn("near", self.kinds("de", "blickte", ["blicken"], model=m), "unmeasured: the strictest")


class Contract(Base):
    def test_each_kind_answers_alone_and_names_what_proves_it(self):
        for kind in A.KINDS[:-1]:
            got = A.agree("en", "glanced", ["to look"], kinds=(kind,))
            self.assertTrue(all(x["kind"] == kind for x in got))
        for x in A.agree("en", "glanced", ["to look"]):
            self.assertTrue(x["proof"] and x["with"] == "to look")

    def test_nothing_for_nothing(self):
        self.assertEqual(A.agree("en", "", ["to look"]), [])
        self.assertEqual(A.agree("en", "glanced", []), [])
        self.assertEqual(A.agree("en", "the", ["the"]), [], "a grammar word agrees through nothing")

    def test_cached_per_pair(self):
        A.agree("en", "glanced", ["to look"])
        with patch.object(A, "_en_conn", side_effect=AssertionError("asked again")):
            A.agree("en", "glanced", ["to look"])

    def test_a_learners_language_with_no_dictionary_gives_only_same(self):
        with patch.object(A, "_en_conn", lambda: None):
            A.clear()
            self.assertEqual(self.kinds("de", "blickte", ["blicken"]).keys() - {"same"}, set())


if __name__ == "__main__":
    unittest.main()
