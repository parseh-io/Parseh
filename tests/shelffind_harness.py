#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The shelves tests/smart/page/hub-shelves.mjs finds things on (a0.7.3, P1): a whole Parseh in a temporary tree.

    python3 tests/shelffind_harness.py build <tmp>
        makes <tmp> as tests/app_device.py's bare tree, with
          * SIXTY VIDEOS IN EIGHT CHANNELS, in four languages (English, Persian, Japanese, Arabic): each with a
            date it was added (no two alike), two glossed captions, and among them the ones the suite looks for --
            a Persian title written with Arabic letters (كتاب علي), one with a ZWNJ (می‌خواهم), an English one with
            accents (Café crème), a Japanese one (猫の時間), one found only by its blurb (a lighthouse keeper);
          * books: the Persian fixture edition with its reader built, the Japanese, Turkish and German ones unbuilt;
          * two studio documents, one English with accents in its title and one Persian with Arabic letters;
        and the library page written into the tree.  Prints one line of JSON: what is where.
    python3 tests/shelffind_harness.py serve <tmp> <port>
        the REAL serve.main over the tree, the app mode off (tests/appmode_harness.py, APPTEST_ARGS="--http
        --local"); every store in the tree.  The same tree is what tests/lib/applaunch.mjs copies for the app mode
        (tree 'copy:<tmp>').
"""
import json
import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
for folder in ("markdown/exlex", "markdown/app", "youtube/lib", "lib", "tests", "."):
    sys.path.insert(0, str(REPO / folder))

# (channel, language, how many videos)
CHANNELS = [("Easy English", "en", 10), ("Street Talk", "en", 8), ("Kitchen Stories", "en", 7),
            ("دختر ایران", "fa", 9), ("Persian Pod", "fa", 7), ("کافه کتاب", "fa", 6),
            ("Nihongo Now", "ja", 7), ("Arabic with Laila", "ar", 6)]
# the videos the suite looks for, by channel and index in it: (title, native title, blurb)
SPECIAL = {
    ("Persian Pod", 2): ("Ali's book", "كتاب علي", ""),
    ("Persian Pod", 3): ("I want", "می‌خواهم بروم", ""),
    ("Kitchen Stories", 1): ("Café crème", "Café crème", ""),
    ("Nihongo Now", 4): ("Cat time", "猫の時間", ""),
    ("Street Talk", 5): ("Night shift", "Night shift", "about a lighthouse keeper on a cold coast"),
}
DOCS = ["""---
title: Café au lait
target: en
---

# Café au lait

A plain line.
""", """---
title: كتاب های من
target: fa
---

# كتاب های من

[سلام]{tl} — hello.
"""]


def videos(root):
    import languages
    out, n = [], 0
    for chan, code, count in CHANNELS:
        L = languages.get(code)
        for i in range(count):
            n += 1
            vid = "v%02d-%s" % (n, code)
            title, native, blurb = SPECIAL.get((chan, i), ("%s %d" % (chan if code == "en" else "Lesson", i + 1),
                                                           "", ""))
            if not native:
                native = {"fa": "درس %d" % (i + 1), "ar": "الدرس %d" % (i + 1), "ja": "第%d課" % (i + 1)}.get(code, title)
            d = root / "youtube" / "videos" / L.folder / vid
            d.mkdir(parents=True, exist_ok=True)
            # one day apart, the first made the oldest: v60 is the newest
            day = "2026-%02d-%02d" % (1 + (n - 1) // 28, 1 + (n - 1) % 28)
            (d / "video.json").write_text(json.dumps(
                {"id": vid, "url": "", "title": title, "title_native": native, "channel": chan, "language": code,
                 "gloss": "en", "duration": "0:%02d" % (10 + i), "added": day, "blurb": blurb},
                ensure_ascii=False), encoding="utf-8")
            (d / "annotations.json").write_text(json.dumps(
                {"video": vid, "language": code, "segments": [
                    {"start": 0, "text": "one two", "chunks": [{"fa": "one", "en": "one"}, {"fa": "two", "en": "two"}]},
                    {"start": 2, "text": "three", "chunks": [{"fa": "three", "en": "three"}]}]},
                ensure_ascii=False), encoding="utf-8")
            out.append({"id": vid, "title": title, "native": native, "channel": chan, "lang": code, "added": day})
    return out


def build(tmp):
    tmp = Path(tmp)
    os.chdir(str(REPO))
    import app_device
    import mobile_harness
    app_device.bare(tmp)
    root = tmp / "root"
    made = {"videos": videos(root)}
    books = []
    for folder, slug, built in (("persian", "mini-fa", True), ("japanese", "mini-ja", False),
                                ("turkish", "mini-tr", False), ("german", "mini-de", False)):
        book = root / "books" / folder / slug
        book.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(REPO / "tests/fixtures/books" / folder / slug, book, ignore=shutil.ignore_patterns("reader"))
        if built:
            mobile_harness.built_reader(book)
        meta = json.loads((book / "book.json").read_text(encoding="utf-8"))
        books.append({"dir": folder + "/" + slug, "title": meta.get("title"), "latin": meta.get("title_latin"),
                      "built": built})
    mobile_harness.library_page(root)
    made["books"] = books
    made["docs"] = app_device.documents(tmp, DOCS)
    (tmp / "seeded.json").write_text(json.dumps(made, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(made, ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "build":
        build(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == "serve":
        os.environ.setdefault("APPTEST_ARGS", "--http --local")
        import appmode_harness
        appmode_harness.serve_tree(sys.argv[2], int(sys.argv[3]))
    else:
        sys.exit(__doc__)
