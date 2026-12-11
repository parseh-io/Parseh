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
sys.path.insert(0, str(REPO / "lib"))
import ct2translate                                             # noqa: E402
import download                                                 # noqa: E402
import getnllb                                                  # noqa: E402
import getquickmt                                               # noqa: E402
import getstt                                                   # noqa: E402
import languages                                                # noqa: E402
import translators                                              # noqa: E402

TMP_ROOT = os.path.join(os.path.expanduser("~"), ".cache", "parseh-tests-tmp")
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
class Languages(unittest.TestCase):
    """Every language Parseh has is covered or refused in words, never forgotten (the brief's section 4)."""

    def test_the_eleven_and_english_are_parseh_s(self):
        self.assertEqual(set(languages.LANGS), set(ELEVEN) | {"en"})

    def test_quickmt_has_the_ten_with_english_both_ways(self):
        for code in TEN:
            for a, b in ((code, "en"), ("en", code)):
                self.assertTrue(getquickmt.can(a, b), (a, b))
                self.assertEqual(getquickmt.PINS["%s-%s" % (a, b)][1]["model.bin"][1] > 300_000_000, True)

    def test_quickmt_refuses_catalan_and_every_pair_without_english_in_a_sentence(self):
        for a, b in (("ca", "en"), ("en", "ca")):
            self.assertFalse(getquickmt.can(a, b))
            self.assertEqual(getquickmt.why_none(a, b), "quickmt has no Catalan model.")
        for a in ELEVEN:
            for b in ELEVEN:
                if a == b:
                    self.assertFalse(getquickmt.can(a, b))
                    self.assertEqual(getquickmt.why_none(a, b), "A translation is between two languages.")
                    continue
                self.assertFalse(getquickmt.can(a, b), (a, b))
                said = getquickmt.why_none(a, b)
                self.assertTrue(said.endswith(".") and said.count(". ") == 0, said)
                if "ca" not in (a, b):
                    self.assertIn("only to and from English", said)
                    self.assertIn(languages.LANGS[a].name, said)
                    self.assertIn(languages.LANGS[b].name, said)
        self.assertEqual(len(getquickmt.PINS), 20)

    def test_nllb_has_every_pair_of_the_eleven_and_english(self):
        every = set(ELEVEN) | {"en"}
        for a in every:
            for b in every:
                self.assertEqual(getnllb.can(a, b), a != b, (a, b))
        self.assertEqual(getnllb.why_none("fa", "fa"), "A translation is between two languages.")
        # a variety (Arabic's dialects) is no language of its: standard Arabic's code is the model's
        self.assertFalse(getnllb.can("ar.egy", "en"))
        self.assertIn("Arabic", getnllb.why_none("ar.egy", "en"))

    def test_the_seam_cuts_three_sentences_of_every_language_as_three(self):
        """A translator that takes one sentence at a time is handed sentences (translators.cut, lib/draft.py's
        cutter): three of each language are three -- Hindi's danda included, which the drive of 2026-12-11
        found missing (three Hindi sentences went as one, and the answer lost the third)."""
        three = {
            "en": "The weather is cold today. I would like a cup of tea. Tomorrow I will go to school.",
            "fa": "امروز هوا سرد است. من یک فنجان چای می‌خواهم. فردا به مدرسه می‌روم.",
            "ar": "الطقس بارد اليوم. أريد فنجانا من الشاي. غدا سأذهب إلى المدرسة.",
            "ja": "今日は寒いです。お茶を一杯飲みたいです。明日は学校に行きます。",
            "zh": "今天天气很冷。我想喝一杯茶。明天我要去学校。",
            "hi": "आज मौसम ठंडा है। मुझे एक कप चाय चाहिए। कल मैं स्कूल जाऊँगा।",
            "tr": "Bugün hava soğuk. Bir fincan çay istiyorum. Yarın okula gideceğim.",
            "de": "Heute ist es kalt. Ich möchte eine Tasse Tee. Morgen gehe ich zur Schule.",
            "es": "Hoy hace frío. Quiero una taza de té. Mañana iré a la escuela.",
            "fr": "Il fait froid aujourd'hui. Je voudrais une tasse de thé. Demain, j'irai à l'école.",
            "it": "Oggi fa freddo. Vorrei una tazza di tè. Domani andrò a scuola.",
            "ca": "Avui fa fred. Voldria una tassa de te. Demà aniré a l'escola."}
        self.assertEqual(set(three), set(languages.LANGS))
        for code, text in three.items():
            self.assertEqual(len(translators.cut(code, [text])[0]), 3, code)

    def test_nllb_s_codes_are_flores_and_stay_in_its_module(self):
        self.assertEqual(getnllb.FLORES, {
            "fa": "pes_Arab", "ar": "arb_Arab", "ja": "jpn_Jpan", "zh": "zho_Hans", "hi": "hin_Deva",
            "tr": "tur_Latn", "de": "deu_Latn", "es": "spa_Latn", "fr": "fra_Latn", "it": "ita_Latn",
            "ca": "cat_Latn", "en": "eng_Latn"})
        hits = [str(p.relative_to(REPO)) for p in (REPO / "lib").rglob("*") if p.is_file()
                and p.suffix in (".py", ".js", ".json") and p.name != "getnllb.py"
                and "pes_Arab" in p.read_text(encoding="utf-8", errors="replace")]
        self.assertEqual(hits, [])


# ---------------------------------------------------------------- the pins
class Pins(unittest.TestCase):
    def check(self, revision, files):
        self.assertRegex(revision, r"^[0-9a-f]{40}$", "a commit, never `main`")
        for name, (sha, size) in files.items():
            self.assertRegex(sha, r"^[0-9a-f]{64}$", name)
            self.assertIsInstance(size, int)
            self.assertGreater(size, 0, name)
            self.assertNotIn("/", name, "nothing of eole-model/ or any other folder")

    def test_each_quickmt_direction_is_a_commit_and_the_files_ctranslate2_reads(self):
        for key, (rev, files) in getquickmt.PINS.items():
            with self.subTest(key=key):
                self.check(rev, files)
                if "joint.spm.model" in files:
                    want = {"model.bin", "config.json", "shared_vocabulary.json", "joint.spm.model"}
                else:
                    want = {"model.bin", "config.json", "source_vocabulary.json", "target_vocabulary.json",
                            "src.spm.model", "tgt.spm.model"}
                self.assertEqual(set(files), want)
        self.assertEqual(len({rev for rev, _f in getquickmt.PINS.values()}), 20, "each direction its own commit")
        self.assertEqual(len({f["model.bin"][0] for _r, f in getquickmt.PINS.values()}), 20)

    def test_nllb_is_one_commit_and_four_files(self):
        self.check(getnllb.REVISION, getnllb.FILES)
        self.assertEqual(set(getnllb.FILES), {"model.bin", "config.json", "shared_vocabulary.json", "tokenizer.json"})
        self.assertEqual(getnllb.REPO, "OpenNMT/nllb-200-distilled-1.3B-ct2-int8")
        self.assertGreater(ct2translate.files_size(getnllb.FILES), 1_300_000_000)

    def test_the_program_s_addition_is_pinned_with_the_program(self):
        """SentencePiece is in lib/stt-requirements.txt, hashed for the five computers, and a top-up installs
        it alone; it is not speech's (REQUIRED), and the generation was not raised for it."""
        self.assertEqual(getstt.TRANSLATE_REQUIRED, (("sentencepiece", getstt.PIN["sentencepiece"]),))
        self.assertNotIn("sentencepiece", [d for d, _v in getstt.REQUIRED])
        extra = getstt._translate_requirements()
        self.assertTrue(extra.startswith("sentencepiece==%s " % getstt.PIN["sentencepiece"]), extra)
        self.assertEqual(len(re.findall(r"--hash=sha256:[0-9a-f]{64}", extra)), 5)
        self.assertNotIn("ctranslate2", extra)
        self.assertEqual(set(getstt.TRANSLATE_EXTRA["download"]), set(getstt.MEASURED["runtime"]))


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

    def test_no_program_the_whole_of_it_and_no_speech_model(self):
        with mock.patch.object(getstt, "cannot_run", lambda: ""):
            self.assertEqual(getstt.translating_missing(), ["sentencepiece"])
            self.assertFalse(getstt.translating_ready())
            self.assertEqual(getstt.translating_plan(), getstt._runtime_plan())

    def test_a_program_an_earlier_parseh_made_is_topped_up(self):
        with mock.patch.object(getstt, "cannot_run", lambda: ""):
            self.make(with_extra=False)
            self.assertTrue(getstt.runtime_ready(), "speech runs without the translators' addition")
            self.assertFalse(getstt.translating_ready())
            key = getstt.platform_key()
            self.assertEqual(getstt.translating_plan(), (getstt.TRANSLATE_EXTRA["download"][key],
                                                         getstt.TRANSLATE_EXTRA["kept"][key]))
            calls = []
            with mock.patch.object(getstt, "_install_runtime", lambda *a, **k: calls.append(k)), \
                    mock.patch.object(getstt, "unavailable_reason", lambda: ""):
                with self.assertRaises(SystemExit):        # the stand-in installs nothing: said, not hidden
                    getstt.get_translating(say=lambda *_: None)
            self.assertEqual([c.get("top_up") for c in calls], [True], "the addition alone, not the program")

    def test_a_program_made_now_has_everything(self):
        with mock.patch.object(getstt, "cannot_run", lambda: ""):
            self.make(with_extra=True)
            self.assertTrue(getstt.translating_ready())
            self.assertEqual(getstt.translating_plan(), (0, 0))
            with mock.patch.object(getstt, "_install_runtime", _no_network), \
                    mock.patch.object(getstt, "unavailable_reason", lambda: ""):
                self.assertEqual(getstt.get_translating(say=lambda *_: None), 0)

    def test_removing_the_program_stops_the_worker(self):
        with mock.patch.object(ct2translate, "stop") as stop:
            getstt.remove("runtime")
        stop.assert_called_once_with()


# ---------------------------------------------------------------- plans, gets, removals
class Files(Tree):
    def test_a_plan_is_the_model_s_files_and_the_program_still_to_come(self):
        files = getquickmt.PINS["fa-en"][1]
        with mock.patch.object(ct2translate, "runtime_plan", lambda: (0, 0)):
            p = translators.plan("fa", "en", provider_id="quickmt")
            self.assertEqual((p["download"], p["kept"], p["have"], p["measured"]),
                             (ct2translate.files_size(files), ct2translate.files_size(files), 0, True))
        with mock.patch.object(ct2translate, "runtime_plan", lambda: (130_000_000, 434_000_000)):
            p = translators.plan("fa", "en", provider_id="quickmt")
            self.assertEqual(p["download"], ct2translate.files_size(files) + 130_000_000)
            self.assertEqual(p["kept"], ct2translate.files_size(files) + 434_000_000)
            # the program's share is said apart (phase-2 review, fault 6): the page names it, and a model removed
            # and got back is the model alone
            self.assertEqual((p["program"], p["program_kept"]), (130_000_000, 434_000_000))
        with mock.patch.object(ct2translate, "runtime_plan", lambda: (None, None)):
            self.assertIsNone(translators.plan("fa", "en", provider_id="quickmt")["download"])
        with self.assertRaises(SystemExit):
            translators.plan("ca", "en", provider_id="quickmt")

    def test_an_interrupted_get_is_counted_and_discarded(self):
        part = Path(getquickmt.folder("fa", "en") + ".part")
        part.mkdir(parents=True)
        (part / "config.json").write_bytes(b"x" * 223)
        with mock.patch.object(ct2translate, "runtime_plan", lambda: (0, 0)):
            self.assertEqual(translators.plan("fa", "en", provider_id="quickmt")["have"], 223)
        self.assertEqual(translators.discard("fa", "en", provider_id="quickmt"), 223)
        self.assertFalse(part.exists())

    def test_a_get_fetches_each_pinned_file_at_its_commit_and_checks_it(self):
        asked = []

        def fetch(url, dest, sha256=None, size=None, **_k):
            asked.append((url, sha256, size))
            with open(dest, "wb") as f:
                f.truncate(size)
        with mock.patch.object(download, "fetch", fetch), \
                mock.patch.object(download, "digest", lambda _p: "0"), \
                mock.patch.object(ct2translate, "runtime_plan", lambda: (0, 0)):
            translators.build("en", "fr", say=lambda *_: None, provider_id="quickmt")
        rev, files = getquickmt.PINS["en-fr"]
        self.assertEqual(sorted(asked), sorted(
            ("https://huggingface.co/quickmt/quickmt-en-fr/resolve/%s/%s" % (rev, n), sha, size)
            for n, (sha, size) in files.items()))
        self.assertTrue(getquickmt.available("en", "fr"))
        self.assertEqual(translators.got(), {"quickmt": 1}, "the one got last serves where nobody chose")
        self.assertEqual(translators.serving("en", "fr").PROVIDER["id"], "quickmt")
        self.assertEqual(getquickmt.about("en", "fr")["version"], rev[:7])

    def test_the_program_comes_first_on_the_same_bar(self):
        order = []
        with mock.patch.object(ct2translate, "runtime_plan", lambda: (100, 300)), \
                mock.patch.object(ct2translate, "get_runtime",
                                  lambda say, progress, cancel, base=0, whole=None: order.append(("program", whole))), \
                mock.patch.object(download, "fetch",
                                  lambda url, dest, size=None, **k: order.append(("file", os.path.basename(dest))) or
                                  make_file(dest, size)), \
                mock.patch.object(download, "digest", lambda _p: "0"):
            getnllb.build("fa", "it", say=lambda *_: None)
        self.assertEqual(order[0], ("program", ct2translate.files_size(getnllb.FILES) + 100))
        self.assertEqual(sorted(x[1] for x in order[1:]), sorted(getnllb.FILES))

    def test_in_the_app_a_get_is_refused(self):
        with mock.patch.object(ct2translate, "why_not", REAL["why_not"]), \
                mock.patch.object(ct2translate, "app_mode", lambda: True), self.assertRaises(SystemExit) as e:
            getquickmt.build("fa", "en", say=lambda *_: None)
        self.assertIn("the app does not", str(e.exception))


class Shared(Tree):
    """NLLB: one model for every direction (`shared`)."""

    def test_one_download_listed_under_every_pair(self):
        self.assertTrue(getnllb.PROVIDER["shared"])
        self.assertEqual(getnllb.installed(), [])
        self.nllb()
        pairs = getnllb.installed()
        self.assertEqual(len(pairs), 12 * 11)
        self.assertIn(("fa", "it"), pairs)
        self.assertIn(("it", "fa"), pairs)
        self.assertEqual({getnllb.size(a, b) for a, b in pairs}, {getnllb.size("fa", "en")}, "the same download")
        row = {r["provider"]: r for r in translators.rows("fa", "it")}["nllb"]
        self.assertTrue(row["shared"] and row["installed"] and row["in_use"])
        self.assertEqual(translators.serving("fa", "it").PROVIDER["id"], "nllb", "a pair without English")
        # never fetched twice: another pair's plan has nothing to download, its get fetches nothing
        with mock.patch.object(ct2translate, "runtime_plan", lambda: (0, 0)):
            self.assertEqual(translators.plan("ja", "ca", provider_id="nllb")["download"], 0)
            translators.build("ja", "ca", say=lambda *_: None, provider_id="nllb")

    def test_removed_everywhere_at_once(self):
        self.nllb()
        self.quickmt("fa", "en")
        self.assertTrue(translators.available("de", "es"))
        translators.remove("de", "es", provider_id="nllb")
        self.assertFalse(os.path.exists(getnllb.folder()))
        self.assertEqual(getnllb.installed(), [])
        self.assertFalse(translators.available("fa", "it"))
        self.assertTrue(getquickmt.available("fa", "en"), "another translator's files stay")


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

    def test_too_little_memory_is_refused_in_a_sentence_and_nothing_is_loaded(self):
        self.nllb()
        self.free[0] = 300_000_000
        with mock.patch.dict(getnllb.PROVIDER, {"memory": 2_000_000_000}), \
                mock.patch.object(getnllb, "MEMORY", 2_000_000_000):
            with self.assertRaises(ct2translate.Refused) as e:
                translators.translate("nllb", "fa", "it", ["salam"])
        said = str(e.exception)
        self.assertIn("NLLB-200 needs about 2.3 GB of memory", said)
        self.assertIn("300 MB free", said)
        self.assertEqual(self.loads(), [])
        self.assertIsNone(ct2translate.WORKER_PROGRAM.process)

    def test_each_provider_says_the_memory_it_needs(self):
        for p in (getquickmt, getnllb):
            self.assertGreater(p.PROVIDER["memory"], 100_000_000, p.PROVIDER["id"])
            self.assertEqual(p.PROVIDER["memory"], p.MEMORY)
            self.assertTrue(p.MEASURED_ON)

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


class AppMode(Tree):
    def test_not_present_in_the_app(self):
        self.quickmt("fa", "en")
        self.nllb()
        with mock.patch.object(ct2translate, "app_mode", lambda: True):
            self.assertEqual([translators.pid(p) for p in translators.providers()], ["mozilla"])
            self.assertIsNone(translators.get("quickmt"))
            self.assertIsNone(translators.describe("fa", "it"))
            import notices
            self.assertNotIn("model:nllb", notices.credits())
            with self.assertRaises(ct2translate.Refused):
                ct2translate.translate(getquickmt.folder("fa", "en"), "pieces", 0, "quickmt", ["a"])
        self.assertEqual(self.loads(), [])

    def test_the_app_mode_is_the_app_s_own_switch(self):
        import appmode
        with mock.patch.object(ct2translate, "app_mode", REAL["app_mode"]):
            with mock.patch.object(appmode, "on", lambda: True):
                self.assertFalse(getquickmt.present())
                self.assertFalse(getnllb.present())
            with mock.patch.object(appmode, "on", lambda: False):
                self.assertTrue(getquickmt.present() and getnllb.present())


# ---------------------------------------------------------------- what is said of them
class Said(unittest.TestCase):
    def test_the_reliability_line_claims_nothing(self):
        for p in (getquickmt, getnllb):
            line = translators.reliability(p)["reliability"]
            # the owner, 2026-12-11 (phase 2): nothing about measuring, in any form
            self.assertEqual(line, "A machine made it, and no person checked it.")
            for v in translators.reliability(p).values():
                self.assertNotIn("measured", v)

    def test_nothing_compares_the_translators(self):
        files = [REPO / "lib" / n for n in ("getquickmt.py", "getnllb.py", "ct2translate.py", "ct2worker.py")] + \
                [REPO / "html-guide" / "markdown" / "lookup-and-languages" / n
                 for n in ("translator-quickmt.md", "translator-nllb.md")]
        bad = re.compile(r"\b(better|best|more accurate|more reliable|higher quality|worse|superior)\b", re.I)
        for f in files:
            for i, line in enumerate(f.read_text(encoding="utf-8").split("\n"), 1):
                self.assertIsNone(bad.search(line), "%s:%d %s" % (f.name, i, line))

    def test_the_licence_entries(self):
        import notices
        self.assertEqual(notices.LICENCE_URLS["CC-BY-NC-4.0"], "https://creativecommons.org/licenses/by-nc/4.0/")
        self.assertIn("CC-BY-4.0", notices.LICENCE_URLS)
        who = notices.translator_credits()
        self.assertIn("quickmt", who["model:quickmt"][0])
        self.assertIn("CC-BY-4.0", who["model:quickmt"][1])
        self.assertIn("CC-BY-NC-4.0", who["model:nllb"][1])
        self.assertIn("for non-commercial use only", who["model:nllb"][1])
        self.assertEqual(getnllb.PROVIDER["licence_note"], "For non-commercial use only.")
        for p in (getquickmt, getnllb):
            self.assertEqual((p.PROVIDER["engine_name"], p.PROVIDER["engine_licence"]), ("CTranslate2 4.8.2", "MIT"))
        self.assertEqual(getquickmt.ENGINE_NAME.split()[-1], getstt.PIN["ctranslate2"])
        page = notices.fetched() if hasattr(notices, "fetched") else ""
        self.assertIn("mt/nllb/", page)
        self.assertIn("One for every pair of languages it translates", page)
        self.assertIn("On this computer, in a program of its own", page)
        guide = (REPO / "html-guide" / "markdown" / "reference" / "licences.md").read_text(encoding="utf-8")
        self.assertIn("translator-quickmt.md", guide)
        self.assertIn("translator-nllb.md", guide)
        self.assertIn("CC BY-NC 4.0", guide)

    def test_each_has_a_page_of_the_guide(self):
        for name, words in (("translator-quickmt.md", ("CC BY 4.0", "Catalan", "400 MB")),
                            ("translator-nllb.md", ("non-commercial", "CC BY-NC 4.0", "1.4 GB"))):
            text = (REPO / "html-guide" / "markdown" / "lookup-and-languages" / name).read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\ntitle: "), name)
            for w in words:
                self.assertIn(w, text, name)

    def test_a_get_is_named_with_its_translator(self):
        """The activity list and a get's answer name the pair and the translator, not the door's key."""
        import serve
        self.assertEqual(serve.reading_named("model", "fa-it~nllb"),
                         "the Persian\u2013Italian translation model of NLLB-200 distilled 1.3B")
        self.assertEqual(serve.reading_named("model", "fa-en"), "the Persian\u2013English translation model")

    def test_the_server_runs_them_and_the_page_does_not(self):
        for p in (getquickmt, getnllb):
            P = p.PROVIDER
            self.assertEqual((P["runs"], P["sentences"]), ("server", True))
            self.assertNotIn("script", P)
        self.assertTrue(getnllb.PROVIDER["shared"])
        self.assertFalse(getquickmt.PROVIDER.get("shared"))


if __name__ == "__main__":
    unittest.main()
