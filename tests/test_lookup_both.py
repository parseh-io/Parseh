# SPDX-License-Identifier: GPL-3.0-or-later
"""The lookup choice in three states and both lookups at hand (a0.8.7, the owner's order of 12-26; lib/lookupboth.py).

dict_lookup:<code> = "established" | "new" | "both" (lib/prefs.py); a value kept as true / false reads as new /
established; none = the language's row.  Where one reading is taken (the glossing engine, the Words builder, a
link), "both" is the row's default, byte for byte; where an answer is shown, the other lookup's is given beside it
(`also`), or on demand with {"lookup": "other"}; a language with no new lookup data gets no `also`."""
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lookup                                                   # noqa: E402
import lookupboth                                               # noqa: E402
import owndict                                                  # noqa: E402
import prefs                                                    # noqa: E402
import resolve                                                  # noqa: E402
from test_owndict import Own                                    # noqa: E402

ZW = "\u200c"
# the test's data: a Persian word the established reader finds as written only, so its plural is found by the
# new lookup's peel alone (two answers that differ), and the word itself (two that agree)
WORD, PLURAL = "کتاب", "کتاب" + ZW + "ها"


def sense(gloss):
    return {"gloss": gloss, "labels": [], "examples": []}


class Base(Own):
    def setUp(self):
        super().setUp()
        import analyzer
        for p in (mock.patch.object(analyzer, "available", return_value=False),
                  mock.patch.object(prefs, "STORE", os.path.join(self.tmp, "prefs.json"))):
            p.start()
            self.addCleanup(p.stop)
        w = owndict.Writer(owndict.path_for("fa.wiktionary"), "fa")
        w.add({"word": WORD, "pos": "noun", "senses": [sense("نوشته.")]})
        w.close({"name": "Wiktionary", "rules": "3", "language": "fa"})

    def choose(self, code, v):
        prefs.set_settings({"dict_lookup:%s" % code: {"v": v}}, "test")

    def heads(self, form):
        return json.dumps(owndict.entries("fa", form), ensure_ascii=False, sort_keys=True, default=str)


class TheChoiceHasThreeStates(Base):
    def test_three_values_kept_and_others_refused(self):
        for v in ("established", "new", "both"):
            self.choose("fa", v)
            self.assertEqual(prefs.lookup_choice("fa"), v)
        self.choose("fa", "maybe")
        self.assertEqual(prefs.lookup_choice("fa"), "both")         # refused: the last kept stays

    def test_none_chosen_is_the_rows_default(self):
        self.assertEqual(prefs.lookup_choice("fa"), "")
        self.assertFalse(resolve.new_lookup("fa"))
        self.assertTrue(resolve.new_lookup("fr"))

    def test_a_value_kept_before_as_true_or_false(self):
        # a store written before the three states: read as new / established, and taken so on a write too
        with open(prefs.STORE, "w") as fh:
            json.dump({"settings": {"dict_lookup:fa": {"v": True, "at": 1}, "dict_lookup:fr": {"v": "false", "at": 1}}},
                      fh)
        self.assertEqual(prefs.lookup_choice("fa"), "new")
        self.assertEqual(prefs.lookup_choice("fr"), "established")
        self.choose("it", "true")
        self.assertEqual(prefs.settings()["dict_lookup:it"]["v"], "new")

    def test_both_takes_the_rows_default_where_one_reading_is_needed(self):
        import analyzer
        for code in ("fa", "fr", "tr"):
            self.choose(code, "both")
        self.assertFalse(resolve.new_lookup("fa"))                  # off by its row
        self.assertTrue(resolve.new_lookup("fr"))                   # on by its row
        self.assertFalse(resolve.new_lookup("tr"))                  # "with analyzer", none here
        with mock.patch.object(analyzer, "available", side_effect=lambda code, *a, **k: code == "tr"):
            self.assertTrue(resolve.new_lookup("tr"))               # "with analyzer", installed

    def test_the_settings_pages_say_the_stored_choice(self):
        import appsettings
        self.choose("fa", "both")
        got = {L["code"]: (L["lookup"], L.get("lookup_choice")) for L in appsettings.levels()["languages"]}
        self.assertEqual(got["fa"], ("established", "both"))
        self.assertEqual(got["ar"], ("established", ""))


class OneReadingIsUnmoved(Base):
    """The engine reads the lookup through owndict.entries (lib/glosslexicon.py, glossline, glossunits) and the
    Words builder through lookup.look_up, both by resolve.new_lookup: the same bytes under each choice as before."""

    def test_old_and_new_are_todays_false_and_true(self):
        for form in (WORD, PLURAL):
            with mock.patch.object(resolve, "OWN_READER", False):
                false = self.heads(form)
            with mock.patch.object(resolve, "OWN_READER", True):
                true = self.heads(form)
            self.choose("fa", "established")
            self.assertEqual(self.heads(form), false)
            self.choose("fa", "new")
            self.assertEqual(self.heads(form), true)
        self.assertNotEqual(false, true)                              # the plural: two answers that differ

    def test_both_is_the_rows_default(self):
        for form in (WORD, PLURAL):
            prefs.set_settings({"dict_lookup:fa": {"v": "established"}}, "test")
            default = self.heads(form)                                # fa's row: off
            look = json.dumps(lookup.look_up("fa", form), ensure_ascii=False, sort_keys=True, default=str)
            self.choose("fa", "both")
            self.assertEqual(self.heads(form), default)
            self.assertEqual(json.dumps(lookup.look_up("fa", form), ensure_ascii=False, sort_keys=True, default=str),
                             look)

    def test_the_ask_of_one_page_is_its_threads_alone(self):
        # a page asking the other lookup never moves a gloss written meanwhile on another thread
        seen = []
        go, done = threading.Event(), threading.Event()

        def other():
            go.wait(5)
            seen.append((resolve.new_lookup("fa"), self.heads(PLURAL)))
            done.set()
        t = threading.Thread(target=other)
        t.start()
        with lookupboth.asked("fa", "new"):
            self.assertTrue(resolve.new_lookup("fa"))
            go.set()
            done.wait(5)
        t.join(5)
        self.assertEqual(seen[0][0], False)
        with mock.patch.object(resolve, "OWN_READER", False):
            self.assertEqual(seen[0][1], self.heads(PLURAL))
        self.assertFalse(resolve.new_lookup("fa"))


class TheAnswerAskedEachWay(Base):
    def run_(self, form):
        return lambda: {"q": form, "words": owndict.entries("fa", form)}

    def ans(self, form, ask=None, code="fa"):
        return lookupboth.answer(code, ask, self.run_(form), lambda a: {"words": a["words"]})

    def test_by_the_choice_alone_nothing_more(self):
        a = self.ans(PLURAL)
        self.assertNotIn("also", a)
        self.assertEqual(a["lookups"]["used"], "established")
        self.assertEqual(a["lookups"]["other_name"], "the new lookup")
        self.assertTrue(a["lookups"]["has"])

    def test_the_other_on_demand_where_they_differ(self):
        a = self.ans(PLURAL, "other")
        self.assertEqual(a["words"], [])
        self.assertEqual((a["also"]["lookup"], a["also"]["same"]), ("new", False))
        self.assertEqual([e["headword"] for e in a["also"]["words"]], [WORD])

    def test_the_same_said_where_they_agree(self):
        a = self.ans(WORD, "other")
        self.assertEqual(a["also"], {"lookup": "new", "name": "the new lookup", "same": True})

    def test_both_chosen_gives_the_default_first_and_the_other_beside(self):
        self.choose("fa", "both")
        a = self.ans(PLURAL)
        self.assertEqual(a["lookups"]["used"], "established")      # fa's row: the established lookup first
        self.assertEqual(a["also"]["lookup"], "new")
        self.assertEqual(self.ans(WORD)["also"]["same"], True)

    def test_one_lookup_asked_by_name(self):
        self.choose("fa", "both")
        a = self.ans(PLURAL, "new")
        self.assertEqual([e["headword"] for e in a["words"]], [WORD])
        self.assertEqual((a["lookups"]["used"], a["lookups"]["other"]), ("new", "established"))
        self.assertNotIn("also", a)

    def test_no_new_lookup_data_no_control(self):
        # English has no lib/lang/en.lookup.json: nothing to compare, whatever is asked or chosen
        self.assertFalse(lookupboth.has_new("en"))
        self.choose("en", "both")
        a = lookupboth.answer("en", "other", lambda: {"q": "x", "words": []}, lambda a: {"words": a["words"]})
        self.assertFalse(a["lookups"]["has"])
        self.assertNotIn("also", a)
        # every other language of the registry has its data, finished or not
        import languages
        self.assertEqual(sorted(c for c in languages.LANGS if not lookupboth.has_new(c)), ["en"])

    def test_the_readers_door_asks_through_the_one_place(self):
        import serve
        h = object.__new__(serve.Handler)
        a = h._lookup_answer("fa", {"text": PLURAL, "lookup": "other"}, "en")
        self.assertIn("lookups", a)
        b = h._lookup_answer("fa", {"text": PLURAL}, "en")
        self.assertNotIn("also", b)
        self.assertEqual(a.get("words"), b.get("words"))

    def test_the_dictionary_doors_search_too(self):
        import dictdoor
        got = dictdoor.SEARCH_PART({"q": "x", "groups": [1], "entries": [], "units": [], "starting": []})
        self.assertEqual(sorted(got), ["entries", "groups", "sentence", "starting", "units"])
        self.assertIsNone(dictdoor.SEARCH_PART({"q": ""}))


if __name__ == "__main__":
    unittest.main()
