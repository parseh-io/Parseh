# SPDX-License-Identifier: GPL-3.0-or-later
"""THE CHECKOUT IS AS IT WAS (a0.8.7, the tests reworked; TODOs/PROMPT-a0.8.7-tests-rework.md, P2).

    python3 tests/checkoutguard.py save FILE [--root DIR]
    python3 tests/checkoutguard.py check FILE [--root DIR] [--json]      exit 0 as it was, 1 it moved

No test ever writes into the checkout, not for a moment.  tests/configguard.py watched config/ alone; this watches
everything git does not keep -- every file it ignores and every one it does not track, wherever it is -- and every
tracked file git sees edited or deleted.  So a book parked under books/, a shelf page written again, a dictionary
fetched into dict/, a stray file in lib/ are each said by path.

What is compared, per path:
  * an untracked or ignored file: its size and mtime (nanoseconds), and its bytes' sha256 when it is under 1 MB
    (a rewrite to the same size and the same mtime is still seen where it matters: stores, pages, small files);
  * a folder git does not track: that it is there;
  * a symbolic link: its target, never followed (a link to a cache elsewhere is not the checkout's);
  * a tracked file that git sees modified or deleted: its bytes' sha256, or that it is gone.

Left out, by name and for a reason: `.git/` (git's own); `.claude/worktrees/` (other worktrees, each its own
checkout); any folder holding a `.git` of its own (a nested repository); every `__pycache__/` and `*.pyc` (Python
writes them by importing; tests/run.py also points PYTHONPYCACHEPREFIX away).

Standard library only.  The browser suites' launcher calls the command line around a suite; tests/run.py calls
`snapshot` / `changes` itself.  The record's "checkout" block is {"before": digest, "after": digest, "changed": [...]}.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SMALL = 1 << 20
LEFT_OUT_DIRS = (".git", ".claude/worktrees")


def _git(root, *args):
    r = subprocess.run(["git", "-C", str(root)] + list(args), capture_output=True, timeout=300)
    if r.returncode != 0:
        raise RuntimeError("git %s in %s: %s" % (" ".join(args), root, r.stderr.decode(errors="replace").strip()))
    return r.stdout


def tracked_files(root):
    return {p.decode("utf-8", "surrogateescape") for p in _git(root, "ls-files", "-z").split(b"\0") if p}


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 16), b""):
            h.update(block)
    return h.hexdigest()


def _left_out(rel, name, is_dir):
    if name == "__pycache__" and is_dir:
        return True
    if not is_dir and name.endswith(".pyc"):
        return True
    return any(rel == d or rel.startswith(d + "/") for d in LEFT_OUT_DIRS)


def snapshot(root=ROOT):
    """What the checkout holds that a test could change -> {path: state}, a path ending "/" for a folder."""
    root = Path(root)
    tracked = tracked_files(root)
    tracked_dirs = {str(Path(p).parent).replace(os.sep, "/") for p in tracked}
    for p in list(tracked_dirs):
        while p not in ("", "."):
            p = os.path.dirname(p)
            tracked_dirs.add(p)
    out = {}
    for here, dirs, files in os.walk(root):
        rel_here = os.path.relpath(here, root).replace(os.sep, "/")
        rel_here = "" if rel_here == "." else rel_here
        keep = []
        for d in sorted(dirs):
            rel = (rel_here + "/" + d) if rel_here else d
            full = os.path.join(here, d)
            if _left_out(rel, d, True):
                continue
            if os.path.islink(full):
                out[rel] = ("link", os.readlink(full))
                continue
            if os.path.exists(os.path.join(full, ".git")):
                continue                                   # a nested repository or worktree
            if rel not in tracked_dirs:
                out[rel + "/"] = ("dir",)
            keep.append(d)
        dirs[:] = keep
        for f in sorted(files):
            rel = (rel_here + "/" + f) if rel_here else f
            full = os.path.join(here, f)
            if _left_out(rel, f, False):
                continue
            try:
                if os.path.islink(full):
                    out[rel] = ("link", os.readlink(full))
                elif rel in tracked:
                    continue                               # git's status says whether it moved
                else:
                    st = os.stat(full)
                    out[rel] = ("file", st.st_size, st.st_mtime_ns, _sha(full) if st.st_size < SMALL else "")
            except OSError:
                continue                                   # gone between the listing and the look
    status = _git(root, "status", "--porcelain=v1", "-z", "--untracked-files=no", "--ignore-submodules=all")
    entries = status.split(b"\0")
    i = 0
    while i < len(entries):
        e = entries[i].decode("utf-8", "surrogateescape")
        i += 1
        if len(e) < 4:
            continue
        xy, rel = e[:2], e[3:]
        if "R" in xy or "C" in xy:
            i += 1                                         # the rename's source follows
        full = root / rel
        if os.path.lexists(full) and not os.path.islink(full) and os.path.isfile(full):
            out[rel] = ("tracked", _sha(full))
        elif not os.path.lexists(full):
            out[rel] = ("tracked-gone",)
        else:
            out[rel] = ("tracked-other", os.readlink(full) if os.path.islink(full) else "")
    return out


def changes(before, after):
    """What differs between two snapshots, one line a path, sorted -> [] when nothing does."""
    said = []
    for path in sorted(set(before) | set(after)):
        was, now = before.get(path), after.get(path)
        if was == now:
            continue
        kind = (now or was)[0]
        if kind.startswith("tracked") or (was and was[0].startswith("tracked")):
            if now is None:                                # a tracked edit put back as it was in git
                said.append("%s: changed (tracked)" % path)
            elif now[0] == "tracked-gone":
                said.append("%s: removed (tracked)" % path)
            else:
                said.append("%s: changed (tracked)" % path)
        elif was is None:
            said.append("%s: appeared" % path)
        elif now is None:
            said.append("%s: removed" % path)
        elif kind == "link" or was[0] == "link":
            said.append("%s: changed (link)" % path)
        else:
            said.append("%s: changed" % path)
    return said


def digest(snap):
    """One name for a state, for the record."""
    h = hashlib.sha256()
    for path in sorted(snap):
        h.update(json.dumps([path, list(snap[path])]).encode("utf-8", "surrogateescape"))
    return h.hexdigest()[:16]


def save(path, root=ROOT):
    snap = snapshot(root)
    Path(path).write_text(json.dumps({"root": str(root), "snapshot": {k: list(v) for k, v in snap.items()}}),
                          encoding="utf-8")
    return snap


def load(path):
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    return {k: tuple(v) for k, v in doc["snapshot"].items()}


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("what", choices=("save", "check"))
    ap.add_argument("file")
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.what == "save":
        save(a.file, a.root)
        print("%s remembered in %s" % (a.root, a.file))
        return 0
    before, now = load(a.file), snapshot(a.root)
    said = changes(before, now)
    if a.json:
        print(json.dumps({"before": digest(before), "after": digest(now), "changed": said}))
    elif said:
        print("the checkout %s changed:\n  %s" % (a.root, "\n  ".join(said)))
    else:
        print("the checkout %s is as it was" % a.root)
    return 1 if said else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
