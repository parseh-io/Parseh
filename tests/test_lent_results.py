#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A LENT JOB BRINGS BACK TO A BOOK EDITED MEANWHILE (a0.8.8; lib/syncjobs.py `_write_outputs`).

    python3 -m unittest tests.test_lent_results

A book is sent to another computer to be built or aligned, a chunk of it is edited on the page here, and only then the
job ends.  The reader that comes back was made before the edit: put in place, it took the edit off the page though not
out of the .tex.  Two real installs, paired; the readers are lib/tex2html.py's own, the PDF and the times stood in for
(tests/sync_harness.py "real_reader").  B asks, A works.  At every end B's reader shows what B's .tex says, and what
B's record says a build was made from is what it was made from.
"""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
import syncbuilds  # noqa: E402
import syncunits  # noqa: E402
import texwrite  # noqa: E402
from test_sync_end_to_end import ask  # noqa: E402
from test_sync_jobs_end_to_end import switches, until  # noqa: E402
from test_sync_pairing import Install  # noqa: E402

PARSEH_TIER = "full"
BOOK = "/books/italian/mini-it"
TIME = "% @par 1.25"


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp(prefix="lent-results-")
        cls.addClassCleanup(shutil.rmtree, cls.base, True)
        cls.gate = os.path.join(cls.base, "hold")
        fake = {"deadline": 60, "caps_ttl": 1, "timeout": 4, "real_reader": True, "hold_build": cls.gate}
        cls.can = {"SYNC_JOBS_FAKE": json.dumps(dict(fake, caps={"latex": True, "reader": True}))}
        cls.A = Install(cls.base, "A", env=cls.can)
        cls.addClassCleanup(lambda: cls.A.stop())
        cls.B = Install(cls.base, "B", env={"SYNC_JOBS_FAKE": json.dumps(dict(fake, caps={"latex": False, "reader": True}))})
        cls.addClassCleanup(cls.B.stop)
        cls.A.wait()
        cls.B.wait()
        st, offer = cls.A.dev("pair-start")
        assert st == 200, offer
        st, out = cls.B.dev("pair-enter", {"code": offer["said"], "address": "127.0.0.1:%d" % cls.A.port,
                                           "fingerprint": offer["fingerprint"]})
        assert st == 200, out
        cls.A_id = out["partner"]["id"]
        switches(cls.B, send=True)
        switches(cls.A, send=False, accept=True)
        cls.book = Path(cls.B.tree) / "root" / "books" / "italian" / "mini-it"
        shutil.copytree(HERE / "fixtures" / "books" / "italian" / "mini-it", cls.book,
                        ignore=shutil.ignore_patterns("reader", ".*"))
        # a narration the page's Align can be pressed on: nothing here listens to it
        (cls.book / "audio").mkdir()
        (cls.book / "audio" / "a.mp3").write_bytes(b"x")
        (cls.book / "audio" / "transcript.txt").write_text("x")
        meta = json.loads((cls.book / "book.json").read_text(encoding="utf-8"))
        meta.update(audio="audio/a.mp3", transcript="audio/transcript.txt")
        (cls.book / "book.json").write_text(json.dumps(meta), encoding="utf-8")

    def edit(self, word):
        st, out = ask(self.B, "POST", BOOK + "/reader/__edit/chunk", {"index": 0, "fields": {"en": word}})
        self.assertEqual((st, out.get("reader", {}).get("ok")), (200, True), out)

    def lend(self, door, body, *holds):
        for f in Path(self.base).glob("hold*"):
            f.unlink()
        for end in ("",) + holds:
            self.hold(end)
        st, out = ask(self.B, "POST", BOOK + door, dict(body, send_to=self.A_id))
        self.assertEqual(st, 202, out)
        self.jid = out["job"]["id"]
        until("A holds what it made", lambda: os.path.exists(self.gate + ".held"))

    def hold(self, end=""):
        open(self.gate + end, "w").close()

    def go(self, end=""):
        os.remove(self.gate + end)

    def back(self, wait=30):
        """What is held is let go, and what A made is here."""
        if os.path.exists(self.gate):
            self.go()

        def ended():
            st, j = ask(self.B, "GET", "/__jobs/state?id=" + self.jid)
            return j["state"] not in ("waiting", "taken") and j
        self.assertEqual(until("the job over", ended, wait=wait)["state"], "done")
        until("nothing of it kept on A", lambda: not self.kept())

    def kept(self):
        """The files A keeps for this job."""
        return [p for p in (Path(self.A.tree) / "config" / "sync" / "jobs" / self.jid).rglob("*") if p.is_file()]

    def page(self):
        return "".join(p.read_text(encoding="utf-8") for p in sorted((self.book / "reader").glob("*.html")))

    def tex(self):
        return (self.book / "ch1.tex").read_text(encoding="utf-8")

    def made(self):
        """(what B's record says each part was made from, B's text now)"""
        was = syncunits.SHELVES["books"]
        syncunits.SHELVES["books"] = str(self.book.parent.parent)
        try:
            u = next(x for x in syncunits.units_for(str(self.book)) if x.kind == "book")
            return ({k: v.get("source") for k, v in syncbuilds.read_record(u).items()},
                    syncunits.snapshot(u, syncunits.sha256_file)["hash"])
        finally:
            syncunits.SHELVES["books"] = was

    def test_1_a_book_nobody_edits_gets_the_reader_and_the_pdf(self):
        self.edit("glossa-uno")
        self.lend("/__build", {"what": "pdf"})
        self.back()
        self.assertIn("glossa-uno", self.page())
        self.assertIn(self.A_id.encode(), (self.book / "main.pdf").read_bytes())
        made, now = self.made()
        self.assertEqual(made, {"reader": now, "pdf": now})

    def test_2_a_build_does_not_take_an_edit_off_the_page(self):
        self.edit("glossa-due")
        self.lend("/__build", {"what": "pdf"})
        _, sent = self.made()
        self.edit("glossa-tre")
        self.back()
        self.assertIn("glossa-tre", self.tex())
        self.assertIn("glossa-tre", self.page())
        self.assertNotIn("glossa-due", self.page())
        made, now = self.made()
        self.assertEqual(made, {"reader": now, "pdf": sent}, "the PDF is of the text that was sent, and says so")

    def test_3_an_alignment_over_before_the_edit(self):
        self.edit("glossa-quattro")
        self.lend("/__narration/align", {})
        self.edit("glossa-cinque")
        self.back()
        self.same("cinque")

    def test_4_an_alignment_that_ends_with_the_edit_there(self):
        self.edit("glossa-sei")
        self.lend("/__narration/align", {}, ".late")
        self.edit("glossa-sette")
        self.on_A("ch1.tex", "glossa-sette")
        times = self.tex().count(TIME)
        self.back()
        self.assertEqual(self.tex().count(TIME), times + 1, "the new times are on the edited text")
        self.same("sette")

    def test_5_an_alignment_that_ends_before_the_edit_is_there(self):
        self.edit("glossa-otto")
        self.lend("/__narration/align", {}, ".late")
        self.edit("glossa-nove")
        self.back()
        self.same()

    def test_6_an_edit_that_reaches_the_other_computer_before_its_files_are_fetched(self):
        """Sync put the edit's own reader over the one A had made and named: B was given other files than it was told
        of, at every look, and the job was never over."""
        self.edit("glossa-dieci")
        self.lend("/__build", {"what": "pdf"}, ".fetch")
        self.go()
        until("B about to fetch", lambda: os.path.exists(self.gate + ".fetch.at"))
        self.edit("glossa-undici")
        self.on_A("reader/index.html", "glossa-undici")
        self.go(".fetch")
        self.back()
        self.assertIn(self.A_id.encode(), (self.book / "main.pdf").read_bytes())
        self.same("undici")

    def test_7_killed_with_its_files_ready_and_nothing_said(self):
        """A is killed between keeping what it made and saying so: nothing of it is left, and the job is done anew."""
        self.edit("glossa-dodici")
        self.lend("/__build", {"what": "pdf"}, ".keep")
        self.go()
        until("the files kept", lambda: os.path.exists(self.gate + ".keep.at"))
        self.assertEqual({p.name for p in self.kept()}, {"index.html", "main.pdf"})
        self.hold()                             # the job offered again is held before it makes anything ready
        self.A.proc.kill()
        self.A.proc.wait()
        port = self.A.port
        self.A.stop()
        type(self).A = Install(self.base, "A", env=self.can, port=port)
        self.A.wait()
        until("nothing of it kept on A", lambda: not self.kept())
        self.go(".keep")
        self.back(90)
        self.assertIn("glossa-dodici", self.page())

    def on_A(self, name, word):
        there = Path(self.A.tree) / "root" / "books" / "italian" / "mini-it" / name
        until("the edit on A", lambda: word in there.read_text(encoding="utf-8"))

    def same(self, word=None):
        """The page is of the text as it is here now, whichever of two texts sync kept (docs/sync.md: the newest)."""
        words = ("quattro", "cinque", "sei", "sette", "otto", "nove", "undici")
        there = [w for w in words if "glossa-" + w in self.tex()]
        if word:
            self.assertEqual(there, [word])
        self.assertEqual([w for w in words if "glossa-" + w in self.page()], there)
        made, now = self.made()
        self.assertEqual(made["reader"], now)
        self.assertNotEqual(made["pdf"], now, "no PDF was made of it")


if __name__ == "__main__":
    unittest.main()
