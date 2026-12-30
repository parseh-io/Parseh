#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/glosscorpus.py counting with several processes, as on a person's computer: they give what one gives, a Stop always
ends them, and they start whatever the server's other threads are doing.  A made collection of 20,600 pairs, read by the
stand-in of tests/test_glosscorpus.py, which has the count's own rules on a small one."""
import _sqlite3
import ctypes
import gc
import multiprocessing
import multiprocessing.pool
import os
import shutil
import sqlite3
import threading
import time
import unittest
from multiprocessing.connection import Connection
from multiprocessing.process import BaseProcess
from unittest import mock

import corpus                                                   # noqa: E402
import glosscorpus                                              # noqa: E402
import test_glosscorpus as small                                # noqa: E402

# WHAT THE COUNT'S PROCESSES RUN HERE.  Each is a new Python that loads this file and is asked these by name, so what they
# read of the test they read from the environment: a folder for the flags the processes and the test wait for each other by.
JOBS = glosscorpus._read_rows, glosscorpus._named_rows
FLAGS = "TEST_GLOSSCORPUS_FLAGS"


def flag(name):
    return os.path.join(os.environ[FLAGS], name)


def raised(name, up=True):
    if up:
        open(flag(name), "a").close()
    elif os.path.exists(flag(name)):
        os.unlink(flag(name))


def made_units(code, sentence):
    if "boom" in sentence:
        raise ValueError("a sentence the reader refuses")
    return small.units(code, sentence)


def made_named(code, gloss, text):
    with open(flag("asked"), "a") as f:
        f.write("%d\n" % os.getpid())
    return ["en" + text[2:]]                                  # ka5: en5


def made_job(job, args):
    glosscorpus.units_of, glosscorpus.named_of = made_units, made_named
    sqlite3.connect(":memory:").close()                         # a dictionary is opened, as in every real one
    return JOBS[job](args)


def read_rows(args):
    return made_job(0, args)


def named_rows(args):
    return made_job(1, args)


MINE = []                                       # in a process: its next result is one of those written half


def told():                                     # in a process: the count has told it to end
    end = getattr(glosscorpus, "_ENDING", None)
    return end is not None and end.value


def until(name, secs=2.0):
    end = time.time() + secs
    while time.time() < end and not told() and not (name and os.path.exists(flag(name))):
        time.sleep(0.01)


def halves(self, buf, *a):
    whole = Connection._whole
    if MINE:
        MINE.clear()
        whole(self, buf[:len(buf) // 2])
        raised("middle")
        until(None, 3.0)
        time.sleep(0.1)
        raised("middle", False)
        buf = buf[len(buf) // 2:]
    whole(self, buf)


def late_job(job, args):
    if not hasattr(Connection, "_whole"):
        Connection._whole, Connection._send = Connection._send, halves
    if args[2][0][0] != "p:1" and "ka0" not in args[2] and not told():      # not the first chunk, the first words
        MINE.append(1)
        until("ending")
    return made_job(job, args)


def late_read_rows(args):
    return late_job(0, args)


def late_named_rows(args):
    return late_job(1, args)


class LargeCollection(small.Base):
    """What only a large collection reaches, on one made here: more chunks than there are processes, the words asked of
    the dictionaries in processes too (2,000 of them), the aligner's second block and the second look at the cancel
    while counting (20,000 pairs).  tests/glosscount_page.mjs counts a small part of a real collection."""
    WORDS, PAIRS = 2400, 20600

    def setUp(self):
        super().setUp()
        c = corpus.create(os.path.join(self.cdir, "fa-en.db"))
        # each word in 17 sentences or so, with another neighbour each time, so that the aligner tells them apart
        rows = [(n + 1, "ka%d ka%d." % (n % self.WORDS, (n * 7 + n // self.WORDS) % self.WORDS),
                 "en%d en%d." % (n % self.WORDS, (n * 7 + n // self.WORDS) % self.WORDS)) for n in range(self.PAIRS)]
        rows[10] = (11, "boom ka1.", "en1.")                    # the reader refuses it
        rows[20] = (21, "ka1 " * 61, "en1.")                    # a paragraph, not a sentence
        c.executemany("INSERT INTO pair (id, src, dst) VALUES (?, ?, ?)", rows)
        c.commit()
        c.close()
        glosscorpus.CHUNK = 1000                                # 21 chunks

        glosscorpus.units_of, glosscorpus.named_of, glosscorpus.PHRASES = made_units, made_named, False
        flags = mock.patch.dict(os.environ, {FLAGS: os.path.join(self.tmp, "flags")})
        flags.start()
        self.addCleanup(flags.stop)
        os.mkdir(os.environ[FLAGS])
        self.jobs(read_rows, named_rows)
        self.addCleanup(self.jobs, *JOBS)

    @staticmethod
    def jobs(read, named):
        glosscorpus._read_rows, glosscorpus._named_rows = read, named

    def counted(self, why, **kw):
        """A count of three processes that must end: red, and its processes ended, when it has not after half a minute."""
        got = []
        t = threading.Thread(daemon=True, target=lambda: got.append(glosscorpus.compile("fa", "en", workers=3, **kw)))
        t.start()
        t.join(30)
        if t.is_alive():                        # the pool puts another in the place of one that ends: told to stop that first
            for pool in [o for o in gc.get_objects() if type(o) is multiprocessing.pool.Pool]:
                pool._worker_handler._state = multiprocessing.pool.TERMINATE
                pool._worker_handler.join(5)
            for p in multiprocessing.active_children():
                p.kill()
                p.join(5)
            self.fail(why)
        self.assertEqual(multiprocessing.active_children(), [])
        return got[0]

    def rows(self):
        c = sqlite3.connect(glosscorpus.path_for("fa", "en"))
        try:
            tables = sorted(r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'") if r[0] != "meta")
            return {t: sorted(map(repr, c.execute("SELECT * FROM %s" % t))) for t in tables}
        finally:
            c.close()

    def test_many_processes_stopped_and_resumed_count_as_one_does(self):
        alone = glosscorpus.compile("fa", "en", workers=1)
        self.assertEqual((alone["state"], alone["pairs"]), ("done", self.PAIRS - 2))    # those two left out, no more
        want = self.rows()
        self.assertEqual([x[0] for x in glosscorpus.counts("fa", "en", "ka5")][:1], ["en5"])
        raised("asked", False)
        shutil.rmtree(glosscorpus._work_dir("fa", "en"), ignore_errors=True)       # read again, from nothing
        said = []
        got = glosscorpus.compile("fa", "en", workers=3, force=True, say=lambda *a: said.append(a),
                                  cancel=lambda: ("reading", 5, 21) in said)
        self.assertEqual(got["state"], "stopped")
        self.assertEqual(said[-1], ("reading", 5, 21))          # heard between two chunks, others still to be read
        said = []
        got = glosscorpus.compile("fa", "en", workers=3, force=True, say=lambda *a: said.append(a))
        self.assertEqual((got["state"], got["resumed"], got["pairs"]), ("done", 5, self.PAIRS - 2))
        self.assertIn(("counting", 20000, self.PAIRS - 2), said)
        with open(flag("asked")) as f:
            pids = set(f.read().split())
        self.assertGreater(len(pids), 1)                        # the dictionaries were asked in processes
        self.assertNotIn(str(os.getpid()), pids)
        self.assertEqual(self.rows(), want)

    def stops(self, inside, job):
        """A count of three processes, stopped once `inside` (a step, done) is said, where the others' `job` ends just
        as the count ends them: each result is written half, and the rest a moment after.  One of a0.8.7's stops in some
        hundreds fell there: the process was ended in that moment, and the count waited for the rest for ever, its row
        at "Stopping"."""
        look, end = Connection._poll, BaseProcess.terminate

        def ended(self):
            raised("ending")
            until("middle")
            end(self)

        def looked(self, timeout):
            if "_handle_results" in threading.current_thread().name:      # the pool's own last look for a result
                until("ending", 0.5)
                if os.path.exists(flag("ending")):
                    end_of = time.time() + 2
                    while os.path.exists(flag("middle")) is False and time.time() < end_of:
                        time.sleep(0.01)
            return look(self, timeout)
        said = []
        self.jobs(*(late_read_rows, named_rows) if job == 0 else (read_rows, late_named_rows))
        with mock.patch.object(Connection, "_poll", looked), mock.patch.object(BaseProcess, "terminate", ended):
            got = self.counted("stopped at %s %d, the count never ends" % inside,
                               say=lambda step, done, total: said.append((step, done)), cancel=lambda: inside in said)
        self.assertEqual((got["state"], said[-1]), ("stopped", inside))

    @unittest.skipIf(os.name == "nt", "its processes write to a pipe of another kind")
    def test_a_stop_while_another_process_writes_what_it_read_ends(self):
        self.stops(("reading", 1), 0)
        self.assertEqual(sorted(os.listdir(glosscorpus._work_dir("fa", "en"))), ["read-00000.pkl", "stamp"])

    @unittest.skipIf(os.name == "nt", "its processes write to a pipe of another kind")
    def test_a_stop_while_another_process_writes_what_the_dictionaries_say_ends(self):
        self.stops(("naming", 200), 1)

    def in_a_dictionary(self, since):
        """The count, while another thread of the server is in a dictionary, as the page's asking its row puts one there
        again and again.  A process forked while such a thread held SQLite's lock had it held for ever, and the count
        stood still (a0.8.7: about 1 in 9 beside the page).  So here the lock is held at each fork, if there is one, from
        the moment the count says `since`."""
        lib = ctypes.CDLL(_sqlite3.__file__)
        lib.sqlite3_mutex_alloc.restype = ctypes.c_void_p
        for f in (lib.sqlite3_mutex_enter, lib.sqlite3_mutex_leave):
            f.argtypes = [ctypes.c_void_p]
        lock = lib.sqlite3_mutex_alloc(3)                       # SQLITE_MUTEX_STATIC_MEM: every allocation takes it
        fork, here, said = os.fork, os.getpid(), []

        def forked():
            if since not in said:
                return fork()
            lib.sqlite3_mutex_enter(lock)
            try:
                return fork()                                   # in the child: still held, by nobody there
            finally:
                if os.getpid() == here:
                    lib.sqlite3_mutex_leave(lock)
        with mock.patch.object(os, "fork", forked):
            got = self.counted("the processes started at %r never answer" % since, say=lambda step, *_a: said.append(step))
        self.assertEqual((got["state"], got["pairs"]), ("done", self.PAIRS - 2))

    @unittest.skipIf(os.name == "nt", "no process is forked there")
    def test_the_processes_that_read_start_while_another_thread_is_in_a_dictionary(self):
        self.in_a_dictionary("reading")

    @unittest.skipIf(os.name == "nt", "no process is forked there")
    def test_the_processes_that_ask_start_while_another_thread_is_in_a_dictionary(self):
        self.in_a_dictionary("naming")

    @unittest.skipIf(glosscorpus._np() is None, "numpy is not here: the aligner has no blocks without it")
    def test_the_aligner_in_blocks_links_as_in_one(self):
        np = glosscorpus._np()
        seen = []

        One = glosscorpus._Side

        class Side(One):
            def __init__(self, np, A, Aoff, B, Boff, nA, nB):
                super().__init__(np, A, Aoff, B, Boff, nA, nB)
                seen.append(len(self.chunks))
                whole = One(np, A, Aoff, B, Boff, nA, nB, chunk_pairs=10 ** 9)
                whole.train()
                self.whole = whole

            def best(self):
                got = super().best()
                np.testing.assert_allclose(self.t, self.whole.t)
                np.testing.assert_array_equal(got, self.whole.best())
                return got
        glosscorpus._Side = Side
        try:
            self.assertEqual(glosscorpus.compile("fa", "en", workers=1)["state"], "done")
        finally:
            glosscorpus._Side = One
        self.assertEqual(seen, [2, 2])                          # each direction, in two blocks


if __name__ == "__main__":
    unittest.main()
