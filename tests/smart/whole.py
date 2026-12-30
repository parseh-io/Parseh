# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT THE SECTIONS OF THE OLD SWEEP SHARE (a0.8.8): tests/smoke.py's, each a file of fn/ now, core-whole-….py.
Internal: under tests/, which no release carries.

  use(t)        what check, ok, bad and skip say goes to this test; its shelves (SHELF, VIDEOS, EXERCISES) are the door's, with one
                book, one video and one document on them, as if a person had them
  Conn          the door asked as http.client asks a server; SAID is what the server printed
  run(cmd)      one of Parseh's own Python tools as a person runs it, in this process: its exit status and what it said
"""
import contextlib
import glob
import importlib.util
import io
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import traceback

from door import Door, PORT, ROOT as _ROOT

ROOT = str(_ROOT)
FIX, LIB, YT, STUDIO = (os.path.join(ROOT, *x) for x in (("tests", "fixtures"), ("lib",), ("youtube",), ("markdown",)))
YT_LIB = os.path.join(YT, "lib")
NOW, SKIPPED = [None], []
SHELF = VIDEOS = EXERCISES = TREE = DOOR = None
SAID, USED = "", [0]
BUILT = shutil.ignore_patterns("reader", "*.pdf", "*.aux", "*.log", "*.toc", "*.out", ".build-key", ".reader-key")


def use(t):
    global SHELF, VIDEOS, EXERCISES, TREE, DOOR, SAID
    USED[0] += 1
    tree = t.tmp / ("t%d" % USED[0])                  # a file's tests share t.tmp: each has a tree of its own
    (tree / "tmp").mkdir(parents=True)
    NOW[0], SAID, tempfile.tempdir = t, "", str(tree / "tmp")
    del SKIPPED[:]
    import books
    import scratch
    import ytpages
    books.BOOKS_DIR = os.path.join(ROOT, "books")       # the harness points it only from there
    DOOR = Door(tree)
    SHELF, VIDEOS, EXERCISES, TREE = str(books.BOOKS_DIR), str(ytpages.VIDEOS), str(tree / "exercises"), str(tree / "root")
    scratch.ROOT = str(tree)
    # what is asked of a real dictionary is asked where there is one: tests/smart/whole_programs.py, outside the fork's guard
    if os.environ.get("PARSEH_TEST_DICT"):
        import lookup
        for db in glob.glob(os.path.join(os.environ["PARSEH_TEST_DICT"], "*.db")):
            os.symlink(db, os.path.join(lookup.DICT_DIR, os.path.basename(db)))
    for kind, shelf, was, now in (("books", SHELF, "mini-fa", "shelf-fa"), ("videos", VIDEOS, "fA6bK2mQ8sT", "fA0sHeLf0sT")):
        at = os.path.join(shelf, "persian", now)
        shutil.copytree(os.path.join(FIX, kind, "persian", was), at, ignore=BUILT)
        for f in glob.glob(os.path.join(at, "**", "*.*"), recursive=True):
            with contextlib.suppress(UnicodeDecodeError, IsADirectoryError):
                with io.open(f, encoding="utf-8", newline="") as fh:
                    text = fh.read()
                new = text.replace(was, now).replace("{../../../../../lib}", "{../../../lib}")     # books/<language>/<slug>/
                if new != text:
                    with io.open(f, "w", encoding="utf-8", newline="") as fh:
                        fh.write(new)
    with open(os.path.join(FIX, "studio", "persiano", "persiano.md"), encoding="utf-8") as fh:
        studio().store.create(fh.read())


def studio():
    """The studio as the server has it."""
    return DOOR.serve.studio


def reload(module):
    """A module read again, its stores where the test's are."""
    import importlib
    was = {k: v for k, v in vars(module).items() if k.isupper() and isinstance(v, (str, os.PathLike))}
    importlib.reload(module)
    vars(module).update(was)


@contextlib.contextmanager
def no_programs():
    """A computer without the programs Parseh asks when they are there."""
    was, shutil.which = shutil.which, lambda *_a, **_k: None
    import runtime
    tool, runtime.tool = runtime.tool, lambda *_a, **_k: None
    try:
        yield
    finally:
        shutil.which, runtime.tool = was, tool


@contextlib.contextmanager
def tools_here():
    """What the server starts: Parseh's own Python tools in this process (run), and no other program is on the computer."""
    was = subprocess.run

    def ran(cmd, cwd=None, env=None, **_kw):
        if os.path.basename(str(cmd[0])).startswith("python"):
            code, said = run(cmd, cwd, env)
            return subprocess.CompletedProcess(cmd, code, said, "" if code == 0 else said)
        raise FileNotFoundError(cmd[0])
    subprocess.run = ran
    try:
        yield
    finally:
        subprocess.run = was


class Conn:
    def __init__(self, _host, _port, timeout=None):
        pass

    def request(self, method, path, body=None, headers=None):
        global SAID
        h = {"Host": "127.0.0.1:%d" % PORT, "Connection": "close", **(headers or {})}
        self.answer = DOOR.raw(method, path, body, h)
        SAID += self.answer.printed

    def getresponse(self):
        a = self.answer
        a.read = lambda: a.body
        a.getheader = lambda k, d=None: a.headers.get(k.lower(), d)
        return a


def on_the_wire(method, path, raw, ctype):
    """One request on a connection that stays open: its status, its body, and whatever came after the answer."""
    a = DOOR.raw(method, path, raw, {"Host": "127.0.0.1", "Content-Type": ctype, "Content-Length": str(len(raw))})
    n = int(a.headers.get("content-length", 0))
    return a.status, a.body[:n], a.body[n:]


def ok(what):
    NOW[0].ok(True, what)


def bad(what, detail=""):
    NOW[0].ok(False, what, str(detail)[-900:] or "it is not so")


def check(cond, what, detail=""):
    return NOW[0].ok(cond, what, str(detail)[-900:] or "it is not so")


def skip(what):
    SKIPPED.append(what)


def run(cmd, cwd=None, env=None, timeout=None):
    """`cmd`: [python, (-m, a module | a file), arguments].  The modules it imports are this process's; what it changes in
    argv, the path, the folder and the environment is put back."""
    argv = [str(x) for x in cmd[1:]]
    while argv[0] in ("-u", "-B"):
        argv.pop(0)
    said, was = io.StringIO(), (sys.argv, sys.path[:], os.getcwd(), dict(os.environ), sys.stdin)
    os.environ.update(env or {})
    os.chdir(cwd or was[2])
    sys.stdin, code = io.StringIO(), 0
    try:
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            try:
                if argv[0] == "-c":
                    sys.argv = ["-c", *argv[2:]]
                    sys.path.insert(0, "")
                    exec(compile(argv[1], "<string>", "exec"), {"__name__": "__main__"})
                elif argv[0] == "-m":
                    sys.argv = argv[1:]
                    runpy.run_module(argv[1], run_name="__main__", alter_sys=True)
                else:
                    sys.argv = argv
                    sys.path.insert(0, os.path.dirname(os.path.abspath(argv[0])))
                    runpy.run_path(argv[0], run_name="__main__")
            except SystemExit as e:
                code = e.code if isinstance(e.code, int) else 0 if e.code is None else 1
                if isinstance(e.code, str):
                    said.write(e.code + "\n")
            except Exception:                      # noqa: BLE001 -- as the interpreter ends a program that falls
                code = 1
                said.write(traceback.format_exc())
    finally:
        sys.argv, sys.path[:], sys.stdin = was[0], was[1], was[4]
        os.chdir(was[2])
        os.environ.clear()
        os.environ.update(was[3])
    return code, said.getvalue()


def fixture_shelf():
    """The fixture editions, copied for the test: nothing is built into the checkout."""
    dest = os.path.join(tempfile.gettempdir(), "fixture-books")
    if not os.path.isdir(dest):
        shutil.copytree(os.path.join(FIX, "books"), dest, ignore=BUILT)
    return dest


def fixture_books():
    import books
    # one a language, mini-<code>: the folder holds the names list's two books as well (names-it, names-fa)
    return [books.Book(d) for d in sorted(glob.glob(os.path.join(fixture_shelf(), "*", "mini-*")))
            if os.path.isfile(os.path.join(d, "book.json"))]


def para_json_from_tex(book, n=0):
    """Paragraph n of chapter 1 of a book, in the annotator's JSON shape,
    read back out of the built .tex with texparse."""
    import texparse as T
    chapters = T.parse_book(book.main, book.lang) if "lang" in T.parse_book.__code__.co_varnames \
        else T.parse_book(book.main)
    ch = chapters[0]
    para = ch.paragraphs[n]
    sents = []
    for s in para.subs:
        chunks = []
        for c in s.chunks:
            d = {"fa": c.fa, "tr": c.tr, "voc": c.voc, "en": c.en}
            if getattr(c, "kana", ""):
                d["kana"] = c.kana
            # the word line too: a reading proposed from the words (a drafted
            # chunk's, in a language divided into words) makes a chunk no
            # less blank only beside the words it was proposed from
            if getattr(c, "wordline", ""):
                d["words"] = c.wordline
            chunks.append(d)
        sents.append({"chunks": chunks})
    return {"idx": n, "ch": 1, "ann": {"sentences": sents}}


def texwrite_copy(book, td):
    """The editable files of a book, in a scratch directory.

    texwrite writes, and nothing in this suite may write under books/ or
    tests/fixtures/.  main.tex comes too, because the chapter ORDER is read
    from its \\input lines and nowhere else; the preamble it also inputs is
    not there and is not wanted -- book_chapters skips an input that is
    missing, exactly as texparse.parse_book does."""
    # every target gets its own directory inside the one scratch tree, and a
    # book on the shelf may share a slug with a fixture: the suite must not
    # die of a name collision it can just step around
    d, n = os.path.join(td, book.slug), 0
    while os.path.exists(d):
        n += 1
        d = os.path.join(td, "%s-%d" % (book.slug, n))
    os.makedirs(d)
    for p in glob.glob(os.path.join(book.dir, "ch*.tex")) + \
            [book.main, os.path.join(book.dir, "book.json")]:
        shutil.copy(p, d)
    if os.path.isdir(book.paras_dir):
        shutil.copytree(book.paras_dir, os.path.join(d, "source", "paras"))
    return d


def load_studio():
    spec = importlib.util.spec_from_file_location("parseh_studio", os.path.join(STUDIO, "app", "server.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tiny_dict(path, code, entries):
    """A dictionary of a few entries, every row exactly as written.

    _fixture_dict writes each form twice, as spelt and case-folded, which is
    right for a test of the cascade and wrong for one of the RANKING: what
    decides the order of hits is exactly the detail it smooths over -- a row
    with an empty note, a name's lower-case copy, a note that says
    `auxiliary`.  So here each row is the one given, in the order given, and
    the headword's own row (note '') first, as lib/getdict.py writes an
    entry.

    `entries` is [(headword, pos, translit, ipa, [(form, note[, roman[,
    ipa]]), ...])], everything after pos optional.  -> the ids, in order.
    """
    import lookup as lk
    c = lk.create(path)
    ids = []
    for e in entries:
        e = tuple(e) + ("", "", [])[len(e) - 2:]
        head, pos, tr, ipa, forms = e[:5]
        cur = c.execute("INSERT INTO entry (headword, translit, ipa, pos, sense) "
                        "VALUES (?,?,?,?,?)", (head, tr, ipa, pos, "a sense of " + head))
        ids.append(cur.lastrowid)
        for row in [(head, "")] + list(forms):
            form, note, roman, fipa = (tuple(row) + ("", ""))[:4]
            c.execute("INSERT INTO form (form, entry_id, note, roman, ipa) "
                      "VALUES (?,?,?,?,?)", (form, cur.lastrowid, note, roman, fipa))
    c.executemany("INSERT INTO meta (key, value) VALUES (?,?)",
                  [("lang", code), ("source", "a fixture"), ("licence", "none")])
    c.commit()
    c.close()
    return ids


class _DictDir:
    """lib/lookup.py pointed at a scratch dict/ for the length of a block.

    Every connection is closed and every built \\vb forgotten on the way in
    and on the way out: each case here is its own file, and a connection --
    or a cached verb entry -- left over from the last one must not answer
    for it, nor keep a deleted file open."""

    def __init__(self, where):
        self.where = where

    @staticmethod
    def forget():
        import lookup as lk
        have = getattr(lk._CONNS, "map", None) or {}
        for conn, _stamp in have.values():
            try:
                conn and conn.close()
            except Exception:
                pass
        lk._CONNS.map = {}
        try:
            import verbs
            verbs.clear_cache()
        except ImportError:
            pass

    def __enter__(self):
        import lookup as lk
        self.was = lk.DICT_DIR
        lk.DICT_DIR = self.where
        self.forget()
        return self

    def __exit__(self, *exc):
        import lookup as lk
        lk.DICT_DIR = self.was
        self.forget()
        return False


def _removable(d):
    """Whether a path a test parked may be deleted: a book or a video on one of
    the toolbox's own shelves, or in a trash beside one -- never a shelf, the
    shelves, or anything else.  Once a delete route's answer went missing, its
    trash path was joined from nothing onto the repository root, and the
    cleanup below removed the whole working copy; every rmtree of a parked
    path asks this first."""
    if not isinstance(d, str) or not d.strip():
        return False
    real = os.path.realpath(d)
    for shelves in (os.path.join(ROOT, "books"), SHELF, os.path.join(YT, "videos"), VIDEOS):
        rel = os.path.relpath(real, os.path.realpath(shelves))
        parts = rel.split(os.sep)
        if rel == "." or parts[0] == "..":
            continue
        # <language>/<item> at the least, and never a shelf's own marker
        if len(parts) >= 2 and parts[-1] not in (".trash", ".gitkeep"):
            return True
    return False
