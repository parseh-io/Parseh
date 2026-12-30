# SPDX-License-Identifier: GPL-3.0-or-later
"""TWO THINGS DONE AT THE SAME MOMENT, EACH WITH ITS OWN WORDS (lib/inproc.py captured).  Parseh asks two of its own programs in its own process and reads what they print:
lib/verify_book.py, of every book that comes in (lib/bundle.py), and lib/newlang.py, of a language added on the page (lib/languagespage.py).  The server answers many at once.
Here the two are made to overlap: neither says a word before both have begun, and neither ends before both have spoken."""
import contextlib
import io
import shutil
import sys
import threading
from unittest import mock

from fn import ROOT, test

BOOKS = ROOT / "tests/fixtures/books"


@contextlib.contextmanager
def both_begun(module, n=2):
    """`module.main` says nothing until `n` of them have begun, and does not end until they have all spoken."""
    gate, real = threading.Barrier(n, timeout=20), module.main

    def main(*a):
        gate.wait()
        try:
            return real(*a)
        finally:
            gate.wait()
    with mock.patch.object(module, "main", main):
        yield


def together(*asks):
    """What each says, asked at once in a thread of its own: its answer, or the words of its refusal."""
    said = [None] * len(asks)

    def one(k):
        try:
            said[k] = asks[k]()
        except Exception as e:                       # noqa: BLE001 -- the refusal is what is asked about
            said[k] = "%s: %s" % (type(e).__name__, e)
    threads = [threading.Thread(target=one, args=(k,)) for k in range(len(asks))]
    [x.start() for x in threads]
    [x.join() for x in threads]
    return said


def packed(t, folder, slug, change=None, source=True):          # (source: how many of its paragraphs have none)
    import bundle
    d = shutil.copytree(BOOKS / folder / slug, t.tmp / "from" / folder / slug, ignore=shutil.ignore_patterns("reader", ".*"))
    for p in sorted((d / "source" / "paras").iterdir())[:0 if source is True else source]:
        p.unlink()
    if change:
        change(d)
    return bundle.pack_book(str(d), "text")[0]


def shelf(t, name):
    (t.tmp / name / "books").mkdir(parents=True)
    return str(t.tmp / name)


@test("two books added at once")
def _(t):
    import bundle
    import verify_book
    fa, en = packed(t, "persian", "mini-fa", source=2), packed(t, "english", "mini-en", source=1)
    add = lambda data, where: lambda: bundle.install(data, root=where)           # noqa: E731
    alone = [bundle.install(fa, root=shelf(t, "alone-fa"))["notes"], bundle.install(en, root=shelf(t, "alone-en"))["notes"]]
    t.eq(["no source/paras/ file" in " ".join(n) for n in alone] + [alone[0] == alone[1]], [True, True, False], "each has its own note, added alone")
    with both_begun(verify_book):
        got = together(add(fa, shelf(t, "one")), add(en, shelf(t, "two")))
    t.eq([g["notes"] if isinstance(g, dict) else g for g in got], alone, "added at once, both are, each with its own note")


@test("a good book added as a bad one is refused")
def _(t):
    import bundle
    import verify_book

    def drifted(d):
        p = sorted((d / "source" / "paras").iterdir())[0]
        p.write_text("Not what the book says.\n", encoding="utf-8")
    bad, good = packed(t, "english", "mini-en", drifted), packed(t, "persian", "mini-fa", source=1)
    add = lambda data, where: lambda: bundle.install(data, root=where)           # noqa: E731
    for first in (0, 1):
        asks = [add(bad, shelf(t, "bad-%d" % first)), add(good, shelf(t, "good-%d" % first))]
        with both_begun(verify_book):
            got = together(*(asks[::-1] if first else asks))
        got = got[::-1] if first else got
        t.has(got[0], "Not what the book says", "the bad one is told its own fault")
        t.ok(isinstance(got[1], dict) and got[1]["ok"], "and the good one is on the shelf", got[1])


@test("a check that gives no reason")
def _(t):
    import bundle
    import verify_book
    data = packed(t, "english", "mini-en")
    for n, says in enumerate(("", "\n  \n", "books/%s/x [English]: 1 paragraphs built\n" % bundle.STAGE)):
        with mock.patch.object(verify_book, "main", lambda _d, says=says: print(says, end="") or 1):
            got = together(lambda: bundle.install(data, root=shelf(t, "none-%d" % n)))[0]
        t.has(str(got), "gave no reason", "a refusal says so: %r" % says)
    for n, code in enumerate((None, "", 1)):
        with mock.patch.object(verify_book, "main", lambda _d, code=code: sys.exit(code)):
            t.has(str(together(lambda: bundle.install(data, root=shelf(t, "ends-%d" % n)))[0]), "gave no reason", "nor does one that only ends: %r" % code)
    with mock.patch.object(verify_book, "main", lambda _d: print("  SOMETHING ELSE is wrong") or 1):
        got = together(lambda: bundle.install(data, root=shelf(t, "some")))[0]
    t.has(str(got), "SOMETHING ELSE is wrong", "and a reason that is given is passed on")
    t.lacks(str(got), "gave no reason", "with nothing added")


@test("two languages asked for at once")
def _(t):
    import languagespage
    import newlang
    ask = lambda code: lambda: languagespage.add({"code": code, "name": "Nowhere", "native": "Nowhere"})     # noqa: E731
    alone = [ask("nowhere")(), ask("it")()]
    t.eq([a[0] for a in alone], [400, 400], "neither can be added"); t.ok(alone[0] != alone[1], "each for its own reason", alone)
    with both_begun(newlang):
        t.eq(together(ask("nowhere"), ask("it")), alone, "asked at once, each is told its own")


@test("words caught, and a program run in this process")
def _(t):
    import inproc
    (t.tmp / "tool.py").write_text("import sys\nprint('the tool')\nprint('its trouble', file=sys.stderr)\n", encoding="utf-8")
    tool = lambda: inproc.run_main("tool.py", cwd=str(t.tmp))                      # noqa: E731
    log, trouble = io.StringIO(), io.StringIO()
    with mock.patch.multiple(sys, stdout=log, stderr=trouble):
        with inproc.captured() as (out, err):
            print("before")
            r = tool()
            print("after")
            with inproc.captured() as (inner, _e):
                print("inside")
            print("then", file=sys.stderr)
            print("last")
        print("the server")
        t.eq([r.stdout, r.stderr], ["the tool\n", "its trouble\n"], "the program's are its own")
        t.eq([out.getvalue(), err.getvalue(), inner.getvalue()], ["before\nafter\nlast\n", "then\n", "inside\n"], "what was caught round it is whole, one in another too")
        gate = threading.Barrier(2, timeout=20)

        def catch():
            with inproc.captured() as (o, _e):
                gate.wait()
                print("caught")
                gate.wait()
            return o.getvalue()

        def run():
            gate.wait()
            said = tool().stdout
            gate.wait()
            print("the server again")
            return said
        t.eq(together(catch, run), ["caught\n", "the tool\n"], "the two at once, neither takes the other's words")
        with t_raises(t):
            with inproc.captured():
                raise ValueError("it fell")
        print("still the server")
    t.eq([log.getvalue(), trouble.getvalue()], ["the server\nthe server again\nstill the server\n", ""], "and all else is said where it always was")
    with mock.patch.multiple(sys, stdout=None, stderr=None):          # Parseh with no window of its own, on Windows
        with inproc.captured() as (out, _e):
            print("heard")
        print("nobody listens"); sys.stdout.flush()
        print("nobody", file=sys.stderr)
        t.eq(out.getvalue(), "heard\n", "a Parseh with nowhere to print catches them too, and prints on into nothing")


@contextlib.contextmanager
def t_raises(t):
    try:
        yield
    except ValueError as e:
        t.eq(str(e), "it fell", "what goes wrong inside goes on out")
    else:
        t.ok(False, "what goes wrong inside goes on out")
