# SPDX-License-Identifier: GPL-3.0-or-later
"""OF TWO EDITS OF ONE THING THE ONE MADE LAST STAYS, on both computers, whenever each computer's change log heard of its own (docs/sync.md
"Both", lib/synclog.py _made, lib/syncrules.py on_both).  Two computers (partner.py), a book on both.  An edit here is the page's own; what is
written there is a program's or a hand's, which tells the log nothing.

THE YEAR IS 2090.  The kernel puts the real hour on a file besides the one a test gives it, and the later of a file's two counts: on a clock of
the test's that stood before the real one, every file would be of now."""
import os
import time

from fn import test



def times(s):
    """What the alignment writes: straight into the file."""
    import time
    p = s.tree / "root/books/english/mini-en/ch1.tex"
    p.write_text(p.read_text(encoding="utf-8") + "% @par 1.25\n", encoding="utf-8")
    os.utime(p, (time.time(), time.time()))
    return time.time()


def edit(s):
    """A chunk's meaning, corrected on the page (its reader is a program's to make: not made)."""
    s.doors.serve.Handler._rebuild_reader = lambda _self, _book: {"ok": True, "error": ""}
    r = s.doors.post("/books/english/mini-en/reader/__edit/chunk", {"index": 0, "fields": {"en": "corrected-here"}})
    if r.status != 200:
        raise AssertionError(r.text[:500])
    p = s.tree / "root/books/english/mini-en/ch1.tex"
    os.utime(p, (time.time(), time.time()))
    return time.time()


def flush(s):
    import synclog
    synclog.flush()


def scan(s):
    import synclog
    synclog.scan()


def refresh(s):
    """What the end of a job done for another does (lib/syncjobs.py _work)."""
    import synclog
    synclog.refresh("book:english/mini-en")


def last(s):
    import synclog
    return synclog.last_seq()


def heard(s):
    """The book's row in the log, when the log heard of it, and what the file says."""
    import synclog
    r = synclog.get("book:english/mini-en")
    c = [c for c in synclog.changes_since(0, 100000) if c["unit"] == "book:english/mini-en"][-1]
    p = (s.tree / "root/books/english/mini-en/ch1.tex").read_text(encoding="utf-8")
    return {"op": c["op"], "vv": r["vv"], "made": r["at"], "heard": c["at"], "edit": "corrected-here" in p, "times": "% @par 1.25" in p}


def book(tree):
    import shutil
    from pathlib import Path
    shutil.copytree(Path(__file__).resolve().parents[2] / "fixtures/books/english/mini-en", tree / "root/books/english/mini-en", ignore=shutil.ignore_patterns(".*"))


def two(t):
    t.clock.set("2090-01-15T09:00:00")
    s = t.stand(book)
    desk = s.partner("Desk")
    s.sync()
    desk.sync()
    s.sync()
    return s, desk


def both(s, desk):
    """Both sync, till nothing is left to say -> what each has: [the edit made here, what was written there]."""
    s.sync()
    desk.sync()
    s.sync()
    return [[got[k] for k in ("edit", "times")] for got in (heard(s), desk.do(heard))]


def near(t, got, want, words):
    t.ok(abs(got - want) < 0.1, words + ": %+.2f s from it" % (got - want))


EDIT, THERE = [[True, False]] * 2, [[False, True]] * 2

for name, at_once, later in (("at once", refresh, None), ("when their job ends, after the edit", None, refresh), ("at a look at the shelves, after the edit", None, scan)):
    @test("an edit made here 3 s after times written there stays; the log there hears of the times " + name)
    def _(t, at_once=at_once, later=later):
        s, desk = two(t)
        a = desk.do(times)
        if at_once:
            desk.do(at_once)
        time.sleep(3)
        b = edit(s)
        time.sleep(2)
        flush(s)
        time.sleep(1)
        if later:
            desk.do(later)
        near(t, desk.do(heard)["made"], a, "the log there says the times were made when they were written")
        near(t, desk.do(heard)["heard"], a if at_once else a + 6, "and heard of them")
        near(t, heard(s)["made"], b, "the log here says the edit was made when it was, not when the flush came")
        time.sleep(1)
        t.eq(both(s, desk), EDIT, "the edit is on both")


HOUR = 3600

@test("a book edited by hand at noon where Parseh is closed, here at 15:00; opened there at 17:00")
def _(t):
    s, desk = two(t)
    desk.gone()
    time.sleep(3 * HOUR)
    noon = desk.do(times)                       # (nothing there looks at the shelves until it is opened)
    time.sleep(3 * HOUR)
    edit(s)
    time.sleep(2)
    flush(s)
    time.sleep(2 * HOUR - 2)
    desk.back()
    desk.do(scan)                               # what a start does first
    near(t, desk.do(heard)["heard"], noon + 5 * HOUR, "the log there hears of the noon edit at 17:00")
    near(t, desk.do(heard)["made"], noon, "and says it is of noon")
    t.eq(both(s, desk), EDIT, "the edit of 15:00 is on both")


@test("and the other way: here at noon, by hand there at 15:00, opened there at 17:00")
def _(t):
    s, desk = two(t)
    desk.gone()
    time.sleep(3 * HOUR)
    edit(s)
    time.sleep(2)
    flush(s)
    time.sleep(3 * HOUR)
    desk.do(times)
    time.sleep(2 * HOUR)
    desk.back()
    desk.do(scan)
    t.eq(both(s, desk), THERE, "the edit of 15:00 is on both")


@test("a change taken from another computer keeps its time, and does not go back")
def _(t):
    s, desk = two(t)
    b = edit(s)
    time.sleep(2)
    flush(s)
    mine = heard(s)
    time.sleep(HOUR)
    desk.sync()
    got = desk.do(heard)
    t.eq([got["op"], got["edit"], got["made"], got["vv"]], ["adopt", True, mine["made"], mine["vv"]], "an hour later it is taken there, with the time it was made here")
    near(t, got["made"], b, "which is the edit's")
    near(t, got["heard"], b + 2 + HOUR, "the log there heard of it when it was taken")
    seq = desk.do(last), last(s)
    for _ in range(2):
        time.sleep(HOUR)
        desk.do(scan)
        scan(s)
        s.sync()
        desk.sync()
    t.eq((desk.do(last), last(s)), seq, "two more syncs and looks at the shelves: neither log has a line more")


@test("a change passed on by a third computer is as old as it was made")
def _(t):
    t.clock.set("2090-01-15T09:00:00")
    s = t.stand(book)
    desk, third = s.partner("Desk"), s.partner("Third", paired=False)
    import partner
    partner.pair(desk.do, third.do)
    s.sync()
    desk.sync()
    desk.sync("Third")
    third.sync()
    t.eq(third.do(heard)["edit"], False, "all three have the book")
    edit(s)
    time.sleep(2)
    flush(s)
    time.sleep(HOUR)
    third.do(times)
    third.do(refresh)
    time.sleep(HOUR)
    desk.sync("Here")                         # Desk takes the first edit after the second was made
    desk.sync("Third")
    third.sync()
    t.eq([third.do(heard)["times"], desk.do(heard)["times"]], [True, True], "the later edit, of the third, is on both")


@test("what a file's dates say, and what they cannot")
def _(t):
    s, desk = two(t)
    p = s.tree / "root/books/english/mini-en/ch1.tex"
    start = heard(s)["heard"]
    time.sleep(HOUR)
    p.write_text(p.read_text(encoding="utf-8") + "% an old copy\n", encoding="utf-8")
    os.utime(p, (1000000000, 1000000000))
    scan(s)
    near(t, heard(s)["made"], start, "a new content with an old date, on a disk that keeps no other: not before the log last heard of the book")
    p.write_text(p.read_text(encoding="utf-8") + "% from the future\n", encoding="utf-8")
    os.utime(p, (time.time() + 5 * HOUR,) * 2)
    scan(s)
    near(t, heard(s)["made"], time.time(), "a date that has not come yet: now")
    time.sleep(HOUR)
    (s.tree / "root/books/english/mini-en/notes.txt").write_text("x", encoding="utf-8")
    scan(s)
    time.sleep(HOUR)
    (s.tree / "root/books/english/mini-en/notes.txt").unlink()
    scan(s)
    near(t, heard(s)["made"], time.time(), "a file taken away says no time: now")


@test("a backup put back with its old dates")
def _(t):
    s = t.stand(book)                           # (a clock before the real one: the disk's own hour has always come)
    q = s.tree / "root/books/english/mini-en/ch1.tex"
    scan(s)
    time.sleep(HOUR)
    q.write_text(q.read_text(encoding="utf-8") + "% a backup put back\n", encoding="utf-8")
    os.utime(q, (1000000000, 1000000000))
    scan(s)
    near(t, heard(s)["made"], time.time(), "an old date on a file the disk says was put there just now: now")
