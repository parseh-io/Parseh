# SPDX-License-Identifier: GPL-3.0-or-later
"""a0.8.7, turn 6: the Arabic vocaliser, rawi-ensemble, an optional item of Settings -> Linguistic analysis.

Pinned by size and sha256 and fetched from its publisher's Hugging Face repository at one revision; its program
(onnxruntime) pinned by hash like every other the analyzers' environment holds; credited with its licence; run in the
analyzers' own program; a row of its own on the page.  No network: the fetch and pip are stood in for."""
import hashlib
import json
import io
import os
import re
import shutil
import sys
import tempfile
import unittest
import unicodedata
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
import analysispins as pins                                    # noqa: E402
import analyzer                                                # noqa: E402
import getanalysis                                             # noqa: E402
import vocaliser_rawi                                          # noqa: E402


class Pins(unittest.TestCase):
    def test_every_file_is_pinned_by_size_and_sha256_at_one_revision_of_its_publisher(self):
        v = pins.VOCALISER
        self.assertRegex(v["revision"], r"^[0-9a-f]{40}$")
        self.assertEqual(v["repo"], "TigreGotico/rawi-ensemble")
        self.assertEqual(v["licence"], "Apache-2.0")
        self.assertEqual(set(v["files"]), {"rawi_ensemble.int8.onnx", "vocab.json"})
        for name, (size, sha) in v["files"].items():
            self.assertGreater(size, 1000)
            self.assertRegex(sha, r"^[0-9a-f]{64}$")
            self.assertEqual(pins.vocaliser_url(name),
                             "https://huggingface.co/TigreGotico/rawi-ensemble/resolve/%s/%s" % (v["revision"], name))

    def test_its_program_is_hash_pinned_and_the_same_onnxruntime_as_speech(self):
        path = os.path.join(ROOT, "lib", "analysis-rawi-requirements.txt")
        reqs = [ln for ln in open(path, encoding="utf-8").read().splitlines() if ln and not ln.startswith((" ", "#"))]
        self.assertTrue(reqs)
        text = open(path, encoding="utf-8").read()
        for block in re.split(r"\n(?=\S)", text):
            if block.startswith("#") or not block.strip():
                continue
            self.assertIn("--hash=sha256:", block, block.splitlines()[0])
        import getstt
        self.assertIn("onnxruntime==%s" % getstt.PIN["onnxruntime"], text)
        self.assertIn("onnxruntime==%s" % getstt.ONNXRUNTIME_INTEL_MAC, text)
        self.assertIn("rawi", getanalysis.ITEMS)


class Here(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="parseh-vocaliser-test-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        for p in (mock.patch.object(getanalysis, "FOLDER", self.tmp),
                  mock.patch.object(getanalysis, "_speech_ready", lambda: False)):
            p.start()
            self.addCleanup(p.stop)
        getanalysis._cancel.clear()                             # a Stop pressed by another test is not this one's

    def program(self, version="1.30.0"):
        site = os.path.join(getanalysis.runtime_dir(), "lib", "python3.12", "site-packages")
        os.makedirs(os.path.join(site, "onnxruntime-%s.dist-info" % version), exist_ok=True)

    def files(self, short=None):
        os.makedirs(getanalysis.vocaliser_dir(), exist_ok=True)
        for name, (size, _sha) in pins.VOCALISER["files"].items():
            with open(os.path.join(getanalysis.vocaliser_dir(), name), "wb") as f:
                f.truncate(size - (1 if name == short else 0))

    def test_here_only_with_its_program_and_every_file_at_its_size(self):
        self.assertFalse(getanalysis.vocaliser_here())
        self.files()
        self.assertFalse(getanalysis.vocaliser_here())                         # no program
        self.program()
        self.assertTrue(getanalysis.vocaliser_here())
        self.files(short="vocab.json")
        self.assertFalse(getanalysis.vocaliser_here())

    def test_an_intel_mac_s_onnxruntime_counts(self):
        self.program(getanalysis.ONNXRUNTIME_INTEL_MAC)
        self.files()
        self.assertTrue(getanalysis.vocaliser_here())

    def test_get_fetches_each_file_from_its_publisher_checked_by_its_pin(self):
        fetched = []

        def fetch(url, dest, cancel=None, sha256=None, size=None, limit=None, headers=None):
            fetched.append((url, sha256, size))
            with open(dest, "wb") as f:
                f.truncate(size)
        with mock.patch.object(getanalysis, "_pip_install", lambda which, say: (self.assertEqual(which, "rawi"),
                                                                                  self.program())), \
                mock.patch.object(getanalysis.download, "fetch", fetch):
            getanalysis.build(["rawi"], say=lambda *a: None)
        self.assertTrue(getanalysis.vocaliser_here())
        want = {(pins.vocaliser_url(n), sha, size) for n, (size, sha) in pins.VOCALISER["files"].items()}
        self.assertEqual(set(fetched), want)
        lic = open(os.path.join(getanalysis.vocaliser_dir(), "LICENSE.txt"), encoding="utf-8").read()
        self.assertIn("Apache-2.0", lic)
        self.assertIn("TigreGotico", lic)

    def test_a_file_that_arrives_different_is_said_and_not_kept(self):
        def fetch(url, dest, **k):
            raise getanalysis.download.Mismatch("no")
        with mock.patch.object(getanalysis, "_pip_install", lambda which, say: self.program()), \
                mock.patch.object(getanalysis.download, "fetch", fetch):
            with self.assertRaises(getanalysis.AnalysisError) as e:
                getanalysis.build(["rawi"], say=lambda *a: None)
        self.assertIn("different", str(e.exception))
        self.assertFalse(getanalysis.vocaliser_here())

    def test_remove_takes_its_files_and_its_program_only(self):
        self.program()
        self.files()
        with open(getanalysis.python() if os.path.isdir(os.path.dirname(getanalysis.python())) else os.devnull, "a"):
            pass
        os.makedirs(os.path.dirname(getanalysis.python()), exist_ok=True)
        open(getanalysis.python(), "w").close()
        ran = []
        with mock.patch.object(getanalysis, "_run_pip", lambda args, say: ran.append(args)):
            getanalysis.remove("rawi")
        self.assertFalse(os.path.exists(getanalysis.vocaliser_dir()))
        self.assertEqual(ran[0][:2], ["uninstall", "-y"])
        self.assertIn("onnxruntime", ran[0])
        for other in ("farahidi", "ufal.udpipe"):
            self.assertNotIn(other, ran[0])

    def test_the_page_s_status_and_its_row(self):
        st = getanalysis.status()
        r = st["programs"]["rawi"]
        self.assertEqual((r["have"], r["licence"]), (False, "Apache-2.0"))
        self.assertGreater(r["mb"], 0)
        import analysispage
        rows = [i for i in analysispage._items(st) if i["item"] == "rawi"]
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["code"], rows[0]["part"]), ("ar", "vowels"))
        self.assertIn("Apache-2.0", rows[0]["note"])
        self.assertIn("rawi", analysispage.door_tags() + "rawi")

    def test_vowels_are_asked_of_the_analyzers_program_only_when_it_is_here(self):
        with self.assertRaises(analyzer.BackendError):
            getanalysis.vowel("ar", "كتب")
        self.program()
        self.files()
        with mock.patch.object(getanalysis.WORKER_PROGRAM, "ask",
                               lambda body, seconds=0: {"ok": True, "text": "كَتَبَ", "asked": body}):
            self.assertEqual(getanalysis.vowel("ar", "كتب"), "كَتَبَ")


class Shared(unittest.TestCase):
    """A computer that has the speech program (and so the light sentence model's) does not fetch onnxruntime twice:
    the vocaliser runs in that program and Get fetches its 5 MB only."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="parseh-vocaliser-test-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        for p in (mock.patch.object(getanalysis, "FOLDER", self.tmp),
                  mock.patch.object(getanalysis, "_speech_ready", lambda: True)):
            p.start()
            self.addCleanup(p.stop)
        getanalysis._cancel.clear()

    def test_get_fetches_the_files_only(self):
        pip = []

        def fetch(url, dest, size=None, **k):
            with open(dest, "wb") as f:
                f.truncate(size)
        with mock.patch.object(getanalysis, "_pip_install", lambda which, say: pip.append(which)), \
                mock.patch.object(getanalysis.download, "fetch", fetch):
            getanalysis.build(["rawi"], say=lambda *a: None)
        self.assertEqual(pip, [])
        self.assertTrue(getanalysis.vocaliser_here())
        self.assertEqual(getanalysis.vocaliser_program(), "speech")

    def test_the_row_says_what_it_fetches_and_what_it_runs_in(self):
        st = getanalysis.status()
        self.assertEqual(st["programs"]["rawi"]["mb"], 5)
        import analysispage
        row = [i for i in analysispage._items(st) if i["item"] == "rawi"][0]
        self.assertEqual(row["mb"], 5)
        self.assertIn("speech", row["note"])

    def test_vowels_are_asked_of_the_speech_program(self):
        os.makedirs(getanalysis.vocaliser_dir())
        for name, (size, _sha) in pins.VOCALISER["files"].items():
            with open(os.path.join(getanalysis.vocaliser_dir(), name), "wb") as f:
                f.truncate(size)
        asked = []
        with mock.patch.object(getanalysis.VOCALISER_PROGRAM, "ask",
                               lambda body, seconds=0: asked.append(body) or {"ok": True, "text": "كَتَبَ"}), \
                mock.patch.object(getanalysis.WORKER_PROGRAM, "ask", lambda *a, **k: self.fail("the analyzers'")):
            self.assertEqual(getanalysis.vowel("ar", "كتب"), "كَتَبَ")
        self.assertEqual(asked[0]["op"], "vowel")

    def test_its_own_program_says_its_size_where_speech_is_absent(self):
        with mock.patch.object(getanalysis, "_speech_ready", lambda: False):
            st = getanalysis.status()
            self.assertEqual(st["programs"]["rawi"]["mb"], 145)
            import analysispage
            row = [i for i in analysispage._items(st) if i["item"] == "rawi"][0]
            self.assertIn("onnxruntime", row["note"])
            self.assertEqual(getanalysis.vocaliser_program(), None)


class Credit(unittest.TestCase):
    def test_the_licences_page_names_it_with_its_licence(self):
        import notices
        html = "".join(notices.fetched())
        self.assertIn("rawi-ensemble", html)
        self.assertIn("TigreGotico", html)
        self.assertRegex(html, r"rawi-ensemble[\s\S]{0,900}Apache-2\.0")


class FakeSession:
    def __init__(self, cls):
        self.cls, self.seen = cls, None

    def run(self, names, feed):
        self.seen = (names, feed["input"].tolist())
        import numpy
        return [numpy.array([self.cls(len(feed["input"][0]))])]


class Decode(unittest.TestCase):
    """lib/vocaliser_rawi.py: the stitched ensemble's own decode, as its publisher's text2tashkeel does it."""

    def setUp(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("numpy is the analyzers' environment's")

    def test_a_class_per_letter_and_none_on_a_space_and_nfc_out(self):
        vocab = {"char_to_idx": {"<PAD>": 0, "<UNK>": 1, " ": 2, "ك": 3, "ت": 4, "ب": 5, "ا": 6},
                 "diac_to_idx": {"": 0, "\u064e": 1, "\u0652": 2}}
        b = vocaliser_rawi.Backend.__new__(vocaliser_rawi.Backend)
        b.setup(vocab, FakeSession(lambda n: [1] * n))
        self.assertEqual(b.vowel("كتب كتاب"), unicodedata.normalize("NFC", "كَتَبَ كَتَاَبَ"))
        self.assertEqual(b.sess.seen[1], [[3, 4, 5, 2, 3, 4, 6, 5]])
        self.assertEqual(b.vowel("!"), "!")                                       # a class only on a letter
        self.assertEqual(b.vowel(""), "")

    def test_its_marks_and_hamza_seat_are_taken_off_first(self):
        vocab = {"char_to_idx": {"<UNK>": 1, "ا": 3, "\u0654": 9, "ن": 4}, "diac_to_idx": {"": 0}}
        b = vocaliser_rawi.Backend.__new__(vocaliser_rawi.Backend)
        b.setup(vocab, FakeSession(lambda n: [0] * n))
        b.vowel("أَنا")
        self.assertEqual(b.sess.seen[1], [[3, 4, 3]])                             # NFD: أ is ا + a hamza mark, taken off


class Worker(unittest.TestCase):
    def test_the_vocaliser_s_own_program_answers_in_the_speech_program(self):
        out = io.StringIO()
        with mock.patch.object(vocaliser_rawi.Backend, "vowel", lambda self, text: text + "\u064e"):
            vocaliser_rawi.serve("/nowhere", io.StringIO(json.dumps({"op": "vowel", "text": "ك"}) + "\n"
                                                         + "not json\n"), out)
        lines = [json.loads(x) for x in out.getvalue().splitlines()]
        self.assertEqual((lines[0]["ok"], lines[0]["text"]), (True, "ك\u064e"))
        self.assertFalse(lines[1]["ok"])

    def test_the_program_answers_a_request_for_vowels(self):
        import analyzerworker
        out = io.StringIO()
        with mock.patch.object(vocaliser_rawi.Backend, "vowel", lambda self, text: text + "\u064e"):
            analyzerworker.serve("/nowhere", io.StringIO(json.dumps({"op": "vowel", "text": "ك"}) + "\n"), out)
        got = json.loads(out.getvalue())
        self.assertEqual((got["ok"], got["text"]), (True, "ك\u064e"))


if __name__ == "__main__":
    unittest.main()
