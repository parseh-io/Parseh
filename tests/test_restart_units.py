# SPDX-License-Identifier: GPL-3.0-or-later
"""Nothing lost to a restart (a0.7.5, P4), the parts tested in one process: a "kill" is a BaseException raised in
the work's own thread (no `except Exception` and no handler of the work's runs: its record stays as it was on disk,
as after a SIGKILL), and a "start" empties every module's memory and runs lib/tasks.py's start_up() over the records.

  * the fetch queue of a device (lib/syncheavy.py): killed at three offsets, put back at each start and fetched on
    from each part -- every byte fetched once, the file whole; parts no queue owns swept at a start;
  * the word analyzers' install (lib/getanalysis.py): a kill leaves it stopped, said plainly, with Install again;
  * what a page is told of each (lib/tasksay.py), and the mobile-data rule (lib/metered.py) on a resume.

The whole server killed with SIGKILL and started again: tests/test_restart_resume.py.
"""
import faulthandler
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest

from syncfake import World      # noqa: E402
import metered                  # noqa: E402
import syncexchange as X        # noqa: E402
import syncheavy as H           # noqa: E402
import syncid                   # noqa: E402
import synclog                  # noqa: E402
import tasks                    # noqa: E402
import tasksay                  # noqa: E402

BOOK = "book:en/b1"
SND = bytes(range(256)) * 40                                      # 10240 bytes


class Kill(BaseException):
    """What a SIGKILL is to the work: nothing after it runs."""


def restart():
    """A start after a kill: the memory gone, the records read again and resumed."""
    H._Q[:] = []
    H._WAITING.clear()
    H._RUN.update(thread=None, task=None)
    tasks._TASKS.clear()
    tasks._STATE["loaded"] = False
    tasks.start_up()


class Base(unittest.TestCase):
    def setUp(self):
        # a hang prints every stack and ends the run, never holding the shared suite lock (the coordinator, a0.7.5)
        faulthandler.dump_traceback_later(240, exit=True)
        self.addCleanup(faulthandler.cancel_dump_traceback_later)
        self.tmp = tempfile.mkdtemp(prefix="parseh-restart-", dir=os.environ.get("TMPDIR") or None)
        self.addCleanup(shutil.rmtree, self.tmp, True)
        was = (tasks.STORE, dict(tasks._TASKS), dict(tasks._STATE), dict(tasks._RESUMERS))
        tasks.STORE = os.path.join(self.tmp, "tasks")
        tasks._TASKS.clear()
        tasks._STATE["loaded"] = True

        def back():
            tasks.STORE = was[0]
            tasks._TASKS.clear()
            tasks._TASKS.update(was[1])
            tasks._STATE.update(was[2])
            tasks._RESUMERS.clear()
            tasks._RESUMERS.update(was[3])
            metered._STATE["metered"] = None
            metered._FORCED.clear()
        self.addCleanup(back)

    def until(self, fn, limit=20, what="it"):
        end = time.time() + limit
        while time.time() < end:
            v = fn()
            if v:
                return v
            time.sleep(0.02)
        self.fail("%s did not happen" % what)


class FetchQueue(Base):
    def setUp(self):
        Base.setUp(self)
        self.w = World("C", "D").__enter__()
        self.addCleanup(self.w.__exit__, None, None, None)
        self.C, self.D = self.w.C, self.w.D
        for inst in (self.C, self.D):
            with self.w.on(inst):
                syncid.set_name("Desk computer" if inst is self.C else "Phone")
        self.w.device(self.D, calls_only=True, holds_little=True)
        was = (H.INLINE, H.FETCH_CUT, X.CHUNK, X._call)
        H.INLINE = False
        X.CHUNK = 1024
        self.sent = []
        real = X._call

        def counted(pid, op, payload, **kw):
            meta, data = real(pid, op, payload, **kw)
            if op == "sync.blob":
                self.sent.append((payload["offset"], len(data or b"")))
            return meta, data
        X._call = counted

        def back():
            H.INLINE, H.FETCH_CUT, X.CHUNK, X._call = was
            H._Q[:] = []
            H._RUN.update(thread=None, task=None)
        self.addCleanup(back)
        tasks.resumer("fetch-queue", H.resume)
        self.C.w("books/en/b1/book.json", json.dumps({"title": "T", "title_latin": "T", "language": "en",
                                                       "main": "main.tex"}))
        self.C.w("books/en/b1/main.tex", "\\chapter{One}\nHello.\n")
        self.C.w("books/en/b1/audio/ch1.mp3", SND)
        with self.w.on(self.D):
            got = X.sync_with(self.C.id)
        self.assertTrue(got.get("complete"), got)
        self.sent.clear()                   # the sync's own small files: only the fetches are counted

    def part(self, sha):
        return os.path.join(self.heavy, sha + ".part")

    def in_d(self, fn, *a, **kw):
        """One step as the device, the world held only for it (a task's thread takes it in turn)."""
        with self.w.on(self.D):
            return fn(*a, **kw)

    def tasks_as_the_device(self):
        """Every task thread works as the device, holding the world only while it does (tests/syncfake.py)."""
        real = tasks._thread

        def threaded(t, fn):
            def as_d(task):
                with self.w.on(self.D):
                    return fn(task)
            real(t, as_d)
        tasks._thread = threaded
        self.addCleanup(setattr, tasks, "_thread", real)
        self.heavy = self.in_d(lambda: os.path.join(synclog.home(), "heavy"))
        self.placed = self.D.p("books/en/b1/audio/ch1.mp3")

    def no_task_thread(self):
        self.until(lambda: not any(th.name.startswith("parseh-task-") and th.is_alive()
                                   for th in threading.enumerate()), what="the killed thread gone")

    def test_killed_at_three_offsets_it_goes_on_from_each_part(self):
        self.tasks_as_the_device()
        self.assertFalse(os.path.exists(self.placed))
        kills = []
        for at in (2048, 5120, 9216):
            def cut(sha, offset, at=at):
                if offset >= at and not kills[-1:] == [at]:
                    kills.append(at)
                    raise Kill()
            H.FETCH_CUT = cut
            if at == 2048:
                sha = self.in_d(H.fetch_file, BOOK, "audio/ch1.mp3")["sha"]
            else:
                self.in_d(restart)
                # the queue is back from the record and in /__work's list before a byte moves
                live = tasks.live()
                self.assertEqual([(t["kind"], t.get("resumed")) for t in live], [("fetch", True)], live)
            self.until(lambda at=at: kills[-1:] == [at], what="the kill at %d" % at)
            self.no_task_thread()
            self.assertEqual(os.path.getsize(self.part(sha)), at, "the part keeps what came before the kill")
            rec = [t for t in tasks._records() if t["kind"] == "fetch"]
            self.assertEqual((len(rec), rec[0]["state"], [e["inner"] for e in rec[0]["queue"]]),
                             (1, "running", ["audio/ch1.mp3"]), rec)
        H.FETCH_CUT = None
        self.in_d(restart)
        self.until(lambda: os.path.exists(self.placed), what="the file placed")
        self.assertEqual(self.D.read("books/en/b1/audio/ch1.mp3"), SND, "whole")
        offsets = [o for o, _n in self.sent]
        self.assertEqual(sorted(offsets), sorted(set(offsets)), "no piece asked for twice")
        self.assertEqual(sum(n for _o, n in self.sent), len(SND), "every byte fetched once")
        self.until(lambda: not tasks.live(), what="the queue's task over")
        self.assertFalse(os.path.exists(self.part(sha)))

    def test_a_resume_waits_for_wifi_and_a_press_lets_it_go(self):
        self.tasks_as_the_device()
        H.FETCH_CUT = lambda sha, off: (_ for _ in ()).throw(Kill()) if off >= 3072 else None
        sha = self.in_d(H.fetch_file, BOOK, "audio/ch1.mp3")["sha"]
        self.until(lambda: os.path.exists(self.part(sha)) and os.path.getsize(self.part(sha)) == 3072)
        self.no_task_thread()
        H.FETCH_CUT = None
        metered.report(True)
        self.in_d(restart)
        t = self.until(lambda: [t for t in tasks.live() if t["state"] == "waiting"], what="the wait")[0]
        self.assertTrue(t["unmetered"])
        line, offers = tasksay.say(t)
        self.assertEqual(line, "Waiting for Wi-Fi \u2014 7 KB left")
        self.assertEqual([d for d, _l in offers], ["mobile", "cancel"])
        time.sleep(0.3)
        self.assertEqual(os.path.getsize(self.part(sha)), 3072, "nothing moves while it waits")
        # the person presses Fetch on that file: never held back.  (The resumed queue holds the test world -- as the
        # device -- while it waits, so the press is made as the device without taking the world again.)
        H.fetch_file(BOOK, "audio/ch1.mp3")
        self.until(lambda: os.path.exists(self.placed), what="the file placed")
        self.assertEqual(sum(n for _o, n in self.sent), len(SND))

    def test_parts_no_queue_owns_go_at_a_start(self):
        with self.w.on(self.D):
            d = os.path.join(synclog.home(), "heavy")
            os.makedirs(d, exist_ok=True)
            for n in ("a" * 64 + ".part", "b" * 64, "c" * 64 + ".part"):
                with open(os.path.join(d, n), "wb") as f:
                    f.write(b"x")
            go = threading.Event()
            tid = tasks.start("fetch", "Fetching", lambda t: go.wait(20) and {}, act=None,
                              queue=[{"unit": BOOK, "inner": "x", "sha": "c" * 64, "size": 9}],
                              resume={"kind": "nobody"})
            H.sweep_parts(start=True)
            go.set()
            self.until(lambda: tasks.get(tid)["state"] == "done", what="the task over inside the test's tree")
            self.assertEqual(sorted(os.listdir(d)), ["c" * 64 + ".part"], "only the owned part stays")


class JobsSentToAComputer(Base):
    """A device (calls only) sends a film to be transcribed; the computer that took it restarts, then the device."""

    def setUp(self):
        Base.setUp(self)
        import syncjobs as J
        import syncrules as R
        self.J = J
        self.w = World("C", "D").__enter__()
        self.C, self.D = self.w.C, self.w.D
        for inst in (self.C, self.D):
            with self.w.on(inst):
                syncid.set_name(inst.name)
        self.w.device(self.D, calls_only=True)
        was = (dict(J.RUNNERS), dict(J.CAPS_FORCE), J.INLINE, J.CHUNK, dict(J.KINDS["transcribe"]))
        # what syncrules.install() puts into the exchange is given back after (it leaked into every later suite of
        # the process: test_sync_exchange then met the rules' "setting" verdict instead of the bare exchange's hold)
        X = sys.modules["syncexchange"]
        hooks = (dict(X.RULES), list(X.ON_TAKEN), list(X.BEFORE_PULL), list(X.AFTER_PULL), list(X.AFTER_PUSH))
        R.install()
        J.forget()
        J.register()

        def back():
            for ev in self.runs:
                ev["kill"] = True
                ev["go"].set()
            J.RUNNERS.clear()
            J.RUNNERS.update(was[0])
            J.CAPS_FORCE.clear()
            J.CAPS_FORCE.update(was[1])
            J.INLINE, J.CHUNK = was[2], was[3]
            J.KINDS["transcribe"].clear()
            J.KINDS["transcribe"].update(was[4])
            J.forget()
            R.close()
            X.RULES.clear()
            X.RULES.update(hooks[0])
            X.ON_TAKEN[:], X.BEFORE_PULL[:], X.AFTER_PULL[:], X.AFTER_PUSH[:] = hooks[1:]
            self.w.__exit__(None, None, None)
        self.addCleanup(back)
        with self.w.on(self.D):
            J.set_switches(send=True)
        with self.w.on(self.C):
            J.set_switches(accept=True)
        J.INLINE = False
        J.CHUNK = 4096
        J.CAPS_FORCE[self.C.id] = {"whisper": ["large-v3-turbo"], "latex": True}
        J.CAPS_FORCE[self.D.id] = {"whisper": [], "latex": False}
        J.KINDS["transcribe"]["here"] = lambda args: (True, "")
        # a job's own thread is C's whoever's tree is on by the time it runs: World.on() turns the whole process from one
        # install to the other, and a thread that started after the offer had returned looked for its job in D's file
        real = J._path
        with self.w.on(self.C):
            its = real()
        J._path = lambda: its if threading.current_thread().name.startswith("job-") else real()
        self.addCleanup(setattr, J, "_path", real)
        self.runs = []

        def runner(rec, say):
            ev = {"go": threading.Event(), "kill": False, "rec": rec}
            self.runs.append(ev)
            say("transcribing…")
            ev["go"].wait(60)
            if ev["kill"]:
                raise Kill()                    # the computer was killed: nothing after this runs
            return {"result": {"text": "uno due tre"}}
        J.RUNNERS["transcribe"] = runner
        self.film = self.D.w("youtube/videos/.incoming/tok/film.mp4", os.urandom(40000))

    def step(self, n=1):
        for _ in range(n):
            with self.w.on(self.D):
                self.J.step()

    def restart(self, inst):
        """That install's memory of its jobs gone, as after a kill: read again from its jobs.json."""
        with self.w.on(inst):
            self.J._DOCS.pop(self.J._path(), None)
            for k in [k for k in self.J._WORK if k[0] == self.J._path()]:
                self.J._WORK.pop(k).close()

    def puts_bytes(self):
        return [c for c in self.w.calls if c[2] == "jobs.put"]

    def test_a_restart_on_either_side_puts_the_job_back_and_nothing_is_sent_twice(self):
        J = self.J
        with self.w.on(self.D):
            jid = J.ask("transcribe", {"lang": "it", "source": {"kind": "film"}, "film_name": "film.mp4"},
                        "The transcript of film.mp4", prefer=self.C.id, inputs={"film.mp4": self.film})["id"]
        self.step(2)
        self.until(lambda: len(self.runs) == 1, what="taken and running on C")
        self.assertEqual(self.on_d(J.view, jid)["state"], "taken")
        sent_once = len(self.puts_bytes())
        self.assertEqual(sent_once, 40000 // 4096 + 1, "the film sent once, in pieces")
        # C IS KILLED while it transcribes, and starts again: it no longer has the job
        self.restart(self.C)
        self.step()
        v = self.on_d(J.view, jid)
        self.assertEqual(v["state"], "waiting", v)
        self.assertIn("restarted, so the job is back in the queue", v["say"])
        with self.w.on(self.D):
            rec = J._doc()["asked"][jid]
        self.assertEqual(rec["drops"], [], "never dropped for good")
        self.step(2)
        self.until(lambda: len(self.runs) == 2, what="taken again by the same computer")
        self.assertEqual(self.on_d(J.view, jid)["state"], "taken")
        self.assertEqual(len(self.puts_bytes()), sent_once, "the film was still there: not one byte sent again")
        # THE DEVICE IS KILLED, and starts again: the film job is not cancelled, and is followed again
        self.restart(self.D)
        v = self.on_d(J.view, jid)
        self.assertEqual((v["state"], v.get("resumed")), ("taken", True), v)
        with self.w.on(self.D):
            mine = [w for w in __import__("workstate").snapshot()["work"] if w.get("kind") == "transcribe"]
        self.assertEqual((len(mine), mine[0].get("resumed")), (1, True), mine)
        self.runs[-1]["go"].set()
        def over():
            self.step()
            return self.on_d(J.view, jid)["state"] == "done"
        self.until(over, what="the job done and its result home")

    def test_a_job_whose_film_is_gone_is_cancelled_by_the_askers_restart(self):
        J = self.J
        with self.w.on(self.D):
            jid = J.ask("transcribe", {"lang": "it", "source": {"kind": "film"}}, "T", prefer=self.C.id,
                        inputs={"film.mp4": self.film})["id"]
        os.unlink(self.film)
        self.restart(self.D)
        v = self.on_d(J.view, jid)
        self.assertEqual((v["state"], v["reason"]), ("cancelled", "Parseh was restarted, so the recording is gone"))

    def on_d(self, fn, *a):
        with self.w.on(self.D):
            return fn(*a)


class TheStagedFilm(Base):
    """A film a device sent for transcription is pinned by its job: the staging sweep leaves it while the job is
    open; when the job ends it stays for the video being added, or goes when it was sent only for its words."""

    def setUp(self):
        Base.setUp(self)
        import filmkind
        import jobsdoors
        import syncjobs
        import ytpages
        self.fk, self.jd, self.sj = filmkind, jobsdoors, syncjobs
        was = (ytpages.VIDEOS, dict(syncjobs._DOCS), synclog.HOME)
        ytpages.VIDEOS = os.path.join(self.tmp, "videos")
        synclog.HOME = os.path.join(self.tmp, "sync")

        def back():
            ytpages.VIDEOS = was[0]
            syncjobs._DOCS.clear()
            syncjobs._DOCS.update(was[1])
            synclog.HOME = was[2]
        self.addCleanup(back)
        self.videos = ytpages.VIDEOS

    def staged(self, tok, jid, why):
        d = os.path.join(self.fk.staging(self.videos), tok)
        os.makedirs(d)
        film = os.path.join(d, "film.mp4")
        with open(film, "wb") as f:
            f.write(b"film")
        self.jd._pin(film, jid, why)
        old = time.time() - 10 * 86400
        for p in (film, d, os.path.join(d, self.jd.PIN)):
            os.utime(p, (old, old))
        return film

    def test_pinned_while_open_then_kept_or_dropped(self):
        with self.sj._LOCK:
            doc = self.sj._doc()
            for jid in ("a" * 16, "b" * 16):
                doc["asked"][jid] = {"id": jid, "state": "taken", "inputs": {}}
        keep = self.staged("aaaaaaaaaaaa", "a" * 16, "shelf")
        words = self.staged("bbbbbbbbbbbb", "b" * 16, "words")
        self.fk.sweep(self.videos)
        self.assertTrue(os.path.isfile(keep) and os.path.isfile(words), "ten days old, but their jobs are open")
        for jid, film in (("a" * 16, keep), ("b" * 16, words)):
            rec = dict(self.sj._doc()["asked"][jid], state="done",
                       inputs={"film.mp4": {"path": film, "sha": "0" * 64, "size": 4}})
            self.sj._doc()["asked"][jid] = rec
            self.jd.film_job_ended(rec)
        self.assertFalse(os.path.exists(words), "sent only for its words: gone with its job")
        self.assertTrue(os.path.isfile(keep), "kept for the video being added")
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(keep), self.jd.PIN)), "no longer pinned")
        self.fk.sweep(self.videos)
        self.assertTrue(os.path.isfile(keep), "its staging age counts from the job's end")


class WordAnalyzers(Base):
    def test_a_kill_leaves_it_stopped_said_plainly_with_install_again(self):
        import getanalysis
        rec = dict(id="0123456789abcdef", kind="analysis", state="running", line="pip install udpipe",
                   label="Getting the word analyzers", done=0, total=1, at=time.time() - 30, act=None,
                   fresh_only=True, again_label="Install again", closing_line=getanalysis.STOPPED,
                   resume={"kind": "analysis-install", "items": ["udpipe"], "manual": True})
        os.makedirs(tasks.where(), exist_ok=True)
        with open(os.path.join(tasks.where(), rec["id"] + ".json"), "w") as f:
            json.dump(rec, f)
        ran = []
        tasks.resumer("analysis-install", lambda t: ran.append(t.args) or {"line": "Done"})
        tasks._STATE["loaded"] = False
        tasks.start_up()
        time.sleep(0.2)
        self.assertEqual(ran, [], "pip never goes on by itself")
        t = tasks.get(rec["id"])
        self.assertEqual((t["state"], t["line"]), ("stopped", getanalysis.STOPPED))
        self.assertEqual(tasks.pending()["pending"], 0)
        line, offers = tasksay.say(t)
        # one name for one action (a0.8.3 phase 2): an older record's "Install again" is said Start again
        self.assertEqual(offers, [("again", "Start again"), ("cancel", "Cancel")])
        self.assertTrue(line.startswith("The word analyzers were not installed: Parseh closed"))
        self.assertEqual(tasksay.act(rec["id"], "again"), (200, {"ok": True}))
        self.until(lambda: tasks.get(rec["id"])["state"] == "done")
        self.assertEqual(ran[0]["items"], ["udpipe"])
        self.assertTrue(ran[0]["fresh"])
        self.assertEqual(tasksay.view(["analysis-install"]), [], "done, not resumed: nothing left to say")

    def test_cancel_dismisses_a_stopped_one(self):
        rec = dict(id="fedcba9876543210", kind="analysis", state="running", line="x", label="Getting",
                   at=time.time() - 30, resume={"kind": "analysis-install", "manual": True}, fresh_only=True)
        os.makedirs(tasks.where(), exist_ok=True)
        with open(os.path.join(tasks.where(), rec["id"] + ".json"), "w") as f:
            json.dump(rec, f)
        tasks.resumer("analysis-install", lambda t: {})
        tasks._STATE["loaded"] = False
        tasks.start_up()
        self.assertEqual(len(tasksay.view(["analysis-install"])), 1)
        self.assertEqual(tasksay.act(rec["id"], "cancel"), (200, {"ok": True}))
        self.assertEqual(tasksay.view(["analysis-install"]), [])


if __name__ == "__main__":
    unittest.main()
