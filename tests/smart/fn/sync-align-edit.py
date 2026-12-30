# SPDX-License-Identifier: GPL-3.0-or-later
"""AN EDIT MADE HERE WHILE THE COMPUTER THAT ALIGNS THE BOOK IS STILL MAKING ITS READER (lib/syncjobs.py _run_align, docs/sync.md "the newest
wins"): two computers (partner.py), the real job thread and the real runner over there.  Its two programs are stood in for: lib/timestamp.py
writes the times and tells the change log nothing, lib/tex2html.py takes six seconds."""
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


def two(t):
    s = t.stand(book)
    desk = s.partner("Desk")
    s.sync()
    desk.sync()
    s.sync()
    return s, desk


@test("an edit made here while the reader of a lent alignment is being made there")
def _(t):
    s, desk = two(t)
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
