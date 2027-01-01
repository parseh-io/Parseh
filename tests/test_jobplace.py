# SPDX-License-Identifier: GPL-3.0-or-later
"""WHERE A HEAVY JOB RUNS (a0.8.8, lib/jobplace.py; docs/sync.md "Where a job runs"): the choice every page draws and
every door obeys.  No server and no partner: what this computer and the paired ones can do is stood in, and the last
choice is kept in a folder of the test's own.  The pages themselves: tests/where_pages.mjs."""
import os
import re
import tempfile
import unittest
from unittest import mock

import jobplace as P
import syncid
import syncjobs as J

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))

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
                         (mock.patch.object(J, "_partners", lambda: [{"id": i, "name": p[0], "reachable": p[2]} for i, p in self.partners.items()]), None),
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

    # -- the choice a page opens with (a0.8.8): a bar that grew a row when the answer came pushed the text down
    def sent(self, browser, remote=False):
        return P.cookies(lambda name: browser.get(name, ""), remote)

    def read(self, cookie):
        import json
        import urllib.parse
        return json.loads(urllib.parse.unquote(cookie.split(";")[0].split("=", 1)[1]))

    def test_the_last_answer_goes_with_the_page_and_only_when_it_changed(self):
        self.assertEqual(self.sent({}), [], "never asked: nothing to say")
        self.ask()
        got = self.sent({})
        self.assertEqual(len(got), 1)
        self.assertTrue(got[0].startswith("parseh_where_book-build="))
        said = self.read(got[0])
        self.assertEqual((said["chosen"], said["here"]["label"], [c["name"] for c in said["computers"]]),
                         ("here", "this computer", ["Linux box", "Old laptop"]))
        value = got[0].split(";")[0].split("=", 1)[1]
        self.assertEqual(self.sent({"parseh_where_book-build": value}), [], "the browser has it")
        self.assertEqual(self.read(self.sent({}, True)[0])["here"]["label"], "Mac", "another device's browser")
        self.press(send_to=LINUX)
        self.assertEqual(self.read(self.sent({})[0])["chosen"], LINUX, "the last place chosen, with no new question")

    def test_what_no_longer_holds_is_taken_from_the_browser(self):
        for change in (lambda: self.partners.pop(LINUX), lambda: setattr(self, "send", False),
                       lambda: (self.partners.__setitem__(LINUX, ("Linux box", False, True)), self.ask())):
            self.partners[LINUX], self.send = ("Linux box", True, True), True
            self.ask()
            self.assertEqual(len(self.sent({})), 1)
            change()
            self.assertEqual(self.sent({}), [])
            self.assertIn("Max-Age=0", self.sent({"parseh_where_book-build": "x"})[0])

    def test_the_computers_are_asked_before_a_page_is_opened(self):
        asked = []
        real = P.places
        with mock.patch.dict(P._WARM, {"for": None, "at": 0.0, "again": False}), \
                mock.patch.object(P, "places", lambda kind, args, remote=False: asked.append(kind) or real(kind, args, remote)):
            both = list(P.BEFORE)
            P.warm(100)
            P.warm(101)
            self.assertEqual(asked, both, "once, not at every look")
            self.partners[OLD] = ("Old laptop", None, False)
            P.warm(102)
            self.assertEqual(asked, both * 2, "a computer that went or came back")
            P.warm(110)
            self.assertEqual(asked, both * 2)
            P.warm(102 + P.WARM_AGAIN + 1)
            self.assertEqual(asked, both * 3, "one that did not answer is asked again, no sooner")
            self.send = False
            P.warm(300)
            self.assertEqual(asked, both * 3, "the switch off: nobody is asked")

    def test_another_devices_browser_reads_the_name(self):
        self.assertEqual(self.ask()["here"]["label"], "this computer")
        self.assertEqual(self.ask(True)["here"]["label"], "Mac")

    def test_which_computer_made_it(self):
        self.assertEqual(P.on_said(["me"]), "Mac")
        self.assertEqual(P.on_said([LINUX, "me", LINUX]), "Linux box and Mac")
        self.assertEqual(P.on_said(["zzzz"]), "a computer no longer paired")
        self.assertEqual(P.on_said([{"id": "zzzz", "name": "Gone"}]), "Gone", "paired no more: the name it had")
        self.assertEqual(P.on_said([{"id": LINUX, "name": "Its old name"}]), "Linux box", "renamed: the name it has")
        self.assertEqual(P.on_said([]), "")
        self.partners.clear()
        self.assertEqual(P.on_said(["me"]), "", "paired with nothing: there is one computer")

    def test_time_is_measured_or_said_to_be_not(self):
        args = {"code": "fa", "gloss": "en", "words": 100}
        self.assertEqual(P.time_said("gloss", args, {}, "Mac"), "not timed yet on Mac")
        self.assertIn("for these 100 words", P.time_said("gloss", args, {"gloss_pace": {"fa-en": 1.2}}, "Mac"))
        self.assertEqual(P.time_said("book-build", {}, {}, "Mac"), "")

    def test_the_dictionaries_a_computer_has_not(self):
        """(a0.8.11) A gloss's pair, and the languages a computer said it has no own dictionary of."""
        caps = {"accepts": True, "own_missing": ["fa", "it"]}
        said = lambda code, gloss, c=caps: P.lacks("gloss", {"code": code, "gloss": gloss}, c)
        self.assertEqual(said("fa", "en"), "without the Persian dictionary in Persian")
        self.assertEqual(said("fa", "it"), "without the Persian dictionary in Persian and the Italian dictionary in Italian")
        self.assertEqual([said("tr", "en"), said("fa", "en", {"accepts": True}), P.lacks("review", {"code": "fa"}, caps)], ["", "", ""],
                         "it has them, an older Parseh does not say, another kind of job")
        J._CAPS[LINUX]["caps"].update(caps)
        rows = {r["id"]: r["lacks"] for r in P.rows("gloss", {"code": "fa", "gloss": "en"})}
        self.assertEqual(rows, {LINUX: "without the Persian dictionary in Persian", OLD: ""})

    def test_what_a_computer_says_it_has_not(self):
        import appmode
        import glossquality
        with mock.patch.object(glossquality, "own_missing", lambda a, b: [a] if a in ("fa", "it") else []):
            self.assertEqual(sorted(J._own_missing()), ["fa", "it"])
            with mock.patch.object(appmode, "on", lambda: True):
                self.assertEqual(J._own_missing(), [], "a device glosses nothing")

    def test_the_parts_have_the_names_of_their_cards(self):
        with open(os.path.join(ROOT, "lib", "glossladder.js"), encoding="utf-8") as fh:
            js = re.search(r"var NAMES = \{(.*?)\}", fh.read(), re.S).group(1)
        names = dict(re.findall(r"(\w+): '([^']+)'", js))
        for key, name in P.PARTS:
            self.assertEqual(names.get(key), name)


class TwoOfOneName(unittest.TestCase):
    def test_they_are_told_apart(self):
        ps = [{"id": "aaaa1111", "name": "Desk"}, {"id": "bbbb2222", "name": "Desk"}, {"id": "cccc3333", "name": "Mac"},
              {"id": "dddd4444", "name": "Old"}]
        with mock.patch.object(syncid, "identity", lambda make=True: {"install": "me", "name": "Mac"}):
            self.assertEqual([p["name"] for p in J._told_apart(ps)], ["Desk (aaaa)", "Desk (bbbb)", "Mac (cccc)", "Old"])


class WhoIsAskedFirst(unittest.TestCase):
    def test_the_one_last_chosen_for_glossing_where_it_can(self):
        rows = [{"id": "a", "reachable": True}, {"id": "b", "reachable": True}, {"id": "c", "reachable": False}]
        for last, order in (("b", "bac"), ("c", "abc"), ("here", "abc"), (None, "abc")):
            with mock.patch.object(P, "kept", lambda kind: {"place": last} if last else None):
                self.assertEqual("".join(r["id"] for r in J.asked_first(rows)), order)


class WhichLandingItWas(unittest.TestCase):
    """glossing.json passes through a Parseh older than a0.8.8, which keeps the key it does not know and writes its own
    time: its glosses are not said to be the earlier computer's."""
    def test_a_later_landing_that_names_no_computer(self):
        import json
        import glossjob
        with tempfile.TemporaryDirectory() as d, mock.patch.object(P, "stamp", lambda: {"id": "zz", "name": "Desk"}), \
                mock.patch.object(J, "_partners", lambda: [{"id": "q", "name": "Mac"}]), \
                mock.patch.object(P, "mine", lambda: "me"), mock.patch.object(syncid, "name", lambda: "Here"):
            glossjob.note_landing("book", d, [("ch1:1.1", 0)], "parseh", level=["dictionary"])
            self.assertEqual(glossjob.made_on(d), "Desk")
            path = glossjob._record_path(d)
            doc = json.load(open(path, encoding="utf-8"))
            doc["chapters"]["ch1"]["at"] += 5
            json.dump(doc, open(path, "w", encoding="utf-8"))
            self.assertEqual(glossjob.made_on(d), "")


class NothingLeavesWithAnExport(unittest.TestCase):
    def test_a_bundle_carries_no_computer(self):
        import json
        import bundle
        raw = json.dumps({"v": 1, "chapters": {"1": {"by": "parseh", "on": {"id": "me", "name": "Desk", "at": 1}}}, "chunks": {}}).encode()
        got = json.loads(bundle._no_computers(raw))
        self.assertEqual(got["chapters"]["1"], {"by": "parseh"})


if __name__ == "__main__":
    unittest.main()
