# SPDX-License-Identifier: GPL-3.0-or-later
"""A STUDIO DOCUMENT'S RECORDINGS (markdown/app/store.py, server.py): stored, listed, deleted, served a stretch at a time,
carried out and back, brought in from the clip tray, and laid out by the numbers its page gives.  No program runs: what only
ffmpeg can say (a film with no sound called a recording) is tests/test_studio_audio.py's.  The editor and the page:
page/studio-audio.mjs; heard: journey/studio-audio.mjs."""
import io
import re
import zipfile
from pathlib import Path
from unittest import mock

import door
from fn import ROOT, test
from scene import LOADED

A = LOADED["studio-audio"]
MP3, PNG, mp3, wav, made = A.MP3, A.PNG, A.mp3, A.wav, A.made
SAYS = "only MP3, M4A, AAC, Ogg, Opus, WAV, FLAC and WebM recordings are supported"
# a file of each kind, as its first bytes say
OGG = b"OggS" + b"\0" * 24 + b"\x01vorbis" + b"\0" * 40
OPUS = b"OggS" + b"\0" * 24 + b"OpusHead" + b"\0" * 40
KINDS = {"mp3": MP3, "ogg": OGG, "opus": OPUS, "webm": b"\x1a\x45\xdf\xa3" + b"\0" * 20 + b"webm" + b"\0" * 40,
         "m4a": b"\0\0\0\x20ftypM4A " + b"\0" * 40, "flac": b"fLaC" + b"\0" * 40, "wav": wav(0.5)}
TYPES = {"mp3": "audio/mpeg", "ogg": "audio/ogg", "opus": "audio/ogg", "webm": "audio/webm", "m4a": "audio/mp4", "flac": "audio/flac", "wav": "audio/wav"}


def stand(t):
    """The door, the store behind it, and the clip tray's folder."""
    d = t.door()
    import store
    return d, store, Path(store.CLIPS_DIR)


def doc(store, body="", title="Cats"):
    return store.create("---\ntitle: %s\nsubtitle: about cats\nnote: a small line\nlang: en\ntarget: fa\n---\n\nBody [گربه]{tl}.\n%s" % (title, body))["id"]


def files(store, one, sub="audio"):
    d = store.doc_dir(one) / sub
    return sorted(p.name for p in d.iterdir()) if d.is_dir() else []


def refused(store, fn, *a):
    try:
        return "taken: %r" % (fn(*a),)
    except store.StoreError as e:
        return str(e)
    except KeyError:
        return "not found"


def zipped(data):
    return zipfile.ZipFile(io.BytesIO(data))


@test("a recording stored: its name and its kind")
def _(t):
    _d, store, _tray = stand(t)
    one = doc(store)
    got = {}
    for ext, name in (("mp3", "Word.mp3"), ("wav", "word.mp3"), ("ogg", "lesson"), ("opus", "lesson.bin"), ("opus", "kept.ogg"), ("webm", "take.webm"), ("m4a", "song.mp4"), ("flac", "Leçon Un!.FLAC")):
        at = store.save_audio(one, name, KINDS[ext])
        got[ext + " as " + name] = at if (store.audio_dir(one) / at).read_bytes() == KINDS[ext] else at + " is another file"
    t.eq(got, {"mp3 as Word.mp3": "word.mp3", "wav as word.mp3": "word.wav", "ogg as lesson": "lesson.ogg", "opus as lesson.bin": "lesson.opus", "opus as kept.ogg": "kept.ogg",
               "webm as take.webm": "take.webm", "m4a as song.mp4": "song.m4a", "flac as Leçon Un!.FLAC": "lecon-un.flac"},
         "it is called what it was, in plain letters, and ends as what it really is")
    one = doc(store, title="Clash")
    a, b, c = mp3(1), mp3(2), mp3(3)
    t.eq([store.save_audio(one, n, x) for n, x in (("word.mp3", a), ("word.mp3", b), ("Word.MP3", c), ("word.mp3", a), ("word.mp3", b))],
         ["word.mp3", "word-2.mp3", "word-3.mp3", "word.mp3", "word-2.mp3"], "another recording of the same name is numbered, and the same one again is kept once")
    t.eq((files(store, one), (store.audio_dir(one) / "word-2.mp3").read_bytes() == b), (["word-2.mp3", "word-3.mp3", "word.mp3"], True), "and each is its own file")


@test("what is no recording is refused")
def _(t):
    import audiofile
    _d, store, _tray = stand(t)
    one = doc(store)
    # a text of Windows: its first two bytes read as a recording's
    windows = b"\xff\xfe" + ("Only words, and no recording.\n" * 20).encode("utf-16-le")
    # MAX_BYTES made small: the size is the rule's, not the memory's
    with mock.patch.object(audiofile, "MAX_BYTES", 20000):
        t.eq([refused(store, store.save_audio, one, "word.mp3", x) for x in (b"", PNG, b"this is only some text, and not a recording", windows, wav(0), MP3 + b"\0" * (20001 - len(MP3)))],
             ["empty upload", SAYS, SAYS, SAYS, "the recording holds no sound", "recording larger than 0 MB"], "nothing, a picture, a text, a recording of no sound and one too large are refused, each in its words")
        t.eq(files(store, one), [], "and nothing of them is left in the document")
        t.eq(store.save_audio(one, "word.mp3", MP3 + b"\0" * (20000 - len(MP3))), "word.mp3", "one just as large as may be is taken")
    t.eq(audiofile.MAX_BYTES, 30 * 1024 * 1024, "which is 30 MB")
    t.eq(refused(store, store.save_audio, "no-such-doc", "word.mp3", MP3), "not found", "a document that is not there takes none")


@test("a document's recordings listed, found and deleted")
def _(t):
    _d, store, _tray = stand(t)
    one = doc(store, "\n![a word](audio/word.mp3)\n\n:::exercise flashcard\ncard-type: vocab\ntarget: x\nmeaning: y\nback-audio: audio/back.ogg\n:::\n\nsee myaudio/aa.mp3 and audio/aa.mp3x\n")
    for name, x in (("word.mp3", MP3), ("back.ogg", OGG), ("aa.mp3", mp3(1))):
        store.save_audio(one, name, x)
    for name in ("notes.txt", ".hidden.mp3", "Upper.MP3"):
        (store.audio_dir(one) / name).write_bytes(MP3)
    t.eq([(r["name"], r["size"], r["referenced"]) for r in store.list_audio(one)], [("aa.mp3", len(MP3) + 1, False), ("back.ogg", len(OGG), True), ("word.mp3", len(MP3), True)],
         "the recordings alone are listed, with which of them the page or a card uses")
    t.eq(store.list_audio(doc(store, title="None")), [], "a document with none lists none")
    t.eq(store.audio_path(one, "word.mp3"), store.audio_dir(one) / "word.mp3", "a recording is found by its name")
    bad = ("../source.md", "..", "", None, "source.md", "sub/word.mp3", "..%2Fsource.md", "word.txt", ".hidden.mp3", "Upper.MP3", "gone.mp3", "word.mp3/", "/etc/passwd")
    t.eq({str(b): (refused(store, store.audio_path, one, b), refused(store, store.delete_audio, one, b)) for b in bad}, {str(b): ("not found", "not found") for b in bad},
         "no other name finds a file, or deletes one")
    t.eq(refused(store, store.audio_path, "../library", "word.mp3"), "not found", "nor a document that is no document")
    store.delete_audio(one, "word.mp3")
    t.eq((files(store, one), (store.doc_dir(one) / "source.md").is_file(), refused(store, store.delete_audio, one, "word.mp3")),
         ([".hidden.mp3", "Upper.MP3", "aa.mp3", "back.ogg", "notes.txt"], True, "not found"), "a recording deleted is gone, and it alone")


def recorded(store):
    one = doc(store, "\n![a word](audio/word.mp3)\n\n![lesson](audio/lesson.m4a){width=50 start=1.5}\n\n![a cat](images/cat.png)\n")
    for name, x in (("word.mp3", MP3), ("lesson.m4a", KINDS["m4a"]), ("unused.wav", KINDS["wav"])):
        store.save_audio(one, name, x)
    store.save_image(one, "cat.png", PNG)
    return one


@test("a document carried away with its recordings, and back")
def _(t):
    _d, store, _tray = stand(t)
    one = recorded(store)
    copy = store.duplicate(one)["id"]
    t.eq((files(store, copy), files(store, copy, "images"), (store.audio_dir(copy) / "word.mp3").read_bytes() == MP3), (["lesson.m4a", "unused.wav", "word.mp3"], ["cat.png"], True), "a duplicate has them all")
    z = zipped(store.doc_zip(one, "cats"))
    t.eq((sorted(z.namelist()), z.read("audio/word.mp3") == MP3, z.read("audio/lesson.m4a") == KINDS["m4a"]), (["audio/lesson.m4a", "audio/word.mp3", "cats.md", "images/cat.png"], True, True),
         "a download holds those the page uses, whole, and no other")
    data, text = store.doc_zip(one, "cats"), store.get(one)[1]
    library = {str(f.relative_to(store.LIB)): f.read_bytes() for f in sorted(Path(store.LIB).rglob("*")) if f.is_file()}
    folder = str(store.doc_dir(one).relative_to(store.LIB))
    store.delete(one)
    out = store.import_zip(data)
    new = out["docs"][0]["id"]
    t.eq((len(out["docs"]), out["warnings"], store.get(new)[1] == text, files(store, new), (store.audio_dir(new) / "lesson.m4a").read_bytes() == KINDS["m4a"]),
         (1, [], True, ["lesson.m4a", "word.mp3"], True), "and brought back it is the same document with the same recordings")
    # a backup of the library, two files in it that no document has
    backup = A.zip_of({**library, folder + "/audio/Bad.MP3": b"x", folder + "/audio/sub/deep.mp3": b"x"})
    empty = Path(t.tmp) / "another"
    empty.mkdir()
    was = store.use_library(empty)
    try:
        out = store.import_library(backup)
        t.eq((one in out["restored"], files(store, one), (store.audio_dir(one) / "word.mp3").read_bytes() == MP3), (True, ["lesson.m4a", "unused.wav", "word.mp3"], True), "a backup puts them all back")
        t.eq(sorted(out["warnings"]), ["%s: audio/Bad.MP3 is no part of a document" % one, "%s: audio/sub/deep.mp3 is no part of a document" % one], "and says what it left out")
    finally:
        store.use_library(was)


@test("a zip made by somebody else, with recordings beside its text")
def _(t):
    _d, store, _tray = stand(t)
    md = ("---\ntitle: Notes\nsubtitle: words\nnote: small\nlang: en\ntarget: fa\n---\n\n![big](audio/Word.MP3)\n\n![wav](audio/lesson.mp3)\n\n:::exercise flashcard\ncard-type: vocab\ntarget: x\nmeaning: y\n"
          "front-audio: audio/Word.MP3\nback-audio: audio/word.mp3\n:::\n\n![fake](audio/fake.mp3)\n\n![gone](audio/gone.ogg)\n\n![](images/Cat.PNG)\n\n![other cat](images/cat.png)\n\n"
          "Listen to audio/Word.MP3.\n\nAnd look at images/Cat.PNG.\n")
    out = store.import_zip(A.zip_of({"notes/cats.md": md, "notes/audio/Word.MP3": MP3, "notes/lesson.mp3": KINDS["wav"], "notes/audio/fake.mp3": PNG, "notes/images/Cat.PNG": PNG,
                                     "notes/images/cat.png": PNG + b" but another picture"}))
    one = out["docs"][0]["id"]
    text = store.get(one)[1]
    t.eq([x in text for x in ("![big](audio/word.mp3)", "![wav](audio/lesson.wav)", "front-audio: audio/word.mp3\nback-audio: audio/word.mp3", "![](images/cat.png)", "![other cat](images/cat-2.png)",
                              "Listen to audio/word.mp3.\n", "And look at images/cat.png.\n", "Word.MP3")], [True] * 7 + [False],
         "each is kept under a name that can be, and the text names it so: on a line, on a card, at the end of a sentence")
    t.eq((files(store, one), (store.audio_dir(one) / "lesson.wav").read_bytes() == KINDS["wav"]), (["lesson.wav", "word.mp3"], True), "a WAV called .mp3 is kept as a WAV")
    t.eq(sorted(out["warnings"]), ["notes/cats.md: audio/fake.mp3 was not kept (%s)" % SAYS, "notes/cats.md: audio/gone.ogg is not in the zip"], "what is no recording, and what is missing, is said")


@test("clips brought in from the tray")
def _(t):
    import decks
    d, store, tray = stand(t)
    for name, x in {"hello-a1b2c3.mp3": MP3, "hello-a1b2c3.mp3.json": b"{}", "frame-d4e5f6.png": PNG, "bogus-000000.mp3": b"text that only calls itself a recording", "Upper.MP3": MP3,
                    "hum-b2c3d4.mp3": MP3, "word-a1b2c3.mp3": MP3, "cat-a1b2c3.png": PNG, "pasted-abcdef.ogg": OGG, "one-111111.mp3": mp3(1), "two-222222.wav": KINDS["wav"]}.items():
        (tray / name).write_bytes(x)
    one = doc(store, "\n![](audio/hello-a1b2c3.mp3)\n\n:::exercise flashcard\ncard-type: vocab\ntarget: x\nmeaning: y\nfront-image: images/frame-d4e5f6.png\nback-audio: audio/hello-a1b2c3.mp3\n:::\n\n"
                     "![](audio/absent.ogg)\n\n![](audio/bogus-000000.mp3)\n\n![](audio/Upper.MP3)\n\n![](images/cat.png)\n", "Tray")
    store.save_image(one, "cat.png", PNG)
    missing = ["audio/absent.ogg", "audio/bogus-000000.mp3", "audio/Upper.MP3"]
    t.eq(store.adopt_media(one), {"adopted": ["audio/hello-a1b2c3.mp3", "images/frame-d4e5f6.png"], "missing": missing}, "what the page names and lacks is brought in, and what cannot be is told")
    t.eq((files(store, one), (store.audio_dir(one) / "hello-a1b2c3.mp3").read_bytes() == MP3, (store.images_dir(one) / "frame-d4e5f6.png").read_bytes() == PNG, (tray / "hello-a1b2c3.mp3").is_file()),
         (["hello-a1b2c3.mp3"], True, True, True), "each a copy: the tray keeps its own")
    t.eq(store.adopt_media(one), {"adopted": [], "missing": missing}, "asked again, nothing is brought twice")
    # an address of the web and myimages/ name no clip; a full stop is no part of a name
    text = "See https://example.org/images/cat-a1b2c3.png for the original, or myimages/frame-d4e5f6.png, or myaudio/hum-b2c3d4.mp3.\n\nListen to audio/word-a1b2c3.mp3.\n"
    prose = doc(store, "\n" + text, "Prose")
    t.eq((store.adopt_media(prose), files(store, prose, "images"), files(store, prose)), ({"adopted": ["audio/word-a1b2c3.mp3"], "missing": []}, [], ["word-a1b2c3.mp3"]), "in a sentence, only what is written as a file of the page is one")
    t.eq([[n for k, n in decks._media_names([text]) if k == kind] for kind in ("images", "audio")], [store._named(text, "images"), store._named(text, "audio")], "and a deck reads a text the same way")
    store.save_image(prose, "cat-a1b2c3.png", PNG)
    t.eq(([(i["name"], i["referenced"]) for i in store.list_images(prose)], sorted(zipped(store.doc_zip(prose, "prose")).namelist())), ([("cat-a1b2c3.png", False)], ["audio/word-a1b2c3.mp3", "prose.md"]),
         "so a download holds that one and no other")
    bare = doc(store, title="Bare")
    adopt = lambda who, body: d.post("/studio/api/docs/%s/adopt" % who, body)
    t.eq(adopt(bare, {"markdown": "a pasted card\nfront-audio: audio/pasted-abcdef.ogg\n![](images/gone.png)"}).json, {"adopted": ["audio/pasted-abcdef.ogg"], "missing": ["images/gone.png"]},
         "what was just pasted is brought in before anything is saved")
    t.eq((adopt(bare, {}).json, adopt(bare, {"markdown": ["not", "text"]}).status, adopt("no-such-doc", {}).status), ({"adopted": [], "missing": []}, 400, 404), "with nothing given the document's own text is read")
    full = "---\ntitle: Saved\ntarget: fa\n---\n\n![](audio/one-111111.mp3)\n"
    r = d.post("/studio/api/docs", {"markdown": full})
    new = r.json["meta"]["id"]
    t.eq((r.status, files(store, new)), (201, ["one-111111.mp3"]), "a new document brings its clips in")
    t.eq((d.put("/studio/api/docs/" + new, {"markdown": full + "\n![](audio/two-222222.wav)\n"}).status, files(store, new)), (200, ["one-111111.mp3", "two-222222.wav"]), "and so does a save")


@test("a tray that cannot be read never fails a save")
def _(t):
    d, store, _tray = stand(t)
    one = doc(store, title="First")
    text = "---\ntitle: First\ntarget: fa\n---\n\n![](audio/one-111111.mp3)\n"
    with mock.patch.object(store, "adopt_media", side_effect=OSError("the tray is unreadable")):
        r = d.put("/studio/api/docs/" + one, {"markdown": text})
        n = d.post("/studio/api/docs", {"markdown": text.replace("First", "Second")})
    t.eq((r.status, store.get(one)[1] == text, n.status), (200, True, 201), "the document is saved, a new one too")
    t.has(r.printed + n.printed, "the tray is unreadable", "and the log says what went wrong")


# ---------------------------------------------------------------- the layout
NUMBERED = """---
title: Numbers
target: fa
---

![first picture](images/a.png)

:::exercise flashcard
card-type: jolly
front-primary: |
  ![inside picture](images/in.png)

  ![inside recording](audio/in.mp3)
front-secondary: x
back-primary: y
back-secondary: z
:::

![a recording](audio/rec.mp3){width=50 align=center offset=0 start=1.5 end=3}

> a box
>
> ![boxed picture](images/b.png)
>
> :::exercise flashcard
> card-type: jolly
> front-primary: |
>   ![boxed inside](images/bin.png)
> front-secondary: x
> back-primary: y
> back-secondary: z
> :::
>
> ![after the boxed card](images/c.png)

@[a video](https://www.youtube.com/watch?v=dQw4w9WgXcQ){start=10 end=20}

> > ![nested](images/n.png)

![last picture](images/z.png)
"""
# an exercise nobody closed ends with its box, or with the document
OPEN = """> :::exercise flashcard
> card-type: jolly
> front-primary: |
>   ![in the open card](images/u.png)

![after the box](images/after.png)

:::exercise flashcard
front-primary: |
  ![never closed](images/x.png)

![still inside](images/y.png)
"""


def layout(src, *a, **k):
    """The one line a layout changed."""
    import store
    out = store.image_layout_markdown(src, *a, **k)
    lines = [b for a_, b in zip(src.split("\n"), out.split("\n")) if a_ != b]
    return lines[0] if len(lines) == 1 else lines


@test("a stretch of a recording, kept to the hundredth")
def _(t):
    d, store, _tray = stand(t)
    import htmlgen
    src, at = "text\n\n![a word](audio/word.mp3)\n", "![a word](audio/word.mp3)"
    t.eq(layout(src, 0, 60, "center", 0, start=65.5, end=69.254), at + "{width=60 align=center offset=0 start=65.5 end=69.25}", "a start and an end are kept in hundredths")
    t.eq(layout(src, 0, 40, "right", 10), at + "{width=40 align=right offset=10}", "with neither, only the layout is written")
    ends = {(2, 1.5): " start=2", (None, 0): "", (None, 0.004): "", (None, -3): "", (0, 0): " start=0", (None, 0.3): " end=0.3", (0.5, 0.504): " start=0.5"}
    t.eq({k: layout(src, 0, 50, "left", 0, start=k[0], end=k[1]) for k in ends}, {k: at + "{width=50 align=left offset=0%s}" % v for k, v in ends.items()}, "an end at the start or before it is dropped: it would never play")
    pages = [htmlgen.render_document(store.image_layout_markdown(src, 0, 50, "left", 0, start=a, end=b), asset_base="/m/")["html"] for a, b in ends]
    t.eq([re.findall(r'data-end="0"|#t=[\d.]*,0"', p) for p in pages], [[]] * len(pages), "and no page is drawn that asks for one")
    t.lacks(refused(store, lambda: store.image_layout_markdown(src, 0, 60, "left", 0, start=float("nan"))), "taken", "a time that is no number is refused")
    pure = lambda **k: d.post("/studio/api/image-layout", {"markdown": "![w](audio/w.mp3)", "index": 0, "width": 60, "align": "center", "offset": 0, **k})
    t.eq((pure(start="1.25", end=2.5).json, pure(start="1:05").status), ({"markdown": "![w](audio/w.mp3){width=60 align=center offset=0 start=1.25 end=2.5}"}, 400), "the editor's own question is answered so")
    one = doc(store, "\n![a picture](images/p.png)\n\n![a word](audio/word.mp3)\n")
    r = d.post("/studio/api/docs/%s/image-layout" % one, {"index": 1, "width": 50, "align": "center", "offset": 0, "start": 1.5, "end": "3.25"})
    fig = re.search(r'<figure class="img audio[^"]*"[^>]*>', d.get("/studio/doc/" + one).text)
    t.eq((r.status, at + "{width=50 align=center offset=0 start=1.5 end=3.25}" in store.get(one)[1], [x in fig.group(0) for x in ('data-idx="1"', 'data-start="1.5"', 'data-end="3.25"')]), (200, True, [True] * 3),
         "a layout saved from the page is in the document, and the page plays that stretch")
    video = "@[v](https://youtu.be/dQw4w9WgXcQ)\n\n![p](images/p.png)\n"
    t.eq([layout(video, 0, 70, "center", 0, start=116.7, end=140.2)] + [layout(video, 0, 70, "center", 0, end=e) for e in (0, 0.7, -3)],
         ["@[v](https://youtu.be/dQw4w9WgXcQ){width=70 align=center offset=0 start=116 end=140}"] + ["@[v](https://youtu.be/dQw4w9WgXcQ){width=70 align=center offset=0}"] * 3, "a video keeps whole seconds")
    t.eq(layout(video, 1, 70, "center", 0, start=1.5, end=3), "![p](images/p.png){width=70 align=center offset=0}", "and a picture has no stretch")


@test("the picture, recording or video laid out is the one clicked")
def _(t):
    _d, store, _tray = stand(t)
    import htmlgen

    def numbered(src):
        """Each figure of the page by the number its panel sends."""
        found = {}
        for fig in re.findall(r"<figure\b[^>]*>.*?</figure>", htmlgen.render_document(src, asset_base="/m/")["html"], re.S):
            i, cap = re.search(r'data-idx="(\d+)"', fig), re.search(r"<figcaption>(.*?)</figcaption>", fig, re.S)
            if i:
                found[int(i.group(1))] = re.sub(r"<[^>]+>", "", cap.group(1)) if cap else ""
        return found
    names = ["first picture", "a recording", "boxed picture", "after the boxed card", "a video", "nested", "last picture"]
    t.eq(numbered(NUMBERED), dict(enumerate(names)), "the page numbers its pictures, recordings and videos in order, and none of a card's")
    t.eq([re.search(r"\[([^\]]+)\]", layout(NUMBERED, i, 33, "right", 0)).group(1) for i in range(len(names))], names, "and the layout of each number changes that one's line")
    t.eq(layout(NUMBERED, 5, 33, "right", 0), "> > ![nested](images/n.png){width=33 align=right offset=0}", "in a box in a box, its marks stay")
    t.lacks(refused(store, store.image_layout_markdown, NUMBERED, len(names), 33, "right", 0), "taken", "a number no figure has changes nothing")
    t.eq((numbered(OPEN), layout(OPEN, 0, 50, "left", 0), refused(store, store.image_layout_markdown, OPEN, 1, 50, "left", 0).startswith("taken")),
         ({0: "after the box"}, "![after the box](images/after.png){width=50 align=left offset=0}", False), "an exercise nobody closed ends with its box, or with the document, for both")


# ---------------------------------------------------------------- the routes
def alone(method, path, headers=(), body=b""):
    """The studio run on its own, asked: server.py's handler, not serve.py's."""
    import server
    h = {"Host": "127.0.0.1:8000", "Connection": "close", **({"Content-Length": str(len(body))} if body else {}), **dict(headers)}
    wire = door._Wire(("%s %s HTTP/1.1\r\n" % (method, path) + "".join("%s: %s\r\n" % kv for kv in h.items()) + "\r\n").encode() + body)
    with mock.patch.object(server.Handler, "log_message", lambda *a: None):
        server.Handler(wire, ("127.0.0.1", 50000), door._Nobody())
    return door.Answer(bytes(wire.heard))


@test("a recording sent, listed, played and deleted, by the page's questions")
def _(t):
    import server
    d, store, _tray = stand(t)
    one = doc(store, "\n![](audio/word.mp3)\n")
    api = "/studio/api/docs/%s/audio" % one
    r = made(d, one, "Word.mp3", MP3)
    t.eq((r.status, r.json), (201, {"name": "word.mp3", "path": "audio/word.mp3", "url": "/studio/media/%s/audio/word.mp3" % one}), "a recording sent is answered with where it is")
    t.eq(d.get(api).json, {"audio": [{"name": "word.mp3", "size": len(MP3), "referenced": True}]}, "and is in the list")
    t.eq((d.get(r.json["url"]).body == MP3, d.delete(api + "/word.mp3").json, d.get(r.json["url"]).status, d.get(api).json), (True, {"ok": True}, 404, {"audio": []}), "it is given whole, and once deleted it is nowhere")
    t.eq([(x.status, x.json) for x in (made(d, one, "x.mp3", PNG), made(d, one, "x.mp3", b""))], [(400, {"error": SAYS}), (400, {"error": "empty upload"})], "what is refused is refused in its words")
    t.eq([made(d, "no-such-doc", "x.mp3", MP3).status, d.get("/studio/api/docs/no-such-doc/audio").status, d.delete(api + "/gone.mp3").status], [404] * 3, "a document or a recording that is not there is not found")
    paths = ["/studio/media/%s/audio/%s" % (one, x) for x in ("../source.md", "..%2Fsource.md", ".hidden.mp3", "source.md", "")] + ["/studio/media/no-such-doc/audio/word.mp3"]
    t.eq({p: (d.get(p).status, b"about cats" in d.get(p).body) for p in paths}, {p: (404, False) for p in paths}, "and no address gives another file")
    t.eq(files(store, one), [], "nothing of all this is left in the document")
    for ext, x in KINDS.items():
        made(d, one, "tone." + ext, x)
    got = {ext: d.get("/studio/media/%s/audio/tone.%s" % (one, ext)) for ext in KINDS}
    t.eq({e: (r.headers["content-type"], r.body == KINDS[e]) for e, r in got.items()}, {e: (TYPES[e], True) for e in KINDS}, "a recording of every kind is given as what it is")
    was = server.use_mount("/books/english/mini-en/notes", html_only=True)
    try:
        r = alone("POST", "/api/docs/%s/audio?name=w.ogg" % one, {"Origin": "http://127.0.0.1:8000"}, OGG)
    finally:
        server.restore_mount(was)
    t.eq(r.json["url"], "/books/english/mini-en/notes/media/%s/audio/w.ogg" % one, "a note of a book's keeps its recordings at the note's own address")


LONG = "9" * 4301                       # more digits than Python reads as a number
WHOLE = (None, "items=0-9", "abc", "bytes=", "bytes=a-b", "bytes= 0-5", "Bytes=0-5", "bytes=%s-" % LONG, "bytes=-%s" % LONG, "bytes=0-%s" % LONG)


@test("a stretch of a file, as a player asks for it")
def _(t):
    d, store, _tray = stand(t)
    import server
    want = {"bytes=0-99": (0, 99), "bytes=0-": (0, 999), "bytes=500-": (500, 999), "bytes=-10": (990, 999), "bytes=-5000": (0, 999), "bytes=900-5000": (900, 999), "bytes=999-999": (999, 999),
            "bytes=0-1,5-6": (0, 1), "bytes=0-5x": (0, 5), "bytes=-" + "9" * 40: (0, 999), "bytes=1000-": None, "bytes=500000-": None, "bytes=-0": None, "bytes=20-10": None, "bytes=-": None, "bytes=%s-" % ("9" * 40): None}

    def said(fn, header, size=1000):
        try:
            return fn(header, size)
        except ValueError:
            return "whole"
    for name, fn in (("the studio", server.byte_range), ("Parseh", d.serve.byte_range)):
        t.eq({h: said(fn, h) for h in want}, want, name + " gives the stretch asked for, as much of it as there is")
        t.eq([said(fn, h) for h in WHOLE], ["whole"] * len(WHOLE), name + " takes what is no stretch for no question at all")
        t.eq([said(fn, "bytes=0-", n) for n in (1, 0)], [(0, 0), None], name + " knows a file of one byte, and an empty one")
    one = doc(store, "\n![](audio/tone.mp3)\n")
    made(d, one, "tone.mp3", MP3)
    n, url = len(MP3), "/media/%s/audio/tone.mp3" % one
    inside = lambda method, path, h: d.ask(method, "/studio" + path, headers=h)
    for name, ask in (("in Parseh", inside), ("in the studio on its own", alone)):
        def got(header, method="GET"):
            r = ask(method, url, {"Range": header} if header else {})
            return r.status, r.headers.get("content-range"), int(r.headers["content-length"]), r.body
        t.eq(got(None), (200, None, n, MP3), name + ", a recording is given whole")
        t.eq([got(h) for h in ("bytes=0-99", "bytes=-10", "bytes=1000-", "bytes=0-1,4-5")],
             [(206, "bytes %d-%d/%d" % (a, b - 1, n), b - a, MP3[a:b]) for a, b in ((0, 100), (n - 10, n), (1000, n), (0, 2))], name + ", or by the stretch: what a player asks to begin in the middle")
        t.eq((got("bytes=500000-"), got("bytes=10-19", "HEAD")), ((416, "bytes */%d" % n, 0, b""), (206, "bytes 10-19/%d" % n, 10, b"")), name + ", one past the end is refused, and one only asked about sends nothing")
        t.eq([got(h)[:3] for h in WHOLE[1:]], [(200, None, n)] * (len(WHOLE) - 1), name + ", an odd question is answered with the whole of it")
        r = ask("GET", url, {})
        t.eq((r.headers["content-type"], r.headers["accept-ranges"]), ("audio/mpeg", "bytes"), name + ", it says that it can be asked by the stretch")
        source = (store.doc_dir(one) / "source.md").read_bytes()
        down = [ask("GET", "/download/%s/md" % one, {"Range": h}) for h in ("bytes=0-9", "bytes=-5", "bytes=999999-", "bytes=abc")]
        t.eq([(r.status, r.body == source, r.headers.get("content-range"), r.headers["content-disposition"].startswith("attachment; ")) for r in down], [(200, True, None, True)] * 4, name + ", a download is always whole")
        r = ask("GET", "/download/%s/zip" % one, {"Range": "bytes=0-9"})
        t.eq((r.status, r.headers["content-type"], "audio/tone.mp3" in zipped(r.body).namelist()), (200, "application/zip", True), name + ", a zip too, with the recording in it")


@test("the clip tray is a folder of Parseh's")
def _(t):
    import importlib.util
    spec = importlib.util.spec_from_file_location("store_fresh", ROOT / "markdown" / "app" / "store.py")
    fresh = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fresh)
    t.eq(Path(fresh.CLIPS_DIR), ROOT / "clips", "it is clips/, beside the books")
