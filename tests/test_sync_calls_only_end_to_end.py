#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A partner that only calls, between REAL installs over real TLS (a0.7.1, lane 1D).

    flock ~/.cache/parseh-suite.lock python3 -m unittest tests/test_sync_calls_only_end_to_end.py

Each install is a serve.py process in its own temporary tree
(tests/sync_harness.py):

  C  a computer that can build a book (its build faked, SYNC_JOBS_FAKE);
  D  a device that only calls (SYNC_DEVICE {"calls_only": true}), which cannot
     build, with "send" on;
  O  an older computer (SYNC_PROTOCOL=1: it answers exactly as an a0.7.0 one does).

D gives no address at pairing; the test then writes into C's peers.json, as
D's address, a REFUSING SOCKET that counts every connection made to it, so
that anything on C that tried to reach D would be counted.  It must stay 0
through everything: a document made on C reaching D, D's edit reaching C
(D's own sync: its pull, then its send), C's "Sync now" with D (refused in
words), a book build D lends to C (the book sent first, the job followed with
jobs.state, the PDF and the reader brought home by D's pull), and C's
scheduler running all the while.  Settings -> Devices on C lists D as a
partner that only calls; one that has not called lately is "away".

The protocol: C (protocol 2, a computer) pairs with O (protocol 1) and they
speak O's; D cannot, and is told in words that O must be updated first.
"""
import glob
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_sync_pairing import Install  # noqa: E402
from test_sync_end_to_end import ask   # noqa: E402

BOOK = "/books/italian/storia"
FAKE = {"deadline": 6, "caps_ttl": 1, "timeout": 4, "run_seconds": 1}
WAIT = 120


def until(what, test, wait=WAIT):
    end = time.time() + wait
    while time.time() < end:
        got = test()
        if got:
            return got
        time.sleep(0.5)
    raise AssertionError("waited %d s: %s" % (wait, what))


def text(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


class Refuser:
    """A socket that takes every connection, counts it, and closes it at once."""

    def __init__(self):
        self.count = 0
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(16)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while True:
            try:
                c, _ = self.sock.accept()
            except OSError:
                return
            self.count += 1
            c.close()

    def close(self):
        self.sock.close()


class CallsOnlyEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp(prefix="sync-calls-only-e2e-")
        cls.refuser = Refuser()
        can = dict(FAKE, caps={"latex": True, "reader": True})
        cannot = dict(FAKE, caps={"latex": False, "reader": True, "estimate": False}, no_numpy=True)
        cls.C = Install(cls.base, "C", env={"SYNC_JOBS_FAKE": json.dumps(can)})
        cls.D = Install(cls.base, "D", env={"SYNC_JOBS_FAKE": json.dumps(cannot),
                                            "SYNC_DEVICE": json.dumps({"calls_only": True})})
        cls.O = Install(cls.base, "O", env={"SYNC_PROTOCOL": "1"})
        try:
            for i in (cls.C, cls.D, cls.O):
                i.wait()
            st, offer = cls.C.dev("pair-start")
            assert st == 200, offer
            st, out = cls.D.dev("pair-enter", {"code": offer["said"], "address": "127.0.0.1:%d" % cls.C.port,
                                               "fingerprint": offer["fingerprint"]})
            assert st == 200, out
            cls.C_id = out["partner"]["id"]
            cls.D_id = cls.D.dev("state")[1]["this"]["install"]
        except Exception:
            cls.tearDownClass()
            raise
        # D said it gives no address; the counting socket stands where one would be
        peers = os.path.join(cls.C.tree, "config", "peers.json")
        with open(peers) as fh:
            doc = json.load(fh)
        rec = doc["partners"][cls.D_id]
        assert rec["addresses"] == [] and rec["device"]["calls_only"] is True, rec
        rec["addresses"] = ["127.0.0.1:%d" % cls.refuser.port]
        rec["last_ok"] = rec["addresses"][0]
        with open(peers, "w") as fh:
            json.dump(doc, fh)
        for inst, kw in ((cls.D, {"send": True}), (cls.C, {"send": False, "accept": True})):
            path = os.path.join(inst.tree, "config", "sync", "jobs-switches.json")
            with open(path, "w") as fh:
                json.dump(kw, fh)

    @classmethod
    def tearDownClass(cls):
        for i in (getattr(cls, "C", None), getattr(cls, "D", None), getattr(cls, "O", None)):
            if i:
                i.stop()
        cls.refuser.close()
        if os.environ.get("KEEP_SYNC_E2E"):
            print("trees kept in", cls.base)
        else:
            shutil.rmtree(cls.base, ignore_errors=True)

    def tearDown(self):
        self.assertEqual(self.refuser.count, 0, "C opened a connection to the device that only calls")

    def d_sync(self):
        st, out = self.D.dev("sync-now", {"partner": self.C_id})
        self.assertEqual(st, 200, out)

    def test_1_a_document_both_ways_and_C_never_calls(self):
        md = "---\ntitle: Only calls\nlanguage: italian\n---\n\n# Only calls\n\nUna frase.\n"
        st, out = ask(self.C, "POST", "/studio/api/docs", {"markdown": md})
        self.assertIn(st, (200, 201), out)
        made = glob.glob(os.path.join(self.C.tree, "library", "*", "*", "source.md"))
        self.assertEqual(len(made), 1, made)
        there = os.path.join(self.D.tree, os.path.relpath(made[0], self.C.tree))
        self.d_sync()
        until("the document on D", lambda: text(there) == text(made[0]))
        # an edit on D reaches C by D's own sync (its debounce, its pull, its send)
        doc_id = os.path.basename(os.path.dirname(there))
        st, out = ask(self.D, "PUT", "/studio/api/docs/%s" % doc_id,
                      {"markdown": md.replace("Una frase.", "Una frase, scritta su D.")})
        if st == 405:
            st, out = ask(self.D, "POST", "/studio/api/docs/%s" % doc_id,
                          {"markdown": md.replace("Una frase.", "Una frase, scritta su D.")})
        self.assertEqual(st, 200, out)
        until("D's edit on C", lambda: "scritta su D" in (text(made[0]) or ""))
        # C's own "Sync now" with D says why not, and calls nothing
        st, out = self.C.dev("sync-now", {"partner": self.D_id})
        self.assertEqual(st, 200, out)
        time.sleep(6)                          # C's scheduler has had every chance to call D

    def test_2_the_devices_page_says_it_only_calls_and_away(self):
        st, state = self.C.dev("state")
        p = [x for x in state["partners"] if x["id"] == self.D_id][0]
        self.assertTrue(p["device"]["calls_only"])
        self.assertIsNone(p["reachable"], "never tried, so never 'does not answer'")
        self.assertFalse(p["away"], "it called a moment ago")
        # (the page's words for it are driven in Chromium: tests/devices_page.mjs)
        # not heard from for two hours: away.  D is held still meanwhile (it is a live device that calls C, and each
        # call writes a fresh last_seen: one landing between the write below and the read made this red in a full
        # run, a0.7.3), and a call already on its way is given a second to land before the write
        import signal
        self.D.proc.send_signal(signal.SIGSTOP)
        time.sleep(1)
        peers = os.path.join(self.C.tree, "config", "peers.json")
        with open(peers) as fh:
            doc = json.load(fh)
        keep = doc["partners"][self.D_id]["last_seen"]
        doc["partners"][self.D_id]["last_seen"] = time.time() - 2 * 3600
        with open(peers, "w") as fh:
            json.dump(doc, fh)
        try:
            st, state = self.C.dev("state")
            p = [x for x in state["partners"] if x["id"] == self.D_id][0]
            self.assertTrue(p["away"], p)
            self.assertIsNone(p["reachable"])
        finally:
            with open(peers) as fh:
                doc = json.load(fh)
            doc["partners"][self.D_id]["last_seen"] = keep
            with open(peers, "w") as fh:
                json.dump(doc, fh)
            self.D.proc.send_signal(signal.SIGCONT)

    def test_3_a_book_build_lent_by_the_device(self):
        d = os.path.join(self.D.tree, "root", "books", "italian", "storia")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "book.json"), "w") as fh:
            json.dump({"title": "Storia", "language": "italian"}, fh)
        with open(os.path.join(d, "ch1.tex"), "w") as fh:
            fh.write("Una storia.\n")
        st, out = ask(self.D, "POST", BOOK + "/__build", {"what": "pdf"})
        self.assertEqual(st, 409, out)
        self.assertEqual([p["id"] for p in out["jobs"]["send"]], [self.C_id])
        st, out = ask(self.D, "POST", BOOK + "/__build", {"what": "pdf", "send_to": self.C_id})
        self.assertEqual(st, 202, out)
        jid = out["job"]["id"]

        def done():
            st, j = ask(self.D, "GET", "/__jobs/state?id=" + jid)
            return j.get("state") == "done" and j
        j = until("the job done", done)
        self.assertEqual(j["taken_by"], self.C_id)
        self.assertTrue(os.path.isfile(os.path.join(self.C.tree, "root", "books", "italian", "storia",
                                                    "ch1.tex")), "D sent the book before C built it")
        with open(os.path.join(d, "storia.pdf"), "rb") as fh:
            self.assertEqual(fh.read(), b"%PDF-1.5 built by " + self.C_id.encode() + b"\n")
        with open(os.path.join(d, "reader", "index.html")) as fh:
            self.assertIn(self.C_id, fh.read())

    def test_4_protocol_an_older_computer(self):
        # a computer pairs with an a0.7.0 one: they speak its protocol, for all that worked
        st, offer = self.O.dev("pair-start")
        self.assertEqual(st, 200, offer)
        st, out = self.C.dev("pair-enter", {"code": offer["said"], "address": "127.0.0.1:%d" % self.O.port,
                                            "fingerprint": offer["fingerprint"]})
        self.assertEqual(st, 200, out)
        self.assertEqual(out["partner"]["protocol"], 1)
        md = "---\ntitle: Old friend\nlanguage: italian\n---\n\n# Old friend\n\nUno.\n"
        st, made = ask(self.O, "POST", "/studio/api/docs", {"markdown": md})
        self.assertIn(st, (200, 201), made)
        until("O's document on C", lambda: [p for p in glob.glob(os.path.join(self.C.tree, "library", "*", "*",
                                                                                "source.md"))
                                             if "Old friend" in (text(p) or "")])
        # the device that only calls is told, in words, that O must be updated first
        st, offer = self.O.dev("pair-start")
        st, out = self.D.dev("pair-enter", {"code": offer["said"], "address": "127.0.0.1:%d" % self.O.port,
                                            "fingerprint": offer["fingerprint"]})
        self.assertEqual(st, 409, out)
        self.assertIn("runs an older Parseh (version 1 of the sync protocol)", out["error"])
        self.assertIn("update Parseh on", out["error"])
        self.assertIn("first", out["error"])
        self.assertTrue(self.O.dev("state")[1]["pairing"] > 0, "the code was not spent")


if __name__ == "__main__":
    unittest.main(verbosity=2)
