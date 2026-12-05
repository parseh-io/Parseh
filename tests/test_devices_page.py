#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Settings -> Devices (a0.7.0, lane E: lib/devicespage.py) route by route, with
lane C's syncrules and lane D's syncjobs as the fakes tests/syncrules_fake.py and
tests/syncjobs_fake.py (put in sys.modules), synclock and syncunits real, every
shelf in a temporary tree:

  * who may: every route that changes sync is the computer's alone, in the
    setting's own words; what a unit's page asks and the leases are open to a
    device let in
  * what sync settled by itself (a0.8.0: no questions), dismissed; another
    version offered as an editor opens, and taken; the delete box's two
    buttons, "Remove from this device only" refused in words
  * the unit a page or an editor names, by its id or by its address
  * the lease: open, keep, close; Busy while a sync writes, in words
  * the pages: the door, an old question's link that says there are none
  * the QR code of the pairing payload
"""
import importlib
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("markdown/exlex", "markdown/app", "lib", "youtube/lib", "tests", "."):
    sys.path.insert(0, str(ROOT / p))
import network          # noqa: E402
import settingspage     # noqa: E402
import syncrules_fake   # noqa: E402
import syncjobs_fake    # noqa: E402


class Devices(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="parseh-devices-test-"))
        cls._mods = {k: sys.modules.get(k) for k in ("syncrules", "syncjobs")}
        sys.modules["syncrules"] = syncrules_fake
        sys.modules["syncjobs"] = syncjobs_fake
        import prefs
        cls._prefs = prefs.STORE
        prefs.STORE = str(cls.tmp / "config" / "prefs.json")
        (cls.tmp / "config").mkdir()
        import syncunits
        cls._shelves = dict(syncunits.SHELVES)
        for k in ("books", "videos", "anki", "library", "exercises", "clips"):
            (cls.tmp / k).mkdir()
        syncunits.configure(**{k: str(cls.tmp / k) for k in ("books", "videos", "anki", "library", "exercises",
                                                             "clips")})
        (cls.tmp / "videos" / "persian" / "abcdefghijk").mkdir(parents=True)
        (cls.tmp / "library" / "persian" / "the-bell-1a2b3c").mkdir(parents=True)
        import devicespage
        cls.D = devicespage

    @classmethod
    def tearDownClass(cls):
        import prefs
        import syncunits
        prefs.STORE = cls._prefs
        syncunits.configure(**cls._shelves)
        for k, v in cls._mods.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        syncrules_fake.seed(str(self.tmp / "diffs"), doc="doc:persian/the-bell-1a2b3c", book="book:persian/demo")
        syncjobs_fake.seed()

    def api(self, what, body=None, where=network.SELF):
        return self.D.api(what, body or {}, where)

    # ---- who may
    def test_changing_sync_is_the_computers_and_a_page_s_own_routes_are_open(self):
        mine = [r for r in settingspage.ROUTES if r.startswith("/settings/api/devices/")]
        self.assertGreaterEqual(len(mine), 21)
        for route in mine:
            name = route.rsplit("/", 1)[1]
            ok_self, _ = settingspage.may_post(route, network.SELF)
            ok_lan, why = settingspage.may_post(route, network.LAN)
            self.assertTrue(ok_self, route)
            if name in self.D.OPEN:
                self.assertTrue(ok_lan, route)
            else:
                self.assertFalse(ok_lan, route)
                self.assertIn("computer", why)
                self.assertIn("A computer paired here may bring its changes in", why)

    def test_the_door_is_its_own_and_network_no_longer_carries_sync(self):
        doors = {d[0]: d for d in settingspage.DOORS}
        self.assertEqual(doors["/settings/devices/"][3], ("sync.devices",))
        self.assertNotIn("sync.devices", doors["/settings/network/"][3])
        self.assertIn('href="/settings/devices/"', settingspage.hub())

    # ---- the overview and the answers
    def test_the_overview_carries_every_part_of_the_page(self):
        code, out = self.api("overview")
        self.assertEqual(code, 200)
        self.assertEqual(out["missing"], [])
        self.assertNotIn("questions", out)
        self.assertEqual([e["id"] for e in out["settled"]], ["s1", "s2", "s3"])
        self.assertEqual(out["switches"], {"send": False, "accept": False})
        self.assertEqual(len(out["jobs"]), 2)
        self.assertEqual(out["kept"][0]["id"], "k1")
        self.assertEqual(len(out["diffs"]), 2)
        self.assertEqual(out["out_of_date"][0]["unit"], "doc:persian/the-bell-1a2b3c")
        self.assertIn("persian", [L["folder"] for L in out["languages"]])

    def test_what_sync_settled_is_dismissed_by_the_computer(self):
        self.assertFalse(settingspage.may_post("/settings/api/devices/settled-drop", network.LAN)[0])
        code, out = self.api("settled-drop", {"id": "s2"})
        self.assertEqual((code, out["ok"]), (200, True))
        self.assertEqual([e["id"] for e in self.api("overview")[1]["settled"]], ["s1", "s3"])
        self.assertEqual(self.api("answer", {"id": "q1", "choice": "mine"})[0], 404, "no questions any more")

    def test_settled_by_sync_is_worded_once_for_the_computer_and_the_device(self):
        # UX review 12: the same event said alike on a computer's Devices and a device's Your computers, the install
        # named as it is; no sentence begins with a partner's name; a held pack in sentences, with why
        S = self.D.settled_said
        e = {"what": "newer", "title": "The bell", "partner_name": "laptop", "kept": "k2", "diff": "d1"}
        self.assertEqual(S(e, "this computer"), "The bell was changed here and on laptop. The change on laptop is newer, "
                         "so it replaced this computer’s, which is kept for a day and as a diff file.")
        self.assertEqual(S(e, "this device"), "The bell was changed here and on laptop. The change on laptop is newer, "
                         "so it replaced this device’s, which is kept for a day.", "a device has no diff file to read")
        self.assertEqual(S(dict(e, here_won=True), "this device"), "The bell was changed here and on laptop. The change "
                         "on this device is newer, so it won; laptop keeps its older version for a day.")
        pack = {"what": "pack", "title": "The Italian–English practice pack", "partner_name": "bruno-kubuntu", "size": 102400}
        self.assertEqual(S(pack, "this device"), "The Italian–English practice pack came from bruno-kubuntu in its newer "
                         "version (102 KB).")
        held = dict(pack, what="pack-held", why="there is too little room on this device (the pack needs about 204.8 KB "
                                                "free while it arrives, and 1 KB are free)")
        self.assertEqual(S(held, "this device"), "The Italian–English practice pack has a newer version on bruno-kubuntu, "
                         "which did not come. There is too little room on this device (the pack needs about 204.8 KB free "
                         "while it arrives, and 1 KB are free). The next sync tries again.")
        for line in (S(e, "this computer"), S(held, "this device")):
            self.assertNotIn(": there", line, "no chain of colons")
        code, out = self.api("overview")
        self.assertEqual([x["said"] for x in out["settled"]][0], S(out["settled"][0], "this computer"),
                         "the overview carries each line's words")

    def test_the_difference_is_looked_at_before_taking_and_nothing_is_taken(self):
        uid = "doc:persian/the-bell-1a2b3c"
        code, out = self.api("other-diff", {"unit": uid, "partner": "p-laptop"}, network.LAN)
        self.assertEqual(code, 200, out)
        self.assertIn("-The bell rang twice.", out["text"])
        self.assertNotIn(("take-version", uid, "p-laptop"), syncrules_fake.CALLS)
        self.assertEqual(self.api("other-diff", {"unit": uid, "partner": "p-nobody"})[0], 409)

    def test_another_version_as_an_editor_opens(self):
        uid = "doc:persian/the-bell-1a2b3c"
        code, out = self.api("other-version", {"unit": uid}, network.LAN)
        self.assertEqual(code, 200)
        self.assertEqual([(o["name"], o["state"]) for o in out["others"]], [("laptop", "newer")])
        self.assertEqual(self.api("other-version", {"path": "/settings/"})[1]["others"], [])
        code, out = self.api("take-version", {"unit": uid, "partner": "nobody"}, network.LAN)
        self.assertEqual(code, 409)
        self.assertIn("cannot be reached", out["error"])
        code, out = self.api("take-version", {"unit": uid, "partner": "p-laptop"}, network.LAN)
        self.assertEqual((code, out["ok"]), (200, True))
        self.assertEqual(syncrules_fake.CALLS[-1], ("take-version", uid, "p-laptop"))
        self.assertEqual(self.api("other-version", {"unit": uid})[1]["others"], [])

    def test_the_delete_box(self):
        D = self.D
        self.assertEqual(self.api("delete-choice", {"kind": "doc", "id": "the-bell-1a2b3c"})[1]["partners"], [],
                         "with no partner the page's own box, unchanged")
        said = {}

        class B:
            @staticmethod
            def can_remove(owner):
                return said[owner]

            @staticmethod
            def owner_of(uid):
                return uid

            @staticmethod
            def remove_here(owner):
                return dict(said[owner], removed=[owner]) if said[owner].get("ok") else said[owner]
        was = (D._partners, D.exchange)
        D._partners = lambda: [{"id": "p-laptop", "name": "laptop"}]
        D.exchange = lambda: B
        try:
            doc = "doc:persian/the-bell-1a2b3c"
            said[doc] = {"ok": True}
            code, out = self.api("delete-choice", {"kind": "doc", "id": "the-bell-1a2b3c"}, network.LAN)
            self.assertEqual((code, out["owner"], out["partners"], out["here"]), (200, doc, ["laptop"], {"ok": True}))
            self.assertEqual(self.api("remove-here", {"unit": doc}, network.LAN)[0], 200)
            said[doc] = {"ok": False, "reason": "pending",
                         "why": "sync has not finished with it yet: sync first, then try again"}
            out = self.api("delete-choice", {"unit": doc})[1]
            self.assertEqual(out["here"]["why"], "Sync has not finished with it yet: sync first, then try again.")
            code, out = self.api("remove-here", {"unit": doc})
            self.assertEqual(code, 409)
            self.assertIn("sync has not finished", out["error"].lower())
            said[doc] = {"ok": False, "reason": "only-copy"}
            self.assertIn("only copy", self.api("delete-choice", {"unit": doc})[1]["here"]["why"])
            self.assertEqual(self.api("remove-here", {"unit": "nothing:here"})[0], 400)
        finally:
            D._partners, D.exchange = was

    def test_switches_jobs_kept_diffs_and_identical(self):
        self.assertEqual(self.api("switches", {"send": True})[1]["switches"], {"send": True, "accept": False})
        self.assertEqual(self.api("job-cancel", {"id": "j1"})[0], 200)
        self.assertEqual(syncjobs_fake.JOBS[0]["state"], "cancelled")
        self.assertEqual(self.api("put-back", {"id": "k1"})[0], 200)
        did = syncrules_fake.diffs()[0]["id"]
        self.assertEqual(self.api("diff-delete", {"id": did})[0], 200)
        self.assertEqual(self.api("diff-delete", {"id": "../x"})[0], 400)
        self.assertIsNone(self.D.diff_file("../../etc/passwd"))
        # "make identical" names a partner that is paired here, and nothing else
        self.assertEqual(self.api("identical-summary", {"partner": "nobody"})[0], 400)

    def test_a_part_not_merged_yet_says_so(self):
        sys.modules["syncjobs"] = None                     # import fails, as before lane D lands
        try:
            code, out = self.api("switches", {"send": True})
            self.assertEqual(code, 503)
            self.assertIn("not in this version yet", out["error"])
            self.assertIn("syncjobs", self.api("overview")[1]["missing"])
        finally:
            sys.modules["syncjobs"] = syncjobs_fake

    # ---- the unit a page names
    def test_the_unit_of_a_page_by_its_id_or_its_address(self):
        D = self.D
        self.assertEqual(D.resolve({"unit": "doc:persian/the-bell-1a2b3c"}), "doc:persian/the-bell-1a2b3c")
        self.assertIsNone(D.resolve({"unit": "doc:../../etc"}))
        self.assertEqual(D.resolve({"path": "/books/persian/demo/index.html"}), "book:persian/demo")
        self.assertEqual(D.resolve({"path": "/youtube/v/abcdefghijk/"}), "video:persian/abcdefghijk")
        self.assertIsNone(D.resolve({"path": "/youtube/v/zzzzzzzzzzz/"}))
        self.assertEqual(D.resolve({"path": "/exercises/deck/persian/words/"}), "deck:persian/words")
        self.assertIsNone(D.resolve({"path": "/settings/"}))
        self.assertEqual(D.unit_at(self.tmp / "library" / "persian" / "the-bell-1a2b3c"),
                         "doc:persian/the-bell-1a2b3c")
        code, out = self.api("unit", {"path": "/books/persian/demo/"}, network.LAN)
        self.assertEqual((code, out["unit"]), (200, "book:persian/demo"))
        self.assertNotIn("question", out)
        out = self.api("unit", {"unit": "doc:persian/the-bell-1a2b3c"})[1]
        self.assertTrue(out["out_of_date"])

    # ---- the lease
    def test_an_editor_holds_its_unit_and_is_told_when_sync_writes_it(self):
        import synclock
        uid = "doc:persian/the-bell-1a2b3c"
        code, out = self.api("lease-open", {"unit": uid, "holder": "studio"}, network.LAN)
        self.assertEqual(code, 200)
        tok = out["token"]
        self.assertEqual(synclock.editing(uid), ["studio"])
        with self.assertRaises(synclock.Busy):
            with synclock.sync_write(uid):
                pass
        self.assertTrue(self.api("lease-keep", {"token": tok})[1]["kept"])
        self.assertTrue(self.api("lease-close", {"token": tok})[1]["closed"])
        self.assertEqual(synclock.editing(uid), [])
        self.assertFalse(self.api("lease-keep", {"token": tok})[1]["kept"])
        with synclock.sync_write(uid):
            code, out = self.api("lease-open", {"unit": uid})
        self.assertEqual(code, 409)
        self.assertIn("Sync is writing this", out["error"])
        self.assertEqual(self.api("lease-open", {"path": "/settings/"})[1]["token"], None)

    # ---- the pages
    def test_an_old_question_link_says_there_are_none(self):
        page = self.D.question_page("q1", network.SELF)
        self.assertIn("no more questions", page.lower())
        self.assertIn("/settings/devices/", page)

    def test_the_door(self):
        page = self.D.page(network.SELF)
        for part in ("data-partners", "data-pair-start", "data-settled", 'data-switch="send"',
                     'data-switch="accept"', "data-langs", "data-kept", "data-diffs", "data-jobs",
                     "several-computers.html", 'class="sdoor on" href="/settings/devices/"'):
            self.assertIn(part, page)
        self.assertIn('data-lock="sync.devices"', self.D.page(network.LAN))

    def test_the_pairing_payload_as_a_qr_code(self):
        import qrsvg
        m = qrsvg.matrix("parseh-pair:1?code=KP4R7M&fp=" + "ab" * 32 + "&at=192.168.1.20:7654")
        self.assertEqual(len(m) % 4, 1)                   # 17 + 4 * version modules a side
        self.assertTrue(all(m[r][c] for r, c in ((0, 0), (0, 6), (6, 0), (6, 6))))   # a finder's corners
        svg = qrsvg.svg("x")
        self.assertTrue(svg.startswith("<svg") and "<path" in svg)


if __name__ == "__main__":
    unittest.main()
