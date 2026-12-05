# SPDX-License-Identifier: GPL-3.0-or-later
"""What the last launch's pages knew (lib/lastknown.py) and the launch's heavy work last (serve.py launch_settled):
a0.8.0, the owner's "the app should be useful from the start".  The browser's side: tests/app_launch.mjs."""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "lib"))
sys.path.insert(0, str(HERE.parent))
import appmode        # noqa: E402
import lastknown      # noqa: E402


class LastKnown(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))
        self.store = os.path.join(self.d, "config", "lastknown.json")
        self.p = patch.object(lastknown, "STORE", self.store)
        self.p.start()
        lastknown.reset()

    def tearDown(self):
        self.p.stop()
        lastknown.reset()
        import shutil
        shutil.rmtree(self.d, ignore_errors=True)

    def test_the_computer_keeps_nothing_and_its_pages_carry_nothing(self):
        with patch.object(appmode, "on", return_value=False):
            self.assertFalse(lastknown.remember("hub-counts", {"nbooks": "7 books"}))
            self.assertEqual(lastknown.tag("hub-counts"), "")
        self.assertFalse(os.path.exists(self.store))

    def test_an_answer_kept_is_written_into_the_next_page_safely(self):
        with patch.object(appmode, "on", return_value=True):
            self.assertTrue(lastknown.remember("hub-counts", {"nbooks": '<span class="tag">7 books</span></script>'}))
            self.assertFalse(lastknown.remember("hub-counts", {"nbooks": '<span class="tag">7 books</span></script>'}),
                             "the same answer again: nothing written")
            lastknown.reset()                       # the next launch reads it from the file
            tag = lastknown.tag("hub-counts", "settings-summary")
        self.assertTrue(tag.startswith('<script type="application/json" id="parseh-last-known">'))
        body = tag[tag.index(">") + 1:-len("</script>")]
        self.assertNotIn("<", body, "no tag can close the script early")
        got = json.loads(body)
        self.assertEqual(list(got), ["hub-counts"], "only what is kept")
        self.assertEqual(got["hub-counts"]["answer"]["nbooks"], '<span class="tag">7 books</span></script>')

    def test_another_versions_answers_are_not_used(self):
        os.makedirs(os.path.dirname(self.store))
        with open(self.store, "w") as fh:
            json.dump({"version": "a0.0.1", "answers": {"hub-counts": {"at": 1, "text": "{}"}}}, fh)
        with patch.object(appmode, "on", return_value=True):
            self.assertIsNone(lastknown.recall("hub-counts"))
            self.assertEqual(lastknown.tag("hub-counts"), "")

    def test_the_oldest_pairs_go_first(self):
        with patch.object(appmode, "on", return_value=True), patch.object(lastknown, "MAX_KEYS", 3):
            for i in range(5):
                lastknown.remember("words-state:p%d" % i, {"i": i})
                time.sleep(0.01)
            self.assertEqual([k for k in ("words-state:p%d" % i for i in range(5)) if lastknown.recall(k)],
                             ["words-state:p2", "words-state:p3", "words-state:p4"])


class HeavyWorkLast(unittest.TestCase):
    """serve.launch_settled: the start's tidying waits for the rest of the launch, never longer than LAUNCH_MOST."""
    @classmethod
    def setUpClass(cls):
        import serve
        cls.serve = serve

    def setUp(self):
        s = self.serve
        self.saved = dict(s.LAUNCH)
        s.LAUNCH.update(bound=time.monotonic(), steps=threading.Event(), open=0, last=0.0)

    def tearDown(self):
        self.serve.LAUNCH.clear()
        self.serve.LAUNCH.update(self.saved)

    def test_no_launch_no_wait(self):
        self.serve.LAUNCH["bound"] = None
        t = time.monotonic()
        self.assertEqual(self.serve.launch_settled(), "")
        self.assertLess(time.monotonic() - t, 0.1)

    def test_it_waits_for_the_steps_a_page_and_a_sync_in_turn(self):
        s = self.serve
        import synclog
        import workstate
        sync = {"on": False}
        done = threading.Event()
        out = {}
        real = workstate.snapshot

        def snapshot(after=None):
            return {"work": [{"what": "sync"}] if sync["on"] else [], "busy": sync["on"]}
        with patch.object(synclog, "initial_inventory", lambda: None), \
             patch.object(workstate, "snapshot", snapshot), patch.object(s, "LAUNCH_QUIET", 0.3):
            th = threading.Thread(target=lambda: (out.update(said=s.launch_settled(tick=0.02)), done.set()))
            th.start()
            self.assertFalse(done.wait(0.3), "the start's steps are not done")
            asked = s._launch_asked("/m/settings/api/summary")
            s.LAUNCH["steps"].set()
            self.assertFalse(done.wait(0.3), "a page's request is open")
            self.assertFalse(s._launch_asked("/__work?after=x"), "a work poll is not a page's request")
            sync["on"] = True
            if asked:
                s._launch_answered()
            self.assertFalse(done.wait(0.5), "a sync is running")
            sync["on"] = False
            self.assertTrue(done.wait(3), "all over, and quiet")
            th.join(3)
        self.assertEqual(out["said"], "a sync")
        self.assertIs(real, workstate.snapshot)

    def test_never_longer_than_its_cap(self):
        s = self.serve
        with patch.object(s, "LAUNCH_MOST", 0.3):
            t = time.monotonic()
            self.assertEqual(s.launch_settled(tick=0.02), "the start's steps")
            self.assertLess(time.monotonic() - t, 1.5)


if __name__ == "__main__":
    unittest.main()
