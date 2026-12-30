# SPDX-License-Identifier: GPL-3.0-or-later
"""A book's reader as an earlier Parseh built it: that version's own tex2html, from its tag, so that a test can hold a
book already on a shelf to what this Parseh adds when it is read (tests/smart/scenes/dictionary-both.py)."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def build(book, tag, work):
    """`book`'s reader/, by the tex2html of `tag`, unpacked in the empty folder `work` and taken away after."""
    old = Path(work)
    old.mkdir()
    tar = subprocess.run(["git", "archive", tag, "lib", "markdown"], cwd=str(REPO), capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(old)], input=tar, check=True)
    subprocess.run([sys.executable, "lib/tex2html.py", "--book", str(book)], cwd=str(old), capture_output=True, check=True)
    climb = os.path.relpath(str(old), str(Path(book) / "reader")).replace(os.sep, "/") + "/"
    for page in (Path(book) / "reader").glob("*.html"):
        page.write_text(page.read_text(encoding="utf-8").replace(climb, "/"), encoding="utf-8")
    shutil.rmtree(str(old))
