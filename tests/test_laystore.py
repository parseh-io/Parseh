# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A NEW COMPUTER GETS THE TESTS' PARTS WITH (a0.8.9): tests/laystore.py and tests/chromium.py, with installers and a
download made up here: nothing is fetched."""
import contextlib
import hashlib
import io
import json
import os
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import chromium
import laystore

PUT = "import os; os.makedirs('mt/%s'); open('mt/%s/meta.json', 'w').write('{}')"


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="laystore-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)


class Lay(Folder):
    def test_each_part_by_its_installer_once_and_what_it_is_made_of_is_written_down(self):
        asks = [("one", "mt/one/meta.json", ["-c", PUT % ("one", "one")]), ("two", "mt/two/meta.json", ["-c", "raise SystemExit(3)"])]
        said, at = [], self.tmp / "kept"
        with mock.patch.object(laystore, "parts", lambda _all=False: asks), mock.patch.object(laystore, "program", lambda _to: None):
            self.assertEqual(laystore.lay(at, say=said.append), ["two"])
            self.assertIn("NOT HAD   two (its installer ended with 3)", said)
            rec = json.loads((at / "laid.json").read_text(encoding="utf-8"))
            self.assertEqual(list(rec), ["one"])
            self.assertEqual(rec["one"]["files"], {"mt/one/meta.json": [2, hashlib.sha256(b"{}").hexdigest()]})
            asks[1] = ("two", "mt/two/meta.json", ["-c", PUT % ("two", "two")])
            del said[:]
            self.assertEqual(laystore.lay(at, say=said.append), [], "asked again it goes on")
            self.assertEqual(said[0], "here      one", "what is there is not fetched twice")

    def test_a_folder_that_is_somebody_s_is_not_filled(self):
        (self.tmp / "a").write_text("x", encoding="utf-8")
        for folder in (self.tmp, laystore.ROOT, laystore.ROOT / "dict"):
            with self.assertRaises(SystemExit) as e:
                laystore.lay(folder)
            self.assertIn("is not a folder this command may fill", str(e.exception))

    def test_the_program_in_it_is_the_checkout_s_own_without_its_tests(self):
        laystore.program(self.tmp)
        for rel in ("lib/getmt.py", "lib/languages.json", "serve.py"):
            self.assertEqual((self.tmp / rel).read_bytes(), (laystore.ROOT / rel).read_bytes())
        self.assertFalse((self.tmp / "tests").exists())

    def test_every_installer_named_is_there(self):
        few, all_ = laystore.parts(), laystore.parts(True)
        self.assertLess(len(few), len(all_))
        self.assertGreater(len(all_), 40)
        self.assertEqual(len({n for n, _w, _a in all_}), len(all_))
        for name, _where, ask in all_:
            if ask[0] != "-c":
                self.assertTrue((laystore.ROOT / ask[0]).is_file(), name)
            else:
                compile(ask[1], name, "exec")


class Browser(Folder):
    def program(self, *parts):
        p = self.tmp.joinpath(*parts)
        p.parent.mkdir(parents=True)
        p.write_text("", encoding="utf-8")
        return str(p)

    def test_the_one_named_then_the_kept_one_then_the_newest_left_by_a_playwright(self):
        env = {"HOME": str(self.tmp), "PARSEH_TEST_STORE": str(self.tmp / "kept")}
        self.assertEqual(chromium.find(env), "")
        self.program(".cache", "ms-playwright", "chromium-987", "chrome-linux", "chrome")
        new = self.program(".cache", "ms-playwright", "chromium-1234", "chrome-linux64", "chrome")
        self.assertEqual(chromium.find(env), new)
        kept = self.program("kept", "chromium", *chromium.PINS["linux64"][2].split("/"))
        self.assertEqual(chromium.find(env), kept)
        self.assertEqual(chromium.find({**env, "CHROME_BIN": "/mine"}), "/mine")

    def test_the_pinned_build_is_unpacked_and_another_is_refused_with_nothing_left(self):
        made = io.BytesIO()
        with zipfile.ZipFile(made, "w") as z:
            z.writestr("chrome-x/chrome", "a program")
        zipped = made.getvalue()
        to = str(self.tmp / "chromium")
        with mock.patch.object(chromium, "kind", lambda: "x"), mock.patch.object(chromium.urllib.request, "urlopen", lambda *_a, **_k: io.BytesIO(zipped)):
            with mock.patch.dict(chromium.PINS, {"x": (len(zipped), "0" * 64, "chrome-x/chrome")}), self.assertRaises(SystemExit) as e:
                chromium.get(to, say=lambda _s: None)
            self.assertIn("is not the pinned browser", str(e.exception))
            self.assertEqual(os.listdir(to), [])
            with mock.patch.dict(chromium.PINS, {"x": (len(zipped), hashlib.sha256(zipped).hexdigest(), "chrome-x/chrome")}):
                self.assertEqual(chromium.get(to, say=lambda _s: None), os.path.join(to, "chrome-x/chrome"))
        self.assertEqual(Path(to, "chrome-x/chrome").read_text(encoding="utf-8"), "a program")
        self.assertEqual(os.listdir(to), ["chrome-x"])

    def test_the_words_where_there_is_none_do_not_send_to_playwright(self):
        with mock.patch.dict(os.environ, {"HOME": str(self.tmp), "CHROME_BIN": "", "PARSEH_TEST_STORE": ""}), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(chromium.find(), "")
        self.assertIn("tests/laystore.py", chromium.NONE)
        self.assertIn("Not `playwright install`", chromium.NONE)


if __name__ == "__main__":
    unittest.main()
