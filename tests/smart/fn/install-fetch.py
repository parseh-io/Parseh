# SPDX-License-Identifier: GPL-3.0-or-later
"""The downloads of the reading help: resumed, stopped, measured, checked.

lib/download.py is what every optional download goes through -- a
dictionary's extract, a corpus's exports, a translation model and its
engine, WordNet, a component pack -- and the promises it makes are each
held here against a server of the test's own, with no port
(tests/smart/fileserver.py), that can cut a connection half way, change its file between two requests,
refuse a HEAD, give no validator, or lie about which file a range came from:

  RESUMES     a cut connection keeps its .part and sidecar, and the next
              fetch asks for the rest (Range, If-Range) and ends whole;
  NO STITCH   a file changed since answers whole and is taken whole; a 206
              from a file that is not the one recorded is thrown away; a
              digest that fails after a resume is fetched whole once more;
  STOPS       cancel (an Event or a callable) raises Cancelled mid-stream,
              keeping what came, and a second fetch carries on;
  SAYS        progress(done, total, phase) from the first byte to the last,
              never more than about four times a second;
  CHECKED     a wrong SHA-256 is refused and nothing is left behind;
  PROBES      a size is read from a HEAD, or from a one-byte GET where HEAD
              is refused, and None where the server does not say.

The downloaders themselves: install-downloaders.py."""
import hashlib
import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path

import cases
from fileserver import Served, Server
from fn import test
import download

PLAN_KEYS = {"download", "measured", "disk_peak", "kept", "have"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


BODY = bytes(range(256)) * 4096                 # 1 MiB, every offset tellable


class ServerCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = Server()

    @classmethod
    def tearDownClass(cls):
        cls.srv.close()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dest = os.path.join(self.tmp.name, "file.bin")

    def tearDown(self):
        self.tmp.cleanup()

    def left(self):
        return sorted(os.listdir(self.tmp.name))


# ------------------------------------------------------------ download.py
class FetchTests(ServerCase):
    def test_a_whole_download_lands_whole_and_says_how_far(self):
        url = self.srv.serve("/whole", Served(BODY))
        calls, said = [], []
        download.fetch(url, self.dest, progress=lambda *c: calls.append(c),
                       say=said.append)
        self.assertEqual(Path(self.dest).read_bytes(), BODY)
        self.assertEqual(self.left(), ["file.bin"], "no .part or sidecar left")
        self.assertEqual(calls[0], (0, len(BODY), "download"))
        self.assertEqual(calls[-1], (len(BODY), len(BODY), "download"))
        self.assertTrue(all(b[0] >= a[0] for a, b in zip(calls, calls[1:])))
        self.assertEqual(said[-1].strip(), "1 MB", said)

    def test_the_phase_is_the_callers(self):
        url = self.srv.serve("/phase", Served(BODY[:1000]))
        calls = []
        download.fetch(url, self.dest, progress=lambda *c: calls.append(c),
                       phase="engine")
        self.assertEqual({c[2] for c in calls}, {"engine"})

    def test_progress_is_at_most_about_four_calls_a_second(self):
        url = self.srv.serve("/slow", Served(BODY[:320 * 1024], trickle=0.06))
        calls = []
        t0 = time.monotonic()
        download.fetch(url, self.dest, progress=lambda *c: calls.append(c))
        spent = time.monotonic() - t0
        self.assertGreater(spent, 1.0, "the trickle made it take a while")
        # four a second, and the first and the last call on top
        self.assertLessEqual(len(calls), 4 * spent + 3, (len(calls), spent))
        self.assertGreaterEqual(len(calls), 4, "and it did report on the way")

    def test_a_cut_connection_is_resumed_where_it_stopped(self):
        served = Served(BODY, cut=300_000)
        url = self.srv.serve("/cut", served)
        with self.assertRaises(download.Incomplete):
            download.fetch(url, self.dest)
        self.assertFalse(os.path.exists(self.dest), "never a half file at dest")
        self.assertEqual(os.path.getsize(self.dest + ".part"), 300_000)
        side = json.loads(Path(self.dest + ".part.json").read_text())
        self.assertEqual((side["url"], side["etag"], side["size"]),
                         (url, '"v1"', len(BODY)))
        self.assertEqual(download.leftover(self.dest), 300_000)
        calls, said = [], []
        download.fetch(url, self.dest, progress=lambda *c: calls.append(c),
                       say=said.append)
        self.assertEqual(Path(self.dest).read_bytes(), BODY)
        second = self.srv.gets("/cut")[-1]
        self.assertEqual(second.get("Range"), "bytes=300000-")
        self.assertEqual(second.get("If-Range"), '"v1"')
        self.assertEqual(calls[0][0], 300_000, "the bar starts where it stopped")
        self.assertIn("carrying on from 0.3 MB of 1 MB", said[0])
        self.assertEqual(self.left(), ["file.bin"])

    def test_a_file_changed_since_is_fetched_whole_not_stitched(self):
        served = Served(BODY, cut=300_000)
        url = self.srv.serve("/changed", served)
        with self.assertRaises(download.Incomplete):
            download.fetch(url, self.dest)
        new = bytes(reversed(BODY))
        served.change(new, '"v2"')
        download.fetch(url, self.dest)
        self.assertEqual(Path(self.dest).read_bytes(), new)
        self.assertEqual(self.srv.gets("/changed")[-1].get("If-Range"), '"v1"',
                         "asked for the rest only if it was still v1")

    def test_a_206_for_another_version_is_thrown_away(self):
        # a server that ignores If-Range and answers the range of its NEW
        # file: the ETag on the 206 gives it away, and the rest is not
        # appended to the old start
        served = Served(BODY, cut=300_000)
        url = self.srv.serve("/liar", served)
        with self.assertRaises(download.Incomplete):
            download.fetch(url, self.dest)
        new = bytes(reversed(BODY))
        served.change(new, '"v2"')
        served.modified, served.if_range = None, False
        download.fetch(url, self.dest)
        self.assertEqual(Path(self.dest).read_bytes(), new)
        gets = self.srv.gets("/liar")
        self.assertEqual(gets[-2].get("Range"), "bytes=300000-")
        self.assertNotIn("Range", gets[-1], "and it started again, whole")

    def test_a_stitch_the_headers_hide_is_caught_by_the_digest(self):
        # the worst server: it changed its file and still calls every answer
        # v1.  The digest fails after the resume, and the file is fetched
        # whole once more rather than refused.
        served = Served(BODY, cut=300_000)
        url = self.srv.serve("/stitch", served)
        with self.assertRaises(download.Incomplete):
            download.fetch(url, self.dest, sha256=sha(BODY))
        new = bytes(reversed(BODY))
        served.body = new                     # same ETag, same date
        said = []
        download.fetch(url, self.dest, sha256=sha(new), say=said.append)
        self.assertEqual(Path(self.dest).read_bytes(), new)
        self.assertTrue(any("did not match" in s for s in said), said)
        self.assertNotIn("Range", self.srv.gets("/stitch")[-1])

    def test_no_validator_means_no_resume(self):
        served = Served(BODY, etag=None, modified=False, cut=300_000)
        url = self.srv.serve("/novalid", served)
        with self.assertRaises(download.Incomplete):
            download.fetch(url, self.dest)
        download.fetch(url, self.dest)
        self.assertEqual(Path(self.dest).read_bytes(), BODY)
        self.assertNotIn("Range", self.srv.gets("/novalid")[-1],
                         "nothing to tell its versions apart by: whole again")

    def test_a_server_that_cannot_resume_is_taken_whole(self):
        served = Served(BODY, cut=300_000, ranges=False)
        url = self.srv.serve("/norange", served)
        with self.assertRaises(download.Incomplete):
            download.fetch(url, self.dest)
        download.fetch(url, self.dest)
        self.assertEqual(Path(self.dest).read_bytes(), BODY)

    def test_a_part_cut_just_before_its_rename_is_whole(self):
        url = self.srv.serve("/done", Served(BODY))
        Path(self.dest + ".part").write_bytes(BODY)
        Path(self.dest + ".part.json").write_text(json.dumps(
            {"url": url, "etag": '"v1"', "last_modified": "", "size": len(BODY)}))
        download.fetch(url, self.dest, sha256=sha(BODY))
        self.assertEqual(Path(self.dest).read_bytes(), BODY)
        self.assertEqual(self.left(), ["file.bin"])

    def test_a_part_from_another_url_is_not_resumed(self):
        url = self.srv.serve("/other", Served(BODY))
        Path(self.dest + ".part").write_bytes(b"x" * 1000)
        Path(self.dest + ".part.json").write_text(json.dumps(
            {"url": url + "?old", "etag": '"v1"', "last_modified": "",
             "size": len(BODY)}))
        download.fetch(url, self.dest)
        self.assertEqual(Path(self.dest).read_bytes(), BODY)
        self.assertNotIn("Range", self.srv.gets("/other")[-1])

    def test_stop_mid_stream_keeps_what_came_and_carries_on(self):
        url = self.srv.serve("/stop", Served(BODY))
        asked = []

        def cancel():                 # Stop, pressed after the fifth block
            asked.append(1)
            return len(asked) > 5
        with self.assertRaises(download.Cancelled):
            download.fetch(url, self.dest, cancel=cancel)
        self.assertFalse(os.path.exists(self.dest))
        have = os.path.getsize(self.dest + ".part")
        self.assertEqual(have, 4 * download.BLOCK,
                         "stopped between blocks, the ones read kept")
        stop = threading.Event()
        download.fetch(url, self.dest, cancel=stop)
        self.assertEqual(Path(self.dest).read_bytes(), BODY)
        self.assertEqual(self.srv.gets("/stop")[-1].get("Range"),
                         "bytes=%d-" % have)

    def test_stop_by_an_event(self):
        url = self.srv.serve("/event", Served(BODY, trickle=0.02))
        stop = threading.Event()

        def progress(done, total, phase):
            if done >= 100_000:
                stop.set()
        with self.assertRaises(download.Cancelled):
            download.fetch(url, self.dest, progress=progress, cancel=stop)
        self.assertTrue(0 < os.path.getsize(self.dest + ".part") < len(BODY))
        self.assertTrue(os.path.isfile(self.dest + ".part.json"))

    def test_a_wrong_digest_is_refused_and_leaves_nothing(self):
        url = self.srv.serve("/wrong", Served(BODY))
        with self.assertRaises(download.Mismatch) as caught:
            download.fetch(url, self.dest, sha256=sha(b"something else"))
        self.assertIsInstance(caught.exception, ValueError)
        self.assertIn(sha(BODY), str(caught.exception))
        self.assertEqual(self.left(), [], "not renamed into place, not kept")

    def test_the_right_digest_is_accepted(self):
        url = self.srv.serve("/right", Served(BODY))
        download.fetch(url, self.dest, sha256=sha(BODY).upper())
        self.assertEqual(Path(self.dest).read_bytes(), BODY)

    def test_a_file_over_its_limit_is_refused(self):
        url = self.srv.serve("/big", Served(BODY))
        with self.assertRaises(ValueError):
            download.fetch(url, self.dest, limit=100_000)
        self.assertEqual(self.left(), [])
        url = self.srv.serve("/big2", Served(BODY, length=False))
        with self.assertRaises(ValueError):
            download.fetch(url, self.dest, limit=100_000)
        self.assertEqual(self.left(), [])

    def test_no_length_uses_the_size_parseh_knows_for_the_bar(self):
        url = self.srv.serve("/nolen", Served(BODY, length=False))
        calls = []
        download.fetch(url, self.dest, size=len(BODY),
                       progress=lambda *c: calls.append(c))
        self.assertEqual(calls[0], (0, len(BODY), "download"))
        self.assertEqual(Path(self.dest).read_bytes(), BODY)

    def test_resume_false_starts_again(self):
        served = Served(BODY, cut=300_000)
        url = self.srv.serve("/fresh", served)
        with self.assertRaises(download.Incomplete):
            download.fetch(url, self.dest)
        download.fetch(url, self.dest, resume=False)
        self.assertNotIn("Range", self.srv.gets("/fresh")[-1])
        self.assertEqual(Path(self.dest).read_bytes(), BODY)

    def test_an_error_is_urllibs_own(self):
        import urllib.error
        with self.assertRaises(urllib.error.HTTPError) as caught:
            download.fetch(self.srv.url("/nothing-here"), self.dest)
        self.assertEqual(caught.exception.code, 404)
        self.assertEqual(self.left(), [])

    def test_two_jobs_wanting_one_file_do_not_mix_their_bytes(self):
        url = self.srv.serve("/shared", Served(BODY, trickle=0.004))
        errors = []

        def job():
            try:
                download.fetch(url, self.dest)
            except Exception as e:          # noqa: BLE001 -- reported below
                errors.append(e)
        jobs = [threading.Thread(target=job) for _ in range(2)]
        for t in jobs:
            t.start()
        for t in jobs:
            t.join(60)
        self.assertEqual(errors, [])
        self.assertEqual(Path(self.dest).read_bytes(), BODY)
        self.assertEqual(self.left(), ["file.bin"])

    def test_discard(self):
        url = self.srv.serve("/discard", Served(BODY, cut=1000))
        with self.assertRaises(download.Incomplete):
            download.fetch(url, self.dest)
        download.discard(self.dest)
        self.assertEqual(self.left(), [])
        self.assertEqual(download.leftover(self.dest), 0)


class ProbeTests(ServerCase):
    def test_from_a_head(self):
        url = self.srv.serve("/p1", Served(BODY))
        self.assertEqual(download.probe(url), len(BODY))
        self.assertEqual([m for m, p, h in self.srv.httpd.seen if p == "/p1"],
                         ["HEAD"], "no body asked for")

    def test_from_one_byte_where_head_is_refused(self):
        url = self.srv.serve("/p2", Served(BODY, head=False))
        self.assertEqual(download.probe(url), len(BODY))
        self.assertEqual(self.srv.gets("/p2")[-1].get("Range"), "bytes=0-0")

    def test_none_where_the_server_does_not_say(self):
        url = self.srv.serve("/p3", Served(BODY, length=False, ranges=False))
        self.assertIsNone(download.probe(url))

    def test_none_where_nobody_answers(self):
        self.assertIsNone(download.probe("http://127.0.0.1:9/x",
                                         timeout=5))


class MeterTests(unittest.TestCase):
    def test_throttled_ended_and_stopped(self):
        calls = []
        m = download.Meter(lambda *c: calls.append(c), total=1000)
        for i in range(10_000):
            m.at(i % 1000)
        self.assertEqual(len(calls), 1, "four a second at most")
        m.end()
        self.assertEqual(calls[-1], (1000, 1000, "build"))
        stop = threading.Event()
        m = download.Meter(None, stop, total=10)
        m.at(1)
        stop.set()
        with self.assertRaises(download.Cancelled):
            m.at(2)

    def test_shares_are_one_bar(self):
        calls = []
        m = download.Meter(lambda *c: calls.append(c))
        first, second = m.share(0, 0.25), m.share(0.25, 1.0)
        first(1.0)
        time.sleep(download.TICK + 0.01)
        second(0.5)
        self.assertEqual(calls, [(250, 1000, "build"), (625, 1000, "build")])

    def test_shifted(self):
        calls = []
        f = download.shifted(lambda *c: calls.append(c), 100, 300)
        f(50, 200, "download")
        self.assertEqual(calls, [(150, 300, "download")])
        self.assertIsNone(download.shifted(None, 0, 10))

    def test_plan_shape(self):
        p = download.plan(1000, measured=True, kept=400, have=300)
        self.assertEqual(p, {"download": 1000, "measured": True,
                             "disk_peak": 1100, "kept": 400, "have": 300})
        p = download.plan(None, measured=True)
        self.assertFalse(p["measured"], "a size nobody has is not measured")
        self.assertIsNone(p["disk_peak"])


# ------------------------------------------------- the five downloaders


@test("a file fetched: resumed, stopped, checked")
def _(t):
    cases.cases(t, FetchTests)


@test("how large a file is, asked before it is fetched")
def _(t):
    cases.cases(t, ProbeTests)


@test("one bar for a whole download")
def _(t):
    cases.cases(t, MeterTests)
