# SPDX-License-Identifier: GPL-3.0-or-later
"""WHERE A HEAVY JOB RUNS (a0.8.8, lib/jobplace.py; docs/sync.md "Where a job runs"): the choice every page draws and
every door obeys.  No server and no partner: what this computer and the paired ones can do is stood in, and the last
choice is kept in a folder of the test's own.  The pages themselves: tests/where_pages.mjs."""
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "lib"))

import jobplace as P          # noqa: E402
import syncid                 # noqa: E402
import syncjobs as J          # noqa: E402

LINUX, OLD = "aaaa1111", "bbbb2222"


class Where(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.send, self.can_here = True, (True, "")
        self.partners = {LINUX: ("Linux box", True, True), OLD: ("Old laptop", False, True)}    # id -> name, can, reachable
        for what, to in ((mock.patch.object(P, "_path", lambda: os.path.join(self.dir.name, "places.json")), None),
                         (mock.patch.object(J, "switches", lambda: {"send": self.send, "accept": False}), None),
                         (mock.patch.object(J, "can_here", lambda kind, args: self.can_here), None),
                         (mock.patch.object(J, "_partners", lambda: [{"id": i, "name": p[0]} for i, p in self.partners.items()]), None),
                         (mock.patch.object(J, "who_can", lambda kind, args: [
                             {"id": i, "name": n, "can": c, "reachable": r} for i, (n, c, r) in self.partners.items()]), None),
                         (mock.patch.object(J, "capabilities", lambda pid=None: {"accepts": True, "reader": True}), None),
                         (mock.patch.object(J, "_CAPS", {i: {"at": 9e12, "caps": {"accepts": True, "reader": True}} for i in self.partners}), None),
                         (mock.patch.object(syncid, "name", lambda: "Mac"), None),
                         (mock.patch.object(P, "mine", lambda: "me"), None)):
            what.start()
            self.addCleanup(what.stop)

    def ask(self, remote=False):
        return P.places("book-build", {"what": "pdf"}, remote)

    def press(self, **body):
        return P.decide("book-build", {"what": "pdf"}, body)

    def test_it_starts_here_and_then_on_the_last_choice(self):
        self.assertEqual(self.ask()["chosen"], "here")
        self.assertEqual(self.press(send_to=LINUX)[0], "send")
        self.assertEqual(self.ask()["chosen"], LINUX)
        self.assertEqual(self.press(send_to="here")[0], "here")
        self.assertEqual(self.ask()["chosen"], "here")
        self.assertIsNone(P.kept("gloss"), "each kind has its own last choice")

    def test_a_press_that_names_no_place_asks_where_there_is_a_choice(self):
        what, why = self.press()
        self.assertEqual((what, why), ("ask", P.CHOOSE))
        self.partners[LINUX] = ("Linux box", False, True)
        self.assertEqual(self.press()[0], "here", "nobody else can: nothing to ask")

    def test_the_last_computer_silent_or_gone_is_said_and_nothing_is_chosen(self):
        self.press(send_to=LINUX)
        for now, said in ((("Linux box", True, False), "does not answer"), (("Linux box", None, False), "does not answer"),
                          (("Linux box", False, True), "Last time it ran on Linux box")):
            self.partners[LINUX] = now
            got = self.ask()
            self.assertIsNone(got["chosen"], got)
            self.assertIn(said, got["lost"])
        del self.partners[LINUX]
        got = self.ask()
        self.assertIsNone(got["chosen"])
        self.assertIn("no longer paired", got["lost"])

    def test_a_job_named_for_a_silent_computer_goes_to_that_one(self):
        self.partners[LINUX] = ("Linux box", True, False)
        self.assertEqual(self.press(send_to=LINUX)[0], "send")

    def test_sending_off_nothing_leaves_and_the_switch_is_said(self):
        self.send = False
        got = self.ask()
        self.assertEqual((got["chosen"], got["computers"]), ("here", []))
        self.assertIn("Linux box or Old laptop could be asked", got["off"])
        self.assertEqual(got["off_link"], "/settings/devices/#jobs")
        self.assertEqual(self.press(send_to=LINUX)[0], "refused")
        self.assertEqual(self.press()[0], "here")

    def test_this_computer_cannot(self):
        self.can_here = (False, "this computer cannot build the PDF")
        got = self.ask()
        self.assertEqual((got["here"]["can"], got["here"]["why"]), (False, "this computer cannot build the PDF"))
        self.assertEqual(got["chosen"], LINUX, "the one that can")
        self.assertEqual(self.press()[0], "ask")
        self.assertEqual(self.press(send_to="here")[0], "ask")

    def test_another_devices_browser_reads_the_name(self):
        self.assertEqual(self.ask()["here"]["label"], "this computer")
        self.assertEqual(self.ask(True)["here"]["label"], "Mac")

    def test_which_computer_made_it(self):
        self.assertEqual(P.on_said(["me"]), "Mac")
        self.assertEqual(P.on_said([LINUX, "me", LINUX]), "Linux box and Mac")
        self.assertEqual(P.on_said(["zzzz"]), "a computer no longer paired")
        self.assertEqual(P.on_said([]), "")
        self.partners.clear()
        self.assertEqual(P.on_said(["me"]), "", "paired with nothing: there is one computer")

    def test_time_is_measured_or_said_to_be_not(self):
        args = {"code": "fa", "gloss": "en", "words": 100}
        self.assertEqual(P.time_said("gloss", args, {}, "Mac"), "not timed yet on Mac")
        self.assertIn("for these 100 words", P.time_said("gloss", args, {"gloss_pace": {"fa-en": 1.2}}, "Mac"))
        self.assertEqual(P.time_said("book-build", {}, {}, "Mac"), "")

    def test_the_parts_have_the_names_of_their_cards(self):
        with open(os.path.join(ROOT, "lib", "glossladder.js"), encoding="utf-8") as fh:
            js = re.search(r"var NAMES = \{(.*?)\}", fh.read(), re.S).group(1)
        names = dict(re.findall(r"(\w+): '([^']+)'", js))
        for key, name in P.PARTS:
            self.assertEqual(names.get(key), name)


class NothingLeavesWithAnExport(unittest.TestCase):
    def test_a_bundle_carries_no_computer(self):
        import json
        import bundle
        raw = json.dumps({"v": 1, "chapters": {"1": {"by": "parseh", "on": "me"}}, "chunks": {}}).encode()
        got = json.loads(bundle._no_computers(raw))
        self.assertEqual(got["chapters"]["1"], {"by": "parseh"})


if __name__ == "__main__":
    unittest.main()
