# SPDX-License-Identifier: GPL-3.0-or-later
"""The library of books on a computer whose TeX lacks something (page/studio-build-endings.mjs).  build.sh is not run: what it says at
a terminal is read out of its own text, and said to the job a line at a time."""
import re
import time
from functools import partial

from fn import ROOT
from scene import scene

VALUES = {"$log": "/books/german/tale/main.log", "$bab": "ngerman", "$slug": "tale", "$built": "1", "$skipped": "0", "${ovf:-0}": "0", "${pages:-?}": "12"}


def spoken():
    """Every line build.sh can print, as a terminal shows it."""
    out = []
    for said in re.findall(r'^\s*echo "((?:[^"\\]|\\.)*)"', (ROOT / "build.sh").read_text(encoding="utf-8"), re.M):
        for k, v in VALUES.items():
            said = said.replace(k, v)
        out.append(said.replace('\\"', '"'))
    return out


def lines(*starts):
    """The lines of it that begin so, each with those of the same sentence after it."""
    said, out = spoken(), []
    for start, more in starts:
        at = [i for i, l in enumerate(said) if l.strip() == start] or [i for i, l in enumerate(said) if l.strip().startswith(start)]
        if len(at) != 1:
            raise AssertionError("build.sh says %r %d times" % (start, len(at)))
        out += said[at[0]:at[0] + 1 + more]
    return out


def ends(name, code, *starts):
    @scene("studio/build endings: " + name, shelf="device")
    def at(s):
        import bookbuild
        s.door()
        said = lines(*starts)

        def runner(_cmd, say):
            for line in said:
                say(line)
                time.sleep(2)
            return code
        bookbuild.start = partial(bookbuild.start, runner=runner)
        s.note("spoken", said)
        s.opens("/books/")


ends("no LaTeX", 1, ("== tale", 0), ("NO LOG at", 0), ("the PDF did not build", 0), ("1 book(s) built", 1), ("at least one PDF did not build", 0))
ends("no hyphenation patterns", 0, ("== tale", 0), ("pdf: 0 overfull", 0), ("NO HYPHENATION PATTERNS", 2), ("1 book(s) built", 1))
