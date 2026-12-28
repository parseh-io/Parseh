# SPDX-License-Identifier: GPL-3.0-or-later
"""The program a language model runs in (a0.8.8, lib/llamaruntime.py): here or not, one press installs it with the
model, who may start that, what a failure says, and the writing model's step on Reading help.  Nothing is fetched or
built: pip is a stand-in."""
import os
import pathlib
import shutil
import tempfile
import threading
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent

import download             # noqa: E402
import glossladder          # noqa: E402
import glossmodel           # noqa: E402
import glossmodelwrite      # noqa: E402
import glossmodelwriteget   # noqa: E402
import llamaruntime         # noqa: E402
import network              # noqa: E402
import sentmodelpage        # noqa: E402


def lay(folder, version=llamaruntime.PIN, record=True):
    """An installed program's files, as far as here() reads them."""
    site = os.path.join(folder, *(("Lib",) if os.name == "nt" else ("lib", "python3.12")), "site-packages",
                        "llama_cpp_python-%s.dist-info" % version)
    os.makedirs(site)
    if record:
        open(os.path.join(site, "RECORD"), "w").close()
    py = llamaruntime.python()
    os.makedirs(os.path.dirname(py), exist_ok=True)
    open(py, "w").close()


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        self.d = d
        for p in (mock.patch.object(llamaruntime, "HOME", os.path.join(d, "llm-scoring")),
                  mock.patch.object(llamaruntime, "FOLDER", os.path.join(d, "llm-scoring", "runtime")),
                  mock.patch.object(llamaruntime, "INSTALL", {"state": "not-requested"}),
                  mock.patch.object(llamaruntime, "compiler_missing", lambda: False),
                  mock.patch.object(glossmodel, "FOLDER", os.path.join(d, "glossmodel")),
                  mock.patch.object(glossmodel, "WRITING", os.path.join(d, "glossmodel", "writing.json")),
                  mock.patch.object(glossmodelwriteget, "FOLDER", os.path.join(d, "glossmodel", "writing")),
                  mock.patch.dict(glossmodelwriteget._JOB, {"state": "idle"}, clear=True)):
            p.start()
            self.addCleanup(p.stop)
        glossmodel._READ.clear()
        self.addCleanup(glossmodel._READ.clear)

    def model(self):
        path = os.path.join(self.d, "m.gguf")
        with open(path, "wb") as f:
            f.write(b"x" * 1000)
        glossmodel.write_record({"name": "Qwen3 0.6B", "size": "small", "path": path, "earned": {}})
        glossmodel._READ.clear()


class Here(Base):
    def test_a_program_of_before_is_used_and_half_of_one_is_not(self):
        self.assertFalse(llamaruntime.here())
        self.assertIsNone(glossmodelwrite.runtime_python())
        lay(llamaruntime.FOLDER, record=False)
        self.assertFalse(llamaruntime.here(), "pip writes the record last: without it the install never ended")
        shutil.rmtree(llamaruntime.FOLDER)
        lay(llamaruntime.FOLDER, version="0.2.0")
        self.assertFalse(llamaruntime.here(), "a version the workers were never run with")
        shutil.rmtree(llamaruntime.FOLDER)
        lay(llamaruntime.FOLDER)
        self.assertEqual(glossmodelwrite.runtime_python(), llamaruntime.python())

    def test_the_writing_model_reads_nothing_of_the_transcript_reviews(self):
        for name in ("glossmodelwrite", "glossmodelwriteget", "glossmodelwriteworker", "llamaruntime", "llamabackend",
                     "llamahardware", "sentmodelpage", "glossladder"):
            text = (ROOT / "lib" / (name + ".py")).read_text(encoding="utf-8")
            self.assertNotRegex(text, r"import lmlikelihood|from lmlikelihood", name)
        for name in ("glossmodelwrite.py", "glossmodelwriteget.py", "llamaruntime.py", "sentmodelpage.py", "glossladder.py",
                     "glossladder.js"):
            text = (ROOT / "lib" / name).read_text(encoding="utf-8")
            self.assertNotIn("/settings/lm-likelihood", text, name)
            self.assertNotIn("Settings \\u2192 LM likelihood", text, name)


class Installing(Base):
    def build(self, log="", code=0, **kw):
        """llamaruntime.build with an environment and a pip that are stand-ins -> the lines said."""
        said = []

        def pip(args, env, say, cancel):
            os.makedirs(llamaruntime.HOME, exist_ok=True)
            with open(llamaruntime.log_file(), "w", encoding="utf-8") as f:
                f.write(log)
            for line in log.splitlines():
                got = llamaruntime._progress(line)
                if got:
                    say(*got)
            if code:
                raise llamaruntime.ModelError(llamaruntime.why_failed(log))
            lay(llamaruntime.FOLDER)

        class Venv:
            def __init__(self, **k):
                pass

            def create(self, folder):
                os.makedirs(folder, exist_ok=True)
        with mock.patch.object(llamaruntime, "_run", pip), mock.patch("venv.EnvBuilder", Venv), \
                mock.patch.object(llamaruntime, "cannot", lambda: ""), mock.patch.object(llamaruntime, "_room", lambda: None), \
                mock.patch.object(llamaruntime, "probe", lambda *a, **k: {"available": kw.get("starts", True)}):
            llamaruntime.build(say=lambda line, done=None, total=None: said.append((line, done, total)))
        return said

    def test_it_says_how_far_it_is_and_ends_installed(self):
        said = self.build("[ 12%] Building CXX object a.o\n[120/240] Building b.o\nInstalling collected packages: numpy\n")
        self.assertIn(("Building the program on this computer: 12 %", 12, 100), said)
        self.assertIn(("Building the program on this computer: 50 %", 120, 240), said)
        self.assertTrue(llamaruntime.here())
        self.assertEqual(llamaruntime.INSTALL["state"], "complete")

    def test_no_compiler_is_said_as_what_to_do_and_nothing_half_made_stays(self):
        with self.assertRaises(llamaruntime.ModelError) as e:
            self.build("CMake Error: CMAKE_C_COMPILER not set, after EnableLanguage\n", code=1)
        self.assertIn("no C++ compiler", str(e.exception))
        self.assertEqual(llamaruntime.INSTALL["state"], "failed")
        self.assertFalse(os.path.exists(llamaruntime.FOLDER))
        self.assertIn("CMAKE_C_COMPILER", llamaruntime.log_text(), "the log is kept for the page")

    def test_what_stopped_it_in_words(self):
        for log, word in (("OSError: [Errno 28] No space left on device", "disk is full"),
                          ("NewConnectionError: Temporary failure in name resolution", "internet"),
                          ("something new", "What it said is below")):
            self.assertIn(word, llamaruntime.why_failed(log))

    def test_a_program_that_does_not_start_is_taken_away(self):
        with self.assertRaises(llamaruntime.ModelError):
            self.build("", starts=False)
        self.assertFalse(os.path.exists(llamaruntime.FOLDER))

    @unittest.skipIf(os.name == "nt", "process groups")
    def test_stop_ends_pip_and_what_it_started(self):
        os.makedirs(os.path.join(llamaruntime.HOME, "tmp"))
        cancel = threading.Event()
        threading.Timer(0.5, cancel.set).start()
        child = os.path.join(self.d, "child")
        fake = os.path.join(self.d, "fake")
        with open(fake, "w") as f:
            f.write("sleep 300 &\necho $! > %s\nwait\n" % child)
        with self.assertRaises(download.Cancelled):
            llamaruntime._run(["/bin/sh", fake], dict(os.environ, TMPDIR=os.path.join(llamaruntime.HOME, "tmp")), lambda *a: None, cancel)
        pid = int(open(child).read())
        for _ in range(50):
            try:
                with open("/proc/%d/stat" % pid) as f:
                    if f.read().split(")")[-1].split()[0] == "Z":
                        break
            except OSError:
                break
            threading.Event().wait(0.1)
        else:
            self.fail("the program pip started is still running")


class OnePress(Base):
    def run_now(self, *a, **k):
        """tasks.start, at once and in this thread."""
        class T:
            record = {}

            def __call__(self, *a, **k):
                pass
        try:
            a[2](T())
        except (RuntimeError, Exception):
            pass
        return "t"

    def test_a_size_brings_its_program_first(self):
        order = []

        def build(say, cancel):
            order.append("program")
            lay(llamaruntime.FOLDER)
        with mock.patch.object(llamaruntime, "build", build), mock.patch("tasks.start", self.run_now), \
                mock.patch.object(llamaruntime, "cannot", lambda: ""), \
                mock.patch("download.fetch", lambda *a, **k: order.append("model")), \
                mock.patch.object(glossmodelwriteget, "_use", lambda *a: order.append("asked")):
            glossmodelwriteget.get("small")
        self.assertEqual(order, ["program", "model", "asked"])
        self.assertEqual(glossmodelwriteget.job()["state"], "done")

    def test_a_program_that_fails_is_said_and_no_model_is_fetched(self):
        def build(say, cancel):
            raise llamaruntime.ModelError("no compiler here")
        with mock.patch.object(llamaruntime, "build", build), mock.patch("tasks.start", self.run_now), \
                mock.patch.object(llamaruntime, "cannot", lambda: ""), \
                mock.patch("download.fetch", side_effect=AssertionError("fetched")):
            glossmodelwriteget.get("small")
        j = glossmodelwriteget.job()
        self.assertEqual((j["state"], j["error"], j["failed_at"]), ("failed", "no compiler here", "program"))

    def test_stop_says_what_it_left(self):
        def stopped(say, cancel):
            raise download.Cancelled()
        with mock.patch.object(llamaruntime, "build", stopped), mock.patch("tasks.start", self.run_now), \
                mock.patch.object(llamaruntime, "cannot", lambda: ""):
            glossmodelwriteget.get("small")
            j = glossmodelwriteget.job()
            self.assertEqual(j["state"], "stopped")
            self.assertIn("The program is not installed", j["said"])
            lay(llamaruntime.FOLDER)
            with mock.patch("download.fetch", side_effect=download.Cancelled()), \
                    mock.patch.object(download, "leftover", lambda dest: 5):
                glossmodelwriteget.get("small")
        self.assertIn("What arrived of the model is kept", glossmodelwriteget.job()["said"])

    def test_another_device_never_starts_a_build_from_source(self):
        with mock.patch.object(glossmodelwriteget, "_start", side_effect=AssertionError("started")):
            status, got = sentmodelpage.api("get", {"model": "writing", "size": "small"}, network.LAN)
            self.assertEqual(status, 403)
            self.assertIn("computer", got["error"])
            lay(llamaruntime.FOLDER)
            self.assertEqual(sentmodelpage.api("remove", {"model": "writing", "program": True}, network.LAN)[0], 403)
        with mock.patch.object(glossmodelwriteget, "_start", return_value=({"ok": True}, 202)):
            self.assertEqual(sentmodelpage.api("get", {"model": "writing", "size": "small"}, network.LAN)[0], 202,
                             "with the program here, a size is a pinned file like the others")


class TheStep(Base):
    def test_nothing_here_both_are_named_with_their_sizes_and_one_press(self):
        with mock.patch.object(llamaruntime, "cannot", lambda: ""):
            s = glossladder._writing()
            away = glossladder._writing(network.LAN)
        self.assertEqual([x["here"] for x in s["parts"]], [False, False])
        self.assertRegex(s["parts"][0]["say"], r"not here yet, 6\d\d MB to fetch")
        self.assertEqual(s["install"]["body"], {"model": "writing", "size": "small"})
        self.assertEqual(s["button"], "Install both")
        self.assertEqual(s["size"], glossmodelwrite.SIZES["small"]["size"] + llamaruntime.plan()["download"])
        self.assertIsNone(away["install"], "a build from source is started at the computer")
        self.assertIn("at the computer", away["what"])

    def test_the_model_without_its_program_asks_for_the_program_alone(self):
        self.model()
        with mock.patch.object(llamaruntime, "cannot", lambda: ""):
            s = glossladder._writing()
        self.assertEqual([x["here"] for x in s["parts"]], [True, False])
        self.assertEqual(s["install"]["body"], {"model": "writing", "program": True})
        lay(llamaruntime.FOLDER)
        s = glossladder._writing()
        self.assertEqual([x["here"] for x in s["parts"]], [True, True])
        self.assertIsNone(s["install"])

    def test_installed_but_of_no_use_to_the_pair_is_said(self):
        self.model()
        self.assertIn("Translated sentences", glossladder._writing_idle("fa", "en", False))
        self.assertIn("has not tried it", glossladder._writing_idle("fa", "en", True))
        for ok, want in ((False, "not right often enough"), (True, "")):
            glossmodel.write_record(dict(glossmodel.writing_record(), earned={"fa": {"pick": {"ok": ok}}}))
            glossmodel._READ.clear()
            got = glossladder._writing_idle("fa", "en", True)
            self.assertIn(want, got)
            self.assertEqual(bool(got), bool(want))

    def test_no_compiler_is_said_before_any_press(self):
        with mock.patch.object(llamaruntime, "compiler_missing", lambda: True), \
                mock.patch("importlib.util.find_spec", lambda n: object()):
            s = glossladder._writing()
        self.assertIsNone(s["install"])
        self.assertIn("no C++ compiler", s["what"])

    def test_under_way_and_failed(self):
        glossmodelwriteget._JOB.update(state="running", now="Building", done=3, total=10)
        s = glossladder._writing()
        self.assertEqual(s["busy"], {"now": "Building", "done": 3, "total": 10})
        self.assertTrue(s["stop"])
        glossmodelwriteget._JOB.update(state="failed", error="It broke.", failed_at="program")
        with mock.patch.object(llamaruntime, "cannot", lambda: ""):
            s = glossladder._writing()
        self.assertEqual(s["failed"], "It broke.")
        self.assertTrue(s["install"], "it can be tried again")


if __name__ == "__main__":
    unittest.main()
