# SPDX-License-Identifier: GPL-3.0-or-later
"""Settings in the app, the server's side (a0.7.1, lane 3A; lib/appsettings.py).

    python3 -m unittest tests/test_appsettings.py

  * the backup reminder (decision 5): amber only once something MADE HERE is newer than its shelf's last backup and
    that backup is over 14 days old or was never taken; the backup of everything counts for every shelf;
  * a backup brought in is told apart (everything, settings, a shelf, the studio, the decks) and said with what it
    holds; anything else is refused in words; `look` keeps it under a token and `load` runs it as a task through the
    doors it is given, the file thrown away after;
  * the sizes before (the sum of the files), the levels with their defaults, the hub's door only in the app mode;
  * through the real server: /m/settings/, a section's address and the API answer in the app mode only (404 with it
    off, and no door on the hub); the page's own files are served.
  (The page itself, driven by touch in the five forms: tests/app_settings.mjs.)
"""
import io
import json
import os
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for p in ("markdown/exlex", "markdown/app", "lib", "youtube/lib", "tests", "."):
    sys.path.insert(0, str(ROOT / p))

import appmode                                                 # noqa: E402
import appsettings                                             # noqa: E402
import scratch                                                 # noqa: E402

DAY = 86400.0
TMP = Path(os.environ.get("HOME", "/tmp")) / ".cache" / "parseh-tests-tmp"

# Every store of config/ this module's code reaches points at a temporary tree (tests/test_harness_stores.py asks it
# of every harness). appsettings.summary() reads the sync state since a0.8.0 (syncexchange.status(), syncid.identity(),
# lib/lastknown.py), and syncid.identity() MAKES an identity when there is none: left at config/, two tests wrote
# config/sync/{identity.json,exchange.sqlite,log.sqlite}, and the next modules of the run took that identity for this
# computer's (test_sync_identity, test_wordspage). prefs.STORE is the root synclog.home() and lastknown.STORE fall back
# to; the two are named as well, so that the tree holds whatever a test sets back.
# The identity is made with appmode.on() patched true, so syncid.machine() would also be worked out as an app's
# (" device") and kept for the rest of the process: this module's computer is a machine of its own (syncid.MACHINE),
# and the process's own is put back as it was (test_sync_identity's copied() reads it after this module).
_STORES = {}


def setUpModule():
    import lastknown
    import prefs
    import synclog
    import syncid
    TMP.mkdir(parents=True, exist_ok=True)
    d = tempfile.mkdtemp(prefix="appsettings-config-", dir=TMP)
    _STORES.update(dir=d, was=(prefs.STORE, synclog.HOME, lastknown.STORE),
                   machine=(syncid.MACHINE, dict(syncid._MACHINE)))
    syncid.MACHINE = lambda: ("b" * 64, "Test computer")
    prefs.STORE = os.path.join(d, "prefs.json")
    synclog.HOME = os.path.join(d, "sync")
    lastknown.STORE = os.path.join(d, "lastknown.json")
    lastknown.reset()


def tearDownModule():
    import shutil
    import lastknown
    import prefs
    import synclog
    import syncexchange
    import syncid
    synclog.close()
    syncexchange.close()
    lastknown.reset()
    prefs.STORE, synclog.HOME, lastknown.STORE = _STORES["was"]
    syncid.MACHINE, was = _STORES["machine"]
    syncid._MACHINE.clear()
    syncid._MACHINE.update(was)
    shutil.rmtree(_STORES["dir"], ignore_errors=True)


def _zip(path, files):
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data if isinstance(data, (bytes, str)) else json.dumps(data))
    return path


def _inner(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_STORED) as zf:
        for name, data in files.items():
            zf.writestr(name, data if isinstance(data, (bytes, str)) else json.dumps(data))
    return b.getvalue()


class Reminder(unittest.TestCase):
    NOW = 1_800_000_000.0

    def r(self, made, days):
        full = {k: None for k in ("book", "video", "studio", "decks", "settings", "everything")}
        full.update(days)
        return appsettings.reminder(now=self.NOW, made=made, days=full)

    def test_fresh_hub_reserves_the_reminder_and_only_its_summary_waits_for_the_inventory(self):
        import synclog
        from concurrent.futures import Future
        initial = Future()
        initial.result = mock.Mock(wraps=initial.result)
        def made_here():
            return {"studio": self.NOW - 60} if initial.done() else {}
        with mock.patch.object(synclog, "initial_inventory", return_value=initial), \
                mock.patch.object(appmode, "on", return_value=True), \
                mock.patch.object(appsettings, "_made_since", side_effect=made_here), \
                mock.patch.object(appsettings, "_partners", return_value=[]), \
                mock.patch("backupdays.days", return_value={}), mock.patch("syncjobs.switches", return_value={}):
            door = appsettings.hub_door()
            self.assertIn('href="/m/settings/"', door)
            self.assertIn('data-settings-backup-pending data-count-placeholder=', door)
            initial.result.assert_not_called()
            # a0.7.3: while the walk runs, the summary answers at once, from what the log knows, and says pending
            import time
            t = time.monotonic()
            early = appsettings.summary(self.NOW)
            self.assertLess(time.monotonic() - t, 1.0)
            self.assertTrue(early["pending"])
            self.assertFalse(early["backup"]["warn"])          # nothing known yet as made here
            initial.set_result([])
            later = appsettings.summary(self.NOW)
            self.assertFalse(later["pending"])
            backup = later["backup"]
            self.assertTrue(backup["warn"])
            self.assertEqual(backup["said"], "No backup yet of what you made here")

    def test_a_running_sync_keeps_the_last_good_one_for_the_next_launch(self):
        """a0.8.0 (lib/lastknown.py): the summary is kept for the next launch's Settings; one taken while a sync runs
        (its time not known yet) still carries the last good sync, never "not synced yet"."""
        import synclog
        import syncexchange
        import lastknown
        from concurrent.futures import Future
        done = Future()
        done.set_result([])
        status = {"partners": {"pc": {"state": "done", "last_ok": self.NOW - 600}}}
        TMP.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=TMP) as d, \
                mock.patch.object(lastknown, "STORE", os.path.join(d, "lastknown.json")), \
                mock.patch.object(synclog, "initial_inventory", return_value=done), \
                mock.patch.object(appmode, "on", return_value=True), \
                mock.patch.object(appsettings, "_partners", return_value=[{"id": "pc", "name": "the desk"}]), \
                mock.patch.object(syncexchange, "status", side_effect=lambda: status), \
                mock.patch("backupdays.days", return_value={}), mock.patch("syncjobs.switches", return_value={}):
            lastknown.reset()
            try:
                _code, first = appsettings.api("GET", appsettings.API + "summary", {}, None)
                self.assertEqual(first["partners"], [{"id": "pc", "name": "the desk", "last_ok": self.NOW - 600}])
                status = {"partners": {"pc": {"state": "running", "last_ok": None}}}     # the next launch's sync
                _code, running = appsettings.api("GET", appsettings.API + "summary", {}, None)
                self.assertEqual(running["partners"][0]["last_ok"], self.NOW - 600)
                self.assertEqual(lastknown.recall("settings-summary")["answer"]["partners"][0]["last_ok"],
                                 self.NOW - 600)
            finally:
                lastknown.reset()

    def test_a_fresh_hub_reads_neither_a_tls_identity_nor_an_empty_change_log(self):
        import syncid
        import synclog
        from concurrent.futures import Future
        with tempfile.TemporaryDirectory() as d, mock.patch.object(synclog, "HOME", d), \
                mock.patch.object(synclog, "initial_inventory", return_value=Future()), \
                mock.patch.object(appmode, "on", return_value=True), \
                mock.patch.object(appsettings, "_partners", return_value=[]), \
                mock.patch("backupdays.days", return_value={}), \
                mock.patch.object(syncid, "install_id") as identity:
            door = appsettings.hub_door()
            self.assertIn("data-settings-backup-pending data-count-placeholder=", door)
            self.assertEqual(list(Path(d).iterdir()), [])
            # The scheduler can also have created the file and still hold the
            # initial schema lock. The pending indicator must arrive meanwhile.
            import sqlite3
            from concurrent.futures import ThreadPoolExecutor
            db = sqlite3.connect(os.path.join(d, synclog.DB_NAME))
            with ThreadPoolExecutor(max_workers=1) as worker:
                try:
                    db.execute("BEGIN EXCLUSIVE")
                    self.assertIn("data-settings-backup-pending", worker.submit(appsettings.hub_door).result(1))
                finally:
                    db.close()
            try:
                synclog._db()  # It can have finished opening, with no changes yet.
                self.assertIn("data-settings-backup-pending", appsettings.hub_door())
                identity.assert_not_called()
            finally:
                synclog.close()

    def test_an_existing_warning_is_drawn_while_the_next_inventory_is_pending(self):
        import syncid
        import synclog
        from concurrent.futures import Future
        # Give this temporary device its own machine so the process-wide
        # fingerprint still belongs to the real host after the fixture.
        with tempfile.TemporaryDirectory() as d, mock.patch.object(synclog, "HOME", d), \
                mock.patch.object(syncid, "MACHINE", return_value=("a" * 64, "Test phone")), \
                mock.patch.object(synclog, "initial_inventory", return_value=Future()), \
                mock.patch.object(appmode, "on", return_value=True), \
                mock.patch.object(appsettings, "_partners", return_value=[]), \
                mock.patch("backupdays.days", return_value={}):
            try:
                synclog._db().execute(
                    "INSERT INTO changes (unit,op,install,vv,at) VALUES (?,?,?,?,?)",
                    ("doc:mine", "add", syncid.install_id(), "{}", self.NOW))
                door = appsettings.hub_door()
                self.assertIn('class="tag app-warn" data-settings-backup data-settings-backup-pending>', door)
                self.assertIn("No backup yet of what you made here", door)
            finally:
                synclog.close()

    def test_nothing_made_here_nothing_said_in_amber(self):
        self.assertFalse(self.r({}, {})["warn"])

    def test_never_backed_up(self):
        got = self.r({"studio": self.NOW - 60}, {})
        self.assertTrue(got["warn"])
        self.assertEqual(got["shelves"], ["studio"])
        self.assertIn("No backup yet", got["said"])

    def test_a_backup_newer_than_what_was_made(self):
        self.assertFalse(self.r({"studio": self.NOW - 40 * DAY}, {"studio": self.NOW - 30 * DAY})["warn"])

    def test_made_since_but_the_backup_is_recent(self):
        self.assertFalse(self.r({"studio": self.NOW - DAY}, {"studio": self.NOW - 10 * DAY})["warn"])

    def test_made_since_and_the_backup_is_old(self):
        got = self.r({"studio": self.NOW - DAY, "book": self.NOW - 50 * DAY},
                     {"studio": self.NOW - 23 * DAY, "book": self.NOW - 23 * DAY})
        self.assertTrue(got["warn"])
        self.assertEqual(got["shelves"], ["studio"])
        self.assertIn("Last backup", got["said"])

    def test_the_whole_backup_marks_every_shelf(self):
        import backupdays
        with tempfile.TemporaryDirectory(dir=str(TMP)) as d, \
                mock.patch.object(backupdays, "store", lambda: os.path.join(d, "backups.json")):
            backupdays.mark("everything", at=self.NOW - 2 * DAY)
            got = appsettings.reminder(now=self.NOW, made={"decks": self.NOW - DAY})
            self.assertFalse(got["warn"], got)


class BackupIn(unittest.TestCase):
    def setUp(self):
        TMP.mkdir(parents=True, exist_ok=True)
        self.d = tempfile.mkdtemp(prefix="appsettings-", dir=str(TMP))
        self.old_root = scratch.ROOT
        scratch.ROOT = self.d
        # a0.7.5: a load is a task on disk (lib/tasks.py), and its zip kept beside the records: in the tree
        import tasks
        self.old_tasks = tasks.STORE
        tasks.STORE = os.path.join(self.d, "tasks")

    def tearDown(self):
        import shutil
        import tasks
        tasks.STORE = self.old_tasks
        scratch.ROOT = self.old_root
        shutil.rmtree(self.d, ignore_errors=True)

    def p(self, name):
        return os.path.join(self.d, name)

    def test_everything_said_with_what_it_holds(self):
        z = _zip(self.p("e.zip"), {
            "parseh-everything.json": {"format": "parseh-everything/1", "files": {
                "books.zip": {}, "studio.zip": {}, "decks.zip": {}, "settings.zip": {}, "cards/x.json": {}}},
            "books.zip": _inner({"parseh-shelf.json": {"kind": "book", "items": [{"a": 1}, {"b": 2}]}}),
            "studio.zip": _inner({"fa/doc-1/meta.json": "{}", "en/doc-2/meta.json": "{}", "en/doc-3/meta.json": "{}"}),
            "decks.zip": _inner({"english/x/deck.json": "{}"}),
            "settings.zip": b"x", "cards/x.json": "{}"})
        got = appsettings.identify(z)
        self.assertEqual(got["kind"], "everything")
        self.assertEqual(got["holds"], "2 books, 3 documents, 1 deck and your settings")
        self.assertEqual(got["left_out"], ["the Anki card store"])

    def test_each_kind_told_apart(self):
        cases = {"settings": {"parseh-config.json": "{}"},
                 "video": {"parseh-shelf.json": {"kind": "video", "items": [1]}},
                 "book": {"parseh-shelf.json": {"kind": "book", "items": []}},
                 "decks": {"a/b/deck.json": "{}"}, "studio": {"a/b/meta.json": "{}"}}
        for kind, files in cases.items():
            self.assertEqual(appsettings.identify(_zip(self.p(kind + ".zip"), files))["kind"], kind)

    def test_refused_in_words(self):
        with open(self.p("n.zip"), "wb") as f:
            f.write(b"not a zip")
        with self.assertRaisesRegex(ValueError, "not a zip"):
            appsettings.identify(self.p("n.zip"))
        with self.assertRaisesRegex(ValueError, "not a backup Parseh makes"):
            appsettings.identify(_zip(self.p("o.zip"), {"hello.txt": "x"}))

    def test_look_then_load_through_the_doors_given(self):
        z = _zip(self.p("d.zip"), {"x/y/deck.json": "{}"})
        got = appsettings.look(z, "my-decks.zip")
        self.assertFalse(os.path.exists(z), "the spooled file is taken, not copied")
        self.assertEqual((got["kind"], got["name"], got["holds"]), ("decks", "my-decks.zip", "1 deck"))
        seen = []

        class Env:
            restore = {"decks": lambda path, replace: seen.append((os.path.exists(path), replace)) or {"restored": ["x"]}}
        after = []
        tid = appsettings.load(got["token"], True, Env(), after.append)
        for _ in range(100):
            t = appsettings.task(tid)
            if t["state"] != "running":
                break
            time.sleep(0.05)
        self.assertEqual(t["state"], "done", t)
        self.assertEqual(seen, [(True, True)])
        self.assertEqual(after, ["decks"])
        with self.assertRaises(KeyError):
            appsettings.load(got["token"], False, Env())             # a token is used once

    def test_a_failed_load_is_said(self):
        got = appsettings.look(_zip(self.p("s.zip"), {"a/b/meta.json": "{}"}), "s.zip")

        class Env:
            restore = {"studio": lambda path, replace: (_ for _ in ()).throw(ValueError("names clash"))}
        tid = appsettings.load(got["token"], False, Env())
        for _ in range(100):
            if appsettings.task(tid)["state"] != "running":
                break
            time.sleep(0.05)
        t = appsettings.task(tid)
        self.assertEqual(t["state"], "failed")
        self.assertIn("names clash", t["line"])


class Small(unittest.TestCase):
    def test_sizes_are_the_sum_of_the_files(self):
        TMP.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=str(TMP)) as d:
            for k, n in (("books", 1000), ("library", 300)):
                os.makedirs(os.path.join(d, k, "x"))
                with open(os.path.join(d, k, "x", "f"), "wb") as f:
                    f.write(b"a" * n)
            with mock.patch.object(appsettings, "_shelves", lambda: {"books": os.path.join(d, "books"),
                                                                     "library": os.path.join(d, "library")}), \
                    mock.patch.object(appsettings, "_config_size", lambda: 7):
                s = appsettings.backup_sizes()
        self.assertEqual((s["book"], s["studio"], s["settings"], s["everything"]), (1000, 300, 7, 1307))

    def test_levels_carry_their_defaults(self):
        got = appsettings.levels()
        fa = next(L for L in got["languages"] if L["code"] == "fa")
        self.assertTrue(fa["levels"] and all(x["key"].startswith("bk_lvl:fa:") and x["default"] for x in fa["levels"]))
        self.assertEqual(got["max"], 12)

    def test_the_hub_door_is_the_app_modes_only(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PARSEH_APP", None)
            appmode.reload()
            self.assertEqual(appsettings.hub_door(), "")
        with mock.patch.dict(os.environ, {"PARSEH_APP": "android", "PARSEH_APP_KEY": "k" * 40}):
            appmode.reload()
            try:
                with mock.patch.object(appsettings, "reminder", lambda: {"warn": True, "said": "Last backup 23 days ago"}), \
                        mock.patch.object(appsettings, "sync_line", lambda: ""):
                    door = appsettings.hub_door()
            finally:
                pass
        appmode.reload()
        self.assertIn('href="/m/settings/"', door)
        self.assertIn("app-warn", door)
        self.assertIn("Last backup 23 days ago", door)


class FirstPalette(unittest.TestCase):
    def test_initial_html_only_reads_and_a_preference_set_before_the_seed_wins(self):
        import prefs
        with tempfile.TemporaryDirectory() as d, mock.patch.object(prefs, "STORE", os.path.join(d, "prefs.json")):
            self.assertEqual(prefs.app_theme(), ("sepia", 0))
            self.assertFalse(os.path.exists(prefs.STORE), "HTML headers synchronously wrote a preference")
            # An explicit imported choice can itself have the oldest timestamp.
            prefs.set_settings({"parseh_theme": {"v": "auto", "at": 0}}, "From the computer")
            got = prefs.all_of(seed_app_theme=True)["settings"]["parseh_theme"]
            self.assertEqual((got["v"], got["at"], got["by"]), ("auto", 0, "From the computer"))
            self.assertEqual(prefs.app_theme(), ("auto", 0))

    @unittest.skipUnless(os.name == "posix", "open-file atomic replacements require POSIX")
    def test_html_uses_the_committed_palette_while_a_preferences_write_is_syncing(self):
        import prefs
        from concurrent.futures import ThreadPoolExecutor
        with tempfile.TemporaryDirectory() as d, ThreadPoolExecutor(max_workers=1) as reader:
            path = Path(d, "prefs.json")
            with mock.patch.object(prefs, "STORE", str(path)):
                prefs.set_settings({"parseh_theme": {"v": "dark", "at": 123}})
                self.assertEqual(prefs.app_theme(), ("dark", 123))
                # A writer holds this lock through the file and directory fsync.
                # The name points to the old complete file, then the new one.
                with prefs.LOCK:
                    self.assertEqual(reader.submit(prefs.app_theme).result(1), ("dark", 123))
                    before = path.stat()
                    updated = Path(d, "received.json")
                    updated.write_bytes(path.read_bytes().replace(b'"dark"', b'"auto"'))
                    os.utime(updated, ns=(before.st_atime_ns, before.st_mtime_ns))
                    os.replace(updated, path)
                    self.assertEqual(reader.submit(prefs.app_theme).result(1), ("auto", 123))
            with mock.patch.object(prefs, "STORE", str(Path(d, "other-install.json"))):
                self.assertEqual(prefs.app_theme(), ("sepia", 0))

    def test_an_immediate_edit_survives_the_first_page_and_its_preferences_request(self):
        from test_appmode import Booted, APP_ENV, KEY
        server = Booted(APP_ENV, network={"lan": False, "vpn": False})
        self.addCleanup(server.stop)
        response = server.ask("GET", "/", key=KEY)[2]
        self.assertIn("parseh_app_palette=sepia:0", response.getheader("Set-Cookie"))
        edit = {"settings": {"parseh_theme": {"v": "dark", "at": 123}}, "by": "Phone"}
        self.assertEqual(server.ask("POST", "/__prefs", edit, key=KEY)[0], 200)
        doc = json.loads(server.ask("GET", "/__prefs", key=KEY)[1])
        self.assertEqual(doc["settings"]["parseh_theme"], {"v": "dark", "at": 123, "by": "Phone"})
        response = server.ask("GET", "/", key=KEY)[2]
        self.assertIn("parseh_app_palette=dark:123", response.getheader("Set-Cookie"))

    def test_a_plain_http_first_visit_seeds_sepia_without_javascript(self):
        from test_appmode import Booted, APP_ENV, KEY
        server = Booted(APP_ENV, network={"lan": False, "vpn": False})
        self.addCleanup(server.stop)
        code, _, response = server.ask("GET", "/", key=KEY)
        self.assertEqual(code, 200)
        self.assertIn("parseh_app_palette=sepia:0", response.getheader("Set-Cookie"))
        path = server.tmp / "config" / "prefs.json"
        for _ in range(100):
            if path.is_file():
                got = json.loads(path.read_text())["settings"].get("parseh_theme")
                if got:
                    break
            time.sleep(.1)
        else:
            self.fail("the first HTTP visit never persisted its palette")
        self.assertEqual((got["v"], got["at"]), ("sepia", 0))


class TheRoutes(unittest.TestCase):
    """Through the real server in the app mode (tests/appmode_harness.py), and with it off."""

    @classmethod
    def setUpClass(cls):
        from test_appmode import Booted, APP_ENV, KEY
        cls.KEY = KEY
        cls.app = Booted(APP_ENV, network={"lan": False, "vpn": False})
        cls.off = Booted({"APPTEST_ARGS": "--http --local"}, network={"lan": False, "vpn": False})

    @classmethod
    def tearDownClass(cls):
        cls.app.stop()
        cls.off.stop()

    def test_the_app_mode_only(self):
        for path in ("/m/settings/", "/m/settings/backups/", "/m/settings/api/summary", "/m/settings/api/free"):
            self.assertEqual(self.app.ask("GET", path, key=self.KEY)[0], 200, path)
            self.assertEqual(self.off.ask("GET", path)[0], 404, path)
        self.assertEqual(self.app.ask("GET", "/m/settings/nowhere/", key=self.KEY)[0], 404)
        self.assertNotIn(b"app-settings-door", self.off.ask("GET", "/")[1])
        self.assertIn(b"app-settings-door", self.app.ask("GET", "/", key=self.KEY)[1])
        for f in ("/lib/appsettings.js", "/lib/appsettings.css", "/lib/appshelf.js", "/lib/appshelf.css"):
            self.assertEqual(self.app.ask("GET", f, key=self.KEY)[0], 200, f)

    def test_free_and_summary(self):
        code, data, _r = self.app.ask("GET", "/m/settings/api/free", key=self.KEY)
        self.assertGreater(json.loads(data)["free"], 0)
        code, data, _r = self.app.ask("GET", "/m/settings/api/summary", key=self.KEY)
        got = json.loads(data)
        self.assertTrue(got["ok"])
        self.assertIn("warn", got["backup"])
        # review lane I, H1: the page says ONE free number, the bridge's (which asks /free when the app has none);
        # the summary no longer carries the server's beside it
        self.assertNotIn("free", got)

    def test_the_sections_names(self):
        # review lane I, decision 9: Devices is "Your computers", Jobs is "Work sent to a computer"; the ids stay
        code, data, _r = self.app.ask("GET", "/m/settings/", key=self.KEY)
        page = data.decode("utf-8")
        self.assertIn('data-go="devices"><span class="as-rname">Your computers</span>', page)
        self.assertIn('data-go="jobs"><span class="as-rname">Work sent to a computer</span>', page)
        self.assertNotIn('>Devices<', page)
        self.assertNotIn('>Jobs<', page)

    def test_a_backup_looked_at_through_the_door(self):
        b = _inner({"a/b/deck.json": "{}"})
        code, data, _r = self.app.ask("POST", "/m/settings/api/backup-look?name=d.zip", b, key=self.KEY)
        got = json.loads(data)
        self.assertEqual((code, got["kind"], got["holds"]), (200, "decks", "1 deck"), got)
        code, data, _r = self.app.ask("POST", "/m/settings/api/backup-look", b"no zip", key=self.KEY)
        self.assertEqual(code, 400)


if __name__ == "__main__":
    unittest.main()
