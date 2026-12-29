# SPDX-License-Identifier: GPL-3.0-or-later
"""The Dictionary door glosses through the pages lane's sentence store (a0.8.7, docs/texts.md, docs/dictionary.md
"Glossing"): an entry's texts are split into sentences by texts.split and handed to texts.gloss_sentences under the
source "dictionary:<entry id>"; the store cuts them (texts.chunks) and stamps each record with what made it; the door
cuts nothing and keeps no gloss of its own, and reads back texts.sentence.  The page says what made a gloss (the
dictionary alone, where no translator was installed) and offers Gloss again where this install could do better.  A
device, where the store cannot gloss, sends the pages lane's gloss job (surface "sentences").  The store's task is
replaced by a recorder that writes records as the store would."""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))

import dictdoor                         # noqa: E402
import dictdoor_harness                 # noqa: E402
import draft                            # noqa: E402
import lookup                           # noqa: E402
import texts                            # noqa: E402


class GlossThroughTheStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ddg-")
        self.dicts = os.path.join(self.tmp, "dict")
        dictdoor_harness.fixture(self.dicts)
        self.was = (lookup.DICT_DIR, dictdoor.STORE, texts.STORE)
        lookup.DICT_DIR = self.dicts
        dictdoor.STORE = os.path.join(self.tmp, "kept")
        texts.STORE = os.path.join(self.tmp, "texts")
        self.e = dictdoor._owndict().entries("fa", "دست")[0]
        self.handed = []
        self.levels = ["dictionary"]
        self.doubt = False              # the two-translator line writes each chunk's doubt record (texts._record_of)

    def tearDown(self):
        lookup.DICT_DIR, dictdoor.STORE, texts.STORE = self.was
        shutil.rmtree(self.tmp, ignore_errors=True)

    def store(self, code, gloss, sentences, source, variety=None, again=False):
        """What texts.gloss_sentences does, without the engine: a record per sentence, stamped."""
        self.handed.append((code, gloss, list(sentences), source))
        self.again = again
        c = texts.code_of(code, variety)
        for x in sentences:
            rec = {"chunks": [dict({"fa": x, "en": "<%s>" % x}, **({"doubt": {"joint": "whole"}} if self.doubt else {}))],
                   "by": "parseh",
                   "made": {"levels": list(self.levels), "line": "L", "sources": "S1"}}
            if "translator" in self.levels:
                rec["translation"] = {"text": "T:" + x, "by": "fake"}
            texts.keep_sentence(c, gloss, x, rec, source)
        return "task-1"

    def press(self, now=("dictionary",), stamp="S1", again=False):
        with mock.patch.object(texts, "gloss_sentences", self.store), \
                mock.patch.object(texts, "here", lambda c, g, v=None: (sorted(now), stamp, True)), \
                mock.patch.object(draft, "_cut_all", side_effect=AssertionError("the door cut a text itself")):
            got = dictdoor.gloss("fa", self.e["id"], "en", again=again)
            entry = dictdoor.entry("fa", self.e["id"], "en")
        return got, entry

    def test_the_door_hands_the_store_its_sentences_and_cuts_nothing(self):
        self.assertFalse(hasattr(dictdoor, "_book_cut") or hasattr(dictdoor, "CUT_WAY"), "the door's own cutting")
        got, entry = self.press()
        self.assertEqual(got["task"], "task-1")
        (code, gloss, sentences, source), = self.handed
        self.assertEqual((code, gloss, source), ("fa", "en", "dictionary:" + self.e["id"]))
        want = [x for s in dictdoor._sentences(self.e) for para in texts.split(s["text"]) for x in para]
        self.assertEqual(sentences, want, "not the entry's texts split by texts.split")
        for s in dictdoor._sentences(self.e):
            g = entry["kept"]["gloss"][s["hash"]]
            self.assertEqual([c["fa"] for c in g["chunks"]],
                             [x for para in texts.split(s["text"]) for x in para], "the store's chunks not read")
        ix = texts._index("fa", "en")
        self.assertIn("dictionary:" + self.e["id"], ix["sources"], "the entry does not name its sentences")

    def test_made_with_the_dictionary_alone_is_said(self):
        # an install with no translator, on any computer: both answers mocked, the levels (press) and the line
        import glossing
        with mock.patch.object(glossing, "line_for", lambda c, g: {"joint": False, "similar": False}):
            _, entry = self.press()
        g = next(iter(entry["kept"]["gloss"].values()))
        self.assertTrue(g["alone"], "a gloss made with no translator not marked")
        self.assertEqual(g["better"], [])
        self.assertEqual(entry["kept"]["translation"], {})

    def test_a_record_made_without_the_measured_line_is_never_shown_as_the_full_gloss(self):
        # the look server, 12-26: 697 records made with a translator in levels, none with a doubt record -- the
        # two-translator line had not run (its translators were not found), and "translator in levels" said nothing
        import glossing
        self.levels = ["dictionary", "translator"]
        self.press(now=("dictionary", "translator"))
        for joint in (False, True):
            with mock.patch.object(texts, "here", lambda c, g, v=None: (["dictionary", "translator"], "S1", True)), \
                    mock.patch.object(glossing, "line_for", lambda c, g: {"joint": joint, "similar": False}):
                g = next(iter(dictdoor.entry("fa", self.e["id"], "en")["kept"]["gloss"].values()))
            self.assertFalse(g["alone"])
            self.assertFalse(g["measured"], "a gloss made without the two translators' line shown as the full gloss")
            self.assertEqual(any("both translators, installed since" in w for w in g["better"]), joint, g["better"])
            self.assertFalse(any("line" in w for w in g["better"]), g["better"])      # our word, not the reader's
        self.doubt = True               # Gloss again, now that the line runs here
        with mock.patch.object(glossing, "line_for", lambda c, g: {"joint": True, "similar": False}):
            self.handed = []
            self.press(now=("dictionary", "translator"), again=True)
        self.assertTrue(self.handed, "Gloss again did not reach the store")
        with mock.patch.object(texts, "here", lambda c, g, v=None: (["dictionary", "translator"], "S1", True)), \
                mock.patch.object(glossing, "line_for", lambda c, g: {"joint": True, "similar": False}):
            g = next(iter(dictdoor.entry("fa", self.e["id"], "en")["kept"]["gloss"].values()))
        self.assertTrue(g["measured"])
        self.assertEqual(g["better"], [])

    def test_the_time_is_said_before_a_press(self):
        # the coordinator, 12-26: the two translators' line takes ~5.5 s a sentence; the press says its time first,
        # from the reader's own kept pace, and asks where it is long or not timed yet
        import glossjob
        n = sum(len(dictdoor._parts(s["text"])) for s in dictdoor._sentences(self.e))
        with mock.patch.object(glossjob, "pace_kept", lambda sig: None):
            est = dictdoor.gloss_estimate("fa", self.e["id"], "en")
        self.assertEqual((est["sentences"], est["seconds"], est["ask"]), (n, None, True))
        self.assertIn("not timed", est["say"])
        with mock.patch.object(glossjob, "pace_kept", lambda sig: {"s_per_word": 100.0, "at": 0}), \
                mock.patch.object(glossjob, "write_cost", lambda c, g: None):
            est = dictdoor.gloss_estimate("fa", self.e["id"], "en")
        self.assertEqual(est["seconds"], 100.0 * est["words"])
        self.assertTrue(est["ask"])
        self.assertIn("on this computer", est["say"])
        self.assertTrue(est["say"].startswith("About"), est["say"])
        with mock.patch.object(glossjob, "pace_kept", lambda sig: {"s_per_word": 0.01, "at": 0}), \
                mock.patch.object(glossjob, "write_cost", lambda c, g: None):
            self.assertFalse(dictdoor.gloss_estimate("fa", self.e["id"], "en")["ask"])

    def test_the_time_left_never_grows_from_a_fast_start(self):
        # driven 12-26: 145 sentences in the first minute, then 3.5 s each; the average since the start said
        # "about 6, 10, 13, 15, 17 minutes left".  The pair's kept pace first, then this press's own, lately
        import glossjob
        ss = ["یک دو"] * 900                                   # 2 words a sentence
        clock = [1000.0]
        with mock.patch.object(dictdoor.time, "time", lambda: clock[0]), \
                mock.patch.object(glossjob, "pace_kept", lambda sig: {"s_per_word": 2.0, "at": 0}):
            said = []
            for t, done in ((0, 0), (60, 145), (120, 160), (180, 177), (240, 194), (300, 211), (360, 228)):
                clock[0] = 1000.0 + t
                said.append(dictdoor._seconds_left("T1", done, 900, ss, "sig"))
        self.assertEqual(said[0], 4.0 * 900)                    # the kept pace: 2 words at 2 s
        self.assertEqual(said[1], 4.0 * (900 - 145))           # 60 s timed is not enough of this press
        later = said[2:]
        self.assertTrue(all(b <= a for a, b in zip(later, later[1:])), later)
        self.assertGreater(later[-1], 3.0 * (900 - 228))       # about 3.5 s a sentence, not the fast start's 0.4
        clock[0] = 2000.0                                       # slower than the kept pace: this press's own
        with mock.patch.object(dictdoor.time, "time", lambda: clock[0]), \
                mock.patch.object(glossjob, "pace_kept", lambda sig: {"s_per_word": 0.5, "at": 0}):
            for t, done in ((0, 0), (120, 12), (240, 24)):
                clock[0] = 2000.0 + t
                last = dictdoor._seconds_left("T2", done, 100, ss, "sig")
        self.assertEqual(last, 10.0 * 76)

    def test_the_time_said_in_two_lines(self):
        # the coordinator, 12-26: "About 44 minutes for 460 sentences on this computer. 461 are already glossed and
        # not counted." first; how it was reckoned on a second, quieter line
        import glossjob
        with mock.patch.object(dictdoor, "_already", lambda *a: 461), \
                mock.patch.object(glossjob, "pace_kept", lambda sig: {"s_per_word": 100.0, "at": 0}), \
                mock.patch.object(glossjob, "write_cost", lambda c, g: None):
            est = dictdoor.gloss_estimate("fa", self.e["id"], "en")
        n = est["sentences"]
        self.assertRegex(est["say"], r"^About .+ for %d sentences on this computer\. 461 are already glossed and not "
                                     r"counted\.$" % n)
        self.assertNotIn("(", est["say"])
        self.assertEqual(est["say_more"], "Reckoned from the last gloss, with what is installed.")

    def test_a_press_says_what_it_leaves_already_glossed(self):
        self.press()                                            # every sentence in the store
        texts_ = dictdoor._sentences(self.e)
        n = sum(len(dictdoor._parts(s["text"])) for s in texts_)
        est = dictdoor.gloss_estimate("fa", self.e["id"], "en")
        self.assertEqual((est["sentences"], est["already"]), (0, n))

    def test_glossed_again_with_the_same_translators_is_quick_and_leaves_no_pace(self):
        # driven 12-26: 263 sentences glossed again on the same translators took 54 s (17 minutes were said), and
        # that press's pace would have promised the next fresh one far too little
        import glossjob
        import tasks
        sig = dictdoor._sig("fa", "en")
        ss = [x for s_ in dictdoor._sentences(self.e) for x in dictdoor._parts(s_["text"])]
        recs = {x: {"chunks": [{"fa": x, "en": "e"}], "by": "parseh", "made": {"line": sig, "levels": ["dictionary"]}}
                for x in ss[:2]}
        with mock.patch.object(texts, "sentence", lambda c, g, x: recs.get(x)):
            fresh, same = dictdoor._fresh("fa", "en", ss)
        self.assertEqual((len(fresh), same), (len(ss) - 2, 2))
        kept = {}
        dictdoor._press_kept("T7", 0)                           # a press with no fresh sentence: no pace from it
        rec = {"id": "T7", "state": "done", "at": 1000.0, "ended": 1054.0, "done": 263, "total": 263, "code": "fa",
               "gloss": "en", "resume": {"kind": "textgloss", "sentences": ["یک دو"] * 263}}
        with mock.patch.object(tasks, "find", lambda **f: [rec]), \
                mock.patch.object(glossjob, "pace_kept", lambda s_: kept.get(s_)), \
                mock.patch.object(glossjob, "_pace_keep", lambda s_, r: kept.__setitem__(s_, r)):
            dictdoor._pace_from_presses("fa", "en")
            self.assertEqual(kept, {})
            with mock.patch.object(tasks, "get", lambda tid: dict(rec)), \
                    mock.patch.object(glossjob, "_pace_keep", lambda s_, r: kept.__setitem__("by the page", r)):
                dictdoor.glossed("fa", self.e["id"], "en", "T7")        # the page watching it end: no pace either
            self.assertEqual(kept, {})
            dictdoor._press_kept("T7", 100)                     # 100 fresh words: the pace is theirs
            dictdoor._pace_from_presses("fa", "en")
            self.assertEqual(kept[sig]["s_per_word"], 54.0 / 100)

    def test_a_press_on_a_computer_glosses_every_text_of_its_language(self):
        # no cap of texts on a computer (Stop keeps what is done); a device sends GLOSS_MAX a job
        with mock.patch.object(dictdoor, "GLOSS_MAX", 1):
            got, _ = self.press()
        self.assertEqual(got["left"], 0)
        self.assertEqual(len(self.handed[0][2]), sum(len(dictdoor._parts(s["text"])) for s in dictdoor._sentences(self.e)))

    def test_a_press_no_page_watched_still_times_the_next(self):
        # driven 12-26: 277 sentences ended with no page polling; the next estimate said "not timed yet"
        import glossjob
        import tasks
        kept = {}
        rec = {"id": "T1", "state": "done", "at": 1000.0, "ended": 1100.0, "done": 4, "total": 4, "code": "fa",
               "gloss": "en", "resume": {"kind": "textgloss", "sentences": ["یک دو", "سه چهار", "پنج", "شش"]}}
        with mock.patch.object(tasks, "find", lambda **f: [rec]), \
                mock.patch.object(glossjob, "pace_kept", lambda sig: kept.get(sig)), \
                mock.patch.object(glossjob, "_pace_keep", lambda sig, r: kept.__setitem__(sig, r)):
            dictdoor._pace_from_presses("fa", "en")
            self.assertEqual(list(kept.values()), [{"s_per_word": 100.0 / 6, "at": 1100.0}])
            kept.clear()
            dictdoor._pace_from_presses("fa", "en")             # a stopped press: its sentences done, by share
            rec.update(state="stopped", done=2)
            kept.clear()
            dictdoor._pace_from_presses("fa", "en")
            self.assertEqual(list(kept.values())[0]["s_per_word"], 100.0 / 3)

    def test_one_press_at_a_time(self):
        # driven 12-26: a second press while one ran; the door follows the running one instead of starting another
        import tasks
        ss = [x for s in dictdoor._sentences(self.e) for x in dictdoor._parts(s["text"])]
        mine = {"source": "dictionary:" + self.e["id"], "gloss": "en", "sentences": ss[:1]}
        live = [{"id": "T9", "state": "running", "resume": mine}]
        with mock.patch.object(tasks, "live", lambda: live):
            got, _ = self.press()
        self.assertEqual((got["task"], self.handed), ("T9", []))
        # not this entry's: another's sentences under the same row number, or the same ones into another language
        for other in (dict(mine, sentences=["یک جملهٔ دیگر."]), dict(mine, sentences=ss[:1] + ["یک جملهٔ دیگر."]),
                      dict(mine, gloss="it"), dict(mine, sentences=[])):
            with mock.patch.object(tasks, "live", lambda: [dict(live[0], resume=other)]):
                self.assertIsNone(dictdoor._running(self.e, "fa", self.e["id"], "en"), other)
        with mock.patch.object(tasks, "live", lambda: [dict(live[0], resume=dict(mine, sentences=["یک جملهٔ دیگر."]))]):
            got, _ = self.press()
        self.assertEqual(got["task"], "task-1")

    def test_stop_and_the_pace_a_press_keeps(self):
        import glossjob
        import tasks
        src = "dictionary:" + self.e["id"]
        rec = {"id": "T1", "state": "running", "done": 3, "total": 9, "at": 1000.0, "line": "Glossing", "code": "fa",
               "gloss": "en", "resume": {"kind": "textgloss", "source": src, "code": "fa", "gloss": "en",
                                         "sentences": ["یک دو", "سه چهار پنج"]}}
        with mock.patch.object(tasks, "get", lambda tid: dict(rec) if tid == "T1" else None), \
                mock.patch.object(tasks, "stop", lambda tid: dict(rec, state="stopped")) as _st, \
                mock.patch.object(dictdoor, "_sentences_of", lambda e, c: {"یک دو", "سه چهار پنج"}), \
                mock.patch.object(dictdoor.time, "time", lambda: 1030.0):
            g = dictdoor.glossed("fa", self.e["id"], "en", "T1")
            self.assertEqual((g["done"], g["total"], g["left_say"]), (3, 9, "about a minute"))   # 10 s a sentence
            self.assertEqual(dictdoor.gloss_stop("fa", self.e["id"], "T1")["state"], "stopped")
            with self.assertRaises(dictdoor.DoorError):
                dictdoor.gloss_stop("fa", "fa.wiktionary:999999", "T1")                         # another entry's
        kept = []
        done = dict(rec, state="done", done=9, total=9, ended=1050.0)
        with mock.patch.object(tasks, "get", lambda tid: dict(done)), \
                mock.patch.object(tasks, "find", lambda **f: [dict(done)]), \
                mock.patch.object(glossjob, "pace_kept", lambda sig: kept[-1][1] if kept else None), \
                mock.patch.object(glossjob, "_pace_keep", lambda sig, r: kept.append((sig, r))):
            dictdoor.glossed("fa", self.e["id"], "en", "T1")
            dictdoor.glossed("fa", self.e["id"], "en", "T1")                                     # kept once
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0][1]["s_per_word"], 50.0 / 5)

    def test_a_device_never_says_it_could_gloss_better(self):
        import texts
        from unittest import mock
        import appmode
        rec = {"chunks": [{"fa": "x", "en": "y"}], "by": "parseh", "made": {"levels": ["dictionary"], "sources": "the computer's"}}
        now = (["dictionary"], "the device's", True)
        self.assertEqual(texts.better("fa", "en", rec, None, now), ["the dictionaries changed"])
        with mock.patch.object(appmode, "on", lambda: True):
            self.assertEqual(texts.better("fa", "en", rec, None, now), [])

    def test_gloss_again_offered_where_this_install_does_better_and_done_by_the_store(self):
        self.press()
        with mock.patch.object(texts, "here", lambda c, g, v=None: (["dictionary", "translator"], "S2", True)):
            entry = dictdoor.entry("fa", self.e["id"], "en")
        g = next(iter(entry["kept"]["gloss"].values()))
        self.assertIn("the dictionaries changed", g["better"])
        self.assertTrue(any("installed since it was glossed" in w for w in g["better"]), g["better"])
        self.handed = []
        self.levels = ["dictionary", "translator"]
        self.press(now=("dictionary", "translator"), stamp="S2", again=True)
        self.assertTrue(self.handed and self.again is True, "Gloss again did not reach the store with again")
        self.assertEqual(len(self.handed[0][2]),
                         sum(len(dictdoor._parts(s["text"])) for s in dictdoor._sentences(self.e)))

    def test_the_translation_above_its_chunks_comes_from_the_store(self):
        self.levels = ["dictionary", "translator"]
        with mock.patch.object(dictdoor, "_translator_name", lambda pid: "Fake translator"):
            _, entry = self.press(now=("dictionary", "translator"))
        s = dictdoor._sentences(self.e)[0]
        t = entry["kept"]["translation"][s["hash"]]
        self.assertEqual(t["by"], {"id": "fake", "name": "Fake translator"})
        self.assertEqual(t["text"], " ".join("T:" + x for para in texts.split(s["text"]) for x in para))
        g = entry["kept"]["gloss"][s["hash"]]
        self.assertFalse(g["alone"])

    def test_the_page_follows_a_gloss_through_the_door(self):
        # driven 12-26 on the look server: GET glossed answered 500 ("_glossed_in() takes 0 positional arguments"),
        # _api's argument of the same name standing where the door's own glossed() was meant, so a gloss the page
        # followed on a computer never showed its end
        from urllib.parse import quote
        got = {}

        class H:
            path = "/dictionary/api/glossed?lang=fa&id=%s&to=en&task=t" % quote(self.e["id"])

            def send_json(self, d, status=200):
                got.update(d, status=status)
        dictdoor.route(H(), "GET", "/dictionary/api/glossed", glossed=lambda: {})
        self.assertEqual((got.get("status"), got.get("ok")), (200, True), got)
        self.assertIn("gloss", got)
        got.clear()
        H.path = "/dictionary/api/langs"
        dictdoor.route(H(), "GET", "/dictionary/api/langs", glossed=lambda: {"fa": "it"})
        self.assertEqual((got.get("status"), got.get("ok")), (200, True), got)
        self.assertEqual(next(x for x in got["langs"] if x["code"] == "fa")["to"], "it", "the books' language reaches it")

    def test_a_computer_that_cannot_gloss_the_pair_sends_the_gloss_job(self):
        def cannot(*a, **k):
            raise ValueError("Parseh cannot gloss this pair on this computer")
        with mock.patch.object(texts, "gloss_sentences", cannot):
            got = dictdoor.gloss("fa", self.e["id"], "en", None, h=object(), body={})
        self.assertEqual(got[0], "lend")
        self.assertIn("cannot gloss", got[2])

    def test_a_device_never_glosses_itself_it_sends_the_gloss_job(self):
        def here(*a, **k):
            raise AssertionError("the device ran Parseh's engine")
        with mock.patch.object(texts, "gloss_sentences", here), mock.patch.object(dictdoor, "on_device", lambda: True):
            got = dictdoor.gloss("fa", self.e["id"], "en", None, h=object(), body={})
        kind, args, why = got
        self.assertEqual(kind, "lend")
        self.assertNotIn("again", args)
        self.assertEqual(args["surface"], "sentences")
        self.assertEqual(args["source"], "dictionary:" + self.e["id"])
        self.assertEqual((args["code"], args["gloss"]), ("fa", "en"))
        self.assertTrue(args["sentences"])
        self.assertIn("computer", why)


if __name__ == "__main__":
    unittest.main()
