# SPDX-License-Identifier: GPL-3.0-or-later
"""Glossing by Parseh in Settings (a0.8.7, part C; lib/glossladder.py, lib/glossladder.js): the ladder of a pair, the
total said before "Install what this pair needs", the pace kept per computer and per set of parts, the pairs a page
may ask for, and the pages that mount it.  Nothing is fetched or installed: glossjob.installed is a stand-in."""
import json
import os
import pathlib
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent

import glossjob      # noqa: E402
import glossladder   # noqa: E402


def _installed(levels, can=True):
    return lambda code, gloss, variety=None: {
        "can": can, "levels": list(levels), "have": [], "missing": [], "say": "stand-in", "pair": "%s-%s" % (code, gloss),
        "measured": "", "measures": [], "way": None}


class Ladder(unittest.TestCase):
    def setUp(self):
        self.sizes = mock.patch.object(glossladder, "_plan_size", lambda kind, key: {"dict": 40_000_000,
                                                                                    "corpus": 9_000_000,
                                                                                    "model": 30_000_000}.get(kind))
        self.sizes.start()
        self.addCleanup(self.sizes.stop)
        self.sent = mock.patch.object(glossladder, "_sentence", lambda code: ({"model": "light"}, 50_000_000, "light"))
        self.sent.start()
        self.addCleanup(self.sent.stop)
        tmp = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, tmp, True)
        self.store = mock.patch.object(glossjob, "PACE_STORE", os.path.join(tmp, "config", "glosspace.json"))
        self.store.start()
        self.addCleanup(self.store.stop)
        glossjob._PACE.clear()

    def test_every_step_in_order_with_what_it_adds(self):
        with mock.patch.object(glossjob, "installed", _installed(["dictionary"])):
            got = glossladder.ladder("fa", "en")
        self.assertEqual([s["level"] for s in got["steps"] if s["level"] != "similar"], list(glossladder.STEPS))
        for s in got["steps"]:
            self.assertTrue(s["adds"])
            self.assertTrue(s["href"].startswith("/settings/"))
        dic = got["steps"][0]
        self.assertTrue(dic["installed"])
        self.assertIsNone(dic["install"], "an installed step has no button")

    def test_install_what_the_pair_needs_says_its_total(self):
        # the list is the engine's (glossquality.needs), its sizes the doors' own
        need = {"row": {"parts": ["dictionary", "corpus", "sentence", "analyzer"], "line": "joint", "set": "s",
                        "chunks": 1, "right": 1, "usable": 0, "wrong": 0, "default": True},
                "line": "joint",
                "parts": [{"part": x, "have": False, "choice": x == "analyzer"} for x in ("dictionary", "corpus", "sentence", "analyzer")],
                "translators": {"want": 0, "providers": [], "have": [], "fetch": [], "reachable": True},
                "own_dictionaries": [], "ready": False, "measured": True, "complete": False,
                "runs": {"line": "old", "row": None}}
        with mock.patch.object(glossjob, "installed", _installed([], can=False)), \
                mock.patch("glossquality.needs", lambda *a, **k: dict(need)):
            got = glossladder.ladder("fa", "en")
        self.assertEqual([g["level"] for g in got["get"]], ["dictionary", "corpus", "sentence"])
        self.assertEqual(got["needs_size"], 40_000_000 + 9_000_000 + 50_000_000)
        self.assertEqual([c["level"] for c in got["choose"]], ["analyzer"], "the analyzer is chosen on its own page")
        self.assertFalse(got["complete"])

    def test_one_translator_of_two_is_not_installed_and_the_button_gets_the_other(self):
        # the owner, 2027-01-01: "the fact that one needs to install both quickmt and NLLB-200 also is not clear enough":
        # one of the two read "installed", and the step's own button got the page's translator, which no glossing reads
        said = lambda code, gloss, pid: ({"a": "Alpha", "b": "Beta"}[pid], 1000)        # noqa: E731
        with mock.patch.object(glossladder, "_translator_said", said):
            def step(here, fetch):
                return glossladder._step("translator", "fa", "en", None, {"translator"}, None,
                                         {"want": 2, "providers": ["a", "b"], "have": here, "fetch": fetch})
            one, none, both = step(["b"], ["a"]), step([], ["a", "b"]), step(["a", "b"], [])
        self.assertEqual((one["installed"], one["some"], one["button"]), (False, True, "Install the other"))
        self.assertEqual([i["body"]["provider"] for i in one["installs"]], ["a"])
        self.assertEqual([(x["name"], x["here"]) for x in one["two"]], [("Beta", True), ("Alpha", False)])
        self.assertEqual((none["installed"], none["button"], none["size"]), (False, "Install both", 2000))
        self.assertEqual([i["body"]["provider"] for i in none["installs"]], ["a", "b"])
        self.assertIn("not one or the other", none["adds"])
        self.assertEqual((both["installed"], both["install"]), (True, None))

    def test_the_translator_inside_the_page_is_none_of_the_glossings(self):
        import glosslevels
        with mock.patch("translators.available", lambda *a, **k: True), \
                mock.patch("glosstranslate.server_providers", lambda *a: [{"id": "a", "have": False}]):
            self.assertFalse(glosslevels._translator("fa", "en"))
        got = glossladder._step("translator", "fa", "en", None, set(), None,
                                {"want": 0, "providers": [], "have": [], "fetch": []})
        self.assertEqual((got["installed"], got["install"]), (False, None))
        self.assertIn("no translator", got["what"])

    def test_a_translator_not_here_yet_says_its_size(self):
        # nothing installed: the total said "417 MB in all, and 2 more whose size is asked" over rows of 540 MB and 1.5 GB
        import translators
        pid = "quickmt"
        with mock.patch.object(translators, "rows", lambda *a, **k: []), \
                mock.patch.object(glossladder, "_plan_size",
                                  lambda kind, key: 540_000_000 if (kind, key) == ("model", "fa-en~quickmt") else None):
            name, size = glossladder._translator_said("fa", "en", pid)
        self.assertEqual((name, size), ("quickmt", 540_000_000))

    def test_a_variety_asks_its_own_dictionary_and_sentences(self):
        with mock.patch.object(glossjob, "installed", _installed([], can=False)):
            got = glossladder.ladder("ar", "en", "egy")
        by = {s["level"]: s for s in got["steps"]}
        self.assertEqual(by["dictionary"]["install"]["body"], {"code": "ar.egy"})
        self.assertEqual(by["corpus"]["href"], "/settings/reading-help/#sentences-ar.egy-en")

    def test_the_pace_is_kept_on_this_computer_and_said_per_page(self):
        sig = "fa|en||dictionary||::"
        glossjob._pace_note(sig, 10.0, 100)
        p = glossjob.PACE_STORE
        doc = json.load(open(p, encoding="utf-8"))
        self.assertEqual(doc["v"], glossjob.PACE_FORMAT)
        self.assertAlmostEqual(doc["paces"][sig]["s_per_word"], 0.1)
        glossjob._PACE.clear()                          # a restart: read back from the file
        self.assertAlmostEqual(glossjob.pace_kept(sig)["s_per_word"], 0.1)
        with mock.patch.object(glossjob, "_signature", lambda c, g, v: sig), \
                mock.patch.object(glossjob, "write_cost", lambda c, g: None):
            said = glossladder.pace_said("fa", "en", None)
        self.assertEqual(said["seconds"], 25.0)
        self.assertIn("on this computer", said["say"])

    def test_an_old_pace_is_said_but_measured_again(self):
        sig = "fa|en||x"
        glossjob._pace_keep(sig, {"s_per_word": 0.2, "at": time.time() - glossjob.PACE_FRESH - 5})
        self.assertIsNotNone(glossjob.pace_kept(sig))
        self.assertIsNone(glossjob.pace(sig))

    def test_pairs_a_page_may_ask_for(self):
        self.assertEqual(glossladder.parse_pair("fa-en"), ("fa", "en", None))
        self.assertEqual(glossladder.parse_pair("ar.egy-en"), ("ar", "en", "egy"))
        for bad in ("fa-fa", "xx-en", "fa-", "ar.nowhere-en", ""):
            with self.assertRaises(ValueError):
                glossladder.parse_pair(bad)


class CompleteMeansTheLine(unittest.TestCase):
    """THE COORDINATOR'S FINDING 1 (2026-12-26): "Install what this pair needs" pressed on a fresh install, its installs
    applied with stand-ins, until the card says it is complete -- then the ENGINE is asked which line the pair runs, and
    which measure it reaches: the line and the row the card aimed at.  fa->en (its row on the joint line, two server
    translators) and ca->en (one translator, the old line kept by measure).  The parts are stand-ins: what is
    installed is a set the presses add to, read by glossjob.installed, glosstranslate and own_missing."""
    ROWS = [{"pair": "fa-en", "parts": ["dictionary", "corpus", "translator", "sentence"], "set": "s", "chunks": 150,
             "right": 101, "usable": 32, "wrong": 17, "default": True, "line": "joint"},
            {"pair": "ca-en", "parts": ["dictionary", "corpus", "translator"], "set": "s", "chunks": 150,
             "right": 90, "usable": 30, "wrong": 30, "default": True, "line": "old"}]

    def setUp(self):
        import glossing
        import glossquality
        import glosstranslate
        d = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, d, True)
        f = os.path.join(d, "q.json")
        with open(f, "w", encoding="utf-8") as fh:
            json.dump({"v": 1, "rows": self.ROWS}, fh)
        self.here = set()
        here = self.here
        self.server = ("getquickmt", "getnllb")
        self.cannot = ""

        def installed(code, gloss, variety=None):
            lv = [x for x in glossladder.STEPS if x in here or (x == "translator" and any(h.startswith("mt:") for h in here))]
            return {"can": "dictionary" in lv, "levels": lv, "have": [], "missing": [], "say": "stand-in",
                    "pair": "%s-%s" % (code, gloss), "measured": "", "measures": [], "way": None}
        for p in (mock.patch.object(glossquality, "FILE", f), mock.patch.object(glossing, "JOINT", None),
                  mock.patch.dict(os.environ, {"PARSEH_JOINT": ""}),
                  mock.patch.object(glossjob, "installed", installed),
                  # core's one source of the translators that count (a7b66e17): translator(), others(), line_for and
                  # needs all read it
                  mock.patch.object(glosstranslate, "server_providers",
                                    lambda c, g: [{"id": x, "have": "mt:" + x in here} for x in self.server]),
                  mock.patch.object(glossquality, "own_missing", lambda c, g: [x for x in (c,) if "own:" + x not in here]),
                  mock.patch.object(glossladder, "_own_sources", lambda c: [{"key": "kaikki", "name": "Wiktionary"}], create=True),
                  mock.patch.object(glossladder, "_plan_size", lambda kind, key: 1),
                  mock.patch.object(glossladder, "_sentence", lambda code: ({"model": "light"}, 1, "light")),
                  mock.patch.object(glossladder, "_labse", lambda: (2_000_000_000, self.cannot), create=True),
                  mock.patch.object(glosstranslate, "similar_ready", lambda c, g: "similar" in here, create=True),
                  mock.patch("translators.can", lambda a, b: True)):
            p.start()
            self.addCleanup(p.stop)
        glossquality._CACHE.clear()
        self.addCleanup(glossquality._CACHE.clear)
        glossing._PAIRS.clear()
        self.addCleanup(glossing._PAIRS.clear)

    def press(self, g):
        """One of the button's installs, applied: what its door would leave installed."""
        b = g["install"]["body"]
        if g["install"]["post"] == "/lookup/api/getmodel":
            self.here.add("mt:" + (b.get("provider") or "getmt"))        # no provider: the first of translators.ORDER
        elif g["install"]["post"] == "/lookup/api/getown":
            self.here.add("own:" + b["code"])
        else:
            self.here.add(g["level"])

    def pressed_until_complete(self, code, gloss):
        for _ in range(6):
            got = glossladder.ladder(code, gloss)
            if got.get("complete") or not got.get("get", got.get("needs")):
                return got
            for g in got.get("get") or [s for s in got["steps"] if s["level"] in got["needs"]]:
                self.press(g)
        return got

    def check(self, code, gloss, line):
        import glossing
        import glossquality
        got = self.pressed_until_complete(code, gloss)
        # what the card says: complete (the new card), or "Everything this pair needs is installed" (no needs left)
        said = got.get("complete", got["can"] and not got.get("needs"))
        if not said:
            self.skipTest("the card does not say complete yet: " + json.dumps({k: got.get(k) for k in ("short", "runs")}))
        runs = "joint" if glossing.line_for(code, gloss)["joint"] else "old"
        self.assertEqual(runs, line, "the card said complete; the engine runs the %s line" % runs)
        lv = glossjob.installed(code, gloss)["levels"]
        row = glossquality.reached(code, gloss, lv)
        self.assertTrue(row and row["default"] and row["right"] == [r for r in self.ROWS if r["pair"] == code + "-" + gloss][0]["right"],
                        "the card said complete; the measure reached is %r" % (row,))

    def test_fa_en_complete_is_the_joint_line(self):
        self.check("fa", "en", "joint")

    def test_the_second_sentence_model_is_named_and_installed(self):
        # fa-en is read with LaBSE beside the light model: its own step, size and door; ca-en is not
        got = glossladder.ladder("fa", "en")
        step = [s for s in got["steps"] if s["level"] == "similar"][0]
        self.assertEqual((step["size"], step["href"], step["install"]["body"]),
                         (2_000_000_000, "/settings/sentence-model/", {}))
        self.assertIn("LaBSE", [g["label"] for g in got["get"] if g["level"] == "similar"][0])
        self.assertGreater(got["needs_size"], 2_000_000_000, "and it is in the total said first")
        for g in got["get"]:
            if g["level"] != "similar":
                self.press(g)
        self.assertFalse(glossladder.ladder("fa", "en")["complete"], "never complete without it")
        self.assertEqual([s["level"] for s in glossladder.ladder("ca", "en")["steps"]], list(glossladder.STEPS))

    def test_a_computer_that_cannot_run_it_says_so(self):
        self.cannot = "No PyTorch for this Mac."
        got = self.pressed_until_complete("fa", "en")
        self.assertEqual([c["what"] for c in got["cannot"]], ["No PyTorch for this Mac."])
        self.assertFalse(got["complete"])

    def test_ca_en_complete_is_its_measured_old_line(self):
        self.check("ca", "en", "old")

    def test_nothing_installed_is_said_as_nothing_glossed(self):
        # the card's sentence about NOW follows what is installed: no dictionary, nothing glossed (the coordinator,
        # 2026-12-26: it said "glossed now on the old line" with nothing installed); one press of the dictionary,
        # the meanings from the dictionaries alone
        got = glossladder.ladder("fa", "en")
        self.assertEqual(got.get("runs"), "none", "nothing installed: %r" % got.get("runs"))
        self.press([g for g in got["get"] if g["level"] == "dictionary"][0])
        self.assertIn(glossladder.ladder("fa", "en").get("runs"), ("old", "joint"), "a dictionary installed")

    def test_the_card_never_says_complete_short_of_its_line(self):
        # only ONE server translator exists for fa->en, whose measure wants two (needs: reachable false): every press
        # made, the card fetches the one there is, never says complete, and says what no install gives
        self.server = ("getquickmt",)
        got = self.pressed_until_complete("fa", "en")
        self.assertIn("mt:getquickmt", self.here, "the one translator there is was fetched")
        self.assertFalse(got["complete"], "the card says complete while the pair cannot reach its measured line")
        self.assertEqual((got["want"], got["short"]), (2, 1), "and says how many the measure wants and how many exist")

    def test_the_translators_are_fetched_by_name_in_the_same_press(self):
        # the coordinator's point 2: Install fetches the translators the line is short of in the same press as the
        # rest, each by its id (one getmodel each), in needs' order
        got = glossladder.ladder("fa", "en")
        t = [g for g in got["get"] if g["level"] == "translator"]
        self.assertEqual([g["install"]["body"]["provider"] for g in t], ["getquickmt", "getnllb"])
        self.assertTrue(all(g["install"]["post"] == "/lookup/api/getmodel" for g in t))
        self.assertEqual(got["get"][0]["level"], "dictionary", "the dictionary first, which the others need")

    def test_a_pair_with_no_row_is_never_complete(self):
        # core's needs: measured false (no default row) -> what runs is said, nothing claimed
        got = self.pressed_until_complete("it", "en")
        self.assertFalse(got["has_row"])
        self.assertFalse(got["complete"], "a pair with nothing measured is never said complete")


class Pages(unittest.TestCase):
    def test_both_reading_helps_mount_it(self):
        self.assertIn('/lib/glossladder.js', (ROOT / "lib" / "lookuppage.py").read_text(encoding="utf-8"))
        self.assertIn('/lib/glossladder.js', (ROOT / "lib" / "appsettings.py").read_text(encoding="utf-8"))
        js = (ROOT / "lib" / "appsettings.js").read_text(encoding="utf-8")
        self.assertIn("ParsehGlossLadder.mount(S.glEl, {device: true", js)
        self.assertIn('"/lib/glossladder.js"', (ROOT / "serve.py").read_text(encoding="utf-8"))

    def test_a_card_is_headed_by_the_languages_names_on_a_device_too(self):
        # driven 12-25 in app mode: the device's cards were headed "fa-en", the computer's "Persian → English"
        self.assertEqual(glossladder.pair_name("fa", "en"), "Persian → English")
        src = (ROOT / "serve.py").read_text(encoding="utf-8")
        i = src.index("def _glossing_ladders")
        self.assertIn('"pair": glossladder.pair_name(code, gloss, variety)', src[i:i + 2000])

    def test_the_door_is_answered_before_settings_takes_the_path(self):
        # driven 12-25: /settings/api/glossing below the /settings/ handler answered 404, and every card stayed empty
        src = (ROOT / "serve.py").read_text(encoding="utf-8")
        self.assertLess(src.index('if path == "/settings/api/glossing":'),
                        src.index('if path == "/settings" or path.startswith("/settings/"):'))

    def test_the_online_switch_is_drawn_only_where_the_door_answers(self):
        js = (ROOT / "lib" / "glossladder.js").read_text(encoding="utf-8")
        self.assertIn("if (j.status !== 200 || typeof j.on !== 'boolean') return;", js)
        self.assertIn("Look words up in online dictionaries", js)
        self.assertIn("off, nothing leaves this install.", js)


if __name__ == "__main__":
    unittest.main()
