# SPDX-License-Identifier: GPL-3.0-or-later
"""THE INSTALLED TIER'S PARTS (a0.8.7, the tests reworked, P4).

A test of the installed tier runs against REAL parts: a dictionary, an analyzer, a corpus, a translator, a model.
They are copies kept for the tests in one folder, named by PARSEH_TEST_PARTS, laid out as a Parseh tree's own data
folders (dict/fa.db, analysis/models/..., analysis/runtime/...), with a manifest, parts.json, that says where each
came from, when, and the size and time of every file -- so a copy a test changed is said -- and beside it, for each
part, manifests/<kind>-<what>.json with its source, date and the sha256 of each unit and of the whole, which the
runner's record names (about()).

    parts.need("dict:fa", "analysis:fa")   in a test: the copies shown in the sandbox at the product's own places (or
                                            the set-up's own installs, where the run's set-up has them: a0.8.8), or
                                            unittest.SkipTest naming what is missing and the step that fills it
    python3 tests/parts.py fill dict:fa analysis:fa --from <a Parseh tree>      copy them in (never Parseh-mine)
    python3 tests/parts.py status                                               what is here, and what changed

A part is `kind:what`.  Each kind names its units in a tree: `dict:fa` is dict/fa.db and dict/fa.*; `analysis:fa` is
the pinned UDPipe model of Persian, its licence file and the analyzer's runtime; the other kinds are <kind>/<what>
and <kind>/<what>.*.
"""
import argparse
import datetime
import hashlib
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


def of_a_shelf(path):
    """Whether this pack of words was built with, or beside, somebody's own books or videos, as its own record says: any of its
    entries shelf, shelf_off, shelf_read, shelf_kept HOLDS something (the builder always writes them, {} where there is no
    book), or it has no record that can be read.  Such a pack is in no set-up of any test, by no road: parts.py copies none,
    laysetup.py links none, setups.py refuses a copy that has one (the owner, 2026-12-30: nothing of his books, ever)."""
    if not str(path).endswith(".words.db"):
        return False
    import sqlite3
    from contextlib import closing
    try:
        with closing(sqlite3.connect("file:%s?mode=ro&immutable=1" % os.path.realpath(path), uri=True)) as c:
            return any(json.loads(v or "{}") for k, v in c.execute("SELECT key, value FROM meta") if k.startswith("shelf"))
    except (sqlite3.Error, ValueError):
        return True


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
    return sorted("%s/%s" % (kind, e) for e in os.listdir(d) if (e == what or e.startswith(what + ".")) and not of_a_shelf(d / e))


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


def _sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _hash(path):
    """A unit's {"sha256", "bytes"} (and "files" for a folder, hashed whole: every relative name, link target and
    file's own hash, in order)."""
    p = Path(path)
    if p.is_file() and not p.is_symlink():
        return {"sha256": _sha_file(p), "bytes": p.stat().st_size}
    h, size, count = hashlib.sha256(), 0, 0
    for d, dirs, files in os.walk(p):
        dirs.sort()
        for f in sorted(files):
            full = os.path.join(d, f)
            rel = os.path.relpath(full, p)
            if os.path.islink(full):
                h.update(("L %s %s\n" % (rel, os.readlink(full))).encode("utf-8", "surrogateescape"))
                continue
            size, count = size + os.path.getsize(full), count + 1
            h.update(("F %s %s\n" % (rel, _sha_file(full))).encode("utf-8", "surrogateescape"))
    return {"sha256": h.hexdigest(), "bytes": size, "files": count}


def manifest_path(folder, name):
    kind, what = parse(name)
    return Path(folder) / "manifests" / ("%s-%s.json" % (kind, what))


def about(names, folder=None):
    """{part: {"from", "at", "sha256"}} of the parts filled, for the record: what a test ran on."""
    folder = folder_of(folder)
    have = manifest(folder)["parts"] if folder else {}
    return {n: {k: have[n].get(k) for k in ("from", "at", "sha256")} for n in names if n in have}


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
        units = {rel: _hash(folder / rel) for rel in us}
        whole = hashlib.sha256("".join("%s %s\n" % (r, u["sha256"]) for r, u in sorted(units.items()))
                               .encode("utf-8")).hexdigest()
        at = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        doc["parts"][n] = {"from": str(tree), "at": at, "sha256": whole, "files": files}
        mp = manifest_path(folder, n)
        mp.parent.mkdir(parents=True, exist_ok=True)
        mp.write_text(json.dumps({"schema": SCHEMA, "part": n, "from": str(tree), "at": at, "sha256": whole,
                                  "units": units}, indent=1, sort_keys=True), encoding="utf-8")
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
    if folder is None and os.environ.get("PARSEH_SANDBOX"):         # a set-up's own (tests/setups.py), shown there already
        sb = Path(os.environ["PARSEH_SANDBOX"])
        here = {n: files_of(n, sb) for n in names}
        if all(here.values()):
            return {n: [os.path.realpath(sb / r) for r in rels] for n, rels in here.items()}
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
