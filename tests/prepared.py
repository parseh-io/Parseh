# SPDX-License-Identifier: GPL-3.0-or-later
"""THE PREPARED TREE (a0.8.7, the tests reworked, P5): the fixture editions with their readers built, never in the
checkout.

    fixture_books() -> Path      a copy of tests/fixtures/books in which every edition's reader is built

Where:  PARSEH_TEST_PREPARED, the folder the runner gives every module of a run (its own run folder): built there once,
under a lock, and found ready by every module after the first.  Without it (a plain run), a temporary folder of this
process's own, removed when it ends.  The build is lib/bookbuild.py's own (html_only, no shelf page), in a second
Python carrying this process's environment -- under the runner, its sandbox.

Before this, a test that wanted built readers (test_mobile_pages, test_author) found them only where a person or
tests/smoke.py had built them into tests/fixtures/ -- a write into the checkout.
"""
import atexit
import fcntl
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCE = HERE / "fixtures" / "books"
READY = ".prepared"
SKIP = shutil.ignore_patterns("reader", "*.pdf", "*.aux", "*.log", "*.toc", "*.out", ".build-key", ".reader-key")

BUILD = """
import sys
sys.path[:0] = [%r, %r]
import bookbuild
said = []
for d in sys.argv[1:]:
    if not bookbuild.build(d, html_only=True, say=said.append, index=False):
        sys.stderr.write("\\n".join(said) + "\\nthe build of %%s failed\\n" %% d)
        sys.exit(1)
""" % (str(ROOT / "lib"), str(ROOT))

_own = {}


def _editions(books):
    return sorted(p.parent for p in books.glob("*/*/book.json"))


def _build(where):
    books = where / "books"
    if books.exists():
        shutil.rmtree(books)
    shutil.copytree(SOURCE, books, ignore=SKIP)
    r = subprocess.run([sys.executable, "-c", BUILD] + [str(d) for d in _editions(books)], cwd=str(ROOT),
                       capture_output=True, text=True, timeout=1800)
    if r.returncode != 0:
        raise RuntimeError("the fixture readers could not be built:\n" + r.stdout[-3000:] + r.stderr[-3000:])
    (where / READY).write_text("\n".join(str(d.relative_to(books)) for d in _editions(books)) + "\n",
                               encoding="utf-8")
    return books


def fixture_books():
    """tests/fixtures/books with every reader built, in the run's prepared folder or this process's own -> Path."""
    given = os.environ.get("PARSEH_TEST_PREPARED")
    if given:
        where = Path(given)
    else:
        if "dir" not in _own:
            _own["dir"] = Path(tempfile.mkdtemp(prefix="parseh-prepared-", dir=os.environ.get("TMPDIR")))
            atexit.register(shutil.rmtree, str(_own["dir"]), True)
        where = _own["dir"]
    where.mkdir(parents=True, exist_ok=True)
    with open(where / ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)            # copies of a module at once: one builds, the others wait
        try:
            if not (where / READY).is_file():
                _build(where)
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
    return where / "books"
