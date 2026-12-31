# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A BUILD LEFT AMONG THE TESTS' OWN BOOKS (a0.8.9).  Internal: under tests/.

A test copies a book of tests/fixtures and says what is in the copy.  Somebody who built that book where it stands (./build.sh,
to look at it) leaves a reader and LaTeX's files beside it; git does not show them, and the tests then check this computer's
folder and not the repository's book (a red on 2026-12-31: a main.pdf of September).  So both runners take away, before
anything runs, what a build makes there and git ignores, and say it.  Nothing else is touched: no file git keeps, no file it
would show as new, nothing outside tests/fixtures/books."""
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOOKS = "tests/fixtures/books"
MADE = ("reader", "main.aux", "main.log", "main.pdf", "main.toc", "main.out")


def found(root=ROOT):
    """What a build made in the fixture books and git ignores, as paths; nothing where there is no git."""
    try:
        r = subprocess.run(["git", "ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--directory", "--", BOOKS],
                           cwd=root, capture_output=True, text=True, env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})
    except OSError:
        return []
    return [Path(root) / p for p in r.stdout.split("\0") if p and os.path.basename(p.rstrip("/")) in MADE]


def clear(root=ROOT):
    """They are taken away -> how many there were."""
    gone = found(root)
    for p in gone:
        if p.is_dir() and not p.is_symlink():
            shutil.rmtree(p)
        else:
            p.unlink(missing_ok=True)
    if gone:
        print("%d files and folders that a build had left in %s are taken away (git ignores them)" % (len(gone), BOOKS), flush=True)
    return len(gone)


if __name__ == "__main__":
    clear()
