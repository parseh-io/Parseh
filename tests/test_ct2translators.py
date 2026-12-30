# SPDX-License-Identifier: GPL-3.0-or-later
"""The stand-in for CTranslate2, its tokenizers and its models, in a temporary tree (Tree), with the network refused.  The checks
that stood here are tests/smart/fn/glosses-ct2.py and tests/smart/journey/glosses_programs/ct2.py; this file goes with its last user."""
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
