#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The doors of "Parseh itself" (serve.py; lib/glossjob.py; docs/glossing.md "I. The pages").

    python3 -m unittest discover -s tests -p test_glossjob_routes.py

The real serve.main over a temporary tree (tests/glossjob_harness.py, --fake: a stand-in seam, so no dictionary need
be installed), asked as the pages ask it: a book's <reader>/__glossjob/state | start | act, a video's
/youtube/api/glossjob/state | start | act, /__glossjob/installed for a page that offers it before a book or a video
exists; the LLM's door writing glossing.json with "by": "llm"; and a device, which runs none of it, refusing it.
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import texwrite as X              # noqa: E402
import annwrite                   # noqa: E402

GLOSS = ("kana", "tr", "voc", "en")


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Doors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory(prefix="parseh-glossjob-")
        tmp = cls.td.name
        out = subprocess.run([sys.executable, str(ROOT / "tests" / "glossjob_harness.py"), "build", tmp],
                             cwd=str(ROOT), capture_output=True, text=True, check=True)
        cls.made = json.loads(out.stdout.strip().splitlines()[-1])
        p = os.path.join(cls.made["book_dir"], "ch1.tex")
        cls.recs = X.read_chunks(p)
        for k, r in enumerate(cls.recs):
            if r["macro"] != "chp":
                X.edit_chunk(p, k, {f: "" for f in GLOSS if f in r["fields"]})
        cls.port = free_port()
        cls.log = open(os.path.join(tmp, "serve.log"), "w")
        cls.proc = subprocess.Popen([sys.executable, str(ROOT / "tests" / "glossjob_harness.py"), "serve", tmp,
                                     str(cls.port), "--fake=0.02"], cwd=str(ROOT), stdout=cls.log,
                                    stderr=subprocess.STDOUT)
        end = time.time() + 60
        while time.time() < end:
            try:
                urllib.request.urlopen("http://127.0.0.1:%d/__version" % cls.port, timeout=2)
                break
            except (OSError, urllib.error.URLError):
                time.sleep(0.2)
        cls.reader = cls.made["book"] + "/reader/"

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(10)
        cls.log.close()
        cls.td.cleanup()

    def ask(self, path, body=None, method=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path), data=data,
                                     method=method or ("POST" if data is not None else "GET"),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode() or "{}")

    def until(self, path, body, states=("done", "stopped", "failed")):
        end = time.time() + 60
        while time.time() < end:
            st, j = self.ask(path, body)
            if (j.get("job") or {}).get("state") in states:
                return j
            time.sleep(0.1)
        raise AssertionError("the job did not end: %r" % j)

    def test_0_how_long_before_it_starts(self):
        last = len(self.recs) - 1
        st, j = self.ask(self.reader + "__glossjob/estimate", {"first": 0, "last": last})
        self.assertEqual(st, 200, j)
        self.assertGreater(j["sentences"], 0)
        self.assertGreater(j["seconds"], 0)
        self.assertIn(j["basis"], ("measured", "earlier"))
        self.assertIn("on this computer", j["say"])
        st, j2 = self.ask(self.reader + "__glossjob/state", {})
        self.assertIsNone(j2["job"], "an estimate starts no job")
        recs = X.read_chunks(os.path.join(self.made["book_dir"], "ch1.tex"))
        self.assertFalse(any(r["en"] for r in recs if r["macro"] != "chp"), "and writes nothing")
        st, j = self.ask(self.reader + "__glossjob/estimate", {"first": "x", "last": 2})
        self.assertEqual(st, 400, j)

    def test_1_installed_for_a_page_before_a_book(self):
        st, j = self.ask("/__glossjob/installed?lang=fa&gloss=en")
        self.assertEqual(st, 200, j)
        self.assertTrue(j["installed"]["can"])
        self.assertIn("dictionaries", j["installed"]["say"])
        # Settings' doors, each with what it has that is not installed here: the models' among them
        more = {m["href"]: m for m in j["installed"]["more"]}
        self.assertIn("/settings/sentence-model/", more)
        self.assertIn("/settings/reading-help/", more)
        self.assertTrue(all(isinstance(m["lack"], list) for m in more.values()))
        st, _j = self.ask("/__glossjob/installed", {})
        self.assertEqual(st, 405)

    def test_2_a_book_glossed_by_parseh_with_stop_and_go_on(self):
        st, j = self.ask(self.reader + "__glossjob/state", {})
        self.assertEqual(st, 200, j)
        self.assertTrue(j["installed"]["can"])
        self.assertIsNone(j["job"])
        last = len(self.recs) - 1
        st, j = self.ask(self.reader + "__glossjob/start", {"first": 0, "last": last})
        self.assertEqual(st, 200, j)
        tid = j["task"]
        st, j2 = self.ask(self.reader + "__glossjob/start", {"first": 0, "last": last})
        self.assertEqual(st, 400, "one job at a time on a book: %r" % j2)
        st, j = self.ask(self.reader + "__glossjob/act", {"task": tid, "do": "stop"})
        self.assertEqual(st, 200, j)
        j = self.until(self.reader + "__glossjob/state", {})
        self.assertIn(j["job"]["state"], ("stopped", "done"), j)
        if j["job"]["state"] == "stopped":
            self.assertEqual(j["job"]["offers"], ["go-on", "close"])
            st, j = self.ask(self.reader + "__glossjob/act", {"task": tid, "do": "go-on"})
            self.assertEqual(st, 200, j)
            j = self.until(self.reader + "__glossjob/state", {})
        self.assertEqual(j["job"]["state"], "done", j)
        self.assertGreater(j["job"]["landed"]["filled"], 0)
        recs = X.read_chunks(os.path.join(self.made["book_dir"], "ch1.tex"))
        self.assertTrue(all(r["en"] for r in recs if r["macro"] != "chp"), "every chunk glossed")
        rec = json.loads(Path(self.made["book_dir"], "glossing.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["chapters"]["ch1"]["by"], "parseh")
        # the reader was built again: it carries a gloss the job wrote
        html = (Path(self.made["book_dir"]) / "reader" / "index.html").read_text(encoding="utf-8")
        self.assertIn(recs[1]["en"], html)
        # bad requests, in words
        st, j = self.ask(self.reader + "__glossjob/start", {"first": "x", "last": 2})
        self.assertEqual(st, 400, j)
        st, j = self.ask(self.reader + "__glossjob/act", {"task": "0" * 16, "do": "stop"})
        self.assertEqual(st, 404, j)
        st, j = self.ask(self.reader + "__glossjob/start", {"first": 0, "last": 2, "regloss": "yes"})
        self.assertEqual(st, 400, j)

    def test_3_a_video(self):
        vid = self.made["video"]
        st, j = self.ask("/youtube/api/glossjob/state", {"video": vid})
        self.assertEqual(st, 200, j)
        self.assertIsNone(j["job"])
        st, j = self.ask("/youtube/api/glossjob/start", {"video": vid, "from": 0, "to": 3, "regloss": True})
        self.assertEqual(st, 200, j)
        j = self.until("/youtube/api/glossjob/state", {"video": vid})
        self.assertEqual(j["job"]["state"], "stopped", "a re-gloss asks first: %r" % j)
        self.assertEqual(j["job"]["offer"], "confirm")
        st, j = self.ask("/youtube/api/glossjob/act", {"video": vid, "task": j["job"]["id"], "do": "confirm"})
        self.assertEqual(st, 200, j)
        j = self.until("/youtube/api/glossjob/state", {"video": vid})
        self.assertEqual(j["job"]["state"], "done", j)
        self.assertGreater(j["job"]["landed"]["replaced"], 0)
        self.assertTrue(j["job"]["segments"])
        st, j = self.ask("/youtube/api/glossjob/state", {"video": "nope"})
        self.assertEqual(st, 404)

    def test_4_the_llm_door_records_its_way(self):
        p = os.path.join(self.made["book_dir"], "ch1.tex")
        recs = X.read_chunks(p)
        n = next(k for k, r in enumerate(recs) if r["macro"] != "chp")
        st, j = self.ask(self.reader + "__region/prompt", {"first": n, "last": n, "regloss": True})
        self.assertEqual(st, 200, j)
        import glossregion
        import glossland
        units = glossland.region("book", self.made["book_dir"], n, n, "regloss")
        ans = {"sentences": [dict(u["address"], chunks=[{"fa": c["fa"], "tr": "llm-tr", "en": "llm-en"}
                                                        for c in u["chunks"]]) for u in units]}
        st, j = self.ask(self.reader + "__region/apply", {"first": n, "last": n, "regloss": True, "confirm": True,
                                                          "answer": json.dumps(ans, ensure_ascii=False)})
        self.assertEqual(st, 200, j)
        self.assertTrue(j["wrote"], j)
        rec = json.loads(Path(self.made["book_dir"], "glossing.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["chapters"]["ch1"]["by"], "llm")
        self.assertNotIn("%s#0" % units[0]["key"], rec.get("chunks", {}))
        self.assertTrue(glossregion)

    def test_5_whole_asks_for_all_of_it(self):
        """What adding a video or a book with "Parseh itself" asks: the whole of it, no ends given."""
        vid = self.made["video"]
        segs = annwrite.read(self.made["video_dir"])["segments"]
        st, j = self.ask("/youtube/api/glossjob/start", {"video": vid, "whole": True})
        self.assertEqual(st, 200, j)
        j = self.until("/youtube/api/glossjob/state", {"video": vid})
        self.assertEqual((j["job"]["first"], j["job"]["last"]), (0, len(segs) - 1), j)
        self.ask("/youtube/api/glossjob/act", {"video": vid, "task": j["job"]["id"], "do": "close"})
        st, j = self.ask(self.reader + "__glossjob/start", {"whole": True})
        self.assertEqual(st, 200, j)
        j = self.until(self.reader + "__glossjob/state", {})
        self.assertEqual((j["job"]["first"], j["job"]["last"]), (0, len(self.recs) - 1), j)

    def test_6_after_asks_for_what_was_added(self):
        """What adding text to a book with "Parseh itself" asks: the chunks after the ones there were."""
        st, j = self.ask(self.reader + "__glossjob/state", {})
        self.assertEqual(j["whole"], [0, len(self.recs) - 1], j)
        old = j["whole"][1]
        st, j = self.ask(self.made["book"] + "/__append", {"text": "من کتاب را خواندم. او به خانه رفت.",
                                                           "how": "sentence", "chapter": "new"})
        self.assertEqual(st, 200, j)
        st, j = self.ask(self.reader + "__glossjob/state", {})
        new = j["whole"][1]
        self.assertGreater(new, old, j)
        st, j = self.ask(self.reader + "__glossjob/start", {"after": old})
        self.assertEqual(st, 200, j)
        j = self.until(self.reader + "__glossjob/state", {})
        self.assertEqual((j["job"]["first"], j["job"]["last"]), (old + 1, new), j)
        self.assertEqual(j["job"]["state"], "done", j)
        self.assertGreater(j["job"]["landed"]["filled"], 0, j)
        st, j = self.ask(self.reader + "__glossjob/start", {"after": new})
        self.assertEqual(st, 400, "nothing after the last chunk: %r" % j)

    def test_7_parseh_chooses_for_the_panel(self):
        """The vocabulary tools' second answer: what Parseh chose for the words of one chunk in its sentence."""
        recs = X.read_chunks(os.path.join(self.made["book_dir"], "ch1.tex"))
        n = next(k for k, r in enumerate(recs) if r["macro"] != "chp" and r["fa"].strip())
        text = recs[n]["fa"]
        st, j = self.ask(self.reader + "__choose", {"text": text, "sentence": "و " + text + " .", "at": 2})
        self.assertEqual(st, 200, j)
        self.assertTrue(j["choices"], j)
        first = j["choices"][0]
        self.assertEqual(first["span"][0], 0, first)
        for k in ("written", "unit", "equivalent", "how", "definition", "alts", "voc"):
            self.assertIn(k, first)
        self.assertTrue(first["voc"].startswith("\\dw{"), first)
        st, j = self.ask(self.reader + "__choose", {"sentence": "x"})
        self.assertEqual(st, 400, j)
        segs = annwrite.read(self.made["video_dir"])["segments"]
        fa = next(c["fa"] for sg in segs for c in (sg.get("chunks") or []) if c.get("fa", "").strip())
        st, j = self.ask("/youtube/api/choose", {"video": self.made["video"], "text": fa, "sentence": fa})
        self.assertEqual(st, 200, j)
        self.assertTrue(j["choices"], j)
        self.assertFalse(j["choices"][0]["voc"].startswith("\\"), "a video's line is plain text: %r" % j["choices"][0])
        st, j = self.ask("/youtube/api/choose", {"video": "nope", "text": fa})
        self.assertEqual(st, 404)


    def test_8_the_quiet_mark_on_a_book_and_a_video(self):
        """THE QUIET MARK (lib/glossdoubt.py): the doors answer what glossing.json's stored doubt marks -- nothing
        where there is no doubt (the stand-in seam writes none), the chunk's reader number once one is written."""
        st, j = self.ask(self.reader + "__glossdoubt", {})
        self.assertEqual((st, j.get("ok"), j.get("chunks")), (200, True, {}), j)
        import glossland
        import glossjob
        book = self.made["book_dir"]
        first, last = glossjob.whole("book", book)
        _ctx, units = glossland._units("book", book, first, last)
        u, c = next((u, c) for u in units for c in u["chunks"] if c["fa"].strip())
        rec = glossjob.read_record(book)
        rec.setdefault("chunks", {})["%s#%s" % (u["key"], c["j"])] = {
            "fa": c["fa"], "en": c["vals"].get("en", ""), "words": [],
            "evidence": {"en": {"from": "span", "doubt": {"dv": 1, "joint": "whole", "spoke": "share",
                                                          "share": {"strength": 0.9, "unexpressed": True}}}}}
        glossjob._write_record(book, rec)
        st, j = self.ask(self.reader + "__glossdoubt", {})
        self.assertEqual(list(j["chunks"]), [str(c["n"])], j)
        st, j = self.ask("/youtube/api/glossdoubt", {"video": self.made["video"]})
        self.assertEqual((st, j["ok"]), (200, True), j)
        st, j = self.ask("/youtube/api/glossdoubt", {"video": "nope"})
        self.assertEqual(st, 404)


class DeviceBrowser(unittest.TestCase):
    """A device's browser (the mobile layer of a page a computer serves) may have the computer gloss a stretch,
    Parseh's own way only (the owner, 2026-12-25: "I think you can follow the recommendation, if I later decide
    it's too strong we can always change this").  ONE switch, glossjob.DEVICE_BROWSER_STRETCH: the state says it to
    the page, and with it off a start or an act sent from the mobile layer is refused; the computer's own browser is
    never touched by it.  The open state and the shut one, side by side."""

    def handler(self, body):
        import serve
        said = []
        h = object.__new__(serve.Handler)
        h.send_json = lambda obj, status=200: said.append((status, obj))
        h.query = {}
        return h, said

    def answer(self, what, body, on):
        # ITS OWN CONDITION: the computer can gloss the pair (what is installed is not what these tests are about; a
        # bare checkout, with no dictionary in dict/, refused the start with 409 before the switch was reached)
        import glossjob
        import syncjobs
        import test_glossregion as T
        where = os.path.join(T.FIX, "books", "persian", "mini-fa")
        h, said = self.handler(body)
        with mock.patch.object(glossjob, "DEVICE_BROWSER_STRETCH", on), \
                mock.patch.object(glossjob, "start", lambda *a, **k: "t" * 16), \
                mock.patch.object(glossjob, "act", lambda tid, do: (200, {"ok": True})), \
                mock.patch.object(glossjob, "state", lambda surface, where: None), \
                mock.patch.object(syncjobs, "can_here", lambda job, args: (True, "")):
            h._glossjob_answer("book", where, what, body, "first", "last")
        return said[-1]

    def test_open_the_state_says_so_and_a_start_from_the_mobile_layer_goes(self):
        st, j = self.answer("state", {}, True)
        self.assertEqual(st, 200, j)
        self.assertIs(j["mobile_stretch"], True)
        st, j = self.answer("start", {"first": 0, "last": 1, "layer": "mobile"}, True)
        self.assertEqual(st, 200, j)
        st, j = self.answer("act", {"task": "t" * 16, "do": "stop", "layer": "mobile"}, True)
        self.assertEqual(st, 200, j)

    def test_shut_the_state_says_so_and_the_mobile_layer_is_refused(self):
        st, j = self.answer("state", {}, False)
        self.assertEqual(st, 200, j)
        self.assertIs(j["mobile_stretch"], False)
        for what, body in (("start", {"first": 0, "last": 1, "layer": "mobile"}),
                           ("act", {"task": "t" * 16, "do": "stop", "layer": "mobile"})):
            st, j = self.answer(what, body, False)
            self.assertEqual(st, 403, (what, j))
            self.assertTrue(j.get("shut"), j)
            self.assertIn("computer", j["error"])
        # the computer's own browser: never touched by the switch
        st, j = self.answer("start", {"first": 0, "last": 1}, False)
        self.assertEqual(st, 200, j)
        st, j = self.answer("start", {"first": 0, "last": 1, "layer": "browser"}, False)
        self.assertEqual(st, 200, j)


class Device(unittest.TestCase):
    """A device (the app mode) glosses nothing itself: what would run it is refused, the add pages are told nothing
    is there, and its state and its start are a computer's work, sent (part A: test_gloss_jobs_end_to_end)."""

    def test_the_doors_refuse_on_a_device(self):
        import appmode
        import serve
        said = []
        h = object.__new__(serve.Handler)
        h.send_json = lambda obj, status=200: said.append((status, obj))
        h.query = {"lang": ["fa"]}
        was = appmode.on
        appmode.on = lambda: True
        try:
            h._glossjob_book("act")
            h._glossjob_video("estimate")
            h._glossjob_installed()
            import syncjobs
            from unittest import mock
            with mock.patch.object(syncjobs, "who_can", return_value=[]), \
                    mock.patch.object(syncjobs, "switches", return_value={"send": True, "accept": False}):
                h._choose("fa", "en", None, "book", {"text": "کتاب"})      # asked of a paired computer: there is none
            dz = tempfile.mkdtemp(prefix="parseh-dz-")
            self.addCleanup(__import__("shutil").rmtree, dz, True)
            h._glossdoubt("book", dz)                                       # the mark reads what sync brought
        finally:
            appmode.on = was
        self.assertEqual([s for s, _o in said], [409, 409, 200, 200, 200])
        self.assertTrue(said[4][1]["ok"], "a device shows the mark")
        self.assertEqual((said[3][1]["choices"], said[3][1]["why"]), ([], "No computer is paired with this device."), "the panel keeps its bare look-up")
        self.assertTrue(said[0][1]["device"])
        self.assertFalse(said[2][1]["installed"]["can"])
        self.assertTrue(said[2][1]["installed"]["device"])

    def test_a_device_says_who_glosses_and_sends_the_start(self):
        import appmode
        import serve
        import syncjobs
        import test_glossregion as T
        where = os.path.join(T.FIX, "books", "persian", "mini-fa")
        said = []
        h = object.__new__(serve.Handler)
        h.send_json = lambda obj, status=200: said.append((status, obj))
        h.query = {}
        lent = []
        h._lend = lambda kind, args, why, title, unit, body: lent.append((kind, args, why)) or h.send_json(
            {"ok": False, "jobs": {"kind": kind, "send": []}}, 409)
        partners = [{"id": "p1", "name": "the study computer", "reachable": True, "can": True,
                     "levels": ["dictionary", "analyzer"]}]
        with mock.patch.object(appmode, "on", lambda: True), \
                mock.patch.object(syncjobs, "switches", lambda: {"send": True, "accept": False}), \
                mock.patch.object(syncjobs, "who_can", lambda kind, args: partners), \
                mock.patch.object(syncjobs, "latest_for", lambda kind, unit: None):
            h._glossjob_answer("book", where, "state", {}, "first", "last")
            h._glossjob_answer("book", where, "start", {"first": 0, "last": 1, "layer": "mobile"}, "first", "last")
        st, j = said[0]
        self.assertEqual(st, 200, j)
        self.assertTrue(j["sends"] and j["mobile_stretch"], j)
        self.assertFalse(j["installed"]["can"])
        self.assertIn("the study computer does it (with dictionary, analyzer)", j["installed"]["say"])
        self.assertEqual(said[1][0], 409)
        self.assertEqual(lent[0][0], "gloss")
        self.assertEqual({k: lent[0][1][k] for k in ("surface", "code", "first", "last", "mode")},
                         {"surface": "book", "code": "fa", "first": 0, "last": 1, "mode": "fill"})


if __name__ == "__main__":
    unittest.main()
