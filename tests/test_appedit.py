# SPDX-License-Identifier: GPL-3.0-or-later
"""The studio editor's page in the app mode (a0.7.1, 3D; docs/app-ui.md "The editor (3D)").

    python3 -m unittest tests/test_appedit.py

  * with the app mode OFF the editor page is a0.7.0's: no kit, no device layout, no placeholder left in it;
  * in the app mode it carries the mode's head (<html data-app>, the kit) and the device layout's two files, once each;
  * the address is a page of the app: a document's editor and a note's beside a book or a video (lib/appframe.py),
    and /studio/new is not (a document is made first on a device).
(The page itself, driven by touch in the five forms: tests/app_editor.mjs.)
"""
import os
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for p in ("markdown/exlex", "markdown/app", "lib", "youtube/lib", "."):
    if str(ROOT / p) not in sys.path:
        sys.path.insert(0, str(ROOT / p))

import appmode   # noqa: E402
import appframe  # noqa: E402
import store     # noqa: E402

# The studio's server is imported while this module's tests run, never when the tests are collected, and forgotten
# after them: importing it mounts the decks (deckroutes' base, its shutdown), which test_deckroutes and
# test_openfile_server expect to be done by their own import of it.
_HAD_SERVER = "server" in sys.modules


def tearDownModule():
    if not _HAD_SERVER:
        sys.modules.pop("server", None)


APP_ENV = {"PARSEH_APP": "android", "PARSEH_APP_KEY": "k" * 40, "PARSEH_APP_DEVICE": "test-device-1"}


class Fake:
    def __init__(self):
        self.query = urllib.parse.parse_qs("")
        self.sent = None

    def send_html(self, text, code=200):
        self.sent = (code, text)


class EditPage(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        was = store.use_library(Path(td.name))
        self.addCleanup(store.use_library, was)
        self.id = store.create("---\ntitle: A lesson\nlang: en\ntarget: fa\n---\n\n# A lesson\n\n[کتاب]{tl}\n")["id"]

    def page(self):
        h = Fake()
        import server
        server.page_edit(h, self.id)
        self.assertEqual(h.sent[0], 200)
        return h.sent[1]

    def test_off_is_the_computers_page(self):
        appmode.reload({})
        html = self.page()
        for gone in ('/static/appedit.js"', '/static/appedit.css"', '/lib/devkit.js', "setAttribute('data-app'", "{{APP_EDIT"):
            self.assertNotIn(gone, html, gone)
        self.assertIn('id="btn-save"', html)

    def test_on_carries_the_kit_and_the_device_layout(self):
        with mock.patch.dict(os.environ, APP_ENV):
            appmode.reload()
            try:
                html = self.page()
            finally:
                pass
        appmode.reload()
        self.assertEqual(html.count("/static/appedit.js"), 1)
        self.assertEqual(html.count("/static/appedit.css"), 1)
        self.assertIn("/lib/devkit.js", html)
        self.assertIn("setAttribute('data-app'", html)
        self.assertNotIn("{{APP_EDIT", html)
        # the kit and data-app before the page's own scripts: the form on <html> before the first paint
        self.assertLess(html.index("/lib/devkit.js"), html.index("/static/editor.js"))
        self.assertLess(html.index("/static/editor.js"), html.index("/static/appedit.js"))

    def test_the_addresses_are_pages_of_the_app(self):
        for path in ("/studio/doc/a-lesson/edit", "/books/persian/mini-fa/notes/doc/n1/edit",
                     "/youtube/v/abc/notes/doc/n1/edit"):
            self.assertTrue(appframe.allowed(path), path)
        for path in ("/studio/new", "/studio/doc/a/edit/x", "/books/persian/mini-fa/notes/doc/n1/edit/"):
            self.assertFalse(appframe.allowed(path), path)


if __name__ == "__main__":
    unittest.main()
