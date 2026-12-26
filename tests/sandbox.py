# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SANDBOX (a0.8.7, the tests reworked, P1): no test ever writes into the checkout.

A place is a module-level path inside the checkout.  It is the toolbox's CODE when git tracks something there that is
not a placeholder (a .gitkeep or a README.md); it is an ASSET when it is one of the fetched folders below; anything
else -- a person's things, an installed part, a page the build writes -- is DATA, and DATA is pointed at the sandbox:
`<sandbox>/<the same relative path>`.  Nothing is listed by hand but the assets.

How:  an import hook (one finder on sys.meta_path) runs after each product module's body and repoints its globals
(a str or a PurePath, and one level inside a dict, list or tuple).  Every Python a test starts carries the same hook,
through tests/sandboxsite/sitecustomize.py on PYTHONPATH, which hands on to the sitecustomize it hides.

  make(root)          -> Sandbox: the folders a fresh checkout has, empty; .env(base) is the environment for a child
  ensure()            -> the process's sandbox: the runner's (PARSEH_SANDBOX) or a new one under TMPDIR, removed at exit
  install(root)       the hook, and what was imported before it repointed
  tracked(), classify(rel, known), repoint(value, root, known), paths_in(value)
  place(rel)          -> where a test finds a data place: the sandbox's under one, the checkout's in a plain run

What it does not reach:  a script run as __main__ (python serve.py; its own globals are not imported), a child that
replaces PYTHONPATH, a path the product makes inside a function rather than keeps in a global (seen on a fresh
worktree, 2026-12-23: lib/langs.css by languages.write_css, markdown/latex/owners.json, .cache/reader-meta, the fonts
copied into markdown/exlex/assets/fonts), and a test module's own paths (tests/ is not repointed: a module that parks
a book under ROOT/books is moved by the migration, P5).  The runner's checkout guard (tests/checkoutguard.py) catches
what they write.
"""
import atexit
import importlib.abc
import importlib.machinery
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path, PurePath

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SITE = HERE / "sandboxsite"
PLACEHOLDERS = (".gitkeep", "README.md")

# Fetched by build.sh or a Settings door, never a person's: the tests read them where they are.
ASSETS = {
    ".runtime": "the Python, deno and tools build.sh installs; a test runs with them, never writes them",
    "llm-scoring/runtime": "the scoring environment the evaluation tools install, read only",
    "markdown/exlex/assets/fonts": "the fonts and hyphenation patterns build.sh fetches for the LaTeX output",
    "markdown/exlex/assets/hyph": "the hyphenation patterns build.sh fetches beside the fonts",
    "lib/fonts": "the faces of the target scripts build.sh fetches; pages and PDFs are set in them",
    "lib/mathjax": "MathJax as build.sh fetches it; the pages load it from here",
    "html-guide/site/_parseh/fonts": "the guide's copy of the fetched fonts",
    "html-guide/site/_parseh/mathjax": "the guide's copy of the fetched MathJax",
}


class Known:
    """What git tracks, as the classification needs it."""

    def __init__(self, files):
        self.files = frozenset(files)
        code = set()
        for f in self.files:
            if f.rsplit("/", 1)[-1] in PLACEHOLDERS:
                continue
            parts = f.split("/")
            for i in range(1, len(parts)):
                code.add("/".join(parts[:i]))
        self.code_dirs = frozenset(code)


_known = None


def tracked():
    """The checkout's tracked files: from PARSEH_SANDBOX_TRACKED when the runner wrote them, else from git."""
    global _known
    if _known is None:
        listed = os.environ.get("PARSEH_SANDBOX_TRACKED")
        if listed and os.path.isfile(listed):
            with open(listed, encoding="utf-8") as fh:
                names = fh.read().split("\0")
        else:
            names = subprocess.run(["git", "ls-files", "-z"], cwd=str(ROOT), capture_output=True,
                                   text=True, check=True).stdout.split("\0")
        _known = Known(n for n in names if n)
    return _known


def classify(rel, known=None):
    """'code', 'asset' or 'data' for a path relative to the checkout."""
    known = known or tracked()
    rel = rel.replace(os.sep, "/").strip("/")
    if rel in ("", "."):
        return "code"
    for a in ASSETS:
        if rel == a or rel.startswith(a + "/"):
            return "asset"
    if rel == "tests" or rel.startswith("tests/"):
        return "code"
    if rel in known.code_dirs:
        return "code"
    if rel in known.files and rel.rsplit("/", 1)[-1] not in PLACEHOLDERS:
        return "code"
    return "data"


def _target(path, root, known):
    s = os.path.abspath(os.fspath(path))
    base = str(ROOT)
    if not s.startswith(base + os.sep):
        return None
    rel = os.path.relpath(s, base)
    if classify(rel, known) != "data":
        return None
    return os.path.join(str(root), rel)


def repoint(value, root, known=None):
    """`value` moved under `root`, keeping its type; None when it is not a data place of the checkout."""
    if _is(value, PurePath):
        t = _target(value, root, known)
        return type(value)(t) if t is not None else None
    if _is(value, str):
        if not value.startswith(str(ROOT)):
            return None
        return _target(value, root, known)
    return None


def _is(value, kinds):
    """isinstance by the value's own type, never asking the value: isinstance falls back on `value.__class__`, and a
    module put off (lib/lazymod.py) runs the moment anything of it is read -- the sandbox must not run it."""
    return issubclass(type(value), kinds)


def paths_in(value):
    """The paths a module-level value holds: itself, or one level inside a dict, list or tuple."""
    if _is(value, (str, PurePath)):
        return [value]
    if _is(value, dict):
        return [v for v in value.values() if _is(v, (str, PurePath))]
    if _is(value, (list, tuple)):
        return [v for v in value if _is(v, (str, PurePath))]
    return []


def _repoint_module(module, root, known):
    g = getattr(module, "__dict__", None)
    if not isinstance(g, dict):
        return
    for k, v in list(g.items()):
        if k.startswith("__"):
            continue
        if _is(v, (str, PurePath)):
            n = repoint(v, root, known)
            if n is not None:
                g[k] = n
        elif _is(v, dict):
            for dk, dv in list(v.items()):
                n = repoint(dv, root, known)
                if n is not None:
                    v[dk] = n
        elif _is(v, list):
            for i, item in enumerate(v):
                n = repoint(item, root, known)
                if n is not None:
                    v[i] = n
        elif _is(v, tuple) and not hasattr(v, "_fields"):
            new = tuple(repoint(x, root, known) or x for x in v)
            if new != v:
                g[k] = new


def _is_product(origin):
    if not origin:
        return False
    o = os.path.abspath(origin)
    return o.startswith(str(ROOT) + os.sep) and not o.startswith(str(HERE) + os.sep)


class _Loader(importlib.abc.Loader):
    def __init__(self, inner, root):
        self._inner, self._root = inner, root

    def create_module(self, spec):
        return self._inner.create_module(spec)

    def exec_module(self, module):
        self._inner.exec_module(module)
        _repoint_module(module, self._root, tracked())

    def __getattr__(self, name):
        return getattr(self._inner, name)


class _Finder(importlib.abc.MetaPathFinder):
    def __init__(self, root):
        self.root = root

    def find_spec(self, fullname, path=None, target=None):
        spec = importlib.machinery.PathFinder.find_spec(fullname, path, target)
        if spec is None or not _is_product(spec.origin) or not hasattr(spec.loader, "exec_module"):
            return None
        spec.loader = _Loader(spec.loader, self.root)
        return spec


_installed = None
_LAZY = getattr(importlib.util, "_LazyModule", None)


def install(root):
    """Put the hook in this process and repoint every product module imported before it."""
    global _installed
    root = Path(root)
    if _installed is not None:
        return _installed.root
    _installed = _Finder(root)
    sys.meta_path.insert(0, _installed)
    _quiet_sqlite(root)
    known = tracked()
    for m in list(sys.modules.values()):
        if type(m) is _LAZY:
            continue                    # put off and not run yet: reading anything of it would run it
        if _is_product(getattr(m, "__file__", None)):
            _repoint_module(m, root, known)
    return root


def _quiet_sqlite(root):
    """A sqlite file inside the sandbox is thrown away with it: it is opened with PRAGMA synchronous=OFF, so that a
    commit does not wait for the disk.  What a test reads and writes is the same; only the durability against a
    power cut is given up, which a file removed at the end never needs.  (test_glossunits builds nine small
    dictionaries in every setUp: on the main disk, busy, each commit waited for the ext4 journal, and the module ran
    past 1800 s where it takes 50 s on a memory disk.)  Databases outside the sandbox (a set-up's dictionaries,
    linked in) and uri= connections are opened as they ask."""
    import sqlite3
    real = sqlite3.connect
    if getattr(real, "_parseh_quiet", False):
        return
    base = os.path.realpath(str(root)) + os.sep

    def connect(database, *args, **kwargs):
        con = real(database, *args, **kwargs)
        if not kwargs.get("uri") and isinstance(database, (str, bytes, os.PathLike)):
            where = os.fsdecode(database)
            if where and where != ":memory:" and os.path.realpath(where).startswith(base):
                try:
                    con.execute("PRAGMA synchronous=OFF")
                except sqlite3.Error:
                    pass                # a database that refuses it is only slower, never different
        return con

    connect._parseh_quiet = True
    connect.__wrapped__ = real
    connect.__doc__ = real.__doc__
    sqlite3.connect = connect
    sqlite3.dbapi2.connect = connect


def fresh_folders(known=None):
    """The folders a fresh checkout has that hold nothing but a placeholder: they exist, empty, in a sandbox."""
    known = known or tracked()
    out = set()
    for f in known.files:
        d, _, name = f.rpartition("/")
        if name in PLACEHOLDERS and d and classify(d, known) == "data":
            out.add(d)
    return sorted(out)


class Sandbox:
    def __init__(self, root, pycache=None):
        self.root = Path(root)
        self.pycache = Path(pycache) if pycache else self.root / "pycache"
        self.tracked_file = self.root / ".tracked"

    def env(self, base=None):
        env = dict(os.environ if base is None else base)
        prev = env.get("PYTHONPATH", "")
        parts = [p for p in prev.split(os.pathsep) if p and p != str(SITE)]
        env.update({
            "PARSEH_SANDBOX": str(self.root),
            "PARSEH_SANDBOX_TRACKED": str(self.tracked_file),
            "PYTHONPATH": os.pathsep.join([str(SITE)] + parts),
            "TMPDIR": str(self.root / "tmp"),
            "PYTHONPYCACHEPREFIX": str(self.pycache),
        })
        return env


def make(root, pycache=None):
    """A new sandbox at `root`: the fresh checkout's empty folders, a temporary folder, the tracked list."""
    sb = Sandbox(root, pycache)
    known = tracked()
    for d in fresh_folders(known) + ["books", "youtube/videos", "dict", "config", "exercises", "markdown/library",
                                     "tmp"]:
        (sb.root / d).mkdir(parents=True, exist_ok=True)
    sb.pycache.mkdir(parents=True, exist_ok=True)
    sb.tracked_file.write_text("\0".join(sorted(known.files)), encoding="utf-8")
    return sb


_own = None


def ensure():
    """This process's sandbox: the runner's when PARSEH_SANDBOX says one, else a new one under TMPDIR that is
    removed when the process ends.  The hook is installed either way."""
    global _own
    if _own is not None:
        return _own
    given = os.environ.get("PARSEH_SANDBOX")
    if given:
        _own = Sandbox(given)
    else:
        root = Path(tempfile.mkdtemp(prefix="parseh-sandbox-", dir=os.environ.get("TMPDIR")))
        _own = make(root)
        atexit.register(shutil.rmtree, str(root), True)
        env = _own.env(os.environ)
        for k in ("PARSEH_SANDBOX", "PARSEH_SANDBOX_TRACKED", "PYTHONPATH"):
            os.environ[k] = env[k]
    install(_own.root)
    return _own


def place(rel):
    """Where a test finds the data place `rel` (a path relative to the checkout) -> Path: inside the sandbox this
    process is in (PARSEH_SANDBOX: the runner's), else the checkout's own, so that a test migrated to it still runs
    plainly.  Code and assets are always the checkout's: only data is moved."""
    given = os.environ.get("PARSEH_SANDBOX") or (str(_own.root) if _own is not None else "")
    if given and classify(rel) == "data":
        return Path(given) / rel
    return ROOT / rel
