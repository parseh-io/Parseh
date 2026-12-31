# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SMALL PARTS (a0.8.9): what the tests of the glosses read of the dictionaries, the corpora, the analyzers and the models,
kept in the repository, so that they run anywhere, with nothing installed and nothing fetched, and say the same every day.

    import smallparts
    smallparts.show()                       at the top of a test's module, before anything asks a dictionary

shows this module, in its sandbox (tests/sandbox.py), a Parseh that has them: dictionaries and corpora of the few rows these
tests ask (tests/small/<folder>/<name>.jsonl.xz), and the analyzers, the sentence model, the translators and the writing model
as programs that give back what the real ones answered to these very questions (tests/small/answers.jsonl.xz).  Everything on
Parseh's side is Parseh's own: the queries, the lines to the programs and how their answers are read.  What the computer has
installed is never looked at, nor what the run's set-up shows: a test of this kind is not about what somebody has.

WHAT THIS IS NOT.  Not a dictionary to look words up in: a word no test asked is not there.  Not a check that Wiktionary, or
a model, still says so: they change, and Parseh is not wrong for it.

A NEW TEST, OR A CHANGED ONE, first says its own words (tests/test_glossing.py own_pack, a dictionary of three rows): that is
clearer than a real one and needs nothing.  Where a real entry is the point, the parts are cut again, from a checkout that has
everything installed (tests/laystore.py makes one, README.md):

    python3 tests/smallparts.py cut         runs the modules that show the small parts against the real ones, follows
                                            every question and keeps what was read; then asks every question again of
                                            what it kept, and says any that is answered otherwise

A question a program was never asked is said in the test's log ("no answer kept for ...") and refused, as by a program that fails.

WHOSE THEY ARE.  tests/small/README.md: excerpts of Wiktionary, Wikidata, KeNet, KaamelDict, WordNet and Tatoeba, each under its
own licence.  The Ministry of Education's Chinese dictionary (zh.moe) may not be excerpted, and never is.
"""
import atexit
import json
import lzma
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SMALL = HERE / "small"
CUTTING = "PARSEH_SMALL_CUT"                # a folder: the questions are written there, and nothing small is shown
PROGRAMS = ("analyzerworker.py", "vocaliser_rawi.py", "glossmodelsentworker.py", "ct2worker.py", "glossmodelwriteworker.py")
FOLDERS = ("dict", "corpus")                # databases, cut to the rows that were read
KEPT = ("mt", "analysis", "stt", "sentmodel", "glossmodel")      # models: their names and sizes, and the answers
LISTED = ("mt", "sentmodel", "glossmodel")  # of those, by the names there were (the others are made as Parseh's pins say)
NEVER = ("zh.own.moe",)                     # (CC BY-ND: whole or not at all)

_shown = []


def show():
    """This module sees the small parts and nothing else that is installed.  Once for a process."""
    if _shown:
        return
    import paths
    import sandbox
    paths.put()
    sandbox.ensure()
    _shown.append(True)
    if os.environ.get(CUTTING):
        _follow(os.environ[CUTTING])
        return
    at = Path(sandbox.place("dict")).parent
    made = _made()
    for d in FOLDERS + KEPT:
        _empty(at / d)
        for p in sorted((made / d).iterdir()) if (made / d).is_dir() else ():
            os.symlink(p, at / d / p.name)
    _lay_files(at)
    _play(at)


def dictionaries():
    """For a program that has a place of its own for them (tests/smart/whole_programs.py): the folder of the small dictionaries;
    or, while they are cut, of the real ones, followed."""
    if os.environ.get(CUTTING):
        _follow(os.environ[CUTTING], ROOT)
        return ROOT / "dict"
    return _made() / "dict"


def shown():
    """Whether this module sees the small parts (and is not being followed to cut them)."""
    return bool(_shown) and not os.environ.get(CUTTING)


def _empty(folder):
    """The sandbox's own folder, with nothing in it: a link to somebody's installs is taken away, never followed."""
    import shutil
    if folder.is_symlink():
        folder.unlink()
    elif folder.is_dir():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)


# ---------------------------------------------------------------- the databases, from their rows

def _read(path):
    with lzma.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def _made():
    """The folder of the databases made from tests/small: one for a whole run (PARSEH_TEST_PREPARED), or this process's own."""
    shared = os.environ.get("PARSEH_TEST_PREPARED")
    if not shared:
        tmp = tempfile.TemporaryDirectory(prefix="parseh-small-")
        atexit.register(tmp.cleanup)
        _build(Path(tmp.name))
        return Path(tmp.name)
    done = Path(shared).parent / "small-parts"
    if not done.is_dir():
        part = Path(tempfile.mkdtemp(prefix="small-", dir=str(done.parent)))
        _build(part)
        try:
            os.rename(part, done)
        except OSError:                     # another module of the run was first
            import shutil
            shutil.rmtree(part)
    return done


def _build(to):
    for d in FOLDERS:
        (to / d).mkdir()
        for f in sorted((SMALL / d).glob("*.jsonl.xz")):
            _write_db(_read(f), to / d / (f.name[:-len(".jsonl.xz")] + ".db"))


def _write_db(lines, path):
    """`lines`: {"schema": [sql, ...]}, then [table, rowid, value, ...], the rows at the places they had."""
    c = sqlite3.connect(str(path))
    lines = iter(lines)
    schema = next(lines)["schema"]
    tables = [s for s in schema if s.upper().startswith("CREATE TABLE")]
    for s in tables:
        c.execute(s)
    asks = {}
    for row in lines:
        t = row[0]
        if t not in asks:
            named = [r[1] for r in c.execute("PRAGMA table_info(%s)" % t)]
            asks[t] = "INSERT INTO %s (rowid, %s) VALUES (%s)" % (t, ", ".join(named), ", ".join("?" * (len(named) + 1)))
        c.execute(asks[t], row[1:])
    for s in schema:
        if s not in tables:
            c.execute(s)
    c.commit()
    c.close()


# ---------------------------------------------------------------- the programs, from what they answered

def _lay_files(at):
    """What a model's folder holds, by name and length (nothing in them, and they take no room), the small texts whole; and
    the programs they run in, as this Python and this Parseh's pins name them."""
    import analysispins
    import getanalysis
    import getstt
    site = os.path.join(getanalysis.runtime_dir(), "lib", "python3", "site-packages")
    for names in analysispins.PACKAGES.values():
        for n in names:
            os.makedirs(os.path.join(site, n), exist_ok=True)
    where = os.path.join(getstt._runtimes_dir(), "%d-%s" % (getstt.PIN["generation"], getstt.PYTAG))
    for name, version in getstt.REQUIRED + getstt.TRANSLATE_REQUIRED:
        os.makedirs(os.path.join(where, "%s-%s.dist-info" % (name, version or "1.0")), exist_ok=True)
    for path, size in [(getanalysis.python(), 1)] + [(getanalysis.model_path(c), p["bytes"]) for c, p in analysispins.UDPIPE_MODELS.items()] + [
            (os.path.join(getanalysis.vocaliser_dir(), n), size) for n, (size, _sha) in analysispins.VOCALISER["files"].items()]:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.truncate(size)
    kept = next(_read(SMALL / "files.jsonl.xz"))
    model, said = kept.pop("the writing model")
    import llamaruntime
    import lmgguf
    inspect, path = lmgguf.inspect, os.path.realpath(at / model)
    lmgguf.inspect = lambda p, *a, **k: dict(said, source_path=str(p), identity=lmgguf.identity(p), **lmgguf.identity(p)) if os.path.realpath(p) == path else inspect(p, *a, **k)
    llamaruntime.interpreter = lambda: sys.executable
    for rel, what in kept.items():
        p = at / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if what is None:
            p.mkdir(exist_ok=True)
        elif isinstance(what, int):
            with open(p, "wb") as f:
                f.truncate(what)
        else:
            p.write_text(what.replace("<here>", str(at)), encoding="utf-8")


def _places(at):
    """The folders a question may name, the longest first -> [(a folder of this computer, what is kept in its place)]."""
    out = {str(at): "<here>", os.path.realpath(at): "<here>"}
    for d in KEPT:
        out[os.path.realpath(at / d)] = "<here>/" + d
    return sorted(out.items(), key=lambda x: -len(x[0]))


def _of_no_computer(x):
    """Without how many processors there are, and which file of the disk a model is."""
    if isinstance(x, dict):
        return {k: _of_no_computer(v) for k, v in x.items() if k not in ("threads", "identity")}
    return [_of_no_computer(v) for v in x] if isinstance(x, list) else x


def _question(program, line, places):
    """A question as it is kept: no folder of this computer in it."""
    asks = _of_no_computer(json.loads(line))
    if asks.get("op") == "vowel":               # (the vocaliser runs in the one program or the other: the question is the same)
        program = "vocaliser"
    said = json.dumps(asks, ensure_ascii=False, sort_keys=True)
    for folder, name in places:
        said = said.replace(json.dumps(folder, ensure_ascii=False)[1:-1], name)
    return program + " " + said


def _stand_in():
    sys.path.insert(0, str(HERE / "smart"))
    try:
        import models                       # tests/smart/models.py: a program that is a function, at the end of the same lines
    finally:
        sys.path.remove(str(HERE / "smart"))
    return models


def _started(models, made):
    """subprocess.Popen, but for PROGRAMS: those are `made(program, process)`, a generator of what it says."""
    real = subprocess.Popen

    class Popen(real):
        def __new__(cls, args, *a, **k):
            words = [str(x) for x in ([args] if isinstance(args, (str, bytes, os.PathLike)) else args)]
            name = next((n for n in PROGRAMS if any(os.path.basename(w) == n for w in words)), None)
            if name is None:
                return object.__new__(cls)          # (and its own __init__ goes on, as ever)
            p = object.__new__(One)
            p.here = [("", lambda p: made(name, p))]
            p.__init__(args, *a, **k)
            return p

    class One(models.Program):
        pass
    subprocess.Popen = Popen
    return real


def _play(at):
    answers = {}
    for q, a in _read(SMALL / "answers.jsonl.xz"):
        answers[q] = a
    models, places = _stand_in(), _places(at)

    def made(name, p):
        for line in p.lines:
            q = _question(name, line, places)
            if q not in answers:
                sys.stderr.write("smallparts: no answer kept for %s\n" % q[:600])
                yield {"ok": False, "error": "tests/small has no answer to this question (tests/smallparts.py)"}
            else:
                yield answers[q]
    _started(models, made)
    # how much memory this computer has free is not the test's matter: the program is a list of answers
    import ct2translate
    ct2translate.memory_check = lambda *_a, **_k: None


# ---------------------------------------------------------------- cutting them

def _follow(out, at=None):
    """Every question to a database (of the sandbox's, or of the tree `at`) and to a program, written into `out` as this process ends."""
    if at is None:
        import sandbox
        at = Path(sandbox.place("dict")).parent
    asked, said, lock = {}, {}, threading.Lock()
    real = sqlite3.connect
    where = re.compile(r"/(%s)/([^/?]+)\.db" % "|".join(FOLDERS))

    def connect(database, *a, **k):
        c = real(database, *a, **k)
        text = os.fsdecode(database) if isinstance(database, (str, bytes, os.PathLike)) else ""
        m = where.search(text)
        path = re.sub(r"^file:|\?.*$", "", text)
        if m and os.path.realpath(path) == os.path.realpath(at / m.group(1) / (m.group(2) + ".db")):
            of = asked.setdefault(m.group(1) + "/" + m.group(2), {})

            def heard(sql):
                scan = False
                f = sys._getframe(1)
                while f is not None and not scan:
                    scan = f.f_code.co_name in BUILDERS
                    f = f.f_back
                of[sql] = of.get(sql, True) and scan
            c.set_trace_callback(heard)
        return c
    for name in ("_parseh_quiet", "__wrapped__"):
        if hasattr(real, name):
            setattr(connect, name, getattr(real, name))
    sqlite3.connect = sqlite3.dbapi2.connect = connect

    models, places = _stand_in(), _places(at)
    model = writing_model(at / "glossmodel")
    if model:
        places.insert(0, (os.path.realpath(model), "<here>/glossmodel/writing/" + os.path.basename(model)))
        places.insert(0, (model, "<here>/glossmodel/writing/" + os.path.basename(model)))

    def made(name, p):
        """The real program, and what it says kept."""
        with start(p.args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=dict(p.env), cwd=p.cwd) as q:
            try:
                for line in p.lines:
                    q.stdin.write(line)
                    q.stdin.flush()
                    got = q.stdout.readline()
                    if not got:
                        raise models.Gone(q.wait())
                    with lock:
                        said[_question(name, line, places)] = json.loads(got)
                    yield got
            finally:
                q.kill()
    start = _started(models, made)

    def end():
        with open(os.path.join(out, "%s.%d.json" % (Path(sys.argv[0] or "x").stem, os.getpid())), "w", encoding="utf-8") as f:
            json.dump({"asked": asked, "said": said}, f, ensure_ascii=False)
    atexit.register(end)


# what makes an index of a whole dictionary, or sets its own words against one: its questions are about every entry there is,
# and the small dictionary's index is of the entries it holds
BUILDERS = {"_table_multiword", "_own_multiword", "_ends_in_verb", "_lemma_index", "_fa_headwords", "_marked_spellings"}
MANY = 2000                                 # an answer of more rows than this is somebody reading a whole table
_FROM = re.compile(r"\b(?:FROM|JOIN)\s+(\w+)(?:\s+(?!ON\b|WHERE\b|JOIN\b|ORDER\b|GROUP\b|LIMIT\b|UNION\b)(\w+))?", re.I)


def rows_asked(sql):
    """The question as one of WHICH ROWS it reads -> [(sql, [table, ...])], one for each half of a UNION: the same FROM and WHERE,
    the rowids in place of what was wanted of them.  What makes one row of several (DISTINCT, GROUP BY) is left out, and with it
    the ORDER and the LIMIT of what is made."""
    out = []
    for half in re.split(r"\bUNION\b(?:\s+ALL\b)?", sql):
        m = re.match(r"\s*SELECT\s+(DISTINCT\s+)?(.*?)\s+FROM\s+(\w.*)$", half, re.S)
        if not m or "sqlite_master" in half:
            return []
        one, wanted, rest = m.groups()
        tables = _FROM.findall("FROM " + _no_text(rest))
        grouped = re.search(r"\bGROUP BY\b", _no_text(rest))
        if grouped:
            rest = rest[:grouped.start()]
        elif one or re.match(r"(?i)(count|max|min|sum)\s*\(", wanted):
            cut = re.search(r"\b(ORDER BY|LIMIT)\b", _no_text(rest))
            rest = rest[:cut.start()] if cut else rest
            if re.match(r"(?i)max\s*\(\s*id\s*\)$", wanted):
                rest += " ORDER BY id DESC LIMIT 1"
            elif re.match(r"(?i)count\s*\(\s*\*\s*\)$", wanted) and "WHERE" not in rest:
                return []
        out.append(("SELECT %s FROM %s" % (", ".join("%s.rowid" % (alias or t) for t, alias in tables), rest), [t for t, _a in tables]))
    return out


def _no_text(sql):
    """The same length, with nothing inside the quotes, nor inside a question within the question."""
    blank = lambda m: m.group()[0] + "x" * (len(m.group()) - 2) + m.group()[-1]
    return re.sub(r"\(SELECT\b[^()]*\)", blank, re.sub(r"'(?:[^']|'')*'", blank, sql))


def writing_model(folder):
    """The file the writing model's record names, wherever it is, or ""."""
    try:
        path = json.loads((Path(folder) / "writing.json").read_text(encoding="utf-8")).get("path") or ""
    except (OSError, ValueError):
        return ""
    return os.path.join(str(folder), path) if path else ""


def plain(word):
    """A word without what a text may leave out: its case, its accents and vowel signs, the joiners."""
    import unicodedata
    w = unicodedata.normalize("NFD", word.casefold())
    w = "".join(c for c in w if not unicodedata.combining(c) and c not in "\u200c\u200d\u0640")
    return w.translate({0x0131: "i", 0x064A: "\u06cc", 0x0643: "\u06a9"})


_PIECES = re.compile(r"[\s\u200c\u2019'\u2026./()-]+")


def pieces(text):
    return [x for x in (plain(p) for p in _PIECES.split(text)) if x]


_TEXT = re.compile(r"'((?:[^']|'')*)'")


def _texts(sql):
    return [t.replace("''", "'") for t in _TEXT.findall(sql)]


def _open(path):
    c = sqlite3.connect("file:%s?mode=ro" % os.path.realpath(path), uri=True)
    c.execute("PRAGMA temp_store = MEMORY")
    return c


def _names_of(c, table):
    """The column a row of this table is known by."""
    named = [r[1] for r in c.execute("PRAGMA table_info(%s)" % table)]
    return next((n for n in ("headword", "word", "form") if n in named), None)


def of_language(name, sql=""):
    """Whose words a question is about: the dictionary's language, or the one whose translations are asked."""
    m = re.search(r"\blang = '(\w+)'", sql)
    return m.group(1) if m else re.split(r"[.-]", name.split("/")[-1])[0]


def cut_one(name, asked, words):
    """The rows `asked` (question: whether it is an index's) reads in the database `name` -> (rows kept, questions, [answered
    otherwise]).  Of what reads a whole table, or makes an index of one, only what is about the words the tests asked of that
    language (`words`: {code: its words})."""
    folder, _sep, db = name.partition("/")
    full = _open(ROOT / folder / (db + ".db"))
    keep, whole, theirs = {}, set(), []
    for sql, index in asked.items():
        known = words.get(of_language(name, sql), set())
        if index:
            t = [w for x in _texts(sql) for w in pieces(x)]
            if any(w not in known for w in t) and len(_texts(sql)) < 4:
                continue
        theirs.append(sql)
        for q, tables in rows_asked(sql):
            rows = full.execute(q).fetchmany(MANY + 1)
            if len(rows) > MANY and folder == "dict":
                whole.add(sql)
                first = tables[0]
                n = _names_of(full, first)
                if n is None:                       # (a word's sounds: of the entries that are kept, below)
                    continue
                alias, had = q.split(".rowid", 1)[0].split()[-1], set()
                once = "DISTINCT" in sql            # (of a word said once, one row is enough)
                for row in full.execute(q.replace("SELECT ", "SELECT %s.%s, " % (alias, n), 1)):
                    if row[0] not in had and all(w in known for w in pieces(row[0] or "")):
                        if once:
                            had.add(row[0])
                        for t, r in zip(tables, row[1:]):
                            keep.setdefault(t, set()).add(r)
                continue
            if len(rows) > MANY:
                rows = full.execute(q).fetchall()
            for row in rows:
                for t, r in zip(tables, row):
                    keep.setdefault(t, set()).add(r)
        if "(SELECT form FROM form WHERE form = e.headword" in sql:
            for (h,) in full.execute(re.sub(r"^SELECT .*? FROM", "SELECT DISTINCT e.headword FROM", sql)).fetchall():
                keep.setdefault("form", set()).update(r for (r,) in full.execute("SELECT rowid FROM form WHERE form = ?", (h,)))
    schema = [s for (s,) in full.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL")]
    tables = [t for (t,) in full.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
    if "pron" in tables:
        keep.setdefault("pron", set()).update(r for i in keep.get("entry", ()) for (r,) in full.execute("SELECT rowid FROM pron WHERE entry_id = ?", (i,)))
    if "meta" in tables:
        keep["meta"] = {r for (r,) in full.execute("SELECT rowid FROM meta")}

    def lines():
        yield {"schema": schema}
        for t in tables:
            for r in sorted(keep.get(t, ())):
                yield [t, r] + list(full.execute("SELECT * FROM %s WHERE rowid = ?" % t, (r,)).fetchone())
    (SMALL / folder).mkdir(parents=True, exist_ok=True)
    out = SMALL / folder / (db + ".jsonl.xz")
    _write(out, lines())
    with tempfile.TemporaryDirectory() as d:
        small = os.path.join(d, "small.db")
        _write_db(_read(out), small)
        s = _open(small)
        other = [sql for sql in theirs if sql not in whole and not re.match(r"(?i)SELECT count\(\*\) FROM \w+$", sql) and _said(s, sql) != _said(full, sql)]
    return {t: len(r) for t, r in keep.items()}, len(theirs), other


def _said(c, sql):
    try:
        return c.execute(sql).fetchall()
    except sqlite3.Error as e:
        return str(e)


def _write(path, lines):
    with lzma.open(path, "wt", encoding="utf-8", preset=9) as f:
        for x in lines:
            f.write(json.dumps(x, ensure_ascii=False, separators=(",", ":")) + "\n")


def modules():
    """The tests' modules that show the small parts."""
    return sorted(p.stem for p in HERE.glob("test_*.py") if re.search(r"^smallparts\.show\(\)", p.read_text(encoding="utf-8"), re.M))


def files(known):
    """The models' folders as they are, for _lay_files: a small text whole, WordNet's two lists cut to the words of the tests."""
    out = {}
    for p in sorted((ROOT / "corpus").glob("*.freq.*")):        # how common a word is: its line in the whole list
        out["corpus/" + p.name] = p.read_text(encoding="utf-8")
    for d in LISTED:
        for here, folders, names in os.walk(ROOT / d, followlinks=True):
            rel = os.path.relpath(here, ROOT)
            deep = "site-packages" in rel or rel.count(os.sep) > 6
            folders[:] = [] if deep else sorted(f for f in folders if f not in ("__pycache__", "tmp", "bin", "include", "lib64") and f != d)
            if deep:
                out.update({os.path.join(rel, f): None for f in sorted(os.listdir(here)) if f.endswith(".dist-info")})
                continue
            for n in sorted(names):
                p = os.path.join(here, n)
                if n in ("synonyms.en.json", "lexnames.en.json"):
                    doc = json.loads(Path(p).read_text(encoding="utf-8"))
                    key = "synonyms" if n.startswith("syn") else "classes"
                    doc[key] = {w: v for w, v in doc[key].items() if all(x in known for x in pieces(w))}
                    out[os.path.join(rel, n)] = json.dumps(doc, ensure_ascii=False)
                elif n.endswith(".json") and os.path.getsize(p) < 100000 and n != "writing.json":
                    out[os.path.join(rel, n)] = Path(p).read_text(encoding="utf-8")
                elif n not in (".gitkeep", "writing.json"):
                    out[os.path.join(rel, n)] = os.path.getsize(p)
    model = writing_model(ROOT / "glossmodel")
    if model:
        doc = json.loads((ROOT / "glossmodel" / "writing.json").read_text(encoding="utf-8"))
        doc["path"] = "<here>/glossmodel/writing/" + os.path.basename(model)
        out["glossmodel/writing.json"] = json.dumps(doc, ensure_ascii=False)
        rel = "glossmodel/writing/" + os.path.basename(model)
        out[rel] = os.path.getsize(model)
        import lmgguf                           # what the file says of itself, but for which file it is
        out["the writing model"] = [rel, {k: v for k, v in lmgguf.inspect(model).items() if k not in ("source_path", "identity") and k not in lmgguf.identity(model)}]
    return out


def follow(names, into, at_once=6):
    """The modules, and the dictionary's part of the sweep of real programs, run against what this checkout has installed, their
    questions written into `into` -> 0 where all of them ran and were green."""
    env = dict(os.environ, **{CUTTING: str(into)})
    code = subprocess.run([sys.executable, str(HERE / "run.py"), *names, "--setup", "full", "--tier", "full", "--jobs", str(at_once)], env=env).returncode
    with tempfile.TemporaryDirectory(prefix="parseh-cut-") as tmp:
        r = subprocess.run([sys.executable, str(HERE / "smart" / "whole_programs.py"), "dictionary", tmp], env=env, cwd=ROOT, capture_output=True, text=True)
    try:
        got = json.loads(r.stdout.strip().split("\n")[-1])
        red = ["%s: %s" % (c["name"], c["seen"]) for c in got["checks"] if not c["ok"]] + got["skipped"]
    except (ValueError, IndexError):
        red = [r.stderr[-2000:]]
    print("the sweep's dictionary part: %s" % ("; ".join(red) or "green"))
    return code or bool(red)


def cut(into=None):
    from concurrent.futures import ProcessPoolExecutor
    import paths
    paths.put()
    import languages
    with tempfile.TemporaryDirectory(prefix="parseh-cut-") as tmp:
        if into is None:
            into = tmp
            if follow(modules(), into):
                print("a module was red, or not run whole, against the real parts: nothing is cut")
                return 1
        asked, said = {}, {}
        for f in sorted(Path(into).glob("*.json")):
            got = json.loads(f.read_text(encoding="utf-8"))
            said.update(got["said"])
            for db, of in got["asked"].items():
                if db.split("/")[-1] not in NEVER:
                    mine = asked.setdefault(db, {})
                    for sql, index in of.items():
                        mine[sql] = mine.get(sql, True) and index
    known = {}
    for db, of in asked.items():
        for sql, index in of.items():
            if not index:
                known.setdefault(of_language(db, sql), set()).update(w for x in _texts(sql) for w in pieces(x))
    import glossunits
    for code in languages.LANGS:
        known.setdefault(code, set()).update(w for p in glossunits.recipe(code)["placeholders"] for w in pieces(p))
    import shutil
    for d in FOLDERS:
        shutil.rmtree(SMALL / d, ignore_errors=True)
    bad = 0
    with ProcessPoolExecutor(max_workers=8) as pool:
        for db, got in [(db, pool.submit(cut_one, db, of, known)) for db, of in sorted(asked.items())]:
            rows, n, other = got.result()
            print("%-28s %7d questions, %6d rows, %6.0f KB%s" % (db, n, sum(rows.values()), (SMALL / (db + ".jsonl.xz")).stat().st_size / 1000,
                                                              "" if not other else "; ANSWERED OTHERWISE: %d" % len(other)))
            for sql in other[:4]:
                print("      " + sql[:300])
            bad += len(other)
    _write(SMALL / "answers.jsonl.xz", sorted(said.items()))
    _write(SMALL / "files.jsonl.xz", [files(known["en"])])
    print("%d answers of the programs; %.1f MB in all" % (len(said), sum(p.stat().st_size for p in SMALL.rglob("*") if p.is_file()) / 1e6))
    return 1 if bad else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["cut"]:
        sys.exit(cut(*sys.argv[2:3]))
    if sys.argv[1:2] == ["lay"] and len(sys.argv) == 3:         # (for a suite in another language: tests/app_sound_row.mjs)
        os.makedirs(sys.argv[2])
        _build(Path(sys.argv[2]))
        sys.exit(0)
    print(__doc__)
