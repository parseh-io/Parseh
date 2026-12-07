# SPDX-License-Identifier: GPL-3.0-or-later
"""Decision 15 of "Choosing what a device holds" (a0.8.1, lane B; docs/sync.md): the Words pairs in the one list.

    python3 -m unittest tests.test_sync_choosing_words

The fixture of tests/test_sync_packs.py (A a computer, B a device, C a computer, one process through
tests/syncfake.py), borrowed method by method so that its own tests are not run twice:

  * a pair a computer offered at its last sync, and the device lacks: in the list as "On A" with the pack's size,
    not counted in the total of what the device holds;
  * taken on a tap (the Words page's door): "On this device" with the file's size, counted in the total;
  * the computer's newer pack: replaced by the next pull alone, the list's size follows; no rule takes or keeps one.
"""
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_sync_packs as P                    # noqa: E402  (its sys.path set-up comes with it)
import appholds                                # noqa: E402
import wordpack                                # noqa: E402


class WordsInTheList(unittest.TestCase):
    setUp = P.Packs.setUp
    restore = P.Packs.restore
    pack = P.Packs.pack
    pull = P.Packs.pull
    tap = P.Packs.tap
    extra = P.Packs.extra

    def listed(self):
        with self.w.on(self.B):
            k = appholds.kinds()
            return k, [(w["pair"], w["here"], w["words"], w["bytes"]) for w in k.get("words", [])]

    def test_words_pairs_in_the_one_list(self):
        made = self.pack(self.A, when=time.time() - 600)
        self.pull(self.B, self.A)
        k, got = self.listed()
        self.assertEqual(got, [("it-en", False, "On A", os.path.getsize(made))],
                         "a pair a computer offers is in the list, on that computer, with its size")
        before = k["total"]
        self.assertEqual(self.tap(self.A)["state"], "done")
        with self.w.on(self.B):
            here = os.path.getsize(wordpack.path_for("it", "en"))
        k, got = self.listed()
        self.assertEqual(got, [("it-en", True, "On this device", here)], "taken on a tap: on this device")
        self.assertEqual(k["total"], before + here, "the list adds up: the pack counts in the total")
        made = self.pack(self.A, extra=self.extra(2))
        self.pull(self.B, self.A)
        with self.w.on(self.B):
            now = os.path.getsize(wordpack.path_for("it", "en"))
        k, got = self.listed()
        self.assertEqual(got, [("it-en", True, "On this device", now)], "updated by the sync alone, the size follows")
        self.assertEqual(now, os.path.getsize(made))


if __name__ == "__main__":
    unittest.main()
