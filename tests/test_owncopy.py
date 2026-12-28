#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A copy of an own-language dictionary from a paired computer (a0.8.7, docs/dictionary.md "A copy from a paired
computer"; the owner: "Yes, allow the copy").

Two WHOLE installs (tests/test_sync_pairing.py's Install: serve.main over TLS, every store in its tree), on the
memory disk, paired through the real pairing. A holds tests/dictdoor_harness.py's fixture (Persian, and Italian
re-stamped as built by older rules); B holds nothing. Asked of B, through its own page routes:

  - B lists A's Persian file, with its size, beside the Get of the source; Italian is listed refused, in words;
  - the copy is cut once mid-way (A stopped by SIGSTOP): B says how far it got, nothing is in its dict/, and the
    next press continues from where it stopped -- the file in B's dict/ is A's, byte for byte, and B's door reads it;
  - a damaged transfer (a .part whose bytes are not the stated file) is dropped, and nothing reaches dict/;
  - a file built by older rules is refused with the reason in words;
  - Update names who has the newer one.

    python3 -m unittest tests.test_owncopy
"""
import hashlib
import json
import os
import shutil
import signal
import sqlite3
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
from test_sync_pairing import Install  # noqa: E402
import dictdoor_harness  # noqa: E402

FA = "fa.own.wiktionary.db"
IT = "it.own.wiktionary.db"


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class OwnCopy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        mem = "/dev/shm" if os.path.isdir("/dev/shm") else None
        cls.base = tempfile.mkdtemp(prefix="owncopy-", dir=mem)
        a_dict, b_dict = os.path.join(cls.base, "A", "dict"), os.path.join(cls.base, "B", "dict")
        os.makedirs(b_dict)
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            dictdoor_harness.fixture(a_dict)
        c = sqlite3.connect(os.path.join(a_dict, IT))             # Italian: as if built by older rules
        c.execute("UPDATE meta SET value='1' WHERE key='rules'")
        c.commit()
        c.close()
        cls.giving(a_dict, True)                             # A gives only where it accepts jobs (Settings -> Devices)
        # small pieces, each slowed on the giver, a short wait on the taker: a cut can land mid-way
        cls.A = Install(cls.base, "A", {"OWNCOPY_SLOW": "0.25"})
        cls.B = Install(cls.base, "B", {"OWNCOPY_PIECE": "8192", "OWNCOPY_WAIT": "2"})
        try:
            cls.A.wait()
            cls.B.wait()
            st, offer = cls.A.dev("pair-start")
            assert st == 200, offer
            st, out = cls.B.dev("pair-enter", {"code": offer["said"], "address": "127.0.0.1:%d" % cls.A.port,
                                               "fingerprint": offer["fingerprint"]})
            assert st == 200, out
            cls.a_id = cls.B.dev("state")[1]["partners"][0]["id"]
            cls.a_name = cls.B.dev("state")[1]["partners"][0]["name"]
        except Exception:
            cls.tearDownClass()
            raise
        cls.a_dict, cls.b_dict = a_dict, b_dict

    @staticmethod
    def giving(a_dict, on):
        path = os.path.join(os.path.dirname(a_dict), "config", "sync", "jobs-switches.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            json.dump({"send": True, "accept": on}, fh)

    @classmethod
    def tearDownClass(cls):
        for x in ("A", "B"):
            if hasattr(cls, x):
                getattr(cls, x).stop()
        shutil.rmtree(cls.base, ignore_errors=True)

    def get(self, route):
        return json.loads(self.B.post_get(route))

    def copying(self, key, until, ms=60000):
        end = time.time() + ms / 1000
        while time.time() < end:
            st = (self.get("/dictionary/api/copying").get("copying") or {}).get(key) or {}
            if until(st):
                return st
            time.sleep(0.2)
        self.fail("%s never got there: %r" % (key, st))

    def own_files(self):
        return sorted(n for n in os.listdir(self.b_dict) if n.endswith(".db"))

    def test_1_listed_with_size_and_italian_refused(self):
        got = self.get("/dictionary/api/copies?lang=fa")
        rows = got["keys"]["fa.wiktionary"]["from"]
        self.assertEqual([r["id"] for r in rows], [self.a_id])
        self.assertEqual(rows[0]["size"], os.path.getsize(os.path.join(self.a_dict, FA)))
        # both installs are on this machine and carry its name: the choice tells them apart by the start of the id
        self.assertEqual(rows[0]["name"], "%s (%s)" % (self.a_name, self.a_id[:4]))
        self.assertFalse(rows[0]["refused"])
        it = self.get("/dictionary/api/copies?lang=it")["keys"]["it.wiktionary"]["from"][0]
        self.assertIn("older rules", it["refused"])

    def test_2_a_cut_then_continued(self):
        st, out = self.B.post("/dictionary/api/copy", {"key": "fa.wiktionary", "computer": self.a_id})
        self.assertEqual(st, 200, out)
        self.copying("fa.wiktionary", lambda s: s.get("state") == "copying" and (s.get("done") or 0) >= 16384)
        os.kill(self.A.proc.pid, signal.SIGSTOP)                  # the giver goes silent mid-way
        try:
            cut = self.copying("fa.wiktionary", lambda s: s.get("state") in ("stopped", "refused", "done"))
            self.assertEqual(cut["state"], "stopped", cut)
            self.assertGreater(cut["done"], 0)
            self.assertLess(cut["done"], cut["size"])
            self.assertIn(self.a_name, cut["said"])
            self.assertEqual(self.own_files(), [], "a cut transfer left a file in dict/")
        finally:
            os.kill(self.A.proc.pid, signal.SIGCONT)
        st, out = self.B.post("/dictionary/api/copy", {"key": "fa.wiktionary", "computer": self.a_id})
        self.assertEqual(st, 200, out)
        done = self.copying("fa.wiktionary", lambda s: s.get("state") in ("done", "refused", "stopped"), 120000)
        self.assertEqual(done["state"], "done", done)
        self.assertGreaterEqual(done["resumed_from"], cut["done"] - 8192)
        self.assertEqual(sha(os.path.join(self.b_dict, FA)), sha(os.path.join(self.a_dict, FA)))
        hit = self.get("/dictionary/api/search?lang=fa&q=%s" % "%D8%AF%D8%B3%D8%AA")
        self.assertEqual(hit["entries"][0]["headword"], "دست")
        # the credit is the source's, as on the computer that built it
        src = [s for s in hit["sources"] if s["id"] == "fa.wiktionary"][0]
        self.assertEqual(src["licence"], "CC BY-SA 4.0")
        self.assertTrue(src["installed"])

    def test_3_a_damaged_transfer_reaches_nothing(self):
        if os.path.exists(os.path.join(self.b_dict, FA)):
            os.unlink(os.path.join(self.b_dict, FA))
        size = os.path.getsize(os.path.join(self.a_dict, FA))
        home = os.path.join(self.base, "B", "config", "sync", "owncopy")
        os.makedirs(home, exist_ok=True)
        dig = sha(os.path.join(self.a_dict, FA))
        with open(os.path.join(home, "fa.wiktionary.%s.part" % dig), "wb") as f:
            f.write(b"\0" * size)                                 # every byte here, none of them right
        st, out = self.B.post("/dictionary/api/copy", {"key": "fa.wiktionary", "computer": self.a_id})
        self.assertEqual(st, 200, out)
        bad = self.copying("fa.wiktionary", lambda s: s.get("state") in ("done", "refused", "stopped"))
        self.assertEqual(bad["state"], "refused", bad)
        self.assertIn("damaged", bad["said"])
        self.assertEqual(self.own_files(), [])
        self.assertEqual([n for n in os.listdir(home) if n.startswith("fa.wiktionary.")], [])

    def test_4_older_rules_refused_in_words(self):
        st, out = self.B.post("/dictionary/api/copy", {"key": "it.wiktionary", "computer": self.a_id})
        got = out if st != 200 else self.copying("it.wiktionary", lambda s: s.get("state") in ("done", "refused"))
        said = got.get("said") or got.get("error") or ""
        self.assertIn("older rules", said)
        self.assertNotIn(IT, self.own_files())

    def test_5_update_says_who_has_the_newer_one(self):
        st, out = self.B.post("/dictionary/api/copy", {"key": "fa.wiktionary", "computer": self.a_id})
        self.copying("fa.wiktionary", lambda s: s.get("state") == "done", 120000)
        same = self.get("/dictionary/api/copies?lang=fa")["keys"]["fa.wiktionary"]
        self.assertFalse(same["from"][0]["newer"])
        self.assertFalse(same["source_newer"])
        c = sqlite3.connect(os.path.join(self.b_dict, FA))       # B's copy now older than A's
        c.execute("UPDATE meta SET value='20251101' WHERE key='revision'")
        c.commit()
        c.close()
        older = self.get("/dictionary/api/copies?lang=fa")["keys"]["fa.wiktionary"]
        self.assertTrue(older["from"][0]["newer"])
        self.assertTrue(older["source_newer"])

    def test_6_a_computer_that_accepts_no_jobs_gives_nothing(self):
        self.giving(self.a_dict, False)
        try:
            rows = self.get("/dictionary/api/copies?lang=fa")["keys"]["fa.wiktionary"]["from"]
            self.assertEqual(rows, [])
            st, out = self.B.post("/dictionary/api/copy", {"key": "it.wiktionary", "computer": self.a_id})
            got = out if st != 200 else self.copying("it.wiktionary", lambda s: s.get("state") in ("done", "refused"))
            self.assertIn("accept jobs", got.get("said") or got.get("error") or "")
        finally:
            self.giving(self.a_dict, True)


if __name__ == "__main__":
    unittest.main()
