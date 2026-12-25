# SPDX-License-Identifier: GPL-3.0-or-later
"""Resetting a Words pair and forgetting a word, between two installs (a0.8.4; docs/sync.md "The Words door":
"A reset, a forgotten word, and bringing them back"; docs/words.md "Your words, forgetting a word, resetting a pair").

    python3 -m unittest tests.test_sync_words_reset

Through the real exchange between two installs in one process (tests/syncfake.py):

  * a reset on every device reaches the partner as the deletions it is: its schedules go, the placement marker
    goes, and its pair's page says where the reset can be undone; a word studied on the partner after the reset
    comes back to the device that reset;
  * bringing the reset back on the device that made it wins over the tombstones that went out: after a sync the
    partner has the words again -- but the word studied there since stays as it is there;
  * forgetting a word on this device only: the partner keeps it, nothing travels either way, the word stays
    forgotten here; studied on the partner later, it comes back here; refused in words while a change made here
    has not reached the partner; a reset on this device only likewise, the marker kept in pair.json on both."""
import json
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

from syncfake import World                     # noqa: E402
import syncexchange as X                       # noqa: E402
import synclog                                 # noqa: E402
import syncrules as R                          # noqa: E402
import wordlist                                # noqa: E402
import wordstore                               # noqa: E402

PARSEH_TIER = "full"   # PROVISIONAL (the coordinator, 2026-12-25): past the gate's minutes, at the runner's 900 s
                       # under load ~30 while every test passed; the quiet run's time confirms or returns it

TZ = timezone(timedelta(hours=1))
T0 = datetime(2026, 12, 13, 10, 0, tzinfo=TZ)
P = ("it", "en")
S = "words/it-en/schedule/"


class ResetBetweenDevices(unittest.TestCase):
    def setUp(self):
        self.w = World("A", "B").__enter__()
        self.addCleanup(self.w.__exit__, None, None, None)
        self.A, self.B = self.w.A, self.w.B
        self._rules = dict(X.RULES)
        self._hooks = (list(X.ON_TAKEN), list(X.BEFORE_PULL), list(X.AFTER_PULL))
        self.addCleanup(self.restore)
        R.install()
        wordstore._SCHED.clear()
        wordstore._PACKS.clear()
        with self.w.on(self.A):
            for i, word in enumerate(("cane", "gatto", "topo")):
                wordstore.answer(*P, word, {"form": 2, "result": "right"}, T0 - timedelta(days=3 - i))
            wordstore.add_confirm(*P, "pane", "bread", now=T0 - timedelta(days=2))
            wordstore.answer(*P, "pane", {"form": 2, "result": "right"}, T0 - timedelta(days=2))
            wordstore.placement_done(*P, [{"rank": 10, "right": True}, {"rank": 40, "right": True},
                                          {"rank": 90, "right": False}, {"rank": 95, "right": False}],
                                     now=T0 - timedelta(days=4))
        self.both()
        self.assertEqual(self.files(self.B), ["cane.json", "gatto.json", "pane.json", "topo.json"])

    def restore(self):
        X.RULES.clear()
        X.RULES.update(self._rules)
        X.ON_TAKEN[:], X.BEFORE_PULL[:], X.AFTER_PULL[:] = self._hooks
        R.close()

    def both(self):
        with self.w.on(self.A):
            got = X.sync_with(self.B.id)
        with self.w.on(self.B):
            X.sync_with(self.A.id)
        with self.w.on(self.A):
            X.sync_with(self.B.id)
        return got

    def files(self, inst):
        try:
            return sorted(os.listdir(inst.p(S)))
        except OSError:
            return []

    def doc(self, inst, name):
        return json.loads(inst.read(S + name))

    def pairjson(self, inst):
        return json.loads(inst.read("words/it-en/pair.json"))

    def quiet(self):
        for inst in (self.A, self.B):
            with self.w.on(inst):
                self.assertEqual(X.pending(), [], inst.name)

    # ---- on every device
    def test_a_reset_reaches_the_partner_and_a_word_studied_there_since_comes_back(self):
        A, B = self.A, self.B
        with self.w.on(A):
            got = wordstore.reset(*P, now=T0, by="A")
        self.assertEqual((got["words"], got["added"], got["placement"]), (3, 1, True))
        self.both()
        self.assertEqual(self.files(B), ["pane.json"])
        self.assertEqual(self.doc(B, "pane.json")["history"], [])
        self.assertNotIn("placement", self.pairjson(B))
        with self.w.on(B):
            r = wordstore.resets(*P, now=T0)
            self.assertEqual((r["here"], r["elsewhere"]["by"]), (None, "A"))
            self.assertEqual(wordstore.placement_rank(*P), 0)
            # studied on B after the reset: it comes back everywhere
            wordstore.answer(*P, "cane", {"form": 2, "result": "right"}, T0 + timedelta(hours=1))
        self.both()
        self.assertEqual(self.files(A), ["cane.json", "pane.json"])
        self.assertEqual(self.doc(A, "cane.json")["history"][-1]["at"],
                         (T0 + timedelta(hours=1)).isoformat(timespec="microseconds"))
        self.quiet()

    def test_bringing_back_wins_over_the_deletions_on_the_partner(self):
        A, B = self.A, self.B
        with self.w.on(A):
            before = {n: A.read(S + n) for n in self.files(A)}
            got = wordstore.reset(*P, now=T0, by="A")
        self.both()
        with self.w.on(B):
            wordstore.answer(*P, "cane", {"form": 2, "result": "wrong"}, T0 + timedelta(hours=1))
        self.both()
        with self.w.on(A):
            back = wordstore.bring_back(*P, got["copy"], now=T0 + timedelta(hours=2))
        self.assertEqual((back["back"], back["left"], back["placement"]), (3, 1, True))
        self.both()
        for inst in (A, B):
            self.assertEqual(self.files(inst), ["cane.json", "gatto.json", "pane.json", "topo.json"], inst.name)
            for n in ("gatto.json", "pane.json", "topo.json"):
                self.assertEqual(inst.read(S + n), before[n], (inst.name, n))
            # the word studied since is B's, everywhere
            self.assertEqual(self.doc(inst, "cane.json")["history"][-1]["result"], "wrong", inst.name)
            self.assertEqual(self.pairjson(inst)["placement"]["rank"], 40, inst.name)
            self.assertNotIn("reset", self.pairjson(inst), inst.name)
        with self.w.on(B):
            self.assertEqual(wordstore.resets(*P, now=T0)["elsewhere"], None)
        self.quiet()

    def test_forgetting_a_word_on_every_device(self):
        with self.w.on(self.A):
            got = wordstore.forget(*P, "gatto", now=T0)
        self.both()
        self.assertEqual(self.files(self.B), ["cane.json", "pane.json", "topo.json"])
        with self.w.on(self.A):
            wordstore.bring_back(*P, got["copy"], now=T0 + timedelta(minutes=1))
        self.both()
        self.assertEqual(self.files(self.B), ["cane.json", "gatto.json", "pane.json", "topo.json"])
        self.quiet()

    # ---- on this device only
    def test_forgetting_on_this_device_only(self):
        A, B = self.A, self.B
        with self.w.on(A):
            plan = wordstore.forget_plan(*P, "gatto")
            self.assertEqual(wordlist.choice(plan["uids"], sync_first=False),
                             {"partners": ["B"], "here": {"ok": True}})
            quiet = wordlist._quiet("here", plan["uids"])
            self.assertIs(quiet, X.change_quietly)
            wordstore.forget(*P, "gatto", now=T0, quiet=quiet)
        for _ in range(2):
            self.both()
            self.assertNotIn("gatto.json", self.files(A))
            self.assertIn("gatto.json", self.files(B))
        self.quiet()
        with self.w.on(A):
            self.assertEqual(wordstore.forgotten(*P, now=T0)[0]["here_only"], True)
        # studied on B later: it comes back here
        with self.w.on(B):
            wordstore.answer(*P, "gatto", {"form": 2, "result": "right"}, T0 + timedelta(days=1))
        self.both()
        self.assertEqual(A.read(S + "gatto.json"), B.read(S + "gatto.json"))
        self.quiet()

    def test_studied_again_here_after_forgetting_here_only_travels(self):
        A, B = self.A, self.B
        with self.w.on(A):
            plan = wordstore.forget_plan(*P, "gatto")
            wordstore.forget(*P, "gatto", now=T0, quiet=wordlist._quiet("here", plan["uids"]))
        self.both()
        with self.w.on(A):
            wordstore.answer(*P, "gatto", {"form": 2, "result": "hint"}, T0 + timedelta(hours=1))
        self.both()
        self.assertEqual(self.doc(B, "gatto.json")["history"][-1]["result"], "hint")
        self.quiet()

    def test_this_device_only_is_refused_while_a_change_here_has_not_reached_the_partner(self):
        A, B = self.A, self.B
        with self.w.on(A):
            wordstore.answer(*P, "gatto", {"form": 2, "result": "right"}, T0 + timedelta(hours=1))
            plan = wordstore.forget_plan(*P, "gatto")
            self.w.reachable[B.id] = False                 # B cannot be synced with first
            got = wordlist.choice(plan["uids"])
            self.assertEqual(got["partners"], ["B"])
            self.assertFalse(got["here"]["ok"])
            self.assertIn("has not reached B yet", got["here"]["why"])
            with self.assertRaises(wordstore.WordsError):
                wordlist._quiet("here", plan["uids"])
            self.assertIn("gatto.json", self.files(A))
            # with B reachable, the box syncs first and then offers it
            self.w.reachable[B.id] = True
            self.assertEqual(wordlist.choice(plan["uids"])["here"], {"ok": True})

    def test_a_reset_on_this_device_only(self):
        A, B = self.A, self.B
        with self.w.on(A):
            plan = wordstore.reset_plan(*P, now=T0)
            got = wordstore.reset(*P, now=T0, quiet=wordlist._quiet("here", plan["uids"]))
        for _ in range(2):
            self.both()
            self.assertEqual(self.files(A), ["pane.json"])
            self.assertEqual(self.files(B), ["cane.json", "gatto.json", "pane.json", "topo.json"])
        self.assertEqual(self.doc(A, "pane.json")["history"], [])
        self.assertEqual(len(self.doc(B, "pane.json")["history"]), 1)
        self.assertEqual(A.read("words/it-en/pair.json"), B.read("words/it-en/pair.json"))
        with self.w.on(A):
            self.assertEqual(wordstore.placement_rank(*P), 0)
        with self.w.on(B):
            self.assertEqual(wordstore.placement_rank(*P), 40)
            self.assertEqual(wordstore.resets(*P, now=T0), {"here": None, "elsewhere": None})
        self.quiet()
        # brought back here: the words are as they were, on both
        with self.w.on(A):
            wordstore.bring_back(*P, got["copy"], now=T0 + timedelta(minutes=5))
            self.assertEqual(wordstore.placement_rank(*P), 40)
        self.both()
        self.assertEqual(self.files(A), self.files(B))
        for n in self.files(A):
            self.assertEqual(A.read(S + n), B.read(S + n), n)
        self.quiet()


if __name__ == "__main__":
    unittest.main()
