#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""ONE RECORD FROM A SYNC'S START TO ITS END, between two computers (a0.7.5, P1; docs/sync.md "The session").

Two REAL installs (tests/sync_harness.py over TLS, as tests/test_sync_end_to_end.py), every answer of their
progress snapshot written down (tests/work_record.py: a snapshot every 0.2 s and the long poll):

  (a) the pairing alone starts the first sync on the computer that typed the code, at once (not at the
      scheduler's next look); through it, the partner's pull back that the nudge asks for, and the end, each
      computer goes idle exactly once, at the end, and each record keeps its id while it lives (an id that has
      gone never comes back);
  (b) a change on B: B pulls, nudges A, and A's pull back is KILLED in the middle of its write (SIGKILL, its
      journal on disk: tests/applyhold.py), then A starts again.  The start's recovery says "recovering" in
      that same session's record, the sync goes on in it, and on both computers it is ONE record, ONE id,
      idle once at the end -- the kill and the restart included.
And the two do not pull from each other for ever: after the last sync each side stays idle.
"""
import os
import shutil
import signal
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "tests")
from two.pairing import Install  # noqa: E402
from two.exchange import ask, sources, until  # noqa: E402
import work_record  # noqa: E402


class Recorder:
    def __init__(self, inst, path):
        self.path, self.stop_file = path, path + ".stop"
        self.base = "http://127.0.0.1:%d" % inst.port
        self.t = threading.Thread(target=work_record.record, args=(self.base, path),
                                  kwargs={"devices": True, "stop": self.stop_file}, daemon=True)
        self.t.start()

    def lines(self, since=0.0):
        try:
            return [x for x in work_record.load(self.path) if x["t"] >= since]
        except (OSError, ValueError):
            return []

    def stop(self):
        with open(self.stop_file, "w") as fh:
            fh.write("stop")
        self.t.join(60)


def idle_for(rec, seconds, since):
    def quiet():
        lines = [x for x in rec.lines(since) if "error" not in x]
        recent = [x for x in lines if x["t"] > time.time() - seconds]
        return len(recent) > 3 and not any(x["busy"] for x in recent) and any(x["busy"] for x in lines)
    until("%s idle for %d s" % (rec.path, seconds), quiet)


def contiguous(lines):
    """-> the ids that went and came back (a record whose id changed is one that went and another that came).  An answer
    older than one already written down is left out, as in analyse(): of two asked at once the older may come last, and
    it then shows a record that has ended."""
    seen, gone, back = set(), set(), set()
    for x in work_record.current(lines):
        now = {w.get("id") for w in x["work"] if w.get("what") == "sync"}
        back |= now & gone
        gone |= seen - now
        seen |= now
        gone -= now
    return back


class OneRecord(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp(prefix="sync-one-record-")
        env = {"SYNC_APPLY_HOLD": "1"}
        cls.env = env
        cls.A = Install(cls.base, "A", env)
        cls.B = Install(cls.base, "B", env)
        try:
            cls.A.wait()
            cls.B.wait()
        except Exception:
            cls.tearDownClass()
            raise
        cls.rA = Recorder(cls.A, os.path.join(cls.base, "A-work.jsonl"))
        cls.rB = Recorder(cls.B, os.path.join(cls.base, "B-work.jsonl"))

    @classmethod
    def tearDownClass(cls):
        for r in (getattr(cls, "rA", None), getattr(cls, "rB", None)):
            if r:
                r.stop()
        for i in (getattr(cls, "A", None), getattr(cls, "B", None)):
            if i:
                i.stop()
        if os.environ.get("KEEP_SYNC_E2E"):
            print("trees kept in", cls.base)
        else:
            shutil.rmtree(cls.base, ignore_errors=True)

    def said(self, name, lines):
        a = work_record.analyse(lines)
        print("%s: %d answers (%d failed), idle %d time(s) after the sync first showed, ids %s" % (
            name, a["answers"], a["errors"], len(a["idle_after"]), a["ids"]), flush=True)
        return a

    def test_1_pairing_and_the_first_sync(self):
        md = "---\ntitle: One record\nlanguage: italian\n---\n\n# One record\n\nUna frase.\n"
        st, out = ask(self.A, "POST", "/studio/api/docs", {"markdown": md})
        self.assertIn(st, (200, 201), out)
        made = sources(self.A)
        self.assertEqual(len(made), 1, made)
        time.sleep(8)       # the document settled on A (its own writes recorded) before the pairing: another piece of work
        start = time.time()
        self.assertFalse(any(x.get("busy") for x in self.rB.lines(start - 1)), "B is idle before the pairing")
        st, offer = self.A.dev("pair-start")
        self.assertEqual(st, 200, offer)
        st, got = self.B.dev("pair-enter", {"code": offer["said"], "address": "127.0.0.1:%d" % self.A.port,
                                            "fingerprint": offer["fingerprint"]})
        self.assertEqual(st, 200, got)
        paired = time.time()
        there = os.path.join(self.B.tree, os.path.relpath(made[0], self.A.tree))
        until("the document on B", lambda: os.path.isfile(there))
        first = next((x for x in self.rB.lines(start) if x.get("busy")), None)
        self.assertIsNotNone(first)
        self.assertLess(first["t"] - paired, 1.5, "B says its first sync within 1.5 s of the pairing")
        idle_for(self.rA, 8, start)
        idle_for(self.rB, 8, start)
        for name, rec in (("A", self.rA), ("B", self.rB)):
            lines = rec.lines(start)
            a = self.said(name, lines)
            self.assertEqual(len(a["idle_after"]), 1, "%s went idle once, at the end" % name)
            self.assertFalse(a["end_busy"])
            # one small document: each side waiting for the other's session until both lapsed took 65 s (REMOTE_LAPSE
            # is 32 s; an ordinary run is 2-4 s)
            self.assertLess(a["idle_after"][0] - a["busy_first"], 25, "%s: over when it is over" % name)
            self.assertEqual(contiguous(lines), set(), "%s: no record's id went and came back" % name)
        # and they do not pull from each other for ever: quiet for a while after the end
        time.sleep(10)
        for name, rec in (("A", self.rA), ("B", self.rB)):
            self.assertFalse(any(x.get("busy") for x in rec.lines(time.time() - 9)), "%s stays idle" % name)

    def test_2_killed_in_the_middle_of_its_write(self):
        cls = type(self)
        with open(os.path.join(self.A.tree, "hold-apply"), "w") as fh:
            fh.write("doc:")
        with open(os.path.join(self.A.tree, "recover-delay"), "w") as fh:
            fh.write("4")
        start = time.time()
        md = "---\ntitle: Made on B\nlanguage: italian\n---\n\n# Made on B\n\nUn'altra frase.\n"
        before = set(sources(self.B))
        st, out = ask(self.B, "POST", "/studio/api/docs", {"markdown": md})
        self.assertIn(st, (200, 201), out)
        made = sorted(set(sources(self.B)) - before)
        self.assertEqual(len(made), 1, made)
        until("A's write held", lambda: os.path.isfile(os.path.join(self.A.tree, "apply-held")))
        held = [x for x in self.rA.lines(start) if "error" not in x and x["work"]]
        ids_before = {w["id"] for x in held for w in x["work"] if w.get("what") == "sync"}
        os.kill(self.A.proc.pid, signal.SIGKILL)
        self.A.proc.wait(10)
        self.A.log.close()
        cls.A = self.A.__class__(self.base, "A", self.env, port=self.A.port)
        self.A = cls.A
        self.A.wait()
        there = os.path.join(self.A.tree, os.path.relpath(made[0], self.B.tree))
        until("the document cut in its write is on A", lambda: os.path.isfile(there))
        idle_for(self.rA, 8, start)
        idle_for(self.rB, 8, start)
        a_lines, b_lines = self.rA.lines(start), self.rB.lines(start)
        a, b = self.said("A", a_lines), self.said("B", b_lines)
        self.assertGreater(a["errors"], 0, "A was down for a while")
        self.assertEqual(len(a["idle_after"]), 1, "A went idle once, at the end: kill and restart included")
        self.assertEqual(len(b["idle_after"]), 1, "B went idle once, at the end")
        self.assertEqual(len(a["ids"]), 1, "one record on A, its id kept across the kill: %s" % a["ids"])
        self.assertEqual(a["ids"], b["ids"], "the same id on B")
        self.assertEqual(set(a["ids"]), ids_before, "the id A had before the kill")
        phases = [w["phase"] for x in a_lines if "error" not in x for w in x["work"]]
        self.assertIn("recovering", phases, "A's start says it finishes the cut write")
        self.assertIn("recovering", [w["phase"] for x in b_lines if "error" not in x for w in x["work"]],
                      "and B hears it")
        self.assertFalse(os.path.exists(os.path.join(self.A.tree, "config", "sync", "applying.json")))
