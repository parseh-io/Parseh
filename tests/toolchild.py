#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""ONE OF PARSEH'S TOOLS IN A SECOND PROCESS, INSIDE A TEST'S TREE (a0.7.5 P2).  Internal: under tests/.

    python3 tests/toolchild.py <script> [args...]

lib/inproc.py runs a tool (lib/tex2html.py, lib/make_index.py ...) in a process of its own where it can: the
Android shell's :build process, or a second Python on a computer.  A harness's server has pointed books/,
the library page and this machine's languages into its temporary tree by setting module names in ITS process
(tests/mobile_harness.py, tests/cardkit_harness.py); a second process would not see that, and would build into
the checkout.  This runner puts the same names into the tree first -- APPDEV_TOOL_TREE names it (the folder that
holds root/ and config/) -- and then runs the script exactly as `python script args` would.  The harnesses make it
the second process's program (inproc.CHILD, tests/fake_buildprocess.py).
"""
import os
import runpy
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def into_tree(tree):
    tree = Path(tree)
    for folder in ("markdown/exlex", "markdown/app", "youtube/lib", "lib"):
        if str(REPO / folder) not in sys.path:
            sys.path.append(str(REPO / folder))
    import books
    shelf = str(tree / "root" / "books")
    whole = books.all_books
    books.all_books = lambda root=None, language=None: whole(root or shelf, language)
    books.BOOKS_DIR = shelf
    import languages
    personal = tree / "config" / "languages.json"
    languages.PERSONAL = str(personal)
    languages.reload()
    languages.write_css = lambda *a, **k: None
    import scratch
    scratch.ROOT = str(tree / "root")


def second_python(tree):
    """THE SAME FOR A SERVER OUTSIDE THE APP MODE (a0.8.7 tests rework).  There lib/inproc.py run_python starts
    `[sys.executable, script, ...]` and leaves inproc.CHILD alone, so every tool a door runs -- lib/make_index.py
    above all, which when run as a tool sets scratch.ROOT to the checkout it lives in (make_index.py, __main__) and
    so keeps its readers' counts in the checkout's .cache/reader-meta/ -- would write the checkout.  In the harness's
    server process: each such run goes through this runner instead, into `tree` (the folder that holds root/ and
    config/), with the same arguments, folder, time limit and environment.  The app mode is left as it is (its own
    CHILD, or the shell's :build process)."""
    import subprocess
    import appmode
    import inproc
    real = inproc.run_python

    def run_python(script, args=(), cwd=None, timeout=None, **kw):
        if appmode.on():
            return real(script, args, cwd=cwd, timeout=timeout, **kw)
        kw["env"] = dict(kw.get("env") or os.environ, APPDEV_TOOL_TREE=str(tree))
        return subprocess.run([sys.executable, str(REPO / "tests" / "toolchild.py"), script] + [str(a) for a in args],
                              cwd=cwd, capture_output=True, timeout=timeout, **kw)
    inproc.run_python = run_python


def main(argv):
    if not argv:
        sys.exit(__doc__)
    tree = os.environ.get("APPDEV_TOOL_TREE")
    if tree:
        into_tree(tree)
    script = os.path.abspath(argv[0])
    sys.argv = [script] + argv[1:]
    sys.path.insert(0, os.path.dirname(script))
    runpy.run_path(script, run_name="__main__")


if __name__ == "__main__":
    main(sys.argv[1:])
