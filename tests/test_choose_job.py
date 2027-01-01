# SPDX-License-Identifier: GPL-3.0-or-later
"""What Parseh chose, asked by a device of its paired computer (a0.8.7, 27 December; glosspage.ask): in the call itself
(a0.8.11, syncjobs.choose_now and op_choose), and of an older Parseh by its quick job (syncjobs.ask_now).

    python3 -m unittest tests.test_choose_job

The two installs are driven by tests/app_words_chose.mjs; here, the rules without a second install."""
import os
import tempfile
import unittest
from unittest import mock

import paths; paths.put()                       # noqa: E401,E702
import appmode                                  # noqa: E402
import glosspage                                # noqa: E402
import syncjobs                                 # noqa: E402
import synclog                                  # noqa: E402

Q = {"code": "fa", "gloss": "en", "text": "خفه", "sentence": "بهتر است خفه شد.", "at": 9}
PC = {"id": "pc", "name": "Desk", "reachable": True, "can": True, "accepts": True}
MAC = {"id": "mac", "name": "Mac", "reachable": True, "can": True, "accepts": True}
NEW = {"choose": True, "choose_now": True}


class Asked(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="parseh-choose-")
        self.addCleanup(tmp.cleanup)
        self.home, self.caps, self.calls, self.rows = tmp.name, {"pc": NEW, "mac": NEW}, [], [PC]
        self.says = {}                          # computer -> its answer, or an exception
        self.addCleanup(syncjobs._DOCS.clear)
        for p in (mock.patch.object(synclog, "home", lambda: self.home), mock.patch.object(syncjobs, "wake", lambda: None),
                  mock.patch.object(syncjobs, "switches", lambda: {"send": True, "accept": True}),
                  mock.patch.object(syncjobs.syncid, "install_id", lambda: "me"), mock.patch.object(syncjobs.syncid, "name", lambda: "Here"),
                  mock.patch.object(syncjobs, "_names", lambda: {}),
                  mock.patch.object(syncjobs, "who_can", lambda kind, args: self.rows),
                  mock.patch.object(syncjobs, "heard_caps", lambda pid: self.caps[pid]),
                  mock.patch.object(syncjobs, "_call", self.call)):
            p.start()
            self.addCleanup(p.stop)

    def call(self, pid, op, payload, timeout=None, body=None):
        self.calls.append((pid, op))
        got = self.says[pid]
        if isinstance(got, Exception):
            raise got
        return got, None

    def jobs(self):
        try:
            with open(os.path.join(self.home, "jobs.json"), encoding="utf-8") as f:
                return f.read()
        except OSError:
            return ""

    def test_a_computer_reads_it_here(self):
        with mock.patch.object(appmode, "on", lambda: False), mock.patch.object(glosspage, "choices", return_value=[1]):
            self.assertEqual(glosspage.answer("fa", "en", Q)["choices"], [1])
        self.assertEqual(self.calls, [])

    def test_a_device_asks_in_one_call_and_makes_no_job(self):
        self.says["pc"] = {"ok": True, "result": {"choices": [{"written": "خفه شد"}]}}
        with mock.patch.object(appmode, "on", lambda: True):
            a = glosspage.answer("fa", "en", Q, "", "video")
        self.assertEqual([(c["written"], c["on"]) for c in a["choices"]], [("خفه شد", "Desk")], "which computer answered is said (a0.8.8)")
        self.assertNotIn("why", a)
        self.assertEqual((self.calls, self.jobs()), ([("pc", "jobs.choose")], ""))

    def test_silence_and_refusal_in_words_and_the_next_is_asked(self):
        import syncpeer
        self.says = {"pc": syncpeer.Unreachable("away"), "mac": {"ok": False, "error": "Mac does not accept jobs"}}
        self.assertEqual(syncjobs.choose_now(dict(Q), glosspage.LACKS), (None, "Desk did not answer."))
        self.rows = [PC, MAC]
        self.assertEqual(syncjobs.choose_now(dict(Q), glosspage.LACKS), (None, "Desk did not answer. Mac does not accept jobs."))
        self.says["mac"] = {"ok": True, "result": {"chose": None}}
        self.assertEqual(syncjobs.choose_now(dict(Q), glosspage.LACKS), ({"chose": None, "on": "Mac"}, None))
        self.rows = []
        self.assertEqual(syncjobs.choose_now(dict(Q), glosspage.LACKS)[1], "No computer is paired with this device.")

    def test_an_older_parseh_gets_its_job_and_the_file_never_holds_the_sentence(self):
        self.caps["pc"] = {"choose": True}
        seen = []

        def look(_s):                           # the page waits: what the file holds meanwhile, then the answer
            seen.append(self.jobs())
            for r in syncjobs._doc()["asked"].values():
                seen.append(r["args"].get("sentence"))
                r.update(state="done", taken_by_name="Desk", result={"choices": [{"written": "خفه شد"}]})
            syncjobs._save()
            seen.append(self.jobs())
        with mock.patch.object(syncjobs.time, "sleep", look):
            got, why = syncjobs.choose_now(dict(Q), glosspage.LACKS)
        self.assertEqual((got, why, self.calls), ({"choices": [{"written": "خفه شد"}], "on": "Desk"}, None, []))
        self.assertEqual(seen[1], Q["sentence"], "the computer that takes it is given the sentence")
        for text in (seen[0], seen[2], self.jobs()):
            self.assertIn('"choose"', text)
            self.assertNotIn("خفه", text)

    def test_a_job_left_open_by_a_restart_is_over(self):
        jid = syncjobs.ask("choose", dict(Q), "t")["id"]
        other = {"id": "x1", "kind": "choose", "state": "done", "args": dict(Q), "result": {"choices": [1]}, "asked_by": "phone", "outputs": {}}
        syncjobs._doc()["doing"]["x1"] = other
        syncjobs._save()
        self.assertNotIn("خفه", self.jobs())
        syncjobs._DOCS.clear()
        self.assertEqual(syncjobs.view(jid)["state"], "cancelled")
        self.assertEqual(syncjobs.op_state("phone", {"id": "x1"}, None)[0]["state"], "unknown", "asked again, not answered with nothing")

    def test_the_computer_that_answers(self):
        with mock.patch.object(syncjobs, "can_here", lambda k, a: (True, "")), mock.patch.object(glosspage, "here", lambda q: {"choices": [q["text"]]}):
            self.assertEqual(syncjobs.op_choose("phone", {"q": Q}, None)[0], {"ok": True, "result": {"choices": ["خفه"]}})
            for bad in ({}, {"q": "x"}, {"q": dict(Q, sentence="x" * 9000)}):
                self.assertFalse(syncjobs.op_choose("phone", bad, None)[0]["ok"])
            with mock.patch.object(syncjobs, "switches", lambda: {"send": True, "accept": False}):
                self.assertEqual(syncjobs.op_choose("phone", {"q": Q}, None)[0]["error"], "Here does not accept jobs")
        with mock.patch.object(syncjobs, "can_here", lambda k, a: (False, "no dictionary")):
            self.assertEqual(syncjobs.op_choose("phone", {"q": Q}, None)[0]["error"], "no dictionary")
        self.assertEqual(self.jobs(), "")

    def test_only_a_computer_that_said_it_can(self):
        need = syncjobs.KINDS["choose"]["need"]
        self.assertTrue(need({"choose": True, "gloss": {"fa-en": ["dictionary"]}}, Q))
        self.assertFalse(need({"gloss": {"fa-en": ["dictionary"]}}, Q))          # an older Parseh
        self.assertFalse(need({"choose": True, "gloss": {"tr-en": ["dictionary"]}}, Q))


if __name__ == "__main__":
    unittest.main()
