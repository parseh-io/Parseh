# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT THE WORDS DOOR DRAWS, DRAWN AS ON ONE DAY, for every server a test starts (a0.8.8).

The door seeds what it draws by the calendar: the next word (wordstore.draw_seed: the day, the answers given) and the
word's exercise (wordstore._exercise_of -> wordgen.make: the word, the day, its answers).  So the same suite would
meet a match one day and a sentence the next, and be red by the date it runs on.  Only the day in those two seeds is
fixed; every clock stays real, and so does all that is counted by the day (what is due, the new words of today).

install() is called by tests/lib/bindfree.py, through which every server of a suite starts, and by
tests/words_harness.py for one started by hand; the two modules are wrapped as they are imported, which may be late.
A unit test that calls wordstore itself gives it a `now` of its own.  Whether it holds is tried with
tests/onday.py <day> <suite>.
"""
import datetime
import importlib.util
import re
import sys

DAY = "2026-12-05"
MARK = "_drawn_as_on"


def _wordgen(m):
    real = m.make

    def make(*a, **k):
        if isinstance(k.get("seed"), str):
            k["seed"] = re.sub(r"\|\d{4}-\d{2}-\d{2}\|", "|" + DAY + "|", k["seed"])
        return real(*a, **k)
    m.make = make


def _wordstore(m):
    real = m.draw_seed

    def draw_seed(*a, **k):
        return re.sub(r"^\d+\|", "%d|" % datetime.date.fromisoformat(DAY).toordinal(), real(*a, **k))
    m.draw_seed = draw_seed


WRAP = {"wordgen": _wordgen, "wordstore": _wordstore}


def _wrap(m):
    if getattr(m, MARK, None) is None:
        setattr(m, MARK, DAY)
        WRAP[m.__name__](m)


class _Late:
    """The import of the two, let go on as it would, and each wrapped once it has run."""
    asking = False

    def find_spec(self, name, path=None, target=None):
        if name not in WRAP or self.asking:
            return None
        self.asking = True
        try:
            spec = importlib.util.find_spec(name)
        finally:
            self.asking = False
        if spec is None or spec.loader is None:
            return spec
        run = spec.loader.exec_module

        def exec_module(m):
            run(m)
            _wrap(m)
        spec.loader.exec_module = exec_module
        return spec


def install():
    if not any(isinstance(f, _Late) for f in sys.meta_path):
        sys.meta_path.insert(0, _Late())
    for name in WRAP:
        if name in sys.modules:
            _wrap(sys.modules[name])
