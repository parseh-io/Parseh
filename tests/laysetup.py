# SPDX-License-Identifier: GPL-3.0-or-later
"""A SET-UP LAID BY ONE COMMAND, AND WHAT IT LACKS SAID BEFORE ANY TEST RUNS (a0.8.8).

    python3 tests/laysetup.py bare|full FOLDER [--from STORE]... [--commit HEAD]      lay a new copy
    python3 tests/laysetup.py check FOLDER [--setup bare|full]                        what a copy lacks (exit 2)
    python3 tests/laysetup.py ignored [FOLDER]                                        only the git-ignored files
    python3 tests/laysetup.py remove FOLDER                                           a copy this command laid

A set-up (tests/setups.py) is a throwaway copy of one commit that holds what Parseh can install.  Laid by hand it was
once laid without lib/langs.css, and an hour and a half of browser suites was void (2026-12-28).  This lays all of it:

  * the copy: `git worktree add --detach` of the commit;
  * THE INSTALLS, each a LINK to the kept one, never a copy (they are gigabytes): in `bare` the twenty dictionaries of
    setups.BARE_DICTIONARIES; in `full` every dictionary Parseh can install, analysis/, stt/, sentmodel/,
    glossmodel/, corpus/ (a folder of links, with no pack of words: a test asks for one by its name, tests/installed.py needs_pack), mt/ and llm-scoring/runtime;
  * THE FILES GIT IGNORES that tests need (tests/lib/copy-ignored.txt: two folders of fonts and lib/langs.css), made in
    the copy by the copy's own code, as Parseh's first start makes them.

A STORE is a folder laid out as a Parseh tree (dict/fa.db, analysis/, ...): the kept installs, or another laid copy.
--from may be given again; the first that has a part gives it; without it, PARSEH_TEST_STORE names them (separated as
PATH is).  A store is only read.  Everything asked is looked for BEFORE the copy is made, and what no store has is said
all at once, with nothing made (exit 2).  Parseh-mine, the owner's own, is refused.

`remove` takes only what this command laid (it leaves its name in the copy's own git folder), and unlinks the links:
what they lead to is not touched.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.append(str(HERE / "lib"))
import setups  # noqa: E402
from firststart import IGNORED_CODE  # noqa: E402

MARK = "parseh-setup.json"
RUNTIME = "llm-scoring/runtime"


class Lacks(Exception):
    """What is asked cannot be laid: one line for each thing missing."""


def git(root, *args):
    r = subprocess.run(["git", "-C", str(root)] + [str(a) for a in args], capture_output=True, text=True)
    if r.returncode:
        raise Lacks("git %s: %s" % (" ".join(str(a) for a in args), r.stderr.strip()))
    return r.stdout.strip()


def ignored(root):
    """The lines of the copy's tests/lib/copy-ignored.txt: files, and folders ("x/")."""
    try:
        text = (Path(root) / "tests" / "lib" / "copy-ignored.txt").read_text(encoding="utf-8")
    except OSError:
        return []
    return [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]


def ignored_missing(root):
    """What of it the copy does not have -> [line]: a file that is not there or is empty, a folder with no file."""
    out = []
    for rel in ignored(root):
        p = Path(root) / rel
        ok = any(x.is_file() and x.name != ".gitkeep" for x in p.iterdir()) if p.is_dir() else (
            p.is_file() and p.stat().st_size > 0 and not rel.endswith("/"))
        if not ok:
            out.append(rel)
    return out


def refusal(root, missing):
    """The lines a runner says when it will not start in `root`."""
    return (["NOT LAID: %s is not here (tests/lib/copy-ignored.txt: git ignores it, the suites need it)" % m
             for m in missing] + ["lay it: python3 tests/laysetup.py ignored %s" % root])


def lay_ignored(root, python=sys.executable):
    """The git-ignored files made in `root` by its own code -> how many files that added; RuntimeError says why not."""
    root = Path(root)
    if not (root / "markdown" / "app" / "server.py").is_file():
        return 0

    def count():
        n = 0
        for rel in ignored(root):
            p = root / rel
            n += sum(len(f) for _, _, f in os.walk(p)) if p.is_dir() else int(p.is_file())
        return n
    was = count()
    env = {k: v for k, v in os.environ.items() if k not in ("PARSEH_SANDBOX", "PARSEH_SANDBOX_TRACKED")}
    env.update(PYTHONPATH="", PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([python, "-c", IGNORED_CODE], cwd=str(root), env=env, capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise RuntimeError((r.stderr.strip().splitlines() or ["no output"])[-1])
    return count() - was


def _units(setup):
    """The parts a set-up is laid with, relative to a store."""
    if setup == "bare":
        return ["dict/%s.db" % d for d in setups.BARE_DICTIONARIES]
    names = sorted(set(setups.BARE_DICTIONARIES) | set(setups.full_dictionaries()))
    return ["dict/%s.db" % d for d in names] + list(setups.FULL_FOLDERS) + [RUNTIME]


def _find(rel, stores):
    for s in stores:
        p = Path(s) / rel
        if p.is_file() or setups._full(str(p)):
            return p
    return None


def _put(src, at):
    """`src` shown at `at`: a link to where it really is.  A folder of a laid copy that is not a link itself (one that
    holds its own small files beside links: glossmodel/) is copied, its links kept links, since that copy goes away.
    -> the names of what was left out (every pack of words, not opened: a test asks for one by its name)."""
    at.parent.mkdir(parents=True, exist_ok=True)
    if at.name == "corpus" and src.is_dir():        # (a folder of links)
        at.mkdir()
        out = []
        for x in sorted(src.iterdir()):
            if x.name.endswith(".words.db"):
                out.append(x.name)
            else:
                (at / x.name).symlink_to(os.path.realpath(x))
        return out
    real = Path(os.path.realpath(src))
    inside_a_copy = src.is_dir() and any((p / ".git").exists() for p in [real] + list(real.parents))
    if inside_a_copy:
        shutil.copytree(real, at, symlinks=True)
    else:
        at.symlink_to(real, target_is_directory=real.is_dir())
    return []


def lay(setup, where, stores, commit="HEAD", root=ROOT, python=sys.executable, say=print):
    """A new copy of `commit` at `where`, laid as `setup` -> its path.  Lacks, with nothing made, when it cannot be."""
    where = Path(os.path.abspath(str(where)))
    stores = [Path(os.path.abspath(str(s))) for s in stores]
    wrong = []
    if os.path.lexists(where):
        wrong.append("%s is there already: a set-up is laid new" % where)
    if not stores:
        wrong.append("no store: --from <a folder laid out as a Parseh tree>, or PARSEH_TEST_STORE")
    for s in stores:
        if any(c.startswith("Parseh-mine") for c in s.parts + Path(os.path.realpath(s)).parts):
            wrong.append("%s: the owner's own Parseh is never a source of the tests' copies" % s)
        elif not s.is_dir():
            wrong.append("%s: no such store" % s)
    if wrong:
        raise Lacks("\n".join(wrong))
    found = {rel: _find(rel, stores) for rel in _units(setup)}
    missing = [rel for rel, p in found.items() if p is None]
    if missing:
        raise Lacks("\n".join("%s: in no store (%s)" % (m, ", ".join(map(str, stores))) for m in missing))
    sha, out = git(root, "rev-parse", "--verify", commit + "^{commit}"), []
    where.parent.mkdir(parents=True, exist_ok=True)
    git(root, "worktree", "add", "-q", "--detach", where, sha)
    try:
        Path(git(where, "rev-parse", "--absolute-git-dir"), MARK).write_text(
            json.dumps({"setup": setup, "commit": sha, "from": [str(s) for s in stores]}) + "\n", encoding="utf-8")
        for rel, src in found.items():
            at = where / rel
            if at.is_dir() and not at.is_symlink():                       # the tree's own empty folder (.gitkeep)
                for x in at.iterdir():
                    if x.name != ".gitkeep":
                        raise Lacks("%s: the commit itself has files there" % rel)
                shutil.rmtree(at)
            out += _put(src, at)
        n = lay_ignored(where, python)
        wrong = check(where, setup)
        if wrong:
            raise Lacks("\n".join(wrong))
    except (Lacks, RuntimeError, OSError) as e:
        git(root, "worktree", "remove", "--force", where)
        raise Lacks("%s\n(the copy was taken away again)" % e) from e
    say("%s: laid %s at %s, %d installs linked, %d ignored files made" % (where, setup, sha[:8], len(found), n))
    if out:
        say("left out, packs of words (a test asks for one by its name): " + ", ".join(out))
    return where


def check(where, setup=None):
    """What the copy lacks -> [line]: the ignored files, and (with a set-up) what tests/setups.py says."""
    out = refusal(where, ignored_missing(where)) if ignored_missing(where) else []
    if setup:
        out += ["NOT %s: %s" % (setup.upper(), line) for line in setups.problems(setup, setups.probe_checkout(where))]
    return out


def remove(where, root=ROOT):
    """A copy this command laid, taken away; what its links lead to stays."""
    where = Path(os.path.abspath(str(where)))
    if not where.is_dir():
        raise Lacks("%s: no such copy" % where)
    mark = Path(git(where, "rev-parse", "--absolute-git-dir"), MARK)
    if Path(git(where, "rev-parse", "--show-toplevel")).resolve() != where.resolve() or not mark.is_file():
        raise Lacks("%s was not laid by this command: not removed" % where)
    git(root, "worktree", "remove", "--force", where)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="tests/laysetup.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("bare", "full"):
        p = sub.add_parser(name, help="lay a new %s copy" % name)
        p.add_argument("folder")
        p.add_argument("--from", dest="stores", action="append", default=[])
        p.add_argument("--commit", default="HEAD")
    p = sub.add_parser("check", help="what a copy lacks")
    p.add_argument("folder")
    p.add_argument("--setup", choices=("bare", "full"))
    p = sub.add_parser("ignored", help="only the git-ignored files, in a copy that lacks them")
    p.add_argument("folder", nargs="?", default=str(ROOT))
    p = sub.add_parser("remove", help="take away a copy this command laid")
    p.add_argument("folder")
    a = ap.parse_args(argv)
    try:
        if a.cmd in ("bare", "full"):
            stores = a.stores or [s for s in os.environ.get("PARSEH_TEST_STORE", "").split(os.pathsep) if s]
            lay(a.cmd, a.folder, stores, a.commit)
        elif a.cmd == "ignored":
            print("%s: %d ignored files made" % (a.folder, lay_ignored(a.folder)))
        elif a.cmd == "remove":
            remove(a.folder)
            print("%s: removed" % a.folder)
        lacks = check(a.folder, getattr(a, "setup", None)) if a.cmd in ("check", "ignored") else []
        for line in lacks:
            print(line)
        if a.cmd == "check" and not lacks:
            print("%s: nothing is missing" % a.folder)
        return 2 if lacks else 0
    except (Lacks, RuntimeError) as e:
        print("laysetup: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
