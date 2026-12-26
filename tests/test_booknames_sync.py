#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A BOOK'S LIST OF NAMES BETWEEN TWO INSTALLS (a0.8.7, lib/booknames.py): two REAL installs paired over real TLS
(tests/sync_harness.py, each in its own temporary tree, as tests/test_sync_end_to_end.py), the list changed through
the names page's own door (/names/api/change) on one:

  * a name added on A reaches B, with its spelling;
  * a name taken off on B reaches A, and A's older list -- which still had it -- does not bring it back, however
    many times the two sync afterwards.

    python3 -m unittest tests.test_booknames_sync
"""
import json
import os
import shutil
import signal
import atexit
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
from test_sync_pairing import Install                       # noqa: E402
from test_sync_end_to_end import ask, until, synced          # noqa: E402

BOOK = os.path.join(HERE, "fixtures", "books", "persian", "names-fa")
REL = os.path.join("root", "books", "persian", "names-fa")
SARA = "سارا"


def names(inst):
    try:
        with open(os.path.join(inst.tree, REL, "glossing.json"), encoding="utf-8") as f:
            return json.load(f).get("names") or {}
    except (OSError, ValueError):
        return {}


class ListBetweenInstalls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp(prefix="names-sync-")

        def stopped(*_):
            cls.tearDownClass()
            os._exit(143)
        signal.signal(signal.SIGTERM, stopped)
        atexit.register(cls.tearDownClass)
        # the book is on A before A starts: A's change log has it from its first look
        shutil.copytree(BOOK, os.path.join(cls.base, "A", REL))
        cls.A = Install(cls.base, "A")
        cls.B = Install(cls.base, "B")
        try:
            cls.A.wait()
            cls.B.wait()
            st, offer = cls.A.dev("pair-start")
            assert st == 200, offer
            st, out = cls.B.dev("pair-enter", {"code": offer["said"], "address": "127.0.0.1:%d" % cls.A.port,
                                               "fingerprint": offer["fingerprint"]})
            assert st == 200, out
            until("the book on B", lambda: os.path.isfile(os.path.join(cls.B.tree, REL, "book.json")))
        except Exception:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        for i in (getattr(cls, "A", None), getattr(cls, "B", None)):
            if i:
                i.stop()
        shutil.rmtree(cls.base, ignore_errors=True)

    def change(self, inst, do, name, shown=None):
        body = {"book": "/books/persian/names-fa", "do": do, "name": name}
        if shown is not None:
            body["shown"] = shown
        st, out = ask(inst, "POST", "/names/api/change", body)
        self.assertEqual(st, 200, out)
        return out

    def test_1_a_name_added_on_A_reaches_B(self):
        self.change(self.A, "add", SARA, "Sara")
        until("A's name on B", lambda: SARA in (names(self.B).get("added") or ()), lambda: names(self.B))
        self.assertEqual(names(self.B).get("by_hand"), {SARA: "Sara"})
        st, got = ask(self.B, "GET", "/names/api/list?book=/books/persian/names-fa")
        self.assertEqual([r["name"] for r in got["names"]], [SARA], got)

    def test_2_a_name_taken_off_on_B_reaches_A_and_is_not_brought_back(self):
        until("the name on B first", lambda: SARA in (names(self.B).get("added") or ()))
        self.change(self.B, "off", SARA)
        until("B's removal on A", lambda: SARA in (names(self.A).get("not_names") or ()), lambda: names(self.A))
        for inst in (self.A, self.B, self.A):          # A's older list, synced again both ways, does not win
            synced(inst)
        for inst in (self.A, self.B):
            n = names(inst)
            self.assertIn(SARA, n.get("not_names") or (), (inst.tree, n))
            self.assertNotIn(SARA, n.get("added") or (), (inst.tree, n))
            st, got = ask(inst, "GET", "/names/api/list?book=/books/persian/names-fa")
            self.assertEqual(got["names"], [], got)
            self.assertEqual([r["name"] for r in got["off"]], [SARA], got)


if __name__ == "__main__":
    unittest.main()
