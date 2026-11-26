# SPDX-License-Identifier: GPL-3.0-or-later
"""A partner forgotten takes its exchange tables with it (a0.7.1, fix A).

    flock ~/.cache/parseh-suite.lock python3 -m unittest tests/test_sync_forget.py

syncpeer.remove (the Devices page's Remove, and Settings' on a device) and
syncpeer.new_identity (a copy of another install) used to leave behind what the
exchange knew of the partner: what it agreed to, what it holds ("on <partner>"),
its last run, its half-sent uploads, and the builds it was seen to have.  A
partner paired again later would have looked as if it still held them.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import prefs            # noqa: E402
import syncbuilds       # noqa: E402
import syncexchange     # noqa: E402
import synclog          # noqa: E402
import syncpeer         # noqa: E402

GONE, KEPT = "a" * 16, "b" * 16


class ForgetPartner(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="sync-forget-")
        self.was = (prefs.STORE, synclog.HOME, syncpeer.STORE)
        prefs.STORE = os.path.join(self.tmp, "config", "prefs.json")
        synclog.HOME = os.path.join(self.tmp, "config", "sync")
        syncpeer.STORE = os.path.join(self.tmp, "config", "peers.json")
        os.makedirs(synclog.HOME)
        for pid in (GONE, KEPT):
            syncpeer._keep({"id": pid, "name": "Computer " + pid[0], "fingerprint": "x"})
        db = syncexchange._db()
        for pid in (GONE, KEPT):
            db.execute("INSERT INTO agreed VALUES (?,?,?,?)", ("book:en/b1", pid, "h", 1.0))
            db.execute("INSERT INTO elsewhere VALUES (?,?,?,?)", ("book:en/b1", pid, "h", 1.0))
            db.execute("INSERT INTO elsewhere_info VALUES (?,?,?)", ("book:en/b1", pid, "{}"))
            db.execute("INSERT INTO runs VALUES (?,?)", (pid, json.dumps({"at": 1, "complete": True})))
            db.execute("INSERT INTO pending VALUES (?,?,?,?,?,?)", ("doc:en/d", pid, "both", "{}", "{}", 1.0))
            os.makedirs(os.path.join(synclog.HOME, "uploads", pid))
            with open(os.path.join(synclog.HOME, "uploads", pid, "x.part"), "w") as fh:
                fh.write("half")
            syncbuilds._note_seen(pid, {"book:en/b1": {"pdf": {"source": "s"}}}, True)

    def tearDown(self):
        syncexchange.close()
        syncbuilds._SEEN.clear()
        prefs.STORE, synclog.HOME, syncpeer.STORE = self.was
        shutil.rmtree(self.tmp, ignore_errors=True)

    def rows(self, pid):
        db = syncexchange._db()
        return {t: db.execute("SELECT COUNT(*) FROM %s WHERE partner=?" % t, (pid,)).fetchone()[0]
                for t in ("agreed", "elsewhere", "elsewhere_info", "runs", "pending")}

    def seen_on_disk(self):
        with open(syncbuilds._seen_path(), encoding="utf-8") as fh:
            return set(json.load(fh))

    def test_remove_forgets_the_exchange_of_that_partner_only(self):
        self.assertTrue(syncpeer.remove(GONE))
        self.assertEqual(self.rows(GONE), {"agreed": 0, "elsewhere": 0, "elsewhere_info": 0, "runs": 0,
                                           "pending": 1})     # a conflict waiting can still be chosen
        self.assertEqual(self.rows(KEPT), {"agreed": 1, "elsewhere": 1, "elsewhere_info": 1, "runs": 1,
                                           "pending": 1})
        self.assertFalse(os.path.exists(os.path.join(synclog.HOME, "uploads", GONE)))
        self.assertTrue(os.path.exists(os.path.join(synclog.HOME, "uploads", KEPT, "x.part")))
        self.assertNotIn(GONE, syncexchange.status()["partners"])
        self.assertIn(KEPT, syncexchange.status()["partners"])
        self.assertEqual(self.seen_on_disk(), {KEPT})
        syncbuilds._SEEN.clear()                       # a restart reads it from disk
        self.assertNotIn(GONE, syncbuilds._seen())

    def test_remove_telling_forgets_too(self):
        syncpeer.removed_by(GONE, "Computer a")        # it removed us: not told again, removed here
        out = syncpeer.remove_telling(GONE)
        self.assertTrue(out["removed"])
        self.assertEqual(self.rows(GONE)["elsewhere"], 0)

    def test_new_identity_forgets_every_partner(self):
        syncpeer.new_identity()
        for pid in (GONE, KEPT):
            r = self.rows(pid)
            self.assertEqual((r["agreed"], r["elsewhere"], r["runs"]), (0, 0, 0), pid)
        self.assertEqual(self.seen_on_disk(), set())

    def test_removing_an_unknown_partner_touches_nothing(self):
        self.assertFalse(syncpeer.remove("c" * 16))
        self.assertEqual(self.rows(GONE)["elsewhere"], 1)


if __name__ == "__main__":
    unittest.main()
