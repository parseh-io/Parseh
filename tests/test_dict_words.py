#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The dictionary as the Words door needs it (a0.8.0): a sense's translated
examples and its topic labels kept by lib/getdict.py, on the line of
entry.sense they belong to; lookup.examples / topics / headwords reading
them, and a dictionary built before (no such tables) still answering.

    python3 -m unittest tests.test_dict_words

Records written here in kaikki's shape, through the same convert() a real
build runs; nothing is downloaded.
"""
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import getdict   # noqa: E402
import lookup    # noqa: E402

LONG = "x" * (getdict.EXAMPLE_MAX + 1)

RECORDS = [
    {"word": "cane", "pos": "noun", "forms": [{"form": "cani", "tags": ["plural"]}],
     "senses": [
         {"glosses": ["dog"], "topics": ["zoology", "mammals"],
          "examples": [
              {"text": "Il cane abbaia.", "english": "The dog barks."},
              {"text": "Un cane senza traduzione."},                      # no translation
              {"text": LONG, "english": "too long"},
              {"text": "Il cane dorme.", "translation": "The dog sleeps.", "ref": "a book, 1990"},
              {"text": "Il cane corre.", "english": "The dog runs."},
              {"text": "Il cane mangia.", "english": "The dog eats."}]},  # a fourth: over the cap
         # a sub-sense: its parent's gloss again, then its own -- one new line
         {"glosses": ["dog", "freezing cold (in a phrase)"], "topics": ["weather"],
          "examples": [{"text": "Oggi fa un freddo cane!",
                        "english": "Today is freezing cold!"}]},
         {"glosses": ["hammer (of a gun)"], "topics": ["firearms", "firearms"]}]},
    {"word": "cani", "pos": "noun",
     "senses": [{"form_of": [{"word": "cane"}], "tags": ["form-of", "plural"],
                 "glosses": ["plural of cane"]}]},
]


def build(path, records=RECORDS, code="it"):
    src = path + ".jsonl"
    with open(src, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(dict(r, lang_code=code), ensure_ascii=False) + "\n")
    getdict.convert(src, code, path, say=lambda *a: None)


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="parseh-dict-words-")
        self.patch = patch.object(lookup, "DICT_DIR", self.tmp.name)
        self.patch.start()
        self.db = lookup.path_for("it")

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def cane(self):
        hw = [h for h in lookup.headwords("it", "cane") if h["headword"] == "cane"]
        self.assertEqual(len(hw), 1)
        return hw[0]


class Kept(Case):
    def setUp(self):
        super().setUp()
        build(self.db)

    def test_senses_are_the_lines_the_examples_point_at(self):
        h = self.cane()
        self.assertEqual(h["senses"], ["dog", "freezing cold (in a phrase)", "hammer (of a gun)"])
        self.assertEqual(h["pos"], "noun")
        self.assertEqual(h["note"], "")

    def test_only_translated_short_examples_three_a_sense(self):
        got = [(e["sense"], e["text"], e["trans"], e["ref"])
               for e in lookup.examples("it", self.cane()["entry"])]
        self.assertEqual(got, [
            (0, "Il cane abbaia.", "The dog barks.", ""),
            (0, "Il cane dorme.", "The dog sleeps.", "a book, 1990"),
            (0, "Il cane corre.", "The dog runs.", ""),
            (1, "Oggi fa un freddo cane!", "Today is freezing cold!", "")])

    def test_topics_on_their_lines_once(self):
        got = [(t["sense"], t["topic"]) for t in lookup.topics("it", self.cane()["entry"])]
        self.assertEqual(got, [(0, "zoology"), (0, "mammals"), (1, "weather"), (2, "firearms")])

    def test_a_form_finds_its_headword(self):
        heads = lookup.headwords("it", "cani")
        self.assertIn("cane", [h["headword"] for h in heads])
        self.assertEqual([h for h in heads if h["headword"] == "cane"][0]["note"], "plural")
        self.assertEqual(lookup.headwords("it", "gatto"), [])

    def test_the_count_is_in_meta(self):
        self.assertEqual(lookup.about("it").get("examples"), "4")


class Capped(Case):
    def test_a_sense_cut_by_the_cap_takes_its_examples_with_it(self):
        senses = [{"glosses": ["meaning %d" % i],
                   "examples": [{"text": "Frase %d." % i, "english": "Sentence %d." % i}]}
                  for i in range(15)]
        build(self.db, [{"word": "molto", "pos": "adv", "senses": senses}])
        h = lookup.headwords("it", "molto")[0]
        self.assertEqual(len(h["senses"]), 12)
        got = lookup.examples("it", h["entry"])
        self.assertEqual(len(got), 12)
        for e in got:
            self.assertEqual(h["senses"][e["sense"]].split()[-1], e["text"].split()[-1].rstrip("."))


EN_DOG = [{"word": "dog", "pos": "noun", "lang_code": "en",
           "senses": [{"glosses": ["A mammal of the family Canidae"]},
                      {"glosses": ["A male dog"], "translations": [
                          {"lang": "Chinese Mandarin", "code": "cmn", "sense": "male", "word": "公狗"},
                          {"lang": "Chinese Cantonese", "code": "yue", "sense": "male", "word": "公狗"}]}],
           "translations": [
               {"lang": "Italian", "code": "it", "sense": "animal", "word": "cane", "tags": ["masculine"]},
               {"lang": "Iranian Persian", "code": "fa", "sense": "animal", "word": "سَگ", "roman": "sag"},
               {"lang": "Dari", "code": "fa", "sense": "animal", "word": "سَگ", "roman": "sag"},
               {"lang": "Japanese", "code": "ja", "sense": "animal", "word": "犬", "alt": "いぬ", "roman": "inu"},
               {"lang": "Aasax", "code": "aas", "sense": "animal", "word": "wa-t"},
               {"lang": "Italian", "code": "it", "sense": "male canine", "word": "cane maschio"},
               {"lang": "German", "code": "de", "sense": "animal", "note": "see Hund"}]}]


class Translations(Case):
    """C10: an English entry's translation tables, in Parseh's languages only."""

    def test_the_tables_by_heading_folded_and_only_parsehs_languages(self):
        db = lookup.path_for("en")
        build(db, EN_DOG, code="en")
        eid = lookup.headwords("en", "dog")[0]["entry"]
        got = lookup.translations("en", eid)
        self.assertEqual([(t["line"], t["heading"], t["sense"], t["lang"], t["word"]) for t in got], [
            (-1, 0, "animal", "it", "cane"), (-1, 0, "animal", "fa", "سگ"), (-1, 0, "animal", "ja", "犬"),
            (-1, 0, "animal", "ja", "いぬ"), (-1, 1, "male canine", "it", "cane maschio"),
            (1, 2, "male", "zh", "公狗")])        # a sense's own table on its line; Mandarin's cmn
        self.assertEqual(got[0]["tags"], "masculine")
        self.assertEqual(got[1]["tags"], "Iranian Persian")
        self.assertEqual(got[2]["word"], "犬")
        self.assertEqual(got[1]["roman"], "sag")
        self.assertEqual([t["word"] for t in lookup.translations("en", eid, "it")], ["cane", "cane maschio"])
        c = sqlite3.connect(db)
        # written as Persian is written, without the table's vowel marks (en-AS-THE-TEXT.md G8, a0.8.7)
        self.assertEqual(c.execute("SELECT word FROM translation WHERE lang='fa' AND folded='سگ'").fetchall(),
                         [("سگ",)])
        self.assertEqual(dict(c.execute("SELECT key, value FROM meta"))["translations"], "6")
        # the page a person reads, which a credit links to -- never the data file (meta "url", hundreds of MB)
        meta = dict(c.execute("SELECT key, value FROM meta"))
        self.assertEqual(meta["home"], "https://kaikki.org/dictionary/English/")
        self.assertTrue(meta["url"].endswith(".jsonl"))
        c.close()

    def test_an_older_dictionary_has_none(self):
        db = lookup.path_for("en")
        build(db, EN_DOG, code="en")
        c = sqlite3.connect(db)
        c.execute("DROP TABLE translation")
        c.commit()
        c.close()
        self.assertEqual(lookup.translations("en", 1), [])


EN_GREY = [
    {"word": "gray", "pos": "adj", "senses": [{"glosses": ["Of a color between black and white."]}],
     "forms": [{"form": "grey", "tags": ["alternative"]}, {"form": "graye", "tags": ["misspelling"]}],
     "translations": [{"lang": "Persian", "code": "fa", "sense": "colour", "word": "خاکستری", "roman": "xâkestari"},
                      {"lang": "Italian", "code": "it", "sense": "colour", "word": "grigio"}]},
    {"word": "grey", "pos": "adj", "senses": [{"glosses": ["Commonwealth standard spelling of gray."]}],
     "forms": [{"form": "gray", "tags": ["alternative", "US"]}],
     "translations": [{"lang": "Italian", "code": "it", "sense": "colour", "word": "bigio"}]},
    {"word": "graye", "pos": "adj", "senses": [{"glosses": ["Misspelling of gray."]}]},
    {"word": "gray", "pos": "noun", "senses": [{"glosses": ["The SI unit of absorbed dose."]}],
     "translations": [{"lang": "Persian", "code": "fa", "sense": "unit", "word": "گری"}]},
    # a page that lists a clipping as its form gives the clipping nothing: stop is no spelling of full stop
    {"word": "full stop", "pos": "noun", "senses": [{"glosses": ["The punctuation mark ."]}],
     "forms": [{"form": "stop", "tags": ["alternative"]}],
     "translations": [{"lang": "Turkish", "code": "tr", "sense": "mark", "word": "nokta"}]},
    {"word": "stop", "pos": "noun", "senses": [{"glosses": ["A place where a bus halts."]}]},
    # a head whose rows sit on another entry of its part of speech has rows of its own
    {"word": "cat", "pos": "noun", "senses": [{"glosses": ["A small feline."]}],
     "forms": [{"form": "car", "tags": ["misspelling"]}],
     "translations": [{"lang": "German", "code": "de", "sense": "animal", "word": "Katze"}]},
    {"word": "car", "pos": "noun", "senses": [{"glosses": ["A wheeled vehicle."]}],
     "translations": [{"lang": "German", "code": "de", "sense": "vehicle", "word": "Auto"}]},
    {"word": "car", "pos": "noun", "senses": [{"glosses": ["Misspelling of cat."]}]},
    # the rows belong to the sense that points, not to the whole entry (race, verb: "Obsolete spelling of raze")
    {"word": "raze", "pos": "verb", "senses": [{"glosses": ["To demolish."]}], "forms": [{"form": "race", "tags": ["obsolete", "alternative"]}],
     "translations": [{"lang": "Catalan", "code": "ca", "sense": "demolish", "word": "arrasar"}]},
    {"word": "race", "pos": "verb", "senses": [{"glosses": ["To compete in a race."]},
                                               {"glosses": ["Obsolete spelling of raze."]}]},
]


SU = [
    # es «su» as kaikki writes it: a pointer sense (alt_of suyo) and a sub-sense repeating the pointer's gloss
    {"word": "su", "pos": "det", "senses": [
        {"glosses": ["apocopic form of suyo"], "alt_of": [{"word": "suyo"}], "tags": ["abbreviation", "alt-of", "apocopic"]},
        {"glosses": ["apocopic form of suyo", "used to express an approximate number: about, approximately"],
         "examples": [{"text": "Tendrá su treinta años.", "english": "He must be about thirty."}]}]},
    {"word": "suyo", "pos": "det", "senses": [{"glosses": ["his, hers, its"]}, {"glosses": ["theirs, their"]}]},
    {"word": "suyo", "pos": "pron", "senses": [{"glosses": ["his, hers, its (standing alone)"]}]},
    {"word": "gafas", "pos": "noun", "senses": [
        {"glosses": ["plural of gafa"], "form_of": [{"word": "gafa"}], "tags": ["form-of", "plural"]},
        {"glosses": ["glasses, spectacles"]}]},
    {"word": "gafa", "pos": "noun", "senses": [{"glosses": ["hook"]}]},
    {"word": "tus", "pos": "det", "senses": [{"glosses": ["plural of tu"], "form_of": [{"word": "tu"}], "tags": ["form-of", "plural"]}]},
]


class PointerAmongMeanings(Case):
    """es «su» (diag-a, L-ES-SU-SENSE): one sense, "apocopic form of suyo ... about", so «en su seno» read "in about
    her bosom". A pointer among a page's meanings stands in its place for its target's meanings (same part of
    speech), and a sub-sense never repeats the pointer's gloss as a meaning; a page of pointers only has no entry."""
    def setUp(self):
        super().setUp()
        self.db = lookup.path_for("es")
        build(self.db, SU, code="es")
        self.c = sqlite3.connect(self.db)

    def tearDown(self):
        self.c.close()
        super().tearDown()

    def test_the_target_meanings_in_the_pointer_place(self):
        sense, tags = self.c.execute("SELECT sense, sense_tags FROM entry WHERE headword = 'su'").fetchone()
        self.assertEqual(sense.split("\n"), ["his, hers, its", "theirs, their",
                                             "used to express an approximate number: about, approximately"])
        self.assertEqual([("of:suyo" in t.split(",")) for t in tags.split("\n")], [True, True, False])

    def test_an_inflection_brings_no_meaning_of_its_lemma(self):
        self.assertEqual(self.c.execute("SELECT sense FROM entry WHERE headword = 'gafas'").fetchone()[0],
                         "glasses, spectacles")

    def test_the_example_stays_on_its_sense(self):
        eid = self.c.execute("SELECT id FROM entry WHERE headword = 'su'").fetchone()[0]
        self.assertEqual(self.c.execute("SELECT sense, text FROM example WHERE entry_id = ?", (eid,)).fetchall(),
                         [(2, "Tendrá su treinta años.")])

    def test_the_pointer_row_and_a_pointer_page(self):
        self.assertIn("suyo", [h["headword"] for h in lookup.headwords("es", "su")])
        self.assertEqual(self.c.execute("SELECT count(*) FROM entry WHERE headword = 'tus'").fetchone()[0], 0)
        self.assertFalse(any("\x00" in (s or "") for (s,) in self.c.execute("SELECT sense FROM entry")))

class Spelling(Case):
    """A head the dictionary files as another spelling of a head takes that head's rows in a learner's language
    it has none of its own in (en-fa chunk 51: grey had no Persian row, gray has خاکستری)."""

    def rows(self, head, lang):
        db = lookup.path_for("en")
        c = sqlite3.connect(db)
        got = c.execute("SELECT t.word, t.tags FROM translation t JOIN entry e ON e.id = t.entry_id "
                        "WHERE e.headword = ? AND t.lang = ? ORDER BY t.rowid", (head, lang)).fetchall()
        c.close()
        return got

    def test_grey_takes_grays_persian_with_its_part_of_speech(self):
        build(lookup.path_for("en"), EN_GREY, code="en")
        self.assertEqual(self.rows("grey", "fa"), [("خاکستری", "spelling of gray")])   # the adjective's, not the unit's

    def test_its_own_rows_first_and_alone(self):
        build(lookup.path_for("en"), EN_GREY, code="en")
        self.assertEqual(self.rows("grey", "it"), [("bigio", "")])

    def test_a_misspelling_says_so(self):
        build(lookup.path_for("en"), EN_GREY, code="en")
        self.assertEqual(self.rows("graye", "fa"), [("خاکستری", "misspelling of gray")])

    def test_the_head_must_say_it_is_a_spelling(self):
        build(lookup.path_for("en"), EN_GREY, code="en")
        self.assertEqual(self.rows("stop", "tr"), [])

    def test_rows_on_another_entry_of_the_head_are_its_own(self):
        build(lookup.path_for("en"), EN_GREY, code="en")
        self.assertEqual(self.rows("car", "de"), [("Auto", "")])

    def test_on_the_line_that_points(self):
        build(lookup.path_for("en"), EN_GREY, code="en")
        c = sqlite3.connect(lookup.path_for("en"))
        got = c.execute("SELECT t.line, t.word, t.tags FROM translation t JOIN entry e ON e.id = t.entry_id "
                        "WHERE e.headword = 'race' AND t.lang = 'ca'").fetchall()
        c.close()
        self.assertEqual(got, [(1, "arrasar", "obsolete form of raze")])

    def test_counted_in_meta(self):
        build(lookup.path_for("en"), EN_GREY, code="en")
        c = sqlite3.connect(lookup.path_for("en"))
        self.assertEqual(dict(c.execute("SELECT key, value FROM meta"))["spelling_rows"], "4")
        c.close()


class Pages(Case):
    """What a page of Wiktionary is filed under (3.6 and 4.2 of the Words improvements brief)."""

    def test_a_subpage_is_its_pages_word(self):
        # English Wiktionary's "i" is split into subpages; Catalan's i ("and") was the headword
        # `i/languages A to L`.  A slash in a word of its own stays
        build(self.db, [{"word": "i/languages A to L", "pos": "conj", "senses": [{"glosses": ["and"]}]},
                        {"word": "e/o", "pos": "conj", "senses": [{"glosses": ["and/or"]}]}], code="it")
        c = sqlite3.connect(self.db)
        self.assertEqual(sorted(r[0] for r in c.execute("SELECT headword FROM entry")), ["e/o", "i"])
        self.assertNotIn("i/languages a to l", [r[0] for r in c.execute("SELECT form FROM form")])
        c.close()
        self.assertEqual(lookup.headwords("it", "i")[0]["senses"], ["and"])

    def test_a_translations_subpage_is_joined_to_its_word(self):
        # 4.2: English Wiktionary keeps the biggest tables on "water/translations"; the reader files them
        # under water, where the pack reads its word's tables
        db = lookup.path_for("en")
        build(db, [{"word": "water", "pos": "noun", "senses": [{"glosses": ["A clear liquid"]}]},
                   {"word": "water/translations", "pos": "noun", "senses": [{"glosses": ["A clear liquid"]}],
                    "translations": [{"lang": "Italian", "code": "it", "sense": "liquid", "word": "acqua"},
                                     {"lang": "Persian", "code": "fa", "sense": "liquid", "word": "آب"}]}],
              code="en")
        heads = lookup.headwords("en", "water")
        self.assertTrue(heads)
        self.assertEqual({h["headword"] for h in heads}, {"water"})
        got = [(t["lang"], t["word"]) for h in heads for t in lookup.translations("en", h["entry"])]
        self.assertEqual(sorted(got), [("fa", "آب"), ("it", "acqua")])
        c = sqlite3.connect(db)
        self.assertFalse(c.execute("SELECT 1 FROM entry WHERE headword LIKE '%/%'").fetchall())
        c.close()

    def test_a_row_filed_under_a_region_is_its_languages(self):
        # "he" and "and" have their Persian rows only under "Iranian Persian" (fa-ira); Classical Persian
        # (fa-cls) and Dari (prs, a code of its own) stay out
        db = lookup.path_for("en")
        build(db, [{"word": "he", "pos": "pron", "senses": [{"glosses": ["A male person"]}],
                    "translations": [
                        {"lang": "Iranian Persian", "code": "fa-ira", "sense": "he", "word": "او", "roman": "u"},
                        {"lang": "Persian", "code": "fa-cls", "sense": "he", "word": "وی"},
                        {"lang": "Dari", "code": "prs", "sense": "he", "word": "او"},
                        {"lang": "Austrian German", "code": "de-AT", "sense": "he", "word": "er"}]}], code="en")
        got = lookup.translations("en", lookup.headwords("en", "he")[0]["entry"])
        self.assertEqual([(t["lang"], t["word"], t["tags"]) for t in got],
                         [("fa", "او", "Iranian Persian"), ("de", "er", "Austrian German")])


class Older(Case):
    """A dictionary built before a0.8.0: no example or topic table."""

    def test_it_answers_empty(self):
        build(self.db)
        c = sqlite3.connect(self.db)
        c.execute("DROP TABLE example")
        c.execute("DROP TABLE topic")
        c.commit()
        c.close()
        eid = self.cane()["entry"]
        self.assertEqual(lookup.examples("it", eid), [])
        self.assertEqual(lookup.topics("it", eid), [])
        self.assertTrue(lookup.look_up("it", "cane"), "and it still looks words up")

    def test_no_dictionary_at_all(self):
        self.assertEqual(lookup.examples("it", 1), [])
        self.assertEqual(lookup.topics("it", 1), [])
        self.assertEqual(lookup.headwords("it", "cane"), [])


if __name__ == "__main__":
    unittest.main()
