#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A COMPUTER KEEPS OF A JOB LENT TO IT GOES WHEN THE JOB GOES (a0.8.8; lib/syncjobs.py `_keep`).

    python3 -m unittest tests.test_lent_copies

The reader and the PDF are kept beside the job until its asker has them.  Every way a job ends, in one process
(tests/syncfake.py); between two servers, one of them killed: tests/test_lent_results.py.  B asks, A works.
"""
import os
import time
import unittest
from unittest import mock

import syncbuilds
import syncjobs as J
import test_sync_jobs as S


class Copies(S.Jobs):
    def setUp(self):
        super().setUp()
        S.book(self.B)
        self.switch(self.B, send=True)
        self.switch(self.A, accept=True)
        self.jid = self.ask_build()

    def kept(self):
        with self.on(self.A):
            return sorted(f for _h, _d, files in os.walk(J._files_dir(self.jid)) for f in files)

    def made(self):
        """A has the job done and its files kept; B has not heard."""
        with mock.patch.object(J, "_collect", lambda *a: None):
            self.step(self.B, 2)
        self.assertEqual(self.kept(), ["index.html", "storia.pdf"])

    def over(self, state):
        self.assertEqual(self.state(self.B, self.jid)["state"], state)
        self.assertEqual(self.kept(), [])

    def test_fetched(self):
        self.made()
        self.step(self.B, 2)                    # its files, then the word that they are here
        self.over("done")
        self.assertTrue(self.B.read("books/italian/storia/storia.pdf").startswith(b"%PDF-1.5 built on A"))

    def test_the_reader_is_linked_and_the_pdf_is_its_own(self):
        self.made()
        with self.on(self.A):
            d, k = self.A.p("books/italian/storia"), J._made(self.jid)
            self.assertTrue(os.path.samefile(d + "/reader/index.html", k + "/reader/index.html"))
            self.assertFalse(os.path.samefile(d + "/storia.pdf", k + "/storia.pdf"))

    def test_a_disk_without_links(self):
        with mock.patch.object(os, "link", side_effect=OSError(18, "Invalid cross-device link")):
            self.made()
        self.step(self.B, 2)                    # its files, then the word that they are here
        self.over("done")

    def test_failed_as_they_are_kept(self):
        with mock.patch.object(J, "_sha", side_effect=OSError(5, "Input/output error")):
            self.step(self.B)
            self.assertEqual(self.kept(), [], "before B has heard")
        self.step(self.B, 2)
        self.over("failed")

    def test_cancelled_by_its_asker_as_they_are_kept(self):
        real = J._keep

        def keep(rec, files):
            got = real(rec, files)
            J._doc()["doing"].pop(rec["id"])            # what the asker's cancel does here (op_drop), at this moment
            rec.update(state="cancelled")
            return got
        with mock.patch.object(J, "_keep", keep):
            self.step(self.B)
        self.assertEqual(self.kept(), [])

    def test_cancelled_by_its_asker_once_done(self):
        self.made()
        with self.on(self.B):
            J.cancel(self.jid)
        self.step(self.B)
        self.over("cancelled")

    def test_cancelled_here_once_done(self):
        self.made()
        with self.on(self.A):
            J.cancel(self.jid)
        with mock.patch.object(J, "_place", lambda rec: None):          # not offered to A again: it would make them anew
            self.step(self.B, 2)
        self.over("waiting")

    def test_given_back(self):
        self.made()
        with self.on(self.B):
            J._give_back(J._doc()["asked"][self.jid], "a test")
        with mock.patch.object(J, "_place", lambda rec: None):
            self.step(self.B)
        self.over("waiting")

    def test_a_restart_between_keeping_them_and_saying_so(self):
        class Killed(BaseException):
            pass
        with mock.patch.object(J, "_sha", side_effect=Killed), self.assertRaises(Killed):
            self.step(self.B)
        self.assertEqual(self.kept(), ["index.html", "storia.pdf"])
        J.forget()
        with self.on(self.A):
            J.jobs()
        self.assertEqual(self.kept(), [])

    def test_a_restart_once_done_keeps_them_for_the_asker(self):
        self.made()
        J.forget()
        self.assertEqual(self.kept(), ["index.html", "storia.pdf"])
        self.step(self.B, 2)
        self.over("done")

    def test_an_asker_never_heard_of_again(self):
        self.made()
        with self.on(self.A):
            old = time.time() - J.KEEP_DONE - 60
            J._doc()["doing"][self.jid]["at"] = old
            os.utime(J._files_dir(self.jid), (old, old))
            J.step()
        self.assertEqual(self.kept(), [])

    def test_they_are_no_part_of_a_book_nor_of_what_travels(self):
        self.made()
        with self.on(self.A):
            kept = os.path.realpath(J._made(self.jid))
            self.assertTrue(kept.startswith(os.path.realpath(J.synclog.home()) + os.sep))
            self.assertNotIn(os.path.realpath(self.A.p("books")) + os.sep, kept)
            self.assertFalse(J.syncunits.units_for(os.path.join(kept, "storia.pdf")))
            self.assertNotIn("sync", " ".join(__import__("configbackup").NAMES))
            self.assertNotIn(kept, str(syncbuilds.rows()))


if __name__ == "__main__":
    unittest.main()
