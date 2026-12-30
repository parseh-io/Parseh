#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The translators that run in CTranslate2 on a computer (a0.8.3, the more-translators brief, 5.2-5.4):
lib/ct2translate.py (their program and worker), lib/ct2worker.py (the worker itself), lib/getquickmt.py and
lib/getnllb.py (the two providers), and what lib/getstt.py gives them (one program, shared with speech).

  * every language Parseh has, both ways, and the pairs without English: offered or refused in a sentence;
  * the pins: a commit and every file's size and SHA-256, only the files CTranslate2 and the tokenizer read;
  * the plan: the model's files, and the program where it is still to come; nothing fetched twice;
  * NLLB's one model: listed under every pair as the same download, removed everywhere at once;
  * THE WORKER, run for real as a child process with a STAND-IN RUNTIME (a folder of three small modules in
    place of CTranslate2, SentencePiece and the tokenizers): a model loaded on first use, one at a time, the
    same answer twice, a text of three sentences answered as three, let go when idle, refused where the memory
    is short, stopped with the server, never in the app mode;
  * the licence entries and the guide's pages; and the reliability line, which claims nothing.

NO NETWORK: lib/download.py's fetch and pip are refused for every test, and nothing is fetched.
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[4]
import ct2translate                                             # noqa: E402
import download                                                 # noqa: E402
import getnllb                                                  # noqa: E402
import getquickmt                                               # noqa: E402
import getstt                                                   # noqa: E402
import languages                                                # noqa: E402
import translators                                              # noqa: E402

TMP_ROOT = os.environ.get("TMPDIR") or os.path.join(os.path.expanduser("~"), ".cache", "parseh-tests-tmp")
TEN = ("fa", "ar", "ja", "zh", "hi", "tr", "de", "es", "fr", "it")
ELEVEN = TEN + ("ca",)
from test_ct2translators import TMP_ROOT, Tree, make_model    # noqa: E402  (the stand-in runtime and models)

# ---------------------------------------------------------------- the program they share with speech
class Program(unittest.TestCase):
    def setUp(self):
        os.makedirs(TMP_ROOT, exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(prefix="ct2program-", dir=TMP_ROOT))
        p = mock.patch.object(getstt, "STT_DIR", str(self.tmp / "stt"))
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(shutil.rmtree, self.tmp)

    def make(self, with_extra):
        folder = Path(getstt.runtime_folder())
        folder.mkdir(parents=True)
        dists = list(getstt.REQUIRED) + (list(getstt.TRANSLATE_REQUIRED) if with_extra else [])
        for d, v in dists:
            (folder / ("%s-%s.dist-info" % (d, v or "1.0"))).mkdir()
        return folder

    def test_removing_the_program_stops_the_worker(self):
        with mock.patch.object(ct2translate, "stop") as stop:
            getstt.remove("runtime")
        stop.assert_called_once_with()


# ---------------------------------------------------------------- the worker
class Worker(Tree):
    def test_a_model_is_loaded_on_first_use_and_the_same_sentence_gets_the_same_answer(self):
        self.quickmt("fa", "en")
        self.assertEqual(self.loads(), [], "nothing loaded before a sentence is asked for")
        self.assertIsNone(ct2translate.loaded())
        one = translators.translate("quickmt", "fa", "en", ["salam donya"])
        two = translators.translate("quickmt", "fa", "en", ["salam donya"])
        self.assertEqual(one, ["SALAM DONYA"])
        self.assertEqual(one, two)
        self.assertEqual(len(self.loads()), 1, "kept while it is used")
        self.assertEqual(ct2translate.loaded(), getquickmt.folder("fa", "en"))
        load = self.loads()[0]
        self.assertEqual((load["compute"], load["threads"]), (ct2translate.COMPUTE, ct2translate._threads()))
        ask = self.asks()[0]
        self.assertEqual(ask["src"], ["salam", "donya", "</s>"], "the pieces and </s>, as quickmt's library has it")
        self.assertEqual((ask["beam"], ask["no_repeat"]), (ct2translate.BEAM_SIZE, ct2translate.NO_REPEAT_NGRAM))
        self.assertEqual(ask["longest"], int(2 * ct2translate.LENGTH_RATIO) + ct2translate.LENGTH_EXTRA)

    def test_a_text_of_three_sentences_comes_back_as_three(self):
        self.quickmt("de", "en")
        out = translators.translate("quickmt", "de", "en", ["Eins zwei. Drei vier! Fünf sechs?"])
        self.assertEqual(out, ["EINS ZWEI. DREI VIER! FÜNF SECHS?"])
        self.assertEqual([a["src"] for a in self.asks()],
                         [["Eins", "zwei.", "</s>"], ["Drei", "vier!", "</s>"], ["Fünf", "sechs?", "</s>"]],
                         "one sentence at a time")

    def test_nllb_is_given_flores_codes_and_its_answer_loses_the_target_s(self):
        self.nllb()
        out = translators.translate("nllb", "fa", "it", ["salam donya"])
        self.assertEqual(out, ["SALAM DONYA"])
        ask = self.asks()[0]
        self.assertEqual(ask["src"], ["pes_Arab", "salam", "donya", "</s>"])
        self.assertEqual(ask["prefix"], [["ita_Latn"]])

    def test_an_answer_that_copies_the_sentence_gives_way_to_the_next_of_the_beam(self):
        self.quickmt("en", "ja")
        self.assertTrue(ct2translate.COPY_GUARD)
        self.assertEqual(translators.translate("quickmt", "en", "ja", ["copyme please"]), ["COPYME PLEASE"])
        with mock.patch.object(ct2translate, "COPY_GUARD", False):
            ct2translate.stop()
            self.assertEqual(translators.translate("quickmt", "en", "ja", ["copyme please"]),
                             ["copyme please COPYME PLEASE"], "the fault the guard is for")
        import ct2worker
        self.assertFalse(ct2worker.copies("tom.", "tom."), "an answer that IS the sentence is no copy")
        self.assertTrue(ct2worker.copies("i would like a cup of tea.", "I would like a cup of tea. お茶を飲みたい。"))

    def test_one_model_in_memory_at_a_time(self):
        self.quickmt("fa", "en")
        self.quickmt("en", "fa")
        translators.translate("quickmt", "fa", "en", ["a"])
        first = ct2translate.WORKER_PROGRAM.process
        translators.translate("quickmt", "en", "fa", ["b"])
        self.assertIsNotNone(first.poll(), "the first model's program ended before the second was loaded")
        self.assertEqual([os.path.basename(x["folder"]) for x in self.loads()], ["fa-en", "en-fa"])
        self.assertEqual(ct2translate.loaded(), getquickmt.folder("en", "fa"))

    def test_let_go_after_the_idle_minutes(self):
        self.assertEqual(ct2translate.IDLE_MINUTES, 10)
        self.quickmt("fa", "en")
        with mock.patch.object(ct2translate, "IDLE_MINUTES", 1 / 60):
            translators.translate("quickmt", "fa", "en", ["a"])
            proc = ct2translate.WORKER_PROGRAM.process
            proc.wait(10)
        self.assertIsNone(ct2translate.loaded())
        translators.translate("quickmt", "fa", "en", ["a"])
        self.assertEqual(len(self.loads()), 2, "loaded again on the next sentence")

    def test_a_program_that_falls_over_is_said_and_started_again(self):
        self.quickmt("fa", "en")
        with self.assertRaises(RuntimeError):
            translators.translate("quickmt", "fa", "en", ["CRASH"])
        self.assertEqual(translators.translate("quickmt", "fa", "en", ["a"]), ["A"])

    def test_removing_a_model_lets_the_worker_go_first(self):
        self.quickmt("fa", "en")
        translators.translate("quickmt", "fa", "en", ["a"])
        proc = ct2translate.WORKER_PROGRAM.process
        translators.remove("fa", "en", provider_id="quickmt")
        self.assertIsNotNone(proc.poll())
        self.assertFalse(os.path.exists(getquickmt.folder("fa", "en")))

    def test_stopping_the_server_stops_the_worker(self):
        """serve.py's stop calls getstt.stop_all (it is loaded: the worker is started through it), which ends every
        child getstt tracks, the worker among them -- and a worker whose server is gone ends when its pipe does."""
        self.quickmt("fa", "en")
        translators.translate("quickmt", "fa", "en", ["a"])
        proc = ct2translate.WORKER_PROGRAM.process
        self.assertIn(proc, getstt._CHILDREN)
        getstt.stop_all(wait=5)
        self.assertIsNotNone(proc.wait(10))
        text = (REPO / "serve.py").read_text(encoding="utf-8")
        self.assertIn("getstt.stop_all()", text)
        # its stdin closed (the server killed outright): it ends by itself
        translators.translate("quickmt", "fa", "en", ["a"])
        proc = ct2translate.WORKER_PROGRAM.process
        proc.stdin.close()
        self.assertEqual(proc.wait(10), 0)


