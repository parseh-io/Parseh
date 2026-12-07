#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.1, workstreams 8 and 9 (lane E): the Words door's pair is never one language twice and never a dead end;
its topics come everyday first, a sensitive kind never among the first, at read time.

    python3 -m unittest tests.test_words_pair_topics

The pages themselves are driven by tests/words_pair_topics.mjs; the sync of a same-language pair by
tests/test_sync_words.py (test_a_pair_of_one_language_twice_is_neither_taken_nor_sent)."""
import json
import os
import sys
import unittest
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import test_wordstore as TW                                    # noqa: E402  (lib/ on the path, the temp tree)
import words_pair_harness as H                                 # noqa: E402
import syncunits                                               # noqa: E402
import topicorder                                              # noqa: E402
import wordspage                                               # noqa: E402
import wordstore                                               # noqa: E402

NOW = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)


class Refused(TW.Base):
    """8.3: a pair that cannot be is refused where it is read, in words; nothing is stored of it."""

    def test_one_language_twice_and_a_language_removed_are_refused_in_words(self):
        self.assertIn("English cannot be learned with its meanings shown in English", wordspage.refusal("en-en"))
        self.assertIn("Arabic cannot be learned", wordspage.refusal("ar.egy-ar"))
        self.assertIn("no language with the code “xx”", wordspage.refusal("xx-en"))
        self.assertIsNone(wordspage.refusal("it-en"))
        self.assertIsNone(wordspage.refusal("ar.egy-en"))
        for name in ("en-en", "xx-en", "ar.egy-ar"):
            with self.assertRaises(wordspage.PageError):
                wordspage.parse_pair(name)
            self.assertFalse(wordstore.pair_ok(name), name)
        self.assertFalse(syncunits.word_pair_ok("en-en") or syncunits.word_pair_ok("ar.egy-ar"))
        # the sync does not ask the registry: a language this Parseh lacks still travels between two that have it
        self.assertTrue(syncunits.word_pair_ok("xx-en"))
        self.assertTrue(wordstore.pair_ok("it-en") and syncunits.word_pair_ok("it-en"))

    def test_the_refusal_is_the_doors_page_with_its_line(self):
        page = wordspage.door_page(wordspage.refusal("en-en"), "en")
        self.assertIn('data-words-page="door" data-why="English cannot be learned', page)
        self.assertIn('data-want="en"', page)
        self.assertIn('id="langs-json"', page, "the chooser can be drawn even when the overview cannot be had")

    def test_the_door_never_offers_a_language_in_itself(self):
        # an English book glossed in English (a monolingual reader): the door once sent English to /words/en-en/
        os.makedirs(os.path.join(wordstore.WORDS_DIR, "en-en", "schedule"))
        os.makedirs(os.path.join(wordstore.WORDS_DIR, "xx-en", "schedule"))
        with open(os.path.join(wordstore.WORDS_DIR, "en-en", "pair.json"), "w") as f:
            f.write('{"settings": {"new_per_day": 7}}')
        with self.assertRaises(KeyError):
            wordspage.languages.get("xx")
        out = wordspage.overview({"en": "en", "fa": "en"}, NOW)
        by = {L["code"]: L for L in out["languages"]}
        for L in out["languages"]:
            self.assertNotEqual(L["glossed"], L["code"], L["code"])
            self.assertEqual([p["pair"] for p in L["pairs"] if p["gloss"] == p["code"].split(".")[0]
                              or p["code"] not in wordspage.languages.LANGS], [], L["code"])
        self.assertEqual(by["en"]["glossed"], "it")
        self.assertNotIn("xx-en", [p["pair"] for p in by["fa"]["pairs"]], "a removed language is not Persian's")
        self.assertNotIn("en-en", wordstore.hub_stats(NOW)["by_pair"])
        with open(os.path.join(wordstore.WORDS_DIR, "en-en", "pair.json")) as f:
            self.assertEqual(f.read(), '{"settings": {"new_per_day": 7}}', "left as it was")
        self.assertEqual(wordspage.first_gloss("en", "en"), "it")
        self.assertEqual(wordspage.first_gloss("en", "en", ["en-it"]), "it")
        self.assertEqual(wordspage.first_gloss("en", "en", ["en-fa"]), "fa")
        self.assertEqual(wordspage.first_gloss("fa", "it"), "it")
        self.assertEqual(wordspage.first_gloss("fa", None), "en")

    def test_the_chooser_offers_every_other_language_with_its_state(self):
        got = wordspage.pair_choices("it")
        codes = [G["code"] for G in got["glosses"]]
        self.assertNotIn("it", codes)
        self.assertEqual(len(codes), len(wordspage.languages.LANGS) - 1)
        by = {G["code"]: G for G in got["glosses"]}
        self.assertEqual(by["en"]["state"], "pack")                    # the Italian fixture pack
        self.assertEqual(by["de"]["state"], "get")
        self.assertTrue(all(G["state"] in wordspage.PAIR_STATES and G["say"] for G in got["glosses"]))
        dialect = {G["code"]: G for G in wordspage.pair_choices("ar.gulf")["glosses"]}
        self.assertEqual(dialect["it"]["state"], "none", "no sentences exist for a dialect glossed in Italian")
        with self.assertRaises(wordspage.PageError):
            wordspage.pair_choices("xx")

    def test_on_a_device_the_chooser_says_where_a_pack_comes_from(self):
        from unittest import mock
        import syncpacks
        offered = lambda code, gloss: [{"name": "the office", "size": 1}] if gloss == "fa" else []
        with mock.patch.object(wordspage, "device", return_value=True), \
                mock.patch.object(syncpacks, "offers", side_effect=offered):
            by = {G["code"]: G for G in wordspage.pair_choices("it")["glosses"]}
        self.assertEqual((by["en"]["state"], by["fa"]["state"], by["de"]["state"]), ("pack", "offered", "computer"))
        self.assertEqual(by["fa"]["say"], "a pack on the office")


class Order(unittest.TestCase):
    """9.2: one rule for every language, at read time."""

    def test_everyday_first_by_turns_then_own_then_by_commonness_then_sensitive(self):
        rows = [{"topic": t, "name": t} for t in ("Islam", "accessories", "act", "food", "fruit", "family", "war",
                                                   "book:x", "anatomy", "color", "vulgar", "astronomy",
                                                   "basic concepts", "core vocabulary-time", "noun.body")]
        common = {"Islam": 1, "act": 50, "astronomy": 10, "war": 5, "anatomy": 2}
        got = [r["topic"] for r in topicorder.order(rows, common)]
        self.assertEqual(got[:5], ["basic concepts", "food", "family", "noun.body", "color"])
        self.assertLess(got.index("food"), got.index("fruit"))
        self.assertLess(got.index("book:x"), got.index("astronomy"))
        self.assertLess(got.index("astronomy"), got.index("act"), "the commoner words first, not the larger topic")
        self.assertEqual(set(got[-4:]), {"Islam", "war", "anatomy", "vulgar"})
        self.assertEqual(sorted(got), sorted(r["topic"] for r in rows), "nothing hidden")
        self.assertEqual(topicorder.sensitive_kind("Roman-Catholicism"), "religion")
        self.assertEqual(topicorder.sensitive_kind("religious act"), "religion")
        self.assertIsNone(topicorder.everyday_place("Islam"))


class Pack(TW.Base):
    """The order on a fixture pack whose largest topic is a religion: 9.2's "Done looks like"."""
    pair = ("es", "en")
    builder = staticmethod(H.spanish)

    def test_a_sensitive_topic_the_largest_is_never_among_the_first(self):
        tp = wordstore.topics("es", "en", NOW)
        names = [t["name"] for t in tp["topics"]]
        self.assertEqual(max(tp["topics"], key=lambda t: t["words"])["topic"], "Islam")
        self.assertEqual(names[:4], ["food", "family", "animal", "verb.motion"])
        self.assertEqual(names[4], "Cien años de soledad", "a book's own topic, by its title, after the everyday ones")
        self.assertEqual(names[-3:], ["heraldry", "Islam", "war"], "sensitive last, the commoner words first")
        islam = [t for t in tp["topics"] if t["topic"] == "Islam"][0]
        self.assertEqual(islam["sources"], ["wiktionary"])
        r = wordstore.next("es", "en", {"topic": "Islam"}, NOW)
        self.assertEqual(r["state"], "ok")
        self.assertTrue(r["unit"].startswith("islam"), r["unit"])


if __name__ == "__main__":
    unittest.main()
