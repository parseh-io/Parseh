#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A LEVEL INSIDE A TOPIC; A BOOK'S OR A VIDEO'S SENTENCES AS THE QUESTIONS (a0.8.1, lane F, workstream 10).

  * levels ticked several at once ("1,3"), with a topic or without: only those words are asked;
  * a topic says its words per level (the checkboxes' counts);
  * a video's topic asks its words with the video's own chunks first where they have some; asked "only sentences from
    this video", only with them, and the words with none there are counted, not asked;
  * the builder keeps a chunk of the shelf among a word's sentences where it holds the word, even when Tatoeba fills
    the word's places (measured: tests/test_wordfilter.py Builder).

    python3 -m unittest tests.test_wordfilter"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
import test_wordpack as TWP                                     # noqa: E402
import test_wordstore as TW                                     # noqa: E402
import words_f_fixture as FF                                    # noqa: E402
import wordspage                                                # noqa: E402
import wordstore                                                # noqa: E402

FOOD = {FF.word_of(i) for i in list(range(1, 9)) + list(range(13, 21)) + list(range(25, 31))}
VIDEO = {FF.word_of(i) for i in list(range(1, 5)) + list(range(13, 25)) + list(range(25, 33))}
WITH_CHUNK = {FF.word_of(i) for i in list(range(1, 5)) + list(range(13, 19)) + list(range(25, 29))}
LEVEL = {FF.word_of(i): 1 + (i - 1) // 12 for i in range(1, 37)}


class Base(TW.Base):
    pair = ("es", "en")
    builder = staticmethod(FF.spanish)

    def asked(self, query):
        """Every word the study page would ask with this filter (its query, as the page sends it): new words one after
        another, each skipped once shown, until nothing is left; with each exercise."""
        flt = wordspage._filter_of(query)
        wordstore.set_settings("es", "en", {"new_per_day": 100})
        out, skip = {}, []
        for _ in range(60):
            r = wordstore.next("es", "en", flt, now=TW.T0, skip=skip)
            if r["state"] != "ok":
                return out, r
            out[r["unit"]] = r
            skip.append(r["unit"])
        self.fail("never done")


class Levels(Base):
    def test_levels_ticked_several_at_once(self):
        self.assertEqual(wordspage._filter_of({"levels": "1,3"}), {"levels": [1, 3]})
        self.assertEqual(wordspage._filter_of({"levels": [3, 1]}), {"levels": [1, 3]})
        self.assertEqual(wordspage._filter_of({"levels": "2-3"}), {"levels": [2, 3]})
        got, _r = self.asked({"levels": "1,3"})
        self.assertEqual(set(got), {w for w, lv in LEVEL.items() if lv in (1, 3)})

    def test_a_topic_and_two_levels(self):
        got, _r = self.asked({"levels": "2,3", "topic": "food"})
        self.assertEqual(set(got), {w for w in FOOD if LEVEL[w] in (2, 3)})
        said = dict(_r.get("filter"))
        # a0.8.5 (point 5): the crossing's count is said with it, every word of the crossing counted
        self.assertEqual(said.pop("count")["words"], len({w for w in FOOD if LEVEL[w] in (2, 3)}))
        self.assertEqual(said, {"topic": "food", "name": "food", "levels": [2, 3]})

    def test_a_topic_says_its_words_per_level(self):
        rows = {t["topic"]: t for t in wordstore.topics("es", "en")["topics"]}
        self.assertEqual(rows["food"]["levels"], [{"level": 1, "words": 8}, {"level": 2, "words": 8},
                                                  {"level": 3, "words": 6}])
        self.assertEqual(rows["video:v1"]["levels"], [{"level": 1, "words": 4}, {"level": 2, "words": 12},
                                                      {"level": 3, "words": 8}])
        self.assertTrue(rows["video:v1"]["shelf"])
        self.assertNotIn("shelf", rows["food"])


class Shelf(Base):
    def test_the_videos_own_sentences_first(self):
        got, _r = self.asked({"topic": "video:v1"})
        self.assertEqual(set(got), VIDEO)
        for w, r in got.items():
            ref = r["exercise"]["sentence"] or ""
            if w in WITH_CHUNK:
                self.assertTrue(ref.startswith("chunk:v1:"), (w, ref))
            else:
                self.assertFalse(ref.startswith("chunk:"), (w, ref))

    def test_only_sentences_from_this_video(self):
        got, r = self.asked({"topic": "video:v1", "only": "1"})
        self.assertEqual(set(got), WITH_CHUNK)
        self.assertTrue(all((x["exercise"]["sentence"] or "").startswith("chunk:v1:") for x in got.values()))
        self.assertEqual(r["filter"]["only"], {"words": 24, "without": 10})
        # with a level ticked, the count is that level's
        _got, r = self.asked({"topic": "video:v1", "only": "1", "levels": "1"})
        self.assertEqual(r["filter"]["only"], {"words": 4, "without": 0})
        self.assertEqual(set(_got), {w for w in WITH_CHUNK if LEVEL[w] == 1})


# THE DECK (lib/wordown.py since a0.8.11, the builder before): a video on the shelf whose chunks hold words Tatoeba already fills (cane: seven pairs, all "dog") and
# words it does not (gatto: two pairs).  Before, a chunk took a place only where Tatoeba left one
CANE = [("Il cane di mio fratello dorme sempre in giardino.", "My brother's dog always sleeps in the garden."),
        ("Il nostro cane abbaia ogni sera alla luna.", "Our dog barks at the moon every evening."),
        ("Questo cane è molto buono con i bambini piccoli.", "This dog is very good with small children."),
        ("Il cane della vicina corre veloce nel parco.", "The neighbour's dog runs fast in the park."),
        ("Ho visto un cane nero davanti alla scuola.", "I saw a black dog in front of the school."),
        ("Il mio cane mangia la carne ogni mattina.", "My dog eats meat every morning."),
        ("Quel cane bianco ha paura del gatto grigio.", "That white dog is afraid of the grey cat.")]
GATTO = [("Il gatto dorme tutto il giorno sul divano.", "The cat sleeps all day on the sofa."),
         ("Mia nonna ha un gatto molto vecchio e pigro.", "My grandmother has a very old and lazy cat.")]
SEGMENTS = [{"start": 0, "chunks": [{"fa": "Il cane del film salta sopra il muro alto.",
                                     "en": "The dog in the film jumps over the high wall."}]},
            {"start": 5, "chunks": [{"fa": "Il gatto del film guarda la pioggia dalla finestra.",
                                     "en": "The cat in the film watches the rain from the window."}]}]


class Builder(TWP.Tree):
    def build_with_video(self):
        self.corpus("it", "en", CANE + GATTO + TWP.FILLER_IT)
        self.dictionary("it", TWP.ITALIAN_DICT + [(20, "gatto", "noun", "cat", ["gatti"])])
        d = os.path.join(self.dirs["videos"], "italian", "v1")
        os.makedirs(d)
        with open(os.path.join(d, "video.json"), "w", encoding="utf-8") as f:
            json.dump({"id": "v1", "title": "Un film", "language": "it", "gloss": "en"}, f)
        with open(os.path.join(d, "annotations.json"), "w", encoding="utf-8") as f:
            json.dump({"video": "v1", "segments": SEGMENTS}, f)
        return self.joined("it", "en")

    def test_a_chunk_of_the_shelf_is_kept_where_it_holds_the_word(self):
        c = self.build_with_video()
        topic = {r[0] for r in c.execute("SELECT key FROM topic WHERE topic = 'video:v1'")}
        self.assertTrue({"cane", "gatto"} <= topic)
        with_chunk = {r[0] for r in c.execute("SELECT DISTINCT key FROM sent WHERE ref LIKE 'chunk:v1:%'")}
        # the measure the brief asks for: of the video's words, those with a chunk of it among their sentences
        self.assertEqual(with_chunk & {"cane", "gatto"}, {"cane", "gatto"},
                         "cane (Tatoeba fills it) keeps the video's chunk too")
        cane = [r[0] for r in c.execute("SELECT source FROM sent WHERE key = 'cane' ORDER BY id")]
        self.assertLessEqual(len(cane), 5 + 1)           # the cap held: one place of the word's, not one more


if __name__ == "__main__":
    unittest.main()
