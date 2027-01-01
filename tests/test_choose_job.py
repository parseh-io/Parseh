# SPDX-License-Identifier: GPL-3.0-or-later
"""What Parseh chose, asked by a device of its paired computer (a0.8.7, 27 December; glosspage.ask, syncjobs.ask_now).

    python3 -m unittest tests.test_choose_job

The two installs are driven by tests/app_words_chose.mjs; here, the rules without a second install."""
import tempfile
import threading
import time
import unittest
from unittest import mock

import paths; paths.put()                       # noqa: E401,E702
import appmode                                  # noqa: E402
import glosspage                                # noqa: E402
import synclog                                  # noqa: E402
import syncjobs                                 # noqa: E402

Q = {"code": "fa", "gloss": "en", "text": "خفه", "sentence": "بهتر است خفه شد.", "at": 9}
PC = {"id": "pc", "name": "Desk", "reachable": True, "can": True, "accepts": True}


class Asked(unittest.TestCase):
    def setUp(self):
        self.doc = {"asked": {}, "doing": {}}
        d = tempfile.TemporaryDirectory()               # this install's identity is made here, never in config/sync
        self.addCleanup(d.cleanup)
        for p in (mock.patch.object(synclog, "HOME", d.name), mock.patch.object(syncjobs, "_doc", lambda: self.doc), mock.patch.object(syncjobs, "_save", lambda: None),
                  mock.patch.object(syncjobs, "wake", lambda: None),
                  mock.patch.object(syncjobs, "switches", lambda: {"send": True, "accept": False})):
            p.start()
            self.addCleanup(p.stop)

    def answer(self, **kw):
        """The computer's side: the job ends 0.1 s after it is asked, however long the asking takes."""
        had = len(self.doc["asked"])

        def end():
            until = time.monotonic() + 20
            while len(self.doc["asked"]) <= had and time.monotonic() < until:
                time.sleep(0.01)
            time.sleep(0.1)
            for r in self.doc["asked"].values():
                r.update(kw)
        threading.Thread(target=end, daemon=True).start()

    def test_a_computer_reads_it_here(self):
        with mock.patch.object(appmode, "on", lambda: False), mock.patch.object(glosspage, "choices", return_value=[1]):
            self.assertEqual(glosspage.answer("fa", "en", Q)["choices"], [1])
        self.assertEqual(self.doc["asked"], {})

    def test_a_device_asks_its_computer_and_keeps_nothing(self):
        self.answer(state="done", taken_by_name="Desk", result={"choices": [{"written": "خفه شد"}]})
        with mock.patch.object(appmode, "on", lambda: True), mock.patch.object(syncjobs, "who_can", return_value=[PC]):
            a = glosspage.answer("fa", "en", Q, "", "video")
        self.assertEqual([c["written"] for c in a["choices"]], ["خفه شد"])
        self.assertEqual([c["on"] for c in a["choices"]], ["Desk"], "which computer answered is said (a0.8.8)")
        self.assertNotIn("why", a)
        (r,) = self.doc["asked"].values()
        self.assertEqual((r["kind"], r["args"], r["result"]), ("choose", {"code": "fa", "gloss": "en"}, None))

    def test_silence_and_refusal_in_words(self):
        with mock.patch.object(syncjobs, "who_can", return_value=[PC]):
            got, why = syncjobs.ask_now("choose", dict(Q), glosspage.LACKS, deadline=0.2)
            self.assertEqual((got, why), (None, "Desk did not answer in 0 seconds."))
            self.answer(state="failed", reason="Desk does not know this job")
            self.assertEqual(syncjobs.ask_now("choose", dict(Q), glosspage.LACKS)[1], "Desk does not know this job")
        with mock.patch.object(syncjobs, "who_can", return_value=[]):
            self.assertEqual(syncjobs.ask_now("choose", dict(Q), glosspage.LACKS)[1], "No computer is paired with this device.")
        for r in self.doc["asked"].values():
            self.assertNotIn("sentence", r["args"])

    def test_only_a_computer_that_said_it_can(self):
        need = syncjobs.KINDS["choose"]["need"]
        self.assertTrue(need({"choose": True, "gloss": {"fa-en": ["dictionary"]}}, Q))
        self.assertFalse(need({"gloss": {"fa-en": ["dictionary"]}}, Q))          # an older Parseh
        self.assertFalse(need({"choose": True, "gloss": {"tr-en": ["dictionary"]}}, Q))


if __name__ == "__main__":
    unittest.main()
