# SPDX-License-Identifier: GPL-3.0-or-later
"""THE INSTALLED TIER'S PARTS (a0.8.7, the tests reworked, P4).

A test of the installed tier runs against REAL parts: a dictionary, an analyzer, a corpus, a translator, a model.
They are copies kept for the tests in one folder, named by PARSEH_TEST_PARTS, laid out as a Parseh tree's own data
folders (dict/fa.db, analysis/models/..., analysis/runtime/...), with a manifest, parts.json, that says where each
came from, when, and the size and time of every file -- so a copy a test changed is said.

    parts.need("dict:fa", "analysis:fa")   in a test: the copies shown in the sandbox at the product's own places,
                                            or unittest.SkipTest naming what is missing and the step that fills it
    python3 tests/parts.py fill dict:fa analysis:fa --from <a Parseh tree>      copy them in (never Parseh-mine)
    python3 tests/parts.py status                                               what is here, and what changed

A part is `kind:what`.  Each kind names its units in a tree: `dict:fa` is dict/fa.db and dict/fa.*; `analysis:fa` is
the pinned UDPipe model of Persian, its licence file and the analyzer's runtime; the other kinds are <kind>/<what>
and <kind>/<what>.*.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCHEMA = "parseh-test-parts/1"
MANIFEST = "parts.json"
KINDS = ("dict", "analysis", "corpus", "mt", "sentmodel", "stt", "glossmodel", "arasaac", "words")
_WHAT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


def parse(name):
    kind, sep, what = name.partition(":")
    if not sep or kind not in KINDS or not what or not _WHAT.match(what) or ".." in what:
        raise ValueError("%r is not a part: kind:what, the kind one of %s" % (name, ", ".join(KINDS)))
    return kind, what


def _analysis_model(code):
    sys.path.insert(0, str(ROOT / "lib"))
    try:
        import analysispins
    finally:
        sys.path.remove(str(ROOT / "lib"))
    pin = analysispins.UDPIPE_MODELS.get(code)
    if not pin:
        raise ValueError("analysis:%s: no pinned model for %r" % (code, code))
    return pin["file"]


def files_of(part, tree):
    """The units (files, or a folder kept whole) of `part` in `tree`, relative and sorted; [] when it has none."""
    kind, what = parse(part)
    tree = Path(tree)
    if kind == "analysis":
        want = ["analysis/models/" + _analysis_model(what), "analysis/models/LICENSE-MODELS.txt", "analysis/runtime"]
        have = [w for w in want if (tree / w).exists()]
        return have if (tree / want[0]).is_file() and (tree / want[2]).is_dir() else []
    d = tree / kind
    if not d.is_dir():
        return []
    return sorted("%s/%s" % (kind, e) for e in os.listdir(d) if e == what or e.startswith(what + "."))


def _stamp(path):
    """A file's [size, mtime_ns]; a folder's [total size, newest mtime_ns, number of files]."""
    p = Path(path)
    if p.is_file() and not p.is_symlink():
        st = p.stat()
        return [st.st_size, st.st_mtime_ns]
    size = newest = count = 0
    for d, dirs, files in os.walk(p):
        dirs.sort()
        for f in files:
            try:
                st = os.lstat(os.path.join(d, f))
            except OSError:
                continue
            size, newest, count = size + st.st_size, max(newest, st.st_mtime_ns), count + 1
    return [size, newest, count]


def _refuse_mine(tree):
    for p in (Path(tree), Path(os.path.realpath(tree))):
        if any(c.startswith("Parseh-mine") for c in p.parts):
            raise ValueError("%s: the owner's own Parseh is never a source of the tests' copies" % tree)


def folder_of(folder=None):
    f = folder or os.environ.get("PARSEH_TEST_PARTS")
    return Path(f) if f else None


def manifest(folder):
    p = Path(folder) / MANIFEST
    if not p.is_file():
        return {"schema": SCHEMA, "parts": {}}
    return json.loads(p.read_text(encoding="utf-8"))


def fill(names, tree, folder=None):
    """Copy `names` from the Parseh tree `tree` into the parts folder.  All or nothing: a part the tree lacks
    fills none of them."""
    _refuse_mine(tree)
    folder = folder_of(folder)
    if folder is None:
        raise ValueError("PARSEH_TEST_PARTS is not set: name the parts folder")
    tree = Path(tree)
    units = {n: files_of(n, tree) for n in names}
    missing = [n for n, u in units.items() if not u]
    if missing:
        raise ValueError("%s: not in %s" % (", ".join(missing), tree))
    folder.mkdir(parents=True, exist_ok=True)
    doc = manifest(folder)
    for n, us in units.items():
        files = {}
        for rel in us:
            src, dst = tree / rel, folder / rel
            if dst.is_dir() and not dst.is_symlink():
                shutil.rmtree(dst)
            elif dst.exists() or dst.is_symlink():
                dst.unlink()
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.is_dir():
                shutil.copytree(src, dst, symlinks=True)
            else:
                shutil.copy2(src, dst)
            files[rel] = _stamp(dst)
        doc["parts"][n] = {"from": str(tree), "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                           "files": files}
    tmp = folder / (MANIFEST + ".tmp")
    tmp.write_text(json.dumps(doc, indent=1, sort_keys=True), encoding="utf-8")
    os.replace(tmp, folder / MANIFEST)
    return doc


def verify(folder=None):
    """What changed in the copies since they were filled: one line each, [] when nothing."""
    folder = folder_of(folder)
    out = []
    for n, p in sorted(manifest(folder)["parts"].items()):
        for rel, was in sorted(p["files"].items()):
            if not (folder / rel).exists():
                out.append("%s: %s removed since it was filled" % (n, rel))
            elif _stamp(folder / rel) != was:
                out.append("%s: %s changed since it was filled" % (n, rel))
    return out


def _how(names):
    return ("fill it: python3 tests/parts.py fill %s --from <a Parseh tree that has them, never Parseh-mine>"
            % " ".join(names))


def need(*names):
    """In a test: {part: [absolute paths of its units]}, each shown in the sandbox at its own place; or SkipTest
    that names what is missing and how to fill it."""
    for n in names:
        parse(n)
    folder = folder_of()
    if folder is None:
        raise unittest.SkipTest("needs the installed parts %s; PARSEH_TEST_PARTS is not set (%s)"
                                % (", ".join(names), _how(names)))
    have = manifest(folder)["parts"]
    missing = [n for n in names if n not in have or not all((folder / r).exists() for r in have[n]["files"])]
    if missing:
        raise unittest.SkipTest("needs the installed parts %s; not filled in %s (%s)"
                                % (", ".join(missing), folder, _how(missing)))
    sb = os.environ.get("PARSEH_SANDBOX")
    if not sb:
        if str(HERE) not in sys.path:
            sys.path.insert(0, str(HERE))
        import sandbox
        sb = str(sandbox.ensure().root)
    out = {}
    for n in names:
        rels = sorted(have[n]["files"])
        for rel in rels:
            at = Path(sb) / rel
            at.parent.mkdir(parents=True, exist_ok=True)
            if at.is_symlink() or at.is_file():
                at.unlink()
            elif at.is_dir():
                shutil.rmtree(at)
            at.symlink_to(folder / rel, target_is_directory=(folder / rel).is_dir())
        out[n] = [str(folder / r) for r in rels]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="tests/parts.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fill", help="copy parts from a Parseh tree")
    f.add_argument("parts", nargs="+")
    f.add_argument("--from", dest="tree", required=True)
    sub.add_parser("status", help="what is here, and what changed")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "fill":
            doc = fill(a.parts, a.tree)
            for n in a.parts:
                print("%s\t%d units\tfrom %s" % (n, len(doc["parts"][n]["files"]), a.tree))
            return 0
        folder = folder_of()
        if folder is None:
            print("PARSEH_TEST_PARTS is not set")
            return 1
        for n, p in sorted(manifest(folder)["parts"].items()):
            print("%s\tfrom %s\tat %s" % (n, p["from"], p["at"]))
        bad = verify(folder)
        for line in bad:
            print("CHANGED\t" + line)
        return 1 if bad else 0
    except ValueError as e:
        print("parts: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
