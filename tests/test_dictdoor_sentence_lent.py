# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SENTENCE PICKS THE RIGHT WORD ON A DEVICE (a0.8.7, the owner's order of 2026-12-27): an install with no analyzer
asks a computer it is paired with (lib/syncjobs.py read_word, the op "jobs.read") and orders the entries by its answer;
with none that can, the page says why and what to do.  The sentence goes to a paired computer only."""
import os
import shutil
import tempfile
import unittest
from unittest import mock

import analyzer
import appmode
import dictdoor
import dictdoor_harness
import lookup
import resolve
import syncjobs

S = "Domani tu parti presto."
ROW = {"id": "pc1", "name": "Study", "reachable": True, "can": True, "accepts": True}


class SentenceLent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="ddl-")
        d = os.path.join(cls.tmp, "dict")
        dictdoor_harness.fixture(d)
        dictdoor_harness.bilingual_fixture(d)
        cls.was = (lookup.DICT_DIR, dictdoor.STORE)
        lookup.DICT_DIR, dictdoor.STORE = d, os.path.join(cls.tmp, "kept")

    @classmethod
    def tearDownClass(cls):
        lookup.DICT_DIR, dictdoor.STORE = cls.was
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        analyzer.reset(())                                   # the device: no analyzer
        self.addCleanup(analyzer.reset, ())
        self.addCleanup(analyzer.clear_cache)
        syncjobs._READ.clear()
        self.addCleanup(syncjobs._READ.clear)

    def device(self, rows, call=None):
        """The search on a device whose paired computers are `rows`; -> (the answer, what was asked of whom)."""
        asked = []

        def _call(pid, op, payload, timeout=None, body=None):
            asked.append((pid, op, payload))
            if call:
                return call(pid, op, payload)
            # the computer's side, with its analyzer
            with mock.patch.object(appmode, "on", lambda: False):
                analyzer.reset((dictdoor_harness.StandIn(("it",), dictdoor_harness.SENTENCE_RULES),))
                try:
                    return syncjobs.op_read("dev", payload, None)
                finally:
                    analyzer.reset(())
        with mock.patch.object(appmode, "on", lambda: True), mock.patch.object(resolve, "OWN_READER", False), \
                mock.patch.object(syncjobs, "who_can", lambda kind, args: rows), \
                mock.patch.object(syncjobs, "switches", lambda: {"send": True, "accept": True}), \
                mock.patch.object(syncjobs, "_call", _call):
            return dictdoor.search("it", "parti", S, 10), asked

    def test_the_paired_computer_reads_it_and_is_named(self):
        r, asked = self.device([ROW])
        self.assertEqual([(a[0], a[1]) for a in asked], [("pc1", "jobs.read")])
        self.assertTrue(r["sentence"]["used"], r["sentence"])
        self.assertEqual((r["sentence"]["lemma"], r["sentence"]["by"]), ("partire", "Study"))
        analyzer.reset((dictdoor_harness.StandIn(("it",), dictdoor_harness.SENTENCE_RULES),))
        with mock.patch.object(resolve, "OWN_READER", False):
            here = dictdoor.search("it", "parti", S, 10)
        order = lambda x: [(e["id"], bool(e.get("in_sentence"))) for e in x["entries"]]      # noqa: E731
        self.assertEqual(order(r), order(here), "not the order the computer itself gives")

    def test_asked_once(self):
        self.device([ROW])
        _r, asked = self.device([ROW])
        self.assertEqual(asked, [], "the same sentence asked twice")

    def test_nobody_is_said_with_what_to_do(self):
        r, asked = self.device([])
        self.assertEqual(asked, [])
        self.assertFalse(r["sentence"]["used"])
        self.assertIn("No computer is paired with this device", r["sentence"]["why"])
        r, _ = self.device([dict(ROW, can=False)])
        self.assertIn("Study has no linguistic analyzer for Italian", r["sentence"]["why"])
        r, _ = self.device([dict(ROW, can=False, accepts=False)])
        self.assertIn("Study does not accept jobs", r["sentence"]["why"])

    def test_a_computer_that_does_not_answer_is_said_and_the_word_answered(self):
        import syncpeer

        def dead(*_a):
            raise syncpeer.Unreachable("away")
        r, _ = self.device([ROW], dead)
        self.assertIn("Study did not answer", r["sentence"]["why"])
        self.assertTrue(r["entries"])
        self.assertEqual(syncjobs._READ, {}, "a failure kept as an answer")

    def test_the_computer_answers_only_where_it_accepts(self):
        with mock.patch.object(syncjobs, "switches", lambda: {"send": True, "accept": False}):
            self.assertFalse(syncjobs.op_read("dev", {"code": "it", "text": S, "at": 10, "len": 5}, None)[0]["ok"])
        with mock.patch.object(syncjobs, "switches", lambda: {"send": True, "accept": True}):
            for bad in ({}, {"code": "it", "text": 3, "at": 0, "len": 1}, {"code": "it", "text": S, "at": -1, "len": 2},
                        {"code": "it", "text": "x" * 5000, "at": 0, "len": 1}):
                self.assertFalse(syncjobs.op_read("dev", bad, None)[0]["ok"], bad)


if __name__ == "__main__":
    unittest.main()
