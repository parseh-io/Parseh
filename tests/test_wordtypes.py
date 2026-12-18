#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TYPES OF EXERCISE (a0.8.1, lane D, workstream 6): a pair's menu of the exercises it asks, a box per type.

  * an unticked type is never drawn: the word gets the nearest ticked type it can be asked in (wordgen.NEAREST),
    and a word none of them can ask is left out (make() gives None) -- never asked in an unticked type;
  * every type ticked, the draws are the door's own (tests/test_wordgen.py passes unchanged);
  * the last type cannot be unticked (wordstore.set_settings refuses);
  * the choice is the pair's, in its pair.json with the rest of its settings (the `wordpair:` sync unit);
  * how many words a choice leaves out is said before it is kept (wordspage.types_left_out).

    python3 -m unittest tests.test_wordtypes"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import test_wordgen as TG                                       # noqa: E402
import test_wordstore as TW                                     # noqa: E402
import wordgen                                                  # noqa: E402
import wordstore                                                # noqa: E402

PICTURES = ["picture_word", "picture_choice", "picture_name"]
WORDS = ("cane", "gatto", "topo", "cavallo", "pane", "mela", "uva", "banca", "correre")
SCHEDS = (None, TG.LEARNING, TG.MATURE)


def draws(case, cfg, n=200):
    """`n` exercises over the pack's words, both ways round, at every stage."""
    out = []
    i = 0
    while len(out) < n:
        for w in WORDS:
            for sched in SCHEDS:
                for d in ("production", "comprehension"):
                    out.append((w, d, case.make(w, sched, "t%d" % i, cfg=dict(cfg, build_sentence=True),
                                                direction=d)))
        i += 1
    return out


class Draws(TG.Base):
    def test_the_picture_types_unticked_none_is_drawn(self):
        got = draws(self, {"types_off": PICTURES})
        forms = {ex["form"] for _w, _d, ex in got if ex}
        self.assertTrue(forms, "something is drawn")
        self.assertFalse(forms & {7, 8}, "no picture exercise: %s" % sorted(forms))
        # mela and uva have no sentence: their meaning card (form 6) in place of the picture
        self.assertTrue(all(ex and ex["form"] == 6 for w, _d, ex in got if w in ("mela", "uva")))
        # and the door's own draws, every type ticked, do have pictures (the case is not empty)
        self.assertTrue({ex["form"] for _w, _d, ex in draws(self, {}) if ex} & {7, 8})

    def test_one_type_ticked_every_exercise_is_that_type(self):
        for only, form in (("typed", 2), ("bank", 1), ("meaning", 5), ("picture_choice", 8)):
            off = [t for t in wordgen.TYPE_IDS if t != only]
            got = draws(self, {"types_off": off, "full_sentence": False})
            forms = {ex["form"] for _w, _d, ex in got if ex}
            self.assertEqual(forms, {form}, only)
            if only == "picture_choice":
                self.assertTrue(all("Which picture" in ex["markdown"] for _w, _d, ex in got if ex))

    def test_a_word_whose_form_is_unticked_is_still_taught(self):
        # a new word is asked from the bank (form 1); with the bank unticked it is typed in its sentence
        self.assertEqual(self.make("cane", None)["form"], 1)
        ex = self.make("cane", None, cfg={"types_off": ["bank"]})
        self.assertEqual(ex["form"], 2)
        self.assertTrue(ex["sentence_view"]["text"])
        # a learning word asked the other way (form 5) with the meaning unticked: the bank, in its sentence
        ex = self.make("cane", TG.LEARNING, cfg={"types_off": ["meaning"]}, direction="comprehension")
        self.assertEqual(ex["form"], 1)
        # a mature word whose whole sentence and building are off: typed in its sentence
        for i in range(30):
            ex = self.make("cane", TG.MATURE, "m%d" % i, cfg={"build_sentence": False, "full_sentence": False})
            self.assertEqual(ex["form"], 2)

    def test_a_word_no_ticked_type_can_ask_is_left_out(self):
        # mela has no sentence: with only the sentence's types ticked, nothing is made for it
        off = ["word", "word_meaning"] + PICTURES
        self.assertIsNone(self.make("mela", None, cfg={"types_off": off}))
        self.assertIsNotNone(self.make("cane", None, cfg={"types_off": off}))

    def test_every_type_ticked_draws_what_the_door_drew(self):
        # types_off empty is the default: the same draws, number for number
        a = [(w, d, ex and ex["markdown"]) for w, d, ex in draws(self, {})]
        b = [(w, d, ex and ex["markdown"]) for w, d, ex in draws(self, {"types_off": []})]
        self.assertEqual(a, b)

    def test_type_of_names_every_form(self):
        # the ladder's types (a0.8.1 lane F: the match's two are no form of the ladder, and never a nearest one)
        self.assertEqual({wordgen.type_of(*v) for v in wordgen.TYPE_FORMS.values()}, set(wordgen.LADDER_IDS))
        self.assertEqual(set(wordgen.TYPE_IDS), set(wordgen.LADDER_IDS) | set(wordgen.MATCH_TYPES))
        for t in wordgen.LADDER_IDS:
            self.assertEqual(set(wordgen.NEAREST[t]), set(wordgen.LADDER_IDS) - {t}, t)


class Store(TW.Base):
    def test_the_last_type_cannot_be_unticked(self):
        off = [t for t in wordgen.TYPE_IDS if t not in ("build", "whole", "bank")]
        cfg = wordstore.set_settings("it", "en", {"types_off": off, "full_sentence": False})
        self.assertEqual(wordgen.types_off(cfg), set(wordgen.TYPE_IDS) - {"bank"})
        with self.assertRaises(wordstore.WordsError) as e:
            wordstore.set_settings("it", "en", {"types_off": off + ["bank"]})
        self.assertIn("At least one type of exercise stays ticked", str(e.exception))
        self.assertNotIn("bank", wordstore.settings("it", "en")["types_off"], "the refused choice is not kept")
        with self.assertRaises(wordstore.WordsError):
            wordstore.set_settings("it", "en", {"types_off": ["no-such-type"]})

    def test_each_pair_keeps_its_own_choice_in_its_pair_json(self):
        self.assertEqual(wordstore.settings("it", "en")["types_off"], [])
        wordstore.set_settings("it", "en", {"types_off": ["picture_name", "meaning"]})
        wordstore.set_settings("fa", "en", {"types_off": ["typed"]})
        self.assertEqual(wordstore.settings("it", "en")["types_off"], ["meaning", "picture_name"])
        self.assertEqual(wordstore.settings("fa", "en")["types_off"], ["typed"])
        # the file sync carries (unit wordpair:it-en), and a file sync brings is what the pair then uses
        path = os.path.join(wordstore.pair_dir("it", "en"), "pair.json")
        with open(path, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["settings"]["types_off"], ["meaning", "picture_name"])
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"settings": {"types_off": ["bank"]}}, f)
        wordstore._PAIRS.clear() if hasattr(wordstore, "_PAIRS") else None
        self.assertEqual(wordstore.settings("it", "en")["types_off"], ["bank"])

    def test_a_word_with_only_a_sentence_of_your_books_is_not_left_out(self):
        # (a0.8.5, the books-first brief B6 and D 6): his books' chunks (source 3) are asked at every "lowest
        # source", so a word whose only sentence is one of them is asked by the sentence's types at 1 too
        import sqlite3
        import wordpack
        import wordspage
        wordstore.set_settings("it", "en", {"lowest_source": 1})
        off = ["word", "word_meaning"] + PICTURES
        before = wordspage.types_left_out("it", "en", off)["left_out"]
        c = sqlite3.connect(wordpack.path_for("it", "en"))
        c.execute("DELETE FROM sent WHERE key = 'topo' AND source != 3")
        c.commit()
        c.close()
        self.assertEqual(wordspage.types_left_out("it", "en", off)["left_out"], before,
                         "topo, with only a chunk of the learner's video, is still asked")

    def test_a_picture_of_another_meaning_asks_nothing(self):
        # (a0.8.5, pictures by meaning, "For other lanes" 2): a pictogram the build compared and found of no meaning
        # the cards teach (`agree` 0) is not a way to ask the word; one agreeing as written (2) or not compared (-1,
        # NULL) is
        import sqlite3
        import wordpack
        import wordspage
        off = [t for t in wordgen.TYPE_IDS if t not in PICTURES]
        before = wordspage.types_left_out("it", "en", off)["left_out"]
        c = sqlite3.connect(wordpack.path_for("it", "en"))
        cols = {r[1] for r in c.execute("PRAGMA table_info(pict)")}
        if "agree" not in cols:
            c.execute("ALTER TABLE pict ADD COLUMN agree INTEGER")
        if "meant" not in cols:
            c.execute("ALTER TABLE pict ADD COLUMN meant TEXT NOT NULL DEFAULT ''")
        c.execute("UPDATE pict SET agree = -1")
        c.commit()
        self.assertEqual(wordspage.types_left_out("it", "en", off)["left_out"], before, "not compared: asked as before")
        c.execute("UPDATE pict SET agree = 0 WHERE key = 'cane'")
        c.execute("UPDATE pict SET agree = 2 WHERE key = 'gatto'")
        c.commit()
        c.close()
        self.assertEqual(wordspage.types_left_out("it", "en", off)["left_out"], before + 1,
                         "cane, whose only picture is of no meaning it teaches, is left out; gatto's agrees")

    def test_how_many_words_a_choice_leaves_out(self):
        import wordspage
        total = wordspage.types_left_out("it", "en", [])
        self.assertEqual(total["left_out"], 0)
        # only the sentence's types: the words with no sentence (cavallo, lupo, mela, uva, cagnolino ...) are out
        off = ["word", "word_meaning"] + PICTURES
        got = wordspage.types_left_out("it", "en", off)
        self.assertEqual(got["of"], total["of"])
        self.assertGreaterEqual(got["left_out"], 4)
        # only the pictures': every word with no single-name pictogram is out
        pic = wordspage.types_left_out("it", "en", [t for t in wordgen.TYPE_IDS if t not in PICTURES])
        # (lupo's only pictogram is flagged: it is never shown; cavallo's picture names two words, so it is asked
        # by its picture -- "the word for a picture" -- though never in a choice of four)
        c = wordstore._open_pack("it", "en")
        try:
            unpictured = {k for (k,) in c.execute(
                "SELECT key FROM word WHERE key NOT IN (SELECT key FROM pict WHERE (flags & ?) = 0)",
                (wordgen.SENSITIVE,))}
        finally:
            c.close()
        self.assertNotIn("cavallo", unpictured)
        self.assertIn("lupo", unpictured)
        self.assertEqual(pic["left_out"], len(unpictured), pic)


if __name__ == "__main__":
    unittest.main()
