# SPDX-License-Identifier: GPL-3.0-or-later
"""The fast paths still see a replacement reader and concurrent access during an inventory walk."""
from pathlib import Path
import os
import shutil
import zipfile
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from synctree import SyncTree
import make_index
import scratch
import synclog
import syncunits


class ReaderMetadata(unittest.TestCase):
    def test_stops_after_meta_and_keeps_it_across_restart_rebuild_and_removal(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "books" / "english" / "test" / "reader" / "index.html"
            path.parent.mkdir(parents=True)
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
            with patch.object(scratch, "ROOT", d), patch("builtins.open", watch):
                self.assertEqual(make_index.stats(book)["subs"], 12)
                self.assertEqual(list(path.parent.parent.iterdir()), [path.parent])
                self.assertEqual(len(list((Path(d) / ".cache" / "reader-meta").glob("*.json"))), 1)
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
                # Replacing the whole file can preserve both size and mtime.
                other = path.with_suffix(".new")
                other.write_bytes(path.read_bytes().replace(b'"subs":241', b'"subs":315'))
                os.utime(other, ns=(later_ns, later_ns))
                os.replace(other, path)
                self.assertEqual(make_index.stats(book)["subs"], 315)
                make_index._reader_meta.cache_clear()
                with patch.object(scratch, "root", return_value=str(path)):
                    self.assertEqual(make_index.stats(book)["subs"], 315, "an unwritable cache still permits reading")
                path.unlink()
                self.assertEqual(make_index.stats(book), {"built": False})


    def test_large_reader_cache_is_outside_the_book_bundle_and_sync_inventory(self):
        import io
        import bundle
        import shelf
        with tempfile.TemporaryDirectory() as d, patch.object(scratch, "ROOT", d):
            book = Path(d) / "books" / "english" / "mini-en"
            fixture = Path(__file__).parent / "fixtures" / "books" / "english" / "mini-en"
            shutil.copytree(fixture, book)
            path = book / "reader" / "index.html"
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b'const META={"subs":1};' + b' ' * 100000)
            before = sorted(p.relative_to(book) for p in book.rglob("*"))
            self.assertEqual(make_index.stats(SimpleNamespace(reader_html=str(path)))["subs"], 1)
            self.assertEqual(sorted(p.relative_to(book) for p in book.rglob("*")), before)
            data, _ = bundle.pack_book(str(book))
            with zipfile.ZipFile(io.BytesIO(data)) as packed:
                self.assertTrue(any(n.endswith("/book.json") for n in packed.namelist()))
                self.assertFalse(any("reader-meta" in n for n in packed.namelist()))
            archive, _ = shelf.pack("book", root=d)
            with zipfile.ZipFile(archive) as packed:
                entries = [n for n in packed.namelist() if n.endswith(".zip")]
                self.assertEqual(len(entries), 1)
                with zipfile.ZipFile(io.BytesIO(packed.read(entries[0]))) as nested:
                    self.assertTrue(any(n.endswith("/book.json") for n in nested.namelist()))
                    self.assertFalse(any("reader-meta" in n for n in nested.namelist()))
            files = syncunits._files_under(str(book), "book")
            self.assertIn("book.json", files)
            self.assertFalse(any("reader-meta" in n for n in files))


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
