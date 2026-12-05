# SPDX-License-Identifier: GPL-3.0-or-later
"""A partner that only calls (a0.7.1, lane 1D; docs/sync.md "A partner that only calls").

    flock ~/.cache/parseh-suite.lock python3 -m unittest tests/test_sync_calls_only.py

Two installs in one process (tests/syncfake.py): C, a computer, and D, a
device that only calls (syncid.set_device(calls_only=True)).  NOTHING LISTENS
ON D: the fake transport refuses every call to it and counts it
(World.to_calls_only), and every test ends by checking that count is zero --
C never pulls from, nudges, asks or tells D anything.  D syncs both ways in
its own call: its pull, then its send (syncexchange.push: sync.offer,
sync.need, sync.put, sync.apply), which C runs as a pull whose transport is
D's upload.  The rules, the jobs and the stores are the real modules.

  * the flag is its own (never inferred from "send only"), and app mode sets it;
  * a document both ways; C's version kept for a day; C's own sync with D says why not;
  * changed on both: the newer wins, whichever side made it (a0.8.0: never asked);
  * deletions both ways, unasked; deleted on one and edited on the other: the
    edit comes back; progress (the newest latest answer) and additions;
  * the open-editor rule on C: the sent version waits, then is taken;
  * a send cut halfway, resumed from where it stopped;
  * jobs asked by D: the input put before the offer is taken (a cut piece resumed),
    the unit sent first when C lacks D's version, followed by jobs.state, the
    result brought home by D's pull; never a jobs.input, nor any call to D.
"""
import json
import os
import sys
import time
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from syncfake import World, logged_at      # noqa: E402
from test_sync_jobs import book, fake_build, fake_words, BOOK, CAN, CANNOT   # noqa: E402
import clips                    # noqa: E402
import decks                    # noqa: E402
import store                    # noqa: E402
import syncexchange as X        # noqa: E402
import syncid                   # noqa: E402
import synckeep                 # noqa: E402
import synclock                 # noqa: E402
import synclog                  # noqa: E402
import syncjobs as J            # noqa: E402
import syncrules as R           # noqa: E402

DOC = "---\nlang: fa\ntitle: Doc\n---\n# Doc\n\nline one\nline two\n"


class CallsOnly(unittest.TestCase):
    def setUp(self):
        self.w = World("C", "D").__enter__()
        self.C, self.D = self.w.C, self.w.D
        for inst in (self.C, self.D):
            with self.w.on(inst):
                syncid.set_name(inst.name)
        self.w.device(self.D, calls_only=True)
        self._rules = dict(X.RULES)
        self._hooks = (list(X.ON_TAKEN), list(X.BEFORE_PULL), list(X.AFTER_PULL), list(X.AFTER_PUSH))
        self._chunk = (X.CHUNK, J.CHUNK)
        R.install()
        J.forget()
        J.register()
        self._was_jobs = (dict(J.RUNNERS), dict(J.CAPS_FORCE), J.INLINE)

    def tearDown(self):
        X.SEND_CUT = None
        J.PUT_CUT = None
        X.CHUNK, J.CHUNK = self._chunk
        J.RUNNERS.clear()
        J.RUNNERS.update(self._was_jobs[0])
        J.CAPS_FORCE.clear()
        J.CAPS_FORCE.update(self._was_jobs[1])
        J.INLINE = self._was_jobs[2]
        J.forget()
        X.RULES.clear()
        X.RULES.update(self._rules)
        X.ON_TAKEN[:], X.BEFORE_PULL[:], X.AFTER_PULL[:], X.AFTER_PUSH[:] = self._hooks
        R.close()
        calls = list(self.w.to_calls_only)
        self.w.__exit__(None, None, None)
        self.assertEqual(calls, [], "something called the partner that only calls")

    # -- helpers
    def on(self, inst, fn, *a, **kw):
        with self.w.on(inst):
            return fn(*a, **kw)

    def dsync(self):
        """D's sync with C: its pull, then its send -- the only way they ever sync."""
        got = self.on(self.D, X.sync_with, self.C.id)
        self.assertTrue(got.get("complete"), got)
        self.assertIn("sent", got, "a device that only calls sends instead of nudging")
        self.assertNotIn("nudged", got)
        return got

    def units(self, inst, prefix=""):
        with self.w.on(inst):
            synclog.scan()
            return {r["unit"]: r["hash"] for r in synclog.rows(prefix, deleted=False)}

    def doc_on(self, inst):
        with self.w.on(inst):
            store.create(DOC)
        uid = next(iter(self.units(inst, "doc:")))
        return uid, "markdown/library/" + uid[4:] + "/source.md"

    def doc_apart(self):
        uid, rel = self.doc_on(self.C)
        self.dsync()
        self.assertEqual(self.C.read(rel), self.D.read(rel))
        self.C.w(rel, DOC.replace("line two", "line two, as C wrote it"))
        self.D.w(rel, DOC.replace("line one", "line one, as D wrote it"))
        return uid, rel

    # ---------------------------------------------------------------- the flag
    def test_the_flag_is_its_own_and_app_mode_sets_it(self):
        with self.w.on(self.C):
            self.assertEqual(syncid.device(), {"send_only": False, "holds_little": False, "calls_only": False})
            self.assertEqual(syncid.set_device(send_only=True)["calls_only"], False,
                             "never inferred from send only")
            syncid.set_device(send_only=False)
            was = sys.modules.get("appmode")
            sys.modules["appmode"] = types.SimpleNamespace(on=lambda: True)
            try:
                self.assertTrue(syncid.device()["calls_only"], "in app mode it always only calls")
            finally:
                if was is None:
                    sys.modules.pop("appmode", None)
                else:
                    sys.modules["appmode"] = was
            self.assertFalse(syncid.device()["calls_only"])
        with self.w.on(self.D):
            self.assertEqual(syncid.device(), {"send_only": False, "holds_little": False, "calls_only": True})

    # ---------------------------------------------------------------- both ways
    def test_a_document_both_ways_and_the_computer_never_calls(self):
        uid, rel = self.doc_on(self.C)
        got = self.dsync()
        self.assertIn(uid, got["taken"])
        self.assertEqual(self.C.read(rel), self.D.read(rel))
        self.D.w(rel, DOC.replace("line two", "line two, written on D"))
        got = self.dsync()
        self.assertEqual(got["sent"]["sent"], [uid], got)
        self.assertEqual(got["sent"]["theirs"]["taken"], [uid], got)
        self.assertIn(b"written on D", self.C.read(rel))
        with self.w.on(self.C):
            self.assertIn(uid, [e["unit"] for e in synckeep.entries() if e["why"] == "incoming"],
                          "C's version is kept for a day")
            # C's own ways to sync with D say why not, and call nothing
            out = X.sync_with(self.D.id)
            self.assertFalse(out["complete"])
            self.assertIn("only calls", out["error"])
            self.assertTrue(out["calls_only"])
            X.request(self.D.id, "a test")
            X.request(None, "a test")
            self.assertNotIn(self.D.id, X._SCHED["wanted"])
            self.assertEqual(X._partners(), [])
            ans, _ = X.op_nudge(self.D.id, {}, None)
            self.assertTrue(ans["calls_only"])
        self.assertEqual(self.units(self.C), self.units(self.D))
        # nothing to send the second time: the offer asks for nothing
        got = self.dsync()
        self.assertEqual(got["sent"]["sent"], [])
        self.assertEqual(got["sent"]["blobs"]["bytes"], 0)

    def test_the_device_is_never_idle_between_its_pull_and_its_send(self):
        """The app's shell keeps its foreground service while /__work says busy;
        a device's sync is its pull and then its send, so every snapshot taken
        from the first busy to the end must say busy -- and the line it leaves
        names both directions."""
        import workstate
        uid, rel = self.doc_on(self.C)
        self.dsync()
        self.D.w(rel, DOC.replace("line two", "line two, written on D"))
        with self.w.on(self.D):
            home = synclog.home()
        seen = []
        real = workstate._changed

        def changed():
            real()
            items = [f for tree, f in workstate._active.values() if tree == home]
            seen.append((bool(items), [f.get("phase") for f in items]))
        workstate._changed = changed
        try:
            got = self.dsync()
        finally:
            workstate._changed = real
        self.assertEqual(got["sent"]["sent"], [uid], got)
        busy = [b for b, _ in seen]
        self.assertIn(True, busy)
        first, last = busy.index(True), len(busy) - 1 - busy[::-1].index(True)
        self.assertNotIn(False, busy[first:last + 1], seen)        # never idle in between
        self.assertTrue(any("sending" in ph for _, ph in seen), seen)  # the send ran inside it
        with self.w.on(self.D):
            line = workstate.snapshot()["last"][self.C.id]
            self.assertFalse(workstate.snapshot()["busy"])
        self.assertRegex(line, r"^0 received · 1 sent")

    def test_a_sync_in_two_steps_says_what_both_received(self):
        """A sync asked while another runs is that session's next step: ONE record on the pages, so its line says
        the whole of it -- not "0 received" after a first step that brought something (a0.8.0, UX review 12: a
        practice pack brought by the device's own sync, then a Sync now with nothing left to bring)."""
        import workstate
        self.doc_on(self.C)
        with self.w.on(self.D):
            s = X._open(self.C.id, "a test", started=True)
            try:
                first = X.sync_with(self.C.id, why="a test", session=s)
                self.assertEqual(len(first["taken"]), 1, first)
                second = X.sync_with(self.C.id, why="sync now", session=s)
                self.assertEqual(second["taken"], [], second)
                line = workstate.snapshot()["last"][self.C.id]
            finally:
                X._settle(s)
            self.assertRegex(line, r"^1 received · 0 sent")
            # the next sync is a session of its own: its line is its own
            self.assertRegex(X.sync_with(self.C.id) and workstate.snapshot()["last"][self.C.id], r"^0 received · 0 sent")

    def test_the_computer_receiving_a_first_send_does_not_speak_of_a_first_sync(self):
        """"The first sync brings everything this device keeps" is the puller's
        line; the computer applying a device's first send never says it."""
        import workstate
        self.doc_on(self.D)
        with self.w.on(self.C):
            home = synclog.home()
        seen, real = [], workstate._changed

        def changed():
            real()
            seen.extend(dict(f) for tree, f in workstate._active.values() if tree == home and f["what"] == "sync")
        workstate._changed = changed
        try:
            got = self.dsync()
        finally:
            workstate._changed = real
        self.assertEqual(len(got["sent"]["sent"]), 1, got)
        self.assertTrue(seen)
        self.assertFalse(any(f.get("first") for f in seen), [f for f in seen if f.get("first")])

    # ---------------------------------------------------------------- changed on both: the newer wins (a0.8.0)
    def _newer(self, newer):
        uid, rel = self.doc_on(self.C)
        self.dsync()
        order = (self.C, self.D) if newer == "D" else (self.D, self.C)
        at = time.time() + 60
        for i, inst in enumerate(order):                    # each change recorded in its own log, in this order:
            inst.w(rel, DOC.replace("line two", "line two, as %s wrote it" % inst.name))
            with logged_at(at + i):                         # its stamp set here, never the clock between two writes
                self.units(inst)
        got = self.dsync()
        self.assertEqual(got["held"], [], got)
        self.assertEqual(got["sent"]["theirs"]["held"], [], got)
        self.dsync()
        want = ("as %s wrote it" % newer).encode()
        for inst in (self.C, self.D):
            self.assertIn(want, inst.read(rel), inst.name)
            with self.w.on(inst):
                self.assertFalse(hasattr(R, "questions"))
                self.assertEqual(X.pending(), [], inst.name)
        loser = self.C if newer == "D" else self.D
        with self.w.on(loser):
            line = [e for e in R.settled() if e["unit"] == uid]
            self.assertEqual([(e["what"], e["here_won"]) for e in line], [("newer", False)])
            self.assertEqual(len(R.diffs()), 1)
        self.assertEqual(self.units(self.C), self.units(self.D))

    def test_changed_on_both_the_devices_newer_wins(self):
        self._newer("D")

    def test_changed_on_both_the_computers_newer_wins(self):
        self._newer("C")

    # ---------------------------------------------------------------- deletions
    def test_deletions_go_both_ways_unasked(self):
        u1, rel1 = self.doc_on(self.C)
        self.dsync()
        with self.w.on(self.C):                             # deleted on the computer: gone on the device
            store.delete(u1[4:].split("/")[-1])
        got = self.dsync()
        self.assertEqual(got["held"], [], got)
        self.assertFalse(os.path.exists(self.D.p(rel1)) or os.path.exists(self.C.p(rel1)))
        u2, rel2 = self.doc_on(self.C)
        self.dsync()
        with self.w.on(self.D):                             # deleted on the device: gone on the computer
            store.delete(u2[4:].split("/")[-1])
        got = self.dsync()
        self.assertEqual(got["sent"]["theirs"]["held"], [], got)
        self.assertFalse(os.path.exists(self.D.p(rel2)) or os.path.exists(self.C.p(rel2)))
        with self.w.on(self.C):
            self.assertIn(u2, [k["unit"] for k in R.kept() if k["why"] == "deletion"])
        self.assertEqual(self.units(self.C), self.units(self.D))

    def test_deleted_on_one_edited_on_the_other_comes_back(self):
        for deleter in ("C", "D"):
            with self.subTest(deleted_on=deleter):
                uid, rel = self.doc_on(self.C)
                self.dsync()
                gone, kept = (self.C, self.D) if deleter == "C" else (self.D, self.C)
                with self.w.on(gone):
                    store.delete(uid[4:].split("/")[-1])
                kept.w(rel, DOC.replace("line two", "line two, edited on " + kept.name))
                self.units(gone), self.units(kept)
                self.dsync()
                self.dsync()
                for inst in (self.C, self.D):
                    self.assertIn(("edited on " + kept.name).encode(), inst.read(rel) or b"", inst.name)
                    with self.w.on(inst):
                        self.assertEqual(X.pending(), [], inst.name)
                with self.w.on(gone):
                    self.assertEqual([(e["what"], e["deleted_here"]) for e in R.settled() if e["unit"] == uid],
                                     [("back", True)])
                self.assertEqual(self.units(self.C), self.units(self.D))

    # ---------------------------------------------------------------- never asked
    def test_progress_latest_wins_and_additions_combine(self):
        with self.w.on(self.C):
            deck = decks.create_deck("Words", "fa")
            i1 = decks.add_item(deck["folder"], deck["slug"], ":::exercise flashcard\nfront: a\nback: b\n:::")
            i2 = decks.add_item(deck["folder"], deck["slug"], ":::exercise flashcard\nfront: c\nback: d\n:::")
        self.C.w("youtube/anki/seen.json", json.dumps({"g1": "2026-11-01"}))
        self.dsync()
        base = "exercises/%s/%s/schedule/" % (deck["folder"], deck["slug"])

        def sched(when, rating):
            return json.dumps({"state": {"reps": 1, "last_review": when},
                               "history": [{"at": when, "rating": rating}]})
        self.C.w(base + i1["id"] + ".json", sched("2026-11-24T11:00:00+00:00", "again"))   # newer on C
        self.D.w(base + i1["id"] + ".json", sched("2026-11-24T10:00:00+00:00", "good"))
        self.D.w(base + i2["id"] + ".json", sched("2026-11-24T09:00:00+00:00", "easy"))    # only on D
        self.C.w("youtube/anki/seen.json", json.dumps({"g1": "2026-11-01", "gC": "2026-11-20"}))
        self.D.w("youtube/anki/seen.json", json.dumps({"g1": "2026-11-01", "gD": "2026-11-21"}))
        got = self.dsync()
        self.assertEqual(got["held"], [], got)
        self.assertEqual(got["sent"]["theirs"]["held"], [], got)
        self.dsync()
        for inst in (self.C, self.D):
            self.assertIn(b"again", inst.read(base + i1["id"] + ".json"), inst.name)
            self.assertIn(b"easy", inst.read(base + i2["id"] + ".json"), inst.name)
            self.assertEqual(sorted(json.loads(inst.read("youtube/anki/seen.json"))), ["g1", "gC", "gD"])
            self.assertEqual(self.on(inst, X.pending), [], inst.name)
        # and the other way round: the newer answer made on D wins on C
        self.D.w(base + i1["id"] + ".json", sched("2026-11-25T08:00:00+00:00", "hard"))
        self.C.w(base + i1["id"] + ".json", sched("2026-11-24T12:00:00+00:00", "good"))
        self.dsync()
        self.dsync()
        for inst in (self.C, self.D):
            self.assertIn(b"hard", inst.read(base + i1["id"] + ".json"), inst.name)
        self.assertEqual(self.units(self.C), self.units(self.D))

    # ---------------------------------------------------------------- batched sends (a0.8.0)
    def _big_deck_on_d(self, n):
        with self.w.on(self.D):
            deck = decks.create_deck("Big", "fa")
            for i in range(n):
                decks.add_item(deck["folder"], deck["slug"], ":::exercise flashcard\nfront: [w%d]{tl}\nback: m%d\n:::" % (i, i))
        return deck

    def _ops(self):
        out = {}
        for c, t, op in self.w.calls:
            if c == "D":
                out[op] = out.get(op, 0) + 1
        return out

    def test_a_big_deck_is_sent_in_a_handful_of_calls(self):
        self.dsync()
        self._big_deck_on_d(250)
        del self.w.calls[:]
        got = self.dsync()
        self.assertEqual(len([u for u in got["sent"]["sent"] if u.startswith("item:")]), 250, got["sent"])
        ops = self._ops()
        self.assertEqual(ops.get("sync.put", 0), 0, ops)
        self.assertLessEqual(ops.get("sync.puts", 0), 3, ops)
        self.assertLessEqual(sum(ops.values()), 15, ops)
        self.assertEqual(self.units(self.C), self.units(self.D))

    def test_an_older_computer_is_sent_one_file_at_a_time(self):
        self.dsync()
        self._big_deck_on_d(30)
        self.w.routes.ROUTES.pop("sync.puts")               # as a Parseh before a0.8.0: no such operation
        del self.w.calls[:]
        got = self.dsync()
        self.assertEqual(len([u for u in got["sent"]["sent"] if u.startswith("item:")]), 30, got["sent"])
        ops = self._ops()
        self.assertEqual(ops.get("sync.puts"), 1, "asked once, then never again in that send")
        self.assertGreaterEqual(ops.get("sync.put", 0), 30, ops)
        self.assertEqual(self.units(self.C), self.units(self.D))

    # ---------------------------------------------------------------- the open-editor rule
    def test_an_editor_open_on_the_computer_holds_what_was_sent(self):
        uid, rel = self.doc_on(self.C)
        self.dsync()
        with self.w.on(self.C):
            token = synclock.open_editor(uid, "a test's editor")
        self.D.w(rel, DOC.replace("line two", "line two, sent while C edits"))
        got = self.dsync()
        self.assertEqual(got["sent"]["theirs"]["waiting"], [uid], got)
        self.assertNotIn(b"sent while C edits", self.C.read(rel))
        with self.w.on(self.C):
            self.assertEqual([p["situation"] for p in X.pending()], ["editing"])
            synclock.close_editor(token)          # asks for a sync with D: never called, it waits for D
        self.dsync()
        self.assertIn(b"sent while C edits", self.C.read(rel))
        self.assertEqual(self.on(self.C, X.pending), [])

    # ---------------------------------------------------------------- a cut send
    def test_a_send_cut_halfway_is_resumed_from_where_it_stopped(self):
        X.CHUNK = 1024
        uid, rel = self.doc_on(self.D)
        big = os.urandom(40 * 1024)
        self.D.w("markdown/library/" + uid[4:] + "/images/big.bin", big)
        import hashlib
        sha = hashlib.sha256(big).hexdigest()

        def cut(s, off):
            if s == sha and off >= 15 * 1024:
                raise X.Failed("the link was cut", transport=True)
        X.SEND_CUT = cut
        got = self.on(self.D, X.sync_with, self.C.id)
        self.assertIn("cut", got["sent"]["error"], got)
        self.assertFalse(os.path.exists(self.C.p(rel)), "nothing written from half a send")
        with self.w.on(self.C):
            part = os.path.join(synclog.home(), "uploads", self.D.id, sha + ".part")
            self.assertEqual(os.path.getsize(part), 15 * 1024)
        X.SEND_CUT = None
        n = len(self.w.calls)
        got = self.dsync()
        self.assertEqual(got["sent"]["sent"], [uid], got)
        folder = self.D.p("markdown/library/" + uid[4:])
        small = [os.path.join(r, f) for r, _, fs in os.walk(folder) for f in fs if f != "big.bin"]
        self.assertTrue(all(os.path.getsize(f) < 1024 for f in small), small)
        self.assertEqual(got["sent"]["blobs"]["bytes"] - sum(os.path.getsize(f) for f in small), 25 * 1024,
                         "only the 25 KB left of the big file were sent again (and the small ones)")
        puts = [c for c in self.w.calls[n:] if c[2] == "sync.put"]
        self.assertEqual(len(puts), 25, puts)               # the big one in pieces, from where it stopped
        self.assertEqual(len([c for c in self.w.calls[n:] if c[2] == "sync.puts"]), 1,
                         "the small ones together (a0.8.0)")
        self.assertEqual(self.C.read("markdown/library/" + uid[4:] + "/images/big.bin"), big)
        self.assertEqual(self.units(self.C), self.units(self.D))
        with self.w.on(self.C):
            self.assertEqual(os.listdir(os.path.join(synclog.home(), "uploads", self.D.id)), [],
                             "what was sent is swept once written")

    # ---------------------------------------------------------------- jobs
    def _jobs(self, kind_caps):
        with self.w.on(self.D):
            J.set_switches(send=True)
        with self.w.on(self.C):
            J.set_switches(accept=True)
        J.INLINE = True
        J.CAPS_FORCE[self.C.id] = dict(CAN, **kind_caps)
        J.CAPS_FORCE[self.D.id] = dict(CANNOT)

    def step(self, n=1):
        for _ in range(n):
            with self.w.on(self.D):
                J.step()

    def test_a_job_whose_input_travels_with_the_offer(self):
        self._jobs({"aligners": ["it"]})
        J.RUNNERS["word-align"] = fake_words
        J.CHUNK = 4096
        audio = self.D.w("tmp/audio.pcm", os.urandom(40000))
        segs = self.D.w("tmp/segs.json", json.dumps([{"start": 0.0, "end": 1.5, "text": " uno due tre"}]))
        deliver = self.D.p("tmp/out")
        cuts = []

        def cut(inner, off):
            if inner == "audio.pcm" and off >= 5 * 4096 and not cuts:
                cuts.append(off)
                raise J._transport_errors()[0]("the link was cut")
        J.PUT_CUT = cut
        with self.w.on(self.D):
            jid = J.ask("word-align", {"lang": "it", "audio": "audio.pcm"}, "Exact word times",
                        prefer=self.C.id, inputs={"audio.pcm": audio, "segments.json": segs},
                        deliver=deliver)["id"]
        self.step()
        self.assertEqual(cuts, [5 * 4096])
        self.assertEqual(self.on(self.D, J.view, jid)["state"], "waiting")
        with self.w.on(self.C):
            self.assertEqual(J.jobs(), [], "not taken before its files are here")
            part = os.path.join(J._files_dir(jid), "in", "audio.pcm.up")
            self.assertEqual(os.path.getsize(part), 5 * 4096)
        n = len(self.w.calls)
        self.step(4)
        st = self.on(self.D, J.view, jid)
        self.assertEqual(st["state"], "done", st)
        later = self.w.calls[n:]
        puts = [c for c in later if c[2] == "jobs.put"]
        self.assertEqual(len(puts), (40000 - 5 * 4096 + 4095) // 4096 + 1, "resumed, not begun again")
        self.assertIn(("D", "C", "jobs.state"), later, "D follows the job by asking")
        self.assertNotIn("jobs.input", [c[2] for c in self.w.calls], "the taker never asks the asker")
        with open(os.path.join(deliver, "segments.json"), encoding="utf-8") as fh:
            self.assertEqual([w["text"] for w in json.load(fh)[0]["words"]], ["uno", "due", "tre"])

    def test_a_job_on_a_unit_the_computer_lacks_is_sent_first_and_its_result_pulled(self):
        self._jobs({})
        J.RUNNERS["book-build"] = fake_build
        book(self.D)
        with self.w.on(self.D):
            jid = J.ask("book-build", {"what": "pdf"}, "Build", unit=BOOK)["id"]
        self.step()
        with self.w.on(self.C):
            self.assertIsNotNone(synclog.get(BOOK), "D sent its book in its own call")
        self.assertIn(("D", "C", "sync.apply"), self.w.calls)
        n = len(self.w.calls)
        self.step(3)
        st = self.on(self.D, J.view, jid)
        self.assertEqual(st["state"], "done", st)
        later = [c[2] for c in self.w.calls[n:]]
        self.assertIn("jobs.state", later)
        self.assertIn("sync.have", later, "the result came home on D's own pull")
        self.assertTrue(self.D.read("books/italian/storia/storia.pdf").startswith(b"%PDF-1.5 built on C"))
        self.assertEqual(self.D.read("books/italian/storia/reader/index.html"), b"<p>the reader</p>")
        with self.w.on(self.C):
            self.assertEqual(J.jobs(), [], "dropped on C once its result was home")

    def test_the_computer_never_offers_a_job_to_a_device_that_only_calls(self):
        with self.w.on(self.C):
            J.set_switches(send=True)
        with self.w.on(self.D):
            J.set_switches(accept=True)
        J.CAPS_FORCE[self.D.id] = dict(CAN)
        J.CAPS_FORCE[self.C.id] = dict(CANNOT)
        book(self.C)
        with self.w.on(self.C):
            self.assertEqual(J.who_can("book-build", {"what": "pdf"}), [])
            jid = J.ask("book-build", {"what": "pdf"}, "Build", unit=BOOK)["id"]
            J.step()
            J.step()
            self.assertEqual(J.view(jid)["state"], "waiting")


if __name__ == "__main__":
    unittest.main(verbosity=2)
