# SPDX-License-Identifier: GPL-3.0-or-later
"""DRAFTS KEPT ON THE SERVER (lib/drafts.py, a0.7.1 the device kit; docs/app-ui.md "6. The kit, as built").

    python3 -m unittest tests/test_drafts.py

  * the store: kept, read, dropped; a key and a size refused; the oldest go past MAX_DRAFTS;
  * DRAFTS NEVER SYNC: with drafts written into a tree's config/, lib/syncunits.py's walk finds no unit for the
    file, units_for() finds none, and is_synced_path() says no -- so lib/synclog.py never records it;
  * the door /__drafts/<key> through the real server: GET, PUT, DELETE in the app mode, behind the launch key;
    with the mode off there is no such door (404) and nothing is written; the samples page /m/__kit/ likewise.
Nothing here writes the checkout's config/: the store is pointed at a temporary tree.
"""
import json
import os
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for p in ("lib", "tests"):
    sys.path.insert(0, str(ROOT / p))
import drafts          # noqa: E402
import syncunits       # noqa: E402


class TheStore(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        p = mock.patch.object(drafts, "STORE", os.path.join(self.td.name, "config", "drafts.json"))
        p.start()
        self.addCleanup(p.stop)

    def test_kept_read_and_dropped(self):
        self.assertIsNone(drafts.get("kit:a"))
        at = drafts.put("kit:a", {"text": "سلام‌دنیا", "sel": [1, 3]})
        got = drafts.get("kit:a")
        self.assertEqual(got["value"], {"text": "سلام‌دنیا", "sel": [1, 3]})     # the ZWNJ kept
        self.assertEqual(got["at"], at)
        self.assertEqual([d["key"] for d in drafts.keys()], ["kit:a"])
        self.assertTrue(drafts.drop("kit:a"))
        self.assertFalse(drafts.drop("kit:a"))
        self.assertIsNone(drafts.get("kit:a"))

    def test_keys_and_sizes_refused(self):
        for bad in ("", " a", "a ", "x" * 201, "a\nb", "a\x00"):
            with self.assertRaises(ValueError, msg=repr(bad)):
                drafts.put(bad, 1)
        with mock.patch.object(drafts, "MAX_VALUE", 100):
            with self.assertRaises(ValueError):
                drafts.put("big", "x" * 200)
        self.assertFalse(os.path.exists(drafts.STORE))

    def test_the_oldest_go(self):
        with mock.patch.object(drafts, "MAX_DRAFTS", 3):
            for k in "abcde":
                drafts.put(k, k)
        self.assertEqual(sorted(d["key"] for d in drafts.keys()), ["c", "d", "e"])

    def test_a_damaged_file_is_an_empty_store(self):
        os.makedirs(os.path.dirname(drafts.STORE))
        Path(drafts.STORE).write_text("{not json", encoding="utf-8")
        self.assertIsNone(drafts.get("a"))
        drafts.put("a", 1)
        self.assertEqual(drafts.get("a")["value"], 1)


class DraftsNeverSync(unittest.TestCase):
    """A tree with a shelf, prefs and drafts in its config/: the drafts are no unit and no synced path."""

    def test_the_walk_never_sees_them(self):
        import prefs
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        tree = Path(td.name)
        cfg = tree / "config"
        cfg.mkdir()
        shelves = {}
        for name in ("books", "videos", "library", "exercises", "clips", "anki"):
            (tree / name).mkdir()
            shelves[name] = str(tree / name)
        old = dict(syncunits.SHELVES)
        self.addCleanup(lambda: (syncunits.SHELVES.clear(), syncunits.SHELVES.update(old)))
        try:
            syncunits.configure(**shelves)
        except TypeError:
            syncunits.SHELVES.update(shelves)
        patches = [mock.patch.object(prefs, "STORE", str(cfg / "prefs.json")),
                   mock.patch.object(drafts, "STORE", str(cfg / "drafts.json"))]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        prefs.set_settings({"parseh_theme": {"v": "dark"}}, "test")
        drafts.put("kit:draft", {"text": "a draft nobody else may see"})
        units = list(syncunits.walk())
        self.assertTrue(units, "the walk found nothing at all: it would pass for the wrong reason")
        wheres = [os.path.abspath(str(getattr(u, "where", ""))) for u in units]
        self.assertIn(os.path.abspath(prefs.STORE), wheres, "prefs.json is a unit: the walk does look in config/")
        self.assertNotIn(os.path.abspath(drafts.STORE), wheres)
        self.assertEqual(syncunits.units_for(drafts.STORE), [])
        self.assertFalse(syncunits.is_synced_path(drafts.STORE))
        self.assertNotIn("drafts.json", syncunits.config_files())


class TheDoor(unittest.TestCase):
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

    def ask(self, srv, method, key, body=None, with_key=True):
        path = "/__drafts" + ("/" + urllib.parse.quote(key, safe="") if key is not None else "")
        code, data, _r = srv.ask(method, path, body, key=self.KEY if with_key else None)
        try:
            return code, json.loads(data.decode("utf-8"))
        except ValueError:
            return code, data

    def test_put_get_delete_in_the_app_mode(self):
        key = "kit:door/سلام"
        code, got = self.ask(self.app, "GET", key)
        self.assertEqual((code, got["draft"]), (200, None))
        code, got = self.ask(self.app, "PUT", key, {"value": {"text": "نوشته"}})
        self.assertEqual(code, 200, got)
        code, got = self.ask(self.app, "GET", key)
        self.assertEqual(got["draft"]["value"], {"text": "نوشته"})
        self.assertIn("now", got)
        stored = json.loads((self.app.tmp / "config" / "drafts.json").read_text(encoding="utf-8"))
        self.assertIn(key, stored["drafts"], "the store is the tree's config/, never the checkout's")
        code, got = self.ask(self.app, "GET", None)
        self.assertIn(key, [d["key"] for d in got["drafts"]])
        self.assertEqual(self.ask(self.app, "PUT", key, {"nothing": 1})[0], 400)
        self.assertEqual(self.ask(self.app, "POST", key, {"value": 1})[0], 405)
        code, got = self.ask(self.app, "DELETE", key)
        self.assertEqual((code, got["removed"]), (200, True))
        self.assertIsNone(self.ask(self.app, "GET", key)[1]["draft"])

    def test_behind_the_launch_key(self):
        code, data = self.ask(self.app, "PUT", "kit:x", {"value": 1}, with_key=False)
        self.assertEqual(code, 403)

    def test_no_door_with_the_mode_off(self):
        for method, body in (("GET", None), ("PUT", {"value": 1}), ("DELETE", None)):
            code, _ = self.off.ask(method, "/__drafts/kit:x", body)[:2]
            self.assertEqual(code, 404, method)
        self.assertFalse((self.off.tmp / "config" / "drafts.json").exists())

    def test_the_samples_page_is_the_app_modes_only(self):
        code, data, _r = self.app.ask("GET", "/m/__kit/", key=self.KEY)
        self.assertEqual(code, 200)
        self.assertIn(b"/lib/devkit.js", data)
        self.assertEqual(self.off.ask("GET", "/m/__kit/")[0], 404)
        for f in ("/lib/devkit.js", "/lib/devkit.css", "/lib/appbar.js", "/lib/appbar.css"):
            self.assertEqual(self.app.ask("GET", f, key=self.KEY)[0], 200, f)

    def test_the_app_bar_is_written_in_the_app_mode_only(self):
        """The review's lane C: lib/appbar.js and .css are written beside the kit, by parseh.js and by the studio's
        MODE_SCRIPT, and only where the app mode is: with it off nothing is asked for."""
        sys.path.insert(0, str(ROOT / "markdown" / "app"))
        import deckroutes
        ms = deckroutes.MODE_SCRIPT
        cond = ms.index("if(a){")
        for f in ("/lib/appbar.css", "/lib/appbar.js"):
            self.assertGreater(ms.index(f), cond, f + ": written inside the app mode's branch only")
        js = (ROOT / "lib" / "parseh.js").read_text(encoding="utf-8")
        kit = js[js.index("AND THE DEVICE KIT, IN THE APP MODE ONLY"):]
        kit = kit[:kit.index("})();")]
        self.assertIn("hasAttribute('data-app')", kit)
        self.assertIn("appbar.js", kit)
        bar = (ROOT / "lib" / "appbar.js").read_text(encoding="utf-8")
        self.assertIn("if (!root.getAttribute('data-app')", bar, "appbar.js does nothing with the mode off")


if __name__ == "__main__":
    unittest.main()
