# SPDX-License-Identifier: GPL-3.0-or-later
"""The lookup choice in three states and both lookups at hand (a0.8.7, the owner's order of 12-26; lib/lookupboth.py).

dict_lookup:<code> = "established" | "new" | "both" (lib/prefs.py); a value kept as true / false reads as new /
established; none = the language's row.  Where one reading is taken (the glossing engine, the Words builder, a
link), "both" is the row's default, byte for byte; where an answer is shown, the other lookup's is given beside it
(`also`), or on demand with {"lookup": "other"}; a language with no new lookup data gets no `also`."""
import json
import pathlib
import os
import shutil
import tempfile
import threading
import unittest
from unittest import mock

import lookup                                                   # noqa: E402
import lookupboth                                               # noqa: E402
import owndict                                                  # noqa: E402
import prefs                                                    # noqa: E402
import resolve                                                  # noqa: E402
from test_owndict import Own                                    # noqa: E402
import smallparts                                                # noqa: E402

smallparts.show()      # the dictionaries, analyses and models of tests/small: the same on every computer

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


import installed                                                 # noqa: E402

REAL_DICT = installed.folder("dict")        # real entries, those of tests/small
FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "books")
ROW_ON = ("fr", "ca", "it", "de", "tr")


def fixture_chunks(code):
    """Every chunk's text of the language's fixture book, mini-<code> (development text in the repository; other
    books beside it, such as names-<code>, are left out)."""
    import glob
    import re
    folder = glob.glob(os.path.join(FIXTURES, "*", "mini-" + code))
    out = []
    for f in sorted(glob.glob(os.path.join(folder[0], "*.tex"))) if folder else ():
        out += [c for c in re.findall(r"\\ch\{[^}]*\}\{([^}]*)\}", pathlib.Path(f).read_text(encoding="utf-8")) if c.strip()]
    return out


class FixtureBooks(unittest.TestCase):
    def test_the_fixture_book_whatever_order_the_folders_come_in(self):
        # glob's order is the file system's: another book beside the language's (names-<code>) must never be read
        import glob
        want = {c: fixture_chunks(c) for c in ROW_ON + ("fa",)}
        real = glob.glob
        with mock.patch.object(glob, "glob", side_effect=lambda *a, **k: sorted(real(*a, **k), reverse=True)):
            for c, chunks in want.items():
                self.assertGreater(len(chunks), 5, c)
                self.assertEqual(fixture_chunks(c), chunks, c)


class AChunkInItsSentence(unittest.TestCase):
    """The Persian fixture's first paragraph, asked as a reader's page asks it (tests/dictlink_app_frame.mjs reads the
    same entries out of tests/small, where these questions keep them)."""
    def test_a_compound_written_apart_is_offered_on_each_of_its_words(self):
        import lookupunits
        chunks = ["هیچ جایِ دُنیا", "تَروُ خُشک را", "مِثلِ ایران با هَم", "نِمی سوزانَند."]
        sentence, seen = " ".join(chunks), {}
        for text in chunks:
            r = lookup.look_up("fa", text)
            lookup.in_context("fa", r, text, sentence)
            lookupunits.apply("fa", r, text, sentence)
            seen.update({w["word"]: [(c["head"], c["pieces"]) for c in w.get("compounds", ())] for w in r["words"]})
        whole = [("هیچ" + ZW + "جا", [[0, 3], [4, 4]])]
        self.assertEqual((seen["هیچ"], seen["جایِ"], seen["دُنیا"]), (whole, whole, []))


class APagesSingleWord(unittest.TestCase):
    """The owner's ruling of 12-26 ("Look at it now"): the single-word answer of a page (lookup._resolve within
    lookupboth.panel) takes the lookup chosen; the engine and the builder (no panel) never move."""

    def setUp(self):
        import analyzer
        self.tmp = tempfile.mkdtemp(prefix="lookupboth-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for p in (mock.patch.object(lookup, "DICT_DIR", REAL_DICT),
                  mock.patch.object(analyzer, "available", return_value=False),
                  mock.patch.object(prefs, "STORE", os.path.join(self.tmp, "prefs.json"))):
            p.start()
            self.addCleanup(p.stop)

    def choose(self, code, v):
        prefs.set_settings({"dict_lookup:%s" % code: {"v": v}}, "test")

    def differing(self):
        # the first fixture chunk whose single words the two lookups answer otherwise
        for code in ROW_ON + ("fa",):
            for text in fixture_chunks(code):
                got = []
                for way in ("established", "new"):
                    with lookupboth.panel(), lookupboth.asked(code, way):
                        got.append(lookupboth.words_found(lookup.look_up(code, text, whole=True)))
                if got[0] != got[1]:
                    return code, text
        self.fail("no fixture chunk is answered otherwise")

    def dump(self, r):
        return json.dumps(r, ensure_ascii=False, sort_keys=True, default=str)

    def test_established_is_todays_answer_byte_for_byte_over_the_fixtures(self):
        n = 0
        for code in ROW_ON + ("fa",):
            for text in fixture_chunks(code):
                today = self.dump(lookup.look_up(code, text, whole=True))
                # (a page is also given the word without an ending it may carry: test_lookup_and_the_word.py)
                with lookupboth.panel(), lookupboth.asked(code, "established"), \
                        mock.patch.object(lookup, "_and_the_word", lambda _c, one, _L: one):
                    self.assertEqual(self.dump(lookup.look_up(code, text, whole=True)), today, (code, text))
                n += 1
        self.assertGreater(n, 300)

    def test_new_answers_through_the_new_lookup(self):
        # over the fixtures, some single words are answered otherwise by the new lookup; each such answer
        # holds exactly the entries the new lookup finds, in the order of its steps (entries of one step may trade
        # places where a corpus is installed: lookup._by_use)
        differ = checked = 0
        for code in ROW_ON + ("fa",):
            for text in fixture_chunks(code):
                with lookupboth.panel(), lookupboth.asked(code, "established"):
                    est = lookupboth.words_found(lookup.look_up(code, text, whole=True))
                with lookupboth.panel(), lookupboth.asked(code, "new"):
                    got = lookup.look_up(code, text, whole=True)
                if lookupboth.words_found(got) == est:
                    continue
                differ += 1
                for w in got["words"]:
                    if not w.get("hits") or len(w.get("tried") or ()) != 1:
                        continue        # a phrase joined by the established reading around the new answers
                    checked += 1
                    with lookupboth.asked(code, "new"):
                        found = [c for c in resolve.find(code, w["tried"][0], sources=[code])
                                 if c.get("source") == code]
                    place, n, last = {}, 0, None
                    for c in found:
                        if c["id"] not in place:
                            now = c["how"][0]["step"]
                            n, last = n + (now != last), now
                            place[c["id"]] = n
                    hits = [h["entry"] for h in w["hits"]]
                    self.assertLessEqual(set(hits), set(place), (code, text, w["word"]))
                    self.assertEqual([place[i] for i in hits], sorted(place[i] for i in hits), (code, text, w["word"]))
        self.assertGreater(differ, 0)
        self.assertGreater(checked, 0)

    def test_the_corpuss_count_breaks_a_tie_and_never_lifts_a_later_step(self):
        import corpus
        n = {"گفته": 900, "گفتن": 100, "o": 900, "on": 100}
        with mock.patch.object(corpus, "any_for", return_value="en"), \
                mock.patch.object(corpus, "counts", lambda code, gloss, need: {k: n.get(k, 0) for k in need}):
            for code, word, first in (("fa", "گفتن", "گفتن"), ("tr", "onu", "o")):
                with lookupboth.panel(), lookupboth.asked(code, "new"):
                    r = lookup.look_up(code, word, whole=True)
                self.assertEqual(r["words"][0]["hits"][0]["headword"], first, (code, word))

    def test_outside_a_page_nothing_moves_whatever_is_chosen(self):
        # the glossing engine and the Words builder ask look_up with no panel: the choice never reaches them
        code, text = self.differing()
        today = self.dump(lookup.look_up(code, text, whole=True))
        for v in ("new", "both", "established"):
            self.choose(code, v)
            self.assertEqual(self.dump(lookup.look_up(code, text, whole=True)), today, v)

    def test_outside_a_page_the_new_lookup_costs_one_flag(self):
        # the glossing engine and the Words builder call look_up tens of thousands of times with no page: the new
        # lookup's branch reads the thread's flag and touches neither its data nor the person's choice
        code, text = "fa", fixture_chunks("fa")[0]
        with mock.patch.object(lookupboth, "has_new", wraps=lookupboth.has_new) as has, \
                mock.patch.object(prefs, "lookup_choice", wraps=prefs.lookup_choice) as chose, \
                mock.patch.object(resolve, "panel_new", wraps=resolve.panel_new) as pn:
            lookup.look_up(code, text, whole=True)
            self.assertEqual((has.call_count, chose.call_count, pn.call_count), (0, 0, 0))
            with lookupboth.panel():
                lookup.look_up(code, text, whole=True)
            self.assertGreater(has.call_count, 0)              # the counting sees a page's answer

    def test_the_rows_default_for_a_page_is_data(self):
        import languages
        self.assertTrue(all(not languages.LANGS[c].new_lookup_panel for c in ROW_ON))
        with lookupboth.panel():
            self.assertFalse(resolve.panel_new("fr"))                 # held back by its row
            self.choose("fr", "both")
            self.assertFalse(resolve.panel_new("fr"))                 # "both": the page's default first
            self.choose("fr", "new")
            self.assertTrue(resolve.panel_new("fr"))
        self.assertFalse(resolve.panel_new("fr"))                     # no page: never
        self.assertEqual(resolve.panel_default("fr"), "established")
        self.assertEqual(resolve.default_lookup("fr"), "new")         # the engine's and the Dictionary's default stays

    def test_an_answer_that_never_read_the_choice_carries_no_control(self):
        part = lambda a: {"words": a["words"]}
        a = lookupboth.answer("fr", "other", lambda: {"words": [{"word": "x", "hits": []}]}, part)
        self.assertFalse(a["lookups"]["reads"])
        self.assertNotIn("also", a)
        code, text = self.differing()
        b = lookupboth.answer(code, "other", lambda: {"words": lookup.look_up(code, text, whole=True)["words"]},
                              part, within=lookupboth.panel)
        self.assertTrue(b["lookups"]["reads"])
        self.assertEqual((b["also"]["lookup"], b["also"]["same"]), ("new", False))

    def test_a_pages_answer_names_the_lookup_its_word_took(self):
        # a row holding its panels back: the page's answer says established, the Dictionary's state says the row's
        part = lambda a: {"words": a["words"]}
        for code in ROW_ON:
            text = fixture_chunks(code)[0]
            a = lookupboth.answer(code, None, lambda: {"words": lookup.look_up(code, text, whole=True)["words"]},
                                  part, within=lookupboth.panel)
            self.assertEqual((a["lookups"]["used"], a["lookups"]["other"]), ("established", "new"), code)
            self.assertEqual(lookupboth.state(code)["used"], "new" if resolve.new_lookup(code) else "established")
            self.choose(code, "new")
            a = lookupboth.answer(code, None, lambda: {"words": lookup.look_up(code, text, whole=True)["words"]},
                                  part, within=lookupboth.panel)
            self.assertEqual(a["lookups"]["used"], "new", code)


if __name__ == "__main__":
    unittest.main()
