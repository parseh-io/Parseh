# SPDX-License-Identifier: GPL-3.0-or-later
"""THE INSTALLED TIER'S PARTS (a0.8.7, the tests reworked, P4; tests/parts.py).

The real parts a test of the installed tier needs (a dictionary, an analyzer, a corpus, a translator, a model) are
copies kept for the tests in ONE folder, named by PARSEH_TEST_PARTS and laid out as a Parseh tree's own data
folders.  A test asks for them by name; where one is missing it is skipped, with the reason and the step that fills
it, never green.  Copies are never taken from Parseh-mine.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
import parts  # noqa: E402


class Trees(unittest.TestCase):
    def tree_with(self, *rels):
        t = Path(tempfile.mkdtemp(prefix="parts-tree-"))
        self.addCleanup(shutil.rmtree, t, True)
        for rel in rels:
            (t / rel).parent.mkdir(parents=True, exist_ok=True)
            (t / rel).write_bytes(b"data of " + rel.encode())
        return t


class Names(Trees):
    def test_a_part_is_a_kind_and_what_of_it(self):
        self.assertEqual(parts.parse("dict:fa"), ("dict", "fa"))
        self.assertEqual(parts.parse("corpus:fa-en"), ("corpus", "fa-en"))
        self.assertEqual(parts.parse("analysis:fa"), ("analysis", "fa"))
        for bad in ("dict", "fish:fa", "dict:", "dict:../x"):
            with self.assertRaises(ValueError, msg=bad):
                parts.parse(bad)

    def test_each_kind_names_the_files_of_a_tree_it_is(self):
        self.assertEqual(parts.files_of("dict:fa", self.tree_with("dict/fa.db", "dict/fa.sounds.kaamel.db",
                                                                  "dict/fr.db")),
                         ["dict/fa.db", "dict/fa.sounds.kaamel.db"])


class Asking(Trees):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="parts-"))
        self.addCleanup(shutil.rmtree, self.folder, True)

    def test_with_no_folder_named_the_test_is_skipped_and_says_how(self):
        with mock.patch.dict(os.environ, {"PARSEH_SANDBOX": str(self.folder)}):
            os.environ.pop("PARSEH_TEST_PARTS", None)
            with self.assertRaises(unittest.SkipTest) as cm:
                parts.need("dict:fa")
        self.assertIn("PARSEH_TEST_PARTS is not set", str(cm.exception))
        self.assertIn("dict:fa", str(cm.exception))

    def test_a_set_up_s_own_installs_are_the_parts_where_no_folder_is_named(self):
        real = self.folder / "copy"
        (real / "dict").mkdir(parents=True)
        (real / "dict" / "fa.db").write_text("x")
        sb = self.folder / "sandbox"
        (sb / "dict").mkdir(parents=True)
        (sb / "dict" / "fa.db").symlink_to(real / "dict" / "fa.db")
        with mock.patch.dict(os.environ, {"PARSEH_SANDBOX": str(sb)}):
            os.environ.pop("PARSEH_TEST_PARTS", None)
            self.assertEqual(parts.need("dict:fa"), {"dict:fa": [str(real / "dict" / "fa.db")]})
            self.assertRaises(unittest.SkipTest, parts.need, "dict:fa", "analysis:fa")

    def test_a_part_not_filled_is_skipped_by_name_with_the_step_that_fills_it(self):
        with mock.patch.dict(os.environ, {"PARSEH_TEST_PARTS": str(self.folder)}):
            with self.assertRaises(unittest.SkipTest) as cm:
                parts.need("dict:fa", "analysis:fa")
        said = str(cm.exception)
        self.assertIn("dict:fa", said)
        self.assertIn("analysis:fa", said)
        self.assertIn("tests/parts.py fill", said)

    def test_filled_from_a_tree_then_shown_in_the_sandbox_at_the_product_s_own_place(self):
        tree = self.tree_with("dict/fa.db", "dict/fa.sounds.kaamel.db", "dict/en.db")
        r = subprocess.run([sys.executable, str(HERE / "parts.py"), "fill", "dict:fa", "--from", str(tree)],
                           env=dict(os.environ, PARSEH_TEST_PARTS=str(self.folder)), capture_output=True, text=True,
                           timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        made = json.loads((self.folder / "parts.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(made["parts"]["dict:fa"]["files"]), ["dict/fa.db", "dict/fa.sounds.kaamel.db"])
        self.assertEqual(made["parts"]["dict:fa"]["from"], str(tree))
        self.assertFalse((self.folder / "dict" / "en.db").exists(), "only the part asked for")
        sb = Path(tempfile.mkdtemp(prefix="parts-sb-"))
        self.addCleanup(shutil.rmtree, sb, True)
        with mock.patch.dict(os.environ, {"PARSEH_TEST_PARTS": str(self.folder), "PARSEH_SANDBOX": str(sb)}):
            got = parts.need("dict:fa")
        self.assertEqual(got["dict:fa"], [str(self.folder / "dict" / "fa.db"),
                                          str(self.folder / "dict" / "fa.sounds.kaamel.db")])
        self.assertEqual((sb / "dict" / "fa.db").read_bytes(), b"data of dict/fa.db")

    def test_each_part_has_a_manifest_beside_it_with_its_source_date_and_hash(self):
        tree = self.tree_with("dict/fa.db", "dict/fa.sounds.kaamel.db")
        parts.fill(["dict:fa"], tree, folder=self.folder)
        m = json.loads((self.folder / "manifests" / "dict-fa.json").read_text(encoding="utf-8"))
        self.assertEqual(m["part"], "dict:fa")
        self.assertEqual(m["from"], str(tree))
        self.assertTrue(m["at"].startswith("20"))
        import hashlib
        self.assertEqual(m["units"]["dict/fa.db"]["sha256"], hashlib.sha256(b"data of dict/fa.db").hexdigest())
        self.assertEqual(len(m["sha256"]), 64)
        self.assertEqual(parts.about(["dict:fa"], self.folder),
                         {"dict:fa": {"from": str(tree), "at": m["at"], "sha256": m["sha256"]}})

    def test_a_folder_part_is_hashed_whole(self):
        tree = self.tree_with("analysis/models/x.udpipe", "analysis/runtime/bin/python", "analysis/runtime/lib/a.py")
        with mock.patch.object(parts, "_analysis_model", lambda code: "x.udpipe"):
            parts.fill(["analysis:fa"], tree, folder=self.folder)
        m = json.loads((self.folder / "manifests" / "analysis-fa.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(m["units"]), ["analysis/models/x.udpipe", "analysis/runtime"])
        self.assertEqual(m["units"]["analysis/runtime"]["files"], 2)

    def test_a_copy_changed_by_a_test_is_said(self):
        tree = self.tree_with("dict/fa.db")
        parts.fill(["dict:fa"], tree, folder=self.folder)
        self.assertEqual(parts.verify(self.folder), [])
        with open(self.folder / "dict" / "fa.db", "ab") as fh:
            fh.write(b"written by a test")
        self.assertEqual(parts.verify(self.folder), ["dict:fa: dict/fa.db changed since it was filled"])

    def test_parseh_mine_is_never_a_source(self):
        mine = self.folder.parent / ("Parseh-mine-" + self.folder.name)
        mine.mkdir()
        self.addCleanup(shutil.rmtree, mine, True)
        for where in (ROOT.parent / "Parseh-mine", mine, mine / "dict"):
            with self.assertRaises(ValueError, msg=str(where)):
                parts.fill(["dict:fa"], where, folder=self.folder)

    def test_a_part_missing_from_the_source_tree_fills_nothing(self):
        with self.assertRaises(ValueError):
            parts.fill(["dict:fa"], self.tree_with("dict/en.db"), folder=self.folder)
        self.assertFalse((self.folder / "parts.json").exists())

    def test_status_lists_what_is_here(self):
        parts.fill(["dict:fa"], self.tree_with("dict/fa.db"), folder=self.folder)
        r = subprocess.run([sys.executable, str(HERE / "parts.py"), "status"],
                           env=dict(os.environ, PARSEH_TEST_PARTS=str(self.folder)), capture_output=True, text=True,
                           timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("dict:fa", r.stdout)


if __name__ == "__main__":
    unittest.main()
