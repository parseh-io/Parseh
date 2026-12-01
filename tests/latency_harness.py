#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A BIG SHELF for tests/app_latency.mjs (a0.7.3, the owner's "stuck for minutes"): what a computer holds when a
device pairs with it and takes its first sync.  Internal: under tests/, which no release carries.

    python3 tests/latency_harness.py seed <root> <books> <videos> <film-kib>
        writes into <root> (an install's root/: books/, youtube/videos/):
          * <books> books, copies of the twelve fixture editions under new slugs (sources only, no reader: the
            device has them to build), each with a 200 KiB source of its own so that no two are alike;
          * <videos> videos in six channels and four languages, each with 300 glossed captions and a film of
            <film-kib> KiB of bytes no other film has (the sync sends films by content);
        and prints one line of JSON: how many of each, and the bytes written.
"""
import json
import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
for folder in ("markdown/exlex", "markdown/app", "youtube/lib", "lib", "tests", "."):
    sys.path.insert(0, str(REPO / folder))

CHANNELS = [("Easy English", "en"), ("Street Talk", "en"), ("دختر ایران", "fa"), ("Persian Pod", "fa"),
            ("Nihongo Now", "ja"), ("Arabic with Laila", "ar")]


def seed(root, nbooks, nvideos, film_kib):
    import languages
    root = Path(root)
    fixtures = sorted(p for p in (REPO / "tests/fixtures/books").glob("*/*") if (p / "book.json").is_file())
    written = 0
    for i in range(nbooks):
        src = fixtures[i % len(fixtures)]
        book = root / "books" / src.parent.name / ("%s-%03d" % (src.name, i))
        if book.exists():
            continue
        shutil.copytree(src, book, ignore=shutil.ignore_patterns("reader"))
        meta = json.loads((book / "book.json").read_text(encoding="utf-8"))
        meta["title"] = "%s %d" % (meta.get("title") or src.name, i)
        (book / "book.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        blob = (("book %d " % i) * 30000).encode()[:200 * 1024]
        (book / "notes.txt").write_bytes(blob)
        written += sum(f.stat().st_size for f in book.rglob("*") if f.is_file())
    for n in range(nvideos):
        chan, code = CHANNELS[n % len(CHANNELS)]
        vid = "lat%03d-%s" % (n, code)
        d = root / "youtube" / "videos" / languages.get(code).folder / vid
        if d.exists():
            continue
        d.mkdir(parents=True)
        (d / "video.json").write_text(json.dumps(
            {"id": vid, "url": "", "title": "%s %d" % (chan, n), "channel": chan, "language": code, "gloss": "en",
             "duration": "10:00", "added": "2026-%02d-%02d" % (1 + n // 28 % 12, 1 + n % 28), "film": "film.mp4"},
            ensure_ascii=False), encoding="utf-8")
        segs = [{"start": 2 * k, "end": 2 * k + 2, "text": "word%d other%d" % (k, k),
                 "chunks": [{"fa": "word%d" % k, "en": "word %d" % k}, {"fa": "other%d" % k, "en": "other %d" % k}]}
                for k in range(300)]
        (d / "annotations.json").write_text(json.dumps({"video": vid, "language": code, "segments": segs},
                                                       ensure_ascii=False), encoding="utf-8")
        (d / "film.mp4").write_bytes(os.urandom(film_kib * 1024))
        written += sum(f.stat().st_size for f in d.iterdir())
    print(json.dumps({"books": nbooks, "videos": nvideos, "bytes": written}))


if __name__ == "__main__":
    if len(sys.argv) == 6 and sys.argv[1] == "seed":
        seed(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]))
    else:
        sys.exit(__doc__)
