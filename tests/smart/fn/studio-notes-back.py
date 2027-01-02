# SPDX-License-Identifier: GPL-3.0-or-later
"""THE NOTES OF A BOOK OR A VIDEO THAT COME BACK WITH IT, from before documents linked by name (store.migrate_after_import): three
notes all called "A note", the last with a link to the second by its number.  Opened, they are put right once; brought back as
they were over notes opened already, they are put right again, whichever way they come."""
import os
import re
import shutil
from pathlib import Path
from unittest import mock

from fn import test

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"


def into(root):
    """A bundle goes into this shelf: the one it would go into by itself was fixed when bundle.py was read."""
    import bundle
    install, inspect = bundle.install, bundle.inspect
    return mock.patch.multiple(bundle, install=lambda data, replace=False, root=str(root), as_name=None, **kw: install(data, replace, root, as_name, **kw),
                               inspect=lambda data, root=str(root): inspect(data, root))


def here(t):
    """The door, on a shelf with one book and one video."""
    root = t.tmp / "root"
    shutil.copytree(FIXTURES / "books/english/mini-en", root / "books/english/mini-en", ignore=shutil.ignore_patterns("reader"))
    shutil.copytree(FIXTURES / "videos/persian/fA6bK2mQ8sT", root / "youtube/videos/persian/fA6bK2mQ8sT")
    d = t.door()
    return d, root


def old_notes(d, content, target):
    notes, store = d.serve.studio.notes, d.serve.studio.store
    with notes.library(content):
        made = [notes.create(content, "after", "sub", "1.%d-x" % n, target) for n in range(3)]
        for n, meta in enumerate(made):
            at = store.doc_dir(meta["id"])
            text = re.sub(r"(?m)^title: .*$", "title: A note", (at / "source.md").read_text("utf-8"))
            (at / "source.md").write_text(text + ("See [another](doc:%s).\n" % made[1]["uid"] if n == 2 else ""), encoding="utf-8")
            store._write_meta(at, dict(store._read_meta(at), title="A note", created="2020-01-0%dT00:00:00" % (n + 1)))
    return made[2]["id"]


@test("notes brought back over notes already opened")
def _(t):
    import bundle
    import shelf
    import ytpages
    d, root = here(t)
    book, video = root / "books/english/mini-en", root / "youtube/videos/persian/fA6bK2mQ8sT"

    def packed(kind):
        path, _name = shelf.pack(kind, root=str(root))
        with open(path, "rb") as f:
            data = f.read()
        os.unlink(path)
        return data
    for what, content, target, at, pack, to in (
            ("a book brought back", book, "en", "/books/english/mini-en/notes", lambda: bundle.pack_book(str(book))[0], "/books/__upload?replace=1"),
            ("a video brought back", video, "fa", ytpages.BASE + "/v/fA6bK2mQ8sT/notes", lambda: bundle.pack_video(str(video))[0], ytpages.BASE + "/api/upload?replace=1"),
            ("the books put back from a backup", book, "en", "/books/english/mini-en/notes", lambda: packed("book"), "/books/__restore?replace=1"),
            ("the videos put back from a backup", video, "fa", ytpages.BASE + "/v/fA6bK2mQ8sT/notes", lambda: packed("video"), ytpages.BASE + "/api/restore?replace=1")):
        shutil.rmtree(content / "markdown", ignore_errors=True)
        last = old_notes(d, content, target)
        data = pack()

        def seen():
            titles = sorted(n["title"] for n in d.get(at + "/api/docs").json["docs"])
            return titles, re.search(r"See \[another\]\(doc:([^)]*)\)", d.get("%s/api/docs/%s" % (at, last)).json["markdown"]).group(1)
        right = (["A note", "A note 2", "A note 3"], "A note 2")
        d.serve.studio.store._MIGRATED.clear()                         # as Parseh just started: nothing opened yet
        t.eq(seen(), right, what + ": opened first, each note has a name of its own, and the link goes by name")
        with into(root), mock.patch.object(d.serve.Handler, "_write_library", lambda self: {"ok": True}):
            r = d.post(to, data, headers={"Content-Type": "application/zip"})
        t.ok(r.status in (200, 201), what + ": it is taken", r.body[:300])
        t.eq(seen(), right, what + ": and the notes that came with it are put right too")


@test("a book with no notes, brought back")
def _(t):
    import bundle
    d, root = here(t)
    book = root / "books/english/mini-en"
    data = bundle.pack_book(str(book))[0]
    with into(root), mock.patch.object(d.serve.Handler, "_write_library", lambda self: {"ok": True}):
        r = d.post("/books/__upload?replace=1", data, headers={"Content-Type": "application/zip"})
    t.eq([r.status, (book / "markdown").exists()], [200, False], "is given no folder for notes")
