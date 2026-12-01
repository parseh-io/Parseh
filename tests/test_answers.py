# SPDX-License-Identifier: GPL-3.0-or-later
"""THE ROUND TRIP WITH A CHATBOT, THE SERVER'S SIDE (a0.7.3 P3; docs/chatbot-round-trip.md).

    python3 -m unittest tests/test_answers.py

  * drafts.py: a value over SIDE_FROM kept in a file of its own (config/drafts/), read back whole, dropped with its
    draft; a whole video's answer (several MB) taken; drafts.json stays small; the pages waiting for an answer listed;
  * answers.py: a shared answer kept, given to the one page waiting, to nobody when several or none wait; the page
    that asks which; text only (a zip, an image, nothing at all refused in words); a BOM dropped; listing, give,
    claim, drop;
  * ytpages.answer_coverage: complete, captions missing (named by number), a block left open at the end (cut),
    a block that does not parse while the others count;
  * the door /__answers/incoming through the real server in the app mode: one page waiting -> its address with
    answer=<token>; several -> /__answers/choose; none -> the same page saying so; behind the launch key; 413 over
    16 MB before a byte is read; 415 for an image; 404 with the mode off; the chooser's pick redirects.
Nothing here writes the checkout's config/: the stores are pointed at a temporary tree.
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
for p in ("lib", "tests", "youtube/lib"):
    sys.path.insert(0, str(ROOT / p))
import answers         # noqa: E402
import drafts          # noqa: E402


class Stores(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        p = mock.patch.object(drafts, "STORE", os.path.join(self.td.name, "config", "drafts.json"))
        p.start()
        self.addCleanup(p.stop)


class BigDrafts(Stores):
    def test_a_big_value_in_a_file_of_its_own(self):
        answer = "```json\n" + json.dumps({"captions": [{"i": i, "chunks": [{"fa": "سلام" * 40}]} for i in range(7000)]},
                                          ensure_ascii=False) + "\n```"
        self.assertGreater(len(answer.encode("utf-8")), 2 * 1024 * 1024, "a whole video's answer, over the old cap")
        drafts.put("add:video", {"fields": {"v-ans": answer}, "i": 6})
        self.assertLess(os.path.getsize(drafts.STORE), 4096, "drafts.json holds only its place")
        side = os.listdir(os.path.join(self.td.name, "config", "drafts"))
        self.assertEqual(len(side), 1)
        self.assertEqual(drafts.get("add:video")["value"]["fields"]["v-ans"], answer)
        drafts.put("add:video", {"fields": {"v-ans": "short"}})       # small again: the side file goes
        self.assertEqual(os.listdir(os.path.join(self.td.name, "config", "drafts")), [])
        self.assertEqual(drafts.get("add:video")["value"]["fields"]["v-ans"], "short")
        drafts.put("add:video", {"fields": {"v-ans": answer}})
        self.assertTrue(drafts.drop("add:video"))
        self.assertEqual(os.listdir(os.path.join(self.td.name, "config", "drafts")), [], "dropped with its draft")

    def test_still_a_cap(self):
        with mock.patch.object(drafts, "MAX_VALUE", 1000):
            with self.assertRaises(ValueError):
                drafts.put("x", "y" * 2000)

    def test_the_pages_waiting(self):
        drafts.put("add:video", {"i": 5, "waiting": {"href": "/m/videos/add/", "title": "the video", "what": "x"}})
        drafts.put("add:doc", {"i": 1})
        drafts.put("bad", {"waiting": {"href": "//elsewhere.example/"}})        # never another site
        w = drafts.waiting()
        self.assertEqual([x["key"] for x in w], ["add:video"])
        self.assertEqual(w[0]["href"], "/m/videos/add/")
        drafts.put("add:video", {"i": 5})                                       # no longer waiting
        self.assertEqual(drafts.waiting(), [])


class SharedAnswers(Stores):
    def wait(self, key, href, title="t"):
        drafts.put(key, {"waiting": {"href": href, "title": title}})

    def test_one_page_waiting_takes_it(self):
        self.wait("add:video", "/m/videos/add/")
        r = answers.receive("﻿```json\n{}\n```".encode("utf-8"), "../../parseh-answer.json")
        self.assertEqual(r["for"], "add:video")
        self.assertEqual(r["name"], "parseh-answer.json", "no path in a name")
        self.assertTrue(answers.get(r["token"])["text"].startswith("```json"), "the BOM dropped")
        self.assertEqual(answers.open_url(r), "/m/videos/add/?answer=" + r["token"])
        self.assertEqual([a["token"] for a in answers.listing("add:video")], [r["token"]])
        self.assertTrue(answers.claim(r["token"]))
        self.assertEqual(answers.listing("add:video"), [], "claimed: never added twice")

    def test_several_or_none_ask_which(self):
        r0 = answers.receive(b"{}", "a.json")
        self.assertEqual(r0["for"], "")
        self.assertTrue(answers.open_url(r0).startswith("/__answers/choose?token="))
        self.assertEqual([a["token"] for a in answers.listing("any")], [r0["token"]], "given to nobody: offered")
        code, page, where = answers.choose_page(r0["token"])
        self.assertEqual(code, 200)
        self.assertIn("No page is waiting", page)
        self.wait("add:video", "/m/videos/add/", "Add a video")
        self.wait("llm:chunk:/youtube/v/abc/", "/youtube/v/abc/?x=1", "This video")
        r = answers.receive(b"{}", "b.json")
        self.assertEqual(r["for"], "")
        code, page, where = answers.choose_page(r["token"])
        self.assertIn("Add a video", page)
        self.assertIn("This video", page)
        code, page, where = answers.choose_page(r["token"], "llm:chunk:/youtube/v/abc/")
        self.assertEqual((code, where), (303, "/youtube/v/abc/?x=1&answer=" + r["token"]))
        self.assertEqual(answers.get(r["token"])["for"], "llm:chunk:/youtube/v/abc/")

    def test_text_only(self):
        for raw in (b"", b"   \n", b"PK\x03\x04\x00\x00binary", b"\xff\xd8\xff\xe0 jpeg"):
            with self.assertRaises(ValueError, msg=repr(raw[:8])):
                answers.receive(raw, "x")
        self.assertTrue(answers.type_ok("application/json; charset=utf-8"))
        self.assertTrue(answers.type_ok("text/plain"))
        self.assertFalse(answers.type_ok("image/png"))
        self.assertEqual(answers.choose_page("0" * 24)[0], 404)

    def test_kept_days_and_count(self):
        with mock.patch.object(answers, "MAX_KEPT", 3):
            toks = [answers.receive(b"{}", "%d.json" % i)["token"] for i in range(5)]
        self.assertEqual(len(os.listdir(answers.store_dir())), 3)
        self.assertIsNotNone(answers.get(toks[-1]))
        self.assertTrue(answers.drop(toks[-1]))
        self.assertIsNone(answers.get(toks[-1]))


class Coverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import ytpages
        cls.yt = ytpages
        tr = "\n".join("0:%02d\nسلام دنیا شماره %d" % (i * 2, i) for i in range(25))
        cls.caps = ytpages.parse_transcript_text(tr, "fa")
        cls.want = [c for c in cls.caps if not c["plain"]]

    def block(self, idx):
        return "```json\n" + json.dumps({"captions": [{"i": i, "start": self.want[i]["start"],
                                                       "chunks": [{"fa": self.want[i]["text"], "en": "x"}]}
                                                      for i in idx]}, ensure_ascii=False) + "\n```"

    def test_complete(self):
        c = self.yt.answer_coverage(self.caps, self.block(range(25)))
        self.assertEqual((c["want"], c["covered"], c["missing"], c["broken"]), (25, 25, [], []))

    def test_missing_named(self):
        c = self.yt.answer_coverage(self.caps, self.block([i for i in range(25) if i not in (3, 10, 11, 12)]))
        self.assertEqual(c["missing"], [3, 10, 11, 12])
        self.assertEqual(c["missing_text"], "[3], [10]–[12]")
        self.assertEqual(c["problems"], [], "a missing caption is not a problem: it is named")

    def test_later_block_adds(self):
        c = self.yt.answer_coverage(self.caps, self.block(range(0, 12)) + "\n\n" + self.block(range(12, 25)))
        self.assertEqual(c["covered"], 25)

    def test_cut_at_the_end(self):
        text = self.block(range(0, 12)) + "\n\n" + self.block(range(12, 25))[:-200]
        c = self.yt.answer_coverage(self.caps, text)
        self.assertEqual(c["covered"], 12, "the cut block is not counted")
        self.assertTrue(c["broken"] and "not closed" in c["broken"][0]["error"], c["broken"])

    def test_a_broken_block_does_not_hide_the_others(self):
        bad = "```json\n{\"captions\": [{\"i\": 20, \"start\"\n```"
        c = self.yt.answer_coverage(self.caps, self.block(range(0, 12)) + "\n\n" + bad)
        self.assertEqual(c["covered"], 12)
        self.assertTrue(any("block 2" in b["error"] for b in c["broken"]), c["broken"])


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

    def post(self, body, name="parseh-answer.json", ctype="application/json", key=True, srv=None):
        code, data, r = (srv or self.app).ask("POST", "/__answers/incoming?name=" + urllib.parse.quote(name), body,
                                              key=self.KEY if key else None, headers={"Content-Type": ctype})
        try:
            return code, json.loads(data.decode("utf-8")), r
        except ValueError:
            return code, data, r

    def draft(self, key, value):
        code, data, _r = self.app.ask("PUT", "/__drafts/" + urllib.parse.quote(key, safe=""), {"value": value}, key=self.KEY)
        self.assertEqual(code, 200, data)

    def drop(self, key):
        self.app.ask("DELETE", "/__drafts/" + urllib.parse.quote(key, safe=""), key=self.KEY)

    def test_none_one_several(self):
        code, j, _r = self.post('{"captions": []}'.encode())
        self.assertEqual(code, 200, j)
        self.assertEqual(j["waiting"], 0)
        self.assertTrue(j["open"].startswith("/__answers/choose?token="), j)
        code, page, _r = self.app.ask("GET", j["open"], key=self.KEY)
        self.assertEqual(code, 200)
        self.assertIn(b"No page is waiting", page)
        self.draft("add:video", {"i": 6, "waiting": {"href": "/m/videos/add/", "title": "Add a video"}})
        code, j, _r = self.post("```json\n{}\n```".encode(), ctype="text/plain")
        self.assertEqual((code, j["waiting"]), (200, 1), j)
        self.assertEqual(j["open"], "/m/videos/add/?answer=" + j["token"])
        code, data, _r = self.app.ask("GET", "/__answers/?for=add%3Avideo", key=self.KEY)
        listed = json.loads(data)["answers"]
        self.assertEqual([a["token"] for a in listed if a["for"] == "add:video"], [j["token"]])
        code, data, _r = self.app.ask("GET", "/__answers/" + j["token"], key=self.KEY)
        self.assertEqual(json.loads(data)["text"], "```json\n{}\n```")
        self.assertEqual(self.app.ask("POST", "/__answers/%s/claim" % j["token"], b"", key=self.KEY)[0], 200)
        code, data, _r = self.app.ask("GET", "/__answers/?for=add%3Avideo", key=self.KEY)
        self.assertNotIn(j["token"], [a["token"] for a in json.loads(data)["answers"]])
        self.draft("llm:chunk:/books/persian/x/reader/", {"copied": True, "waiting": {"href": "/books/persian/x/reader/",
                                                                                       "title": "This book"}})
        code, j, _r = self.post(b"{}")
        self.assertEqual(j["waiting"], 2)
        self.assertTrue(j["open"].startswith("/__answers/choose?token="))
        code, page, _r = self.app.ask("GET", j["open"], key=self.KEY)
        self.assertIn(b"Which page is this answer for?", page)
        self.assertIn(b"This book", page)
        code, _d, r = self.app.ask("GET", j["open"] + "&pick=" + urllib.parse.quote("llm:chunk:/books/persian/x/reader/"),
                                   key=self.KEY)
        self.assertEqual(code, 303)
        self.assertEqual(r.getheader("Location"), "/books/persian/x/reader/?answer=" + j["token"])
        self.drop("add:video")
        self.drop("llm:chunk:/books/persian/x/reader/")
        self.assertFalse((ROOT / "config" / "answers").exists() and
                         any(j["token"] in n for n in os.listdir(ROOT / "config" / "answers")),
                         "the checkout's config/ is never written")
        self.assertTrue((self.app.tmp / "config" / "answers" / (j["token"] + ".json")).exists())

    def test_refused_in_words(self):
        self.assertEqual(self.post(b"{}", key=False)[0], 403)
        code, j, _r = self.post(b"\x89PNG\r\n", ctype="image/png")
        self.assertEqual(code, 415, j)
        code, j, _r = self.post(b"PK\x03\x04\x00\xff\xfe", ctype="application/octet-stream")
        self.assertEqual(code, 400)
        self.assertIn("not text", j["error"])
        code, j, _r = self.post(b"")
        self.assertEqual(code, 400)
        self.assertEqual(self.app.ask("GET", "/__answers/incoming", key=self.KEY)[0], 405)

    def test_too_big_is_refused_before_it_is_read(self):
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", self.app.port, timeout=30)
        c.putrequest("POST", "/__answers/incoming?name=big.json")
        c.putheader("Cookie", "parseh_app_key=" + self.KEY)
        c.putheader("Content-Type", "application/json")
        c.putheader("Content-Length", str(answers.MAX_BYTES + 1))
        c.endheaders()
        r = c.getresponse()
        self.assertEqual(r.status, 413)
        self.assertIn("at most 16 MB", json.loads(r.read())["error"])
        c.close()

    def test_no_door_with_the_mode_off(self):
        self.assertEqual(self.post(b"{}", srv=self.off, key=False)[0], 404)
        self.assertEqual(self.off.ask("GET", "/__answers/")[0], 404)
        self.assertFalse((self.off.tmp / "config" / "answers").exists())

    def test_coverage_door(self):
        tr = "\n".join("0:%02d\nhello there number %d" % (i * 2, i) for i in range(5))
        ans = "```json\n" + json.dumps({"captions": [{"i": i, "chunks": [{"fa": "x"}]} for i in (0, 1, 3)]}) + "\n```"
        code, data, _r = self.app.ask("POST", "/youtube/api/coverage", {"transcript": tr, "lang": "en", "answer": ans},
                                      key=self.KEY)
        j = json.loads(data)
        self.assertEqual(code, 200, j)
        self.assertEqual((j["want"], j["covered"], j["missing"]), (5, 3, [2, 4]))
        code, data, _r = self.off.ask("POST", "/youtube/api/coverage", {"transcript": tr, "lang": "en", "answer": ans})
        self.assertEqual(code, 200, "the computer's add page asks it too")


if __name__ == "__main__":
    unittest.main()
