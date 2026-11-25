#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The real files tests/app_add.mjs adds on a device (a0.7.1, lane 3B), made from the fixtures into <out>:

    python3 tests/app_add_fixtures.py <out>      -> one line of JSON: {name: path}

  de-book.zip       a bundle of a book the seeded device has not (mini-de, `text`)
  linked-book.zip   a LINKED bundle (mini-fr): its times in % @par lines, book.json naming audio/conte.wav, no audio
  conte.wav         that recording, 4 s of a tone (a WAV a WebView plays)
  dup-book.zip      a bundle of a book the seeded device HAS (mini-fa)
  shelf.zip         a backup of a shelf of two books (mini-es, mini-tr)
  video.zip         the fixture video's bundle (eN5wX7zA9bC, a0.3.0's)
  deck.zip          a deck's export with its scheduling
  library.zip       a backup of the studio's library (one document)
  lesson.md         a document with its header;  nohead.md  one without;  docs.zip  a zip of one document
  sub.srt           the fixture video's transcript as a subtitle file
  clip.wav          a "film" from the device: 6 s of sound
  answer-good.txt   a chatbot's answer to the fixture video's prompt that the check takes
  answer-bad.txt    one it refuses (a caption left out)
Nothing is written outside <out> (every store a module has is pointed into <out>/work first)."""
import json
import math
import os
import shutil
import struct
import sys
import wave
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
for folder in ("markdown/exlex", "markdown/app", "youtube/lib", "lib", "tests", "."):
    sys.path.insert(0, str(REPO / folder))
FIX = REPO / "tests" / "fixtures"
VIDEO = FIX / "videos" / "english" / "eN5wX7zA9bC"


def tone(path, seconds, hz=440):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * hz * i / 8000)))
                               for i in range(int(8000 * seconds))))


def main(out):
    out = Path(out)
    work = out / "work"
    shutil.rmtree(work, ignore_errors=True)
    (work / "config").mkdir(parents=True)
    import drafts
    drafts.STORE = str(work / "config" / "drafts.json")
    import bundle
    made = {}
    root = work / "root"
    books = root / "books"

    def book(folder, slug):
        d = books / folder / slug
        shutil.copytree(FIX / "books" / folder / slug, d, ignore=shutil.ignore_patterns("reader", "main.pdf", "*.aux", "*.log"))
        return d
    for folder, slug, name in (("german", "mini-de", "de-book.zip"), ("persian", "mini-fa", "dup-book.zip")):
        d = book(folder, slug)
        bundle.pack_book(str(d), "text", to=str(out / name))
        made[name] = str(out / name)
    # a linked book: its times in the chapters, the recording named and absent
    d = book("french", "mini-fr")
    for tex in sorted(d.glob("ch*.tex")):
        lines = tex.read_text(encoding="utf-8").split("\n")
        n, outl = 0, []
        for ln in lines:
            if ln.lstrip().startswith("\\begin{frank}"):
                n += 1
                outl.append("%% @par 1.%d %.2f %.2f 0.95 auto" % (n, (n - 1) * 1.0, n * 1.0 - 0.1))
            outl.append(ln)
        tex.write_text("\n".join(outl), encoding="utf-8")
    (d / "audio").mkdir()
    tone(d / "audio" / "conte.wav", 4)
    meta = json.loads((d / "book.json").read_text(encoding="utf-8"))
    meta["audio"] = "audio/conte.wav"
    (d / "book.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    (d / "timings.json").write_text(json.dumps({"subs": {}}), encoding="utf-8")
    bundle.pack_book(str(d), "linked", to=str(out / "linked-book.zip"))
    made["linked-book.zip"] = str(out / "linked-book.zip")
    tone(out / "conte.wav", 4)
    made["conte.wav"] = str(out / "conte.wav")
    # a shelf of two
    shelf_root = work / "shelfroot"
    for folder, slug in (("spanish", "mini-es"), ("turkish", "mini-tr")):
        dd = shelf_root / "books" / folder / slug
        shutil.copytree(FIX / "books" / folder / slug, dd, ignore=shutil.ignore_patterns("reader", "main.pdf", "*.aux", "*.log"))
    import shelf
    import books as booklib
    whole = booklib.all_books
    booklib.all_books = lambda r=None, language=None: whole(str(shelf_root / "books"), language)
    booklib.BOOKS_DIR = str(shelf_root / "books")
    try:
        path, _name = shelf.pack("book", root=str(shelf_root))
    finally:
        booklib.all_books = whole
    shutil.move(path, out / "shelf.zip")
    made["shelf.zip"] = str(out / "shelf.zip")
    shutil.copy(FIX / "bundles" / "eN5wX7zA9bC-video.zip", out / "video.zip")
    made["video.zip"] = str(out / "video.zip")
    # a deck, exported with its scheduling
    import decks
    import store
    decks.set_dir(work / "exercises")
    store.LIB = work / "library"
    dk = decks.create_deck("Travel words", "en")
    decks.add_item(dk["folder"], dk["slug"], ":::exercise flashcard\ncard-type: vocab\ntarget: [ticket]{tl}\n"
                   "meaning: what you buy to travel\n:::")
    decks.add_item(dk["folder"], dk["slug"], ":::exercise flashcard\ncard-type: vocab\ntarget: [platform]{tl}\n"
                   "meaning: where the train stops\n:::")
    data, _n = decks.export_zip(dk["folder"], dk["slug"], True)
    (out / "deck.zip").write_bytes(data)
    made["deck.zip"] = str(out / "deck.zip")
    # a library backup: library/<folder>/<id>/ of one document
    meta = store.create("---\ntitle: A backed-up note\nlang: en\ntarget: en\n---\n\n# A backed-up note\n\nKept in a backup.\n")
    with zipfile.ZipFile(out / "library.zip", "w") as z:
        for p in sorted((work / "library").rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(work / "library").as_posix())
    made["library.zip"] = str(out / "library.zip")
    made["library-doc"] = meta["id"]
    (out / "lesson.md").write_text("---\ntitle: Ordering coffee\nlang: en\ntarget: en\n---\n\n# Ordering coffee\n\n"
                                   "[A flat white, please.]{tl} — the order.\n\n:::exercise single-choice\n"
                                   "prompt: What is a [flat white]{tl}?\n- [x] a coffee\n- [ ] a wall\n:::\n",
                                   encoding="utf-8")
    (out / "nohead.md").write_text("# Train words\n\nA [ticket]{tl} and a [platform]{tl}.\n", encoding="utf-8")
    with zipfile.ZipFile(out / "docs.zip", "w") as z:
        z.writestr("bakery.md", "---\ntitle: At the bakery\nlang: en\ntarget: en\n---\n\n# At the bakery\n\n"
                                "[A loaf, please.]{tl}\n")
    for n in ("lesson.md", "nohead.md", "docs.zip"):
        made[n] = str(out / n)
    # the fixture video's transcript as a .srt, and a chatbot's answers to its prompt
    import ytpages
    tr = (VIDEO / "transcript.txt").read_text(encoding="utf-8")
    made["transcript.txt"] = str(VIDEO / "transcript.txt")
    caps = [(ln.strip()) for ln in tr.split("\n")]
    cues, i = [], 0
    while i < len(caps):
        if ":" in caps[i] and caps[i].replace(":", "").isdigit():
            t = caps[i].split(":")
            start = int(t[0]) * 60 + int(t[1])
            j = i + 1
            text = []
            while j < len(caps) and not (":" in caps[j] and caps[j].replace(":", "").isdigit()):
                if caps[j]:
                    text.append(caps[j])
                j += 1
            cues.append((start, " ".join(text)))
            i = j
        else:
            i += 1
    srt = []
    for k, (s, text) in enumerate(cues, 1):
        e = cues[k][0] if k < len(cues) else s + 5
        f = lambda x: "00:%02d:%02d,000" % (x // 60, x % 60)
        srt.append("%d\n%s --> %s\n%s\n" % (k, f(s), f(e), text))
    (out / "sub.srt").write_text("\n".join(srt), encoding="utf-8")
    made["sub.srt"] = str(out / "sub.srt")
    tone(out / "clip.wav", 6, 330)
    made["clip.wav"] = str(out / "clip.wav")
    parts = json.loads((VIDEO / "parts" / "01.json").read_text(encoding="utf-8"))
    good = "```json\n%s\n```" % json.dumps(
        {"video": {"level": "beginner"},
         "captions": [{"i": k, "start": p["start"], "chunks": p["chunks"]} for k, p in enumerate(parts)]},
        ensure_ascii=False)
    bad = "```json\n%s\n```" % json.dumps(
        {"video": {"level": "beginner"},
         "captions": [{"i": k, "start": p["start"], "chunks": p["chunks"]} for k, p in enumerate(parts[:-2])]},
        ensure_ascii=False)
    (out / "answer-good.txt").write_text(good, encoding="utf-8")
    (out / "answer-bad.txt").write_text(bad, encoding="utf-8")
    made["answer-good.txt"] = str(out / "answer-good.txt")
    made["answer-bad.txt"] = str(out / "answer-bad.txt")
    del ytpages
    shutil.rmtree(work, ignore_errors=True)
    print(json.dumps(made))


if __name__ == "__main__":
    main(sys.argv[1])
