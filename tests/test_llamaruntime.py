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


NO_READY = llamaruntime.no_ready


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        self.d = d
        for p in (mock.patch.object(llamaruntime, "HOME", os.path.join(d, "llm-scoring")),
                  mock.patch.object(llamaruntime, "FOLDER", os.path.join(d, "llm-scoring", "runtime")),
                  mock.patch.object(llamaruntime, "INSTALL", {"state": "not-requested"}),
                  mock.patch.object(llamaruntime, "compiler_missing", lambda: False),
                  mock.patch.object(llamaruntime, "no_ready", lambda: "Made for another computer."),   # the build road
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
                mock.patch.object(llamaruntime, "cannot", lambda: ""), mock.patch.object(llamaruntime, "_room", lambda n: None), \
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


class ReadyMade(Base):
    """The road without a compiler: which computers have it, and what it does with the files (all stand-ins)."""

    def on(self, key="linux x86_64", libc=("glibc", "2.40"), cpu="flags : fma f16c avx2 bmi2", mac=15, py=(3, 12, 1)):
        import getsentmodel
        info = os.path.join(self.d, "cpuinfo")
        with open(info, "w") as f:
            f.write("processor : 0\n%s\n" % cpu)
        with mock.patch.object(getsentmodel, "platform_key", lambda: key), mock.patch.object(getsentmodel, "_glibc", lambda: libc), \
                mock.patch.object(getsentmodel, "_mac_major", lambda: mac), mock.patch.object(llamaruntime, "CPUINFO", info), \
                mock.patch.object(llamaruntime.sys, "version_info", py):
            return NO_READY()

    def test_which_computers_have_it(self):
        self.assertEqual(self.on(), "")
        for kw, word in ((dict(cpu="flags : fma f16c avx bmi2"), "AVX2"), (dict(key="macOS x86_64"), "Intel"),
                         (dict(key=None), "no ready-made"), (dict(libc=("glibc", "2.12")), "glibc"),
                         (dict(libc=("", "")), "glibc"), (dict(key="macOS arm64", mac=10), "macOS 11"),
                         (dict(py=(3, 13, 0)), "Python 3.13")):
            self.assertIn(word, self.on(**kw), kw)
        for key in ("linux aarch64", "macOS arm64", "windows amd64"):
            with mock.patch.object(llamaruntime, "avx2", lambda: True):
                self.assertEqual(self.on(key=key, cpu="Features : fp asimd"), "", key)

    def test_the_pins(self):
        import llamapins
        for key, files in llamapins.WHEELS.items():
            tag = "0.3.38" if key == "macOS arm64" else "0.3.35"
            self.assertIn(tag, llamaruntime.VERSIONS)
            self.assertTrue(files[0][1].startswith(llamapins.PROJECT + "/releases/download/v%s/" % tag), key)
            self.assertEqual(len(files), 6)
            for name, url, size, sha in files:
                self.assertTrue(url.endswith("/" + name))
                self.assertTrue(url.startswith((llamapins.PROJECT, "https://files.pythonhosted.org/packages/")))
                self.assertRegex(sha, r"^[0-9a-f]{64}$")
                self.assertGreater(size, 1000)

    def install(self, fetch=None, starts=True, files=(("a.whl", "https://x/a.whl", 3, "0" * 64), ("b.whl", "https://x/b.whl", 4, "1" * 64))):
        self.pip, self.asked, said = [], [], []

        def arrive(url, dest, **kw):
            self.asked.append(url)
            with open(dest, "wb") as f:
                f.write(b"x" * kw["size"])
            kw["progress"](kw["size"], kw["size"], "")

        def pip(args, env, say, cancel):
            self.pip.append(args)
            with open(args[-1]) as f:
                self.wanted = f.read()
            lay(llamaruntime.FOLDER)
        with mock.patch.object(llamaruntime, "no_ready", lambda: ""), mock.patch.object(llamaruntime, "ready_files", lambda: list(files)), \
                mock.patch("download.fetch", fetch or arrive), mock.patch.object(llamaruntime, "_run", pip), \
                mock.patch("venv.EnvBuilder", lambda **k: mock.Mock(create=lambda d: os.makedirs(d, exist_ok=True))), \
                mock.patch.object(llamaruntime, "cannot", lambda: ""), \
                mock.patch.object(llamaruntime, "probe", lambda *a, **k: {"available": starts}):
            llamaruntime.build(say=lambda *a: said.append(a))
        return said

    def test_the_files_are_fetched_then_pip_has_no_network(self):
        said = self.install()
        self.assertEqual(self.asked, ["https://x/a.whl", "https://x/b.whl"])
        for flag in ("--no-index", "--no-deps", "--require-hashes"):
            self.assertIn(flag, self.pip[0])
        self.assertIn("../wheels/a.whl --hash=sha256:" + "0" * 64, self.wanted)
        self.assertEqual([a[1] for a in said if a[0].startswith("Fetching")], [0, 3, 3, 7])
        self.assertTrue(llamaruntime.here())
        self.assertFalse(os.path.exists(os.path.join(llamaruntime.HOME, "wheels")))

    def test_a_file_that_is_not_the_pinned_one_installs_nothing(self):
        def wrong(*a, **k):
            raise download.Mismatch("sha")
        with self.assertRaises(llamaruntime.ModelError) as e:
            self.install(fetch=wrong)
        self.assertIn("different from the one Parseh knows", str(e.exception))
        self.assertEqual(self.pip, [])
        self.assertFalse(os.path.exists(llamaruntime.FOLDER))

    def test_what_arrived_is_not_fetched_again(self):
        os.makedirs(os.path.join(llamaruntime.HOME, "wheels"))
        with open(os.path.join(llamaruntime.HOME, "wheels", "a.whl"), "wb") as f:
            f.write(b"xxx")
        self.install()
        self.assertEqual(self.asked, ["https://x/b.whl"])

    def test_one_that_does_not_start_is_taken_away_and_the_next_press_builds(self):
        import llamapins
        name = llamapins.WHEELS["linux x86_64"][0][0]
        with self.assertRaises(llamaruntime.ModelError) as e:
            self.install(starts=False, files=((name, "https://x/a.whl", 3, "0" * 64),))
        self.assertIn("next press builds it", str(e.exception))
        self.assertFalse(os.path.exists(llamaruntime.FOLDER))
        self.assertIn("did not start", self.on())

    def test_windows_without_its_runtime_is_said_with_where_to_get_it(self):
        with mock.patch.object(llamaruntime, "no_ready", lambda: ""), \
                mock.patch.object(llamaruntime, "windows_lacks", lambda: ["vcomp140.dll"]):
            self.assertIn("vcomp140.dll", llamaruntime.cannot())
            self.assertIn("microsoft.com", llamaruntime.cannot_link()["href"])

    def test_another_device_may_install_ready_made_files(self):
        with mock.patch.object(llamaruntime, "no_ready", lambda: ""), \
                mock.patch.object(glossmodelwriteget, "_start", return_value=({"ok": True}, 202)):
            self.assertEqual(sentmodelpage.api("get", {"model": "writing", "size": "small"}, network.LAN)[0], 202)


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
