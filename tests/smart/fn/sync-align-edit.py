# SPDX-License-Identifier: GPL-3.0-or-later
"""AN EDIT MADE HERE WHILE THE COMPUTER THAT ALIGNS THE BOOK IS STILL MAKING ITS READER (lib/syncjobs.py _run_align, docs/sync.md "the newest
wins"): two computers (partner.py), the real job thread and the real runner over there.  Its two programs are stood in for: lib/timestamp.py
writes the times and tells the change log nothing, lib/tex2html.py takes six seconds.  And the page's own Align, on one computer."""
import os
import time

from fn import test


def align(s):
    """The job, taken: its times are written at once, its reader is made until six seconds from now."""
    import os
    import threading
    import time
    from unittest import mock
    import stopping
    from stood import said
    import syncjobs
    done = mock.Mock(returncode=0, stdout="", stderr="")
    tex = s.tree / "root/books/english/mini-en/ch1.tex"

    def program(cmd, **_kw):
        if cmd[1].endswith("timestamp.py"):
            tex.write_text(tex.read_text(encoding="utf-8") + "% @par 1.25\n", encoding="utf-8")
            os.utime(tex, (time.time(), time.time()))
        elif cmd[1].endswith("tex2html.py"):
            time.sleep(6)
        else:
            raise AssertionError(cmd)
        return done
    stopping.run = program
    said(stopping, new=program).start()
    syncjobs._doc()["doing"]["aaaabbbbcccc"] = {
        "id": "aaaabbbbcccc", "kind": "narration-align", "unit": "book:english/mini-en", "args": {}, "asked_by": "asker", "asked_by_name": "Here",
        "state": "taken", "say": "", "at": time.time(), "result": None, "outputs": {}, "inputs": {}}
    threading.Thread(target=syncjobs._work, args=("aaaabbbbcccc",), daemon=True).start()


def times(s):
    """What the alignment writes, straight into the file."""
    import os
    import time
    p = s.tree / "root/books/english/mini-en/ch1.tex"
    p.write_text(p.read_text(encoding="utf-8") + "% @par 1.25\n", encoding="utf-8")
    os.utime(p, (time.time(), time.time()))


def refresh(s):
    import synclog
    synclog.refresh("book:english/mini-en")


def job(s):
    import syncjobs
    r = syncjobs._doc()["doing"]["aaaabbbbcccc"]
    return [r["state"], r["say"]]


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


def heard(s):
    """The log's last line of the book, and what the file says."""
    import synclog
    r = [c for c in synclog.changes_since(0, 100000) if c["unit"] == "book:english/mini-en"][-1]
    p = (s.tree / "root/books/english/mini-en/ch1.tex").read_text(encoding="utf-8")
    return {"op": r["op"], "at": r["at"], "edit": "corrected-here" in p, "times": "% @par 1.25" in p}


def book(tree):
    import shutil
    from pathlib import Path
    shutil.copytree(Path(__file__).resolve().parents[2] / "fixtures/books/english/mini-en", tree / "root/books/english/mini-en", ignore=shutil.ignore_patterns(".*"))


def two(t, disk=True):
    """disk=False: on a clock before the real one the files' own times say nothing, and the log's hearing alone decides (fn/sync-newest.py)."""
    if disk:
        t.clock.set("2090-01-15T09:00:00")
    s = t.stand(book)
    desk = s.partner("Desk")
    s.sync()
    desk.sync()
    s.sync()
    return s, desk


@test("an edit made here while the reader of a lent alignment is being made there")
def _(t):
    s, desk = two(t, disk=False)
    desk.do(align)
    time.sleep(3)
    t.eq(desk.do(job), ["taken", "the reader…"], "three seconds on, its times are written and its reader is being made")
    t.eq(desk.do(heard)["times"], True, "the times are in the book there")
    edit(s)
    time.sleep(2)
    flush(s)
    time.sleep(3)
    t.eq(desk.do(job), ["done", "done"], "the job ends, after the edit")
    s.sync()
    desk.sync()
    s.sync()
    t.eq([heard(s)["edit"], desk.do(heard)["edit"]], [True, True], "both sync: the edit is on both")


def align_here(s):
    """Align pressed on the book's page -> [the log's last line before, when the times were written, the lines since]."""
    import json
    import os
    import time
    from unittest import mock
    import inproc
    d = s.tree / "root/books/english/mini-en"
    (d / "audio").mkdir()
    (d / "audio/a.mp3").write_bytes(b"x")
    (d / "audio/transcript.txt").write_text("x", encoding="utf-8")
    meta = json.loads((d / "book.json").read_text(encoding="utf-8"))
    (d / "book.json").write_text(json.dumps(dict(meta, audio="audio/a.mp3", transcript="audio/transcript.txt")), encoding="utf-8")
    import synclog
    synclog.scan()
    at = [synclog.last_seq()]

    def program(path, args=(), **_kw):
        if path.endswith("timestamp.py"):
            tex = d / "ch1.tex"
            tex.write_text(tex.read_text(encoding="utf-8") + "% @par 1.25\n", encoding="utf-8")
            os.utime(tex, (time.time(), time.time()))
            at.append(time.time())
        return mock.Mock(returncode=0, stdout="", stderr="")
    with mock.patch.object(inproc, "run_python", program):
        r = s.doors.post("/books/english/mini-en/reader/__narration/align", {})
    if not r.json.get("ok"):
        raise AssertionError(r.text[:500])
    synclog.flush()
    return at + [[c["unit"] for c in synclog.changes_since(at[0])]]


@test("Align pressed on a page: the change log is told, and an edit made elsewhere before anybody looks at the shelves stays")
def _(t):
    s, desk = two(t)
    t.eq(desk.do(align_here)[2], ["book:english/mini-en"], "with no look at the shelves, the log there has the new times")
    time.sleep(3)
    edit(s)
    time.sleep(2)
    flush(s)
    s.sync()
    desk.sync()
    s.sync()
    t.eq([[heard(s)[k], desk.do(heard)[k]] for k in ("edit", "times")], [[True, True], [False, False]], "the edit made 3 s later is on both")


def asked(s):
    """The job, asked here and done there, its answer come: what this computer then does -> how it ends, and why."""
    import syncjobs
    import syncpeer
    pid = syncpeer.partners()[0]["id"]
    rec = {"id": "aaaabbbbcccc", "kind": "narration-align", "unit": "book:english/mini-en", "args": {}, "state": "taken", "taken_by": pid, "taken_by_name": "Desk",
           "drops": [], "at": s.asked, "asked_at": s.asked, "reason": "", "title": "", "news": False}
    syncjobs._doc()["asked"][rec["id"]] = rec
    syncjobs._collect(rec, pid, {"state": "done", "outputs": [], "result": {}, "made_from": {"reader": s.aligned}})
    return [rec["state"], rec["reason"]]


def hash_of(s):
    import synclog
    return synclog.get("book:english/mini-en")["hash"]


for name, lost in (("made after the times, before they came: they are not kept", True), ("made after they had come: they are in it", False),
                   ("nowhere: they come with the answer", False), ("of theirs, over the times: it comes with them in it", False)):
    @test("an alignment asked of another computer, and an edit " + name)
    def _(t, name=name, lost=lost):
        s, desk = two(t)
        s.asked = time.time()
        desk.do(times)
        desk.do(refresh)
        s.aligned = desk.do(hash_of)
        time.sleep(3)
        if name.startswith("made after they"):
            s.sync()
        if name.startswith("made"):
            edit(s)
            flush(s)
        elif name.startswith("of theirs"):
            desk.do(edit)
            desk.do(flush)
        time.sleep(3)
        state, why = asked(s)
        t.eq([state, heard(s)["times"]], ["failed", False] if lost else ["done", True], "the job ends so, and so stands the book")
        t.eq(why, "the book was changed after Desk had aligned it, and the newer version is the one kept: the new times are not in it. Align it again" if lost else "", "and says so")
