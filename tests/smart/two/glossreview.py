# SPDX-License-Identifier: GPL-3.0-or-later
"""The review asked from a DEVICE (the app mode), prepared on a computer it is paired with, between two REAL installs
over real TLS (tests/sync_harness.py), as tests/test_gloss_jobs_end_to_end.py does a glossing.  B is the device: it
holds a glossed Persian book with doubts recorded; A is the computer.  B's own reader door (__review/) sends
"prepare": A gets the book by the exchange and makes the folder in ITS tree; a scripted assistant writes one answer
there; B sends "take", and B's ch1.tex and reader carry the corrected gloss.  And a DICTIONARY ENTRY only B has, glossed
on B alone, whose row in A's own build of the same dictionary is another word, glossed and under review there; and a TEXT both have, glossed on B alone: the job itself brings A the glosses, no sync before it."""
import http.client
import json
import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "tests")
from two.pairing import Install  # noqa: E402
from two import exchange as test_sync_end_to_end  # noqa: E402
from two.jobs import until, switches  # noqa: E402
import test_glossdoubt as D  # noqa: E402
import test_glossreview_sent as S  # noqa: E402
import texwrite as X  # noqa: E402

KEY = "review-e2e-key-0123456789abcdefghijklmn"
DOOR = "/books/persian/mini-fa/reader/__review/"
FAKE = {"deadline": 20, "caps_ttl": 1, "timeout": 10, "caps": {"reader": True}}


def doubtful_book(tree):
    """The fixture book in the device's shelf, its first chunk recorded as one Parseh was not sure of."""
    import glossjob
    import glossland
    import mobile_harness
    d = Path(tree) / "root" / "books" / "persian" / "mini-fa"
    shutil.copytree(D.FA, d, ignore=shutil.ignore_patterns("reader", "*.pdf", "*.aux", "*.log", "*.toc"))
    first, last = glossjob.whole("book", str(d))
    _ctx, units = glossland._units("book", str(d), first, last)
    u, c = next((u, c) for u in units for c in u["chunks"] if c["fa"].strip() and c["vals"]["en"].strip())
    doc = {"v": 1, "chapters": {}, "names": {"v": glossjob.NAMES_V, "names": [], "book_names": {}},
           "chunks": {"%s#%s" % (u["key"], c["j"]): D.record(c, D.doubt(silent=True))}}
    (d / glossjob.RECORD).write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    mobile_harness.built_reader(d)
    return d, c


class Device(Install):
    """An install in the app mode, asked as its app asks: with the launch key's cookie."""
    def post(self, path, body=None, host=None, **kw):
        return ask(self, "POST", path, body)


def ask(inst, method, route, body=None):
    import appmode
    real = http.client.HTTPConnection.request

    def request(self, m, r, body=None, headers=None, **kw):
        return real(self, m, r, body=body, headers=dict(headers or {}, Cookie="%s=%s" % (appmode.KEY_COOKIE, KEY)), **kw)
    with mock.patch.object(http.client.HTTPConnection, "request", request):
        return test_sync_end_to_end.ask(inst, method, route, body)


class ReviewFromADevice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp(prefix="review-e2e-")
        import dictdoor_harness
        dictdoor_harness.fixture(os.path.join(cls.base, "B", "dict"))      # the device's dictionaries
        # the computer's: the same one of another build, row 1 another word -- and a folder of its own, or the server
        # would read the dictionaries of the copy the test runs in
        S.rebuilt(os.path.join(cls.base, "A", "dict"))
        cls.A = Install(cls.base, "A", env={"SYNC_JOBS_FAKE": json.dumps(FAKE)})
        cls.B = Device(cls.base, "B", env={"SYNC_JOBS_FAKE": json.dumps(FAKE), "PARSEH_APP": "android",
                                                 "PARSEH_APP_KEY": KEY, "PARSEH_APP_NAME": "Phone"})
        try:
            cls.A.wait()
            cls.B.wait()
            st, offer = cls.A.dev("pair-start")
            assert st == 200, offer
            st, out = cls.B.dev("pair-enter", {"code": offer["said"], "address": "127.0.0.1:%d" % cls.A.port,
                                               "fingerprint": offer["fingerprint"]})
            assert st == 200, out
            cls.A_id = out["partner"]["id"]
        except Exception:
            cls.tearDownClass()
            raise
        switches(cls.B, send=True)
        switches(cls.A, send=False, accept=True)
        cls.book, cls.chunk = doubtful_book(cls.B.tree)

    @classmethod
    def tearDownClass(cls):
        for i in (getattr(cls, "A", None), getattr(cls, "B", None)):
            if i:
                i.stop()
        shutil.rmtree(cls.base, ignore_errors=True)

    def ended(self, jid):
        def look():
            st, j = ask(self.B, "GET", "/__jobs/state?id=" + jid)
            self.assertEqual(st, 200, j)
            return j["state"] in ("done", "failed", "cancelled") and j
        j = until("the job ended", look, wait=120)
        self.assertEqual(j["state"], "done", j)
        return j

    def send(self, what, door=DOOR, **body):
        st, out = ask(self.B, "POST", door + what, dict(body, send_to=self.A_id))
        self.assertEqual(st, 202, out)
        return self.ended(out["job"]["id"])

    def test_the_review_from_the_device_and_back(self):
        st, s = ask(self.B, "POST", DOOR + "state", {"count": 5})
        self.assertTrue(s.get("ok") and s.get("device"), s)
        self.assertEqual(s["chunks"], 1, s)
        self.assertEqual([c["id"] for c in s["sends"]], [self.A_id], s)
        r = self.send("prepare", count=5)["result"]
        folder = Path(r["folder"])
        self.assertTrue(str(folder).startswith(str(Path(self.A.tree).resolve())) or
                        str(folder).startswith(str(self.A.tree)), "not in the computer's tree: %s" % folder)
        self.assertFalse((Path(self.B.tree) / "review").exists(), "a folder made on the device")
        asked = [json.loads(x) for x in (folder / "chunks.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([a["fa"] for a in asked], [self.chunk["fa"]])
        st, s = ask(self.B, "POST", DOOR + "state", {"count": 5})
        self.assertEqual(s["prepare_job"]["result"]["folder"], str(folder), "opened again, the dialog lost it")
        (folder / "answers.jsonl").write_text(json.dumps(
            {"id": asked[0]["id"], "fa": asked[0]["fa"], "en": "reviewed there", "class": "free"},
            ensure_ascii=False) + "\n", encoding="utf-8")
        got = self.send("take")["result"]
        self.assertEqual(len(got["changed"]), 1, got)
        until("the corrected gloss on the device", lambda: any(
            r.get("en") == "reviewed there" for r in X.read_chunks(str(self.book / "ch1.tex"))), wait=60)
        until("and in its reader", lambda: "reviewed there" in (self.book / "reader" / "index.html").read_text(
            encoding="utf-8"), wait=60)
        st, s = ask(self.B, "POST", DOOR + "state", {"count": 5})
        self.assertEqual(s["chunks"], 0, "the passage reviewed there is still offered here: %r" % s)

    def test_an_entry_glossed_on_the_device_alone(self):
        import texts
        st, got = ask(self.B, "GET", "/dictionary/api/search?lang=it&q=casa")
        self.assertEqual(st, 200, got)
        eid = next(g for g in got["groups"] if g["source"] == "it.wiktionary")["entries"][0]["id"]
        s, there = "Edificio destinato ad abitazione.", os.path.join(self.A.tree, "texts")
        with mock.patch.object(texts, "STORE", os.path.join(self.B.tree, "texts")), mock.patch.object(texts, "_touch"):
            texts.keep_sentence("it", "en", s, {"chunks": [
                {"fa": "Edificio", "en": "building"},
                {"fa": "destinato ad abitazione.", "en": "for a dwelling", "doubt": D.doubt(silent=True)}],
                "by": "parseh", "made": {"levels": ["dictionary"]}}, "dictionary:%s" % eid)
        door, who = "/dictionary/api/review/", {"lang": "it", "id": eid, "to": "en"}
        # on the computer that row is informatica, glossed, and its own page has prepared a review of it
        st, got = test_sync_end_to_end.ask(self.A, "GET", "/dictionary/api/entry?lang=it&to=en&id=" + eid)
        self.assertEqual((st, got.get("headword")), (200, "informatica"), got)
        with mock.patch.object(texts, "STORE", there):
            self.assertIsNone(texts.sentence("it", "en", s), "the computer has it already: nothing is proved")
            with mock.patch.object(texts, "_touch"):
                info = S.gloss_informatica(eid)
        st, own = test_sync_end_to_end.ask(self.A, "POST", door + "prepare", dict(who, count=5))
        self.assertTrue(own.get("ok"), own)
        kept = {n: (Path(own["folder"]) / n).read_bytes() for n in ("chunks.jsonl", "answers.jsonl", "REVIEW.md")}
        r = self.send("prepare", door, count=5, **who)["result"]
        self.assertIn("the glosses of a dictionary entry", r["request"])
        folder = Path(r["folder"])
        line, = [json.loads(x) for x in (folder / "chunks.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual((line["fa"], line["now"]["en"]), ("destinato ad abitazione.", "for a dwelling"))
        (folder / "answers.jsonl").write_text(json.dumps({"id": line["id"], "fa": line["fa"], "en": "meant to be lived in",
                                                          "class": "free"}) + "\n", encoding="utf-8")
        self.assertEqual(len(self.send("take", door, **who)["result"]["changed"]), 1)

        def here():
            with mock.patch.object(texts, "STORE", os.path.join(self.B.tree, "texts")):
                return texts.sentence("it", "en", s)["chunks"][1]["en"] == "meant to be lived in"
        until("the corrected gloss on the device", here, wait=60)
        # and informatica is as it was: its gloss, its folder, and no change listed on its page
        self.assertNotEqual(str(folder), own["folder"])
        with mock.patch.object(texts, "STORE", there):
            self.assertEqual(texts.sentence("it", "en", S.INFO), info)
        self.assertEqual({n: (Path(own["folder"]) / n).read_bytes() for n in kept}, kept)
        st, got = test_sync_end_to_end.ask(self.A, "POST", door + "state", dict(who, count=5))
        self.assertEqual((got["folder"], got["asked"], got["applied"]), (own["folder"], 1, []), got)

    def test_a_text_glossed_on_the_device_alone(self):
        import texts
        s, a, b = "Il gatto dorme.", os.path.join(self.A.tree, "texts"), os.path.join(self.B.tree, "texts")
        st, got = ask(self.B, "POST", "/texts/api/new", {"text": s, "code": "it", "gloss": "en", "title": "Gatto"})
        self.assertEqual(st, 200, got)
        t = got["text"]
        # both have the text, and the sync its making started is over: its glosses, written after, are on the device alone
        # (the job fetches the text's own unit, never its sentences')
        until("the text on the computer", lambda: os.path.isfile(os.path.join(a, t["folder"], t["id"] + ".json")), wait=60)
        time.sleep(4)
        with mock.patch.object(texts, "STORE", b), mock.patch.object(texts, "_touch"):
            texts.keep_sentence("it", "en", s, {"chunks": [
                {"fa": "Il gatto", "en": "the cat"}, {"fa": "dorme.", "en": "is asleep", "doubt": D.doubt(silent=True)}],
                "by": "parseh", "made": {"levels": ["dictionary"]}}, "")
        with mock.patch.object(texts, "STORE", a):
            self.assertIsNone(texts.sentence("it", "en", s), "the computer has it already: nothing is proved")
        door, who = "/texts/api/review/", {"folder": t["folder"], "id": t["id"]}
        r = self.send("prepare", door, count=5, **who)["result"]
        folder = Path(r["folder"])
        line, = [json.loads(x) for x in (folder / "chunks.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual((line["fa"], line["now"]["en"]), ("dorme.", "is asleep"))
        (folder / "answers.jsonl").write_text(json.dumps({"id": line["id"], "fa": line["fa"], "en": "sleeps",
                                                          "class": "free"}) + "\n", encoding="utf-8")
        self.assertEqual(len(self.send("take", door, **who)["result"]["changed"]), 1)

        def here():
            with mock.patch.object(texts, "STORE", b):
                return texts.sentence("it", "en", s)["chunks"][1]["en"] == "sleeps"
        until("the corrected gloss on the device", here, wait=60)
