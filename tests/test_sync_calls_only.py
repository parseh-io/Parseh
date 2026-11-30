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
  * the choice, answered on C and on D, both answers; what C must tell D waits
    in its outbox and D collects it (rules.outbox);
  * deletions asked both ways; progress (the newest latest answer) and additions;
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
from syncfake import World      # noqa: E402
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

    # ---------------------------------------------------------------- the choice
    def _choice(self, answer_on, choice, winner):
        uid, rel = self.doc_apart()
        self.dsync()
        qc, qd = self.on(self.C, R.questions), self.on(self.D, R.questions)
        self.assertEqual(len(qc), 1, qc)
        self.assertEqual(len(qd), 1, qd)
        self.assertEqual(qc[0]["id"], qd[0]["id"])
        self.assertIn("as D wrote it", qc[0]["discard_preview"]["theirs"])
        self.assertIn(b"as C wrote it", self.C.read(rel))     # nothing moved while it waits
        self.assertIn(b"as D wrote it", self.D.read(rel))
        asker = self.C if answer_on == "C" else self.D
        out = self.on(asker, R.answer, qc[0]["id"], choice)
        self.assertTrue(out["ok"], out)
        if asker is self.C and winner == "D":
            self.assertIn("only calls", out["waiting"][uid])
        self.dsync()
        self.dsync()
        want = b"as C wrote it" if winner == "C" else b"as D wrote it"
        other = b"as D wrote it" if winner == "C" else b"as C wrote it"
        for inst in (self.C, self.D):
            self.assertIn(want, inst.read(rel), inst.name)
            self.assertNotIn(other, inst.read(rel), inst.name)
            with self.w.on(inst):
                self.assertEqual(R.questions(), [], inst.name)
                self.assertEqual(X.pending(), [], inst.name)
                self.assertEqual(len(R.diffs()), 1, inst.name)
        self.assertEqual(self.units(self.C), self.units(self.D))

    def test_choice_answered_on_the_computer_its_own(self):
        self._choice("C", "mine", "C")

    def test_choice_answered_on_the_computer_the_devices(self):
        self._choice("C", "theirs", "D")

    def test_choice_answered_on_the_device_its_own(self):
        self._choice("D", "mine", "D")

    def test_choice_answered_on_the_device_the_computers(self):
        self._choice("D", "theirs", "C")

    # ---------------------------------------------------------------- deletions
    def test_deletions_asked_both_ways(self):
        u1, rel1 = self.doc_on(self.C)
        self.dsync()
        # deleted on C: asked on D, answered "delete" there
        with self.w.on(self.C):
            store.delete(u1[4:].split("/")[-1])
        self.dsync()
        qd = [q for q in self.on(self.D, R.questions) if q["kind"] == "deletion"]
        self.assertEqual(len(qd), 1, qd)
        self.assertEqual([q["id"] for q in self.on(self.C, R.questions)], [qd[0]["id"]])
        self.assertTrue(os.path.isfile(self.D.p(rel1)), "nothing deleted before the answer")
        self.assertTrue(self.on(self.D, R.answer, qd[0]["id"], "delete")["ok"])
        self.dsync()
        self.assertFalse(os.path.exists(self.D.p(rel1)) or os.path.exists(self.C.p(rel1)))
        for inst in (self.C, self.D):
            self.assertEqual(self.on(inst, R.questions), [], inst.name)
        # deleted on D: asked on C (and on D, collected from C's outbox), answered "restore" on C
        u2, rel2 = self.doc_on(self.C)
        self.dsync()
        with self.w.on(self.D):
            store.delete(u2[4:].split("/")[-1])
        self.dsync()
        qc = [q for q in self.on(self.C, R.questions) if q["kind"] == "deletion"]
        self.assertEqual(len(qc), 1, qc)
        self.assertEqual([q["id"] for q in self.on(self.D, R.questions)], [qc[0]["id"]],
                         "D heard of the question in its own call")
        self.assertTrue(os.path.isfile(self.C.p(rel2)))
        self.assertTrue(self.on(self.C, R.answer, qc[0]["id"], "restore")["ok"])
        self.dsync()
        self.dsync()
        self.assertEqual(self.C.read(rel2), self.D.read(rel2))
        for inst in (self.C, self.D):
            self.assertEqual(self.on(inst, R.questions), [], inst.name)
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
            self.assertEqual(self.on(inst, R.questions), [], inst.name)
        # and the other way round: the newer answer made on D wins on C
        self.D.w(base + i1["id"] + ".json", sched("2026-11-25T08:00:00+00:00", "hard"))
        self.C.w(base + i1["id"] + ".json", sched("2026-11-24T12:00:00+00:00", "good"))
        self.dsync()
        self.dsync()
        for inst in (self.C, self.D):
            self.assertIn(b"hard", inst.read(base + i1["id"] + ".json"), inst.name)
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
        self.assertEqual(len(puts), 25 + len(small), puts)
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
