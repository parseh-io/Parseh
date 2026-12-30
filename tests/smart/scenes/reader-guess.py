# SPDX-License-Identifier: GPL-3.0-or-later
"""A book with a recording of its first two subparagraphs, 20 s of silence, and no time anywhere (page/reader-guess.mjs)."""
import contextlib
import io
import os
import shutil
import wave

from scene import LOADED, scene, shelf


def recorded(d):
    import books
    import serve
    (d / "audio").mkdir()
    with contextlib.closing(wave.open(str(d / "audio/part1.wav"), "wb")) as w:
        w.setparams((1, 2, 8000, 0, "NONE", ""))
        w.writeframes(b"\0\0" * 8000 * 20)
    serve.set_narrations(books.Book(str(d)), [{"id": "n1", "audio": "audio/part1.wav", "transcript": "", "from": "1.1", "to": "1.2"}])


@shelf("guess")
def tree(tree):
    (tree / "root/books/english").mkdir(parents=True)
    with contextlib.redirect_stdout(io.StringIO()):
        LOADED["reader-shelf"].edited(tree, "english", "guess-en", "mini-en", recorded)


@scene("reader/guess-en", shelf="guess")
def _(s):
    s.door()
    LOADED["reader-shelf"].built_here()
    which = shutil.which                    # no ffprobe: a .wav says its own length
    shutil.which = lambda name, *a, **k: None if str(name).startswith("ff") else which(name, *a, **k)
    os.environ["PARSEH_BOOKS_DIR"] = str(s.tree / "root/books")
    s.opens("/books/english/guess-en/reader/")
