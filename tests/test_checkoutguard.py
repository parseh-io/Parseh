# SPDX-License-Identifier: GPL-3.0-or-later
"""THE CHECKOUT IS AS IT WAS (a0.8.7, the tests reworked, P2; tests/checkoutguard.py).

Driven on a scratch git repository made here, never on the checkout itself: a file appearing where git ignores
things or tracks nothing, an ignored file rewritten, a tracked file edited or deleted, a symbolic link moved, an empty
folder made -- each is said, by path; what Python writes by importing (__pycache__) and nested worktrees are not.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import checkoutguard  # noqa: E402


def git(root, *args):
    subprocess.run(["git", "-C", str(root)] + list(args), check=True, capture_output=True,
                   env=dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                            GIT_COMMITTER_EMAIL="t@t"))


class Scratch(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="guard-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        git(self.root, "init", "-q")
        (self.root / ".gitignore").write_text("dict/*.db\nbooks/index.html\n", encoding="utf-8")
        (self.root / "lib").mkdir()
        (self.root / "lib" / "code.py").write_text("x = 1\n", encoding="utf-8")
        (self.root / "books").mkdir()
        (self.root / "books" / ".gitkeep").write_text("", encoding="utf-8")
        (self.root / "dict").mkdir()
        (self.root / "dict" / ".gitkeep").write_text("", encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "one")
        (self.root / "dict" / "fa.db").write_bytes(b"a dictionary")
        (self.root / "books" / "index.html").write_text("<p>shelf</p>", encoding="utf-8")
        self.before = checkoutguard.snapshot(self.root)

    def said(self):
        return checkoutguard.changes(self.before, checkoutguard.snapshot(self.root))


class WhatIsSaid(Scratch):
    def test_nothing_done_nothing_said(self):
        self.assertEqual(self.said(), [])

    def test_a_file_appearing_on_the_shelf(self):
        (self.root / "books" / "english").mkdir()
        (self.root / "books" / "english" / "book.json").write_text("{}", encoding="utf-8")
        said = self.said()
        self.assertIn("books/english/book.json: appeared", said)
        self.assertIn("books/english/: appeared", said)

    def test_an_ignored_file_rewritten_even_at_the_same_size(self):
        st = (self.root / "books" / "index.html").stat()
        (self.root / "books" / "index.html").write_text("<p>SHELF</p>", encoding="utf-8")
        os.utime(self.root / "books" / "index.html", ns=(st.st_atime_ns, st.st_mtime_ns))
        self.assertEqual(self.said(), ["books/index.html: changed"])

    def test_an_ignored_file_removed(self):
        (self.root / "dict" / "fa.db").unlink()
        self.assertEqual(self.said(), ["dict/fa.db: removed"])

    def test_a_tracked_file_edited_and_one_deleted(self):
        (self.root / "lib" / "code.py").write_text("x = 2\n", encoding="utf-8")
        (self.root / "books" / ".gitkeep").unlink()
        said = self.said()
        self.assertIn("lib/code.py: changed (tracked)", said)
        self.assertIn("books/.gitkeep: removed (tracked)", said)

    def test_a_tracked_file_already_edited_before_is_watched_by_its_bytes(self):
        (self.root / "lib" / "code.py").write_text("x = 2\n", encoding="utf-8")
        self.before = checkoutguard.snapshot(self.root)
        self.assertEqual(self.said(), [])
        (self.root / "lib" / "code.py").write_text("x = 3\n", encoding="utf-8")
        self.assertEqual(self.said(), ["lib/code.py: changed (tracked)"])

    def test_a_symbolic_link_by_its_target_never_followed(self):
        far = Path(tempfile.mkdtemp(prefix="guard-far-"))
        self.addCleanup(shutil.rmtree, far, True)
        (far / "big.db").write_bytes(b"x")
        os.symlink(far, self.root / "corpus")
        self.before = checkoutguard.snapshot(self.root)
        (far / "big.db").write_bytes(b"changed far away")
        self.assertEqual(self.said(), [], "what a link points at is not the checkout's")
        os.unlink(self.root / "corpus")
        os.symlink(self.root / "dict", self.root / "corpus")
        self.assertEqual(self.said(), ["corpus: changed (link)"])

    def test_what_importing_writes_and_nested_worktrees_are_left_out(self):
        (self.root / "lib" / "__pycache__").mkdir()
        (self.root / "lib" / "__pycache__" / "code.cpython-312.pyc").write_bytes(b"\0")
        (self.root / "lib" / "stray.pyc").write_bytes(b"\0")
        wt = self.root / ".claude" / "worktrees" / "other"
        wt.mkdir(parents=True)
        (wt / "anything").write_text("x", encoding="utf-8")
        nested = self.root / "vendor-repo"
        nested.mkdir()
        (nested / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
        (nested / "f").write_text("x", encoding="utf-8")
        self.assertEqual(self.said(), [".claude/: appeared"],
                         ".claude itself is the checkout's; only worktrees/ under it is left out")

    def test_git_s_own_folder_is_left_out(self):
        git(self.root, "tag", "t1")
        self.assertEqual(self.said(), [])


class CommandLine(Scratch):
    def run_guard(self, *args):
        return subprocess.run([sys.executable, str(HERE / "checkoutguard.py")] + list(args),
                              capture_output=True, text=True, timeout=120)

    def test_save_then_check_says_same_or_what_moved(self):
        mem = self.root.parent / (self.root.name + ".before.json")
        self.addCleanup(lambda: mem.unlink() if mem.exists() else None)
        r = self.run_guard("save", str(mem), "--root", str(self.root))
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_guard("check", str(mem), "--root", str(self.root))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        (self.root / "books" / "stray.txt").write_text("x", encoding="utf-8")
        r = self.run_guard("check", str(mem), "--root", str(self.root))
        self.assertEqual(r.returncode, 1)
        self.assertIn("books/stray.txt: appeared", r.stdout)
        r = self.run_guard("check", str(mem), "--root", str(self.root), "--json")
        self.assertEqual(r.returncode, 1)
        doc = json.loads(r.stdout)
        self.assertEqual(doc["changed"], ["books/stray.txt: appeared"])
        self.assertNotEqual(doc["before"], doc["after"])

    def test_a_digest_names_a_state(self):
        a = checkoutguard.digest(checkoutguard.snapshot(self.root))
        self.assertEqual(a, checkoutguard.digest(checkoutguard.snapshot(self.root)))
        (self.root / "dict" / "x.db").write_bytes(b"1")
        self.assertNotEqual(a, checkoutguard.digest(checkoutguard.snapshot(self.root)))


if __name__ == "__main__":
    unittest.main()
