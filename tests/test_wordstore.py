# SPDX-License-Identifier: GPL-3.0-or-later
"""What the modules about the Words door's store take from here: a pair of its own for every test (Base) and a day (T0).

The store itself (lib/wordstore.py) is tested by tests/smart/fn/words-store.py.  Every test runs in its own Parseh root (wordpack.CORPUS_DIR and
wordstore.WORDS_DIR point into a temp folder) with a pack made by hand, and
passes `now` everywhere: the clock is replaced by one that fails, so a read of
the real time inside the logic is a failure."""
import json
import os
import shutil
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

import words_fixture as F                                      # noqa: E402
import wordpack                                                # noqa: E402
import wordstore                                               # noqa: E402

TZ = timezone(timedelta(hours=1))
T0 = datetime(2026, 12, 3, 10, 0, tzinfo=TZ)


def no_clock():
    raise AssertionError("the store read the clock")


class Base(unittest.TestCase):
    pair = ("it", "en")
    builder = staticmethod(F.italian)

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="wordstore-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for mod, name, value in ((wordpack, "CORPUS_DIR", os.path.join(self.tmp, "corpus")),
                                 (wordstore, "WORDS_DIR", os.path.join(self.tmp, "words")),
                                 (wordstore, "_wall", no_clock)):
            old = getattr(mod, name)
            setattr(mod, name, value)
            self.addCleanup(setattr, mod, name, old)
        wordstore._SCHED.clear()
        wordstore._PACKS.clear()
        if self.builder:
            self.builder(wordpack.path_for(*self.pair)).close()

    def rebuild(self, edit):
        """Change the pack as a rebuild would (a new file: new mtime and size)."""
        path = wordpack.path_for(*self.pair)
        c = sqlite3.connect(path)
        edit(c)
        c.commit()
        c.close()
        st = os.stat(path)
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 10 ** 9))

    def sdir(self):
        return os.path.join(wordstore.pair_dir(*self.pair), "schedule")

    def files(self):
        try:
            return sorted(os.listdir(self.sdir()))
        except OSError:
            return []

    def sched(self, key):
        with open(os.path.join(self.sdir(), wordstore.file_of(key)), encoding="utf-8") as fh:
            return json.load(fh)

    def study(self, now, result="right", n=1, flt=None, **extra):
        out = []
        for _ in range(n):
            r = wordstore.next(*self.pair, flt or {}, now)
            if r["state"] != "ok":
                break
            outcome = {"form": r["post"]["form"], "result": result, "ref": r["post"]["ref"],
                       "trans": r["post"]["trans"], **extra}
            a = wordstore.answer(*self.pair, r["unit"], outcome, now, reps=r["post"]["reps"])
            out.append((r, a))
            now += timedelta(seconds=5)
        return out
