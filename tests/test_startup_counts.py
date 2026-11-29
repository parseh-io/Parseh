# SPDX-License-Identifier: GPL-3.0-or-later
"""The fast paths still see a replacement reader and concurrent access during an inventory walk."""
from pathlib import Path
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
                write(132)
                self.assertEqual(make_index.stats(book)["subs"], 132)
                path.unlink()
                self.assertEqual(make_index.stats(book), {"built": False})


class Inventory(SyncTree):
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
