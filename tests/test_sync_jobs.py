# SPDX-License-Identifier: GPL-3.0-or-later
"""Jobs lent between paired computers (lib/syncjobs.py, lane D; docs/sync.md "Jobs").

    flock ~/.cache/parseh-suite.lock python3 -m unittest tests/test_sync_jobs.py

Two or three installs in one process (tests/syncfake.py).  The book build
and the narration's alignment are FAKED by runners put in syncjobs.RUNNERS
(they write what the real pipelines write: a PDF and a reader; a changed
chapter); the estimate by the sound runs the real lib/wavealign.py when
NumPy is there.  The capabilities are set through syncjobs.CAPS_FORCE.
"""
import os
import sys
import threading
import time
import unittest
from unittest import mock

from syncfake import World      # noqa: E402
import syncexchange as X        # noqa: E402
import syncjobs as J            # noqa: E402
import synclog                  # noqa: E402

BOOK = "book:italian/storia"
CAN = {"latex": True, "reader": True, "estimate": True, "ffmpeg": True}
CANNOT = {"latex": False, "reader": False, "estimate": False, "ffmpeg": False}


def book(inst, text="Una storia.\n"):
    base = "books/italian/storia/"
    inst.w(base + "book.json", '{"title": "Storia"}')
    inst.w(base + "ch1.tex", text)
    return BOOK


def fake_build(rec, say):
    import syncunits
    d = syncunits.locate(rec["unit"]).where
    os.makedirs(os.path.join(d, "reader"), exist_ok=True)
    with open(os.path.join(d, "storia.pdf"), "wb") as fh:
        fh.write(b"%PDF-1.5 built on " + J.syncid.name().encode() + b"\n" + os.urandom(3000))
    with open(os.path.join(d, "reader", "index.html"), "w") as fh:
        fh.write("<p>the reader</p>")
    say("built")
    return {"result": {"what": "pdf"}, "outputs": J._built_files(d, "pdf")}


def fake_align(rec, say):
    import syncunits
    d = syncunits.locate(rec["unit"]).where
    with open(os.path.join(d, "ch1.tex"), "a") as fh:
        fh.write("% @par 1.25\n")
    return {"result": {}}


class Jobs(unittest.TestCase):
    names = ("A", "B")

    def setUp(self):
        self.release = threading.Event()     # set in tearDown: lets a held runner end
        self.w = World(*self.names).__enter__()
        for n in self.names:
            setattr(self, n, getattr(self.w, n))
            with self.w.on(getattr(self.w, n)):
                J.syncid.set_name(n)
        J.forget()
        J.register()
        J.INLINE = True
        self.was = (dict(J.RUNNERS), J.DEADLINE, dict(J.CAPS_FORCE))
        J.RUNNERS.update({"book-build": fake_build, "narration-align": fake_align})
        J.CAPS_FORCE.clear()
        J.CAPS_FORCE[self.A.id] = dict(CAN)
        J.CAPS_FORCE[self.B.id] = dict(CANNOT)

    def tearDown(self):
        # A job left working (a runner held for a frozen-holder test) must END HERE, inside this test's stores:
        # finished later it records its unit in whatever config/sync the next test has put in place
        # (it once left a stray config/sync beside tests/test_later.py's prefs).
        self.release.set()
        for t in threading.enumerate():
            if t.name.startswith("job-"):
                t.join(timeout=10)
        J.RUNNERS.clear()
        J.RUNNERS.update(self.was[0])
        J.DEADLINE = self.was[1]
        J.CAPS_FORCE.clear()
        J.CAPS_FORCE.update(self.was[2])
        J.INLINE = False
        J.forget()
        self.w.__exit__(None, None, None)

    def on(self, inst):
        return self.w.on(inst)

    def switch(self, inst, **kw):
        with self.on(inst):
            return J.set_switches(**kw)

    def ask_build(self):
        with self.on(self.B):
            self.assertEqual(J.can_here("book-build", {"what": "pdf"})[0], False)
            return J.ask("book-build", {"what": "pdf"}, "Build “Storia”", unit=BOOK)["id"]

    def step(self, inst, n=1):
        for _ in range(n):
            with self.on(inst):
                J.step()

    def state(self, inst, jid):
        with self.on(inst):
            return J.view(jid)


class Basics(Jobs):
    def test_switches_are_off_on_a_fresh_install_and_this_devices_own(self):
        with self.on(self.A):
            self.assertEqual(J.switches(), {"send": False, "accept": False})
            self.assertEqual(J.set_switches(send=True), {"send": True, "accept": False})
            self.assertTrue(os.path.isfile(os.path.join(synclog.home(), "jobs-switches.json")))
            synclog.scan()
            self.assertFalse([r for r in synclog.rows() if "job" in r["unit"]], "never a synced unit")
        with self.on(self.B):
            self.assertEqual(J.switches(), {"send": False, "accept": False})

    def test_capabilities_here_and_of_a_partner(self):
        self.switch(self.A, accept=True)
        with self.on(self.A):
            caps = J.capabilities()
            for k in ("whisper", "latex", "aligners", "analyzers", "gpu", "accepts"):
                self.assertIn(k, caps)
            self.assertTrue(caps["accepts"] and caps["latex"])
        with self.on(self.B):
            them = J.capabilities(self.A.id)
            self.assertTrue(them["known"] and them["accepts"] and them["latex"])
            self.assertFalse(J.capabilities()["latex"])
            who = J.who_can("book-build", {"what": "pdf"})
            self.assertEqual([(p["id"], p["can"]) for p in who], [(self.A.id, True)])


class Lending(Jobs):
    def setUp(self):
        super().setUp()
        self.switch(self.B, send=True)
        self.switch(self.A, accept=True)
        book(self.B)

    def test_a_unit_changed_after_the_ask_does_not_keep_the_job_waiting(self):
        # measured by the version at the ask, a book changed since then never matched the one the partner brought in,
        # and the job waited for good; what it waits for is said
        jid = self.ask_build()
        with self.on(self.B):
            book(self.B, "Una storia cambiata.\n")
        with mock.patch.object(J, "_fetch_quietly", lambda *a: None):       # not there yet
            self.step(self.B)
        self.assertRegex(self.state(self.B, jid)["say"], "since .*: it is bringing in the newest version first$")
        self.step(self.B, 3)
        self.assertEqual(self.state(self.B, jid)["state"], "done", self.state(self.B, jid))

    def test_a_job_only_A_can_do_is_taken_by_A_and_its_result_arrives_on_B(self):
        jid = self.ask_build()
        self.assertEqual(self.state(self.B, jid)["say"], "waiting for a computer")
        self.step(self.B)
        # A did not hold the book: it brought B's version in first (the offer's answer is "retry")
        with self.on(self.A):
            self.assertIsNotNone(synclog.get(BOOK), "A holds the book now")
        self.step(self.B, 3)
        st = self.state(self.B, jid)
        self.assertEqual(st["state"], "done", st)
        self.assertTrue(self.B.read("books/italian/storia/storia.pdf").startswith(b"%PDF-1.5 built on A"))
        self.assertEqual(self.B.read("books/italian/storia/reader/index.html"), b"<p>the reader</p>")
        with self.on(self.B):
            j = [x for x in J.jobs() if x["id"] == jid][0]
            self.assertEqual((j["taken_by"], j["taken_by_name"], j["asked_by"]), (self.A.id, "A", self.B.id))
            self.assertEqual(J.waiting_here(), [])
        with self.on(self.A):
            self.assertEqual(J.jobs(), [], "the finished job was dropped on A once its result was here")

    def test_a_change_to_the_unit_comes_back_through_sync(self):
        with self.on(self.B):
            jid = J.ask("narration-align", {}, "Align", unit=BOOK)["id"]
        self.step(self.B, 4)
        self.assertEqual(self.state(self.B, jid)["state"], "done")
        self.assertTrue(self.B.read("books/italian/storia/ch1.tex").endswith(b"% @par 1.25\n"))
        with self.on(self.A), open(self.A.p("books/italian/storia/ch1.tex"), "rb") as fh:
            self.assertEqual(fh.read(), self.B.read("books/italian/storia/ch1.tex"))

    def test_accept_off_never_takes(self):
        self.switch(self.A, accept=False)
        jid = self.ask_build()
        self.step(self.B, 4)
        st = self.state(self.B, jid)
        self.assertEqual(st["state"], "waiting")
        with self.on(self.A):
            self.assertEqual(J.jobs(), [])
            self.assertFalse(J.capabilities()["accepts"])

    def test_a_job_waits_while_nobody_is_reachable_and_never_fails_for_it(self):
        jid = self.ask_build()
        self.w.reachable[self.A.id] = False
        J.DEADLINE = 0.0
        self.step(self.B, 5)
        st = self.state(self.B, jid)
        self.assertEqual((st["state"], st["say"]), ("waiting", "waiting for a computer"))
        self.w.reachable[self.A.id] = True
        self.step(self.B, 4)
        self.assertEqual(self.state(self.B, jid)["state"], "done")

    def test_a_partner_silent_after_taking_gives_the_job_back_after_the_deadline(self):
        J.INLINE = False
        J.RUNNERS["book-build"] = lambda rec, say: self.release.wait(30)
        with self.on(self.A):
            X.sync_from(self.B.id)                    # A holds the book already: no retry
        jid = self.ask_build()
        self.step(self.B)
        self.assertEqual(self.state(self.B, jid)["state"], "taken")
        self.assertEqual(self.state(self.B, jid)["say"].split(":")[0], "on A")
        self.step(self.B)                             # A answers: still running
        self.assertEqual(self.state(self.B, jid)["state"], "taken")
        self.w.reachable[self.A.id] = False
        J.DEADLINE = 0.2
        self.step(self.B)
        self.assertEqual(self.state(self.B, jid)["state"], "taken", "not before the deadline")
        time.sleep(0.3)
        self.step(self.B)
        st = self.state(self.B, jid)
        self.assertEqual(st["state"], "waiting")
        self.assertIn("A went silent", st["say"])
        with self.on(self.A):
            self.assertEqual(len(J.jobs()), 1, "A still thinks it has it")
        self.w.reachable[self.A.id] = True
        del self.w.calls[:]
        self.step(self.B)                             # the drop reaches A first, then it is offered again
        ops = [c[2] for c in self.w.calls if c[2] in ("jobs.drop", "jobs.offer")]
        self.assertEqual(ops, ["jobs.drop", "jobs.offer"], "A was told it no longer had it")
        self.assertEqual(self.state(self.B, jid)["state"], "taken")

    def test_cancel_takes_the_job_back(self):
        J.INLINE = False
        J.RUNNERS["book-build"] = lambda rec, say: self.release.wait(30)
        with self.on(self.A):
            X.sync_from(self.B.id)
        jid = self.ask_build()
        self.step(self.B)
        with self.on(self.B):
            self.assertEqual([j["id"] for j in J.waiting_here()], [jid])
            self.assertEqual(J.cancel(jid), {"ok": True})
            self.assertEqual(J.waiting_here(), [])
        self.step(self.B)
        with self.on(self.A):
            self.assertEqual(J.jobs(), [])

    def test_a_failure_comes_back_in_words(self):
        def broken(rec, say):
            raise J.JobFailed("the build failed on A: ! Undefined control sequence")
        J.RUNNERS["book-build"] = broken
        jid = self.ask_build()
        self.step(self.B, 4)
        st = self.state(self.B, jid)
        self.assertEqual(st["state"], "failed")
        self.assertIn("Undefined control sequence", st["reason"])

    def test_estimate_by_the_sound_on_a_partner(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("no NumPy")
        values = [0.0] * 50 + [1.0] * 50 + [0.0] * 50 + [1.0] * 50 + [0.0] * 50
        args = {"kind": "point", "start": 10.0, "end": 12.5, "texts": ["uno due", "tre quattro"],
                "values": values, "times": None}
        with self.on(self.B):
            self.assertFalse(J.can_here("estimate", args)[0])
            jid = J.ask("estimate", args, "Estimate")["id"]
        self.step(self.B, 3)
        st = self.state(self.B, jid)
        self.assertEqual(st["state"], "done", st)
        self.assertEqual(len(st["result"]["pieces"]), 2)


class CancelledStaysCancelled(Jobs):
    """THE PERSON CANCELS WHILE A COMPUTER'S ANSWER IS ON ITS WAY (a0.8.8): the answer, late, was written over the
    cancel, and the job was done and recorded.  Nothing the loop learns afterwards changes an ended job, and the
    computer that may have taken it is told, whichever of the offer and the drop it reads first."""
    def setUp(self):
        super().setUp()
        self.switch(self.A, accept=True)
        self.switch(self.B, send=True)
        with self.on(self.B):
            book(self.B)
            synclog.scan()
        with self.on(self.A):
            X.sync_from(self.B.id)
        self.done = []
        J.INLINE = False

        def held(rec, say):
            self.release.wait(30)
            self.done.append(rec["id"])
            return fake_build(rec, say)
        J.RUNNERS["book-build"] = held

    def while_answering(self, op, jid, when=lambda ans: True):
        """The job cancelled on B between A's answer to `op` and B's reading of it (once)."""
        real, once = J._call, []

        def call(pid, o, payload, timeout=None, body=None):
            got = real(pid, o, payload, timeout=timeout, body=body)
            if o == op and not once and when(got[0]):
                once.append(1)
                self.assertEqual(J.cancel(jid), {"ok": True})
            return got
        p = mock.patch.object(J, "_call", call)
        p.start()
        self.addCleanup(p.stop)
        return once

    def ends_cancelled(self, jid):
        for _ in range(3):
            self.assertEqual(self.state(self.B, jid)["state"], "cancelled")
            self.step(self.B)
        self.assertEqual((self.state(self.B, jid)["state"], self.state(self.B, jid)["say"]), ("cancelled", "cancelled"))
        with self.on(self.A):
            self.assertEqual(J.jobs(), [], "the computer was not told")
        self.assertFalse(os.path.exists(self.B.p("books/italian/storia/storia.pdf")), "its result was written here")

    def test_while_the_offer_is_answered(self):
        jid = self.ask_build()
        once = self.while_answering("jobs.offer", jid, lambda a: a.get("taken"))
        self.step(self.B, 2)
        self.assertTrue(once, "the job was never taken: nothing was tested")
        self.ends_cancelled(jid)

    def test_while_an_unanswered_offer_is_asked_about(self):
        jid = self.ask_build()

        def lost(caller, target, op, payload):          # taken there, and the answer never came
            if op == "jobs.offer":
                self.w.fail = None
                with self.on(target):
                    J.op_offer(caller.id, payload, None)
                raise J._transport_errors()[0]("silent")
        self.w.fail = lost
        self.step(self.B)
        once = self.while_answering("jobs.state", jid)
        self.step(self.B)
        self.assertTrue(once, "never asked about")
        self.ends_cancelled(jid)

    def test_the_drop_is_read_before_the_offer(self):
        jid, late = self.ask_build(), []

        def silent(caller, target, op, payload):
            if op == "jobs.offer":
                late.append(payload)
                raise J._transport_errors()[0]("silent")
        self.w.fail = silent
        self.step(self.B)
        self.assertTrue(late, "never offered")
        with self.on(self.B):
            J.cancel(jid)
        self.step(self.B)                               # the drop arrives; the offer, held up, after it
        self.w.fail = None
        with self.on(self.B):
            self.assertFalse(self.w.call(self.A.id, "jobs.offer", late[0])[0]["taken"], "a cancelled job was taken")
        self.ends_cancelled(jid)

    def test_while_it_runs(self):
        jid = self.ask_build()
        self.step(self.B)
        self.assertEqual(self.state(self.B, jid)["state"], "taken")
        once = self.while_answering("jobs.state", jid)
        self.step(self.B)
        self.assertTrue(once)
        self.ends_cancelled(jid)

    def test_as_it_ends(self):
        jid = self.ask_build()
        self.step(self.B)
        with self.on(self.A):               # the runner works in the folders of the install put in place: A's
            self.release.set()
            for t in threading.enumerate():
                if t.name == "job-" + jid:
                    t.join(10)
        self.assertTrue(os.path.exists(self.A.p("books/italian/storia/storia.pdf")), "A never built it")
        once = self.while_answering("jobs.state", jid, lambda a: a.get("state") == "done")
        self.step(self.B)
        self.assertTrue(once, "B never heard that it was done")
        self.ends_cancelled(jid)

    def test_silence_after_a_cancel_does_not_put_it_back(self):
        jid = self.ask_build()
        self.step(self.B)
        J.DEADLINE = 0
        real = J._call

        def call(pid, op, payload, timeout=None, body=None):
            if op == "jobs.state":
                J.cancel(jid)
                raise J._transport_errors()[0]("silent")
            return real(pid, op, payload, timeout=timeout, body=body)
        with mock.patch.object(J, "_call", call):
            self.step(self.B)
        self.ends_cancelled(jid)


class SentencesBack(unittest.TestCase):
    def test_an_entrys_glosses_are_pulled_as_its_job_ends(self):
        # driven 2026-12-26: the computer glossed a dictionary entry's sentence, the job said done, and the glosses
        # never reached the device that asked: a job of no unit pulled nothing
        import tempfile
        from unittest import mock
        rec = {"id": "j1", "kind": "gloss", "unit": None, "drops": [], "state": "taken",
               "args": {"surface": "sentences", "source": "dictionary:fa.wiktionary:4"}}
        pulled = []
        with tempfile.TemporaryDirectory() as t, mock.patch.object(J, "_files_dir", lambda i: t), \
                mock.patch.object(J, "_set", lambda r, **k: r.update(k)), \
                mock.patch.object(X, "sync_from", lambda pid, **k: pulled.append(pid)):
            J._collect(rec, "computer", {"outputs": [], "result": {}})
        self.assertEqual((pulled, rec["state"]), (["computer"], "done"))


class OneTakes(Jobs):
    names = ("A", "B", "C")

    def test_exactly_one_partner_takes_a_job(self):
        J.CAPS_FORCE[self.C.id] = dict(CAN)
        self.switch(self.B, send=True)
        self.switch(self.A, accept=True)
        self.switch(self.C, accept=True)
        book(self.B)
        for inst in (self.A, self.C):
            with self.on(inst):
                X.sync_from(self.B.id)
        jid = self.ask_build()
        self.step(self.B, 4)
        self.assertEqual(self.state(self.B, jid)["state"], "done")
        took = [c for c in self.w.calls if c[2] == "jobs.offer"]
        self.assertEqual(len(took), 1, took)

    def test_the_computer_chosen_is_waited_for_and_since_when_is_said_everywhere(self):
        """a0.8.8: chosen and silent, the job goes to nobody else and never ends by itself; the page, the list of tasks
        and both after a restart say since when, with Cancel and Choose again."""
        J.CAPS_FORCE[self.C.id] = dict(CAN)
        self.switch(self.B, send=True)
        self.switch(self.A, accept=True)
        self.switch(self.C, accept=True)
        self.w.reachable[self.A.id] = False
        J.DEADLINE = 0.0
        with self.on(self.B):
            jid = J.ask("book-build", {"what": "pdf"}, "Build “Storia”", unit=BOOK, prefer=self.A.id)["id"]
            J._doc()["asked"][jid]["since"] = time.mktime(time.strptime(time.strftime("%Y-%m-%d") + " 00:00", "%Y-%m-%d %H:%M"))
        self.step(self.B, 5)
        with self.on(self.C):
            self.assertEqual(J.jobs(), [], "never the other one")
        said = "waiting for A since 00:00: it does not answer"
        self.assertEqual(self.state(self.B, jid)["say"], said)

        def tasks():
            with self.on(self.B):
                return [e for e in J.activity_entries(lambda i, k, label, at, **kw: dict(kw, id=i, label=label), 3600)
                        if e["id"] == "job-" + jid]
        for after in ("", "after a restart"):
            if after:
                with self.on(self.B):
                    J._save()
                J.forget()
                J.register()
            got = tasks()
            self.assertEqual([(e["label"], e["stage"], e["finished"]) for e in got], [("Build “Storia” — " + said, None, None)], after)
            self.assertEqual([a["label"] for a in got[0]["act"]], ["Cancel", "Choose again"], after)
            self.assertEqual(got[0]["act"][1]["then"], "/books/")
        self.w.reachable[self.A.id] = True
        self.step(self.B, 4)
        self.assertEqual((self.state(self.B, jid)["state"], self.state(self.B, jid)["taken_by"]), ("done", self.A.id))


def fake_words(rec, say):
    """The partner's aligner stood in: each segment's words, spread evenly."""
    import json as _json
    files = J._pull_inputs(rec, say)
    assert rec["args"]["audio"] in files, files
    with open(files["segments.json"], encoding="utf-8") as fh:
        segs = _json.load(fh)
    for s in segs:
        ws = s["text"].split()
        step = (s["end"] - s["start"]) / max(1, len(ws))
        s["words"] = [{"text": t, "start": round(s["start"] + i * step, 3),
                       "end": round(s["start"] + (i + 1) * step, 3), "score": 0.9} for i, t in enumerate(ws)]
    out = os.path.join(J._files_dir(rec["id"]), "segments.json")
    with open(out, "w", encoding="utf-8") as fh:
        _json.dump(segs, fh)
    return {"result": {"made": sum(len(s["words"]) for s in segs)}, "outputs": {"segments.json": out}}


class LaneG(Jobs):
    """a0.7.0 lane G: the word aligner lent, a send-only device, a runner's True."""

    def setUp(self):
        super().setUp()
        self.switch(self.B, send=True)
        self.switch(self.A, accept=True)
        J.RUNNERS["word-align"] = fake_words
        J.CAPS_FORCE[self.A.id]["aligners"] = ["it"]

    def test_exact_word_times_are_made_on_the_partner_that_has_the_aligner(self):
        import json as _json
        audio = self.B.w("tmp/audio.pcm", b"\0\1" * 16000)
        segs = self.B.w("tmp/segs.json", _json.dumps([{"start": 0.0, "end": 1.5, "text": " uno due tre"}]))
        deliver = self.B.p("tmp/out")
        with self.on(self.B):
            self.assertEqual(J.can_here("word-align", {"lang": "it"})[0], False)
            who = J.who_can("word-align", {"lang": "it"})
            self.assertEqual([(p["id"], p["can"]) for p in who], [(self.A.id, True)])
            self.assertEqual([p["can"] for p in J.who_can("word-align", {"lang": "fa"})], [False])
            jid = J.ask("word-align", {"lang": "it", "audio": "audio.pcm"}, "Exact word times",
                        prefer=self.A.id, inputs={"audio.pcm": audio, "segments.json": segs}, deliver=deliver)["id"]
        self.step(self.B, 4)
        st = self.state(self.B, jid)
        self.assertEqual(st["state"], "done", st)
        with open(os.path.join(deliver, "segments.json"), encoding="utf-8") as fh:
            got = _json.load(fh)
        self.assertEqual([w["text"] for w in got[0]["words"]], ["uno", "due", "tre"])
        with self.on(self.B):
            # (d) one Activity entry for a lent transcription or alignment: the add page's own
            entries = J.activity_entries(lambda *a, **k: a[0], 3600)
            self.assertNotIn("job-" + jid, entries)

    def test_a_send_only_device_refuses_jobs_and_says_so_in_its_capabilities(self):
        with self.on(self.A):
            J.syncid.set_device(send_only=True)
            J.forget()
            self.assertTrue(J.capabilities()["send_only"])
            ans, _ = J.op_offer(self.B.id, {"job": {"id": "abc123", "kind": "book-build", "args": {}}}, None)
            self.assertEqual(ans["taken"], False)
            self.assertIn("only sends", ans["why"])
            J.syncid.set_device(send_only=False)
            J.forget()
            self.assertFalse(J.capabilities()["send_only"])

    def test_a_runner_that_answers_True_ends_the_job_done(self):
        book(self.B)
        J.RUNNERS["book-build"] = lambda rec, say: True
        jid = self.ask_build()
        self.step(self.B, 4)
        self.assertEqual(self.state(self.B, jid)["state"], "done")


if __name__ == "__main__":
    unittest.main(verbosity=2)
