# SPDX-License-Identifier: GPL-3.0-or-later
"""The jobs a device sends (a0.7.1, lane 4B; docs/app-ui.md "The jobs a device sends (4B)").

    flock ~/.cache/parseh-suite.lock python3 -m unittest tests/test_jobs_device.py

Two installs in one process (tests/syncfake.py): C, a computer that accepts, and D, a device that only
calls.  Whisper is a stand-in module put in sys.modules["sttjobs"] (it writes the transcript a real run
writes, the add page's evidence and the word times); the recording arrives through lib/jobsrecord.py's
own pieces, as the recorder page sends them.  The doors (lib/jobsdoors.py) are imported here, lazily, and
taken out of sys.modules after.
"""
import json
import os
import sys
import threading
import time
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from syncfake import World      # noqa: E402
import activity                 # noqa: E402
import syncid                   # noqa: E402
import syncjobs as J            # noqa: E402

CAN = {"whisper": ["small"], "latex": True, "reader": True, "recorder": False, "aligners": ["fa"]}
TEXT = "0:00\nسلام دنیا\n0:02\nخداحافظ\n"


def fake_stt():
    m = types.ModuleType("sttjobs")
    m.LENT_FILE = "transcript.json"
    m.seen = []

    def run_lent(rec, files, out, say, stopped):
        m.seen.append({"args": dict(rec["args"]), "files": dict(files)})
        say("transcribing… 1:00 of 2:00")
        with open(files["audio.pcm"], "rb") as fh:
            n = len(fh.read())
        path = os.path.join(out, m.LENT_FILE)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"job": {"id": "tok123456", "text": TEXT, "bytes": n},
                       "timings": {"atoms": [{"t": "سلام"}], "language": "fa"}}, fh, ensure_ascii=False)
        return {"result": {"captions": 2}, "outputs": {m.LENT_FILE: path}}
    m.run_lent = run_lent
    m.busy = lambda: False
    m._getstt = lambda: types.SimpleNamespace(runtime_ready=lambda: True, model_ready=lambda x: True)
    return m


class DeviceJobs(unittest.TestCase):
    def setUp(self):
        self.w = World("C", "D").__enter__()
        self.C, self.D = self.w.C, self.w.D
        for inst in (self.C, self.D):
            with self.w.on(inst):
                syncid.set_name(inst.name)
        self.w.device(self.D, calls_only=True)
        J.forget()
        J.register()
        self.was = (dict(J.RUNNERS), dict(J.CAPS_FORCE), J.INLINE, J.REVIEW_POLL, sys.modules.get("sttjobs"))
        J.REVIEW_POLL = 0.02
        self.stt = sys.modules["sttjobs"] = fake_stt()
        with self.w.on(self.D):
            J.set_switches(send=True)
        with self.w.on(self.C):
            J.set_switches(accept=True)
        J.CAPS_FORCE[self.C.id] = dict(CAN)
        J.CAPS_FORCE[self.D.id] = {"whisper": [], "latex": False, "reader": False}

    def tearDown(self):
        J.RUNNERS.clear()
        J.RUNNERS.update(self.was[0])
        J.CAPS_FORCE.clear()
        J.CAPS_FORCE.update(self.was[1])
        J.INLINE, J.REVIEW_POLL = self.was[2], self.was[3]
        if self.was[4] is None:
            sys.modules.pop("sttjobs", None)
        else:
            sys.modules["sttjobs"] = self.was[4]
        for name in ("jobsdoors",):
            sys.modules.pop(name, None)
        J.forget()
        self.w.__exit__(None, None, None)

    def feed(self, jid, n=32000):
        import jobsrecord
        jobsrecord.begin(jid)
        self.assertEqual(jobsrecord.piece(jid, 0, b"\1\0" * (n // 2), at=1.0, of=2.0), n)
        self.assertEqual(jobsrecord.piece(jid, 5, b"xx"), n, "a piece from the wrong place is told where to start")
        self.assertTrue(jobsrecord.end(jid, "ended", [[0, 0.0]]))

    # ------------------------------------------------------------------ the record, end to end
    def test_a_youtube_transcript_recorded_by_a_person_then_reviewed_there(self):
        rec = {"id": "j0001", "kind": "record-transcribe", "title": "The transcript of youtu.be/abcdefghijk",
               "args": {"url": "https://youtu.be/abcdefghijk", "id": "abcdefghijk", "lang": "fa", "review": True},
               "asked_by": self.D.id, "asked_by_name": "D", "state": "taken", "at": time.time(), "outputs": {}}
        out = {}
        with self.w.on(self.C):
            J._doc()["doing"]["j0001"] = rec
            t = threading.Thread(target=lambda: out.update(J._run_record(rec, lambda w: None)), daemon=True)
            t.start()
            row = self._row("j0001", "person")
            self.assertEqual(row["label"], "Record a YouTube video for D")
            self.assertEqual(row["waits"], "person")
            self.assertIn("no Chrome found", row["stage"])
            self.assertEqual([a["label"] for a in row["act"]], ["Record it now", "Not this one"])
            self.assertEqual(row["act"][0]["href"], "/__jobs/record/j0001")
            busy = J.op_offer(self.D.id, {"job": {"id": "j0002", "kind": "record-transcribe",
                                                   "args": {"url": "abcdefghijk", "lang": "fa"}}}, None)[0]
            self.assertTrue(busy["taken"], "a job that waits for a person does not make this computer busy")
            J._doc()["doing"].pop("j0002", None)
            self.feed("j0001")
            row = self._row("j0001", "review")
            self.assertEqual(row["label"], "A transcript from D to review")
            self.assertEqual([a["label"] for a in row["act"]], ["Review it"])
            got = J.review_text("j0001")
            self.assertEqual(got["text"], TEXT)
            self.assertFalse(J.review_done("j0001", "  ")["ok"], "an empty review is refused")
            self.assertTrue(J.review_done("j0001", TEXT.replace("دنیا", "جهان"))["ok"])
            t.join(5)
            self.assertFalse(t.is_alive())
        self.assertTrue(out["result"]["reviewed"])
        with open(out["outputs"]["transcript.json"], encoding="utf-8") as fh:
            self.assertIn("جهان", json.load(fh)["job"]["text"], "the result is the REVIEWED transcript")
        seen = self.stt.seen[-1]
        self.assertEqual(seen["args"]["source"], {"kind": "youtube", "id": "abcdefghijk"})
        self.assertEqual(seen["args"]["marks"], [[0, 0.0]])

    def test_the_word_times_go_through_the_review_where_the_words_did_not_change(self):
        """a0.7.1 fix B: a review that changed one word drops only that word's time (it was: all of them)."""
        yt = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "youtube", "lib")
        if yt not in sys.path:
            sys.path.append(yt)          # where serve.py finds them (wordtimes, ytpages)
        import wordtimes
        words = [{"word": "سلام", "start": 0.1, "end": 0.6}, {"word": "دنیا", "start": 0.7, "end": 1.4},
                 {"word": "خداحافظ", "start": 2.1, "end": 2.9}]
        doc = wordtimes.empty("tok1234567890abc", "fa", words)
        import ytpages
        doc = wordtimes.sync(doc, ytpages.parse_transcript_text(TEXT, "fa"), "fa")
        doc["panel_sha256"] = wordtimes.panel_hash(TEXT)

        def run_lent(rec, files, out, say, stopped):
            path = os.path.join(out, self.stt.LENT_FILE)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"job": {"id": "tok1234567890abc", "text": TEXT}, "timings": doc}, fh, ensure_ascii=False)
            return {"result": {"captions": 2}, "outputs": {self.stt.LENT_FILE: path}}
        self.stt.run_lent = run_lent
        rec = {"id": "j0009", "kind": "record-transcribe", "title": "t",
               "args": {"url": "https://youtu.be/abcdefghijk", "id": "abcdefghijk", "lang": "fa", "review": True},
               "asked_by": self.D.id, "asked_by_name": "D", "state": "taken", "at": time.time(), "outputs": {}}
        out = {}
        with self.w.on(self.C):
            J._doc()["doing"]["j0009"] = rec
            t = threading.Thread(target=lambda: out.update(J._run_record(rec, lambda w: None)), daemon=True)
            t.start()
            self._row("j0009", "person")
            self.feed("j0009")
            self._row("j0009", "review")
            self.assertTrue(J.review_done("j0009", TEXT.replace("دنیا", "جهان"))["ok"])
            t.join(5)
        with open(out["outputs"]["transcript.json"], encoding="utf-8") as fh:
            record = json.load(fh)
        self.assertTrue(record["reviewed"] and record["timings_kept"], "the times are kept through the review")
        got = {a["surface"]: (a.get("start"), a.get("time_source")) for a in record["timings"]["atoms"]}
        self.assertEqual(got["سلام"][0], 0.1, "a word that did not change keeps the time Whisper heard")
        self.assertEqual(got["خداحافظ"][0], 2.1)
        self.assertNotIn("دنیا", got, "the word taken out is not in the times")
        self.assertIn(got["جهان"][1], wordtimes.HEARD, "the new word's time is a guess between its neighbours, said so")
        self.assertEqual(record["timings"]["panel_sha256"], wordtimes.panel_hash(TEXT.replace("دنیا", "جهان")),
                         "bound to the reviewed text, so the video made from it adopts them")

    def _row(self, jid, stage, wait=3.0):
        end = time.time() + wait
        while time.time() < end:
            if (J.doing(jid) or {}).get("stage") == stage:
                break
            time.sleep(0.02)
        rows = [e for e in J.activity_entries(activity.entry, 8) if e["id"] == "job-" + jid]
        self.assertEqual(len(rows), 1, rows)
        return rows[0]

    def test_not_this_one_fails_the_job_in_words(self):
        rec = {"id": "j0003", "kind": "record-transcribe", "title": "t", "args": {"url": "abcdefghijk", "lang": "fa"},
               "asked_by": self.D.id, "asked_by_name": "D", "state": "taken", "at": time.time(), "outputs": {}}
        err = []
        with self.w.on(self.C):
            J._doc()["doing"]["j0003"] = rec

            def run():
                try:
                    J._run_record(rec, lambda w: None)
                except J.JobFailed as e:
                    err.append(str(e))
            t = threading.Thread(target=run, daemon=True)
            t.start()
            self._row("j0003", "person")
            self.assertTrue(J.decline("j0003")["ok"])
            t.join(5)
        self.assertEqual(err, ["Nobody at C recorded it"])

    def test_asked_by_a_device_followed_and_brought_home_with_its_notification(self):
        J.INLINE = True
        with self.w.on(self.D):
            deliver = self.D.p("back")
            os.makedirs(deliver)
            jid = J.ask("record-transcribe", {"url": "https://youtu.be/abcdefghijk", "id": "abcdefghijk",
                                              "lang": "fa", "review": False}, "The transcript of youtu.be/abcdefghijk",
                        prefer=self.C.id, deliver=deliver,
                        meta={"link": "/m/videos/add/", "thing": "youtu.be/abcdefghijk"})["id"]
            self.assertEqual(J.view(jid)["meta"]["link"], "/m/videos/add/")
            self.assertEqual(J.news(), [], "nothing to announce before it ends")
        with self.w.on(self.C):
            self.feed(jid)         # the recording made before the offer: the runner finds it whole
        with self.w.on(self.D):
            for _ in range(4):
                J.step()
            v = J.view(jid)
            self.assertEqual(v["state"], "done", v)
            self.assertEqual(v["taken_by_name"], "C")
            self.assertEqual(v["args"]["url"], "https://youtu.be/abcdefghijk")
            self.assertNotIn("deliver", v)
            news = J.news()
            self.assertEqual([(n["title"], n["link"]) for n in news], [("Transcript ready", "/m/videos/add/")])
            self.assertIn("made on C", news[0]["text"])
            import jobsdoors
            got = jobsdoors.transcript(jid)
            self.assertEqual(got["text"], TEXT)
            self.assertEqual(got["by"], "C")
            self.assertEqual(J.news_seen([jid])["seen"], 1)
            self.assertEqual(J.news(), [], "seen once, never again")
            self.assertTrue(J.remove(jid)["ok"])
            self.assertNotIn(jid, [j["id"] for j in J.jobs() if not j.get("hidden")])

    def test_a_failure_is_announced_and_a_cancel_is_not(self):
        J.INLINE = True

        def fails(rec, say):
            raise J.JobFailed("YouTube will not play this video outside its own site (error 150)")
        J.RUNNERS["record-transcribe"] = fails
        with self.w.on(self.D):
            a = J.ask("record-transcribe", {"url": "abcdefghijk", "lang": "fa"}, "t", prefer=self.C.id,
                      meta={"thing": "youtu.be/abcdefghijk", "link": "/m/videos/add/"})["id"]
            for _ in range(3):
                J.step()
            self.assertEqual(J.view(a)["state"], "failed")
            n = J.news()
            self.assertEqual(n[0]["title"], "Transcript not made")
            self.assertIn("error 150", n[0]["text"])
            b = J.ask("record-transcribe", {"url": "abcdefghijk", "lang": "fa"}, "t2")["id"]
            J.cancel(b)
            self.assertEqual([x["id"] for x in J.news()], [a], "a cancel the person made is not announced")

    def test_the_device_has_no_send_switch(self):
        import appmode
        was = appmode.on
        try:
            with self.w.on(self.D):
                J.set_switches(send=False)
                self.assertFalse(J.switches()["send"])
                appmode.on = lambda: True
                self.assertTrue(J.switches()["send"], "in the app mode a paired computer is enough")
        finally:
            appmode.on = was

    def test_the_doors_who_and_send(self):
        import jobsdoors
        with self.w.on(self.D):
            got = jobsdoors.who("record-transcribe", {"lang": "fa"})
            self.assertEqual([(p["name"], p["can"]) for p in got], [("C", True)])
            self.assertIs(got[0]["caps"]["recorder"], False)
            ans, code = jobsdoors.send({"kind": "record-transcribe", "args": {"url": "not a video", "lang": "fa"}})
            self.assertEqual(code, 400)
            ans, code = jobsdoors.send({"kind": "transcribe", "args": {"lang": "fa"}, "film": "/etc/passwd"})
            self.assertEqual((code, ans["error"]), (400, "The film is not on this device any more."))
            ans, code = jobsdoors.send({"kind": "book-build", "args": {}})
            self.assertEqual(code, 400)
            ans, code = jobsdoors.send({"kind": "record-transcribe", "to": self.C.id, "args": {
                "url": "https://www.youtube.com/watch?v=abcdefghijk", "lang": "fa", "review": True}})
            self.assertEqual(code, 202, ans)
            self.assertEqual(ans["job"]["args"]["review"], True)
            self.assertTrue(jobsdoors.prefs()["review"], "the review choice is remembered (decision 1)")
        with self.w.on(self.C):
            J.set_switches(accept=False)
        J.forget()
        with self.w.on(self.D):
            got = jobsdoors.who("record-transcribe", {"lang": "fa"})
            self.assertEqual(got[0]["can"], False)
            self.assertIn("accept", got[0]["why"])


if __name__ == "__main__":
    unittest.main()
