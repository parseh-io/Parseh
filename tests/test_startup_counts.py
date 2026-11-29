# SPDX-License-Identifier: GPL-3.0-or-later
"""The fast paths still see a replacement reader and concurrent access during an inventory walk."""
from pathlib import Path
import os
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from synctree import SyncTree
import make_index
import synclog
import syncunits


class ReaderMetadata(unittest.TestCase):
    def test_stops_after_meta_and_keeps_it_across_restart_rebuild_and_removal(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "reader" / "index.html"
            path.parent.mkdir()
            book = SimpleNamespace(reader_html=str(path))
            def write(n):
                path.write_bytes(b"x" * 200000 + ('const META={"subs":%d};' % n).encode() + b"x" * 400000)
            write(12)
            opened = []
            original = open
            def watch(p, *args, **kw):
                f = original(p, *args, **kw)
                if str(p) == str(path):
                    old = f.read
                    def read(size=-1):
                        block = old(size)
                        opened.append(len(block))
                        return block
                    f.read = read
                return f
            with patch("builtins.open", watch):
                self.assertEqual(make_index.stats(book)["subs"], 12)
                self.assertLess(sum(opened), 217000)
                first = list(opened)
                self.assertEqual(make_index.stats(book)["subs"], 12)
                make_index._reader_meta.cache_clear()
                self.assertEqual(make_index.stats(book)["subs"], 12)
                self.assertEqual(opened, first)
                original_ns = path.stat().st_mtime_ns
                write(132)
                os.utime(path, ns=(original_ns, original_ns))
                self.assertEqual(make_index.stats(book)["subs"], 132)
                write(241)
                later_ns = original_ns + 2_000_000_000
                os.utime(path, ns=(later_ns, later_ns))
                self.assertEqual(make_index.stats(book)["subs"], 241)
                path.unlink()
                self.assertEqual(make_index.stats(book), {"built": False})


class Inventory(SyncTree):
    def test_an_early_sync_wakes_the_first_scan_and_waits_for_its_result(self):
        entered, release, completed = threading.Event(), threading.Event(), threading.Event()
        result = []
        def inventory(pause, stop):
            entered.set()
            release.wait(10)
            return ["inventoried"]
        def request():
            result.append(synclog.scan())
            completed.set()
        with patch("syncid.ensure"), patch("synckeep.clean"), patch.object(synclog, "_scan", side_effect=inventory) as walk:
            synclog.start()
            waiter = threading.Thread(target=request)
            waiter.start()
            try:
                self.assertTrue(entered.wait(1), "an explicit sync was held for the headless startup delay")
                self.assertFalse(completed.is_set(), "sync was allowed past a partial inventory")
                self.assertFalse(synclog._FIRST_PAGE.is_set(), "a sync is not the first visible page")
                release.set()
                self.assertTrue(completed.wait(5))
                self.assertEqual(result, [["inventoried"]])
                self.assertEqual(walk.call_count, 1)
            finally:
                release.set()
                waiter.join(10)
                synclog.stop()

    def test_slow_hash_does_not_hold_up_status_and_another_scan_joins_it(self):
        self.w("books/persian/b/book.json", "{}")
        hashing, finish, queried = threading.Event(), threading.Event(), threading.Event()
        real = syncunits.sha256_file
        calls = []
        def slow(path):
            calls.append(path)
            hashing.set()
            if not finish.wait(10):
                raise AssertionError("the status request was blocked by file hashing")
            return real(path)
        with patch.object(syncunits, "sha256_file", slow):
            threads = [threading.Thread(target=synclog.scan) for _ in range(2)]
            threads[0].start()
            try:
                self.assertTrue(hashing.wait(5))
                threads[1].start()
                def status():
                    synclog.rows()
                    queried.set()
                reader = threading.Thread(target=status)
                reader.start()
                self.assertTrue(queried.wait(2))
            finally:
                finish.set()
                for t in threads:
                    if t.ident is not None:
                        t.join(10)
            self.assertEqual(len(calls), len(set(calls)))
            self.assertIsNotNone(synclog.get("book:persian/b"))
