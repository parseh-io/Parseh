# SPDX-License-Identifier: GPL-3.0-or-later
"""EVERY STORE A SERVED REQUEST CAN WRITE, POINTED AT A TEMPORARY TREE IN ONE CALL.

    import sys; sys.path.insert(0, ROOT + '/tests/lib'); import stores; stores.point(tmp)

For a program that starts serve.py itself (the Python a browser suite keeps in a
template literal), after its own `serve.ROOT = ...` and before the server
starts.  The list is stores_of()'s (found in lib/, so a store added to
Parseh is pointed the day it is added), and tests/test_harness_stores.py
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
import ast
import importlib
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in ("lib", "markdown/exlex", "markdown/app", "youtube/lib", "tests"):
    if str(ROOT / _p) not in sys.path:
        sys.path.append(str(ROOT / _p))


def _constants(tree):
    """The module-level `NAME = value` statements of a parsed module ->
    [(NAME, value node)]."""
    return [(node.targets[0].id, node.value) for node in tree.body
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)]


# STORES OUTSIDE config/ THAT A SERVED PAGE WRITES (a0.8.7): the glossing doors' counts and scores (lexicon/, the
# corpus databases of lib/glosscorpus.py) and the texts door's texts (texts/).  A LIST, unlike the stores above: a
# rule that finds "a data folder of the checkout" finds twenty more that a harness reads and never writes (the
# shelves, the dictionaries).  Each is asked of every harness like a store of config/, and the list is held to the
# product by TheStoresAreFound (a rename fails it).  Every other place of the checkout is the sandbox's: under the
# runner tests/sandbox.py points it, and test_sandbox's InAChild says which one a module left.
OUTSIDE_CONFIG = {("glosscorpus", "CORPUS_DIR"), ("glosscorpus", "LEXICON_DIR"), ("glosslexicon", "LEXICON_DIR"),
                  ("texts", "STORE"), ("glossreview", "STORE")}     # (the backup of everything reads and writes the reviews, a0.8.11)


def stores_of(lib=ROOT / "lib"):
    """Every file the product keeps in config/ whose path is a constant of its
    module -> {(module, NAME)}: what a harness can point elsewhere by assigning
    it; and OUTSIDE_CONFIG's, those of them this lib has."""
    trees = {}
    for path in sorted(Path(lib).glob("*.py")):
        try:
            trees[path.stem] = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, ValueError):
            pass
    found = {(m, n) for m, n in OUTSIDE_CONFIG if m in trees and n in dict(_constants(trees[m]))}
    for module, tree in trees.items():
        for name, value in _constants(tree):
            strings = [n.value for n in ast.walk(value) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
            if "config" in strings and any(s.endswith(".json") for s in strings):
                found.add((module, name))
            # a FOLDER of config/ kept by a module (a0.8.7: lib/tasks.py's config/tasks/, which unit runs wrote into
            # a checkout while nothing asked about it): a STORE constant joining "config" with a folder's name
            elif name.endswith("STORE") and "config" in strings and len(strings) >= 2:
                found.add((module, name))
    # A constant that is another module's store by another name (`PERSONAL =
    # languages.PERSONAL`, `from prefs import STORE`) is one more thing to
    # point: assigning the first leaves the copy where it was
    while True:
        more = set()
        for module, tree in trees.items():
            for name, value in _constants(tree):
                if (isinstance(value, ast.Attribute) and isinstance(value.value, ast.Name)
                        and (value.value.id, value.attr) in found):
                    more.add((module, name))
            for node in tree.body:
                if isinstance(node, ast.ImportFrom) and node.module:
                    for alias in node.names:
                        if (node.module, alias.name) in found:
                            more.add((module, alias.asname or alias.name))
        if more <= found:
            return found
        found |= more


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
    tmp = Path(tmp)
    (tmp / "config").mkdir(parents=True, exist_ok=True)
    done = {}
    for module, name in sorted(stores_of(Path(root) / "lib")):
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
