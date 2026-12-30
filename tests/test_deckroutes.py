# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT tests/test_decktrash.py BORROWS: a handler that offers what both servers' handlers share, and a folder of decks, a library and
a clip tray of a test's own.  The decks' doors themselves: tests/smart/fn/exercises-routes.py."""
import json
import tempfile
import urllib.parse
import unittest
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

import savename            # noqa: E402
import deckroutes          # noqa: E402
import decks               # noqa: E402
import store               # noqa: E402

TEMPLATES = ROOT / "markdown" / "app" / "templates"

CHOICE = (":::exercise single-choice\nprompt: Which is **hello**?\n"
          "- [x] [سلام]{tl}\n- [ ] [خداحافظ]{tl}\n:::")
FLASH = ":::exercise flashcard\nfront: [گربه]{tl}\nback: cat\n:::"
PNG = b"\x89PNG\r\n\x1a\n" + b"pixels"

LESSON = """---
title: Lesson
target: fa
---

Intro.

:::exercise single-choice
prompt: Top question[^n1]
- [x] yes
- [ ] no
:::

> A box.
>
> :::exercise flashcard
> front: [گربه]{tl}
> back: cat
> front-image: images/cat.png
> :::

[^n1]: the first note
"""


class FakeHandler:
    """What deckroutes may use of a handler, recording the answer."""

    def __init__(self, query="", body=b"", spool=None):
        self.query = urllib.parse.parse_qs(query)
        self.raw = body
        if spool is not None:
            self._spool = spool
        self._head = False
        self.status = self.ctype = self.data = self.json = self.html = None
        self.extra = {}
        self.file = None

    def _body(self):
        return self.raw

    def _json_body(self):
        return json.loads(self.raw.decode("utf-8")) if self.raw else {}

    def send_bytes(self, data, ctype, code=200, extra=None):
        self.status, self.ctype, self.data, self.extra = code, ctype, data, dict(extra or {})

    def send_json(self, obj, code=200):
        # through the encoder, as a real answer would be: nothing unserialisable
        self.json = json.loads(json.dumps(obj, ensure_ascii=False))
        self.send_bytes(json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                        "application/json; charset=utf-8", code)

    def send_html(self, text, code=200):
        self.html = text
        self.send_bytes(text.encode("utf-8"), "text/html; charset=utf-8", code)

    def send_file(self, path, download_name=None, inline_type=None):
        path = Path(path)
        if not path.is_file():
            return self.send_json({"error": "not found"}, 404)
        self.file = path
        # a download is named as the real send_file names it (serve.py, server.py: savename.disposition)
        extra = {"Content-Disposition": savename.disposition(download_name)} if download_name else None
        self.send_bytes(path.read_bytes(), inline_type or "application/octet-stream", 200, extra)


def call(method, target, body=None, raw=None, spool=None):
    """Dispatch one request; `target` is the path under /exercises, with its query."""
    path, _, query = target.partition("?")
    if raw is None:
        raw = b"" if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    h = FakeHandler(query, raw, spool)
    deckroutes.dispatch(h, method, path)
    return h


class Base(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        root = Path(self.td.name)
        self.store_dir = root / "exercises"
        was_dir = decks.set_dir(self.store_dir)
        self.addCleanup(decks.set_dir, was_dir)
        was_lib = store.use_library(root / "library")
        self.addCleanup(store.use_library, was_lib)
        was_studio = deckroutes.STUDIO
        deckroutes.set_studio_base("/studio")
        self.addCleanup(deckroutes.set_studio_base, was_studio)
        was_shutdown = deckroutes._SHUTDOWN["fn"]
        self.addCleanup(deckroutes.set_shutdown, was_shutdown)
        self.tray = root / "clips"
        was_tray = decks.set_clips_dir(self.tray)
        self.addCleanup(decks.set_clips_dir, was_tray)

    def ok(self, h, code=200):
        self.assertEqual(code, h.status, h.json or h.html)
        self.assertTrue(h.json.get("ok"), h.json)
        return h.json

    def refused(self, h, code, conflict=None):
        self.assertEqual(code, h.status, h.json or (h.html or "")[:200])
        self.assertIsNotNone(h.json, "a refusal answers JSON")
        self.assertIs(False, h.json.get("ok"), h.json)
        self.assertTrue(h.json.get("error"), h.json)
        if conflict:
            self.assertEqual(conflict, h.json.get("conflict"))
        return h.json

    def deck(self, name="Greetings", lang="fa"):
        return self.ok(call("POST", "/api/decks", {"name": name, "lang": lang}), 201)["deck"]

    def item(self, deck, markdown=CHOICE, force=False):
        body = {"markdown": markdown}
        if force:
            body["force"] = True
        return self.ok(call("POST", "/api/decks/%s/items" % deck["path"], body), 201)["item"]
