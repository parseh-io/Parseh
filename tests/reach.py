#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A CHANGE REACHES (a0.8.8, T3 of TODOs/PROMPT-a0.8.8-tests-cost.md).

    python3 tests/reach.py <base> [<head>]        the modules and suites that read what changed between two commits, and
                                                  the two commands that run exactly them (head: the checkout's own HEAD)
    python3 tests/reach.py <base> --why NAME      ... and what of the change each of these (or NAME alone) reads
    python3 tests/reach.py --differ BARE FULL     from the lists of two recorded runs, the same tier in the two set-ups:
                                                  the modules and suites that ran or opened something else in each
    python3 tests/reach.py --keep FILE...         the map made again from the lists of a recorded run (both sides, one
                                                  or both set-ups): tests/reach.json.gz, to be committed

THE MAP IS EVIDENCE, not a guess from the names: a whole run with `--reach` (tests/run.py, tests/run_browser.py) writes
for each module and suite the functions of the checkout that were called, the files its server and its programs opened
(the pages, scripts and data served), and the folders they listed (tests/reachsite/sitecustomize.py), and `--keep` turns
the run's lists into the map.  What it says of a change:

  * a Python FUNCTION changed: whoever ran it.  A comment or a docstring changed: nobody.  A name of the module or a
    class changed (a table, a page's template): whoever ran a function that uses the name, in that file or another.
    Another statement at the top of the file: whoever imported it
  * a page's SCRIPT changed: whoever's page ran the function changed (Chromium's own coverage, tests/reachsite/
    playwright.mjs), or a function round it where the change is between two; a whole new function: nobody, whoever calls
    it is changed too.  A suite that opened the script and whose page was not seen running it: always
  * any other file (a style, a style, a page, data, a document): whoever opened it.  A file that came or went: whoever
    listed its folder, too
  * a module or a suite changed: itself; a shared .mjs of the suites: every suite that imports it

WHAT IT CANNOT SAY.  A changed file nobody is known to read, and a new one, are said by name, and then the GATE of both
sides is part of the answer.  A program started with -I, and a file a browser or LaTeX opened for itself, are not seen.
The timing and the installed tiers are in no map: releasing.md says when they run.  Exit 0, or 2 for no map or no such
commit.
"""
import argparse
import ast
import gzip
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "tests" / "reach.json.gz"
LIST = "parseh-reach-list/1"        # a run's own lists, one item each
SCHEMA = "parseh-reach/1"           # the map: file -> who
SITE = Path(__file__).resolve().parent / "reachsite"


# ---------------------------------------------------------------- a run records (tests/run.py, tests/run_browser.py)

def env(out, root, base):
    """The variables that make everything an item starts write down what it reaches, into the folder `out`."""
    Path(out).mkdir(parents=True, exist_ok=True)
    keep = [p for p in (base.get("PYTHONPATH") or "").split(os.pathsep) if p and Path(p) != SITE]
    # after the sandbox's own, which hands on to this one: the other way round the sandbox would never be installed
    first = [p for p in keep if Path(p).name == "sandboxsite"]
    keep = [p for p in keep if p not in first]
    return {"PARSEH_REACH_OUT": str(out), "PARSEH_REACH_ROOT": str(root),
            "PYTHONPATH": os.pathsep.join(first + [str(SITE)] + keep), "DENO_AUDIT_PERMISSIONS": str(Path(out) / "deno.jsonl")}


def deno(out):
    """What `deno run` is given besides, when a run records: the suites' Playwright is then tests/reachsite's."""
    return ["--import-map", str(SITE / "imports.json")] if out else []


def _scripts(out, root, read, own):
    """The scripts of the checkout that pages ran -> {path: [[first line, last line, 1 where it stands at the start of
    its line, ran, name]]}, outer before inner.  A script is known by its address's end among the files that were
    opened, and by its length: one served otherwise than it is on disk is left out, and so is one the suite itself
    opened (it may hold its text to something)."""
    seen = {}
    for f in Path(out).glob("js-*.jsonl"):
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                d = json.loads(line)
            except ValueError:
                continue
            fns = seen.setdefault((d["path"], d["length"]), {})
            for s, e, ran, name in d["fns"]:
                fns[s, e] = (max(ran, fns.get((s, e), (0, ""))[0]), name)
    texts, got = {}, {}
    for (url, length), fns in seen.items():
        base = url.rsplit("/", 1)[-1]
        for p in read:
            if p in own or p.rsplit("/", 1)[-1] != base:
                continue
            if p not in texts:
                try:
                    texts[p] = Path(root, p).read_text(encoding="utf-8").encode("utf-16-le")
                except (OSError, UnicodeDecodeError):
                    texts[p] = b""
            raw = texts[p]
            if len(raw) != 2 * length:
                continue
            nl = "\n".encode("utf-16-le")
            to = got.setdefault(p, {})
            for (s, e), (ran, name) in fns.items():
                if s == 0 and e == length:
                    continue                            # the script itself: whoever opened it
                before = raw[:2 * s]
                start = before.count(nl) + 1
                lead = before.decode("utf-16-le", "replace").rsplit("\n", 1)[-1].strip()
                k = (s, -e)
                to[k] = [start, start + raw[2 * s:2 * e].count(nl), int(lead in ("", "async")),
                         max(ran, to[k][3] if k in to else 0), name]
    return {p: [fns[k] for k in sorted(fns)] for p, fns in sorted(got.items()) if fns}


def _stamp(path, by):
    """A product's own hashing of its sources (a pack's or a lexicon's stamp, the app's digests) is no use of them."""
    return path.endswith(".py") and not by.startswith("tests/")


def fold(out, root):
    """What one item's programs wrote in `out` -> {"ran": {file: [functions]}, "got": [...], "read": [...],
    "list": [...], "js": {script: functions}}."""
    root = os.path.realpath(root) + os.sep
    ran, got, read, listed, own = {}, set(), set(), set(), set()
    for f in Path(out).iterdir():
        if f.name.startswith("js-"):
            continue
        if f.name == "deno.jsonl":
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if d.get("permission") != "read" or not isinstance(d.get("value"), str):
                    continue
                p = os.path.realpath(os.path.join(root, d["value"]))
                if p.startswith(root):
                    (listed if os.path.isdir(p) else own).add(p[len(root):])
            continue
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            kind, _s, rest = line.partition(" ")
            path, _t, name = rest.partition("\t")
            if kind == "ran":
                ran.setdefault(path, set()).add(name)
            elif kind == "got":
                got.add(path)
            elif kind == "read" and not _stamp(path, name):
                read.add(path)
            elif kind == "list":
                listed.add(path)
    js = _scripts(out, root, read, own)
    read |= own
    return {"ran": {p: sorted(v) for p, v in sorted(ran.items())}, "got": sorted(got), "read": sorted(read),
            "list": sorted(listed), **({"js": js} if js else {})}


def write_lists(path, rec, items):
    """A run's lists beside its record."""
    doc = {"schema": LIST, "side": rec["side"], "commit": rec["commit"], "started": rec["started"],
           "setup": (rec.get("setup") or {}).get("name"), "items": items}
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return path


# ---------------------------------------------------------------- the map

def make(docs, before=None):
    """The map from the lists of runs: an item of several (two set-ups) is their union, and an item no list has is kept
    from the map as it was (a run of some suites refreshes those)."""
    items, js = {}, {}
    for d in docs:
        for name, it in d["items"].items():
            for p, fns in (it.get("js") or {}).items():
                at = js.setdefault(p, {}).setdefault(d["commit"], {"by": set(), "fns": {}})
                at["by"].add(name)
                for k, (s, e, lead, ran, fn) in enumerate(fns):
                    who = at["fns"].setdefault((s, -e, lead, fn), set())
                    if ran:
                        who.add(name)
            to = items.setdefault(name, {"ran": {}, "got": set(), "read": set(), "list": set()})
            for p, fs in it["ran"].items():
                to["ran"].setdefault(p, set()).update(fs)
            for k in ("got", "read", "list"):
                to[k].update(it[k])
    files = {}

    def at(path):
        return files.setdefault(path, {"ran": {}, "got": set(), "read": set(), "list": set()})
    for name, it in items.items():
        for p, fs in it["ran"].items():
            for f in fs:
                at(p)["ran"].setdefault(f, set()).add(name)
        for k in ("got", "read", "list"):
            for p in it[k]:
                at(p)[k].add(name)
    runs = [{k: d.get(k) for k in ("side", "commit", "setup", "started")} for d in docs]
    if before:
        for p, f in before["files"].items():
            for fn, who in f["ran"].items():
                kept = who - set(items)
                if kept:
                    at(p)["ran"].setdefault(fn, set()).update(kept)
            for k in ("got", "read", "list"):
                kept = f[k] - set(items)
                if kept:
                    at(p)[k].update(kept)
        for p, ats in before.get("js", {}).items():
            for commit, was in ats.items():
                kept = was["by"] - set(items)
                if kept:
                    at_ = js.setdefault(p, {}).setdefault(commit, {"by": set(), "fns": {}})
                    at_["by"].update(kept)
                    for k, who in was["fns"].items():
                        at_["fns"].setdefault(k, set()).update(who - set(items))
        now = {(r["side"], r["setup"]) for r in runs}
        runs += [r for r in before["runs"] if (r["side"], r["setup"]) not in now]
    return {"schema": SCHEMA, "runs": runs, "files": files, "js": js}


def only_known(m, root):
    """The map without what git has never heard of: the names tests make up in trees of their own (two entries of three),
    which no change between two commits can name -- and a folder of this computer among them."""
    known = set()
    for c in {x.get("commit") for x in m["runs"]} | {"HEAD"}:
        r = subprocess.run(["git", "-C", str(root), "ls-tree", "-r", "--name-only", "-z", c or "HEAD"], capture_output=True, text=True)
        if r.returncode == 0:
            known.update(p for p in r.stdout.split("\0") if p)
    for p in list(known):
        while "/" in p:
            p = p.rsplit("/", 1)[0]
            known.add(p)
    known.add(".")
    return dict(m, files={p: f for p, f in m["files"].items() if p in known}, js={p: a for p, a in m["js"].items() if p in known})


def save(m, path=MAP):
    """Names and groups of names said once: a group is a number of the names' places."""
    names = sorted({n for f in m["files"].values() for who in [*f["ran"].values(), f["got"], f["read"], f["list"]]
                    for n in who})
    place = {n: i for i, n in enumerate(names)}
    groups, known = [], {}

    def group(who):
        h = "%x" % sum(1 << place[n] for n in who)
        if h not in known:
            known[h] = len(groups)
            groups.append(h)
        return known[h]
    files = {}
    for p, f in sorted(m["files"].items()):
        out = {}
        if f["ran"]:
            out["ran"] = {fn: group(who) for fn, who in sorted(f["ran"].items())}
        for k in ("got", "read", "list"):
            if f[k]:
                out[k] = group(f[k])
        files[p] = out
    js = {p: {c: {"by": group(at["by"]), "fns": [[s, -e, lead, fn, group(who)] for (s, e, lead, fn), who in
                                                 sorted(at["fns"].items())]} for c, at in sorted(ats.items())}
          for p, ats in sorted(m["js"].items())}
    doc = {"schema": SCHEMA, "runs": m["runs"], "names": names, "groups": groups, "files": files, "js": js}
    raw = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with open(path, "wb") as fh, gzip.GzipFile(filename="", mode="wb", fileobj=fh, mtime=0) as z:
        z.write(raw)
    return path


def load(path=MAP):
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        doc = json.load(fh)
    if doc.get("schema") != SCHEMA:
        raise ValueError("%s is no map of this kind" % path)
    names = doc["names"]
    sets = []
    for h in doc["groups"]:
        n = int(h, 16)
        sets.append(frozenset(names[i] for i in range(n.bit_length()) if n >> i & 1))
    files = {p: {"ran": {fn: sets[g] for fn, g in f.get("ran", {}).items()},
                 **{k: sets[f[k]] if k in f else frozenset() for k in ("got", "read", "list")}}
             for p, f in doc["files"].items()}
    js = {p: {c: {"by": sets[at["by"]], "fns": {(s, -e, lead, fn): sets[g] for s, e, lead, fn, g in at["fns"]}}
              for c, at in ats.items()} for p, ats in doc.get("js", {}).items()}
    return {"schema": SCHEMA, "runs": doc["runs"], "names": set(names), "files": files, "js": js}


def read_lists(path):
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        d = json.load(fh)
    if d.get("schema") != LIST:
        raise ValueError("%s is no list of a recorded run" % path)
    return d


def differ(one, two):
    """{item: what of the product it ran or opened in one of two runs and not in the other}, {} where the same."""
    out = {}
    for name in sorted(set(one["items"]) | set(two["items"])):
        a, b = one["items"].get(name), two["items"].get(name)
        if a is None or b is None:
            out[name] = ["in one run only"]
            continue
        did = [{"%s: %s()" % (p, f) for p, fs in i["ran"].items() for f in fs} | set(i["read"]) for i in (a, b)]
        apart = sorted(x for x in did[0] ^ did[1] if not x.startswith("tests/"))
        if apart:
            out[name] = apart
    return out


# ---------------------------------------------------------------- what changed in a Python file

FUNCS = (ast.FunctionDef, ast.AsyncFunctionDef)


def _bare(node):
    """A definition without its docstrings: words changed there change nothing that runs."""
    for n in ast.walk(node):
        body = getattr(n, "body", None)
        if isinstance(n, (*FUNCS, ast.ClassDef, ast.Module)) and body and isinstance(body[0], ast.Expr) \
                and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
            n.body = body[1:]
    return ast.dump(node)


def _parts(text):
    """(functions {name: what it is}, names {name: what it is}, other statements [..]) of a module; a class's functions
    and names are `Class.name`."""
    funcs, names, other = {}, {}, []

    def bind(name, what):
        names[name] = names.get(name, "") + what

    def take(body, inside):
        for n in body:
            if isinstance(n, FUNCS):
                funcs[inside + n.name] = funcs.get(inside + n.name, "") + _bare(n)
            elif isinstance(n, ast.ClassDef):
                bind(inside + n.name, ast.dump(ast.Tuple(elts=n.bases + n.decorator_list + [k.value for k in n.keywords],
                                                         ctx=ast.Load())))
                take(n.body, inside + n.name + ".")
            elif isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                for t in n.targets if isinstance(n, ast.Assign) else [n.target]:
                    for x in ast.walk(t):
                        if isinstance(x, ast.Name):
                            bind(inside + x.id, ast.dump(n))
                        elif isinstance(x, ast.Attribute):
                            bind(inside + x.attr, ast.dump(n))
            elif isinstance(n, (ast.Import, ast.ImportFrom)):
                for x in n.names:
                    bind(inside + (x.asname or x.name.split(".")[0]), ast.dump(n))
            elif isinstance(n, (ast.If, ast.Try, ast.With)):
                # a guarded import or table: what it binds, and the guard itself
                inner = [s for k in ("body", "orelse", "finalbody") for s in getattr(n, k, [])]
                inner += [s for h in getattr(n, "handlers", []) for s in h.body]
                take(inner, inside)
                if isinstance(n, ast.If):
                    other.append(ast.dump(n.test))
            elif not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)):
                other.append(ast.dump(n))
    take(ast.parse(text).body, "")
    return funcs, names, other


def changed_parts(old, new):
    """(functions changed or gone, functions that are new, names changed, whether another statement changed)."""
    f0, n0, o0 = _parts(old)
    f1, n1, o1 = _parts(new)
    return (sorted(f for f in f0 if f0[f] != f1.get(f)), sorted(f for f in f1 if f not in f0),
            sorted(n for n in {**n0, **n1} if n0.get(n) != n1.get(n)), o0 != o1)


_USES = {}


def _uses(text):
    """{function or '=name' at the top: the words it uses}, of one Python file."""
    got = _USES.get(text)
    if got is None:
        got = {}

        def words(node):
            out = set()
            for x in ast.walk(node):
                if isinstance(x, ast.Name):
                    out.add(x.id)
                elif isinstance(x, ast.Attribute):
                    out.add(x.attr)
                elif isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value.isidentifier():
                    out.add(x.value)                    # getattr(module, "NAME"), patch.object(module, "NAME")
            return out

        def take(body, inside):
            for n in body:
                if isinstance(n, FUNCS):
                    got.setdefault(inside + n.name, set()).update(words(n))
                elif isinstance(n, ast.ClassDef):
                    take(n.body, inside + n.name + ".")
                elif isinstance(n, (ast.Assign, ast.AnnAssign)):
                    for t in n.targets if isinstance(n, ast.Assign) else [n.target]:
                        if isinstance(t, ast.Name):
                            got.setdefault("=" + t.id, set()).update(words(n.value) if n.value else ())
        try:
            take(ast.parse(text).body, "")
        except SyntaxError:
            pass
        _USES[text] = got
    return got


# ---------------------------------------------------------------- the answer

class Tree:
    """A commit's files."""

    def __init__(self, root, commit):
        self.root, self.commit = str(root), commit
        self._text = {}

    def text(self, path):
        if path not in self._text:
            r = subprocess.run(["git", "-C", self.root, "show", "%s:%s" % (self.commit, path)], capture_output=True)
            self._text[path] = r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None
        return self._text[path]

    def python(self):
        """{path: text} of every Python file, read in one go."""
        r = subprocess.run(["git", "-C", self.root, "ls-tree", "-r", "--name-only", "-z", self.commit], capture_output=True,
                           text=True, check=True)
        paths = [p for p in r.stdout.split("\0") if p.endswith(".py")]
        want = [p for p in paths if p not in self._text]
        r = subprocess.run(["git", "-C", self.root, "cat-file", "--batch"], capture_output=True, check=True,
                           input="".join("%s:%s\n" % (self.commit, p) for p in want).encode("utf-8"))
        raw, at = r.stdout, 0
        for p in want:
            end = raw.index(b"\n", at)
            size = int(raw[at:end].rsplit(b" ", 1)[1])
            self._text[p] = raw[end + 1:end + 1 + size].decode("utf-8", "replace")
            at = end + 1 + size + 1
        return {p: self._text[p] for p in paths}


def changes(root, base, head):
    """[(letter, old path, new path)] between two commits."""
    r = subprocess.run(["git", "-C", str(root), "diff", "--name-status", "-M", "-z", base, head], capture_output=True, text=True)
    if r.returncode:
        raise ValueError(r.stderr.strip())
    words, out = r.stdout.split("\0"), []
    k = 0
    while k < len(words) and words[k]:
        letter = words[k][0]
        n = 2 if letter in "RC" else 1
        out.append((letter, words[k + 1], words[k + n]))
        k += 1 + n
    return out


def importers(root, name):
    """The .mjs files of tests/ that import `name` (a path from tests/), through others too."""
    texts = {p.relative_to(root / "tests").as_posix(): p.read_text(encoding="utf-8", errors="replace")
             for p in [*(root / "tests").glob("*.mjs"), *(root / "tests" / "lib").glob("*.mjs")]}
    found, todo = set(), [name]
    while todo:
        one = todo.pop()
        for p, t in texts.items():
            if p not in found and re.search(r"""(?:from|import)\s*\(?\s*['"](?:\.\.?/)+(?:lib/)?%s['"]"""
                                            % re.escape(one.rsplit("/", 1)[-1]), t):
                found.add(p)
                todo.append(p)
    return found


def of_python(m, old, new, path, head):
    """Who reads the change of one Python file -> ({name: {why}}, [what nobody ran])."""
    known = m["files"].get(path) or {"ran": {}, "got": frozenset(), "read": frozenset(), "list": frozenset()}
    who, nobody = {}, []

    def add(names, why):
        for n in names:
            who.setdefault(n, set()).add(why)
    funcs, _new, names, other = changed_parts(old, new)
    for f in funcs:
        got = known["ran"].get(f)
        if got:
            add(got, "%s: %s()" % (path, f))
        else:
            nobody.append(f + "()")
    if other:
        add(known["got"], "%s: a statement at its top" % path)
    words = {n.rsplit(".", 1)[-1]: n for n in names}
    if words:
        texts = head.python()
        # a name made from the changed one, at the top of the same file, is changed with it
        grown = True
        while grown:
            grown = False
            for u, used in _uses(texts.get(path) or "").items():
                if u[0] == "=" and u[1:] not in words and used & set(words):
                    words[u[1:]] = u[1:]
                    grown = True
        module = Path(path).stem
        for p, t in texts.items():
            if p != path and not re.search(r"\b%s\b" % re.escape(module), t):
                continue                                # it never names the module: another's word of the same letters
            if not any(w in t for w in words):
                continue
            ran = (m["files"].get(p) or {}).get("ran") or {}
            for f, used in _uses(t).items():
                for w in used & set(words):
                    if ran.get(f):
                        add(ran[f], "%s: %s, used by %s()" % (path, words[w], f if p == path else p + " " + f))
    add(known["read"], "%s, read as a file" % path)
    return who, nobody


def _hunks(root, base, head, old, new):
    """[(first old line, how many, [new lines])] of one file; how many 0: put in after that line."""
    r = subprocess.run(["git", "-C", str(root), "diff", "-U0", "--no-color", "--no-ext-diff", "%s:%s" % (base, old),
                        "%s:%s" % (head, new)], capture_output=True)
    if r.returncode:
        raise ValueError(r.stderr.decode("utf-8", "replace").strip())
    out = []
    for line in r.stdout.decode("utf-8", "replace").split("\n"):
        at = re.match(r"@@ -(\d+)(?:,(\d+))? \+", line)
        if at:
            out.append((int(at[1]), int(at[2] if at[2] is not None else 1), []))
        elif out and line[:1] == "+":
            out[-1][2].append(line[1:])
    return out


def _words_only(lines):
    return all(not x.strip() or x.strip().startswith("//") for x in lines)


def _new_functions(lines):
    """Whole functions put in, and nothing else: whoever calls them is changed too."""
    text = re.sub(r"/\*.*?\*/", "", "\n".join(x for x in lines if not x.strip().startswith("//")), flags=re.S).strip()
    return bool(re.match(r"(async\s+)?function\b", text)) and text.count("{") == text.count("}") and text[-1:] == "}"


def of_script(m, root, base, head, old, new):
    """Who ran what changed in a page's script -> ({name: {why}}, [what no page ran]), or None where that is not known:
    then whoever opened it."""
    ats = m.get("js", {}).get(old)
    if not ats:
        return None
    try:
        hunks = _hunks(root, base, head, old, new)
        was = {c: _hunks(root, base, c, old, old) for c in ats}
        text = Tree(root, base).text(old).split("\n")
    except (ValueError, AttributeError):
        return None                                     # the commit of the run is not in this repository any more
    who, nobody = {}, []
    everyone = set(m["files"].get(old, {}).get("read") or ())
    seen = set().union(*(at["by"] for at in ats.values()))
    for n in everyone - seen:
        who.setdefault(n, set()).add("%s (which functions its pages ran is not known)" % old)

    def there(line, hs):
        """A line of the base as lines of the run's own copy: itself moved, or where it was not the same, the ones
        round it."""
        moved = 0
        for a, n, lines in hs:
            if n and a <= line < a + n:
                return [a + moved - 1, a + moved + len(lines)]
            if (a if n else a + 1) > line:
                break
            moved += len(lines) - n
        return [line + moved]

    def owners(fns, line, between):
        """The functions a changed line belongs to: the innermost, and the one it is written in where the line is also
        that one's.  between: put in after the line, so a function that ends or starts there is not it."""
        out = []
        for (s, e, lead, fn), names in reversed(list(fns)):
            e = -e
            if not (s <= line and line + between <= e):
                continue
            out.append((fn, names))
            if between or ((lead or s < line) and (lead or line < e)):
                return out
        return out + [None]                             # the script's own statements

    for a, n, lines in hunks:
        gone = text[a - 1:a - 1 + n]
        if _words_only(gone) and (_words_only(lines) or _new_functions(lines)):
            continue
        for c, at in ats.items():
            for line in range(a, a + max(n, 1)):
                if n and _words_only([text[line - 1]]):
                    continue
                for t in there(line, was[c]):
                    for one in owners(at["fns"].items(), t, 0 if n else 1):
                        name = one[0] or "a function at line %d" % line if one else "its own statements"
                        names = one[1] if one else at["by"]
                        for x in names:
                            who.setdefault(x, set()).add("%s: %s" % (old, name + "()" if one and one[0] else name))
                        if not names:
                            nobody.append(name)
    return who, sorted(set(nobody))


def reach(m, root, base, head):
    """-> {"who": {item: {why, ...}}, "unknown": [(path, why)], "quiet": [paths whose change runs nothing],
    "nobody": {path: [functions no item ran]}}."""
    b, h = Tree(root, base), Tree(root, head)
    who, unknown, quiet, nobody = {}, [], [], {}

    def add(names, why):
        for n in names:
            who.setdefault(n, set()).add(why)
    for letter, old, new in changes(root, base, head):
        path = new
        entry = m["files"].get(old) or {}
        found = False
        name = Path(path).name
        if path.startswith("tests/") and path.count("/") == 1 and letter != "D" and (
                re.fullmatch(r"test_\w+\.py", name) or (name.endswith(".mjs") and is_suite(root, name))):
            add([path], "%s: itself" % path)
            found = path in m["names"]
            if not found:
                unknown.append((path, "a new test"))
                found = True
        if path.endswith(".mjs") and path.startswith("tests/"):
            users = {"tests/" + p for p in importers(Path(root), path[len("tests/"):]) if is_suite(root, p)}
            add(users, "%s, imported" % path)
            found = found or bool(users)
        if path.endswith(".py") and letter == "M" or (letter == "R" and path.endswith(".py")):
            try:
                got, none = of_python(m, b.text(old) or "", h.text(new) or "", old, h)
            except SyntaxError:
                got, none = {n: {"%s: it cannot be parsed" % path} for n in entry.get("got") or ()}, []
            for n, why in got.items():
                who.setdefault(n, set()).update(why)
            if none:
                nobody[path] = none
            if letter == "R":
                add(entry.get("got") or (), "%s: it was %s" % (path, old))
            if not got and not none and not found and entry:
                quiet.append(path)                      # words, or a function that is new and called by a changed one
                found = True
            found = found or bool(got)
        elif letter in "MR" and path.endswith(".js") and (ran := of_script(m, root, base, head, old, new)):
            for n, why in ran[0].items():
                who.setdefault(n, set()).update(why)
            if ran[1]:
                nobody[path] = ran[1]
            if not ran[0] and not ran[1]:
                quiet.append(path)
            found = True
        elif letter != "A":
            add(entry.get("read") or (), path)
            if path.endswith(".py"):                    # gone
                add(entry.get("got") or (), path + ": gone")
            found = found or bool(entry.get("read") or (path.endswith(".py") and entry.get("got")))
        if letter in "ADR":
            for p in {old, new}:
                folder = os.path.dirname(p) or "."
                listers = (m["files"].get(folder) or {}).get("list") or ()
                # the folder of the tests, and of the modules, are listed by every start: no sign of a reader
                if folder not in ("tests", "tests/lib", "lib", "."):
                    add(listers, "%s: its folder was listed" % p)
                    found = found or bool(listers)
        if not found:
            unknown.append((path, "a new file" if letter == "A" else "no test is known to read it"))
    return {"who": who, "unknown": unknown, "quiet": quiet, "nobody": nobody}


_SUITES = {}


def is_suite(root, name):
    """A .mjs of tests/ the full tier runs (tests/run_browser.py choose)."""
    if str(root) not in _SUITES:
        import run_browser
        suites, _left = run_browser.choose(Path(root), "full")
        _SUITES[str(root)] = set(suites)
    return name.endswith(".mjs") and name[:-4] in _SUITES[str(root)]


def commands(names, gate):
    """The two commands that run exactly these."""
    py = sorted(n for n in names if n.endswith(".py") and n != "tests/smoke.py")
    smoke = "tests/smoke.py" in names
    mjs = sorted(n[len("tests/"):-len(".mjs")] for n in names if n.endswith(".mjs"))
    out = []
    if py or smoke:
        out.append("python3 tests/run.py --tier full --jobs 8%s %s" % (
            " --script tests/smoke.py" if smoke else "", " ".join(n[len("tests/"):-3] for n in py)))
    if mjs:
        out.append("python3 tests/run_browser.py --tier full --only %s" % ",".join(mjs))
    if gate:
        out += ["python3 tests/run.py --tier gate --jobs 8", "python3 tests/run_browser.py --tier gate"]
    return [c.rstrip() for c in out]


# minutes of browser suites, added up, that a lane runs of what is named for it.  Of the 40 commits of a0.8.8 that
# changed Parseh, 17 name less than an hour and 20 name nearly the whole tier (117 to 182 minutes of 182)
LANE = 60


def own_minutes(suites, kept=None):
    """What these browser suites take one after another, by the last release's record; None where there is none."""
    import testrecord
    try:
        rec = json.loads(Path(kept or testrecord.kept_path("browser", "bare")).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    took = {i["name"]: i["seconds"] for i in rec["items"]}
    return sum(took.get(n, 0) for n in suites) / 60


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("base", nargs="?")
    ap.add_argument("head", nargs="?", default="HEAD")
    ap.add_argument("--keep", nargs="+", metavar="FILE", help="make the map again from a recorded run's lists")
    ap.add_argument("--differ", nargs=2, metavar=("BARE", "FULL"), help="the items that behave differently in two set-ups")
    ap.add_argument("--why", nargs="?", const="", metavar="NAME", help="say what of the change each reads (put last)")
    ap.add_argument("--all", action="store_true", help="print the browser command too when it is more than a lane runs")
    ap.add_argument("--map", default=str(MAP))
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    try:
        docs = [read_lists(f) for f in a.keep or a.differ or ()]
    except (OSError, ValueError) as e:
        print(e)
        return 2
    if a.differ:
        got = differ(*docs)
        print("%d of %d items ran or opened something else in the two runs:" % (
            len(got), len(set(docs[0]["items"]) | set(docs[1]["items"]))))
        for n, why in got.items():
            print("  %s  %d, such as %s" % (n, len(why), ", ".join(why[:2])))
        return 0
    if a.keep:
        before = load(a.map) if Path(a.map).is_file() else None
        m = only_known(make(docs, before), a.root)
        save(m, a.map)
        print("%s: %d items, %d files, %.1f MB" % (a.map, len(load(a.map)["names"]), len(m["files"]),
                                                  os.path.getsize(a.map) / 1e6))
        return 0
    if not a.base:
        ap.error("a base commit, or --keep")
    if not Path(a.map).is_file():
        print("no map (%s): run what the whole tier runs, or make one: a whole run with --reach, then --keep" % a.map)
        return 2
    m = load(a.map)
    try:
        r = reach(m, a.root, a.base, a.head)
    except ValueError as e:
        print(e)
        return 2
    who = r["who"]
    # a name of the map whose file is gone since is nobody to run
    who = {n: w for n, w in who.items() if (Path(a.root) / n).is_file()}
    py, mjs = [sorted(n for n in who if n.endswith(e)) for e in (".py", ".mjs")]
    all_py, all_mjs = [sum(1 for n in m["names"] if n.endswith(e)) for e in (".py", ".mjs")]
    print("the map: " + "; ".join("%s%s at %s" % (x["side"], " " + x["setup"] if x["setup"] else "", (x["commit"] or "")[:10])
                                  for x in m["runs"]))
    print("%d files changed, %s..%s" % (len(changes(a.root, a.base, a.head)), a.base, a.head))
    print("Python modules: %d of %d%s" % (len(py), all_py, "  " + " ".join(n[6:-3] for n in py) if py else ""))
    print("browser suites: %d of %d%s" % (len(mjs), all_mjs, "  " + " ".join(n[6:-4] for n in mjs) if mjs else ""))
    for path, why in r["unknown"]:
        print("NOT KNOWN: %s (%s)" % (path, why))
    for path, fs in sorted(r["nobody"].items()):
        print("changed, and no test ran it: %s: %s" % (path, ", ".join(fs)))
    if r["quiet"]:
        print("changed in words only, or by functions that are new: " + " ".join(r["quiet"]))
    if a.why is not None:
        for n in sorted(who):
            if not a.why or a.why in (n, Path(n).stem):
                print("%s" % n)
                for w in sorted(who[n]):
                    print("    " + w)
    gate = bool(r["unknown"])
    if gate:
        print("the gate of both sides is part of the answer: what is NOT KNOWN may be read by anything")
    own = own_minutes(mjs)
    over = own is not None and own > LANE and not a.all
    if own is not None:
        print("the browser suites' own time, together: %.0f minutes, about %.0f at two slots" % (own, own / 2))
    if over:
        print("MORE THAN A LANE RUNS (%d minutes): run these, and your own new and changed suites; the whole check on the "
              "merged branch runs the rest (docs/releasing.md, step 1; --all prints them all)" % LANE)
    for c in commands({n: w for n, w in who.items() if n.endswith(".py")} if over else who, gate):
        print("  " + c)
    if over and not gate:
        print("  python3 tests/run_browser.py --tier gate")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.exit(main())
