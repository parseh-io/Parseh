# SPDX-License-Identifier: GPL-3.0-or-later
"""Your own sentences between two installs (a0.8.5, the seven points: 6; docs/sync.md "The Words door").

    python3 -m unittest tests.test_sync_words_sentences

Through the real exchange between two installs in one process (tests/syncfake.py): a sentence made on one install
reaches the other with its words, meanings and ties; an edit made on the other comes back (the newest wins); a
deletion travels and keeps every schedule; deleting all of them travels; on this device only leaves the partner's as
they are; and a sentence deleted on one install while it was edited on the other comes back (an edit beats a
deletion)."""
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
import wordsentences as WS                     # noqa: E402
import wordstore                               # noqa: E402

PARSEH_TIER = "full"   # PROVISIONAL (the coordinator, 2026-12-25): past the gate's minutes, at the runner's 900 s
                       # under load ~30 while every test passed; the quiet run's time confirms or returns it

TZ = timezone(timedelta(hours=1))
T0 = datetime(2026, 12, 21, 10, 0, tzinfo=TZ)
P = ("it", "en")
SRC, DST = "Il cane dorme sul divano.", "The dog sleeps on the sofa."


def words(meaning="dog", divano=None):
    out = [{"at": 3, "len": 4, "meaning": meaning, "ties": [[4, 3]]}]
    if divano:
        out.append({"at": 18, "len": 6, "meaning": divano, "ties": [[22, 4]]})
    return out


class SentencesBetweenDevices(unittest.TestCase):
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
            # (these installs have no practice pack: every word is a word of his own, with his meaning)
            self.sid = WS.save(*P, {"src": SRC, "dst": DST, "words": words()}, now=T0)["id"]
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

    def mine(self, inst):
        with self.w.on(inst):
            return [(r["src"], [(w["form"], w["meaning"]) for w in r["words"]]) for r in WS.sentences(*P)["sentences"]]

    def quiet(self):
        for inst in (self.A, self.B):
            with self.w.on(inst):
                self.assertEqual(X.pending(), [], inst.name)

    def test_the_unit_and_its_title(self):
        with self.w.on(self.A):
            uids = [u.id for u in syncunits.walk() if u.kind == "wordsent"]
            self.assertEqual(uids, ["wordsent:it-en/" + self.sid])
            self.assertEqual(syncunits.rule_of(uids[0]), syncunits.CHOICE)
            self.assertEqual(R.title(uids[0]), "Words, Italian–English: your sentence «Il cane dorme sul divano.»")
            self.assertEqual(syncunits.locate(uids[0]).id, uids[0])

    def test_a_sentence_reaches_the_partner_with_its_links(self):
        self.assertEqual(self.mine(self.B), [(SRC, [("cane", "dog")])])
        with self.w.on(self.B):
            (row,) = WS.sentences(*P)["sentences"]
        self.assertEqual(row["words"][0]["ties"], [[4, 3]])
        self.quiet()

    def test_an_edit_on_the_partner_comes_back_the_newest_wins(self):
        with self.w.on(self.B):
            WS.save(*P, {"src": SRC, "dst": DST, "words": words("hound", "sofa")}, sid=self.sid,
                    now=T0 + timedelta(hours=1))
        self.both()
        self.assertEqual(self.mine(self.A), [(SRC, [("cane", "hound"), ("divano", "sofa")])])
        with self.w.on(self.A):
            WS.save(*P, {"src": SRC, "dst": DST, "words": words("dog")}, sid=self.sid, now=T0 + timedelta(hours=2))
        self.both()
        self.assertEqual(self.mine(self.B), [(SRC, [("cane", "dog")])])
        self.quiet()

    def test_a_deletion_travels_and_keeps_every_schedule(self):
        before = self.B.read("words/it-en/schedule/cane.json")
        with self.w.on(self.A):
            WS.delete(*P, self.sid)
        self.both()
        self.assertEqual(self.mine(self.B), [])
        self.assertEqual(self.B.read("words/it-en/schedule/cane.json"), before)
        self.quiet()

    def test_deleting_all_travels(self):
        with self.w.on(self.B):
            WS.save(*P, {"src": "Il gatto dorme.", "dst": "The cat sleeps.",
                         "words": [{"at": 3, "len": 5, "meaning": "cat", "ties": [[4, 3]]}]}, now=T0 + timedelta(hours=1))
        self.both()
        self.assertEqual(len(self.mine(self.A)), 2)
        with self.w.on(self.A):
            self.assertEqual(WS.delete_all(*P)["deleted"], 2)
        self.both()
        self.assertEqual(self.mine(self.B), [])
        self.quiet()

    def test_a_deletion_on_this_device_only(self):
        with self.w.on(self.A):
            plan = WS.delete_plan(*P, self.sid)
            self.assertEqual(wordlist.choice(plan["uids"], sync_first=False), {"partners": ["B"], "here": {"ok": True}})
            WS.delete(*P, self.sid, quiet=wordlist._quiet("here", plan["uids"]))
        for _ in range(2):
            self.both()
            self.assertEqual(self.mine(self.A), [])
            self.assertEqual(self.mine(self.B), [(SRC, [("cane", "dog")])])

    def test_an_edit_beats_a_deletion(self):
        with self.w.on(self.A):
            WS.delete(*P, self.sid)
        with self.w.on(self.B):
            WS.save(*P, {"src": SRC, "dst": DST, "words": words("hound")}, sid=self.sid, now=T0 + timedelta(hours=1))
        self.both()
        for inst in (self.A, self.B):
            self.assertEqual(self.mine(inst), [(SRC, [("cane", "hound")])], inst.name)
        self.quiet()


if __name__ == "__main__":
    unittest.main()
