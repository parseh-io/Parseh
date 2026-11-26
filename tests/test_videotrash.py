# SPDX-License-Identifier: GPL-3.0-or-later
"""A video's bin, put back from the device (a0.7.1, 3E; docs/app-ui.md, the owner's decision 8).

A video deleted on the device (its edit mode's ⋯, or the select mode on a channel's page) goes where a computer's
delete puts it, `videos/.trash/<id>-<stamp>/` (ytpages.trash_video), which now notes where it stood.
`GET /youtube/api/trash` lists the videos deleted in the last 30 days; `POST /youtube/api/trash/<name>/restore` puts
one back where it stood.  App mode only: with it off both answer 404.  The functions are driven directly, and the
doors through serve.py's Handler over real HTTP on a temporary root -- serve imported inside the test class and
dropped from sys.modules after it, so nothing it mounts reaches another test file."""
import datetime
import http.client
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT / "markdown" / "exlex", ROOT / "markdown" / "app", ROOT / "youtube" / "lib", ROOT / "lib", ROOT):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import appmode   # noqa: E402
import ytpages   # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "videos" / "persian" / "fA6bK2mQ8sT"
KEY = "k" * 43


class AppMode:
    def __init__(self, on):
        self.on = on

    def __enter__(self):
        self.saved = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("PARSEH_APP")}
        if self.on:
            os.environ.update({"PARSEH_APP": "android", "PARSEH_APP_KEY": KEY})
        appmode.reload()

    def __exit__(self, *a):
        for k in [k for k in os.environ if k.startswith("PARSEH_APP")]:
            del os.environ[k]
        os.environ.update(self.saved)
        appmode.reload()


class Tree(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.videos = Path(td.name) / "videos"
        self.home = self.videos / "persian" / FIX.name
        shutil.copytree(FIX, self.home)
        p = mock.patch.object(ytpages, "VIDEOS", str(self.videos))
        p.start()
        self.addCleanup(p.stop)

    def test_deleted_listed_then_put_back_where_it_stood(self):
        gone = ytpages.trash_video(str(self.home))
        self.assertFalse(self.home.exists())
        with open(os.path.join(gone, ".trashed-from"), encoding="utf-8") as f:
            self.assertEqual("persian/" + FIX.name, f.read())
        got = ytpages.list_trash()
        self.assertEqual(1, len(got))
        t = got[0]
        self.assertEqual((FIX.name, "persian", "fa", False), (t["id"], t["folder"], t["lang"], t["taken"]))
        self.assertTrue(t["title"])
        back = ytpages.restore_trash(t["name"])
        self.assertEqual("persian/" + FIX.name, back["dir"])
        self.assertTrue((self.home / "annotations.json").is_file())
        self.assertFalse((self.home / ".trashed-from").exists(), "the note goes with the bin")
        self.assertEqual([], ytpages.list_trash())

    def test_an_old_bin_without_its_note_comes_back_by_its_language(self):
        gone = ytpages.trash_video(str(self.home))
        os.unlink(os.path.join(gone, ".trashed-from"))
        ytpages.restore_trash(ytpages.list_trash()[0]["name"])
        self.assertTrue((self.home / "video.json").is_file())

    def test_taken_is_refused_in_words(self):
        ytpages.trash_video(str(self.home))
        shutil.copytree(FIX, self.home)
        t = ytpages.list_trash()[0]
        self.assertTrue(t["taken"])
        with self.assertRaises(ytpages.TrashError) as e:
            ytpages.restore_trash(t["name"])
        self.assertIn("same id", str(e.exception))

    def test_older_than_thirty_days_and_unknown_names_not_offered(self):
        ytpages.trash_video(str(self.home))
        later = datetime.datetime.now() + datetime.timedelta(days=31)
        self.assertEqual([], ytpages.list_trash(now=later))
        name = os.listdir(self.videos / ".trash")[0]
        with self.assertRaises(ytpages.TrashError):
            ytpages.restore_trash(name, now=later)
        for bad in ("../x-20260101-000000", "nothing-here", None, 3):
            with self.assertRaises(ytpages.TrashError):
                ytpages.restore_trash(bad)


class Doors(unittest.TestCase):
    """The two doors through serve.py's Handler, the app mode off and on."""

    @classmethod
    def setUpClass(cls):
        had = "serve" in sys.modules
        import serve
        cls.serve, cls.had = serve, had
        cls._td = tempfile.TemporaryDirectory()
        cls.root = Path(cls._td.name)
        cls.videos = cls.root / "youtube" / "videos"
        cls.videos.mkdir(parents=True)
        cls.patches = [mock.patch.object(serve, "ROOT", str(cls.root)),
                       mock.patch.object(serve._AtRoot, "directory", str(cls.root)),
                       mock.patch.object(ytpages, "VIDEOS", str(cls.videos)),
                       mock.patch.object(serve.Handler, "log_request", lambda *a, **k: None)]
        for p in cls.patches:
            p.start()
        cls.srv = serve.Server(("127.0.0.1", 0), serve.Handler)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        for p in reversed(cls.patches):
            p.stop()
        cls._td.cleanup()
        if not cls.had:
            sys.modules.pop("serve", None)

    def http(self, method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        headers = {"Cookie": "parseh_app_key=" + KEY}
        if body is not None:
            body = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        c.request(method, path, body, headers)
        r = c.getresponse()
        raw = r.read()
        c.close()
        try:
            return r.status, json.loads(raw.decode("utf-8"))
        except ValueError:
            return r.status, raw

    def setUp(self):
        shutil.rmtree(self.videos, ignore_errors=True)
        self.home = self.videos / "persian" / FIX.name
        shutil.copytree(FIX, self.home)

    def test_off_answers_404_and_writes_nothing(self):
        with AppMode(False):
            ytpages.trash_video(str(self.home))
            self.assertEqual(404, self.http("GET", "/youtube/api/trash")[0])
            name = os.listdir(self.videos / ".trash")[0]
            self.assertEqual(404, self.http("POST", "/youtube/api/trash/%s/restore" % name, {})[0])
        self.assertEqual(1, len(os.listdir(self.videos / ".trash")))
        self.assertFalse(self.home.exists())

    def test_deleted_through_its_door_listed_and_put_back(self):
        with AppMode(True):
            st, j = self.http("POST", "/youtube/api/delete", {"video": FIX.name})
            self.assertEqual((200, True), (st, j["ok"]), j)
            st, j = self.http("GET", "/youtube/api/trash")
            self.assertEqual(200, st, j)
            self.assertEqual(30, j["days"])
            self.assertEqual([FIX.name], [v["id"] for v in j["videos"]])
            st, j = self.http("POST", "/youtube/api/trash/%s/restore" % j["videos"][0]["name"], {})
            self.assertEqual((200, True), (st, j["ok"]), j)
            self.assertTrue((self.home / "annotations.json").is_file())
            st, j = self.http("POST", "/youtube/api/trash/nothing-20260101-000000/restore", {})
            self.assertEqual(409, st, j)
            self.assertEqual(404, self.http("POST", "/youtube/api/trash/..%2Fx/restore", {})[0])
            self.assertEqual(405, self.http("POST", "/youtube/api/trash", {})[0])


if __name__ == "__main__":
    unittest.main()
