# SPDX-License-Identifier: GPL-3.0-or-later
"""Packs assembled on a computer, sent with the sync (a0.8.0, the brief after the second evaluation, workstream 6;
docs/words.md "The pack on a device", docs/sync.md "Practice packs ride the pull").

    python3 -m unittest discover -s tests -p test_sync_packs.py

Installs in one process (tests/syncfake.py): A a computer, B a DEVICE (the app mode, lib/syncpacks.py is_device,
answered here for whichever install is on), C another computer.  The real exchange, the real install of a pack
(wordjobs.install), the real rules.  The pages and two real installs are driven by tests/app_words_pack.mjs.

  * a device never builds: can_build is false, rebuild_after_corpus starts nothing, build_start refuses,
    pack_state never answers "build" -- even with sentences of its own newer than its pack;
  * a computer offers its packs on sync.have (sha, size, made_at, format, pair) and serves them by sha; a device
    offers none;
  * a pair the device lacks: listed after a sync with the computer's name and size, fetched on a tap (a task),
    then kept up to date: the computer's newer pack replaces it at the next pull, no question, one line on Devices
    with the size, a word's schedule untouched;
  * the rules for large things hold it back (room, mobile data, a language left out), said on Devices and in the
    pack's state, and the next sync brings it;
  * a pack removed on the device is not sent again; another computer's newer pack replaces it only on a tap;
    a pack the computer itself calls behind is still sent; a sync builds nothing; a device's pack goes nowhere;
  * a computer gets another computer's pack the same way (a0.8.2, the owner): offered after a sync, fetched on a
    tap, then kept up to date -- while a pack a computer BUILT is never replaced by a sync, a copy is offered at
    its maker's time and never back to its maker;
  * a pack deleted (a0.8.2) leaves the word's progress, is not sent again by itself, and is offered again.
"""
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import unittest

from syncfake import World                     # noqa: E402
import words_fixture as F                      # noqa: E402
import corpus                                  # noqa: E402
import lookuppage                              # noqa: E402
import metered                                 # noqa: E402
import noinstalls                              # noqa: E402
import syncexchange as X                       # noqa: E402
import syncid                                  # noqa: E402
import syncpacks                               # noqa: E402
import syncrules as R                          # noqa: E402
import tasks                                   # noqa: E402
import wordjobs                                # noqa: E402
import wordpack                                # noqa: E402
import wordspage                               # noqa: E402

SCHED = json.dumps({"head": "cane", "trans": "", "level": 1, "rank": 10,
                    "state": {"state": "review", "reps": 1, "last_review": "2026-12-01T10:00:00+00:00",
                              "due": "2026-12-01T10:00:00+00:00", "interval": 3},
                    "history": [{"at": "2026-12-01T10:00:00+00:00", "rating": "good", "result": "right"}]})


def words_of(path):
    c = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    try:
        return c.execute("SELECT COUNT(*) FROM word").fetchone()[0]
    finally:
        c.close()


class Packs(unittest.TestCase):
    def setUp(self):
        self.w = World("A", "B", "C").__enter__()
        self.addCleanup(self.w.__exit__, None, None, None)     # first: its trees go whatever fails after this
        self.A, self.B, self.C = self.w.A, self.w.B, self.w.C
        for inst in (self.A, self.B, self.C):
            with self.w.on(inst):
                syncid.set_name({"A": "the office", "B": "my device", "C": "the laptop"}[inst.name])
        self.w.device(self.B, calls_only=True)
        self._rules = dict(X.RULES)
        self._hooks = (list(X.ON_TAKEN), list(X.BEFORE_PULL), list(X.AFTER_PULL), list(X.ON_SETTLED))
        R.install()
        self.was = (syncpacks.is_device, tasks.STORE, lookuppage.disk_free, metered.is_metered)
        # the tasks this test runs live in tasks' memory too, which outlives the folder: they go with it (a fetched
        # pack's "words" task for it-en, left in memory, was the next module's build -- test_wordspage, a0.8.0 F1)
        with tasks._LOCK:
            self._tasks_was = dict(tasks._TASKS)
        syncpacks.is_device = lambda: self.w._stack[-1] is self.B
        self.tmp = tempfile.mkdtemp(prefix="syncpacks-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        tasks.STORE = os.path.join(self.tmp, "tasks")
        self.free = None
        real_free = self.was[2]
        lookuppage.disk_free = lambda p: self.free if self.free is not None else real_free(p)
        self.builds = []
        self._build = getattr(wordpack, "build", None)
        wordpack.build = lambda *a, **k: self.builds.append(a)
        self.addCleanup(self.restore)

    def restore(self):
        syncpacks.is_device, tasks.STORE, lookuppage.disk_free, metered.is_metered = self.was
        with tasks._LOCK:
            tasks._TASKS.clear()
            tasks._TASKS.update(self._tasks_was)
        if self._build is None:
            del wordpack.build
        else:
            wordpack.build = self._build
        X.RULES.clear()
        X.RULES.update(self._rules)
        X.ON_TAKEN[:], X.BEFORE_PULL[:], X.AFTER_PULL[:], X.ON_SETTLED[:] = self._hooks
        R.close()

    # -- helpers
    def pack(self, inst, extra=(), when=None, bands=None):
        """A computer's pack of it-en (the fixture, with `extra` words), its file's time `when`; `bands`, the
        per-level figures its builder wrote into its meta (the brief's W4), when given."""
        path = inst.p("corpus/it-en.words.db")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".new"
        c = F.italian(tmp, extra=extra)
        if bands is not None:
            c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('bands', ?)", (json.dumps(bands),))
            c.commit()
        c.close()
        os.replace(tmp, path)
        when = when or time.time()
        os.utime(path, (when, when))
        return path

    def pull(self, inst, partner):
        with self.w.on(inst):
            return X.sync_from(partner.id)

    def tap(self, partner, inst=None):
        """The page's tap on `inst` (the device B unless said).  Its task runs in this thread: the fake transport
        switches trees for one thread at a time (tests/syncfake.py), so a task's own thread could not call the
        computer from inside it."""
        real = tasks._thread
        tasks._thread = lambda t, fn: tasks._run(t, fn)
        try:
            with self.w.on(inst or self.B):
                tid = syncpacks.start_get("it", "en", partner.id)
                return tasks.get(tid)
        finally:
            tasks._thread = real

    def lines(self, inst):
        with self.w.on(inst):
            return [(e["what"], e.get("size"), e.get("why")) for e in R.settled() if e["what"].startswith("pack")]

    def extra(self, n=1):
        return [F.W("parola" + "abcdefgh"[i], 400 + i, [("word", "word", 2)], pos="noun", gloss="word",
                    sents=[F.S("Una parola%s nuova." % "abcdefgh"[i], "A new word.", "parola" + "abcdefgh"[i], "word")])
                for i in range(n)]

    # -- 6.1
    def test_a_device_never_builds(self):
        with self.w.on(self.B):
            c = corpus.create(corpus.path_for("it", "en"))          # the reading help's sentences, on the device
            c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('built', '2026-12-09')")
            c.commit()
            c.close()
            F.italian(wordpack.path_for("it", "en")).close()
            self.assertEqual(wordjobs.can_build("it", "en")[0], False)
            self.assertFalse(wordspage.can_build())
            self.assertIsNone(wordspage.rebuild_after_corpus("it", "en"))
            with self.assertRaises(wordspage.PageError) as e:
                wordspage.build_start("it", "en")
            self.assertIn("made on a computer", str(e.exception))
            st = wordjobs.pack_state("it", "en")
            self.assertNotEqual(st["action"], "build", st)
            self.assertEqual(st["state"], "current", st)
            s = wordspage.state("it", "en")
            self.assertEqual((s["device"], s["can_build"], s["pack_plan"], s["dict_plan"]), (True, False, None, None))
        self.assertEqual(self.builds, [], "nothing was built")
        with self.w.on(self.A):
            c = corpus.create(corpus.path_for("it", "en"))
            c.commit()
            c.close()
            self.assertEqual(wordjobs.can_build("it", "en"), (True, ""))
            self.assertTrue(wordspage.can_build())
            self.assertFalse(wordspage.state("it", "en")["device"])

    # -- the computer's side
    def test_a_computer_offers_its_packs_and_a_device_none(self):
        path = self.pack(self.A)
        with self.w.on(self.A):
            got, _ = X.op_have(self.B.id, {}, None)
            row = got["word_packs"]["it-en"]
            self.assertEqual((row["size"], row["lang"], row["gloss"], row["format"]),
                             (os.path.getsize(path), "it", "en", str(wordpack.PACK_FORMAT)))
            self.assertEqual(syncpacks.local_file(row["sha"]), path)
            meta, data = X.op_blob(self.B.id, {"sha": row["sha"], "offset": 0, "length": 1 << 20}, None)
            self.assertTrue(meta["ok"], meta)
            self.assertEqual(data[:16], b"SQLite format 3\x00")
        self.pack(self.B)
        with self.w.on(self.B):
            self.assertNotIn("word_packs", X.op_have(self.A.id, {}, None)[0], "a device offers no pack")
            self.assertIsNone(syncpacks.local_file(row["sha"]))

    # -- 6.2
    def test_a_pair_the_device_lacks_is_offered_then_fetched_on_a_tap_then_kept_up_to_date(self):
        made = self.pack(self.A, when=time.time() - 600)
        with self.w.on(self.B):
            self.assertEqual(syncpacks.offers("it", "en"), [], "not heard from yet")
        self.pull(self.B, self.A)
        with self.w.on(self.B):
            self.assertFalse(os.path.exists(wordpack.path_for("it", "en")), "a pair it lacks is not sent by itself")
            o = syncpacks.offers("it", "en")
            self.assertEqual([(x["id"], x["name"], x["size"]) for x in o],
                             [(self.A.id, "A", os.path.getsize(made))])     # its name as the partners' list says it
            s = wordspage.state("it", "en")
            self.assertEqual([x["id"] for x in s["offers"]], [self.A.id])
            self.assertIsNotNone(s["free"])
        t = self.tap(self.A)
        self.assertEqual(t["state"], "done", t)
        with self.w.on(self.B):
            st = wordjobs.pack_state("it", "en")
            self.assertEqual((st["state"], st["fetched_from"], st["fetched_from_id"]),
                             ("current", "A", self.A.id))
            self.B.w("words/it-en/schedule/cane.json", SCHED)
            before = words_of(wordpack.path_for("it", "en"))
        # fetched on a tap: nothing was settled by sync, so Settings -> Devices has no line of it (UX review 12)
        self.assertEqual(self.lines(self.B), [])
        # the computer builds the pair again; the next pull brings it, unasked
        made = self.pack(self.A, extra=self.extra(2))
        got = self.pull(self.B, self.A)
        self.assertEqual(got.get("packs"), [{"pair": "it-en", "what": "replaced", "size": os.path.getsize(made)}], got)
        with self.w.on(self.B):
            # the pull's line on the pages counts the pack it brought (UX review 12: it said "0 received")
            import workstate
            self.assertTrue(workstate.snapshot()["last"][self.A.id].startswith("1 received"),
                            workstate.snapshot()["last"])
            self.assertEqual(words_of(wordpack.path_for("it", "en")), before + 2)
            self.assertEqual(wordjobs.pack_state("it", "en")["state"], "current")
            self.assertEqual(X.pending(), [], "nothing asked")
            self.assertEqual(self.B.read("words/it-en/schedule/cane.json").decode(), SCHED, "progress untouched")
            # (the lock whoever reads the person's books for the pack takes turns by stays there, empty: lib/onewriter.py)
            self.assertEqual([n for n in os.listdir(self.B.p("corpus")) if n.startswith(".") and n != ".it-en.chunks.db.lock"], [])
            self.assertEqual(os.listdir(os.path.join(X._home(), syncpacks.PARTS)), [], "no part left behind")
        self.assertIn(("pack", os.path.getsize(made), None), self.lines(self.B))
        # the same again: nothing to do
        self.assertEqual(self.pull(self.B, self.A).get("packs"), [])

    def test_the_computers_machine_readings_come_with_its_pack(self):
        """a0.8.3 (the owner, 2026-12-12): the readings the computer made into its pack travel with it, and the
        device's exercise carries them and their credit, though the device has no translator."""
        import translators
        import wordgen
        import wordmachine
        noinstalls.translators(self)
        self.pack(self.A, extra=F.solo_words(), when=time.time() - 600)
        self.pull(self.B, self.A)
        self.assertEqual(self.tap(self.A)["state"], "done")
        fixed = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "translators", "fixedline.py")
        was = os.environ.get(translators.ENV)
        os.environ[translators.ENV] = fixed
        try:
            with self.w.on(self.A):
                got = wordmachine.make("it", "en", say=lambda *_: None)
        finally:
            if was is None:
                os.environ.pop(translators.ENV, None)
            else:
                os.environ[translators.ENV] = was
        self.assertEqual(got["count"], 3)
        self.assertEqual([p["what"] for p in self.pull(self.B, self.A)["packs"]], ["replaced"],
                         "the file's time moved: the next sync carries it")
        with self.w.on(self.B):
            self.assertIsNone(translators.serving("it", "en"), "no translator on the device")
            st = wordmachine.state("it", "en")
            self.assertEqual((st["count"], st["of"], st["can"], st["by"]["provider"]), (3, 3, False, "fixedline"))
            pack = sqlite3.connect("file:%s?mode=ro" % wordpack.path_for("it", "en"), uri=True)
            try:
                ex = wordgen.make(pack, "forno", None, {"lang": "it", "gloss": "en"}, set(), "a")
            finally:
                pack.close()
            self.assertEqual(ex["machine"]["stored"], "THE FIXED LINE OF THE MADE-UP TRANSLATOR")
            self.assertEqual(ex["machine"]["by"]["reliability"], "THE MADE-UP TRANSLATOR'S OWN LINE ON ITS RELIABILITY.")
            self.assertEqual(wordjobs.pack_state("it", "en")["state"], "current")

    def test_a_pair_with_few_sentences_says_so_on_the_device_its_pack_came_to(self):
        # the brief's W4, "and on a device that got the pack from a computer": the line is the pack's own (its meta
        # `bands`, written by the computer's builder), so it travels with the pack the sync brings -- under the line
        # it is said, over it nothing -- and the copy's meta is the sync's own (made_at: the computer's file time)
        under = [{"level": 1, "words": 8, "usable": 8}, {"level": 2, "words": 6, "usable": 5},
                 {"level": 3, "words": 6, "usable": 5}, {"level": 4, "words": 30, "usable": 30}]
        over = [{"level": 1, "words": 8, "usable": 8}, {"level": 2, "words": 6, "usable": 6},
                {"level": 3, "words": 6, "usable": 6}, {"level": 4, "words": 30, "usable": 0}]
        self.pack(self.A, when=time.time() - 600, bands=over)
        self.pull(self.B, self.A)
        self.assertEqual(self.tap(self.A)["state"], "done")
        with self.w.on(self.B):
            self.assertIsNone(wordspage.pack_state("it", "en")["few_sentences"], "over the line: nothing said")
        made = self.pack(self.A, extra=self.extra(1), when=time.time() - 300, bands=under)
        got = self.pull(self.B, self.A)                              # syncpacks.after_pull, at the pull's end
        self.assertEqual([p["what"] for p in got["packs"]], ["replaced"], got)
        with self.w.on(self.B):
            ps = wordspage.pack_state("it", "en")
            self.assertEqual((ps["state"], ps["fetched_from_id"]), ("current", self.A.id), ps)
            self.assertEqual(ps["few_sentences"], {"words": 20, "usable": 18, "levels": [1, 3]})
            meta = syncpacks._meta(wordpack.path_for("it", "en"))
            self.assertEqual(float(meta["made_at"]), os.path.getmtime(made), "made_at: the computer's file time")
            # and the page's state carries it as the computer's does
            self.assertEqual(wordspage.state("it", "en")["pack"]["few_sentences"]["usable"], 18)
        self.pack(self.A, extra=self.extra(2), bands=over)
        self.assertEqual([p["what"] for p in self.pull(self.B, self.A)["packs"]], ["replaced"])
        with self.w.on(self.B):
            self.assertIsNone(wordspage.pack_state("it", "en")["few_sentences"], "over the line again: nothing said")

    def test_the_rules_for_large_things_hold_it_and_the_next_sync_brings_it(self):
        self.pack(self.A, when=time.time() - 600)
        self.pull(self.B, self.A)
        self.tap(self.A)
        self.pack(self.A, extra=self.extra(1), when=time.time() - 300)
        # too little room
        self.free = 1000
        got = self.pull(self.B, self.A)
        self.assertEqual([p["what"] for p in got["packs"]], ["held"], got)
        with self.w.on(self.B):
            st = wordjobs.pack_state("it", "en")
            self.assertEqual((st["state"], st["action"]), ("behind", "sync"), st)
            self.assertIn("too little room", st["why"])
        self.assertTrue(any(w == "pack-held" and "too little room" in why for w, _s, why in self.lines(self.B)))
        # mobile data, the setting off
        self.free = None
        metered.is_metered = lambda: True
        got = self.pull(self.B, self.A)
        self.assertIn("mobile data", got["packs"][0]["why"])
        # a language this device leaves out
        metered.is_metered = self.was[3]
        with self.w.on(self.B):
            X.set_holding(languages=["italian"])
        self.assertIn("leaves Italian out", self.pull(self.B, self.A)["packs"][0]["why"])
        with self.w.on(self.B):
            X.set_holding(languages=[])
        # the next sync with nothing in the way brings it, and the held line goes
        got = self.pull(self.B, self.A)
        self.assertEqual([p["what"] for p in got["packs"]], ["replaced"], got)
        whats = [w for w, _s, _y in self.lines(self.B)]
        self.assertIn("pack", whats)
        self.assertNotIn("pack-held", whats)
        with self.w.on(self.B):
            self.assertEqual(wordjobs.pack_state("it", "en")["state"], "current")

    def test_a_pack_removed_on_the_device_is_not_sent_again(self):
        self.pack(self.A, when=time.time() - 600)
        self.pull(self.B, self.A)
        self.tap(self.A)
        with self.w.on(self.B):
            os.unlink(wordpack.path_for("it", "en"))
        self.pack(self.A, extra=self.extra(1))
        self.assertEqual(self.pull(self.B, self.A).get("packs"), [])
        with self.w.on(self.B):
            self.assertFalse(os.path.exists(wordpack.path_for("it", "en")))
            self.assertEqual([x["id"] for x in syncpacks.offers("it", "en")], [self.A.id], "offered again, on a tap")

    def test_another_computers_pack_replaces_it_only_on_a_tap(self):
        self.pack(self.A, when=time.time() - 600)
        self.pull(self.B, self.A)
        self.tap(self.A)
        self.pack(self.C, extra=self.extra(3))                       # newer, on another computer
        self.assertEqual(self.pull(self.B, self.C).get("packs"), [])
        with self.w.on(self.B):
            self.assertEqual(wordjobs.pack_state("it", "en")["fetched_from_id"], self.A.id)
            ids = [x["id"] for x in wordspage.state("it", "en")["offers"]]
            # A offers the very pack here (a0.8.2: a copy is known by its maker's sha), so only C's is offered
            self.assertEqual(set(ids), {self.C.id})
        self.assertEqual(self.tap(self.C)["state"], "done")
        with self.w.on(self.B):
            self.assertEqual(wordjobs.pack_state("it", "en")["fetched_from_id"], self.C.id)

    def test_a_devices_pack_goes_nowhere_and_a_sync_builds_nothing(self):
        self.pack(self.A, when=time.time() - 600)
        self.pull(self.B, self.A)
        self.tap(self.A)
        with self.w.on(self.A):
            os.unlink(wordpack.path_for("it", "en"))
        with self.w.on(self.B):
            X.sync_with(self.A.id)
            self.assertEqual(syncpacks.offered(), {}, "a device offers nothing")
        with self.w.on(self.A):
            self.assertFalse(os.path.exists(wordpack.path_for("it", "en")))
            self.assertEqual(syncpacks.offers("it", "en"), [])
        self.assertEqual(self.builds, [])

    # -- a0.8.2: a computer, too, gets a paired computer's pack
    def test_a_computer_gets_another_computers_pack_on_a_tap_then_kept_up_to_date(self):
        made = self.pack(self.A, when=time.time() - 600)
        got = self.pull(self.C, self.A)
        self.assertEqual(got.get("packs"), [], "a pair the computer lacks is not sent by itself")
        with self.w.on(self.C):
            self.assertFalse(os.path.exists(wordpack.path_for("it", "en")))
            self.assertEqual([(x["id"], x["size"]) for x in syncpacks.offers("it", "en")],
                             [(self.A.id, os.path.getsize(made))])
            s = wordspage.state("it", "en")
            self.assertFalse(s["device"])
            self.assertEqual([x["id"] for x in s["offers"]], [self.A.id], "the computer's page offers it")
            self.assertEqual(wordspage.gloss_state("it", "en")["state"], "offered")
        t = self.tap(self.A, self.C)
        self.assertEqual(t["state"], "done", t)
        with self.w.on(self.C):
            st = wordjobs.pack_state("it", "en")
            self.assertEqual((st["state"], st["fetched_from_id"]), ("current", self.A.id))
            self.C.w("words/it-en/schedule/cane.json", SCHED)
            before = words_of(wordpack.path_for("it", "en"))
        # A builds the pair again: C is told its copy is behind, with "sync", and the next pull brings it
        made = self.pack(self.A, extra=self.extra(2))
        got = self.pull(self.C, self.A)
        self.assertEqual(got.get("packs"), [{"pair": "it-en", "what": "replaced", "size": os.path.getsize(made)}], got)
        with self.w.on(self.C):
            self.assertEqual(words_of(wordpack.path_for("it", "en")), before + 2)
            self.assertEqual(wordjobs.pack_state("it", "en")["state"], "current")
            self.assertEqual(self.C.read("words/it-en/schedule/cane.json").decode(), SCHED, "progress untouched")
        self.assertIn(("pack", os.path.getsize(made), None), self.lines(self.C))
        self.assertEqual(self.builds, [], "the sync started no build")

    def test_a_computers_fetched_pack_is_behind_its_maker_not_its_own_sentences(self):
        self.pack(self.A, when=time.time() - 600)
        self.pull(self.C, self.A)
        self.tap(self.A, self.C)
        with self.w.on(self.C):                     # C has sentences of its own, newer than the pack: beside the point
            c = corpus.create(corpus.path_for("it", "en"))
            c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('built', '2099-01-01')")
            c.commit()
            c.close()
            self.assertEqual(wordjobs.pack_state("it", "en")["state"], "current")
        # A builds again; C's next pull hears it but has no room for it: its copy is behind its MAKER, to be
        # brought by a sync (not built here), and the computer's page says why
        self.pack(self.A, extra=self.extra(1))
        self.free = 1
        got = self.pull(self.C, self.A)
        self.assertEqual([p["what"] for p in got["packs"]], ["held"], got)
        with self.w.on(self.C):
            st = wordjobs.pack_state("it", "en")
            self.assertEqual((st["state"], st["action"]), ("behind", "sync"), st)
            self.assertIn("too little room on this computer", st["why"])

    def test_a_pack_a_computer_built_is_never_replaced_by_a_sync(self):
        own = self.pack(self.C, when=time.time() - 600)
        mine = words_of(own)
        self.pack(self.A, extra=self.extra(3))                       # newer, on the other computer
        self.assertEqual(self.pull(self.C, self.A).get("packs"), [])
        with self.w.on(self.C):
            self.assertEqual(words_of(wordpack.path_for("it", "en")), mine, "its own pack stays")
            self.assertEqual(wordjobs.pack_state("it", "en")["fetched_from_id"], "")
            self.assertEqual([x["id"] for x in wordspage.state("it", "en")["offers"]], [self.A.id],
                             "offered as Take A's pack instead, on a tap only")
        self.assertEqual(self.tap(self.A, self.C)["state"], "done")
        with self.w.on(self.C):
            self.assertEqual(wordjobs.pack_state("it", "en")["fetched_from_id"], self.A.id)
            self.assertEqual(words_of(wordpack.path_for("it", "en")), mine + 3)

    def test_a_copy_is_offered_at_its_makers_time_and_never_back_to_its_maker(self):
        made = self.pack(self.A, when=time.time() - 600)
        self.pull(self.C, self.A)
        self.tap(self.A, self.C)
        with self.w.on(self.A):
            theirs = syncpacks.offered()["it-en"]
        with self.w.on(self.C):
            copy = syncpacks.offered()["it-en"]
        self.assertNotEqual(copy["sha"], theirs["sha"], "the copy's meta says where it came from")
        self.assertEqual(copy["origin_sha"], theirs["sha"], "known as the same pack by its maker's sha")
        self.assertAlmostEqual(copy["made_at"], os.path.getmtime(made), places=3)
        self.pull(self.A, self.C)
        with self.w.on(self.A):
            self.assertEqual(syncpacks.offers("it", "en"), [], "the very pack here is not offered back")
            self.assertEqual(wordjobs.pack_state("it", "en")["fetched_from_id"], "")
        # a device paired with C alone is told C's copy is as new as A's own
        self.pull(self.B, self.C)
        with self.w.on(self.B):
            o = syncpacks.offers("it", "en")
            self.assertEqual([(x["id"], round(float(x["made_at"]), 3)) for x in o],
                             [(self.C.id, round(os.path.getmtime(made), 3))])

    # -- a0.8.2: deleting a pack
    def test_deleting_a_pack_keeps_progress_and_it_is_offered_again(self):
        self.pack(self.A, when=time.time() - 600)
        self.pull(self.C, self.A)
        self.tap(self.A, self.C)
        with self.w.on(self.C):
            self.C.w("words/it-en/schedule/cane.json", SCHED)
            size = os.path.getsize(wordpack.path_for("it", "en"))
            self.assertEqual(wordjobs.delete("it", "en"), size)
            self.assertFalse(os.path.exists(wordpack.path_for("it", "en")))
            self.assertEqual(self.C.read("words/it-en/schedule/cane.json").decode(), SCHED, "progress kept")
            self.assertEqual(wordjobs.delete("it", "en"), 0, "nothing left: nothing to free")
        self.pack(self.A, extra=self.extra(1))
        self.assertEqual(self.pull(self.C, self.A).get("packs"), [], "not sent again by itself")
        with self.w.on(self.C):
            self.assertFalse(os.path.exists(wordpack.path_for("it", "en")))
            self.assertEqual([x["id"] for x in syncpacks.offers("it", "en")], [self.A.id], "offered again")

    def test_a_pack_being_fetched_is_not_deleted(self):
        self.pack(self.A)
        self.pull(self.B, self.A)
        with self.w.on(self.B):
            pair = "it-en"
            tid = tasks.start("words", "fetching", lambda t: time.sleep(0.5), pair=pair, get_from=self.A.id)
            try:
                with self.assertRaises(wordjobs.WordsJobError) as cm:
                    wordjobs.delete("it", "en")
                self.assertIn("being fetched", str(cm.exception))
            finally:
                deadline = time.time() + 5
                while (tasks.get(tid) or {}).get("state") in ("running", "waiting") and time.time() < deadline:
                    time.sleep(0.05)

    def test_a_pack_the_computer_calls_behind_is_still_sent(self):
        self.pack(self.A, when=time.time() - 600)
        self.pull(self.B, self.A)
        self.tap(self.A)
        self.pack(self.A, extra=self.extra(1))
        with self.w.on(self.A):                                       # sentences fetched again after it: behind
            c = corpus.create(corpus.path_for("it", "en"))
            c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('built', '2099-01-01')")
            c.commit()
            c.close()
            self.assertEqual(wordjobs.pack_state("it", "en")["state"], "behind")
        self.assertEqual([p["what"] for p in self.pull(self.B, self.A)["packs"]], ["replaced"])
        self.assertEqual(self.builds, [], "the sync started no build")

    # -- a0.8.3 item 7: a tap's fetch outlives the page, and a cut one goes on from its part
    def _wrap_fetch(self, on_chunk):
        """syncpacks._fetch in chunks of 4 KB, `on_chunk(done, total)` after each, the offsets asked recorded."""
        real, chunk = syncpacks._fetch, X.CHUNK
        X.CHUNK = 4096
        self.offsets = []

        def fetch(call, row, progress=None, cancel=None):
            def calling(op, payload):
                if op == "sync.blob":
                    self.offsets.append(payload["offset"])
                    if getattr(self, "on_blob", None):
                        self.on_blob()
                return call(op, payload)

            def prog(done, total):
                on_chunk(done, total)
                if progress:
                    progress(done, total)
            return real(calling, row, prog, cancel)
        syncpacks._fetch = fetch

        def undo():
            syncpacks._fetch, X.CHUNK = real, chunk
        self.addCleanup(undo)

    def test_a_sync_in_the_middle_of_a_taps_fetch_leaves_it_going(self):
        # the app syncs when a page is left (a change here, the app's wake): that pull swept the part being written
        self.pack(self.A, extra=self.extra(8))
        self.pull(self.B, self.A)
        fired = []

        def on_chunk(done, total):
            if not fired:
                fired.append(done)
                self.pull(self.B, self.A)
        self._wrap_fetch(on_chunk)
        t = self.tap(self.A)
        self.assertTrue(fired and len(self.offsets) > 2, self.offsets)
        self.assertEqual(t["state"], "done", t)
        with self.w.on(self.B):
            self.assertEqual(wordjobs.pack_state("it", "en")["state"], "current")

    def test_a_cut_fetch_goes_on_from_what_arrived_even_after_a_sync(self):
        self.pack(self.A, extra=self.extra(8))
        self.pull(self.B, self.A)
        cut = []

        def on_chunk(done, total):
            if not cut and done >= 3 * 4096:
                cut.append(done)
                raise RuntimeError("the app stopped")
        self._wrap_fetch(on_chunk)
        t = self.tap(self.A)
        self.assertEqual(t["state"], "failed", t)
        self.pull(self.B, self.A)                          # the sync at the app's next start
        self.offsets = []
        said = []

        def on_blob():
            # what the task says before the first piece of the second try arrives (the phase-2 review's B 1)
            if not said:
                tid = syncpacks._GETTING.get(syncpacks._pair_name("it", "en"))
                said.append(tasks.get(tid)["done"])
                said.append(tasks.get(tid)["line"])
        self.on_blob = on_blob
        self.addCleanup(setattr, self, "on_blob", None)
        t = self.tap(self.A)
        self.assertEqual(t["state"], "done", t)
        self.assertEqual(self.offsets[0], cut[0], "it went on from what arrived, not from zero: %s" % self.offsets[:3])
        self.assertEqual(said, [cut[0], "Arriving"],
                         "the line counts what arrived from the start, never 0 of the size; under its heading it says "
                         "only what is new (B 8: not \"Fetching the practice pack from …\" twice)")
        with self.w.on(self.B):
            self.assertEqual(os.listdir(os.path.join(X._home(), syncpacks.PARTS)), [], "no part left behind")
            # a restart that cut it: its recipe says how it goes on (lib/tasks.py resumer)
            self.assertEqual(tasks.get(t["id"])["resume"]["kind"], syncpacks.RESUME_KIND)

    def test_a_computer_that_falls_silent_is_said(self):
        # the phase-2 review's B 5: an unreachable computer answers nothing; the line says so after SILENT_SAY s
        self.pack(self.A, extra=self.extra(2))
        self.pull(self.B, self.A)
        self._wrap_fetch(lambda done, total: None)
        old = syncpacks.SILENT_SAY
        syncpacks.SILENT_SAY = 1
        self.addCleanup(setattr, syncpacks, "SILENT_SAY", old)
        said = []

        def on_blob():
            if len(self.offsets) == 2 and not said:     # the second piece: the computer silent for a while
                tid = syncpacks._GETTING.get(syncpacks._pair_name("it", "en"))
                time.sleep(2.6)
                said.append(tasks.get(tid)["line"])
        self.on_blob = on_blob
        self.addCleanup(setattr, self, "on_blob", None)
        t = self.tap(self.A)
        self.assertEqual(t["state"], "done", t)
        self.assertTrue(said and "has not answered for" in said[0] and "what arrived is kept" in said[0], said)


if __name__ == "__main__":
    unittest.main()
