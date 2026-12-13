#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A machine's reading on the exercise (the after-the-second-evaluation brief, 5.2), as the generator offers it:
lib/wordgen.py's `machine` -- the sentence a translator may read, and when.

    python3 -m unittest discover -s tests -p test_words_machine.py

  * only a sentence with no translation (source 5) has one; never a sentence a person translated, in any form;
  * never the word alone (forms 6 to 8);
  * "now" where a person's translation would be in view (the clozes, forms 1 and 2), "after" the answer where it
    would give the answer away (the meaning choice, form 5);
  * it changes nothing else: the same seed draws the same exercise, form, answer and markdown with or without it;
  * the study page's answer carries it (wordspage.exercise_view), and the pair's page says what a translator
    offers (wordspage.machine_state) through the translators' seam -- nothing where none has the direction.

The page's half -- the button, the line, the ⓘ sheet, nothing stored -- is driven in tests/mt_seam.mjs.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
for folder in ("markdown/exlex", "markdown/app", "lib", "tests"):
    sys.path.insert(0, str(REPO / folder))
import words_fixture as F                                       # noqa: E402
import wordgen                                                  # noqa: E402

LEARNING = {"state": {"state": "learning", "step": 0, "due": None}, "history": []}
MATURE = {"state": {"state": "review", "interval": 40, "ease": 2.5, "due": None, "reps": 6}, "history": []}
FAKE = str(REPO / "tests" / "fixtures" / "translators" / "fixedline.py")


class Machine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="wordmachine-", dir=os.environ.get("TMPDIR"))
        self.pack = F.italian(os.path.join(self.tmp, "it.db"), extra=F.solo_words())
        self.cfg = {"lang": "it", "gloss": "en"}
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.addCleanup(self.pack.close)

    def make(self, unit, sched=None, seed="s", cfg=None, **kw):
        return wordgen.make(self.pack, unit, sched, dict(self.cfg, **(cfg or {})), set(), seed, **kw)

    def src_of(self, ref):
        return self.pack.execute("SELECT src FROM sent WHERE ref = ?", (ref,)).fetchone()[0]

    def test_a_cloze_from_a_sentence_nobody_translated_offers_it_with_the_sentence(self):
        for sched, form in ((None, 1), (LEARNING, 2)):
            ex = self.make("forno", sched, "a")
            self.assertEqual(ex["form"], form)
            self.assertTrue(ex["sentence"].startswith("solo:"))
            self.assertEqual(ex["machine"], {"text": self.src_of(ex["sentence"]), "when": "now"})

    def test_the_meaning_choice_offers_it_after_the_answer(self):
        ex = self.make("forno", None, "m", direction="comprehension")
        self.assertEqual(ex["form"], 5)
        self.assertEqual(ex["machine"], {"text": self.src_of(ex["sentence"]), "when": "after"})

    def test_never_on_a_sentence_a_person_translated(self):
        seen = set()
        for i in range(80):
            for unit in ("cane", "gatto", "mangiare"):
                for sched in (None, LEARNING, MATURE):
                    for d in ("production", "comprehension"):
                        ex = self.make(unit, sched, "p%d" % i, {"build_sentence": True}, direction=d)
                        if ex is None:
                            continue
                        seen.add(ex["form"])
                        self.assertNotIn("machine", ex, (unit, ex["form"], ex["sentence"]))
        self.assertTrue({1, 2, 3, 4, 5} <= seen, "every form with a sentence was drawn: %s" % sorted(seen))

    def test_never_for_the_word_alone(self):
        seen = set()
        for i in range(60):
            for d in ("production", "comprehension"):
                ex = self.make("cavallo", MATURE, "w%d" % i, direction=d)
                if ex is None:
                    continue
                seen.add(ex["form"])
                self.assertIsNone(ex["sentence"])
                self.assertNotIn("machine", ex)
        self.assertTrue(seen and seen <= {6, 7, 8}, seen)

    def test_it_changes_nothing_else(self):
        """The generator without the machine's reading -- lib/wordgen.py with its one block taken out -- draws the
        very same exercise for every seed: same form, answer, accepted answers, sentence, markdown, footnotes."""
        import importlib.util
        src = (REPO / "lib" / "wordgen.py").read_text(encoding="utf-8")
        head = '        if s["source"] == SOLO and not s.get("dst") and form in (1, 2, 5):\n'
        a = src.index(head)
        b = src.index('            ex["machine"] = ', a)
        b = src.index("\n", b) + 1
        spec = importlib.util.spec_from_loader("wordgen_without", loader=None)
        without = importlib.util.module_from_spec(spec)
        without.__file__ = str(REPO / "lib" / "wordgen.py")
        exec(compile(src[:a] + src[b:], "wordgen_without", "exec"), without.__dict__)
        n = 0
        for i in range(40):
            for unit in ("forno", "riva", "cane", "gatto"):
                for sched in (None, LEARNING, MATURE):
                    for d in ("production", "comprehension"):
                        cfg = dict(self.cfg, build_sentence=True)
                        ex = wordgen.make(self.pack, unit, sched, cfg, set(), "n%d" % i, direction=d)
                        old = without.make(self.pack, unit, sched, cfg, set(), "n%d" % i, direction=d)
                        if ex is None:
                            self.assertIsNone(old)
                            continue
                        n += "machine" in ex
                        self.assertNotIn("machine", old)
                        self.assertEqual({k: v for k, v in ex.items() if k != "machine"}, old, (unit, ex["form"]))
        self.assertGreater(n, 20, "the field was there to change something")

    def test_the_study_page_is_given_it(self):
        import wordspage
        ex = self.make("forno", None, "v")
        r = {"state": "ok", "exercise": ex, "kind": "new", "unit": "forno", "counts": {}, "post": {"unit": "forno"},
             "pair": "it-en"}
        with mock.patch.object(wordspage, "render", lambda *a, **k: "<div></div>"):
            out = wordspage.exercise_view("it", r)
        self.assertEqual(out["machine"], ex["machine"])
        ex2 = self.make("cane", None, "v")
        with mock.patch.object(wordspage, "render", lambda *a, **k: "<div></div>"):
            out2 = wordspage.exercise_view("it", dict(r, exercise=ex2, unit="cane"))
        self.assertIsNone(out2["machine"])


class PairPage(unittest.TestCase):
    """What the pair's page is told: the translator that would read a sentence, its size; None where none has
    the direction."""

    def setUp(self):
        import getmt
        import translators
        self.tmp = tempfile.mkdtemp(prefix="wordmachine-", dir=os.environ.get("TMPDIR"))
        mt = os.path.join(self.tmp, "mt")
        for p in (mock.patch.object(getmt, "MT_DIR", mt), mock.patch.object(getmt, "ENGINE_DIR", os.path.join(mt, "engine")),
                  mock.patch.object(translators, "MT_DIR", mt), mock.patch.object(getmt, "offered", lambda: None),
                  mock.patch.dict(os.environ, {translators.ENV: ""})):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_offered_with_its_size_where_a_translator_has_it(self):
        import wordspage
        m = wordspage.machine_state("it", "en")
        self.assertFalse(m["have"])
        self.assertTrue(m["name"])
        self.assertEqual(m["plan"]["download"] > 0, True, "its size said first: %r" % (m["plan"],))

    def test_nothing_where_none_has_it(self):
        import translators
        import wordspage
        # the first translator alone (a0.8.3: the bigger one has every pair, test below)
        p = mock.patch.object(translators, "ORDER", ("getmt",))
        p.start()
        self.addCleanup(p.stop)
        self.assertIsNone(wordspage.machine_state("fa", "it"))
        self.assertIsNone(wordspage.machine_state("it", "fa"))
        # a variety: Egyptian Arabic has no model, though Arabic has one
        self.assertIsNone(wordspage.machine_state("ar.egy", "en"))
        self.assertIsNotNone(wordspage.machine_state("ar", "en"))

    def test_a_pair_without_english_is_offered_where_a_translator_has_it(self):
        """a0.8.3: NLLB-200 translates between any two of the languages, so a Persian pack glossed in Italian is
        offered a machine's reading, with its size said first -- and nothing is fetched to say it."""
        import ct2translate
        import wordspage
        with mock.patch.object(ct2translate, "app_mode", lambda: False), \
                mock.patch.object(ct2translate, "runtime_plan", lambda: (0, 0)), \
                mock.patch.object(ct2translate, "why_not", lambda: ""):
            m = wordspage.machine_state("fa", "it")
        self.assertFalse(m["have"])
        self.assertEqual(m["name"], "NLLB-200 distilled 1.3B")
        self.assertGreater(m["plan"]["download"], 1_300_000_000)

    def test_the_made_up_translator_answers_through_the_seam(self):
        import wordspage
        with mock.patch.dict(os.environ, {"PARSEH_TRANSLATORS": FAKE}):
            m = wordspage.machine_state("it", "en")
        self.assertTrue(m["have"])
        self.assertEqual(m["name"], "The made-up translator of the tests")
        # what the pair's card says of its reliability is its own (workstream D, 2026-12-11)
        self.assertEqual((m["reliability"], m["reliability_card"]),
                         ("THE MADE-UP TRANSLATOR'S OWN LINE ON ITS RELIABILITY.",) * 2)

    def test_the_first_translator_says_what_a083_said(self):
        # nothing a learner sees with today's translator changes: its words are a0.8.3's, now its own
        import wordspage
        m = wordspage.machine_state("it", "en")
        self.assertEqual(m["reliability_card"],
                         "A machine\u2019s reading is often wrong: it is a small model\u2019s guess, and no person checked it.")
        self.assertEqual(m["reliability"], "Often wrong: a small model made it, and no person checked it.")
        # and the same long line beside its name on the ⓘ sheet: one wording (the owner's answer W3 of 2026-12-11)
        import getmt
        import translators
        self.assertEqual(translators.reliability(getmt)["reliability_credit"], m["reliability"])

    def test_the_words_door_names_no_model_of_its_own(self):
        # the page takes every word of a reading's reliability from the translator: none of today's sentences is in it
        js = (REPO / "lib" / "words.js").read_text(encoding="utf-8")
        for said in ("small model", "Often wrong", "often wrong"):
            self.assertNotIn(said, js)



class Guide(unittest.TestCase):
    """S1 5.2, as changed on 2026-12-12: the guide's Words pages say it as built -- the pack carries the computer's
    readings, made when it is assembled; where it carries none, a reading is made when asked, and kept nowhere.  Read from the guide's source
    (html-guide/markdown/words), the page that tells a machine's reading, and the door's first page."""

    def test_the_words_pages_say_it(self):
        words = REPO / "html-guide" / "markdown" / "words"
        origin = " ".join((words / "origin.md").read_text(encoding="utf-8").split())
        # a0.8.3 (the owner, 2026-12-12): the pack carries the computer's readings, made when it is assembled
        self.assertIn("A pack assembled on a computer carries a machine's reading of each sentence nobody translated",
                      origin)
        self.assertIn("Where the pack carries none, a reading is made on your own computer or device when you ask for "
                      "it, and kept nowhere.", origin)
        self.assertIn("Make the machine's readings with", origin)
        self.assertIn("never on a sentence a person translated, never on the word alone", origin)
        self.assertIn("Show a machine's reading", origin)
        # a0.8.4 (the owner's question of 2026-12-12): the card's paragraph, told in the guide in the card's order
        self.assertIn("the readings are made when the pack is assembled and kept in it; this computer's or device's "
                      "translator reads a sentence itself only where the pack has none", origin)
        self.assertIn("in a pack assembled before a0.8.3 (until **Make the machine's readings with** is pressed)", origin)
        self.assertIn("and after you answer it can also translate any sentence (**Translate it on this computer**)",
                      origin)
        studying = " ".join((words / "studying.md").read_text(encoding="utf-8").split())
        self.assertIn("a person translated, whether or not the pack carries a reading of it", studying)
        first = " ".join((words / "_index.md").read_text(encoding="utf-8").split())
        self.assertIn("the pack carries the reading the computer made when it assembled the pack", first)

if __name__ == "__main__":
    unittest.main()
