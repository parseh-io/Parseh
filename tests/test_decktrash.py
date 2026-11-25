# SPDX-License-Identifier: GPL-3.0-or-later
"""A deck's bin, put back from the device (a0.7.1, 3C; docs/app-ui.md, the owner's decision 8).

`GET /exercises/api/trash` lists the decks deleted in the last 30 days; `POST /exercises/api/trash/<name>/restore`
puts one back (under the next free slug when its place is taken).  App mode only: with it off both answer 404, as
any unknown endpoint does.  Driven through deckroutes.dispatch with tests/test_deckroutes.py's fake handler, in a
temporary exercises/ root."""
import os
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import test_deckroutes as T          # its sys.path, its fake handler, its Base (a temporary exercises/ root)
from test_deckroutes import call, CHOICE

import appmode                        # noqa: E402
import decks                          # noqa: E402


class AppMode:
    """The app mode on for one test, off again after it."""

    def __init__(self, on):
        self.on = on

    def __enter__(self):
        self.saved = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("PARSEH_APP")}
        if self.on:
            os.environ.update({"PARSEH_APP": "android", "PARSEH_APP_KEY": "k" * 43})
        appmode.reload()

    def __exit__(self, *a):
        for k in [k for k in os.environ if k.startswith("PARSEH_APP")]:
            del os.environ[k]
        os.environ.update(self.saved)
        appmode.reload()


class Bin(T.Base):
    def made(self, name="Greetings"):
        d = self.deck(name)
        self.item(d)
        self.item(d, ":::exercise flashcard\nfront: [گربه]{tl}\nback: cat\n:::")
        return d

    def test_off_answers_404_and_writes_nothing(self):
        d = self.made()
        self.ok(call("DELETE", "/api/decks/%s" % d["path"]))
        with AppMode(False):
            self.refused(call("GET", "/api/trash"), 404)
            name = os.listdir(self.store_dir / ".trash")[0]
            self.refused(call("POST", "/api/trash/%s/restore" % name), 404)
        self.assertEqual(1, len(os.listdir(self.store_dir / ".trash")))

    def test_listed_then_put_back_whole(self):
        d = self.made()
        self.ok(call("DELETE", "/api/decks/%s" % d["path"]))
        self.assertFalse((self.store_dir / d["path"]).exists())
        with AppMode(True):
            got = self.ok(call("GET", "/api/trash"))
            self.assertEqual(30, got["days"])
            self.assertEqual(1, len(got["decks"]))
            t = got["decks"][0]
            self.assertEqual(("Greetings", d["folder"], d["slug"], 2, False),
                             (t["deck"], t["folder"], t["slug"], t["exercises"], t["taken"]))
            back = self.ok(call("POST", "/api/trash/%s/restore" % t["name"]))["deck"]
            self.assertEqual((d["id"], d["path"]), (back["id"], back["path"]))
            self.assertEqual(2, back["counts"]["total"])
            self.assertEqual([], self.ok(call("GET", "/api/trash"))["decks"])
            # the deck is a deck again: its page's API answers
            self.assertEqual(2, len(self.ok(call("GET", "/api/decks/%s" % d["path"]))["items"]))

    def test_place_taken_comes_back_beside_it(self):
        d = self.made()
        self.ok(call("DELETE", "/api/decks/%s" % d["path"]))
        again = self.deck("Greetings")                    # a new deck of the same name, the same slug
        self.assertEqual(d["path"], again["path"])
        with AppMode(True):
            t = self.ok(call("GET", "/api/trash"))["decks"][0]
            self.assertTrue(t["taken"])
            back = self.ok(call("POST", "/api/trash/%s/restore" % t["name"]))["deck"]
            self.assertEqual(d["slug"] + "-2", back["slug"])
            self.assertEqual(d["id"], back["id"])
        self.assertTrue((self.store_dir / d["path"]).is_dir())

    def test_older_than_thirty_days_not_offered(self):
        d = self.made()
        self.ok(call("DELETE", "/api/decks/%s" % d["path"]))
        name = os.listdir(self.store_dir / ".trash")[0]
        later = datetime.now() + timedelta(days=31)
        self.assertEqual([], decks.list_trash(now=later))
        with self.assertRaises(decks.NotFound):
            decks.restore_trash(name, now=later)
        self.assertEqual(1, len(decks.list_trash(now=datetime.now() + timedelta(days=29))))

    def test_names_that_are_not_in_the_bin_refused(self):
        with AppMode(True):
            self.refused(call("POST", "/api/trash/fa--nothing--20260101-000000/restore"), 404)
            # not a bin name at all: no route
            self.refused(call("POST", "/api/trash/..%2F..%2Fetc/restore"), 404)
        (self.store_dir / ".trash" / "fa--x--20261125-000000").mkdir(parents=True)   # no deck.json: not offered
        self.assertEqual([], decks.list_trash())


if __name__ == "__main__":
    unittest.main()
