#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""WORK LENT TO ANOTHER COMPUTER, AND THAT COMPUTER KILLED OR SILENT IN THE MIDDLE (a0.8.8, lib/syncjobs.py _taken_up),
between two REAL installs paired over real TLS (tests/sync_harness.py; the glosses are tests/glossjob_harness.py's
stand-ins, the count is sync_harness's).

Killed, A forgets the job it had (syncjobs._doc) and at its next start goes on with the work by itself (lib/tasks.py).
B, told "unknown", offers the job again.  Nobody cancelled anything, so B is told the truth: A does not answer, then the
work goes on there, then it is done.  Never "failed", and one task does all of it.

The work is HELD at a sentence (glossjob_harness.held_at), so what A's task is doing when the job is offered again is
forced, never met by luck: going on (each kind of work), stopping (A was only silent, and the job was given back), over.
What cannot be forced from outside, A's book having moved past B's version, is in tests/test_lent_cancel.py.
"""
import json
import os
import shutil
import signal
import tempfile
import time
import unittest
from pathlib import Path

from test_sync_pairing import Install                               # noqa: E402
from test_sync_end_to_end import ask                                # noqa: E402
from test_sync_jobs_end_to_end import until, switches, doing        # noqa: E402
from test_gloss_jobs_end_to_end import blank_book, READER           # noqa: E402
import glossland                                                    # noqa: E402

PARSEH_TIER = "full"
LAST = 60               # the stretch's last chunk: more than one landing long (glossjob.BATCH, six sentences)
LIVE = ("running", "waiting")
OVER = ("done", "failed", "cancelled")
VIDEO = Path(__file__).resolve().parent / "fixtures" / "videos" / "persian" / "fA6bK2mQ8sT"
TEXT = " ".join("این جمله\u200cی شماره\u200cی %s است." % n for n in
                ("یک", "دو", "سه", "چهار", "پنج", "شش", "هفت", "هشت", "نه", "ده"))


class Again(unittest.TestCase):
    kind = "gloss"          # the task's, on A

    def installs(self, deadline=60, count=False):
        self.base = tempfile.mkdtemp(prefix="lent-restart-e2e-")
        self.addCleanup(shutil.rmtree, self.base, True)
        self.held = os.path.join(self.base, "hold")
        killed = os.path.join(self.base, "tmp-a")       # killed, A never removes what it made there: this test does
        os.mkdir(killed)
        fake = {"deadline": deadline, "caps_ttl": 1, "timeout": 4, "caps": {"reader": True}}
        self.can = {"SYNC_JOBS_FAKE": json.dumps(dict(fake, gloss=0.02, hold=self.held, count_task=count)),
                    "TMPDIR": killed}
        self.A = Install(self.base, "A", env=self.can)
        self.addCleanup(lambda: self.A.stop())
        self.B = Install(self.base, "B", env={"SYNC_JOBS_FAKE": json.dumps(dict(fake, gloss_none=True))})
        self.addCleanup(self.B.stop)
        self.A.wait()
        self.B.wait()
        st, offer = self.A.dev("pair-start")
        self.assertEqual(st, 200, offer)
        st, out = self.B.dev("pair-enter", {"code": offer["said"], "address": "127.0.0.1:%d" % self.A.port,
                                            "fingerprint": offer["fingerprint"]})
        self.assertEqual(st, 200, out)
        self.A_id = out["partner"]["id"]
        switches(self.B, send=True)
        switches(self.A, send=False, accept=True)
        self.seen = []

    # ---- the work, held
    def hold(self, n):
        """A's work waits after its nth sentence, counted from A's start; None lets it go."""
        if n is None:
            return os.remove(self.held)
        with open(self.held + ".new", "w") as fh:
            fh.write(str(n))
        os.replace(self.held + ".new", self.held)

    def tasks_on_a(self):
        """A's tasks of this kind, as they are on its disk."""
        got = []
        for p in Path(self.A.tree).rglob("tasks/*.json"):
            try:
                t = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if t.get("kind") == self.kind:
                got.append(t)
        return got

    def the_task(self):
        t = self.tasks_on_a()
        self.assertLessEqual(len(t), 1, "more than one task:\n" + self.told())
        return t[0] if t else {}

    # ---- the asker
    def lend(self, path, body):
        st, out = ask(self.B, "POST", path, dict(body, send_to=self.A_id))
        self.assertEqual(st, 202, out)
        self.jid = out["job"]["id"]

    def look(self):
        """B's job, and beside it A's tasks: every change is kept, and none may say that it failed."""
        st, j = ask(self.B, "GET", "/__jobs/state?id=" + self.jid)
        self.assertEqual(st, 200, j)
        one = (j["state"], j.get("say") or "", ", ".join(t["state"] for t in self.tasks_on_a()))
        if not self.seen or self.seen[-1] != one:
            self.seen.append(one)
        self.assertNotIn(j["state"], ("failed", "cancelled"), "%s\n%s" % (j, self.told()))
        return j

    def told(self):
        return "B was told:\n" + "\n".join("  %s | %s | A's tasks: %s" % x for x in self.seen)

    def see(self, what, test, wait=90):
        return until(what, lambda: (lambda j: test(j) and j)(self.look()), wait)

    # ---- the kill
    def held_after(self, n):
        self.see("%d done, and held" % n, lambda j: self.the_task().get("done") == n)
        self.assertIn(self.the_task()["state"], LIVE)
        return self.the_task()

    def kill(self):
        self.A.proc.kill()
        self.A.proc.wait(10)
        self.A.log.close()

    def start_again(self):
        self.A = Install(self.base, "A", env=self.can, port=self.A.port)
        self.A.wait()

    def taken_again(self, since):
        self.see("taken again", lambda j: (doing(self.A).get(self.jid) or {}).get("at", 0) > since)

    def goes_on(self, tid, words="Glossing — "):
        """The job was offered again while its task lives: B is told that it goes on, and it ends."""
        t = self.the_task()
        self.assertEqual((t["id"], t["state"] in LIVE), (tid, True), self.told())
        self.hold(1)
        self.see("B is told that it goes on", lambda j: j["state"] == "taken" and words in (j.get("say") or ""))
        self.hold(None)
        return self.ended(tid)

    def ended(self, tid):
        j = self.see("the job ended", lambda j: j["state"] in OVER, wait=120)
        self.assertEqual((self.the_task()["id"], self.the_task()["state"]), (tid, "done"), self.told())
        return j

    def killed_and_goes_on(self, n, **words):
        t = self.held_after(n)
        self.kill()
        self.hold(0)
        since = time.time()
        self.start_again()
        self.taken_again(since)
        return t, self.goes_on(t["id"], **words)

    # ---- the works
    def a_book(self, **how):
        self.book = blank_book(self.B.tree)
        self.blank = self.blanks()
        self.assertGreater(self.blank, LAST // 2)
        self.lend(READER + "__glossjob/start", dict(how, first=0, last=LAST))

    def blanks(self):
        """The chunks still to gloss in the stretch, as Parseh takes it: whole sentences, so past LAST."""
        units = glossland.region("book", str(self.book), 0, LAST, "fill")
        return sum(1 for u in units for c in u["chunks"] if c["todo"])

    def landed_once(self, j, blank):
        """Every chunk was written once, none a second time."""
        L = j["result"]["landed"]
        self.assertEqual((L["filled"], L["completed"], L["replaced"]), (blank, 0, 0), "%s\n%s" % (L, self.told()))

    def a_book_done(self, j):
        until("the glosses on B", lambda: self.blanks() == 0, wait=60)
        self.landed_once(j, self.blank)

    def test_a_fill_before_its_first_landing(self):
        self.installs()
        self.hold(2)
        self.a_book()
        t, j = self.killed_and_goes_on(2)
        self.assertEqual(t["landed"]["filled"], 0)
        self.a_book_done(j)

    def test_a_fill_after_its_first_landing(self):
        self.installs()
        self.hold(8)
        self.a_book()
        t, j = self.killed_and_goes_on(8)
        self.assertGreater(t["landed"]["filled"], 0)
        self.a_book_done(j)

    def test_a_regloss(self):
        self.installs()
        self.hold(8)
        self.a_book(regloss=True)
        t, j = self.killed_and_goes_on(8)
        self.assertEqual(t["landed"]["filled"], 0)
        self.a_book_done(j)

    def test_a_video(self):
        self.installs()
        self.hold(1)
        d = Path(self.B.tree) / "root" / "youtube" / "videos" / "persian" / VIDEO.name
        shutil.copytree(VIDEO, d)
        p = d / "annotations.json"

        def chunks():
            return [c for s in json.loads(p.read_text(encoding="utf-8"))["segments"] for c in s.get("chunks") or ()]
        doc = json.loads(p.read_text(encoding="utf-8"))
        for s in doc["segments"]:
            for c in s.get("chunks") or ():
                c.update({k: "" for k in ("tr", "voc", "en", "kana") if k in c})
        p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        blank = len(chunks())
        self.assertGreater(blank, 1)
        self.lend("/youtube/api/glossjob/start", {"video": VIDEO.name, "whole": True})
        _t, j = self.killed_and_goes_on(1)
        until("the glosses on B", lambda: all(c.get("en") for c in chunks()), wait=60)
        self.landed_once(j, blank)

    def test_a_text_s_sentences(self):
        self.kind = "textgloss"
        self.installs()
        self.hold(2)
        st, out = ask(self.B, "POST", "/texts/api/new", {"text": TEXT, "code": "fa", "gloss": "en"})
        self.assertEqual(st, 200, out)
        text = {"folder": out["text"]["folder"], "id": out["text"]["id"]}
        self.lend("/texts/api/gloss", text)
        t, _j = self.killed_and_goes_on(2)
        self.assertEqual(self.the_task()["total"], t["total"] - 2, "the sentences kept before the kill, not again")

        def glossed():
            st, got = ask(self.B, "GET", "/texts/api/text?folder=%(folder)s&id=%(id)s" % text)
            self.assertEqual(st, 200, got)
            return got["count"] and got["glossed"] == got["count"]
        until("the glosses on B", glossed, wait=60)

    def test_a_count(self):
        self.kind = "glosscount"
        self.installs(count=True)
        self.hold(2)
        self.lend("/lookup/api/count", {"code": "fa", "gloss": "en"})
        _t, j = self.killed_and_goes_on(2, words=" of 10")
        self.assertEqual(j["result"]["words"], 12)

    def test_away_for_longer_than_a_job_is_waited_for(self):
        self.installs(deadline=3)
        self.hold(2)
        self.a_book()
        t = self.held_after(2)
        self.kill()
        self.hold(0)
        self.see("given back", lambda j: j["state"] == "waiting" and "it does not answer" in j["say"])
        since = time.time()
        self.start_again()
        self.taken_again(since)
        self.a_book_done(self.goes_on(t["id"]))
        states = [s for s, _say, _a in self.seen]
        self.assertLess(states.index("waiting"), len(states) - 1 - states[::-1].index("taken"), self.told())

    def test_silent_and_given_back_it_is_still_stopping(self):
        """A was never killed: told on its return that the job was given back it stops the task, and the job is offered
        again before the sentence in hand is over."""
        self.installs(deadline=3)
        self.hold(2)
        self.a_book()
        t = self.held_after(2)
        self.A.proc.send_signal(signal.SIGSTOP)
        self.see("given back", lambda j: j["state"] == "waiting" and "it does not answer" in j["say"])
        since = time.time()
        self.A.proc.send_signal(signal.SIGCONT)
        self.taken_again(since)
        until("the task is told to stop", lambda: self.the_task().get("asked") == "stop")
        self.assertIn(self.the_task()["state"], LIVE)
        self.hold(None)
        self.a_book_done(self.ended(t["id"]))

    def test_over_before_it_is_offered_again(self):
        """B hears of nothing until A, started again, has ended the work by itself."""
        self.installs()
        self.hold(2)
        self.a_book()
        t = self.held_after(2)
        self.B.proc.send_signal(signal.SIGSTOP)
        self.addCleanup(self.B.proc.send_signal, signal.SIGCONT)
        self.kill()
        self.hold(None)
        since = time.time()
        self.start_again()
        until("A ended it by itself", lambda: self.the_task().get("state") == "done")
        self.assertLess(doing(self.A)[self.jid]["at"], since, "not offered again yet")
        self.B.proc.send_signal(signal.SIGCONT)
        self.a_book_done(self.ended(t["id"]))


if __name__ == "__main__":
    unittest.main()
