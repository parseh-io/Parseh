# SPDX-License-Identifier: GPL-3.0-or-later
"""THE BOOKS PAGE'S TOOL STAGES IN THE SERVER'S SCRATCH, NOT THE CHECKOUT'S (a0.8.7, the tests reworked, stage 3).

serve.books_page_write runs lib/make_index.py as a tool -- a second Python, or the app's own process -- and tells it
the shelf (PARSEH_BOOKS_DIR); the tool then set scratch.ROOT to its own checkout, so the readers' meta it keeps
(.cache/reader-meta, lib/make_index.py _reader_meta_folder) went into the checkout even when the server's scratch was a
harness's tree.  Now the server says its scratch folder too (PARSEH_SCRATCH_ROOT), as it says the shelf; a real
install, whose scratch is its own folder, is unchanged.
"""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for p in ("markdown/exlex", "markdown/app", "lib", "youtube/lib", "."):
    sys.path.insert(0, str(ROOT / p))
sys.path.insert(0, str(ROOT / "tests"))
import prepared                                                # noqa: E402


def metas(folder):
    meta = Path(folder) / ".cache" / "reader-meta"
    return sorted(p.name for p in meta.iterdir()) if meta.is_dir() else []


class TheToolsScratch(unittest.TestCase):
    def test_the_reader_meta_goes_where_the_server_stages(self):
        import books
        import scratch
        import serve
        before = metas(ROOT)
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as td:
            shelf = Path(td) / "books"
            built = prepared.fixture_books() / "english" / "mini-en"
            shutil.copytree(built, shelf / "english" / "mini-tool")
            own = Path(td) / "scratch-root"
            own.mkdir()
            with patch.object(books, "BOOKS_DIR", str(shelf)), patch.object(scratch, "ROOT", str(own)):
                r = serve.books_page_write("test")
            self.assertTrue(r["ok"], r)
            self.assertIn("mini-tool", (shelf / "index.html").read_text(encoding="utf-8"))
            self.assertTrue(metas(own), "the tool kept its readers' meta in the server's scratch")
        self.assertEqual(metas(ROOT), before, "nothing new in the checkout's .cache/reader-meta")


if __name__ == "__main__":
    unittest.main()
