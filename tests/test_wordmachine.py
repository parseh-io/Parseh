#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The pack's machine readings (a0.8.3, the owner's decision of 2026-12-12; lib/wordmachine.py, docs/words.md "A
machine's reading of a source 5 sentence").

    python3 -m unittest discover -s tests -p test_wordmachine.py

  * made by the translator in use for the direction, when it runs on this computer (the tests' made-up
    tests/fixtures/translators/fixedline.py), for every sentence nobody translated, each once; kept by the sentence's
    hash, so the pack does not grow by the sentences' text; the credit is the translator's own, read at assembly;
  * the generator gives the exercise the stored reading and its credit; a sentence the pack has no reading of keeps
    the tap's offer as before;
  * the pair's page's facts: none yet (offered), made (nothing offered), made by another than the one in use (offered
    again, never remade by itself), a translator that runs in the page (said, nothing offered), a pack fetched from
    another computer (said, nothing offered), a device (nothing offered);
  * Stop keeps what was read and Start again reads only the rest; the memory rule's refusal ends the task stopped,
    in words, what was read kept; a rebuild keeps the old pack's readings for the sentences it keeps;
  * the pack's assembly time survives the rewrite (lib/wordjobs.py), and the file's time moves, so the sync offers
    it anew; a copy installed elsewhere (lib/wordjobs.py install, the sync's) carries the readings and their credit.
"""
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
import noinstalls                                               # noqa: E402
import words_fixture as F                                       # noqa: E402

FIXTURES = REPO / "tests" / "fixtures" / "translators"
FAKE = str(FIXTURES / "fixedline.py")
EVERY = str(FIXTURES / "everypair.py")
PAGE = str(FIXTURES / "pageline.py")


class Machine(unittest.TestCase):
    def setUp(self):
        import syncpacks
        import tasks
        import translators
        import wordpack
        self.tmp = tempfile.mkdtemp(prefix="wordmachine-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.was = (wordpack.CORPUS_DIR, translators.MT_DIR, os.environ.get(translators.ENV), syncpacks.is_device,
                    tasks.STORE)
        self.addCleanup(self.restore)
        noinstalls.translators(self)        # a real Italian-English model of the computer's would be the one in use
        wordpack.CORPUS_DIR = os.path.join(self.tmp, "corpus")
        translators.MT_DIR = os.path.join(self.tmp, "mt")
        os.environ[translators.ENV] = os.pathsep.join([FAKE, EVERY, PAGE])
        syncpacks.is_device = lambda: False
        tasks.STORE = os.path.join(self.tmp, "tasks")
        with tasks._LOCK:
            self._tasks_was = dict(tasks._TASKS)
        self.path = wordpack.path_for("it", "en")
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        F.italian(self.path, extra=F.solo_words()).close()
        old = time.time() - 3600
        os.utime(self.path, (old, old))
        self.fixed = translators._extra()[0]
        del self.fixed.ASKED[:]

    def restore(self):
        import syncpacks
        import tasks
        import translators
        import wordmachine
        import wordpack
        wordpack.CORPUS_DIR, translators.MT_DIR, env, syncpacks.is_device, tasks.STORE = self.was
        if env is None:
            os.environ.pop(translators.ENV, None)
        else:
            os.environ[translators.ENV] = env
        wordmachine.BATCH = 8
        with tasks._LOCK:
            tasks._TASKS.clear()
            tasks._TASKS.update(self._tasks_was)

    def srcs(self):
        c = sqlite3.connect(self.path)
        try:
            return [r[0] for r in c.execute("SELECT DISTINCT src FROM sent WHERE source = 5 AND dst = ''")]
        finally:
            c.close()

    def meta(self):
        c = sqlite3.connect(self.path)
        try:
            return dict(c.execute("SELECT key, value FROM meta"))
        finally:
            c.close()

    def test_made_by_the_translator_in_use_kept_by_the_sentences_hash(self):
        import wordgen
        import wordmachine
        srcs = self.srcs()
        self.assertEqual(len(srcs), 3)
        before = os.path.getmtime(self.path)
        got = wordmachine.make("it", "en", say=lambda *_: None)
        self.assertEqual((got["count"], got["of"]), (3, 3))
        self.assertEqual(sorted(sum(self.fixed.ASKED, [])), sorted(wordgen._clean(s) for s in srcs),
                         "each sentence asked once, as the tap would ask it")
        c = sqlite3.connect(self.path)
        try:
            cols = [r[1] for r in c.execute("PRAGMA table_info(machine)")]
            rows = dict(c.execute("SELECT src_h, text FROM machine"))
        finally:
            c.close()
        self.assertEqual(cols, ["src_h", "text"], "no sentence text in the table: the key is its hash")
        self.assertEqual(rows, {wordgen.sentence_hash(s): self.fixed.LINE for s in srcs})
        cr = json.loads(self.meta()["machine"])
        self.assertEqual((cr["provider"], cr["name"], cr["licence"], cr["reliability"]),
                         ("fixedline", self.fixed.PROVIDER["name"], self.fixed.PROVIDER["licence"],
                          self.fixed.RELIABILITY))
        self.assertEqual((cr["model"], cr["model_built"], cr["from"], cr["to"], cr["count"], cr["of"]),
                         ("1", "2026-12-04", "it", "en", 3, 3))
        self.assertGreater(cr["bytes"], 0)
        self.assertEqual(got["bytes"], cr["bytes"])
        # the file's time moved (the sync offers it anew); the assembly's is kept for wordjobs' comparisons
        self.assertGreater(os.path.getmtime(self.path), before + 1)
        self.assertAlmostEqual(float(self.meta()["assembled_at"]), before, places=3)
        self.assertFalse(os.path.exists(self.path + ".machine.part"), "the part goes once the pack holds them")

    def test_the_exercise_carries_the_stored_reading_and_its_credit(self):
        import wordgen
        import wordmachine
        wordmachine.make("it", "en", say=lambda *_: None)
        pack = sqlite3.connect("file:%s?mode=ro" % self.path, uri=True)
        self.addCleanup(pack.close)
        ex = wordgen.make(pack, "forno", None, {"lang": "it", "gloss": "en"}, set(), "a")
        m = ex["machine"]
        self.assertEqual(m["stored"], self.fixed.LINE)
        self.assertEqual(m["when"], "now")
        self.assertEqual((m["by"]["name"], m["by"]["licence"], m["by"]["reliability"], m["by"]["runs"]),
                         (self.fixed.PROVIDER["name"], self.fixed.PROVIDER["licence"], self.fixed.RELIABILITY, "pack"))
        self.assertNotIn("model", m["by"], "the page is never handed the model's id")

    def test_a_sentence_the_pack_has_no_reading_of_keeps_the_tap(self):
        import wordgen
        pack = sqlite3.connect("file:%s?mode=ro" % self.path, uri=True)
        self.addCleanup(pack.close)
        ex = wordgen.make(pack, "forno", None, {"lang": "it", "gloss": "en"}, set(), "a")
        self.assertEqual(set(ex["machine"]), {"text", "when"})

    def test_the_pair_page_facts(self):
        import translators
        import wordmachine
        st = wordmachine.state("it", "en")
        self.assertEqual((st["count"], st["of"], st["by"], st["can"], st["again"]), (0, 3, None, True, False))
        self.assertEqual(st["translator"]["provider"], "fixedline")
        wordmachine.make("it", "en", say=lambda *_: None)
        st = wordmachine.state("it", "en")
        self.assertEqual((st["count"], st["of"], st["current"], st["can"], st["again"]), (3, 3, True, False, False))
        self.assertEqual(st["by"]["name"], self.fixed.PROVIDER["name"])
        self.assertGreater(st["bytes"], 0)
        # ANOTHER TRANSLATOR NOW IN USE: offered to be made again, never remade by itself (section 7, choice 4)
        os.makedirs(os.path.join(translators.MT_DIR, "everypair"), exist_ok=True)
        Path(translators.MT_DIR, "everypair", "model").write_text("made up\n")
        translators.set_prefer("it", "en", "everypair")
        st = wordmachine.state("it", "en")
        self.assertEqual((st["current"], st["can"], st["again"], st["translator"]["provider"]),
                         (False, True, True, "everypair"))
        self.assertEqual(st["by"]["provider"], "fixedline", "the readings kept are still the first one's")
        # ONE THAT RUNS IN THE PAGE cannot serve a build: said, nothing offered
        os.makedirs(os.path.join(translators.MT_DIR, "pageline"), exist_ok=True)
        Path(translators.MT_DIR, "pageline", "it-en").write_text("made up\n")
        translators.set_prefer("it", "en", "pageline")
        st = wordmachine.state("it", "en")
        self.assertFalse(st["can"])
        self.assertIn("in the browser", st["why"])
        with self.assertRaises(wordmachine.MachineError):
            wordmachine.make("it", "en", say=lambda *_: None)

    def test_a_pack_assembled_before_the_readings_says_so(self):
        """a0.8.4 (the machine card's wording): `before` -- the pack was built by rules below 3, before a0.8.3 made its
        readings at assembly, so the pair's card says they come from the button (the owner: "Keep the button") -- on
        this computer, on a pack fetched from another, and on a device."""
        import syncpacks
        import wordmachine
        import wordpack

        def rules(n):
            c = sqlite3.connect(self.path)
            if n is None:
                c.execute("DELETE FROM meta WHERE key = 'rules'")
            else:
                c.execute("INSERT OR REPLACE INTO meta VALUES ('rules', ?)", (str(n),))
            c.commit()
            c.close()
        rules(wordpack.PACK_RULES)
        self.assertIs(wordmachine.state("it", "en")["before"], False)
        rules(3)
        self.assertIs(wordmachine.state("it", "en")["before"], False, "a0.8.3's rules made the readings at assembly")
        rules(2)
        self.assertIs(wordmachine.state("it", "en")["before"], True)
        rules(None)
        self.assertIs(wordmachine.state("it", "en")["before"], True, "a pack built before the rules were counted")
        c = sqlite3.connect(self.path)
        c.execute("INSERT OR REPLACE INTO meta VALUES ('fetched_from', 'the office')")
        c.execute("INSERT OR REPLACE INTO meta VALUES ('fetched_from_id', 'abc')")
        c.commit()
        c.close()
        self.assertIs(wordmachine.state("it", "en")["before"], True, "a fetched pack says it too")
        syncpacks.is_device = lambda: True
        self.assertIs(wordmachine.state("it", "en")["before"], True, "and so does a device")

    def test_none_on_a_device_nor_on_a_pack_made_elsewhere(self):
        import syncpacks
        import wordmachine
        c = sqlite3.connect(self.path)
        c.execute("INSERT OR REPLACE INTO meta VALUES ('fetched_from', 'the office')")
        c.execute("INSERT OR REPLACE INTO meta VALUES ('fetched_from_id', 'abc')")
        c.commit()
        c.close()
        st = wordmachine.state("it", "en")
        self.assertEqual((st["can"], st["fetched_from"]), (False, "the office"))
        with self.assertRaises(wordmachine.MachineError) as e:
            wordmachine.start("it", "en")
        self.assertIn("the office", str(e.exception))
        syncpacks.is_device = lambda: True
        st = wordmachine.state("it", "en")
        self.assertFalse(st["can"])
        with self.assertRaises(wordmachine.MachineError):
            wordmachine.make("it", "en", say=lambda *_: None)

    def test_stop_keeps_what_was_read_and_start_again_reads_the_rest(self):
        import tasks
        import wordmachine
        wordmachine.BATCH = 1
        real = self.fixed.translate
        seen = []

        def slow(a, b, texts):
            seen.append(texts)
            if len(seen) == 1:
                tasks.stop(tid)                    # Stop pressed while the first sentence is read
            return real(a, b, texts)
        self.fixed.translate = slow
        self.addCleanup(setattr, self.fixed, "translate", real)
        tid = None
        go = tasks._thread
        tasks._thread = lambda t, fn: None
        try:
            tid = wordmachine.start("it", "en")
        finally:
            tasks._thread = go
        with tasks._LOCK:
            t = tasks._TASKS[tid]
        tasks._run(t, wordmachine.resume)
        rec = tasks.get(tid)
        self.assertEqual(rec["state"], "stopped")
        self.assertEqual((rec["done"], rec["total"], rec["unit"]), (1, 3, "items"))
        self.assertIn("1 of 3", rec["line"])
        self.assertTrue(os.path.isfile(self.path + ".machine.part"))
        self.assertEqual(wordmachine.state("it", "en")["kept"], 1)
        self.assertNotIn("machine", self.meta(), "the pack holds none until all are read")
        # Start again: the two left, never the first again (serve.py registers this resumer)
        tasks.resumer(wordmachine.TASK_KIND, wordmachine.resume)
        tasks._thread = lambda t, fn: tasks._run(t, fn)
        try:
            tasks.again(tid)
        finally:
            tasks._thread = go
        self.assertEqual(tasks.get(tid)["state"], "done", tasks.get(tid))
        self.assertEqual(len(seen), 3)
        self.assertEqual(json.loads(self.meta()["machine"])["count"], 3)

    def test_the_memory_rule_stops_it_in_words(self):
        import ct2translate
        import tasks
        import wordmachine
        real = self.fixed.translate

        def short(a, b, texts):
            raise ct2translate.Refused("The made-up translator needs about 3 GB of memory while it works, and this "
                                       "computer has 1 GB free now.")
        self.fixed.translate = short
        self.addCleanup(setattr, self.fixed, "translate", real)
        go = tasks._thread
        tasks._thread = lambda t, fn: tasks._run(t, fn)
        try:
            tid = wordmachine.start("it", "en")
        finally:
            tasks._thread = go
        rec = tasks.get(tid)
        self.assertEqual(rec["state"], "stopped")
        self.assertIn("memory", rec["line"])
        self.assertIn("Start again", rec["line"])

    def test_a_translation_program_that_stops_is_asked_once_more(self):
        # driven 2026-12-12 with NLLB-200: a restart of Parseh took the translation program down first, and the
        # readings ended as failed instead of going on at the next start
        import tasks
        import wordmachine
        real, calls = self.fixed.translate, []

        def once(a, b, texts):
            calls.append(len(texts))
            if len(calls) == 1:
                raise RuntimeError("it stopped")
            return real(a, b, texts)
        self.fixed.translate = once
        self.addCleanup(setattr, self.fixed, "translate", real)
        self.addCleanup(setattr, wordmachine, "WAIT_AGAIN", wordmachine.WAIT_AGAIN)
        wordmachine.WAIT_AGAIN = 0
        got = wordmachine.make("it", "en", say=lambda *_: None)
        self.assertEqual(got["count"], 3)
        self.assertEqual(len(calls), 2)

        def never(a, b, texts):
            raise RuntimeError("it stopped")
        self.fixed.translate = never
        os.utime(self.path)
        import sqlite3
        c = sqlite3.connect(self.path)
        c.execute("DROP TABLE machine")
        c.commit()
        c.close()
        go = tasks._thread
        tasks._thread = lambda t, fn: tasks._run(t, fn)
        try:
            tid = wordmachine.start("it", "en")
        finally:
            tasks._thread = go
        rec = tasks.get(tid)
        self.assertEqual(rec["state"], "stopped")
        self.assertIn("stopped twice (it stopped)", rec["line"])
        self.assertIn("Start again goes on from there", rec["line"])

    def test_a_rebuild_keeps_the_readings_of_the_sentences_it_keeps(self):
        import wordmachine
        wordmachine.make("it", "en", say=lambda *_: None)
        del self.fixed.ASKED[:]
        self.assertEqual(wordmachine.keep_old("it", "en"), 3)
        F.italian(self.path + ".new", extra=F.solo_words()).close()
        os.replace(self.path + ".new", self.path)             # the build's own replace
        got = wordmachine.make("it", "en", say=lambda *_: None)
        self.assertEqual((got["count"], got["asked"]), (3, 0))
        self.assertEqual(self.fixed.ASKED, [])

    def test_the_build_task_makes_them_after_the_pack(self):
        import tasks
        import wordmachine
        import wordspage
        import wordpack
        made = []
        real_build = wordpack.build

        def build(code, gloss, **kw):
            F.italian(self.path + ".new", extra=F.solo_words()).close()
            os.replace(self.path + ".new", self.path)
            made.append(code)
            return self.path
        wordpack.build = build
        self.addCleanup(setattr, wordpack, "build", real_build)
        import getfreq
        real_freq, real_dict = getfreq.fetch_for_pack, wordspage.fetch_dict_for_pack
        getfreq.fetch_for_pack = lambda *a, **k: ""
        wordspage.fetch_dict_for_pack = lambda *a, **k: ""
        self.addCleanup(setattr, getfreq, "fetch_for_pack", real_freq)
        self.addCleanup(setattr, wordspage, "fetch_dict_for_pack", real_dict)
        go = tasks._thread
        tasks._thread = lambda t, fn: tasks._run(t, fn)
        try:
            tasks.start("words", "Starting", lambda t: wordspage._build_work(t, "it", "en"), pair="it-en")
        finally:
            tasks._thread = go
        self.assertEqual(made, ["it"])
        self.assertEqual(wordmachine.state("it", "en")["count"], 3)
        self.assertEqual(wordmachine.task("it", "en")["state"], "done")

    def test_a_copy_installed_elsewhere_carries_them(self):
        import wordgen
        import wordjobs
        import wordmachine
        import wordpack
        wordmachine.make("it", "en", say=lambda *_: None)
        src = os.path.join(self.tmp, "sent.db")
        shutil.copyfile(self.path, src)
        wordpack.CORPUS_DIR = os.path.join(self.tmp, "device")
        os.environ["PARSEH_TRANSLATORS"] = ""                  # the device has no translator at all
        wordjobs.install(src, "it", "en", built_on="the office", built_by="abc", made_at=time.time())
        pack = sqlite3.connect("file:%s?mode=ro" % wordpack.path_for("it", "en"), uri=True)
        self.addCleanup(pack.close)
        ex = wordgen.make(pack, "forno", None, {"lang": "it", "gloss": "en"}, set(), "a")
        self.assertEqual(ex["machine"]["stored"], self.fixed.LINE)
        self.assertEqual(ex["machine"]["by"]["name"], self.fixed.PROVIDER["name"])
        st = wordmachine.state("it", "en")
        self.assertEqual((st["count"], st["fetched_from"], st["can"]), (3, "the office", False))

    def test_assembled_at_is_what_the_corpus_is_compared_with(self):
        import wordjobs
        import wordmachine
        wordmachine.make("it", "en", say=lambda *_: None)
        meta = self.meta()
        self.assertLess(wordjobs.assembled(meta, self.path), os.path.getmtime(self.path) - 1)
        self.assertEqual(wordjobs.assembled({}, self.path), os.path.getmtime(self.path))


if __name__ == "__main__":
    unittest.main()
