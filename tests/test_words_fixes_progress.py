# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.3, the fixes of the Words evaluation, section 3 of the brief (TODOs/PROMPT-a0.8.3-words-fixes.md):
the two things that come with changing the build.

1. A pack built by older rules says so (wordpack.PACK_RULES 2, `rules_lacked`), here and on an install that fetched
   it: the rules travel inside the pack's meta (wordjobs.install copies the file whole), and a fetched pack whose
   computer offers nothing newer still says it is old, with the action that fits (a computer builds again here;
   on a device, its computer must assemble it again: action "maker").
2. A learner's progress survives the new pack: a store written against a pack of the old rules -- a split unit, a
   history with refs, a blocked ref, a word with a picture -- opened against the pack of the new rules, where the
   split is no longer supported, a sentence is no longer filed under its meaning, one is left out and the word
   loses its picture.  No card resets or is orphaned, the blocked ref is never offered, the schedule stays."""
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

import words_fixture as F                                      # noqa: E402
import wordjobs                                                # noqa: E402
import wordpack                                                # noqa: E402
import wordstore                                               # noqa: E402

TZ = timezone(timedelta(hours=1))
T0 = datetime(2026, 12, 3, 10, 0, tzinfo=TZ)


def no_clock():
    raise AssertionError("the store read the clock")


class Root(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="words-fixes-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for mod, name, value in ((wordpack, "CORPUS_DIR", os.path.join(self.tmp, "corpus")),
                                 (wordstore, "WORDS_DIR", os.path.join(self.tmp, "words")),
                                 (wordstore, "_wall", no_clock)):
            old = getattr(mod, name)
            setattr(mod, name, value)
            self.addCleanup(setattr, mod, name, old)
        wordstore._SCHED.clear()
        wordstore._PACKS.clear()

    @staticmethod
    def set_rules(path, n):
        c = sqlite3.connect(path)
        c.execute("INSERT OR REPLACE INTO meta VALUES ('rules', ?)", (str(n),))
        c.commit()
        c.close()


class OldRulesSaySo(Root):
    def test_the_rules_lacked_are_named_one_clause_each(self):
        self.assertEqual(wordpack.PACK_RULES, 7)
        self.assertEqual(wordpack.rules_lacked({"rules": "7"}), "")
        # a0.8.7 (rules 7, the written entries): said only of a pair with a written file, which these metas name none of
        self.assertEqual(wordpack.rules_lacked({"rules": "6"}), "")
        # a0.8.5's seven points (rules 6): a pack of rules 5 is behind once, for the one reason
        six = ("before Parseh read more of the Persian transliteration line, its ezafe, and studied a word's noun and "
               "verb apart")
        self.assertEqual(wordpack.rules_lacked({"rules": "5"}), "it was built " + six)
        # a0.8.5 (rules 5): a pack of a0.8.4's rules lacks both of a0.8.5's
        self.assertEqual(wordpack.rules_lacked({"rules": "4"}), "it was built before Parseh's a0.8.5 rules for "
                         "sentences and meanings, and " + six)
        self.assertIn("meanings that only the sentences show", wordpack.rules_lacked({"rules": "2"}))
        self.assertNotIn("a0.8.3 rules", wordpack.rules_lacked({"rules": "2"}))
        one = wordpack.rules_lacked({"rules": "1"})
        self.assertIn("a0.8.3 rules for meanings, sentences and pictures", one)
        self.assertNotIn("translation gives", one)
        zero = wordpack.rules_lacked({})
        self.assertIn("translation gives", zero)
        self.assertIn("a0.8.3", zero)

    def test_a_pack_built_here_by_rules_1_is_behind_with_the_new_reason(self):
        path = wordpack.path_for("it", "en")
        F.italian(path).close()
        self.set_rules(path, 1)
        with mock.patch.object(wordjobs, "_device", lambda: False):
            st = wordjobs.pack_state("it", "en")
        self.assertEqual((st["state"], st["action"]), ("behind", "build"), st)
        self.assertIn("a0.8.3", st["why"])

    def _fetched_old(self, device):
        import syncpacks
        import synclog
        for p in (mock.patch.object(syncpacks, "is_device", lambda: device),
                  mock.patch.object(synclog, "HOME", os.path.join(self.tmp, "sync"))):
            p.start()
            self.addCleanup(p.stop)
        made = os.path.join(self.tmp, "from-the-computer.db")
        F.italian(made).close()
        self.set_rules(made, 1)
        wordjobs.install(made, "it", "en", built_on="the office", built_by="office-id", made_at=time.time() - 600)
        # the rules travel with the pack: install copies the maker's meta
        self.assertEqual(wordpack.rules_of(wordjobs._meta(wordpack.path_for("it", "en"))), 1)
        return wordjobs.pack_state("it", "en")

    def test_a_device_says_its_fetched_old_pack_must_be_assembled_again_by_its_computer(self):
        st = self._fetched_old(device=True)
        self.assertEqual((st["state"], st["action"]), ("behind", "maker"), st)
        self.assertIn("a0.8.3", st["why"])
        self.assertIn("the office must assemble it again", st["why"])
        self.assertIn("a0.8.3", wordjobs.wordpack_stale("it", "en"))

    def test_a_computer_that_fetched_an_old_pack_builds_it_again_here(self):
        st = self._fetched_old(device=False)
        self.assertEqual((st["state"], st["action"]), ("behind", "build"), st)
        self.assertNotIn("must assemble", st["why"])

    def test_a_newer_pack_offered_by_the_computer_comes_first(self):
        import syncpacks
        import synclog
        self._fetched_old(device=True)
        os.makedirs(synclog.HOME, exist_ok=True)
        with open(os.path.join(synclog.HOME, syncpacks.HEARD), "w", encoding="utf-8") as fh:
            json.dump({"heard": {"office-id": {"at": time.time(), "packs": {"it-en": {
                "lang": "it", "gloss": "en", "format": str(wordpack.PACK_FORMAT), "made_at": time.time(),
                "size": 1, "sha": "0" * 64}}}}, "held": {}}, fh)
        st = wordjobs.pack_state("it", "en")
        self.assertEqual((st["state"], st["action"]), ("behind", "sync"), st)


class ProgressSurvives(Root):
    """A store written against a pack of the old rules, opened against the pack of the new ones."""
    pair = ("it", "en")

    def sched(self, key):
        p = os.path.join(wordstore.pair_dir(*self.pair), "schedule", wordstore.file_of(key))
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)

    def test_splits_history_blocks_and_pictures_survive_the_new_rules(self):
        path = wordpack.path_for(*self.pair)
        F.italian(path).close()
        self.set_rules(path, 1)                                   # the a0.8.2 pack
        # a split unit (banca: bank / bench), with an answer on a part
        wordstore.answer(*self.pair, "banca", {"form": 1, "result": "right", "trans": "bank"}, T0)
        later = T0 + timedelta(days=4)
        wordstore.answer(*self.pair, "banca|bench", {"form": 2, "result": "wrong", "trans": "bench",
                                                     "ref": "tatoeba:1012-5012"}, later)
        bench = self.sched("banca|bench")["state"]
        # a history with refs, on a word with a picture (cane)
        refs = [s["ref"] for s in wordstore.word_page(*self.pair, "cane")["sentences"]]
        wordstore.answer(*self.pair, "cane", {"form": 1, "result": "right", "ref": refs[0], "trans": "dog"}, T0)
        cane = self.sched("cane")
        # a blocked ref
        wordstore.block(*self.pair, refs[1], "src", T0)

        # THE NEW PACK: rules 2, banca no longer split, one of cane's sentences no longer filed under "dog" (a
        # touched sentence is kept and shows no meaning), one left out (refs[2]), and cane's picture gone.  Refs
        # never change (rules.md 7): the rest keep theirs.
        def edit(c):
            c.execute("UPDATE trans SET split = 0 WHERE key = 'banca'")
            c.execute("UPDATE sent SET trans = '', hit = '' WHERE ref = ?", (refs[0],))
            c.execute("DELETE FROM sent WHERE ref = ?", (refs[2],))
            c.execute("DELETE FROM pict WHERE key = 'cane'")
            c.execute("INSERT OR REPLACE INTO meta VALUES ('rules', '2')")
        c = sqlite3.connect(path)
        edit(c)
        c.commit()
        c.close()
        st = os.stat(path)
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 10 ** 9))
        wordstore._PACKS.clear()

        now = later + timedelta(minutes=1)
        wordstore.set_settings(*self.pair, {"direction": "production", "new_per_day": 0})
        for i in range(12):
            ex = wordstore.next(*self.pair, {}, now + timedelta(seconds=i))
            if ex["state"] != "ok":
                break
            self.assertNotEqual(ex["exercise"].get("sentence"), refs[1], "a blocked ref was offered")
        # the split the pack no longer supports merged back: the whole word takes the newest state
        self.assertEqual(self.sched("banca|bench")["retired"], "merged")
        self.assertEqual(self.sched("banca|bank")["retired"], "merged")
        self.assertNotIn("retired", self.sched("banca"))
        self.assertEqual(self.sched("banca")["state"], bench)
        # the word that lost its picture and a sentence keeps its schedule and its history
        after = self.sched("cane")
        self.assertEqual(after["state"], cane["state"])
        self.assertEqual([h["ref"] for h in after["history"]], [refs[0]])
        self.assertIn(refs[1], wordstore.blocked(*self.pair))
        page = wordstore.word_page(*self.pair, "cane")
        self.assertTrue(any(u["key"] == "cane" for u in page["units"]))
        self.assertEqual([s["ref"] for s in page["sentences"] if s["blocked"]], [refs[1]])
        # and a cane exercise is still made, from a sentence the new pack holds
        for i in range(20):
            ex = wordstore.next(*self.pair, {}, now + timedelta(days=30, seconds=i), skip={
                "gatto", "topo", "cavallo", "lupo", "pane", "mela", "uva", "cagnolino", "banca", "correre",
                "camminare", "saltare", "nuotare"})
            if ex["state"] == "ok" and ex["unit"] == "cane":
                self.assertIn(ex["exercise"].get("sentence"), set(refs) - {refs[1], refs[2]} | {None})
                break


if __name__ == "__main__":
    unittest.main()
