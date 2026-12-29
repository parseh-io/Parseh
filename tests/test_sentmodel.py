# SPDX-License-Identifier: GPL-3.0-or-later
"""The optional sentence model (a0.8.5): its pins, the seam the Words builder calls (docs/words.md, "The sentence
model"), the worker's arithmetic, the install from a made-up download (fetched, stopped, resumed, failed in words,
removed), and its door in Settings.

    python3 -m unittest discover -s tests -p test_sentmodel.py

Never downloads PyTorch or LaBSE: the program is two tiny fake wheels and the model three made-up files, served on
127.0.0.1 (tests/sentmodelfake.py), installed into a temporary folder.  Nothing under config/ is touched.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import download          # noqa: E402
import getsentmodel      # noqa: E402
import languages         # noqa: E402
import sentmodel         # noqa: E402
import sentmodelfake     # noqa: E402
import sentmodelpins as pins   # noqa: E402
import sentmodelworker as W    # noqa: E402

HEX = re.compile(r"^[0-9a-f]{64}$")


class Pins(unittest.TestCase):
    def test_every_computer_has_the_pinned_program(self):
        self.assertEqual(set(pins.WHEELS), {"linux x86_64", "linux aarch64", "macOS arm64", "windows amd64"})
        for key, rows in pins.WHEELS.items():
            names = {r[0].split("-")[0].lower() for r in rows}
            self.assertIn("torch", names, key)
            self.assertIn("transformers", names, key)
            torch = [r for r in rows if r[0].startswith("torch-")][0]
            self.assertTrue(torch[0].startswith("torch-%s" % pins.TORCH_VERSION), torch[0])
            self.assertTrue([r for r in rows if r[0].startswith("transformers-%s-" % pins.TRANSFORMERS_VERSION)], key)
            for name, url, size, sha in rows:
                self.assertTrue(name.endswith(".whl"), name)
                self.assertTrue(url.startswith("https://"), url)
                self.assertTrue(HEX.match(sha), name)
                self.assertGreater(size, 0, name)
                self.assertTrue(re.search(r"-(cp312-cp312|cp3\d+-abi3|py3-none|py2\.py3-none)-", name), name)
            self.assertEqual(len({r[0].split("-")[0].lower() for r in rows}), len(rows), "one file a package: " + key)
        self.assertIn("colorama", {r[0].split("-")[0] for r in pins.WHEELS["windows amd64"]})
        self.assertFalse([r for r in sum(pins.WHEELS.values(), ()) if "nvidia" in r[0].lower() or "cuda" in r[0]])

    def test_model_files_are_pinned(self):
        for name in ("config.json", "model.safetensors", "tokenizer.json", "vocab.txt", "2_Dense/model.safetensors"):
            sha, size = pins.MODEL_FILES[name]
            self.assertTrue(HEX.match(sha), name)
            self.assertGreater(size, 0)
        self.assertEqual(len(pins.MODEL_REVISION), 40)
        self.assertGreater(pins.MODEL_FILES["model.safetensors"][1], 1800 * 1000 * 1000)

    def test_every_language_of_parseh_is_known_to_the_model(self):
        for code in languages.CODES:
            self.assertTrue(sentmodel.knows(code), code)
        for code in languages.GLOSS_CODES:
            self.assertTrue(sentmodel.knows(code), code)
        self.assertTrue(sentmodel.knows("ar.egy"), "a variety is its language")
        self.assertFalse(sentmodel.knows("xx"))
        self.assertFalse(sentmodel.knows(""))


class Seam(unittest.TestCase):
    def test_the_made_up_scorer_stands_in(self):
        with mock.patch.dict(os.environ, {sentmodel.ENV_FAKE: os.path.join(ROOT, "tests", "sentmodelfake.py")}):
            self.assertEqual(sentmodel.status(), {"installed": True, "pin": "fake-pin-1"})
            self.assertFalse(sentmodel.knows("xx"))
            with sentmodel.open() as s:
                self.assertEqual(s.score([("a", "a"), ("a", "b")]), [1.0, 0.5])

    def test_not_installed_is_said_and_raised(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(getsentmodel, "FOLDER", tmp):
            self.assertEqual(sentmodel.status(), {"installed": False, "pin": None})
            with self.assertRaises(sentmodel.Unavailable) as e:
                sentmodel.open()
            self.assertIn("Settings", str(e.exception))

    def test_pin_follows_the_worker_code(self):
        a = getsentmodel.pin()
        self.assertIn(pins.MODEL_REVISION[:12], a)
        with mock.patch.object(getsentmodel, "_worker_digest", lambda: "00000000"):
            self.assertNotEqual(getsentmodel.pin(), a)


class PairPage(unittest.TestCase):
    """E: the pair's tick, kept per pair, and what the pair's page is told of the model."""

    def test_the_tick_is_a_pair_setting_on_by_default(self):
        import wordstore
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(wordstore, "WORDS_DIR", tmp):
            self.assertIs(wordstore.settings("it", "en")["sentence_model"], True)
            wordstore.set_settings("it", "en", {"sentence_model": False})
            self.assertIs(wordstore.settings("it", "en")["sentence_model"], False)
            with self.assertRaises(wordstore.WordsError):
                wordstore.set_settings("it", "en", {"sentence_model": "no"})

    def test_the_page_is_told_installed_known_and_where(self):
        import wordspage
        with mock.patch.dict(os.environ, {sentmodel.ENV_FAKE: os.path.join(ROOT, "tests", "sentmodelfake.py")}):
            self.assertEqual(wordspage.sentmodel_view("it", "en"), {"installed": True, "knows": True, "unknown": [],
                                                                    "page": "/settings/sentence-model/"})
            with mock.patch.object(sentmodel, "knows", lambda c: c != "it"):
                v = wordspage.sentmodel_view("it", "en")
                self.assertEqual((v["knows"], v["unknown"]), (False, [languages.get("it").name]))
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(getsentmodel, "FOLDER", tmp):
            self.assertFalse(wordspage.sentmodel_view("it", "en")["installed"])


class Arithmetic(unittest.TestCase):
    def test_pieces_go_to_the_group_whose_spans_hold_them(self):
        # سفارش ... دادم: one group of two spans; [CLS] and [SEP] in none; a piece across two words in none
        offsets = [(0, 0), (0, 2), (3, 8), (9, 12), (13, 17), (4, 10), (0, 0)]
        spans = [[[0, 2]], [[3, 8], [13, 17]], [[9, 12]]]
        self.assertEqual(W.groups_of_pieces(offsets, spans), [None, 0, 1, 2, 1, None, None])

    def test_links_are_the_pairs_that_choose_each_other(self):
        sim = [[0.9, 0.1, 0.2],
               [0.8, 0.3, 0.1],
               [0.1, None, 0.7]]
        self.assertEqual(W.mutual(sim), [[0, 0, 0.9], [2, 2, 0.7]])
        self.assertEqual(W.mutual([[0.5, 0.5]]), [[0, 0, 0.5]], "a tie goes to the lower index")
        self.assertEqual(W.mutual([[None]]), [])
        self.assertEqual(W.mutual([]), [])


def _pip_ok():
    import importlib.util
    return importlib.util.find_spec("ensurepip") is not None and getsentmodel.platform_key() in pins.WHEELS


@unittest.skipUnless(_pip_ok(), "this Python cannot make an environment")
class Install(unittest.TestCase):
    """The whole install from a made-up download, in steps that build on each other."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="parseh-sentmodel-test-")
        cls.server = sentmodelfake.Server({})
        cls.undo = sentmodelfake.use(cls.server, os.path.join(cls.tmp, "sentmodel"))
        import tasks
        cls._tasks_store = tasks.STORE if hasattr(tasks, "STORE") else None
        tasks.STORE = os.path.join(cls.tmp, "tasks")

    @classmethod
    def tearDownClass(cls):
        import tasks
        tasks.STORE = cls._tasks_store
        getsentmodel.stop_all()
        cls.undo()
        cls.server.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def wait(self, state, seconds=120):
        end = time.time() + seconds
        while time.time() < end:
            if getsentmodel.job().get("state") == state:
                return getsentmodel.job()
            time.sleep(0.05)
        self.fail("no %s: %r" % (state, getsentmodel.job()))

    def test_1_sizes_before(self):
        s = getsentmodel.sizes()
        want = sum(r[2] for r in pins.WHEELS[getsentmodel.platform_key()]) + \
            sum(b for _h, b in pins.MODEL_FILES.values())
        self.assertEqual(s["download"], want)
        self.assertEqual(s["have"], 0)
        self.assertFalse(getsentmodel.installed())

    def test_2_stop_keeps_what_arrived(self):
        self.server.slow["/m/model.safetensors"] = 0.05
        answer, code = getsentmodel.start()
        self.assertEqual(code, 202)
        end = time.time() + 120
        while time.time() < end and not download.leftover(os.path.join(getsentmodel.model_dir(), "model.safetensors")):
            time.sleep(0.05)
        self.assertTrue(getsentmodel.runtime_here(), "the program is installed before the model is fetched")
        self.assertTrue(getsentmodel.stop())
        self.wait("stopped")
        part = download.leftover(os.path.join(getsentmodel.model_dir(), "model.safetensors"))
        self.assertGreater(part, 0, "the .part is kept")
        self.assertFalse(getsentmodel.installed())
        s = getsentmodel.sizes()
        left = sum(b for _h, b in pins.MODEL_FILES.values()) - s["have"]
        self.assertEqual(s["download"] - s["have"], left,
                         "with the program installed, what is left to fetch is the model's rest alone")
        self.assertLess(left, sum(b for _h, b in pins.MODEL_FILES.values()))
        self.assertFalse(os.path.exists(getsentmodel.wheels_dir()), "the wheels go once installed")

    def test_3_a_failure_is_said_in_words(self):
        self.server.slow.clear()
        self.server.fail["/m/model.safetensors"] = 503
        getsentmodel.start()
        job = self.wait("failed")
        self.assertIn("503", job["error"])
        self.assertIn("Go on", job["error"])
        self.assertNotIn("Traceback", job["error"])
        self.server.fail.clear()

    def test_4_go_on_resumes(self):
        self.server.requests.clear()
        getsentmodel.start()
        self.wait("done")
        asked = [r for p, r in self.server.requests if p == "/m/model.safetensors"]
        self.assertTrue(asked and asked[0] and asked[0].startswith("bytes="), asked)
        self.assertFalse([p for p, _ in self.server.requests if p.startswith("/w/")], "the program is not fetched again")
        self.assertTrue(getsentmodel.installed())
        self.assertIsNotNone(sentmodel.status()["pin"])
        mark = getsentmodel._read_json(os.path.join(getsentmodel.runtime_dir(), getsentmodel.RUNTIME_MARK))
        self.assertEqual(mark["generation"], pins.GENERATION)

    def test_5_a_wrong_file_is_thrown_away(self):
        name = "config.json"
        os.unlink(os.path.join(getsentmodel.model_dir(), name))
        good = self.server.files["/m/" + name]
        self.server.files["/m/" + name] = b"x" * len(good)
        getsentmodel.start()
        job = self.wait("failed")
        self.assertIn("different from the one Parseh knows", job["error"])
        self.assertFalse(os.path.exists(os.path.join(getsentmodel.model_dir(), name)))
        self.server.files["/m/" + name] = good
        getsentmodel.start()
        self.wait("done")
        self.assertTrue(getsentmodel.installed())

    def test_6_too_little_room_is_refused_in_words(self):
        os.unlink(os.path.join(getsentmodel.model_dir(), "config.json"))
        fake = mock.Mock(free=10)
        with mock.patch.object(shutil, "disk_usage", lambda p: fake):
            getsentmodel.start()
            job = self.wait("failed")
        self.assertIn("Free some space", job["error"])
        getsentmodel.start()
        self.wait("done")

    def test_7_the_scorer_runs_its_program(self):
        prog = os.path.join(self.tmp, "fakeworker.py")
        with open(prog, "w") as f:
            f.write(sentmodelfake.FAKE_WORKER)
        with mock.patch.object(getsentmodel, "WORKER", prog):
            with sentmodel.open() as s:
                self.assertEqual(s.pin, getsentmodel.pin())
                self.assertTrue(getsentmodel.in_use())
                with self.assertRaises(getsentmodel.ModelError):
                    getsentmodel.remove()
                self.assertEqual(s.score([("the cat", "the cat"), ("a b", "c d")]), [1.0, 0.0])
                self.assertEqual(s.links([{"a": "x y", "b": "u v", "a_spans": [[[0, 1]], [[2, 3]]],
                                           "b_spans": [[[0, 1]], [[2, 3]]]}], 8), [[[0, 0, 1.0], [1, 1, 1.0]]])
                self.assertTrue(getsentmodel.WORKER_PROGRAM.alive())
            self.assertFalse(getsentmodel.in_use())
            self.assertFalse(getsentmodel.WORKER_PROGRAM.alive(), "a build that closes it ends the program")
            stop = threading.Event()
            with sentmodel.open(cancel=stop) as s:
                threading.Timer(0.5, stop.set).start()
                t0 = time.time()
                with self.assertRaises(download.Cancelled):
                    s.score([("SLOW", "x")])
                self.assertLess(time.time() - t0, 10)
                self.assertFalse(getsentmodel.WORKER_PROGRAM.alive())

    def test_8_remove_takes_the_folder(self):
        self.assertTrue(getsentmodel.remove())
        self.assertFalse(os.path.exists(getsentmodel.FOLDER))
        self.assertFalse(getsentmodel.installed())
        self.assertEqual(sentmodel.status(), {"installed": False, "pin": None})


class GoOnAtOnce(unittest.TestCase):
    """Go on pressed the moment the page says "stopped" (a0.8.8).  The install said it before it had put its temporary
    folder away, and the folder that went was then the next install's: pip stopped with "no such file"."""

    def test_the_folder_of_the_stopped_one_is_gone_before_it_says_stopped(self):
        import tasks
        tmp = tempfile.mkdtemp(prefix="parseh-sentmodel-test-")
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        server = sentmodelfake.Server({})
        self.addCleanup(server.close)
        self.addCleanup(sentmodelfake.use(server, os.path.join(tmp, "sentmodel")))
        self.addCleanup(getsentmodel.stop_all)
        for patch in (mock.patch.object(tasks, "STORE", os.path.join(tmp, "tasks")),
                      mock.patch.object(getsentmodel, "_JOB", {"state": "idle"})):
            patch.start()
            self.addCleanup(patch.stop)
        run, rmtree, first = getsentmodel._run, shutil.rmtree, []
        going, go, installing, gone = (threading.Event() for _ in range(4))
        self.addCleanup(go.set)

        def pip(*a):
            if not first:                   # Stop, pressed while PyTorch is being installed
                first.append(threading.current_thread())
                getsentmodel.stop()
            elif threading.current_thread() is not first[0]:
                installing.set()
                self.assertTrue(gone.wait(60))
            return run(*a)

        def away(path, *a, **kw):
            mine = path == getsentmodel.tmp_dir() and first and threading.current_thread() is first[0]
            if mine:
                going.set()
                go.wait(60)
            rmtree(path, *a, **kw)
            if mine:
                gone.set()

        def ended():
            end = time.time() + 120
            while time.time() < end and getsentmodel.running():
                time.sleep(0.02)
            return getsentmodel.job()

        with mock.patch.object(getsentmodel, "_run", pip), mock.patch.object(shutil, "rmtree", away):
            getsentmodel.start()
            self.assertTrue(going.wait(60), getsentmodel.job())
            early = not getsentmodel.running()      # the folder is still there: is it said to be over already?
            if early:                               # then a person can go on, and the new install is under way as it goes
                getsentmodel.start()
                self.assertTrue(installing.wait(60), getsentmodel.job())
            go.set()
            if not early:
                self.assertEqual(ended()["state"], "stopped")
                getsentmodel.start()
            job = ended()
        self.assertEqual((job["state"], job["error"]), ("done", ""))
        self.assertTrue(getsentmodel.installed())
        self.assertFalse(early, "stopped was said with its folder still to go")


class Refusals(unittest.TestCase):
    def test_another_python_is_told_what_to_do(self):
        with mock.patch.object(sys, "version_info", (3, 11, 0)):
            self.assertIn("Python 3.12", getsentmodel.cannot_run())

    def test_an_intel_mac_is_told(self):
        with mock.patch.object(getsentmodel, "platform_key", lambda: "macOS x86_64"):
            self.assertIn("Intel", getsentmodel.cannot_run())
            with self.assertRaises(getsentmodel.ModelError):
                getsentmodel.start()

    def test_an_old_glibc_is_told(self):
        with mock.patch.object(getsentmodel, "platform_key", lambda: "linux x86_64"), \
                mock.patch.object(getsentmodel, "_glibc", lambda: ("glibc", "2.17")):
            self.assertIn("glibc 2.28", getsentmodel.cannot_run())


class Door(unittest.TestCase):
    def test_state_and_refusals(self):
        import sentmodelpage
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(getsentmodel, "FOLDER", tmp):
            code, v = sentmodelpage.api("state", {})
            self.assertEqual(code, 200)
            self.assertFalse(v["model"]["installed"])
            self.assertGreater(v["model"]["sizes"]["download"], 1900 * 1000 * 1000)
            self.assertEqual(v["unknown"], [])
            with mock.patch("appmode.on", lambda: True):
                code, v = sentmodelpage.api("get", {})
                self.assertEqual(code, 400)
                self.assertIn("never on a device", v["error"])
            self.assertEqual(sentmodelpage.api("nothing", {})[0], 404)

    def test_the_hub_has_the_door_on_a_computer_only(self):
        import network
        import settingspage
        import glossmodel
        import glossmodelsent
        # never the install's own models (a checkout with glossmodel/writing.json said "writing model: large", one
        # with the light sentence model in glossmodel/sentence/ "light sentence model")
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(getsentmodel, "FOLDER", tmp), \
                mock.patch.object(network, "STORE", os.path.join(tmp, "network.json")), \
                mock.patch.object(glossmodel, "FOLDER", tmp), \
                mock.patch.object(glossmodel, "WRITING", os.path.join(tmp, "writing.json")), \
                mock.patch.object(glossmodelsent, "FOLDER", os.path.join(tmp, "glossmodel")):
            hub = settingspage.hub()
            self.assertIn('href="/settings/sentence-model/"', hub)
            self.assertIn("none installed", hub)    # a0.8.7: one door, three models
            self.assertIn('<a class="door" data-layout="browser" href="/settings/sentence-model/"', hub,
                          "hidden on the phone form")
        for route in ("state", "get", "stop", "remove"):
            self.assertIn("/settings/api/sentence-model/" + route, settingspage.ROUTES)
        self.assertIn('<a data-layout="browser" class="sdoor" href="/settings/sentence-model/"',
                      settingspage.settings_doors("/settings/"), "hidden on the phone form")


if __name__ == "__main__":
    unittest.main()
