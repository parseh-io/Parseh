# SPDX-License-Identifier: GPL-3.0-or-later
"""What a reader keeps of the person's reading: paragraphs folded and paragraphs they have taken charge of (lib/reading.py, and what the
checkers of a book then say); and WHICH STRETCH OF A BOOK a recording covers and where its times come from (lib/texparse.py region_bounds,
lib/timestamp.py)."""
import contextlib
import io
import json
import os
import re
import shutil
import wave
from types import SimpleNamespace
from unittest.mock import patch

from fn import ROOT, test

FIX = ROOT / "tests/fixtures/books"


def book(root, folder="english", slug="mini-en"):
    d = root / "books" / folder / slug
    shutil.copytree(FIX / folder / slug, d, ignore=shutil.ignore_patterns("reader", ".*"))
    return d


def three(root):
    """tests/outline_harness.py's: three chapters, each numbering its paragraphs from 1, with names and sections."""
    import outline_harness
    d = root / "books/english/outline-en"
    d.parent.mkdir(parents=True, exist_ok=True)
    return outline_harness.make_book(d)


def tool(name, *args, cwd=None):
    """One of Parseh's programs, in this process -> what it said, and its code."""
    import inproc
    r = inproc.run_main(str(ROOT / "lib" / name), args, cwd)
    return r.stdout + r.stderr, r.returncode


def said_no(fn, *a, **k):
    try:
        fn(*a, **k)
    except (ValueError, SystemExit) as e:
        return str(e)
    except Exception as e:                            # noqa: BLE001 -- Parseh's own refusals, each a class of its module
        return "%s: %s" % (type(e).__name__, e)
    return ""


# ---------------------------------------------------------------- folded, and taken charge of
@test("paragraphs folded")
def _(t):
    import reading
    n = [0]

    def folds(*runs):
        n[0] += 1
        d = t.tmp / str(n[0])
        d.mkdir()
        for a, b, *on in runs:
            doc = reading.collapse(str(d), a, b, on=not on)
        return doc["collapsed"]
    for name, runs, want in (
            ("two that meet are one", [("1:5", "1:9"), ("1:10", "1:12")], [["1:5", "1:12"]]),
            ("one in another chapter is its own", [("1:5", "1:9"), ("2:3", "2:4")], [["1:5", "1:9"], ["2:3", "2:4"]]),
            ("the last of a chapter and the first of the next are not said to meet", [("1:5", "1:9"), ("2:1", "2:2")], [["1:5", "1:9"], ["2:1", "2:2"]]),
            ("from the last to the first is the same", [("1:9", "1:5")], [["1:5", "1:9"]]),
            ("one inside another is part of it", [("1:5", "2:3"), ("1:7", "1:8")], [["1:5", "2:3"]]),
            ("two that overlap across chapters are one", [("2:1", "2:4"), ("1:8", "2:2")], [["1:8", "2:4"]]),
            ("the paragraph between two joins them", [("1:1", "1:2"), ("1:4", "1:5"), ("1:3", "1:3")], [["1:1", "1:5"]]),
            ("any paragraph of one unfolds it whole", [("1:5", "1:9"), ("1:7", "1:7", False)], []),
            ("and one that took in another leaves nothing of it", [("1:5", "2:3"), ("1:7", "1:8"), ("1:7", "1:7", False)], [])):
        t.eq(folds(*runs), want, name)
    doc = {"free": [], "collapsed": [["1:5", "1:9"]]}
    t.eq([reading.in_collapsed(doc, *p) for p in ((1, 7), (1, 4), (2, 7))], [["1:5", "1:9"], None, None], "a paragraph knows the fold it is in")


@test("what is kept of a reading")
def _(t):
    import reading
    d = str(t.tmp)
    kept = lambda: os.path.exists(reading.path_for(d))
    t.eq((reading.load(d), kept()), ({"free": [], "collapsed": []}, False), "nothing said, nothing kept")
    reading.set_free(d, 1, 13, True)
    t.eq([reading.is_free(d, *p) for p in ((1, 13), (1, 12), (2, 13))], [True, False, False], "one paragraph is taken charge of, and no other")
    reading.set_free(d, 1, 13, False)
    t.eq((reading.is_free(d, 1, 13), kept()), (False, False), "given back, nothing is kept")
    t.ok(said_no(reading.collapse, d, "nonsense", "1:4"), "what is no paragraph is refused")
    (t.tmp / "reading.json").write_text(json.dumps({"free": ["1:4", "rubbish", 7], "collapsed": [["1:2", "1:3"], "no", ["1:9"]]}))
    t.eq(reading.load(d), {"free": ["1:4"], "collapsed": [["1:2", "1:3"]]}, "what makes no sense in the file is left out")


@test("a paragraph taken charge of, and those who check a book")
def _(t):
    """Four look at the text against its source: the editor, verify_book, check_batch, and the door a download comes back by."""
    import bundle
    import books
    import reading
    import texparse
    import texwrite
    d = book(t.tmp)
    ch, change = str(d / "ch1.tex"), {"fa": "The young man"}
    t.has(said_no(texwrite.edit_chunk, ch, 0, change), "source/paras/ch1_p00.txt", "not taken, its words cannot be changed: the source is named")
    clean, code = tool("verify_book.py", "--book", str(d), cwd=str(d))
    t.eq((code, "NOT CHECKED" in clean or "departing" in clean), (0, False), "a book with none is checked whole")
    para = texparse.parse_book(books.Book(str(d)).main, "en")[0].paragraphs[0]
    ann = {"idx": 0, "ch": 1, "ann": {"sentences": [{"chunks": [{"fa": c.fa, "tr": c.tr, "voc": c.voc, "en": c.en} for c in s.chunks]} for s in para.subs]}}
    ann["ann"]["sentences"][0]["chunks"][0].update(change)
    (d / "para0.json").write_text(json.dumps(ann))
    batch = lambda: tool("check_batch.py", str(d / "para0.json"), "--book", str(d), cwd=str(d))[0]
    t.has(batch(), "TEXT MISMATCH", "and a batch of an agent's that changes it is said to")
    reading.set_free(str(d), 1, 1, True)
    r = texwrite.edit_chunk(ch, 0, change)
    t.eq((bool(r["changed"]), r["fidelity"].startswith("not checked:"), "reading.json" in r["fidelity"], "The young man" in (d / "ch1.tex").read_text()), (True,) * 4, "taken, they can, and the editor says it was not checked")
    t.has(said_no(texwrite.edit_chunk, ch, 6, {"fa": "A woman came in"}), "source/paras/ch1_p01.txt", "the next paragraph is checked as before")
    said, code = tool("verify_book.py", "--book", str(d), cwd=str(d))
    t.eq([code] + [x in said for x in ("NOT CHECKED chapter 1 paragraph 1", "1 marked as departing from it", "0 mismatched")], [0, True, True, True], "verify_book passes the book, and names the paragraph")
    said = batch()
    t.eq(["TEXT MISMATCH" in said, "FIDELITY NOT CHECKED" in said], [False, True], "and so does the batch's check")
    (d / "para0.json").unlink()
    r = bundle.install(bundle.pack_book(str(d))[0], root=str(t.tmp / "far"))
    far = t.tmp / "far/books/english/mini-en"
    t.eq((r["ok"], reading.is_free(str(far), 1, 1), "The young man" in (far / "ch1.tex").read_text()), (True, True, True), "downloaded and brought back it is accepted, and is still theirs")
    reading.set_free(str(d), 1, 1, False)
    t.has(said_no(bundle.install, bundle.pack_book(str(d))[0], root=str(t.tmp / "farther")).lower(), "source", "given back with its words changed, the book is refused")


@test("the reader's two doors for them")
def _(t):
    d, door = book(t.tmp / "root"), t.door()
    door.serve.Handler._rebuild_reader = lambda _h, _b: {"ok": True, "error": ""}           # books-build.py builds
    ask = lambda what, **body: door.post("/books/english/mini-en/reader/__reading/" + what, body)
    kept = lambda: json.loads((d / "reading.json").read_text()) if (d / "reading.json").exists() else None
    r = ask("free", para="1:2", on=True)
    t.eq((r.status, r.json["reading"]["free"], kept()["free"]), (200, ["1:2"], ["1:2"]), "taken charge of, said and kept")
    t.eq(ask("free", para="1:2", on=False).json["reading"]["free"], [], "given back")
    r = ask("fold", **{"from": "1:1", "to": "1:2", "on": True})
    t.eq((r.status, r.json["reading"]["collapsed"], kept()["collapsed"]), (200, [["1:1", "1:2"]], [["1:1", "1:2"]]), "folded, said and kept")
    t.eq(ask("fold", **{"from": "1:2", "on": False}).json["reading"]["collapsed"], [], "unfolded by a paragraph in it")
    t.eq(ask("fold", **{"from": "1:2", "on": True}).json["reading"]["collapsed"], [["1:2", "1:2"]], "one paragraph alone")
    for what, body in (("free", {"para": "nonsense", "on": True}), ("fold", {"from": "nonsense", "on": True})):
        r = ask(what, **body)
        t.eq((r.status, r.json["ok"]), (400, False), "what is no paragraph is refused: " + what)


@test("the paragraphs a page may fold")
def _(t):
    """A paragraph is named by the number in its file's name.  A file with none has paragraphs that cannot be told from another's, so they
    have no name; a paragraph that goes on in a second file has one."""
    for name, text, want in (
            ("characters.tex", "\\parstart{9.1}{The names}\n\\parnum{9.1}\n\\begin{frank}\n\\ch{}{The names in this book}{x}{}{the names in this book}\n\\end{frank}\n\\parend\n", [["1:1", 0, 1], ["1:2", 2, 3]]),
            ("ch1b.tex", "\\parnum{2.3}\n\\begin{frank}\n\\ch{}{and went home.}{x}{}{and went home.}\n\\end{frank}\n\\parend\n", [["1:1", 0, 1], ["1:2", 2, 3], ["1:2", 4, 4]])):
        d = book(t.tmp / name)
        (d / name).write_text(text, encoding="utf-8")
        m = (d / "main.tex").read_text(encoding="utf-8")
        (d / "main.tex").write_text(m.replace("\\input{ch1.tex}", "\\input{ch1.tex}\n\\input{%s}" % name), encoding="utf-8")
        said, code = tool("tex2html.py", "--book", str(d))
        page = "".join(p.read_text(encoding="utf-8") for p in sorted((d / "reader").glob("*.html"))) if code == 0 else said
        m = re.search(r"const PARAS=(\[.*?\]);", page, re.S)
        t.eq(json.loads(m[1]) if m else said, want, name + ": its paragraphs")
        t.eq(('data-p="0:' in page, ("The names in this book" if name[2] == "a" else "and went home.") in page), (False, True), name + ": none is of a chapter 0, and the text is there")


# ---------------------------------------------------------------- a stretch of a book
PAIRS = [("1", "1.1"), ("1", "1.2"), ("2", "1.1"), ("2", "1.2")]


@test("a stretch of a book, by its two ends")
def _(t):
    import texparse as T
    for a, b, want in (("", "", (0, 3)), (None, None, (0, 3)), ("2:1.1", "2:1.2", (2, 3)), ("1:1.1", "1:1.2", (0, 1)), ("2:1.1", "", (2, 3)), ("", "1:1.2", (0, 1)),
                       ("1.1", "1.2", (0, 1)), ("1.2", "", (1, 3)), ("", "1.2", (0, 1))):
        t.eq(T.region_bounds(PAIRS, a, b), want, "from %s to %s" % (a or "the beginning", b or "the end") + (" (None)" if a is None else ""))
    big = [(c, "%d.%d" % (p, s)) for c, n in (("1", 157), ("2", 267), ("3", 297)) for p in range(1, n + 1) for s in (1, 2)]
    got = [T.region_bounds(big, a, b) for a, b in (("1.1", "6.2"), ("7.1", "36.1"), ("139.1", "141.2"), ("151.1", "157.2"))]
    t.eq([(big[i], big[j]) for i, j in got], [(("1", a), ("1", b)) for a, b in (("1.1", "6.2"), ("7.1", "36.1"), ("139.1", "141.2"), ("151.1", "157.2"))], "a number alone is the nearest one, in the chapter it begins in")
    t.eq(T.region_bounds([("A:B", "1.1"), ("C", "1.1")], "A:B:1.1", "A:B:1.1"), (0, 0), "a chapter may have a colon in its name")
    for pairs, a, b, want in ((PAIRS, "3:1.1", "", "no subparagraph 1.1 in chapter 3"), (PAIRS, "", "9.9", "no subparagraph 9.9 in this book"), (PAIRS, "2:1.2", "1:1.1", "ends (1:1.1) before it begins (2:1.2)"),
                              (PAIRS[:2], "1.2", "1.1", "ends (1.1) before it begins (1.2)"), ([], "", "", "no subparagraphs")):
        t.has(said_no(T.region_bounds, pairs, a, b), want, "refused: " + want)


@test("the recordings of a book of three chapters")
def _(t):
    import books
    import serve
    import texparse as T
    import timestamp as ts
    d = three(t.tmp / "root")
    more = re.sub(r"\\(chapopen|chapname|secmark)\{[^}]*\}", "", (d / "ch2.tex").read_text(encoding="utf-8"))
    (d / "ch2b.tex").write_text(more.replace("\\parnum{2.", "\\parnum{4.").replace("\\parnum{1.", "\\parnum{3."), encoding="utf-8")
    m = (d / "main.tex").read_text(encoding="utf-8")
    (d / "main.tex").write_text(m.replace("\\input{ch2.tex}", "\\input{ch2.tex}\n\\input{ch2b.tex}"), encoding="utf-8")
    subs = [x for ch in T.parse_book(str(d / "main.tex"), "en") for p in ch.paragraphs for x in p.subs]
    names = [T.qualified(x) for x in subs]
    t.eq((names[:4], names[8:12], len(set(names))), (["1:1.1", "1:1.2", "1:2.1", "1:2.2"], ["2:3.1", "2:3.2", "2:4.1", "2:4.2"], 16), "each subparagraph has a name no other has, and a file that goes on with a chapter is of that chapter")
    t.eq([T.qualified(x) for x in ts.region_subs(subs, "2:1.1", "2:4.2")], names[4:12], "the aligner reads a stretch so")
    t.has(said_no(ts.region_subs, subs, "5:1.1", ""), "no subparagraph 1.1 in chapter 5", "and says one there is not")
    door = t.door()
    b = books.Book(str(d))
    (d / "audio").mkdir()
    for n in "abc":
        (d / "audio" / (n + ".wav")).write_bytes(b"RIFF")
    rec = lambda k, a, z: {"id": "n%d" % k, "audio": "audio/%s.wav" % "abc"[k - 1], "transcript": "", "from": a, "to": z}
    serve.set_narrations(b, [rec(1, "2:1.1", "2:4.2"), rec(2, "1.1", "2.2"), rec(3, "7:1.1", "")])
    said, code = tool("tex2html.py", "--book", str(d))
    t.has(said, "recording n3 covers nothing in this book", "the build says a recording of nothing")
    page = (d / "reader/index.html").read_text(encoding="utf-8")
    of = lambda name: json.loads(re.search(r"const %s=(\[.*?\]);" % name, page, re.S)[1])
    t.eq([(n["id"], n["lo"], n["hi"]) for n in of("NARR")], [("n1", 4, 11), ("n2", 0, 3), ("n3", None, None)], "and tells the page where each is")
    t.eq([s[5] for s in of("SUBS")[4:12]], ["1.1", "1.2", "2.1", "2.2", "3.1", "3.2", "4.1", "4.2"], "with each subparagraph's number")
    t.eq(([s[4] for s in of("SUBS")], len(re.findall(r'<a class="toce" href="#', page))), ([k // 2 for k in range(16)], 8), "and its paragraph's line in the contents")
    # how much of each is timed: only what a recording covers counts, whatever a time says of itself
    serve.set_narrations(b, [rec(1, "1.1", "2.2"), rec(2, "2:1.1", "2:2.2")])
    at = lambda k, n, src="spread": {"t0": 1.0 + k, "t1": 2.0 + k, "conf": 1.0, "src": src, "label": subs[k].num, "n": n}
    times = {ts.subkey(subs[k]): at(k, *more) for k, *more in ((0, "n1"), (1, "n1", "manual"), (12, "n1"), (5, ""), (6, "n2", "manual"))}
    times["9.9-000000000000"] = {"t0": 5, "t1": 6, "label": "9.9", "n": "n1"}
    (d / "timings.json").write_text(json.dumps({"subs": times}))
    j = door.get("/books/english/outline-en/reader/__narration/status").json
    t.eq([(n["id"], n["lo"], n["hi"], n["timed"], n["subs"], n["manual"]) for n in j["narrations"]], [("n1", 0, 3, 2, 4, 1), ("n2", 4, 7, 2, 4, 1)], "the panel counts the times inside what each covers")
    t.eq([j["labels"][4][k] for k in ("label", "chapter", "key")], ["1.1", "2", "2:1.1"], "and names every place a stretch may begin, with its chapter")
    r = door.post("/books/english/outline-en/reader/__narration/region", {"id": "n1", "from": "4:1.1", "to": ""})
    t.eq((r.status, r.json["error"]), (400, "there is no subparagraph 1.1 in chapter 4"), "a stretch the book does not have is refused")
    h = object.__new__(serve.Handler)
    t.eq([h._region_error(b, *e) for e in (("2:1.1", "2:2.2"), ("1.1", ""))], [None, None], "and those it has are not")


# ---------------------------------------------------------------- a recording and its times
def sound(path, seconds):
    with contextlib.closing(wave.open(str(path), "wb")) as w:
        w.setparams((1, 2, 8000, 0, "NONE", ""))
        w.writeframes(b"\0\0" * int(8000 * seconds))


@test("a book's recordings, as its book.json says them")
def _(t):
    import books
    for slug, folder in (("mini-en", "english"), ("mini-fa", "persian")):
        d = book(t.tmp, folder, slug)
        b = books.Book(str(d))
        t.eq((b.narrations, b.has_audio), ([], False), slug + ": none")
        m = dict(json.loads((d / "book.json").read_text(encoding="utf-8")), audio="audio/a.webm", transcript="audio/a.txt")
        (d / "book.json").write_text(json.dumps(m), encoding="utf-8")
        t.eq([(n["id"], n["audio_rel"], n["from"], n["to"]) for n in books.Book(str(d)).narrations], [("n1", "audio/a.webm", "", "")], slug + ": one, as before there could be several, is of the whole book")


@test("a recording shared out over its text")
def _(t):
    import languages
    import timestamp as ts
    class Sub:
        def __init__(self, n):
            self.fa, self.num = "x" * n, "1.1"
    ts.LANG = languages.get("en")
    parts = lambda ns, whole: ts.spread([Sub(n) for n in ns], whole)
    t.eq([round(b - a, 1) for a, b in parts((10, 30, 60), 100.0)], [10.0, 30.0, 60.0], "each part is as long as its text")
    out = parts((7, 13, 9), 42.0)
    t.eq((out[0][0], out[-1][1], [out[k][1] == out[k + 1][0] for k in (0, 1)]), (0.0, 42.0, [True, True]), "from the first second to the last, with no gap")
    out = parts((1, 500), 10.0)
    t.ok(out[0][1] - out[0][0] >= 0.3999, "a very short one still has a moment", out)
    t.eq((ts.audio_seconds("/there/is/no/such.wav"), ts.audio_seconds("")), (None, None), "a file that is not there has no length")
    sound(t.tmp / "a.wav", 3)
    with patch.object(ts.shutil, "which", lambda _n: None), patch.object(ts, "FFMPEG", ""):
        t.near(ts.audio_seconds(str(t.tmp / "a.wav")), 3.0, 0.001, "a .wav's is read with no other program")


@test("«estimate times», pressed in a reader")
def _(t):
    import books
    import serve
    from scene import LOADED
    d, door = book(t.tmp / "root"), t.door()
    LOADED["reader-shelf"].built_here()
    (d / "audio").mkdir()
    sound(d / "audio/part1.wav", 20)
    serve.set_narrations(books.Book(str(d)), [{"id": "n1", "audio": "audio/part1.wav", "transcript": "", "from": "1.1", "to": "1.2"}])
    with patch.dict(os.environ, {"PARSEH_BOOKS_DIR": str(t.tmp / "root/books")}), patch.object(shutil, "which", lambda _n, *a, **k: None):        # no ffprobe: the .wav says its own length
        r = door.post("/books/english/mini-en/reader/__narration/spread", {"narration": "n1"})
    t.eq(r.json["error"], "", "nothing went wrong")
    t.eq((r.status, r.json["ok"], r.json["spread"]), (200, True, 2), "the two subparagraphs it covers have a time")
    got = {x["label"]: x for x in json.loads((d / "timings.json").read_text())["subs"].values()}
    t.eq((sorted(got), got["1.1"]["t0"], got["1.2"]["t1"]), (["1.1", "1.2"], 0.0, 20.0), "and no other, from its beginning to its end")
    t.eq([(x["src"], x["conf"] < 1) for x in got.values()], [("spread", True)] * 2, "said to be a guess")
    r = door.post("/books/english/mini-en/reader/__narration/spread", {"narration": "nowhere"})
    t.eq((r.status, "nowhere" in r.json["error"]), (400, True), "a recording there is not is refused")
    import inproc
    run = inproc.run_python
    ends_3 = lambda script, *a, **k: SimpleNamespace(returncode=3, stdout="", stderr="no reader") if script.endswith("tex2html.py") else run(script, *a, **k)
    with patch.dict(os.environ, {"PARSEH_BOOKS_DIR": str(t.tmp / "root/books")}), patch.object(shutil, "which", lambda _n, *a, **k: None), patch.object(inproc, "run_python", ends_3):
        r = door.post("/books/english/mini-en/reader/__narration/spread", {"narration": "n1"})
    t.eq((r.json["ok"], r.json["error"], "real_times" in r.json), (False, "reader failed (tex2html.py)", False), "a later step that ends with the same number is not taken for real times")


@test("two recordings aligned, each with its own transcript")
def _(t):
    import books
    import texparse as T
    d = book(t.tmp)
    subs = [x for ch in T.parse_book(books.Book(str(d)).main, "en") for p in ch.paragraphs for x in p.subs]
    names, half = [x.num for x in subs], len(subs) // 2
    (d / "audio").mkdir()
    rows = []
    for k, (lo, hi) in enumerate(((0, half), (half, len(subs))), 1):
        (d / ("audio/part%d.webm" % k)).write_bytes(b"")
        (d / ("audio/tr%d.json" % k)).write_text(json.dumps({"segments": [{"start": 4.0 * i, "end": 4.0 * i + 4, "text": " ".join(c.fa for c in x.chunks)} for i, x in enumerate(subs[lo:hi])]}))
        rows.append({"id": "n%d" % k, "audio": "audio/part%d.webm" % k, "transcript": "audio/tr%d.json" % k, "from": names[lo], "to": names[hi - 1]})
    m = dict(json.loads((d / "book.json").read_text()), audio=rows[0]["audio"], transcript=rows[0]["transcript"], narrations=rows)
    (d / "book.json").write_text(json.dumps(m))
    lines = lambda: [x for x in (d / "ch1.tex").read_text(encoding="utf-8").split("\n") if x.startswith("% @par")]

    def align(n):
        said, code = tool("timestamp.py", "--book", str(d), "--narration", n, "--no-snap")
        t.eq((code, "narration " + n in said), (0, True), n + ": aligned")
        return lines()
    one = align("n1")
    t.eq([x.split()[-1] for x in one], ["n1"] * half, "the first times its own half, and names itself")
    two = align("n2")
    t.eq((two[:half], [x.split()[-1] for x in two[half:]]), (one, ["n2"] * (len(subs) - half)), "the second its own, and leaves the first's as they were")
    by = {}
    for r in json.loads((d / "timings.json").read_text())["subs"].values():
        by.setdefault(r["n"], []).append(r["t0"])
    t.eq({k: min(v) < 1 for k, v in by.items()}, {"n1": True, "n2": True}, "each is counted from its own beginning")
    said, code = tool("tex2html.py", "--book", str(d))
    page = (d / "reader/index.html").read_text(encoding="utf-8")
    of = lambda name: json.loads(re.search(r"const %s=(\[.*?\]);" % name, page, re.S)[1])
    t.eq(([n["src"] for n in of("NARR")], [s[3] for s in of("SUBS")]), (["../audio/part1.webm", "../audio/part2.webm"], ["n1"] * half + ["n2"] * (len(subs) - half)), "and the reader plays each from its own")
