#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/glosscount.py: counting how common each meaning is, as a task started from the Reading help -- refused with the
reason where a pair has no sentences, a composed pair needing its two halves, stop and go on, the done date, another
device and the app mode only reading, and the glossing sheet's line."""
import os
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import glosscorpus      # noqa: E402
import glosscount       # noqa: E402
import tasks            # noqa: E402
# its tasks in a folder of its own for the whole module, so tearDown's restore never points the checkout's config/tasks/
import modtemp                     # noqa: E402  its own stores, removed when it ends
tasks.STORE = os.path.join(modtemp.folder("parseh-tasks-"), "tasks")


def wait(tid, states=("done", "stopped", "failed"), secs=20):
    end = time.time() + secs
    while time.time() < end:
        t = tasks.get(tid) or {}
        if t.get("state") in states:
            return t
        time.sleep(0.05)
    raise AssertionError("the count did not end: %r" % tasks.get(tid))


class Count(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))
        self.addCleanup(__import__("shutil").rmtree, self.td, True)
        self.old = (tasks.STORE, glosscorpus.CORPUS_DIR, glosscorpus.LEXICON_DIR, glosscorpus.compile)
        tasks.STORE = os.path.join(self.td, "tasks")
        glosscorpus.CORPUS_DIR = os.path.join(self.td, "corpus")
        glosscorpus.LEXICON_DIR = os.path.join(self.td, "lexicon")
        os.makedirs(glosscorpus.CORPUS_DIR)
        os.makedirs(glosscorpus.LEXICON_DIR)
        self.calls = []
        self.gate = threading.Event()
        glosscorpus.compile = self.fake

    def tearDown(self):
        self.gate.set()
        for t in tasks.each():
            if t.get("kind") == glosscount.KIND and t.get("state") in ("running", "waiting"):
                tasks.cancel(t["id"])
        tasks.STORE, glosscorpus.CORPUS_DIR, glosscorpus.LEXICON_DIR, glosscorpus.compile = self.old
        glosscorpus.close_all()

    def corpus(self, code, gloss, n=30):
        c = sqlite3.connect(os.path.join(glosscorpus.CORPUS_DIR, "%s-%s.db" % (code, gloss)))
        c.execute("CREATE TABLE meta (key, value)")
        c.execute("CREATE TABLE pair (id, src, dst)")
        c.execute("CREATE TABLE xpair (id, src, dst, piv, coll)")
        c.executemany("INSERT INTO pair VALUES (?,?,?)", [(i, "a", "b") for i in range(n)])
        c.commit()
        c.close()

    def fake(self, code, gloss, say=None, cancel=None, force=False, **kw):
        """glosscorpus.compile as the task sees it: progress, a stop between chunks, the file made at the end."""
        self.calls.append((code, gloss, force))
        for i in range(4):
            if cancel and cancel():
                return {"state": "stopped"}
            say("reading", i, 4)
            if i == 1 and not self.gate.is_set():
                self.gate.wait(5)
        c = sqlite3.connect(glosscorpus.path_for(code, gloss))
        c.execute("CREATE TABLE meta (key, value)")
        c.executemany("INSERT INTO meta VALUES (?,?)", [("state", "done"), ("built", "2026-12-23"), ("words", "120"),
                                                         ("words_earned", "40"), ("pairs", "30")])
        c.commit()
        c.close()
        glosscorpus.close_all()
        return {"state": "done", "words": 120, "pairs": 30, "seconds": 0.1}

    def test_no_sentences_is_refused_with_the_row_that_fetches_them(self):
        st = glosscount.state("tr", "en")
        self.assertFalse(st["can"])
        self.assertIn("Sentences people translated", st["why"])
        with self.assertRaises(ValueError):
            glosscount.start("tr", "en")
        self.assertEqual(self.calls, [], "nothing ran")

    def test_a_pair_without_english_needs_its_two_halves(self):
        self.corpus("fa", "en")
        st = glosscount.state("fa", "it")
        self.assertFalse(st["can"])
        self.assertIn("through English", st["why"])
        self.assertIn("Persian–English", st["why"])
        self.assertIn("English–Italian", st["why"])

    def test_count_stop_go_on_done(self):
        self.corpus("fa", "en")
        st = glosscount.state("fa", "en")
        self.assertTrue(st["can"])
        self.assertIn("minute", st["about"])
        self.assertIsNone(st["done"])
        tid = glosscount.start("fa", "en")
        end = time.time() + 5
        while (tasks.get(tid) or {}).get("done", 0) < 1 and time.time() < end:
            time.sleep(0.02)
        self.assertEqual(glosscount.start("fa", "en"), tid, "one count a pair")
        self.assertEqual(tasks.get(tid)["line"], "Reading the sentences")
        glosscount.act(tid, "stop")
        with self.assertRaises(ValueError, msg="Go on while it is still stopping says so"):
            glosscount.act(tid, "go-on")
        self.assertTrue(glosscount.state("fa", "en")["task"].get("stopping"), "the row says it is stopping")
        self.gate.set()
        t = wait(tid)
        self.assertEqual(t["state"], "stopped", t)
        self.assertIn("Go on", t["line"])
        self.assertFalse(os.path.exists(glosscorpus.path_for("fa", "en")))
        glosscount.act(tid, "go-on")
        t = wait(tid, ("done", "failed"))
        self.assertEqual(t["state"], "done", t)
        st = glosscount.state("fa", "en")
        self.assertEqual(st["done"]["when"], "23 December 2026")
        self.assertEqual(st["done"]["earned"], 40)
        self.assertEqual(len(self.calls), 2)

    def test_another_device_only_reads(self):
        self.corpus("fa", "en")
        st = glosscount.state("fa", "en", device=True)
        self.assertFalse(st["can"])
        self.assertTrue(st["device"])

    def test_the_glossing_sheet_says_the_counts_can_be_made(self):
        import glossjob
        self.corpus("fa", "en")
        self.assertIn("Reading help", glossjob._counts_line("fa", "en"))
        self.assertEqual(glossjob._counts_line("tr", "en"), "", "nothing to count from: nothing said")
        self.gate.set()
        wait(glosscount.start("fa", "en"))
        self.assertEqual(glossjob._counts_line("fa", "en"), "", "counted: nothing said")


class Routes(unittest.TestCase):
    """The doors: the app mode runs nothing, a device let in is refused the count by the settings table."""

    def handler(self):
        import serve
        said = []
        h = object.__new__(serve.Handler)
        h.send_json = lambda obj, status=200: said.append((status, obj))
        h._where = lambda: "self"
        return h, said

    def test_the_app_mode_runs_nothing(self):
        import appmode
        h, said = self.handler()
        import syncjobs
        was, sw = appmode.on, syncjobs.switches
        appmode.on = lambda: True
        # sending off (a fresh install's): with it on, part A lends the count to a computer instead (409 "jobs")
        syncjobs.switches = lambda: {"send": False, "accept": False}
        try:
            h._glosscount("count", {"code": "fa", "gloss": "en", "do": "start"})
            h._glosscount("countstate", {"code": "fa", "gloss": "en"})
        finally:
            appmode.on, syncjobs.switches = was, sw
        self.assertEqual(said[0][0], 409)
        self.assertTrue(said[0][1]["device"])
        self.assertEqual(said[1][0], 200)
        self.assertTrue(said[1][1]["count"]["device"])
        self.assertFalse(said[1][1]["count"]["can"])

    def test_why_no_computer_can_take_it_says_what_to_do(self):
        # the app's row said "No paired computer that accepts jobs has sentences for this pair." whatever was missing
        import syncjobs
        self.assertEqual(syncjobs.why_nobody("On %s none.", [])["why"], "pair")
        got = syncjobs.why_nobody("On %s none.", [{"name": "Desk", "accepts": False, "can": False}])
        self.assertEqual(got["why"], "accept")
        self.assertIn("Desk does not accept jobs", got["say"])
        self.assertEqual(syncjobs.why_nobody("On %s none.", [
            {"name": "Desk", "accepts": True, "can": False}, {"name": "Lap", "accepts": False, "can": False}]),
            {"why": "lacks", "say": "On Desk none."})
        self.assertEqual(syncjobs.why_nobody("On %s none.", [{"name": "Desk", "can": None}])["why"], "away")

    def test_the_table_gates_the_count_not_the_read(self):
        import settingspage
        self.assertEqual(settingspage.ROUTES["/lookup/api/countstate"], settingspage.READ)
        self.assertEqual(settingspage.ROUTES["/lookup/api/count"], ("reading.count",))
        self.assertEqual(settingspage.SETTINGS["reading.count"][0], settingspage.RUN)
        self.assertFalse(settingspage.open_to_all(("reading.count",)))

    def test_an_unknown_language_is_refused(self):
        h, said = self.handler()
        h._glosscount("countstate", {"code": "zz", "gloss": "en"})
        self.assertEqual(said[0][0], 400)


if __name__ == "__main__":
    unittest.main()
