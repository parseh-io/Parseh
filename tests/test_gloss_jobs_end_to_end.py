#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A stretch glossed by Parseh on another computer: the `gloss` job (a0.8.7, the pages lane's part A), between two
REAL installs paired over real TLS (tests/sync_harness.py), by the a0.7.0 jobs contract (docs/sync.md "Jobs").

    flock ~/.cache/parseh-suite.lock python3 -m unittest tests/test_gloss_jobs_end_to_end.py

B has "send" on and no dictionary for Persian, so Parseh cannot gloss there; A accepts and glosses with the stand-in
seam (SYNC_JOBS_FAKE "gloss": tests/glossjob_harness.py's, made-up glosses, a few hundredths of a second a sentence).
Everything else is real: the reader's own door (__glossjob/start, with and without send_to), the capabilities that
say A can gloss the pair and at which levels, the offer, the exchange that brings B's book to A, the job's progress
in words, the glosses back on B by ordinary sync with the book's glossing.json, and the reader as the job's files.

  1. B's door answers 409 with "Send to A", A named as able, its levels for the pair said;
  2. sent: the job waits ("waiting for a computer"), then A takes it and says how far it is; done, B's ch1.tex has
     A's glosses, B's glossing.json says they were Parseh's, and B's reader carries them.
"""
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
from test_sync_pairing import Install  # noqa: E402
from test_sync_end_to_end import ask  # noqa: E402
from test_sync_jobs_end_to_end import until, switches  # noqa: E402
import texwrite as X  # noqa: E402

READER = "/books/persian/mini-fa/reader/"
FAKE = {"deadline": 6, "caps_ttl": 1, "timeout": 4}
GLOSS = ("en", "tr", "voc", "kana")


def blank_book(tree):
    """The Persian fixture book in B's shelf, every gloss taken off, its reader built."""
    src = Path(HERE) / "fixtures" / "books" / "persian" / "mini-fa"
    d = Path(tree) / "root" / "books" / "persian" / "mini-fa"
    shutil.copytree(src, d, ignore=shutil.ignore_patterns("reader", "*.pdf", "*.aux", "*.log", "*.toc",
                                                          "glossing.json"))
    p = str(d / "ch1.tex")
    for k, r in enumerate(X.read_chunks(p)):
        if r["macro"] != "chp":
            X.edit_chunk(p, k, {f: "" for f in GLOSS if f in r["fields"]})
    import mobile_harness
    mobile_harness.built_reader(d)
    return d


class GlossJob(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp(prefix="gloss-jobs-e2e-")
        can = dict(FAKE, gloss=0.05, caps={"reader": True})
        cannot = dict(FAKE, gloss_none=True, caps={"reader": True})
        cls.A = Install(cls.base, "A", env={"SYNC_JOBS_FAKE": json.dumps(can)})
        cls.B = Install(cls.base, "B", env={"SYNC_JOBS_FAKE": json.dumps(cannot)})
        try:
            cls.A.wait()
            cls.B.wait()
            st, offer = cls.A.dev("pair-start")
            assert st == 200, offer
            st, out = cls.B.dev("pair-enter", {"code": offer["said"], "address": "127.0.0.1:%d" % cls.A.port,
                                               "fingerprint": offer["fingerprint"]})
            assert st == 200, out
            cls.A_id = out["partner"]["id"]
        except Exception:
            cls.tearDownClass()
            raise
        switches(cls.B, send=True)
        switches(cls.A, send=False, accept=True)
        cls.book = blank_book(cls.B.tree)
        cls.recs = X.read_chunks(str(cls.book / "ch1.tex"))

    @classmethod
    def tearDownClass(cls):
        for i in (getattr(cls, "A", None), getattr(cls, "B", None)):
            if i:
                i.stop()
        if os.environ.get("KEEP_SYNC_E2E"):
            print("trees kept in", cls.base)
        else:
            shutil.rmtree(cls.base, ignore_errors=True)

    def job(self, jid):
        st, j = ask(self.B, "GET", "/__jobs/state?id=" + jid)
        self.assertEqual(st, 200, j)
        return j

    def test_1_the_door_offers_the_computer_that_can_and_the_job_comes_back(self):
        last = len(self.recs) - 1
        st, j = ask(self.B, "POST", READER + "__glossjob/state", {})
        self.assertEqual(st, 200, j)
        self.assertFalse(j["installed"]["can"], "B has no dictionary for Persian: %r" % j["installed"])
        self.assertTrue(j.get("sends"), "and it says the work can be sent: %r" % j)
        st, out = ask(self.B, "POST", READER + "__glossjob/start", {"first": 0, "last": last})
        self.assertEqual(st, 409, out)
        self.assertEqual(out["jobs"]["kind"], "gloss")
        a = [p for p in out["jobs"]["send"] if p["id"] == self.A_id]
        self.assertEqual(len(a), 1, out)
        self.assertTrue(a[0]["can"], "A can gloss Persian into English: %r" % a)
        st, out = ask(self.B, "POST", READER + "__glossjob/start", {"first": 0, "last": last, "send_to": self.A_id})
        self.assertEqual(st, 202, out)
        jid = out["job"]["id"]
        self.assertIn(out["job"]["say"], ("waiting for a computer",) + tuple("on " + n for n in ("A",)), out)
        said = set()

        def ended():
            j = self.job(jid)
            said.add(j.get("say") or "")
            return j["state"] in ("done", "failed", "cancelled") and j
        j = until("the gloss job ended", ended, wait=180)
        self.assertEqual(j["state"], "done", j)
        self.assertEqual(j["taken_by"], self.A_id)
        self.assertTrue(any(" of " in s and "sentence" in s for s in said), "how far it is, in words: %r" % said)
        # the glosses on B, by ordinary sync
        def glossed():
            recs = X.read_chunks(str(self.book / "ch1.tex"))
            return all(r["en"] for r in recs if r["macro"] != "chp") and recs
        recs = until("the glosses on B", glossed, wait=60)
        rec = until("glossing.json on B", lambda: (self.book / "glossing.json").is_file() and
                    json.loads((self.book / "glossing.json").read_text(encoding="utf-8")), wait=60)
        self.assertEqual(rec["chapters"]["ch1"]["by"], "parseh")
        html = until("B's reader with them", lambda: (lambda t: recs[1]["en"] in t and t)(
            (self.book / "reader" / "index.html").read_text(encoding="utf-8")), wait=60)
        self.assertIn(recs[1]["en"], html)
        st, state = ask(self.B, "POST", READER + "__glossjob/state", {})
        self.assertEqual(st, 200, state)

    def test_2_the_capabilities_say_the_levels_per_pair(self):
        st, out = ask(self.B, "POST", READER + "__glossjob/start", {"first": 0, "last": 0})
        self.assertEqual(st, 409, out)
        a = [p for p in out["jobs"]["send"] if p["id"] == self.A_id][0]
        self.assertEqual(a.get("levels"), ["dictionary"], "A's levels for fa-en, as it said them: %r" % a)


if __name__ == "__main__":
    unittest.main()
