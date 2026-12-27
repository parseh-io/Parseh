# SPDX-License-Identifier: GPL-3.0-or-later
"""EVERY STORE A SERVED REQUEST CAN WRITE, POINTED AT A TEMPORARY TREE IN ONE CALL.

    import sys; sys.path.insert(0, ROOT + '/tests/lib'); import stores; stores.point(tmp)

For a program that starts serve.py itself (the Python a browser suite keeps in a
template literal), after its own `serve.ROOT = ...` and before the server
starts.  The list is tests/test_harness_stores.py's own (stores_of(): found in
lib/, so a store added to Parseh is pointed the day it is added), and that check
counts this call as pointing all of them.

Each store goes to the same place under the tree as it had under the checkout
(config/prefs.json -> <tmp>/config/prefs.json, lexicon/ -> <tmp>/lexicon).  A
store already pointed outside the checkout (by the program, or by a variable)
is left where it is.  EVERY module of the list is imported, not only those the
program has: serve.py imports some of them only when a request needs them
(lib/glossjob.py, whose config/glosspace.json leaked so in a0.8.7's release
run), and a module imported after this call would read the checkout's path.
PARSEH_LEXICON_DIR is set too, for a child process the server starts.

A unit module that serves in its own process (tests/test_settings_risk.py) calls put_back() when it is done, so the
modules it shares a process with in a plain run find the stores where they were.
"""
import importlib
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in ("lib", "markdown/exlex", "markdown/app", "youtube/lib", "tests"):
    if str(ROOT / _p) not in sys.path:
        sys.path.append(str(ROOT / _p))


def _under(value, root):
    """Where `value` stands to `root` -> a relative path ("..." when outside), or None.  The PATH is asked, not where
    a link in it leads: an installed folder of a laid copy (corpus/ -> the kept copy) is the checkout's store all the
    same, and a page writing it would write the install.  The root is taken as written and resolved, so a checkout
    reached through a link of its own is found either way."""
    v = os.path.abspath(str(value))
    best = None
    for r in {os.path.abspath(str(root)), os.path.realpath(str(root))}:
        try:
            rel = os.path.relpath(v, r)
        except ValueError:
            continue
        if not (rel == ".." or rel.startswith(".." + os.sep)):
            return rel
        best = rel
    return best


_BEFORE = []                            # (module, NAME, the value before point()), in the order they were set


def put_back():
    """Every store point() moved, where it was before; PARSEH_LEXICON_DIR as it was."""
    while _BEFORE:
        mod, name, old = _BEFORE.pop()
        if mod is os.environ:
            if old is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = old
        else:
            setattr(mod, name, old)


def point(tmp, root=ROOT):
    """Point every store at `tmp` -> {"module.NAME": new path}; a module this checkout cannot import is left out."""
    import test_harness_stores
    tmp = Path(tmp)
    (tmp / "config").mkdir(parents=True, exist_ok=True)
    done = {}
    for module, name in sorted(test_harness_stores.stores_of(Path(root) / "lib")):
        try:
            mod = importlib.import_module(module)
        except Exception:               # noqa: BLE001 -- not importable here (a missing optional part): nothing to point
            continue
        old = getattr(mod, name, None)
        if old is None:
            continue
        here = _under(old, tmp)
        if here is not None and not (here == ".." or here.startswith(".." + os.sep)):
            done["%s.%s" % (module, name)] = str(old)     # already in the tree (a copy of a store pointed above)
            continue
        rel = _under(old, root)
        if rel is None or rel == ".." or rel.startswith(".." + os.sep):
            continue                    # already outside the checkout
        new = tmp / rel
        _BEFORE.append((mod, name, old))
        setattr(mod, name, new if isinstance(old, Path) else str(new))
        done["%s.%s" % (module, name)] = str(new)
    lexicon = done.get("glosslexicon.LEXICON_DIR") or os.environ.get("PARSEH_LEXICON_DIR") or str(tmp / "lexicon")
    _BEFORE.append((os.environ, "PARSEH_LEXICON_DIR", os.environ.get("PARSEH_LEXICON_DIR")))
    os.environ["PARSEH_LEXICON_DIR"] = lexicon
    return done
