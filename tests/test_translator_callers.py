#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""EVERY CALLER OF THE TRANSLATORS' SEAM ON THE SERVER, WITH TWO TRANSLATORS (a0.8.3, more translators 5.5).

    python3 -m unittest discover -s tests -p test_translator_callers.py

The tests' made-up translators (tests/fixtures/translators/), registered by the environment alone: fixedline (runs
on the server) and pageline (runs in the page) both have Italian into English; everypair is one download for every
pair, English or not, with a non-commercial licence.  For each place on the server that asks the seam -- the Reading
help's view (lib/lookuppage.py), the Words pair's card (lib/wordspage.py machine_state), the fault report
(lib/faultlog.py), the licences page (lib/notices.py), the language page (lib/langfeatures.py), the download doors'
names (serve.py reading_named), "get everything" (serve.py queue_steps) -- what it says follows the translator chosen,
then the other after the choice changes.  The pages' callers are tests/mt_choice.mjs and tests/app_translators.mjs.

No network: nothing here fetches.
"""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
import getmt                                                    # noqa: E402
import translators                                              # noqa: E402

FIX = REPO / "tests" / "fixtures" / "translators"
TMP_ROOT = os.environ.get("TMPDIR") or os.path.join(os.path.expanduser("~"), ".cache", "parseh-tests-tmp")


class Two(unittest.TestCase):
    """mt/ in a temporary tree; fixedline, pageline and everypair registered; pageline's Italian into English here."""

    def setUp(self):
        os.makedirs(TMP_ROOT, exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(prefix="translator-callers-", dir=TMP_ROOT))
        self.mt = self.tmp / "mt"
        (self.mt / "pageline").mkdir(parents=True)
        (self.mt / "pageline" / "it-en").write_text("made up\n", encoding="utf-8")
        reg = os.pathsep.join(str(FIX / n) for n in ("fixedline.py", "pageline.py", "everypair.py"))
        self.patches = [mock.patch.object(getmt, "MT_DIR", str(self.mt)),
                        mock.patch.object(getmt, "ENGINE_DIR", str(self.mt / "engine")),
                        mock.patch.object(translators, "MT_DIR", str(self.mt)),
                        mock.patch.dict(os.environ, {translators.ENV: reg}),
                        mock.patch.object(getmt, "offered", lambda: None),
                        mock.patch.object(getmt, "_records", self._no_network)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        shutil.rmtree(self.tmp)

    @staticmethod
    def _no_network(*_a, **_k):
        raise AssertionError("a test of the translators asked the network")

    def each_choice(self):
        """(provider id, its name) chosen in turn for Italian into English: fixedline, then pageline, then fixedline."""
        for pid in ("fixedline", "pageline", "fixedline"):
            translators.set_prefer("it", "en", pid)
            yield pid, translators.get(pid).PROVIDER["name"]

    # ---------------------------------------------------------------- the callers
    def test_the_reading_help_view(self):
        import lookuppage
        for pid, _name in self.each_choice():
            v = lookuppage.view()
            it = [L for L in v["languages"] if L["code"] == "it"][0]
            rows = {r["provider"]: r for r in it["translators"]["en"]}
            self.assertEqual([p for p, r in rows.items() if r["in_use"]], [pid])
            self.assertTrue(rows[pid]["chosen"])
            self.assertEqual(it["model_by"]["en"], pid, "what a get of the pair fetches is the one in use")
            # the made-up ones beside the real ones of this machine (quickmt, NLLB: lane 1), and none of the app's here
            self.assertLessEqual({"mozilla", "fixedline", "pageline", "everypair"}, set(v["translators"]))
            self.assertNotIn("appline", v["translators"])
            self.assertTrue(v["translators"]["everypair"]["noncommercial"] and v["translators"]["everypair"]["shared"])
            self.assertFalse(v["translators"]["fixedline"]["noncommercial"])
            for p in ("mozilla", "fixedline", "pageline", "everypair"):
                self.assertIn("model:it-en~" + p, v["sizes"], "each translator's size, said before anything is fetched")
            self.assertIn("model:fa-it~everypair", v["sizes"])
            self.assertNotIn("model:fa-it~mozilla", v["sizes"], "none for a translator that cannot have the pair")

    def test_a_shared_download_is_counted_once_and_is_no_other_pairs_own(self):
        import lookuppage
        before = lookuppage.view()["kept"]
        translators.build("fa", "it", say=lambda *_: None, provider_id="everypair")
        v = lookuppage.view()
        self.assertEqual(v["kept"] - before, 1_380_000_000, "one download, counted once for 110 directions")
        fa = [L for L in v["languages"] if L["code"] == "fa"][0]
        self.assertEqual(fa["model_more"], [], "not listed under every other pair, to remove")
        self.assertTrue([r for r in fa["translators"]["de"] if r["provider"] == "everypair"][0]["installed"])
        translators.remove("it", "de", provider_id="everypair")
        self.assertIsNone(translators.describe("fa", "it"), "removed from one pair, gone from every pair")

    def test_the_words_pairs_card(self):
        import wordspage
        for pid, name in self.each_choice():
            m = wordspage.machine_state("it", "en")
            self.assertEqual((m["provider"], m["name"], m["have"]), (pid, name, True))
            other = "pageline" if pid == "fixedline" else "fixedline"
            self.assertEqual(m["others"], [translators.get(other).PROVIDER["name"]],
                             "its Remove says which one reads after it")
            self.assertFalse(m["shared"])

    def test_the_fault_report(self):
        import faultlog
        for pid, _name in self.each_choice():
            parts = dict(faultlog.optional_parts(str(REPO)))
            said = [v for k, v in parts.items() if "it-en" in str(v)]
            self.assertTrue(said, parts)
            other = "pageline" if pid == "fixedline" else "fixedline"
            self.assertIn("it-en (%s, %s)" % (pid, other), said[0], "the one in use first")

    def test_the_licences_page_with_four(self):
        import notices
        page = "".join(notices._translator_works(notices.credits()))
        for p in translators.providers():
            self.assertIn("<h3>Translation models · %s</h3>" % notices.esc(p.PROVIDER["name"]), page)
        self.assertNotIn("&amp;middot;", page, "the title escaped once")
        self.assertNotIn("&amp;#x27;", page)
        self.assertIn("One for every pair of languages it translates, in <code>mt/everypair/</code>", page)
        self.assertIn("One per pair of languages, in <code>mt/fixedline/</code>", page)
        self.assertIn("One per pair of languages, in <code>mt/</code>", page, "the first one's files where they have been")

    def test_the_language_page(self):
        import langfeatures
        rows = [vars(r) for r in langfeatures.features("it")]
        text = str(rows)
        for name in ("The made-up translator of the tests", "The made-up translator that runs in the page",
                     "The made-up translator of every pair"):
            self.assertIn(name, text)

    def test_the_download_doors_name_the_translator(self):
        sys.path.insert(0, str(REPO))
        import serve
        self.assertEqual(serve.reading_named("model", "it-en~pageline"),
                         "the Italian\u2013English translation model of The made-up translator that runs in the page")
        self.assertEqual(serve.reading_named("model", "it-en"), "the Italian\u2013English translation model")
        for pid, _name in self.each_choice():
            self.assertNotIn(("model", "it-en"), serve.queue_steps("it", "en"), "a translator here: nothing to get")
        translators.remove("it", "en", provider_id="pageline")
        translators.set_prefer("it", "en", "")
        self.assertNotIn(("model", "it-en"), serve.queue_steps("it", "en"), "the other one still here")


class GetEverything(unittest.TestCase):
    def test_get_everything_gets_every_translator_the_glossing_asks_for(self):
        # a0.8.10 (the owner: "the fact that one needs to install both is not clear enough"): with one here it fetched no more
        import glosstranslate
        sys.path.insert(0, str(REPO))
        import serve
        ps = [mock.patch("corpus.available", lambda *a: True), mock.patch("translators.available", lambda *a, **k: True)]
        for p in ps:
            p.start()
        try:
            for here, want in (((), ["quickmt", "nllb"]), (("quickmt",), ["nllb"]), (("quickmt", "nllb"), [])):
                asked = {"want": 2, "ids": ["quickmt", "nllb"], "reads": list(here)}
                with mock.patch.object(glosstranslate, "asked_for", lambda c, g, asked=asked: asked), \
                        mock.patch.object(translators, "get", lambda p, here=here: mock.Mock(available=lambda *a: p in here)):
                    got = [k for what, k in serve.queue_steps("fa", "en") if what == "model"]
                self.assertEqual(got, ["fa-en~" + p for p in want], here)
        finally:
            for p in ps:
                p.stop()


if __name__ == "__main__":
    unittest.main()
