# SPDX-License-Identifier: GPL-3.0-or-later
"""Books with recordings (page/reader-parts.mjs, page/reader-listen.mjs).  Each is the English book of tests/fixtures: two paragraphs of two subparagraphs.
  parts-en   read in two parts, a paragraph each and a file each, six seconds long, their pieces at 1 and 3 s OF THEIR OWN FILE; each with a transcript
  whole-en   one recording of forty seconds, pieces at 1, 4, 7 and 10 s, each of 2.5 s; the second paragraph is folded away"""
import contextlib
import hashlib
import json
import wave

from scene import LOADED, scene, shelf


def silence(path, seconds):
    path.parent.mkdir(exist_ok=True)
    with contextlib.closing(wave.open(str(path), "wb")) as w:
        w.setparams((1, 2, 8000, 0, "NONE", ""))
        w.writeframes(b"\0\0" * int(8000 * seconds))


def recorded(d, files, times):
    """The book `d` read in `files` [(id, its seconds, from, to)], its subparagraphs at `times` [(which, from second, to second)]."""
    import books
    import inproc
    import serve
    import texparse
    import timestamp
    b = books.Book(str(d))
    subs = [x for ch in texparse.parse_book(b.main, b.lang) for p in ch.paragraphs for x in p.subs]
    recs, at = [], {}
    for n, seconds, lo, hi in files:
        silence(d / ("audio/%s.wav" % n), seconds)
        mine = [k for k, (who, _a, _b) in enumerate(times) if who == n]
        (d / ("audio/%s.json" % n)).write_text(json.dumps({"segments": [{"start": times[k][1], "end": times[k][2], "text": " ".join(c.fa for c in subs[k].chunks)} for k in mine]}), encoding="utf-8")
        recs.append({"id": n, "audio": "audio/%s.wav" % n, "transcript": "audio/%s.json" % n, "from": lo, "to": hi})
    serve.set_narrations(b, recs)
    b = books.Book(str(d))
    timestamp._bind(b)
    for x, (n, t0, t1) in zip(subs, times):
        at[timestamp.subkey(x)] = dict({"t0": t0, "t1": t1, "conf": 1.0, "src": "anchor", "label": x.num}, **({"n": n} if len(files) > 1 else {}))
    (d / "timings.json").write_text(json.dumps({"audio": recs[0]["audio"], "book": b.slug, "generated_by": "a test", "narrations": recs, "subs": at}), encoding="utf-8")
    r = LOADED["reader-shelf"].RUN("lib/timestamp.py", ["--book", str(d), "--from-sidecar"], cwd=str(LOADED["reader-shelf"].ROOT))
    if r.returncode:
        raise RuntimeError(r.stdout + r.stderr)


def parts(d):
    recorded(d, [("n1", 6, "1.1", "1.2"), ("n2", 6, "2.1", "2.2")], [("n1", 1.0, 2.5), ("n1", 3.0, 4.5), ("n2", 1.0, 2.5), ("n2", 3.0, 4.5)])


def whole(d):
    import reading
    reading.collapse(str(d), "1:2", "1:2", True)
    recorded(d, [("n1", 40, "", "")], [("n1", 1 + 3 * k, 3.5 + 3 * k) for k in range(4)])
    said = d / "audio/n1.json"                                     # a long transcript: more than half a megabyte, packed, that is no sound
    said.write_text(json.dumps(dict(json.loads(said.read_text(encoding="utf-8")), note="".join(hashlib.sha256(b"%d" % k).hexdigest() for k in range(16000)))), encoding="utf-8")


@shelf("recorded")
def tree(tree):
    import app_device
    app_device.bare(tree)
    edited = LOADED["reader-shelf"].edited
    edited(tree, "english", "parts-en", "mini-en", parts)
    edited(tree, "english", "whole-en", "mini-en", whole)


def at(slug):
    @scene("recorded/" + slug, shelf="recorded")
    def go(s):
        d = s.door()
        d.serve.have_ffmpeg = lambda: False
        LOADED["reader-shelf"].built_here()
        LOADED["reader-shelf"].shelf_of(s)
        s.opens("/books/english/%s/reader/" % slug)
    return go


@at("parts-en").later("a third, with no transcript")
def third(s):
    import books
    import serve
    b = books.Book(str(s.tree / "root/books/english/parts-en"))
    silence(s.tree / "root/books/english/parts-en/audio/n3.wav", 2)
    rows = json.loads((s.tree / "root/books/english/parts-en/book.json").read_text(encoding="utf-8"))["narrations"]
    serve.set_narrations(b, rows + [{"id": "n3", "audio": "audio/n3.wav", "transcript": "", "from": "", "to": ""}])


at("whole-en")
