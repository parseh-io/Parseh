# SPDX-License-Identifier: GPL-3.0-or-later
"""The channel's name, linked to the channel on YouTube (a0.8.3, yt-channel-link).

    python3 -B -m unittest tests.test_channel_url

  * oEmbed's author_url is kept only as https on www.youtube.com, and only then written (`channel_url`);
  * a video added (the LLM's answer, and "start it empty") keeps it in video.json;
  * edit_meta, a bundle round trip and a sync round trip keep it;
  * the door links the header's credit when it is known, and shows the name alone when it is not, or for a film
    of this machine;
  * a video added before the field asks YouTube once per run, in the background: the page never waits for it,
    a failure says nothing, and a second visit asks nothing.
"""
import http.client
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT / "markdown" / "app", ROOT / "youtube" / "lib", ROOT / "lib", ROOT):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bundle     # noqa: E402
import draft      # noqa: E402
import ytpages    # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "videos"
YT_FIXTURE = FIX / "english" / "eN5wX7zA9bC"
CHAN = "https://www.youtube.com/@SomeChannel"


def video_json(d):
    with open(os.path.join(str(d), "video.json"), encoding="utf-8") as f:
        return json.load(f)


def write_json(d, meta):
    with open(os.path.join(str(d), "video.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
        f.write("\n")


def handler(body):
    class H(object):
        query = {}

        def __init__(self):
            self._raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.status = self.sent = None

        def send_json(self, obj, code=200):
            self.status, self.sent = code, obj
    return H()


class Accepted(unittest.TestCase):
    def test_only_https_on_www_youtube_com(self):
        for good in (CHAN, "https://www.youtube.com/channel/UC0123456789", "https://www.youtube.com:443/@a"):
            self.assertEqual(ytpages.channel_url_ok(good), good)
        for bad in ("http://www.youtube.com/@a", "https://youtube.com/@a", "https://m.youtube.com/@a",
                    "https://www.youtube.com.example.org/@a", "https://u:p@www.youtube.com/@a",
                    "https://www.youtube.com:8443/@a", "https://www.youtube.com/@a b", "javascript:alert(1)",
                    "//www.youtube.com/@a", "", None, 7, ["https://www.youtube.com/@a"]):
            self.assertEqual(ytpages.channel_url_ok(bad), "", bad)

    def oembed(self, body):
        def urlopen(url, timeout=None):
            return io.BytesIO(json.dumps(body).encode("utf-8"))
        with mock.patch("urllib.request.urlopen", urlopen):
            return ytpages.oembed_why("abcdefghijk")

    def test_oembed_returns_it_only_when_it_is_youtubes(self):
        got, why = self.oembed({"title": "T", "author_name": "C", "author_url": CHAN})
        self.assertEqual((got, why), ({"title": "T", "channel": "C", "channel_url": CHAN}, ""))
        got, _ = self.oembed({"title": "T", "author_name": "C", "author_url": "https://evil.example/@C"})
        self.assertEqual(got, {"title": "T", "channel": "C"}, "dropped, not written empty")
        got, _ = self.oembed({"title": "T", "author_name": "C"})
        self.assertNotIn("channel_url", got)


class Stored(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.td = td.name
        self.videos = os.path.join(self.td, "videos")
        os.makedirs(self.videos)
        p = mock.patch.object(ytpages, "VIDEOS", self.videos)
        p.start()
        self.addCleanup(p.stop)

    def add(self, fetched):
        top = FIX / "persian"
        d = top / sorted(os.listdir(top))[0]
        transcript = (d / "transcript.txt").read_text(encoding="utf-8")
        parts = json.loads((d / "parts" / "01.json").read_text(encoding="utf-8"))
        answer = "```json\n%s\n```" % json.dumps(
            {"video": {"level": "beginner", "channel_url": "https://evil.example/"},
             "captions": [{"i": i, "start": p["start"], "chunks": p["chunks"]} for i, p in enumerate(parts)]},
            ensure_ascii=False)
        h = handler({"url": d.name, "lang": "fa", "gloss": "en", "transcript": transcript, "answer": answer,
                     "replace": True})
        with mock.patch.object(ytpages, "oembed", lambda vid: dict(fetched)):
            ytpages.api_add(h)
        self.assertEqual((h.status, h.sent.get("ok")), (200, True), h.sent)
        return Path(self.videos, "persian", d.name)

    def test_added_with_it_and_without_it(self):
        d = self.add({"title": "T", "channel": "C", "channel_url": CHAN})
        self.assertEqual(video_json(d)["channel_url"], CHAN)
        d = self.add({"title": "T", "channel": "C", "channel_url": "https://evil.example/"})
        self.assertNotIn("channel_url", video_json(d), "only oEmbed's answer, and only YouTube's address")
        d = self.add({"title": "T", "channel": "C"})
        self.assertNotIn("channel_url", video_json(d), "the LLM's answer never names it")

    def test_start_it_empty_keeps_it(self):
        transcript = (YT_FIXTURE / "transcript.txt").read_text(encoding="utf-8")
        r = draft.video_from_transcript(transcript, "en", video_id="abcdefghijk", channel="C",
                                        into=self.videos, channel_url=CHAN)
        self.assertEqual(video_json(r["dir"] if os.path.isabs(r["dir"]) else
                                    os.path.join(self.videos, "english", "abcdefghijk"))["channel_url"], CHAN)
        r = draft.video_from_transcript(transcript, "en", video_id="bbcdefghijk", channel="C",
                                        into=self.videos, channel_url="http://www.youtube.com/@x")
        self.assertNotIn("channel_url", video_json(os.path.join(self.videos, "english", "bbcdefghijk")))

    def fixture(self, name="eN5wX7zA9bC", url=CHAN):
        d = Path(self.videos, "english", name)
        shutil.copytree(YT_FIXTURE, d)
        meta = video_json(d)
        if url:
            meta["channel_url"] = url
        else:
            meta.pop("channel_url", None)
        write_json(d, meta)
        return d

    def test_edit_meta_keeps_it(self):
        d = self.fixture()
        got = ytpages.edit_meta(str(d), {"channel": "Another name", "blurb": "b"})
        self.assertEqual(got["channel_url"], CHAN)
        self.assertEqual(video_json(d)["channel_url"], CHAN)
        with self.assertRaises(ValueError):
            ytpages.edit_meta(str(d), {"channel_url": "https://www.youtube.com/@x"})

    def test_a_bundle_round_trip_keeps_it(self):
        d = self.fixture()
        data, _name = bundle.pack_video(str(d))
        with tempfile.TemporaryDirectory() as into:
            os.makedirs(os.path.join(into, "youtube", "videos"))
            r = bundle.install(data, root=into)
            self.assertEqual(video_json(os.path.join(into, r["dir"]))["channel_url"], CHAN)

    def test_the_door_links_the_credit_only_when_it_is_known(self):
        self.fixture()
        with mock.patch.object(ytpages, "oembed", mock.Mock(side_effect=AssertionError("no network"))):
            page = ytpages.player_page("eN5wX7zA9bC")
        self.assertIn('<a class="chanyt" href="%s" target="_blank" rel="noreferrer" title="' % CHAN, page)
        self.assertIn(' on YouTube">', page)
        self.assertIn('"channel_url": "%s"' % CHAN, page)
        self.assertNotIn("__CHANNEL_CREDIT__", page)
        meta = video_json(Path(self.videos, "english", "eN5wX7zA9bC"))
        # a page has the credit once: the header's line, linked (the ▤ link to Parseh's own channel page stays)
        self.assertEqual(page.count('class="chanyt"'), 1)
        self.assertIn('/c/', page)
        meta.pop("channel_url")
        write_json(Path(self.videos, "english", "eN5wX7zA9bC"), meta)
        with mock.patch.object(ytpages, "oembed", mock.Mock(side_effect=AssertionError("no network"))):
            page = ytpages.player_page("eN5wX7zA9bC")
        self.assertNotIn('class="chanyt"', page)
        # the name without a link, as before -- in its own item beside the title, which draws the dash before it
        self.assertIn('<span class="chan" title="%s">%s</span>' % ((ytpages.esc(meta["channel"]),) * 2), page,
                      "the name without a link, as before")
        # an address that is not YouTube's, written by hand, is not linked either
        meta["channel_url"] = "https://evil.example/"
        write_json(Path(self.videos, "english", "eN5wX7zA9bC"), meta)
        self.assertNotIn('class="chanyt"', ytpages.player_page("eN5wX7zA9bC"))


class Backfill(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.videos = os.path.join(td.name, "videos")
        self.d = Path(self.videos, "english", YT_FIXTURE.name)
        shutil.copytree(YT_FIXTURE, self.d)
        meta = video_json(self.d)
        meta.pop("channel_url", None)
        write_json(self.d, meta)
        for p in (mock.patch.object(ytpages, "VIDEOS", self.videos),
                  mock.patch.object(ytpages, "_BACKFILL_ASKED", set())):
            p.start()
            self.addCleanup(p.stop)

    def test_asked_in_the_background_once_and_written(self):
        gate, calls = threading.Event(), []

        def slow(vid):
            calls.append(vid)
            gate.wait(10)
            return {"title": "T", "channel": "C", "channel_url": CHAN}
        with mock.patch.object(ytpages, "oembed", slow):
            t0 = time.monotonic()
            t = ytpages.channel_backfill(YT_FIXTURE.name)
            self.assertLess(time.monotonic() - t0, 1.0, "nothing waits on the network")
            self.assertIsNotNone(t)
            self.assertIsNone(ytpages.channel_backfill(YT_FIXTURE.name), "once per video per run")
            gate.set()
            t.join(10)
        self.assertEqual(calls, [YT_FIXTURE.name])
        meta = video_json(self.d)
        self.assertEqual(meta["channel_url"], CHAN)
        self.assertEqual(meta["channel"], video_json(YT_FIXTURE)["channel"], "nothing else changed")
        self.assertIsNone(ytpages.channel_backfill(YT_FIXTURE.name), "known: nothing to ask")

    def test_a_failure_is_silent_and_writes_nothing(self):
        before = (self.d / "video.json").read_bytes()
        for answer in ({}, {"title": "T", "channel": "C", "channel_url": "https://evil.example/"}):
            ytpages._BACKFILL_ASKED.clear()
            with mock.patch.object(ytpages, "oembed", lambda vid: answer):
                ytpages.channel_backfill(YT_FIXTURE.name).join(10)
            self.assertEqual((self.d / "video.json").read_bytes(), before)
        ytpages._BACKFILL_ASKED.clear()
        with mock.patch.object(ytpages, "oembed", mock.Mock(side_effect=OSError("offline"))):
            ytpages.channel_backfill(YT_FIXTURE.name).join(10)
        self.assertEqual((self.d / "video.json").read_bytes(), before)

    def test_a_film_of_this_machine_is_never_asked(self):
        (self.d / "media.mp4").write_bytes(b"film")
        with mock.patch.object(ytpages, "oembed", mock.Mock(side_effect=AssertionError("asked"))):
            self.assertIsNone(ytpages.channel_backfill(YT_FIXTURE.name))
        self.assertIsNone(ytpages.channel_backfill("no-such-video"))


class Sync(unittest.TestCase):
    """A sync round trip carries video.json as it is, the new field with it (lib/syncexchange.py)."""

    def test_a_sync_round_trip_keeps_it(self):
        import syncexchange as X
        from syncfake import World
        saved = (dict(X.RULES), list(X.ON_TAKEN), list(X.BEFORE_PULL), list(X.AFTER_PULL), list(X.AFTER_PUSH))
        X.RULES.clear()
        X.RULES.update({s: X.hold for s in X.SITUATIONS})
        X.ON_TAKEN[:], X.BEFORE_PULL[:], X.AFTER_PULL[:], X.AFTER_PUSH[:] = [], [], [], []
        try:
            with World("A", "B") as w:
                A, B = w.A, w.B
                base = "youtube/videos/english/abcdefghijk/"
                doc = json.dumps({"id": "abcdefghijk", "title": "V", "channel": "C", "channel_url": CHAN},
                                 indent=2) + "\n"
                A.w(base + "video.json", doc)
                A.w(base + "transcript.txt", "one\n")
                A.w(base + "annotations.json", "{}")
                with w.on(B):
                    got = X.sync_from(A.id)
                self.assertTrue(got["complete"], got)
                self.assertEqual(B.read(base + "video.json"), doc.encode("utf-8"))
                # and back, after a change on B
                B.w(base + "video.json", doc.replace('"V"', '"V2"'))
                with w.on(A):
                    X.sync_from(B.id)
                self.assertEqual(json.loads(A.read(base + "video.json"))["channel_url"], CHAN)
        finally:
            X.RULES.clear()
            X.RULES.update(saved[0])
            X.ON_TAKEN[:], X.BEFORE_PULL[:], X.AFTER_PULL[:], X.AFTER_PUSH[:] = saved[1:]


class Door(unittest.TestCase):
    """serve.py's door over real HTTP: the page comes back while the oEmbed ask is still held."""

    @classmethod
    def setUpClass(cls):
        import serve
        cls.serve = serve
        cls._td = tempfile.TemporaryDirectory()
        cls.root = Path(cls._td.name)
        cls.videos = cls.root / "youtube" / "videos"
        cls.d = cls.videos / "english" / YT_FIXTURE.name
        shutil.copytree(YT_FIXTURE, cls.d)
        meta = video_json(cls.d)
        meta.pop("channel_url", None)
        write_json(cls.d, meta)
        cls.gate = threading.Event()

        def held(vid):
            cls.gate.wait(20)
            return {"title": "T", "channel": "C", "channel_url": CHAN}
        cls.patches = [mock.patch.object(serve, "ROOT", str(cls.root)),
                       mock.patch.object(serve._AtRoot, "directory", str(cls.root)),
                       mock.patch.object(ytpages, "VIDEOS", str(cls.videos)),
                       mock.patch.object(ytpages, "_BACKFILL_ASKED", set()),
                       mock.patch.object(ytpages, "oembed", held),
                       mock.patch.object(serve.studio.store, "LIB", cls.root / "library"),
                       mock.patch.object(serve.Handler, "log_request", lambda *a, **k: None)]
        for p in cls.patches:
            p.start()
        cls.srv = serve.Server(("127.0.0.1", 0), serve.Handler)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.gate.set()
        cls.srv.shutdown()
        cls.srv.server_close()
        for p in reversed(cls.patches):
            p.stop()
        cls._td.cleanup()

    def get(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", "/youtube/v/%s" % YT_FIXTURE.name)
        r = c.getresponse()
        out = (r.status, r.read().decode("utf-8"))
        c.close()
        return out

    def test_the_page_does_not_wait_and_the_next_one_links(self):
        t0 = time.monotonic()
        status, page = self.get()
        self.assertEqual(status, 200)
        self.assertLess(time.monotonic() - t0, 5, "answered while YouTube's answer is still held")
        self.assertNotIn('class="chanyt"', page)
        self.gate.set()
        for _ in range(100):
            if video_json(self.d).get("channel_url"):
                break
            time.sleep(0.05)
        self.assertEqual(video_json(self.d).get("channel_url"), CHAN)
        status, page = self.get()
        self.assertIn('<a class="chanyt" href="%s"' % CHAN, page)


if __name__ == "__main__":
    unittest.main()
