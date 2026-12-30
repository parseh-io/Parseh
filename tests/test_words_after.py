# SPDX-License-Identifier: GPL-3.0-or-later
"""After the answer, the study page helps as the readers do (a0.8.3; docs/words.md "After the answer",
docs/sync.md "A sentence read by a linked computer").

    python3 -m unittest discover -s tests -p test_words_after.py

  * the job kind `translate` (lib/syncjobs.py), between two installs in one process (tests/syncfake.py): what a
    computer says it translates, only with a translator that runs on it (the tests' made-up fixedline; a page-run one
    is never offered); a sentence read there and its line, credit and caution back; refused at once and in words by a
    computer that does not accept jobs or has no translator; never counted as busy, never on Settings -> Jobs, the
    activity list or the device's notifications; the sentence and its reading gone from the record once read;
  * the doors (lib/wordsafter.py): the readers' dictionary door with the gloss language's meanings, the word asked
    refused while the exercise is open; what the page is told of the linked computers; a job refused in words.
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
from test_sync_jobs import Jobs                 # noqa: E402  (two installs, the fake transport)
import noinstalls                               # noqa: E402
import syncjobs as J                            # noqa: E402

FIX = os.path.join(HERE, "fixtures", "translators")
FIXED = os.path.join(FIX, "fixedline.py")
PAGE = os.path.join(FIX, "pageline.py")
SENTENCE = "Il cane dorme sul divano rosso."


class Base(Jobs):
    def setUp(self):
        self.env = {k: os.environ.get(k) for k in ("PARSEH_TRANSLATORS", "PARSEH_FIXEDLINE_ABSENT")}
        os.environ["PARSEH_TRANSLATORS"] = FIXED
        os.environ.pop("PARSEH_FIXEDLINE_ABSENT", None)
        super().setUp()
        noinstalls.translators(self)        # the made-up ones above are all there is
        J.CAPS_FORCE.clear()
        self.switch(self.A, accept=True)
        self.switch(self.B, send=True)

    def tearDown(self):
        super().tearDown()
        for k, v in self.env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def ask(self, text=SENTENCE, a="it", b="en"):
        with self.on(self.B):
            return J.ask("translate", {"from": a, "to": b, "text": text}, "Translate a sentence", prefer=self.A.id)["id"]


class Translate(Base):
    def test_a_computer_says_the_directions_it_translates_with_a_translator_that_runs_on_it(self):
        with self.on(self.A):
            self.assertEqual(J._translate_dirs(), ["it-en"])
            self.assertEqual(J.op_caps(self.B.id, {}, None)[0]["caps"]["translate"], ["it-en"])
            self.assertTrue(J.can_here("translate", {"from": "it", "to": "en", "text": SENTENCE})[0])
            ok, why = J.can_here("translate", {"from": "fa", "to": "en", "text": "سلام"})
            self.assertFalse(ok)
            self.assertIn("has no translator for Persian into English", why)
        # a translator that runs IN A PAGE serves no job: nobody's page is open on the computer that takes it
        import tempfile
        import translators
        was = translators.MT_DIR
        with tempfile.TemporaryDirectory(prefix="parseh-wafter-mt-") as mt:
            translators.MT_DIR = mt
            try:
                os.makedirs(os.path.join(mt, "pageline"))
                with open(os.path.join(mt, "pageline", "it-en"), "w") as fh:
                    fh.write("made up\n")
                os.environ["PARSEH_TRANSLATORS"] = PAGE
                with self.on(self.A):
                    self.assertIn(("it", "en"), translators.installed())
                    self.assertEqual(J._translate_dirs(), [])
                    self.assertFalse(J.can_here("translate", {"from": "it", "to": "en", "text": SENTENCE})[0])
            finally:
                translators.MT_DIR = was

    def test_a_sentence_read_on_the_computer_comes_back_with_its_credit_and_caution(self):
        jid = self.ask()
        self.step(self.B)                    # offered, taken, run inline (INLINE), followed
        self.step(self.B)
        v = self.state(self.B, jid)
        self.assertEqual(v["state"], "done", v)
        r = v["result"]
        self.assertEqual(r["text"], "THE FIXED LINE OF THE MADE-UP TRANSLATOR")
        self.assertEqual(r["by"]["name"], "The made-up translator of the tests")
        self.assertEqual(r["by"]["reliability"], "THE MADE-UP TRANSLATOR'S OWN LINE ON ITS RELIABILITY.")
        self.assertEqual(v["taken_by_name"], "A")

    def test_refused_at_once_and_in_words(self):
        import time

        def heard():                         # what B last heard of A: that it accepts jobs and translates it -> en
            J._CAPS[self.A.id] = {"caps": {"accepts": True, "translate": ["it-en"]}, "at": time.time(), "name": "A"}
        self.switch(self.A, accept=False)
        heard()
        jid = self.ask()
        self.step(self.B)
        v = self.state(self.B, jid)
        self.assertEqual(v["state"], "failed")
        self.assertEqual(v["reason"], "A does not accept jobs")
        os.environ["PARSEH_FIXEDLINE_ABSENT"] = "1"
        self.switch(self.A, accept=True)
        heard()
        jid = self.ask()
        self.step(self.B)
        v = self.state(self.B, jid)
        self.assertEqual(v["state"], "failed")
        self.assertIn("A has no translator for Italian into English", v["reason"])

    def test_a_job_with_no_sentence_is_refused_and_no_translator_is_asked(self):
        import translators
        for args in ({"from": "it", "to": "en"}, {"from": "it", "to": "en", "text": " \n"}):
            self.assertIsNotNone(J._translate_args(args), "where the pair can be translated is asked without one")
            with mock.patch.object(translators, "translate", side_effect=AssertionError("asked")) as asked:
                with self.on(self.B):
                    jid = J.ask("translate", args, "Translate a sentence", prefer=self.A.id)["id"]
                self.step(self.B, 2)
                v = self.state(self.B, jid)
            self.assertEqual((v["state"], v["reason"], asked.called), ("failed", "no sentence to translate was sent", False), v)

    def test_a_button_is_never_busy_never_listed_never_announced_and_its_sentence_goes_once_read(self):
        jid = self.ask()
        with self.on(self.A):
            # A works on a heavy job for another: the sentence is still taken
            J._doc()["doing"]["held"] = {"id": "held", "kind": "book-build", "state": "taken", "asked_by": "x", "at": 0}
        self.step(self.B, 2)
        self.assertEqual(self.state(self.B, jid)["state"], "done")
        with self.on(self.B):
            self.assertEqual([j for j in J.jobs() if j["kind"] == "translate"], [])
            self.assertEqual(J.news(), [])
            self.assertEqual(J.activity_entries(lambda *a, **k: a, 3600), [])
            J.forget_result(jid)
            rec = J._doc()["asked"][jid]
            self.assertNotIn("text", rec["args"])
            self.assertIsNone(rec["result"])
            self.assertTrue(rec["hidden"])
        with self.on(self.A):
            self.assertEqual([j for j in J.jobs() if j["kind"] == "translate"], [])
            J._doc()["doing"].pop("held")
        self.step(self.B)                    # the computer is told to drop it: its copy of the reading goes too
        with self.on(self.A):
            self.assertNotIn(jid, J._doc()["doing"])

    def test_the_loop_looks_at_a_button_often(self):
        self.assertLess(J.QUICK_TICK, J.TICK)
        jid = self.ask()
        with self.on(self.B):
            self.assertTrue(J._quick_open())
        self.step(self.B, 2)
        with self.on(self.B):
            self.assertFalse(J._quick_open(), J.view(jid))


class Doors(Base):
    """lib/wordsafter.py, with a handler that answers as serve.py's does."""

    class H:
        def __init__(self, test):
            self.sent, self.test = [], test

        def send_json(self, obj, status=200):
            self.sent.append((status, obj))
            return obj

        def _method_not_allowed(self):
            self.sent.append((405, {}))

        def _lookup_answer(self, code, body, gloss, variety):
            self.test.asked = (code, body, gloss, variety)
            return {"ok": True, "available": True, "words": [{"word": body["text"], "hits": [
                {"headword": "dormire", "pos": "verb", "senses": ["to sleep"], "entry": None}]}], "pairs": []}

    def test_the_dictionary_door_is_the_readers_and_says_the_gloss_languages_meanings(self):
        import wordsafter
        h = self.H(self)
        wordsafter.api(h, "POST", "dict", {}, {"code": "it", "gloss": "en", "text": "dorme", "sentence": SENTENCE})
        status, out = h.sent[-1]
        self.assertEqual(status, 200)
        self.assertEqual(self.asked[0], "it")
        self.assertEqual(self.asked[1]["sentence"], SENTENCE)
        hit = out["words"][0]["hits"][0]
        self.assertEqual((hit["meanings"], hit["in"]), (["to sleep"], "en"))
        self.assertNotIn("entry", hit)
        wordsafter.api(h, "GET", "dict", {}, {})
        self.assertEqual(h.sent[-1][0], 405)

    def test_the_page_is_told_which_linked_computer_can_and_a_job_refused_in_words(self):
        import wordsafter
        h = self.H(self)
        with self.on(self.B):
            wordsafter.api(h, "GET", "live-where", {"code": "it", "gloss": "en"}, {})
            out = h.sent[-1][1]
            self.assertEqual(out["deadline"], wordsafter.DEADLINE)
            self.assertEqual([(c["name"], c["can"]) for c in out["computers"]], [("A", True)])
            wordsafter.api(h, "GET", "live-where", {"code": "fa", "gloss": "en"}, {})
            row = h.sent[-1][1]["computers"][0]
            self.assertEqual(row["can"], False)
            self.assertIn("A has no translator for Persian into English", row["why"])
            wordsafter.api(h, "POST", "live-ask", {}, {"code": "fa", "gloss": "en", "text": "سلام", "to": self.A.id})
            self.assertEqual(h.sent[-1][0], 409)
            self.assertIn("A has no translator for Persian into English", h.sent[-1][1]["error"])
            wordsafter.api(h, "POST", "live-ask", {}, {"code": "it", "gloss": "en", "text": SENTENCE, "to": self.A.id})
            status, asked = h.sent[-1]
            self.assertEqual(status, 200, asked)
        self.step(self.B, 2)
        with self.on(self.B):
            wordsafter.api(h, "GET", "live-job", {"id": asked["job"]}, {})
            got = h.sent[-1][1]
            self.assertEqual(got["state"], "done")
            self.assertEqual(got["result"]["text"], "THE FIXED LINE OF THE MADE-UP TRANSLATOR")
            self.assertEqual(got["name"], "A")
            # read once: the record holds the sentence no more
            self.assertIsNone(J._doc()["asked"][asked["job"]]["result"])
            J.set_switches(send=False)
            wordsafter.api(h, "POST", "live-ask", {}, {"code": "it", "gloss": "en", "text": SENTENCE, "to": self.A.id})
            self.assertEqual(h.sent[-1][0], 409)
            self.assertIn("Settings → Devices turns it on, under Jobs", h.sent[-1][1]["error"])


if __name__ == "__main__":
    unittest.main()
