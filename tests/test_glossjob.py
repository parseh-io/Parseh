#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Glosses written by Parseh itself, as a job (lib/glossjob.py, docs/glossing.md "I. The pages").

    python3 -m unittest discover -s tests -p test_glossjob.py

On a scratch copy of the Persian and Italian fixture editions and the Persian fixture video, with a stand-in for the
seam (glossing.gloss_units) so that no dictionary need be installed: the job lands what it glosses through
glossland.land (so through glossregion's rules), says how far it is, stops after the sentence it is on and goes on
from there, writes each sentence whole or not at all, asks before a re-gloss replaces anything and writes only once
that is confirmed, and keeps glossing.json (which way and which level wrote each chapter or caption, and each chunk's
evidence).  The LLM's door writes the same record with "by": "llm".  Standard library only.
"""
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import glossing                   # noqa: E402
import glossjob                   # noqa: E402
import glossland                  # noqa: E402
from wait import until  # noqa: E402  the shared wait (tests/wait.py)
import tasks                      # noqa: E402
import texwrite as X              # noqa: E402
import test_glossregion as T      # noqa: E402
# how long glossing took is kept in config/glosspace.json (a0.8.7): this module glosses, so its own temporary file
import modtemp                     # noqa: E402  its own stores, removed when it ends
glossjob.PACE_STORE = os.path.join(modtemp.folder("parseh-pace-"), "glosspace.json")
# the tasks it starts are kept in a folder of its own for the whole module: setUp points tasks.STORE per test and
# tearDown puts THIS back, so a job still writing its last line after a test lands here, never in the checkout's
# config/tasks/ (a0.8.7: records of 12-23 to 12-25 were found there)
tasks.STORE = os.path.join(modtemp.folder("parseh-tasks-"), "tasks")


def _no_pace():
    """No measure of the pace, in memory or kept (it is kept in PACE_STORE since a0.8.7)."""
    glossjob._PACE.clear()
    try:
        os.unlink(glossjob.PACE_STORE)
    except FileNotFoundError:
        pass

FA = os.path.join(T.FIX, "books", "persian", "mini-fa")
FA_VIDEO = os.path.join(T.FIX, "videos", "persian", "fA6bK2mQ8sT")



def glossland_region(d, first, last):
    import glossland
    return [u for u in glossland.region("book", d, first, last, "fill") if any(c["todo"] for c in u["chunks"])]

class FakeSeam(object):
    """glossing.gloss_units as the contract has it, answering a made-up gloss for every chunk to do.  `gate`, when
    set, is waited on before each sentence, so a test can hold the job in the middle of a batch."""

    def __init__(self):
        self.calls = []
        self.times = {}
        self.gate = None
        self.seen = threading.Event()

    def __call__(self, code, gloss, units, variety=None, context=None, say=None, cancel=None, levels=None):
        out = []
        self.calls.append([u["key"] for u in units])
        for n, u in enumerate(units):
            if cancel is not None and cancel():
                break
            if self.gate is not None:
                self.seen.set()
                self.gate.wait(10)
                if cancel is not None and cancel():
                    break
            chunks = []
            # a sentence glossed a second time gets a second version, so a re-gloss has something to replace
            again = self.times.get(u["key"], 0)
            self.times[u["key"]] = again + 1
            mark = "" if not again else "#%d" % (again + 1)
            for c in u["chunks"]:
                d = {"j": c["j"], "fa": c["fa"]}
                if c["todo"]:
                    d.update(tr="t-%s-%d%s" % (u["key"], c["j"], mark), voc="",
                             en="e-%s-%d%s" % (u["key"], c["j"], mark),
                             evidence={"v": 1, "level": ["dictionary"], "words": [0], "en": {"from": "composed"},
                                       "weak": True})
                chunks.append(d)
            out.append({"key": u["key"], "address": u["address"], "chunks": chunks,
                        "words": [{"span": [0, 1], "lemma": "x", "voc": "\\dw{x}{x} x", "how": "the first sense"}]})
            if say is not None:
                say(n + 1, len(units))
        return out


def wait_for(tid, states=("done", "stopped", "failed")):
    """The job's end.  These tests hold that a job ENDS, not how fast: the shared wait (tests/wait.py)."""
    return until(lambda: (lambda t: t if t and t.get("state") in states else None)(tasks.get(tid)), "the job's end")


class GlossJob(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.td = td.name
        old = (tasks.STORE, glossing.gloss_units, glossjob.installed, glossjob.REBUILD, glossjob.BATCH)
        tasks.STORE = os.path.join(self.td, "tasks")
        self.seam = FakeSeam()
        glossing.gloss_units = self.seam
        glossjob.installed = lambda code, gloss, variety=None: {"can": True, "say": "dictionaries"}
        self.rebuilt = []
        glossjob.REBUILD = lambda d: self.rebuilt.append(d) or {"ok": True}
        glossjob.BATCH = 2

        def back():
            tasks.STORE, glossing.gloss_units, glossjob.installed, glossjob.REBUILD, glossjob.BATCH = old
        self.addCleanup(back)

    def book(self, src=FA):
        d = os.path.join(self.td, "b%d" % len(os.listdir(self.td)), os.path.basename(src))
        shutil.copytree(src, d, ignore=shutil.ignore_patterns("reader", "*.pdf", "*.aux", "*.log", "*.toc"))
        return d

    def blank_all(self, d):
        """Every gloss of ch1.tex deleted -> (first, last) of the book's chunks."""
        p = os.path.join(d, "ch1.tex")
        recs = X.read_chunks(p)
        for k, r in enumerate(recs):
            if r["macro"] == "chp":
                continue
            X.edit_chunk(p, k, {f: "" for f in T.GLOSS if f in r["fields"]})
        return 0, len(recs) - 1

    def todo(self, d, first, last):
        return sum(1 for u in glossland.region("book", d, first, last) for c in u["chunks"] if c["todo"])

    # ------------------------------------------------------------------------------------------------ fill
    def test_a_book_is_filled_through_the_landing_rules_and_recorded(self):
        d = self.book()
        first, last = self.blank_all(d)
        units = glossland.region("book", d, first, last)
        self.assertGreater(len(units), 2)
        tid = glossjob.start("book", d, first, last, "fill")
        t = wait_for(tid)
        self.assertEqual(t["state"], "done", t)
        self.assertEqual(t["total"], len(units))
        self.assertEqual(t["done"], len(units))
        self.assertEqual(self.todo(d, first, last), 0, "every chunk is glossed")
        # written as the LLM's answer is: the chunk sheet's own fields, in the .tex
        u0 = glossland.region("book", d, first, last, "regloss")[0]
        self.assertEqual(u0["chunks"][0]["vals"]["en"], "e-%s-0" % u0["key"])
        self.assertTrue(self.rebuilt, "the reader is built again after a landing")
        self.assertEqual(t["landed"]["filled"], sum(len(u["chunks"]) for u in units))
        # in batches: a landing every glossjob.BATCH sentences
        self.assertTrue(all(len(c) <= 2 for c in self.seam.calls), self.seam.calls)
        rec = glossjob.read_record(d)
        self.assertEqual(rec["v"], 1)
        self.assertEqual(rec["chapters"]["ch1"]["by"], "parseh")
        self.assertIn("level", rec["chapters"]["ch1"])
        addr = "%s#0" % u0["key"]
        self.assertEqual(rec["chunks"][addr]["fa"], u0["chunks"][0]["fa"])
        self.assertEqual(rec["chunks"][addr]["evidence"]["v"], 1)
        self.assertNotIn("voc", rec["chunks"][addr]["words"][0], "words are kept without voc")
        # the page's view
        v = glossjob.state("book", d)
        self.assertEqual(v["id"], tid)
        self.assertEqual(v["offers"], ["close"])
        self.assertTrue(v["chunks"], "the written chunks' records, for the page to repaint")

    def test_a_sentence_with_a_chunk_parseh_could_not_finish_is_left_whole(self):
        # seen on the real book (a0.8.7, lane pages' second turn): a compound verb glossed on the chunk before its
        # last piece left that piece with no `en`; glossregion drops that chunk alone and wrote the other five, so
        # the sentence was half written.  The job holds the whole sentence back instead, and lists it
        d = self.book()
        first, last = self.blank_all(d)
        units = glossland.region("book", d, first, last)
        bad = next(u for u in units if sum(1 for c in u["chunks"] if c["todo"]) >= 2)
        real = self.seam

        def short(code, gloss, us, **kw):
            out = real(code, gloss, us, **kw)
            for g in out:
                if g["key"] == bad["key"]:
                    todo = [c for c in g["chunks"] if "en" in c]
                    todo[-1]["en"] = ""
            return out
        glossing.gloss_units = short
        tid = glossjob.start("book", d, first, last, "fill")
        t = wait_for(tid)
        self.assertEqual(t["state"], "done", t)
        after = {u["key"]: u for u in glossland.region("book", d, first, last)}
        self.assertTrue(all(c["todo"] for c in after[bad["key"]]["chunks"] if c["fa"].strip()),
                        "no chunk of that sentence is written")
        self.assertEqual(sum(1 for k, u in after.items() if k != bad["key"] for c in u["chunks"] if c["todo"]), 0,
                         "every other sentence is")
        held = [x for x in t["lists"]["dropped"] if x.get("at") == bad["key"] or bad["key"] in str(x.get("where"))]
        self.assertTrue(held and "whole" in held[0]["why"], t["lists"]["dropped"])

    # ------------------------------------------------------------------------------------------------ how long
    def test_the_estimate_times_its_first_sentences_and_writes_nothing(self):
        d = self.book()
        first, last = self.blank_all(d)
        _no_pace()
        real = self.seam

        def slow(code, gloss, us, **kw):
            time.sleep(0.05 * len(us))
            return real(code, gloss, us, **kw)
        glossing.gloss_units = slow
        before = self.todo(d, first, last)
        e = glossjob.estimate("book", d, first, last, "fill")
        self.assertEqual(e["basis"], "measured")
        self.assertTrue(1 <= e["timed"] <= glossjob.PROBE_MOST, e)
        self.assertEqual(e["sentences"], len([u for u in glossland.region("book", d, first, last)
                                              if any(c["todo"] for c in u["chunks"])]))
        self.assertGreater(e["seconds"], 0)
        self.assertIn("on this computer, with what is installed", e["say"])
        self.assertIn("timed on its first sentence", e["say"])
        self.assertEqual(self.todo(d, first, last), before, "an estimate writes nothing")
        self.assertFalse(os.path.exists(os.path.join(d, "glossing.json")))
        # the next stretch starts from that measure: nothing glossed again
        n = len(real.calls)
        again = glossjob.estimate("book", d, first, last, "fill")
        self.assertEqual(again["basis"], "earlier")
        self.assertEqual(len(real.calls), n)
        self.assertIn("as the last stretch went", again["say"])

    def test_a_running_job_says_its_time_left_from_its_own_pace(self):
        d = self.book()
        first, last = self.blank_all(d)
        _no_pace()
        real, hold = self.seam, threading.Event()

        def second_waits(code, gloss, us, **kw):
            if len(real.calls) >= 1:
                hold.wait(10)
            time.sleep(0.02)
            return real(code, gloss, us, **kw)
        glossing.gloss_units = second_waits
        self.addCleanup(hold.set)
        tid = glossjob.start("book", d, first, last, "fill")
        until(lambda: (tasks.get(tid) or {}).get("ran_words"), "the first batch's words")
        v = glossjob.state("book", d)
        self.assertEqual(v["state"], "running", v)
        self.assertEqual(v["pace_from"], "this job")
        self.assertGreater(v["left_s"], 0)
        self.assertTrue(v["left_say"].endswith(" left"), v["left_say"])
        hold.set()
        t = wait_for(tid)
        self.assertEqual(t["state"], "done")
        self.assertIsNone(glossjob.view(t)["left_s"], "a finished job has no time left")

    def test_a_time_is_said_as_a_person_says_it(self):
        self.assertEqual(glossjob.duration(20), "less than a minute")
        self.assertEqual(glossjob.duration(70), "about a minute")
        self.assertEqual(glossjob.duration(600), "about 10 minutes")
        self.assertEqual(glossjob.duration(3600 + 25 * 60), "about 1 hour 30 minutes")
        self.assertEqual(glossjob.duration(2 * 3600), "about 2 hours")

    def test_the_models_in_words(self):
        # the jobs the installed writing model earned (_write_jobs reads the installed record) are not this test's:
        # with the full set-up's model installed "asked for writing a chunk's gloss" was said here
        p = mock.patch.object(glossjob, "_write_jobs", lambda c, g: [])
        p.start()
        self.addCleanup(p.stop)
        self.assertEqual(glossjob._sentence_words({"name": "multilingual MPNet", "kind": "light"}),
                         "a light sentence model (multilingual MPNet)")
        self.assertEqual(glossjob._sentence_words({"name": "LaBSE", "kind": "labse"}), "a sentence model (LaBSE)")
        w = {"name": "Qwen3 0.6B", "size": "small", "jobs": [], "glosses": []}
        self.assertEqual(glossjob._writing_words(w, "fa", "en"), "a writing model (Qwen3 0.6B, small), which is not "
                         "asked for Persian: it earned none of its questions here")
        w = {"name": "Phi-4-mini", "size": "large", "jobs": ["pick", "smooth"], "glosses": ["it"]}
        self.assertEqual(glossjob._writing_words(w, "es", "en"),
                         "a writing model (Phi-4-mini, large), asked for picking a meaning")
        self.assertEqual(glossjob._writing_words(w, "es", "it"),
                         "a writing model (Phi-4-mini, large), asked for picking a meaning and smoothing the phrase")

    def test_writing_a_chunk_in_words(self):
        w = {"name": "Phi-4-mini", "size": "large", "jobs": [], "glosses": []}
        with mock.patch.object(glossjob, "_write_jobs", lambda c, g: ["write"]):
            self.assertEqual(glossjob._writing_words(w, "fa", "en"), "a writing model (Phi-4-mini, large), asked "
                             "for writing a chunk's gloss from the translation")
        with mock.patch.object(glossjob, "_write_jobs", lambda c, g: ["write", "write_alone"]):
            self.assertEqual(glossjob._writing_words(w, "fa", "en"), "a writing model (Phi-4-mini, large), asked "
                             "for writing a chunk's gloss, with or without a translation")

    def test_the_estimate_counts_the_writing_models_seconds(self):
        d = self.book()
        first, last = self.blank_all(d)
        _no_pace()
        base = glossjob.estimate("book", d, first, last, "fill")
        chunks = sum(1 for u in glossland_region(d, first, last) for c in u["chunks"] if c.get("todo"))
        with mock.patch.object(glossjob, "write_cost", lambda c, g: 30.0):
            e = glossjob.estimate("book", d, first, last, "fill")
        self.assertGreaterEqual(e["seconds"], 30.0 * chunks)
        self.assertGreater(e["seconds"], base["seconds"])

    def test_nothing_to_do_is_said(self):
        d = self.book()
        tid = glossjob.start("book", d, 0, 3, "fill")
        t = wait_for(tid)
        self.assertEqual(t["state"], "done")
        self.assertIn("Nothing", t["line"])
        self.assertFalse(os.path.exists(os.path.join(d, "glossing.json")))

    # ------------------------------------------------------------------------------------------------ stop, go on
    def test_closing_a_job_brings_back_no_older_one(self):
        # seen on the real book (a0.8.7, K2's pictures): a job done and never closed, then a newer one closed -- the
        # sheet showed the older one's "Done" again, under the next stretch's estimate
        d = self.book()
        wait_for(glossjob.start("book", d, 0, 3, "fill"))
        tid = glossjob.start("book", d, 0, 3, "fill")
        wait_for(tid)
        self.assertEqual(glossjob.state("book", d)["id"], tid)
        glossjob.act(tid, "close")
        self.assertIsNone(glossjob.state("book", d), "a closed job leaves the sheet empty")

    def test_stopped_in_a_batch_lands_whole_sentences_and_goes_on(self):
        d = self.book()
        first, last = self.blank_all(d)
        units = glossland.region("book", d, first, last)
        n = len(units)
        self.seam.gate = threading.Event()
        tid = glossjob.start("book", d, first, last, "fill")
        # the first sentence goes, the job is held on the second, and Stop is pressed there
        self.seam.gate.set()
        while tasks.get(tid)["done"] < 1:
            time.sleep(0.01)
        self.seam.gate.clear()
        self.seam.seen.clear()
        self.assertTrue(self.seam.seen.wait(10))
        st, ans = glossjob.act(tid, "stop")
        self.assertEqual((st, ans["ok"]), (200, True))
        self.seam.gate.set()
        t = wait_for(tid)
        self.assertEqual(t["state"], "stopped", t)
        self.assertEqual(glossjob.view(t)["offers"], ["go-on", "close"])
        # whole or not at all: each sentence is either glossed in full, or untouched
        now = glossland.region("book", d, first, last)
        whole = [u for u in now if not any(c["todo"] for c in u["chunks"])]
        none = [u for u in now if all(c["todo"] for c in u["chunks"])]
        self.assertEqual(len(whole) + len(none), n, "no sentence half written")
        self.assertGreaterEqual(len(whole), 1)
        self.assertLess(len(whole), n)
        # Go on does the rest, and only the rest
        self.seam.gate = None
        calls = len(self.seam.calls)
        st, ans = glossjob.act(tid, "go-on")
        self.assertEqual(st, 200, ans)
        t = wait_for(tid)
        self.assertEqual(t["state"], "done", t)
        self.assertEqual(self.todo(d, first, last), 0)
        again = [k for c in self.seam.calls[calls:] for k in c]
        self.assertFalse(set(again) & {u["key"] for u in whole}, "a landed sentence is not glossed again")
        self.assertEqual(t["total"], n, "the count is the job's as it started")

    def test_one_job_at_a_time_on_a_book(self):
        d = self.book()
        first, last = self.blank_all(d)
        self.seam.gate = threading.Event()
        tid = glossjob.start("book", d, first, last, "fill")
        self.assertTrue(self.seam.seen.wait(10))
        with self.assertRaises(glossjob.Refused):
            glossjob.start("book", d, first, last, "fill")
        glossjob.act(tid, "stop")
        self.seam.gate.set()
        wait_for(tid)

    # ------------------------------------------------------------------------------------------------ re-gloss
    def test_a_regloss_asks_first_and_writes_only_once_confirmed(self):
        d = self.book()
        before = T.snap(d)
        tid = glossjob.start("book", d, 0, 5, "regloss")
        t = wait_for(tid)
        self.assertEqual(t["state"], "stopped", t)
        self.assertEqual(t["offer"], "confirm")
        self.assertGreater(t["replace"], 0)
        self.assertIn("would be replaced", t["line"])
        self.assertEqual(T.snap(d), before, "nothing written before the confirmation")
        self.assertEqual(glossjob.view(t)["offers"], ["confirm", "close"])
        calls = len(self.seam.calls)
        st, ans = glossjob.act(tid, "confirm")
        self.assertEqual(st, 200, ans)
        t = wait_for(tid)
        self.assertEqual(t["state"], "done", t)
        self.assertEqual(len(self.seam.calls), calls, "what was glossed before the question is what is written")
        self.assertEqual(t["landed"]["replaced"], t.get("landed")["replaced"])
        self.assertGreater(t["landed"]["replaced"], 0)
        u0 = glossland.region("book", d, 0, 5, "regloss")[0]
        self.assertEqual(u0["chunks"][0]["vals"]["en"], "e-%s-0" % u0["key"])

    def test_confirm_is_refused_when_nothing_waits(self):
        d = self.book()
        first, last = self.blank_all(d)
        tid = glossjob.start("book", d, first, last, "fill")
        wait_for(tid)
        st, ans = glossjob.act(tid, "confirm")
        self.assertEqual(st, 409, ans)

    # ------------------------------------------------------------------------------------------------ a video
    def test_a_video(self):
        d = os.path.join(self.td, "v", os.path.basename(FA_VIDEO))
        shutil.copytree(FA_VIDEO, d)
        import annwrite
        ann = annwrite.read(d)
        segs = ann["segments"]
        units = glossland.region("video", d, 0, len(segs) - 1)
        self.assertTrue(units)
        for u in units[:2]:
            for c in u["chunks"]:
                annwrite.edit_chunk(d, u["i"] if "i" in u else u["address"]["i"], c["j"],
                                    {f: "" for f in T.GLOSS})
        tid = glossjob.start("video", d, 0, len(segs) - 1, "fill")
        t = wait_for(tid)
        self.assertEqual(t["state"], "done", t)
        self.assertEqual(t["total"], 2)
        now = glossland.region("video", d, 0, len(segs) - 1)
        self.assertFalse(any(c["todo"] for u in now for c in u["chunks"]))
        rec = glossjob.read_record(d)
        self.assertEqual(rec["captions"][str(units[0]["key"])]["by"], "parseh")
        self.assertTrue(glossjob.state("video", d)["segments"], "the captions written, for the player to redraw")
        self.assertFalse(self.rebuilt, "a video has no reader to build")

    # ------------------------------------------------------------------------------------------------ the record
    def test_the_llm_door_records_its_way_and_takes_parsehs_evidence_away(self):
        d = self.book()
        first, last = self.blank_all(d)
        wait_for(glossjob.start("book", d, first, last, "fill"))
        before = glossland.region("book", d, first, last, "regloss")
        k = before[0]["key"]
        rec = glossjob.read_record(d)
        self.assertIn("%s#0" % k, rec["chunks"])
        # the LLM re-glosses the first sentence
        doc = [dict(before[0]["address"], chunks=[{"fa": c["fa"], "tr": "llm", "en": "llm"} for c in
                                                   before[0]["chunks"]])]
        glossland.land("book", d, first, last, doc, mode="regloss", confirm=True)
        after = glossland.region("book", d, first, last, "regloss")
        glossjob.record_llm("book", d, before, after)
        rec = glossjob.read_record(d)
        self.assertEqual(rec["chapters"]["ch1"]["by"], "llm")
        self.assertEqual(rec["chapters"]["ch1"]["ways"]["parseh"] > 0, True)
        self.assertNotIn("%s#0" % k, rec["chunks"], "the chunk is the LLM's now")
        self.assertIn("%s#0" % before[1]["key"], rec["chunks"])


class PaceStore(unittest.TestCase):
    """WHERE THE PACE IS KEPT: beside prefs.STORE (one store root, which every harness points), unless PACE_STORE is
    assigned.  In a fresh process, as a harness embedded in a .mjs runs: tests/gloss_llm_book.mjs and
    analysis_drive.mjs point prefs.STORE and not PACE_STORE, and wrote config/glosspace.json into the checkout."""

    def run_child(self, code):
        import subprocess
        head = "import sys; sys.path[:0] = %r\n" % [os.path.join(ROOT, "lib"), os.path.join(ROOT, "youtube", "lib")]
        out = subprocess.run([sys.executable, "-I", "-c", head + code], capture_output=True, text=True, timeout=120,
                             cwd=tempfile.gettempdir())
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout.strip()

    def test_left_alone_it_follows_prefs_store(self):
        tmp = tempfile.mkdtemp(prefix="parseh-pace-root-")
        self.addCleanup(shutil.rmtree, tmp, True)
        got = self.run_child("import prefs, glossjob\nprefs.STORE = %r\nprint(glossjob._pace_file())"
                             % os.path.join(tmp, "config", "prefs.json"))
        self.assertEqual(got, os.path.join(tmp, "config", "glosspace.json"))

    def test_assigned_it_wins(self):
        got = self.run_child("import prefs, glossjob\nprefs.STORE = '/nowhere/config/prefs.json'\n"
                             "glossjob.PACE_STORE = '/else/pace.json'\nprint(glossjob._pace_file())")
        self.assertEqual(got, "/else/pace.json")

class OwnDictionaryMissing(unittest.TestCase):
    """THE OWN DICTIONARIES A MEASURE WAS MADE WITH, NAMED WHERE THEY ARE MISSING (lib/glossquality.own_missing): a
    row is not reached without them, so the option names each one, by the registry's names, links to the door where
    it is fetched (Reading help, at the language's card), and, where the pair was measured with a dictionary, says
    that what was measured was measured with it.  What is installed is stood in for: dictionaries (bilingual) and a
    translator."""

    class Got(object):
        def names(self):
            return ["dictionary", "translator"]

        def as_json(self):
            return {"dictionary": {"bilingual": True}}

    def setUp(self):
        import glosslevels
        import glossquality
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        self.file = os.path.join(d, "q.json")
        self.rows([])
        for p in (mock.patch.object(glosslevels, "installed", lambda c, g, v=None: self.Got()),
                  mock.patch.object(glossjob, "_counts_line", lambda c, g: ""),
                  mock.patch.object(glossquality, "FILE", self.file)):
            p.start()
            self.addCleanup(p.stop)
        glossquality._CACHE.clear()
        self.addCleanup(glossquality._CACHE.clear)

    def rows(self, pairs):
        with open(self.file, "w", encoding="utf-8") as fh:
            json.dump({"v": 1, "rows": [{"pair": x, "parts": ["dictionary", "translator"], "set": "s", "chunks": 60,
                                         "right": 40, "usable": 10, "wrong": 10, "default": True} for x in pairs]}, fh)
        __import__("glossquality")._CACHE.clear()

    def missing(self, codes):
        import glossquality
        p = mock.patch.object(glossquality, "own_missing", lambda code, gloss: list(codes))
        p.start()
        self.addCleanup(p.stop)

    def test_the_learners_own_dictionary_is_named_and_the_measure_said_to_need_it(self):
        self.rows(["en-fr"])
        self.missing(["fr"])
        got = glossjob.installed("en", "fr")
        self.assertEqual(got["say"], "For English \u2192 French Parseh has dictionaries (bilingual) and a translator. "
                         "Not installed: the French dictionary in French, the word analyzer, translated sentences (a "
                         "corpus or a Words pack), a sentence model and a writing model. What was measured was "
                         "measured with the French dictionary in French.")
        self.assertEqual(got["own_missing"], [{"code": "fr", "name": "the French dictionary in French",
                                               "href": "/settings/reading-help/#lang-fr"}])
        self.assertFalse(got["measured"])
        self.assertEqual(got["way"], "llm")

    def test_both_named_and_both_said(self):
        self.rows(["fa-fr"])
        self.missing(["fa", "fr"])
        got = glossjob.installed("fa", "fr")
        self.assertIn("Not installed: the Persian dictionary in Persian, the French dictionary in French, the word "
                      "analyzer", got["say"])
        self.assertTrue(got["say"].endswith(" What was measured was measured with the Persian dictionary in Persian and the "
                                         "French dictionary in French."), got["say"])
        self.assertEqual([m["href"] for m in got["own_missing"]],
                         ["/settings/reading-help/#lang-fa", "/settings/reading-help/#lang-fr"])

    def test_never_measured_named_but_nothing_said_of_a_measure(self):
        self.missing(["fa"])
        got = glossjob.installed("fa", "en")
        self.assertIn("Not installed: the Persian dictionary in Persian,", got["say"])
        self.assertNotIn("measured", got["say"])

    def test_none_missing_the_sentence_is_as_it_was(self):
        self.rows(["en-fr"])
        self.missing([])
        got = glossjob.installed("en", "fr")
        self.assertEqual(got["own_missing"], [])
        self.assertIn("Not installed: the word analyzer,", got["say"])
        self.assertNotIn("What was measured", got["say"])
        self.assertEqual(got["way"], "own")


class StoredDoubt(unittest.TestCase):
    """THE STORED FORM OF THE DOUBT RECORD (TODOs/a0.8.7-lanes/SEAM-joint-division.md): note_landing writes
    glossing.json's evidence.en.doubt in the contract's form (glossing.evidence_stored), read back from a temp tree;
    with JOINT off the file is what it was."""

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="parseh-doubt-")
        self.addCleanup(shutil.rmtree, self.d, True)

    def read(self, joint, fail=False):
        import types
        s = "Most of the remaining women were quarrelling."
        tr = "بيشتر زن هاي باقيمانده با هم دعوا ميکردن"

        def distribute(code, gloss, sentence, chunks, translations, votes=None, **k):
            if fail:
                raise ZeroDivisionError
            return {"per": {}, "proposals": [
                {"provider": "nllb", "text": "بيشتر زن هاي باقيمانده", "stretches": [[0, 22]], "strength": 0.8,
                 "agreed": False, "unexpressed": False, "doubt": {"margin": 0.3, "sources": {"falls": 1.0},
                                                                   "translators": "one translator"}},
                {"provider": None, "text": "", "stretches": [], "strength": 0.0, "agreed": False,
                 "unexpressed": True, "doubt": {"translators": "neither says it"}}]}
        fake = types.ModuleType("glossdistribute")
        fake.distribute = distribute
        with mock.patch.dict(sys.modules, {"glossdistribute": fake}), mock.patch.object(glossing, "JOINT", joint), \
                mock.patch.object(glossing, "JUDGE", False):
            r = glossing.read_sentence("en", "fa", s, [[0, 27], [27, len(s)]],
                                       levels=["dictionary", "analyzer", "translator"], context={"translation": tr})
        return r

    def land(self, units):
        glossed = [{"key": k, "chunks": [dict(c, j=j) for j, c in enumerate(r["chunks"])], "words": r["words"]}
                   for k, r in units]
        written = [(k, j) for k, r in units for j in range(len(r["chunks"]))]
        glossjob.note_landing("book", self.d, written, "parseh", ["dictionary"], glossed, 1)
        with open(os.path.join(self.d, glossjob.RECORD), encoding="utf-8") as f:
            return json.load(f), open(os.path.join(self.d, glossjob.RECORD), "rb").read()

    def test_a_share_a_fell_back_chunk_and_one_the_division_did_not_make(self):
        on, failed, off = self.read(True), self.read(True, fail=True), self.read(False)
        rec, _raw = self.land([("ch1:1", on), ("ch1:2", failed), ("ch1:3", off)])
        doubt = lambda a: rec["chunks"][a]["evidence"]["en"].get("doubt")
        share = doubt("ch1:1#0")
        self.assertEqual((share["dv"], share["joint"], share["spoke"]), (1, "whole", "share"))
        self.assertEqual(share["share"], {"by": "nllb", "strength": 0.8, "margin": 0.3, "stretches": 1,
                                          "unexpressed": False, "translators": "one translator",
                                          "sources": {"falls": 1.0}})
        self.assertNotIn("text", json.dumps(share))                   # the memory form is never stored
        left = doubt("ch1:1#1")                                       # the share left it to the old path
        self.assertIn(left["spoke"], ("written", "composed"))
        self.assertTrue(left["share"]["unexpressed"])
        self.assertEqual(doubt("ch1:2#0"), {"dv": 1, "joint": "fell back", "fell": "ZeroDivisionError"})
        self.assertIsNone(doubt("ch1:3#0"))                           # JOINT off: no doubt, never "sure"
        self.assertIsNone(doubt("ch1:3#1"))

    def test_with_joint_off_the_file_is_what_it_was(self):
        off = self.read(False)
        _rec, raw = self.land([("ch1:1", off)])
        os.remove(os.path.join(self.d, glossjob.RECORD))
        with mock.patch.object(glossing, "evidence_stored", None):      # the landing before the stored form
            _rec, before = self.land([("ch1:1", off)])
        self.assertEqual(json.loads(raw)["chunks"], json.loads(before)["chunks"])
        a, b = json.loads(raw), json.loads(before)
        for x in (a, b):
            for o in x.get("chapters", {}).values():
                o.pop("at", None)
        self.assertEqual(a, b)


# glossing.json travels with the book and the video since the doubt record's contract (duty 5): test_glossdoubt.Carried


if __name__ == "__main__":
    unittest.main()
