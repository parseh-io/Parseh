#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""What a GIVING install answers, and what a taking one refuses, for a dictionary copied on request (a0.8.7,
lib/owncopy.py; docs/dictionary.md "A copy from a paired computer"). In one process: the ops called as the
transport calls them, the taker's calls routed to them (no TLS: tests/test_owncopy.py has the real pairing).

  - only the registry's own-language dictionaries are given: a key or a file name from the request is never joined
    into a path; "../config/x", an unknown key, a wrong file name answer "not found";
  - an install whose "accept jobs from paired devices" is off gives nothing;
  - the taker asks the room before the first piece, and refuses in words when the rest of the file would not fit;
  - a file that changes on the giver while it is copied ends the copy with the reason, and nothing mixed is kept.
"""
import contextlib
import io
import os
import shutil
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import dictdoor_harness  # noqa: E402
import lookup  # noqa: E402
import lookuppage  # noqa: E402
import owncopy  # noqa: E402
import syncjobs  # noqa: E402
import synclog  # noqa: E402
import syncpeer  # noqa: E402

FA = "fa.own.wiktionary.db"


class Giver(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="owncopy-giver-", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
        self.give = os.path.join(self.tmp, "give")
        self.take = os.path.join(self.tmp, "take")
        os.makedirs(self.take)
        with contextlib.redirect_stdout(io.StringIO()):
            dictdoor_harness.fixture(self.give)
        with open(os.path.join(self.tmp, "secret.json"), "w") as f:
            f.write('{"not": "yours"}')
        self.old = (lookup.DICT_DIR, synclog.HOME, syncjobs.switches, syncjobs._partners, owncopy._call,
                    lookuppage.disk_free, owncopy.PIECE)
        lookup.DICT_DIR = self.give
        synclog.HOME = os.path.join(self.tmp, "sync")
        self.accept = True
        syncjobs.switches = lambda: {"send": True, "accept": self.accept}
        syncjobs._partners = lambda: [{"id": "giver", "name": "the giver"}]
        owncopy.PIECE = 8192
        self.hook = None

        def call(pid, op, payload, timeout):          # the taker's call, answered by the giver's op in its dict/
            here = lookup.DICT_DIR
            lookup.DICT_DIR = self.give
            try:
                if self.hook:
                    self.hook(op, payload)
                doc, body = owncopy.OPS[op]("taker", dict(payload), None)
            finally:
                lookup.DICT_DIR = here
            if doc.get("refused"):
                raise syncpeer.Refused(doc["refused"])
            return doc, body
        owncopy._call = call

    def tearDown(self):
        (lookup.DICT_DIR, synclog.HOME, syncjobs.switches, syncjobs._partners, owncopy._call,
         lookuppage.disk_free, owncopy.PIECE) = self.old
        owncopy._STATES.clear()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def op(self, name, payload):
        return owncopy.OPS[name]("taker", payload, None)

    def taken(self, key="fa.wiktionary"):
        lookup.DICT_DIR = self.take
        owncopy.start(key, "giver")
        end = time.time() + 30
        while time.time() < end:
            st = owncopy.states().get(key) or {}
            if st.get("state") in ("done", "refused", "stopped"):
                return st
            time.sleep(0.05)
        self.fail("never ended: %r" % st)

    # ---- (1) only the registry's files, no path from the request
    def test_nothing_outside_the_registry(self):
        for key in ("../secret.json", "../config/x", "fa/../../secret", "fa.nothing", "xx.wiktionary", "", "fa"):
            for name in ("owndict.digest", "owndict.blob"):
                doc, body = self.op(name, {"key": key, "id": key, "inner": FA, "offset": 0, "length": 64})
                self.assertEqual((doc.get("ok"), doc.get("error"), body), (False, "not found", None), (name, key, doc))
        for inner in ("../secret.json", "../../secret.json", "/etc/passwd", "it.own.wiktionary.db", ""):
            doc, body = self.op("owndict.blob", {"id": "fa.wiktionary", "inner": inner, "offset": 0, "length": 64})
            self.assertEqual((doc.get("error"), body), ("not found", None), inner)
        shutil.copy(os.path.join(self.give, FA), os.path.join(self.give, "zz.own.evil.db"))
        doc, _ = self.op("owndict.have", {})
        self.assertEqual(sorted(f["key"] for f in doc["files"]), ["fa.wiktionary", "it.wiktionary"])

    # ---- (2) the giver's switch
    def test_accept_off_gives_nothing(self):
        self.accept = False
        doc, _ = self.op("owndict.have", {})
        self.assertEqual(doc.get("files"), [])
        self.assertFalse(doc.get("ok"))
        self.assertIn("accept jobs", doc.get("error", ""))
        for name in ("owndict.digest", "owndict.blob"):
            doc, body = self.op(name, {"key": "fa.wiktionary", "id": "fa.wiktionary", "inner": FA, "offset": 0})
            self.assertFalse(doc.get("ok"))
            self.assertIsNone(body)

    # ---- (3) the room, asked before the first piece
    def test_no_room_refused_before_any_piece(self):
        asked = []
        self.hook = lambda op, payload: asked.append(op)
        lookuppage.disk_free = lambda folder: 1000
        st = self.taken()
        self.assertEqual(st["state"], "refused", st)
        self.assertIn("free", st["said"])
        self.assertNotIn("owndict.blob", asked)
        self.assertEqual(os.listdir(self.take), [])
        self.assertEqual([n for n in os.listdir(os.path.join(synclog.HOME, "owncopy"))], [])

    # ---- (4) a file that changes on the giver while it is read
    def test_a_file_rebuilt_mid_copy_ends_it(self):
        n = []

        def rebuild(op, payload):
            if op == "owndict.blob":
                n.append(1)
                if len(n) == 3:                        # the giver's file rebuilt after two pieces
                    p = os.path.join(self.give, FA)
                    with open(p, "ab") as f:
                        f.write(b"\0" * 4096)
        self.hook = rebuild
        st = self.taken()
        self.assertEqual(st["state"], "refused", st)
        self.assertIn("changed", st["said"])
        self.assertEqual(os.listdir(self.take), [])
        self.assertEqual(os.listdir(os.path.join(synclog.HOME, "owncopy")), [])

    def test_a_plain_copy_still_works(self):
        st = self.taken()
        self.assertEqual(st["state"], "done", st)
        with open(os.path.join(self.give, FA), "rb") as a, open(os.path.join(self.take, FA), "rb") as b:
            self.assertEqual(a.read(), b.read())


if __name__ == "__main__":
    unittest.main()
