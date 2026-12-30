#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The translators that run in CTranslate2 on a computer (a0.8.3, the more-translators brief, 5.2-5.4):
lib/ct2translate.py (their program and worker), lib/ct2worker.py (the worker itself), lib/getquickmt.py and
lib/getnllb.py (the two providers), and what lib/getstt.py gives them (one program, shared with speech).

    python3 -m unittest discover -s tests -p test_ct2translators.py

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

REPO = Path(__file__).resolve().parents[1]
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

# THE STAND-IN RUNTIME: what the worker imports, made small.  The "model" answers each piece with its upper
# case behind a mark of the direction (the target prefix, or the folder's name), so an answer says which model
# made it; "CRASH" ends the program as a native library that falls over would.
STAND_IN = {
    "ctranslate2.py": '''
        import os, json
        class _R:
            def __init__(self, hyps): self.hypotheses = hyps
        class Translator:
            def __init__(self, folder, device="cpu", compute_type="default", inter_threads=1, intra_threads=0):
                self.folder = folder
                with open(os.path.join(folder, "model.bin"), "rb") as f:
                    f.read(16)
                self.ballast = bytearray(int(os.environ.get("STAND_IN_BALLAST", "0")))
                with open(os.path.join(os.environ["STAND_IN_LOG"], "loads"), "a") as f:
                    f.write(json.dumps({"folder": folder, "compute": compute_type, "threads": intra_threads}) + "\\n")
            def translate_batch(self, batch, target_prefix=None, beam_size=1, num_hypotheses=1,
                                max_decoding_length=256, no_repeat_ngram_size=0, disable_unk=False,
                                max_batch_size=0):
                out = []
                for i, src in enumerate(batch):
                    if "CRASH" in src:
                        os._exit(3)
                    mark = target_prefix[i] if target_prefix else ["<" + os.path.basename(self.folder) + ">"]
                    body = [p.upper() for p in src if p != "</s>" and not p.endswith("_Arab") and "_" not in p]
                    with open(os.path.join(os.environ["STAND_IN_LOG"], "asks"), "a") as f:
                        f.write(json.dumps({"src": src, "prefix": target_prefix, "beam": beam_size,
                                            "longest": max_decoding_length, "no_repeat": no_repeat_ngram_size}) + "\\n")
                    hyps = [(mark + body)[:max_decoding_length]]
                    if "copyme" in src:          # the sentence copied, then translated, first in the beam
                        hyps.insert(0, mark + [p for p in src if p != "</s>" and "_" not in p] + body)
                    out.append(_R(hyps[:num_hypotheses]))
                return out
    ''',
    "sentencepiece.py": '''
        class SentencePieceProcessor:
            def __init__(self, model_file):
                open(model_file, "rb").close()
            def encode(self, text, out_type=str):
                return text.split()
            def decode(self, pieces):
                return " ".join(p for p in pieces if not p.startswith("<"))
    ''',
    "tokenizers.py": '''
        class _E:
            def __init__(self, t): self.tokens = t
        class Tokenizer:
            @classmethod
            def from_file(cls, path):
                open(path, "rb").close()
                t = cls(); t.ids = {}; return t
            def encode(self, text, add_special_tokens=True):
                return _E(text.split())
            def token_to_id(self, tok):
                return self.ids.setdefault(tok, len(self.ids))
            def decode(self, ids, skip_special_tokens=True):
                back = {v: k for k, v in self.ids.items()}
                return " ".join(back[i] for i in ids if "_" not in back[i])
    ''',
}


def make_model(folder, files):
    """A model's folder as a Get leaves it: every pinned file at its pinned size (sparse: nothing is written),
    and its meta.json."""
    os.makedirs(folder, exist_ok=True)
    for name, (_sha, size) in files.items():
        with open(os.path.join(folder, name), "wb") as f:
            f.truncate(size)
    with open(os.path.join(folder, "meta.json"), "w", encoding="utf-8") as f:
        json.dump({"revision": "a" * 40, "built": "2026-12-11"}, f)


REAL = {"why_not": ct2translate.why_not, "app_mode": ct2translate.app_mode}     # before Tree replaces them


def make_file(path, size):
    with open(path, "wb") as f:
        f.truncate(size)


def _no_network(*_a, **_k):
    raise AssertionError("a test of the CTranslate2 translators asked the network")


class Tree(unittest.TestCase):
    """mt/ and stt/ in a temporary tree, the stand-in runtime ready, the network refused."""

    def setUp(self):
        os.makedirs(TMP_ROOT, exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(prefix="ct2translators-", dir=TMP_ROOT))
        self.mt = self.tmp / "mt"
        self.mt.mkdir()
        self.runtime = self.tmp / "runtime"
        self.runtime.mkdir()
        for name, text in STAND_IN.items():
            (self.runtime / name).write_text(textwrap.dedent(text), encoding="utf-8")
        self.log = self.tmp / "log"
        self.log.mkdir()
        self.free = [64_000_000_000]
        self.patches = [mock.patch.object(translators, "MT_DIR", str(self.mt)),
                        mock.patch.object(getstt, "STT_DIR", str(self.tmp / "stt")),
                        mock.patch.dict(os.environ, {translators.ENV: "", "STAND_IN_LOG": str(self.log)}),
                        mock.patch.object(ct2translate, "runtime_path", lambda: str(self.runtime)),
                        mock.patch.object(ct2translate, "why_not", lambda: ""),
                        mock.patch.object(ct2translate, "app_mode", lambda: False),
                        mock.patch.object(ct2translate, "free_memory", lambda: self.free[0]),
                        mock.patch.object(download, "fetch", _no_network),
                        mock.patch.object(getstt, "_install_runtime", _no_network)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        ct2translate.stop()
        for p in reversed(self.patches):
            p.stop()
        shutil.rmtree(self.tmp)

    def loads(self):
        try:
            return [json.loads(x) for x in (self.log / "loads").read_text().splitlines()]
        except OSError:
            return []

    def asks(self):
        try:
            return [json.loads(x) for x in (self.log / "asks").read_text().splitlines()]
        except OSError:
            return []

    def quickmt(self, a, b):
        make_model(getquickmt.folder(a, b), getquickmt.PINS["%s-%s" % (a, b)][1])

    def nllb(self):
        make_model(getnllb.folder(), getnllb.FILES)


# ---------------------------------------------------------------- the languages


# ---------------------------------------------------------------- the pins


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


# ---------------------------------------------------------------- plans, gets, removals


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


# ---------------------------------------------------------------- what is said of them


if __name__ == "__main__":
    unittest.main()
