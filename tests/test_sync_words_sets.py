# SPDX-License-Identifier: GPL-3.0-or-later
"""Sets of your own between two installs (a0.8.4, the second brief; docs/sync.md "The Words door").

    python3 -m unittest tests.test_sync_words_sets

Through the real exchange between two installs in one process (tests/syncfake.py): a set made on one install
reaches the other with its words and their order; a word put in on the other comes back; a word taken out is taken
out on both (a tombstone every partner takes); a rename travels (the newest wins); a deletion travels, keeps every
schedule, and on this device only leaves the partner's set as it is; a set deleted on one install while a word was
put in on the other comes back whole, its name with it."""
import json
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

from syncfake import World                     # noqa: E402
import syncexchange as X                       # noqa: E402
import syncrules as R                          # noqa: E402
import syncunits                               # noqa: E402
import wordlist                                # noqa: E402
import wordstore                               # noqa: E402

PARSEH_TIER = "full"   # PROVISIONAL (the coordinator, 2026-12-25): past the gate's minutes, at the runner's 900 s
                       # under load ~30 while every test passed; the quiet run's time confirms or returns it

TZ = timezone(timedelta(hours=1))
T0 = datetime(2026, 12, 13, 10, 0, tzinfo=TZ)
P = ("it", "en")
S = "words/it-en/schedule/"


class SetsBetweenDevices(unittest.TestCase):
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
            wordstore.answer(*P, "cane", {"form": 2, "result": "right"}, T0 - timedelta(days=1))
            self.sid = wordstore.make_set(*P, "Colours", now=T0)["id"]
            # (these installs have no practice pack: every word is put in with a meaning, as a typed word is)
            for i, (word, means) in enumerate((("topo", "mouse"), ("gatto", "cat"), ("cane", "dog"))):
                wordstore.put_in_set(*P, self.sid, word, meaning=means, now=T0 + timedelta(minutes=i))
            wordstore.put_in_set(*P, self.sid, "arancione", meaning="orange", own=True,
                                 now=T0 + timedelta(minutes=5))
        self.both()

    def restore(self):
        X.RULES.clear()
        X.RULES.update(self._rules)
        X.ON_TAKEN[:], X.BEFORE_PULL[:], X.AFTER_PULL[:] = self._hooks
        R.close()

    def both(self):
        with self.w.on(self.A):
            X.sync_with(self.B.id)
        with self.w.on(self.B):
            X.sync_with(self.A.id)
        with self.w.on(self.A):
            X.sync_with(self.B.id)

    def words(self, inst):
        with self.w.on(inst):
            try:
                return [m["key"] for m in wordstore.set_words(*P, self.sid)["words"]]
            except wordstore.WordsError:
                return None

    def names(self, inst):
        with self.w.on(inst):
            return [s["name"] for s in wordstore.sets(*P)]

    def quiet(self):
        for inst in (self.A, self.B):
            with self.w.on(inst):
                self.assertEqual(X.pending(), [], inst.name)

    def test_the_units_and_their_titles(self):
        with self.w.on(self.A):
            uids = sorted(u.id for u in syncunits.walk() if u.kind in ("wordset", "wordsetword"))
            self.assertEqual(len(uids), 5)
            self.assertEqual(syncunits.rule_of(uids[0]), syncunits.CHOICE)
            self.assertEqual(R.title("wordset:it-en/" + self.sid), "Words, Italian–English: the set Colours")
            self.assertEqual(R.title("wordsetword:it-en/%s/topo" % self.sid),
                             "Words, Italian–English, the set Colours: topo")
            self.assertEqual(X.owner_of("wordsetword:it-en/%s/topo" % self.sid), "wordset:it-en/" + self.sid)

    def test_a_set_reaches_the_partner_with_its_words_in_their_order(self):
        self.assertEqual(self.names(self.B), ["Colours"])
        self.assertEqual(self.words(self.B), ["topo", "gatto", "cane", "arancione"])
        # the typed word's schedule travels as any schedule: it waits in the set there too
        doc = json.loads(self.B.read(S + "arancione.json"))
        self.assertEqual(doc["added"]["set"], self.sid)
        self.quiet()

    def test_a_word_put_in_on_the_partner_comes_back_and_a_removal_travels(self):
        with self.w.on(self.B):
            wordstore.put_in_set(*P, self.sid, "pane", meaning="bread", now=T0 + timedelta(hours=1))
            wordstore.remove_from_set(*P, self.sid, "gatto")
        self.both()
        self.assertEqual(self.words(self.A), ["topo", "cane", "arancione", "pane"])
        self.assertEqual(self.words(self.B), self.words(self.A))
        self.quiet()

    def test_a_rename_travels_the_newest_wins(self):
        with self.w.on(self.A):
            wordstore.rename_set(*P, self.sid, "Colori")
        self.both()
        self.assertEqual(self.names(self.B), ["Colori"])
        with self.w.on(self.B):
            wordstore.rename_set(*P, self.sid, "Colours and shapes")
        self.both()
        self.assertEqual(self.names(self.A), ["Colours and shapes"])
        self.quiet()

    def test_a_deletion_travels_and_keeps_every_schedule(self):
        before = {n: self.B.read(S + n) for n in ("cane.json",)}
        with self.w.on(self.A):
            wordstore.delete_set(*P, self.sid)
        self.both()
        self.assertEqual(self.names(self.B), [])
        self.assertEqual(self.B.read(S + "cane.json"), before["cane.json"])
        # the typed word that waited in it: an ordinary word added by hand on both
        for inst in (self.A, self.B):
            self.assertNotIn("set", json.loads(inst.read(S + "arancione.json"))["added"], inst.name)
        self.quiet()

    def test_a_deletion_on_this_device_only(self):
        with self.w.on(self.A):
            plan = wordstore.delete_set_plan(*P, self.sid)
            self.assertEqual(wordlist.choice(plan["uids"], sync_first=False), {"partners": ["B"], "here": {"ok": True}})
            wordstore.delete_set(*P, self.sid, quiet=wordlist._quiet("here", plan["uids"]))
        for _ in range(2):
            self.both()
            self.assertEqual(self.names(self.A), [])
            self.assertEqual(self.names(self.B), ["Colours"])
            self.assertEqual(self.words(self.B), ["topo", "gatto", "cane", "arancione"])

    def test_deleted_on_one_while_a_word_was_put_in_on_the_other_the_set_comes_back_whole(self):
        with self.w.on(self.A):
            wordstore.delete_set(*P, self.sid)
        with self.w.on(self.B):
            wordstore.put_in_set(*P, self.sid, "pane", meaning="bread", now=T0 + timedelta(hours=1))
        self.both()
        for inst in (self.A, self.B):
            self.assertEqual(self.names(inst), ["Colours"], inst.name)
            self.assertEqual(self.words(inst), ["topo", "gatto", "cane", "arancione", "pane"], inst.name)

    def test_a_set_already_gone_is_said_as_the_other_doors_say_it(self):
        """X3 of the integration: the door answers through devicespage, as the books', videos' and decks' do."""
        with self.w.on(self.A):
            wordstore.delete_set(*P, self.sid)
        self.both()
        self.assertEqual(self.names(self.B), [])
        with self.w.on(self.B):
            for delete in (False, True):
                got = wordlist.gone_answer(*P, self.sid, delete=delete)
                self.assertEqual((got["gone"], got["state"], got["everywhere"]), (True, "deleted", False), got)
                self.assertTrue(got["said"].startswith("It was already deleted on A"), got)
            self.assertEqual(wordlist.gone_answer(*P, "nosuchset", delete=False)["said"], "It was already deleted here.")

if __name__ == "__main__":
    unittest.main()
