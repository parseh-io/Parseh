# SPDX-License-Identifier: GPL-3.0-or-later
"""The runners take away what a build left in the tests' books, and nothing else (tests/leftovers.py)."""
import subprocess
import tempfile
import unittest
from pathlib import Path

import leftovers


class TheBooksAsTheRepositoryHasThem(unittest.TestCase):
    def test_only_what_a_build_makes_and_git_ignores_goes(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / leftovers.BOOKS / "english/one"
            kept = Path(tmp) / leftovers.BOOKS / "english/two"
            for p in (book / "reader/index.html", book / "main.pdf", book / "main.tex", book / "mine.log", book / "new.txt",
                      kept / "reader/index.html", Path(tmp) / "books/main.pdf"):
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("x", encoding="utf-8")
            (Path(tmp) / ".gitignore").write_text("reader/\n*.pdf\n*.log\n", encoding="utf-8")
            git = lambda *a: subprocess.run(["git", *a], cwd=tmp, check=True, capture_output=True)      # noqa: E731
            git("init", "-q")
            git("add", "-f", str(kept / "reader/index.html"), str(book / "main.tex"))
            self.assertEqual(leftovers.clear(tmp), 2)
            left = sorted(p.relative_to(tmp).as_posix() for p in Path(tmp).rglob("*") if p.is_file() and ".git/" not in p.as_posix())
            b = leftovers.BOOKS + "/english/"
            self.assertEqual(left, sorted([".gitignore", "books/main.pdf", b + "one/main.tex", b + "one/mine.log", b + "one/new.txt", b + "two/reader/index.html"]))
            self.assertEqual(leftovers.clear(tmp), 0)


if __name__ == "__main__":
    unittest.main()
