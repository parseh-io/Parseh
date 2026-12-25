# SPDX-License-Identifier: GPL-3.0-or-later
"""The app mode's frame, the server's side and the lists (a0.7.1, lane 2B; lib/appframe.py, lib/appbridge.js).

    python3 -m unittest tests/test_appframe.py

  * ONE LIST OF WHERE A PAGE MAY BE: lib/appbridge.js's PAGES and lib/appframe.py's PAGES are the same strings,
    and every page lib/parseh.js's MOBILE_PAGES routes (bar /m/kept/, not in the app) is allowed by them;
  * the gate: nothing with the mode off; in the app mode a browser page by address goes to its mobile version
    or to "not on this device", the keep layer's pages and the install door to the hub, a file or a page's own
    fetch is left alone;
  * the far end named: no partner -> what the device cannot do; one computer -> its name, in the cookie too;
    a partner that only calls (another device) is not a computer;
  * no Browser | Mobile switch rendered in the app mode, and the same switch as before with it off.
  (The pages themselves, driven in the four forms: tests/app_frame.mjs.)
"""
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for p in ("markdown/exlex", "markdown/app", "lib", "youtube/lib", "."):
    sys.path.insert(0, str(ROOT / p))

import appmode                                                 # noqa: E402
import appframe                                                # noqa: E402

APP_ENV = {"PARSEH_APP": "android", "PARSEH_APP_KEY": "k" * 40, "PARSEH_APP_DEVICE": "test-device-1"}


class AppOn:
    def __enter__(self):
        self.p = mock.patch.dict(os.environ, APP_ENV)
        self.p.start()
        appmode.reload()
        return self

    def __exit__(self, *a):
        self.p.stop()
        appmode.reload()


class Lists(unittest.TestCase):
    def test_bridge_and_server_hold_one_list(self):
        js = (ROOT / "lib/appbridge.js").read_text(encoding="utf-8")
        block = js[js.index("var PAGES = ["):js.index("].map(function (s) { return new RegExp(s); });")]
        strings = [s.replace("\\\\", "\\") for s in re.findall(r"'([^']*)'", block)]
        self.assertEqual(strings, appframe.PAGES)

    def test_every_mobile_page_is_allowed(self):
        js = (ROOT / "lib/parseh.js").read_text(encoding="utf-8")
        block = js[js.index("var MOBILE_PAGES = ["):js.index("function modeCookie()")]
        matches = re.findall(r"match: /(.*?)/, to:", block)
        self.assertGreaterEqual(len(matches), 10, "MOBILE_PAGES read")
        # a path each entry matches, written out, so the test sees what a person would follow
        samples = ["/", "/index.html", "/books/", "/books/persian/mini-fa/reader/", "/books/a/b/c/reader/index.html",
                   "/exercises/", "/exercises/deck/english/x/study", "/words/", "/words/it-en/study", "/dictionary/", "/dictionary/fa/e/fa.wiktionary:1", "/texts/", "/texts/persian/0a1b2c3d4e5f/", "/youtube/", "/youtube/c/chan/",
                   "/youtube/v/abc/", "/studio/", "/studio/doc/doc-1", "/licences/", "/later/",
                   "/m/settings/", "/m/settings/backups/",
                   "/m/books/add/", "/m/books/add/recording/", "/m/docs/add/", "/m/decks/add/",
                   "/studio/doc/doc-1/edit", "/books/persian/mini-fa/notes/doc/n-1/edit",
                   "/youtube/v/abc/notes/doc/n-1/edit"]
        rxs = [re.compile(m.replace("\\/", "/")) for m in matches]
        for m, rx in zip(matches, rxs):
            if "kept" in m:
                continue
            hit = [s for s in samples if rx.match(s)]
            self.assertTrue(hit, "no sample for MOBILE_PAGES " + m)
            for s in hit:
                self.assertTrue(appframe.allowed(s), s + " (MOBILE_PAGES " + m + ") is a page of the app")
        for s in ("/m/books/", "/m/videos/", "/m/videos/chan/", "/m/settings/", "/m/settings/devices/",
                  "/guide/", "/guide/site/x.html",
                  "/lib/parseh.js", "/licences/LICENSE", "/books/persian/x/book.pdf", "/studio/api/docs",
                  "/m/books/add/", "/m/books/add/recording/", "/m/videos/add/", "/m/docs/add/", "/m/decks/add/",
                  "/studio/prompt",
                  # the editor in the app mode (3D): a document's, a note's in a book's or a video's seams
                  "/studio/doc/x/edit", "/books/persian/x/notes/doc/n1/edit", "/books/x/notes/doc/n1/edit",
                  "/youtube/v/abc/notes/doc/n1/edit"):
            self.assertTrue(appframe.allowed(s), s)
        for s in ("/settings/", "/settings/devices/", "/clips/", "/anki/sync/", "/studio/new",
                  "/studio/doc/x/edit/", "/studio/doc/x/y/edit", "/books/a/b/c/notes/doc/n/edit", "/m/kept/", "/m/install/", "/books/persian/x/",
                  "/m/docs/add/x/", "/m/videos/add/recording/", "/studio/prompt/x"):
            self.assertFalse(appframe.allowed(s), s)


    def test_the_words_door_is_a_mobile_page(self):
        # S4 "Android and the app mode": the Words door is added to appframe's PAGES and to parseh.js's MOBILE_PAGES.
        # A link to a Words page followed in the mobile mode (route()) must stay on that page, which carries both
        # layouts: an entry of MOBILE_PAGES matches it and leads to itself (the first match wins, as in route()).
        js = (ROOT / "lib/parseh.js").read_text(encoding="utf-8")
        block = js[js.index("var MOBILE_PAGES = ["):js.index("function modeCookie()")]
        entries = [(re.compile(m.replace("\\/", "/")), to)
                   for m, to in re.findall(r"\{ match: /(.*?)/, to: '([^']*)' \}", block)]
        self.assertGreaterEqual(len(entries), 10, "MOBILE_PAGES read")

        def route(path):
            for rx, to in entries:
                if rx.match(path):
                    return rx.sub(lambda m: re.sub(r"\$(\d)", lambda d: m.group(int(d.group(1))) or "", to), path)
            return None
        for p in ("/words/", "/words/it-en/", "/words/it-en/study", "/words/fa-en/word/%D8%B3%DA%AF"):
            self.assertEqual(route(p), p, p + " is routed as a Words page in the mobile mode")
            self.assertTrue(appframe.allowed(p), p)


class Gate(unittest.TestCase):
    def test_off_nothing(self):
        appmode.reload({})
        for p in ("/settings/", "/m/install/", "/books/"):
            self.assertIsNone(appframe.gate(p, "document"))
        self.assertEqual(appframe.cookie_headers(), [])
        self.assertEqual(appframe.partner(), "")

    def test_on(self):
        with AppOn():
            self.assertEqual(appframe.gate("/books/", "document"), ("redirect", "/m/books/"))
            self.assertEqual(appframe.gate("/youtube/c/chan/", "document"), ("redirect", "/m/videos/chan/"))
            for p in ("/m/install/", "/m/kept/", "/m/offline/"):
                self.assertEqual(appframe.gate(p, "document"), ("redirect", "/"))
                self.assertEqual(appframe.gate(p, None), ("redirect", "/"), "whoever asks")
            self.assertEqual(appframe.gate("/settings/", "document"), ("absent", None))
            self.assertIsNone(appframe.gate("/settings/", "empty"), "a page's own fetch is left alone")
            self.assertIsNone(appframe.gate("/settings/", None))
            for p in ("/", "/m/books/", "/later/", "/guide/", "/lib/x.js", "/studio/doc/d1"):
                self.assertIsNone(appframe.gate(p, "document"), p)
            page = appframe.absent_page("/settings/<x>")
            self.assertIn("data-app-absent", page)
            self.assertIn("&lt;x&gt;", page)
            self.assertNotIn("computer", page)
            # review mend P8: no bar of its own (the brand link, 24 px): lib/appbar.js draws the app's one bar on it
            self.assertIn("data-app-absent>", page)
            self.assertNotIn("m-brand", page)


class FarEnd(unittest.TestCase):
    def setUp(self):
        import syncpeer
        self.syncpeer = syncpeer
        self.tmp = tempfile.mkdtemp(dir=os.path.expanduser("~/.cache/parseh-tests-tmp")
                                    if os.path.isdir(os.path.expanduser("~/.cache/parseh-tests-tmp")) else None)
        self.old = syncpeer.STORE
        syncpeer.STORE = os.path.join(self.tmp, "peers.json")

    def tearDown(self):
        self.syncpeer.STORE = self.old
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, partners):
        with open(self.syncpeer.STORE, "w", encoding="utf-8") as f:
            json.dump({"format": self.syncpeer.FORMAT, "partners": partners}, f)

    def test_words(self):
        with AppOn():
            self.assertEqual(appframe.partner(), "")
            self.assertIn("does not have", appframe.elsewhere("pdf"))
            self.assertNotIn("computer", appframe.elsewhere("pdf"))
            self.assertEqual(appframe.offline(), "no paired computer can be reached")
            self.assertTrue(appframe.cookie_headers()[0].startswith("parseh_app_far=;"))
            self.write({"p1": {"name": "Bruno’s desk"}, "p2": {"name": "A tablet", "device": {"calls_only": True}}})
            self.assertEqual(appframe.partner(), "Bruno’s desk", "a device that only calls is not a computer")
            self.assertEqual(appframe.elsewhere("pdf"), "made on Bruno’s desk")
            self.assertEqual(appframe.cookie_headers(), ["parseh_app_far=Bruno%E2%80%99s%20desk; Path=/; SameSite=Strict"])
            self.write({"p1": {"name": "One"}, "p3": {"name": "Two"}})
            self.assertEqual(appframe.partner(), "a paired computer")


class Switch(unittest.TestCase):
    def test_no_switch_in_the_app(self):
        import mobile
        import deckroutes
        appmode.reload({})
        self.assertIn("data-parseh-mode", mobile.mode_switch())
        with AppOn():
            self.assertEqual(mobile.mode_switch(), "")
            html = deckroutes.render_template("decks.html", {})
            self.assertNotIn("data-parseh-mode=", html)
            self.assertIn("parseh_app=", html, "the head script reads the app's cookie first")
            self.assertIn("/lib/appbridge.js", html)


if __name__ == "__main__":
    unittest.main()
