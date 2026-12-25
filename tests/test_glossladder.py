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
sys.path.insert(0, str(ROOT / "lib"))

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
        self.store = mock.patch.object(glossjob, "PACE_STORE", os.path.join(tmp, "config", "glosspace.json"))
        self.store.start()
        self.addCleanup(self.store.stop)
        glossjob._PACE.clear()

    def test_every_step_in_order_with_what_it_adds(self):
        with mock.patch.object(glossjob, "installed", _installed(["dictionary"])):
            got = glossladder.ladder("fa", "en")
        self.assertEqual([s["level"] for s in got["steps"]], list(glossladder.STEPS))
        for s in got["steps"]:
            self.assertTrue(s["adds"])
            self.assertTrue(s["href"].startswith("/settings/"))
        dic = got["steps"][0]
        self.assertTrue(dic["installed"])
        self.assertIsNone(dic["install"], "an installed step has no button")

    def test_install_what_the_pair_needs_says_its_total(self):
        with mock.patch.object(glossjob, "installed", _installed([], can=False)), \
                mock.patch("translators.can", lambda a, b: True):
            got = glossladder.ladder("fa", "en")
        self.assertEqual(got["needs"], ["dictionary", "corpus", "translator", "sentence"])
        self.assertEqual(got["needs_size"], 40_000_000 + 9_000_000 + 30_000_000 + 50_000_000)
        self.assertNotIn("writing", got["needs"], "a writing model is chosen on its own page")
        self.assertNotIn("analyzer", got["needs"])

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
