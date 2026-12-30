# SPDX-License-Identifier: GPL-3.0-or-later
"""THE CLIP TRAY (lib/clips.py) and its doors (serve.py): what is kept, under which name, what is listed, served and deleted, and
what a cut out of a book's recording or a film is told.

The sound itself is cut by ffmpeg, a program: here Parseh asks for the cut and a file comes back; that the file holds the
sound from its first moment is journey/videos-sound.mjs's."""
import base64
import json
import os
import re
import shutil
import time
import urllib.parse
import wave

import audiofile
import clips
from fn import ROOT, test

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x00" + bytes(range(256)) * 4
BOOK, FILM, TUBE = "/books/english/mini-en/reader/__clip/", "street-market-a1b2c3", "eN5wX7zA9bC"

NOW = lambda: time.strftime("%Y-%m-%d %H:%M:%S")
MOST, PLAYS = audiofile.MAX_BYTES, clips.plays


def tray(t, ffmpeg=None, holds=2.0):
    """An empty tray; with `ffmpeg`, a stand-in for the program that keeps what it was asked and finds `holds` seconds"""
    clips.set_dir(t.tmp / "tray")
    asked, audiofile.MAX_BYTES = [], MOST
    audiofile.ffmpeg = lambda: "ffmpeg" if ffmpeg else None
    audiofile.best_output = lambda: (".mp3", [])

    def wrote(what, src, out, *a):
        asked.append((what, os.path.basename(str(src))) + a)
        with open(out + ".mp3", "wb") as f:
            f.write(MP3)
        return out + ".mp3"
    if ffmpeg:
        audiofile.extract = lambda src, s, e, out: wrote("cut", src, out, s, e)
        audiofile.transcode = lambda src, out: wrote("again", src, out)
        audiofile.peaks = lambda src, s, e, n: asked.append(("peaks", os.path.basename(src), s, e, n)) or [1.0] * n
        clips.plays = lambda _p: holds
    return asked


def disk():
    return sorted(os.listdir(clips.DIR)) if os.path.isdir(clips.DIR) else []


def wav(p, seconds):
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"\x20\x00" * int(8000 * seconds))
    return p.read_bytes()


def said(fn, *a):
    try:
        fn(*a)
        return "nothing"
    except clips.ClipError as e:
        return str(e)


@test("a recording kept")
def _(t):
    tray(t, ffmpeg=True)
    rec = clips.save_audio(MP3, "Hello World!", {"lang": "en", "label": "1.2", "text": "Hello, world.", "source": {"kind": "book", "narration": "n1", "start": 1.5, "junk": "dropped", "end": True}})
    stem = re.match(r"^(.*)-[0-9a-f]{6}\.mp3$", rec["name"])
    t.eq((stem and stem[1], disk()), ("hello-world", sorted([rec["name"], rec["name"] + ".json"])), "under a name made of its words, which can be pasted anywhere")
    with open(clips.path(rec["name"]), "rb") as f:
        t.eq(f.read(), MP3, "an MP3 as it came")
    t.eq([rec[k] for k in ("kind", "path", "url", "size", "lang", "label", "text", "duration")], ["audio", "audio/" + rec["name"], "/clips/media/" + rec["name"], len(MP3), "en", "1.2", "Hello, world.", 2.0], "with what it is, where, and how long")
    t.eq(rec["source"], {"kind": "book", "narration": "n1", "start": 1.5}, "and where it comes from: only what is known of a source")
    t.eq((rec["created"], clips.record(rec["name"])), (NOW(), rec), "read back, it is the same")
    t.ok(clips.save_audio(MP3, "Hello World!", {})["name"] != rec["name"], "the same recording kept again is another clip")
    name = clips.save_audio(MP3, "سلام", {"lang": "fa"})["name"]
    t.ok(name.startswith("clip-"), "words in another script: the name is clip-…", name)


@test("a browser's recording")
def _(t):
    asked = tray(t, ffmpeg=True)
    for name, data in (("wav", wav(t.tmp / "a.wav", 1)), ("webm", b"\x1aE\xdf\xa3" + b"\x42\x82\x84webm" + bytes(40))):
        rec = clips.save_audio(data, "said", {})
        t.eq((rec["name"][-4:], [a[0] for a in asked], [n for n in disk() if n.startswith(".")]), (".mp3", ["again"], []), "%s: made into the format that plays everywhere, and nothing left beside it" % name)
        asked.clear()
    tray(t, ffmpeg=True, holds=0.0)
    before = disk()
    t.eq((said(clips.save_audio, MP3, "x", {}), disk()), ("the recording holds no sound", before), "one with no sound in it is refused, and nothing is kept")
    tray(t)
    clips.plays = PLAYS
    data = wav(t.tmp / "b.wav", 1)
    rec = clips.save_audio(data, "word", {})
    with open(clips.path(rec["name"]), "rb") as f:
        t.eq((rec["name"][-4:], f.read() == data, rec["duration"]), (".wav", True, 1.0), "without ffmpeg a WAV is kept as it is, with its length")
    t.eq(said(clips.save_audio, wav(t.tmp / "c.wav", 0), "nothing", {}), "the recording holds no sound", "and an empty one is refused there too")


@test("what is not a recording or a picture")
def _(t):
    tray(t)
    t.eq([said(clips.save_audio, x, "x", {}) for x in (b"", PNG)], ["empty upload", "only MP3, M4A, AAC, Ogg, Opus, WAV, FLAC and WebM recordings are supported"], "a recording: nothing, or a picture: refused, and told what can be")
    audiofile.MAX_BYTES = 16
    t.eq(said(clips.save_audio, MP3, "x", {}), "recording larger than 30 MB", "too large: said")
    url = "data:image/png;base64," + base64.b64encode(PNG).decode()
    names = []
    for data in (PNG, url, url.encode()):
        names.append(clips.save_image(data, "Frame at 0:12", {})["name"])
        with open(clips.path(names[-1]), "rb") as f:
            names[-1] = (names[-1][:14], names[-1][-4:], f.read() == PNG)
    t.eq(names, [("frame-at-0-12-", ".png", True)] * 3, "a picture, or the address a page draws one with, is kept as the picture")
    rec = clips.save_image(b"\xff\xd8\xff\xe0" + bytes(100), "", {})
    t.eq((rec["name"][:5], rec["name"][-4:], rec["kind"], rec["path"], "duration" in rec), ("clip-", ".jpg", "image", "images/" + rec["name"], False), "a JPEG too")
    before = disk()
    bad = (b"GIF89a....", b"%PDF-1.4", "data:text/html;base64,PHNjcmlwdD4=", b"", 42)
    t.eq(([x for x in bad if said(clips.save_image, x, "x", {}) == "nothing"], disk()), ([], before), "anything else is refused, and nothing is written")


@test("a cut")
def _(t):
    asked = tray(t, ffmpeg=True, holds=2.44)
    (t.tmp / "six.mp3").write_bytes(MP3)
    src = str(t.tmp / "six.mp3")
    rec = clips.cut(src, 1.0, 3.5, "The wind", {"lang": "en", "source": {"kind": "book", "narration": "n1"}})
    t.eq((asked, rec["name"][:9], rec["duration"], rec["source"]), ([("cut", "six.mp3", 1.0, 3.5)], "the-wind-", 2.44, {"kind": "book", "narration": "n1", "start": 1.0, "end": 3.5}), "the stretch asked for, as long as the sound it holds, and where it was cut")
    left = disk()
    bad = ((1.5, 1.0, "the end must come after the start"), (1, 1, "the end must come after the start"), ("a", 2, "start and end must be numbers of seconds"), (float("nan"), 1, "start and end must be numbers of seconds"),
           (True, 2, "start and end must be numbers of seconds"), (0, 301, "a clip is at most 300 seconds long"))
    t.eq([said(clips.cut, src, s, e) for s, e, _w in bad], [w for _s, _e, w in bad], "an end before the start, no number, more than five minutes: refused in words")
    t.eq(said(clips.cut, str(t.tmp / "gone.mp3"), 0, 1), "the recording is not on this machine", "a recording that is not here: said")
    clips.plays = lambda _p: 0.0
    t.eq((said(clips.cut, src, 10, 11), disk()), ("there is no sound at 10.00 s: the recording ends before it", left), "past the end of the recording: said, and nothing is left")
    audiofile.ffmpeg = lambda: None
    t.eq(said(clips.cut, src, 0, 1), "ffmpeg is not installed", "without ffmpeg: said")


def put(name, lang, created, at=None):
    os.makedirs(clips.DIR, exist_ok=True)
    p = os.path.join(clips.DIR, name)
    with open(p, "wb") as f:
        f.write(PNG if name.endswith(".png") else MP3)
    if created:
        with open(p + ".json", "w", encoding="utf-8") as f:
            json.dump({"lang": lang, "label": name, "created": created}, f)
    if at:
        os.utime(p, (at, at))


@test("the tray's list")
def _(t):
    tray(t)
    t.eq((clips.listing(), clips.empty()), ([], 0), "no tray yet: nothing to show, nothing to take away")
    put("old-aaaaaa.mp3", "en", "2026-01-01 10:00:00")
    put("new-bbbbbb.mp3", "fa", "2026-09-01 10:00:00", 1000)
    put("mid-cccccc.png", "en", "2026-05-01 10:00:00")
    put("newer-dddddd.mp3", "fa", "2026-09-01 10:00:00", 2000)
    for junk in ("README.md", ".part-0123.mp3", "x.txt", "Upper-dddddd.mp3", "orphan-eeeeee.mp3.json"):
        with open(os.path.join(clips.DIR, junk), "wb") as f:
            f.write(b"keep")
    os.mkdir(os.path.join(clips.DIR, "sub"))
    names = lambda **k: [r["name"].split("-")[0] for r in clips.listing(**k)]
    t.eq(names(), ["newer", "new", "mid", "old"], "the newest first, two of one second in the order they were made, and nothing that is no clip")
    t.eq((names(kind="audio"), names(kind="image"), names(lang="en"), names(lang="en", kind="audio"), names(lang="ja")), (["newer", "new", "old"], ["mid"], ["mid", "old"], ["old"], []), "of one kind, of one language, or both")
    put("dropped-abcdef.mp3", "", None)
    rec = next(r for r in clips.listing() if r["name"].startswith("dropped"))
    t.eq((rec["lang"], rec["label"], rec["source"], bool(re.match(r"\d{4}-\d\d-\d\d ", rec["created"]))), ("", "", {}, True), "a file put there by hand is listed, with its own day")
    before = disk()
    for bad in ("../secret.mp3", "sub/old-aaaaaa.mp3", "old-aaaaaa.mp3.json", "Upper-dddddd.mp3", "missing-ffffff.mp3", "", ".part-0123.mp3", None, "..", "/etc/passwd"):
        for fn in (clips.path, clips.delete):
            try:
                fn(bad)
                t.ok(False, "no name but a clip's opens or deletes anything", bad)
            except KeyError:
                pass
    t.eq(disk(), before, "no name but a clip's opens or deletes anything")
    clips.delete("old-aaaaaa.mp3")
    t.eq(sorted(set(before) - set(disk())), ["old-aaaaaa.mp3", "old-aaaaaa.mp3.json"], "a clip deleted goes with what was written of it")
    t.eq((clips.empty(), disk(), clips.listing()), (4, [".part-0123.mp3", "README.md", "Upper-dddddd.mp3", "orphan-eeeeee.mp3.json", "sub", "x.txt"], []), "the tray emptied: every clip goes, and nothing else")


def hub(t, **k):
    """The hub on a tree with a book of two recordings, a film and a YouTube video -> (its door, what ffmpeg is asked)"""
    door = t.door()
    root = door.tree / "root"
    book = root / "books/english/mini-en"
    shutil.copytree(ROOT / "tests/fixtures/books/english/mini-en", book, ignore=shutil.ignore_patterns("reader"))
    (book / "audio").mkdir()
    for name in ("part1.mp3", "part2.mp3"):
        (book / "audio" / name).write_bytes(MP3)
    import books
    import texparse
    b = books.Book(str(book))
    labels = [x.num for ch in texparse.parse_book(b.main, b.lang) for pp in ch.paragraphs for x in pp.subs]
    door.serve.set_narrations(b, [{"id": "n%d" % (n + 1), "audio": "audio/part%d.mp3" % (n + 1), "transcript": "", "from": labels[n], "to": labels[n] if not n else ""} for n in (0, 1)])
    v = root / "youtube/videos/english" / FILM
    v.mkdir(parents=True)
    (v / "media.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42" + bytes(64))
    (v / "video.json").write_text(json.dumps({"id": FILM, "url": "", "title": "Street market", "language": "en", "gloss": "en"}), encoding="utf-8")
    shutil.copytree(ROOT / "tests/fixtures/videos/english" / TUBE, v.parent / TUBE)
    return door, tray(t, **dict({"ffmpeg": True}, **k))


@test("the tray's doors")
def _(t):
    door, _asked = hub(t)
    r = door.post("/clips/api/upload?kind=audio&hint=Good%20morning&lang=en&label=0%3A12&text=Good%20morning.", MP3)
    clip = r.json["clip"]
    t.eq((r.status, clip["name"][:13], clip["lang"], clip["label"], clip["text"]), (201, "good-morning-", "en", "0:12", "Good morning."), "a recording sent is kept, with its language, its place and its words")
    img = door.post("/clips/api/upload?kind=image&hint=frame&lang=fa", ("data:image/png;base64," + base64.b64encode(PNG).decode()).encode()).json["clip"]
    before = disk()
    got = [door.post("/clips/api/upload?kind=" + k, b) for k, b in (("audio", PNG), ("image", MP3), ("audio", b""), ("video", MP3))]
    t.eq(([(r.status, r.json["ok"], bool(r.json["error"])) for r in got], disk()), ([(400, False, True)] * 4, before), "what is not what it says is refused, and nothing is written")
    lists = lambda q: [c["name"] for c in door.get("/clips/api/list" + q).json["clips"]]
    t.eq((sorted(lists("")), lists("?kind=audio&lang=en"), lists("?lang=ja"), door.get("/clips/api/list?kind=nope").status), (sorted([img["name"], clip["name"]]), [clip["name"]], [], 400), "the list, whole or narrowed")
    t.eq((door.get("/clips/api/status").json, setattr(audiofile, "ffmpeg", lambda: None), door.get("/clips/api/status").json), ({"ok": True, "ffmpeg": True, "format": ".mp3"}, None, {"ok": True, "ffmpeg": False, "format": None}), "whether this computer can cut is said")
    bad = ["/clips/media/images/" + clip["name"], "/clips/media/audio/" + img["name"], "/clips/media/..%2fup.wav", "/clips/media/%2e%2e", "/clips/media/nope-abcdef.mp3", "/clips/media/" + clip["name"] + ".json"]
    t.eq([p for p in bad if door.get(p).status != 404] + [p for p in ("/clips/api/..%2f..%2fserve.py", "/clips/api/nope-abcdef.mp3") if door.delete(p).status != 404], [], "nothing but a clip, by its own kind, can be opened or deleted")
    t.eq((door.delete("/clips/api/" + clip["name"]).json, door.get(clip["url"]).status, disk()), ({"ok": True}, 404, sorted([img["name"], img["name"] + ".json"])), "a clip deleted from the page is gone")
    t.eq((door.post(clip["url"], b"x").status, door.get("/clips/api/empty").status, door.post("/clips/").status, door.get("/clips/api/preview").status), (405, 405, 405, 405), "a page opened by its address deletes nothing")


@test("a recording in pieces, as a player asks")
def _(t):
    door, _asked = hub(t)
    clip = door.post("/clips/api/upload?kind=audio&hint=a", MP3).json["clip"]
    n = len(MP3)
    import store
    doc = store.create("---\ntitle: Clips\ntarget: en\n---\n\nText.\n")["id"]
    places = {"a clip": clip["url"], "a clip by its kind": "/clips/media/audio/" + clip["name"], "a book's recording": "/books/english/mini-en/audio/part1.mp3",
              "a document's recording": "/studio/media/%s/audio/%s" % (doc, store.save_audio(doc, "word.mp3", MP3))}
    for what, url in places.items():
        def ask(rng, method="GET"):
            r = door.ask(method, url, headers={"Range": rng} if rng else {})
            return r.status, r.headers.get("content-range"), r.body
        whole = door.get(url)
        t.eq((whole.status, whole.body == MP3, whole.headers["content-type"], whole.headers["accept-ranges"]), (200, True, "audio/mpeg", "bytes"), "%s: whole, and it is said that it can be had in pieces" % what)
        t.eq([ask("bytes=10-99"), ask("bytes=-50"), ask("bytes=%d-" % (n - 7))], [(206, "bytes 10-99/%d" % n, MP3[10:100]), (206, "bytes %d-%d/%d" % (n - 50, n - 1, n), MP3[-50:]), (206, "bytes %d-%d/%d" % (n - 7, n - 1, n), MP3[-7:])], "%s: the piece asked for" % what)
        t.eq(ask("bytes=%d-" % n)[:2], (416, "bytes */%d" % n), "%s: past its end there is nothing" % what)
        t.eq([ask(x) for x in ("items=0-1", "Bytes=0-1", "bytes=abc")], [(200, None, MP3)] * 3, "%s: what is no piece is answered with the whole" % what)
        r = door.ask("HEAD", url, headers={"Range": "bytes=0-9"})
        t.eq((r.status, r.headers["content-length"], r.body), (206, "10", b""), "%s: only asked about, it sends no sound" % what)


@test("the tray's page")
def _(t):
    door, _asked = hub(t)
    sound = door.post("/clips/api/upload?kind=audio&hint=said&lang=fa&text=%3Cb%3Ehi%3C%2Fb%3E", MP3).json["clip"]
    frame = clips.save_image(PNG, "frame", {"lang": "it", "source": {"title": "A & B", "url": "javascript:alert(1)"}})
    page = door.get("/clips/").text
    t.eq((door.get("/clips").status, sorted(re.findall(r'<div class="crow" data-name="([^"]+)"', page)), 'id="empty-tray"' in page), (302, sorted([frame["name"], sound["name"]]), True), "every clip has its row, and there is a button to empty the tray")
    t.has(page, '<audio controls preload="none" src="/clips/media/%s">' % sound["name"], "a recording can be heard there")
    t.has(page, '<img src="/clips/media/%s"' % frame["name"], "a picture seen")
    t.eq(('&lt;b&gt;hi&lt;/b&gt;' in page, "<b>hi</b>" in page, "A &amp; B" in page), (True, False, True), "its words are shown as they are written")
    linked = {}
    for link in ("/books/english/x/reader/#p3", "https://www.youtube.com/watch?v=x", "//elsewhere.example/", "http://elsewhere.example/", "javascript:alert(1)"):
        rec = clips.save_image(PNG, "linked", {"source": {"title": "Where", "url": link}})
        row = door.get("/clips/").text.split('data-name="%s"' % rec["name"])[1].split('class="crow"')[0]
        linked[link] = '<a href="%s">Where</a>' % link in row
        clips.delete(rec["name"])
    t.eq([k for k, v in linked.items() if v], ["/books/english/x/reader/#p3", "https://www.youtube.com/watch?v=x"], "where it comes from is a link into Parseh or to a safe address, and nothing else")
    count = lambda: re.sub(r"<[^>]+>", "", door.get("/__hub/counts").json["nclips"])
    was = count()
    t.eq((was, door.post("/clips/api/empty").json, count(), 'class="crow"' in door.get("/clips/").text), ("2 clips", {"ok": True, "deleted": 2}, "the tray is empty", False), "the front page says how many there are, and emptied, that there are none")


@test("a card shown before it is kept")
def _(t):
    door, _asked = hub(t)
    img = clips.save_image(PNG, "cat", {})
    card = lambda more: ":::exercise flashcard\ncard-type: vocab\ntarget: [cat]{tl}\nmeaning: gatto\n%s:::" % more
    r = door.post("/clips/api/preview", {"markdown": card("front-image: images/%s\nfront-audio: audio/word-abcdef.mp3\n" % img["name"]), "lang": "en"})
    html = r.json["html"]
    t.eq([x for x in ("ex-flashcard", 'src="/clips/media/images/%s"' % img["name"], 'src="/clips/media/audio/word-abcdef.mp3"', 'lang="en"') if x not in html], [], "with its picture and its sound out of the tray, in the language asked for")
    html = door.post("/clips/api/preview", {"markdown": card("context: the cat sat\ndirection: reverse\n"), "lang": "en"}).json["html"]
    asked, answered = html[html.index('<div class="ex-card-front">'):].split('<div class="ex-card-back"', 1)
    t.eq(("gatto" in asked, "the cat sat" in asked, "the cat sat" in answered), (True, False, True), "a card turned round has its example on the side that answers")
    t.eq(door.post("/clips/api/preview", {"markdown": 12}).status, 400, "what is no card is refused")


@test("a cut out of a book's recording")
def _(t):
    door, asked = hub(t)
    r = door.post(BOOK + "cut", {"narration": "n2", "start": 0.75, "end": 3.1, "lang": "en", "hint": "the clock", "label": "1.1", "text": "The clock ..."})
    clip = r.json["clip"]
    t.eq((r.status, asked, clip["name"][:10], clip["lang"], clip["label"]), (201, [("cut", "part2.mp3", 0.75, 3.1)], "the-clock-", "en", "1.1"), "from the recording named, at the times asked")
    t.eq({k: clip["source"][k] for k in ("kind", "book", "narration", "start", "end")}, {"kind": "book", "book": "/books/english/mini-en", "narration": "n2", "start": 0.75, "end": 3.1}, "it says which book and where")
    clip = door.post(BOOK + "cut", {"start": 0.2, "end": 0.9}).json["clip"]
    t.eq((clip["lang"], clip["source"]["narration"], clip["name"][:5]), ("en", "n1", "clip-"), "none named: the first one, in the book's language")
    asked.clear()
    r = door.post(BOOK + "peaks", {"narration": "n2", "start": -2, "end": 1, "buckets": 50}).json
    t.eq((asked, len(r["peaks"]), r["start"], r["end"]), ([("peaks", "part2.mp3", 0.0, 1.0, 50)], 50, 0.0, 1.0), "the drawing of its sound is of the recording named, from its beginning at the earliest")
    left = disk()
    bad = (({"narration": "n9", "start": 0, "end": 1}, "no recording 'n9'"), ({"narration": "n1", "start": 2, "end": 1}, "end must come after"), ({"narration": "n1", "start": "x", "end": 1}, "numbers of seconds"),
           ({"narration": "n1", "start": 0, "end": 400}, "at most"), ({"narration": ["n1"], "start": 0, "end": 1}, "recording's id"))
    got = [(door.post(BOOK + w, b), why) for w in ("cut", "peaks") for b, why in bad]
    t.eq([(r.status, why in r.json["error"]) for r, why in got], [(400, True)] * 10, "a recording there is not, times that are none: refused in words")
    t.eq((door.post("/books/english/nobook/reader/__clip/cut", {"start": 0, "end": 1}).status, door.post(BOOK + "cut", b"not json").status, door.get(BOOK + "cut").status), (404, 400, 404), "no such book, no question at all: refused")
    (door.tree / "root/books/english/mini-en/audio/part2.mp3").unlink()
    t.has(door.post(BOOK + "cut", {"narration": "n2", "start": 0, "end": 1}).json["error"], "not on this machine", "a recording whose file is gone: said")
    t.eq(disk(), left, "and nothing refused is written")


@test("numbers no recording has")
def _(t):
    door, asked = hub(t)
    raw = lambda path, text: door.post(path, text.encode())
    for n, want in (("NaN", 400), ("Infinity", 400), ("1e400", 400), ("-5", 1), ("1e300", 4000), ('"x"', 400), ("true", 400), ("null", 400)):
        r = raw(BOOK + "peaks", '{"narration": "n1", "start": 1, "end": 2, "buckets": %s}' % n)
        t.eq((r.status, len(r.json.get("peaks", []))), (200, want), "a drawing in %s parts is made in as many as can be" % n)
    huge = "9" * 400
    bodies = ['{"narration": "n1", "start": %s, "end": 2}' % huge, '{"narration": "n1", "start": 1, "end": %s}' % huge, '{"narration": "n1", "start": NaN, "end": 2}']
    got = [raw(BOOK + w, b) for w in ("cut", "peaks") for b in bodies] + [raw("/youtube/api/clip", '{"video": "%s", "start": %s, "end": 2}' % (FILM, huge))]
    t.eq([(r.status, "numbers of seconds" in r.json["error"]) for r in got], [(400, True)] * 7, "a start or an end too long to be a number is refused in words")
    up = lambda source: door.post("/clips/api/upload?kind=image&hint=a&source=" + source, PNG)
    t.eq([(r.status, r.json["clip"]["source"]) for r in (up("[" * 30000), up(urllib.parse.quote('{"start": %s, "title": "t"}' % huge)))], [(201, {}), (201, {"title": "t"})], "a source nobody can read is no source, and the picture is kept")


@test("a cut out of a film")
def _(t):
    door, asked = hub(t)
    clip = door.post("/youtube/api/clip", {"video": FILM, "start": 1.5, "end": 3.0, "hint": "market", "label": "0:01"}).json["clip"]
    t.eq((asked, clip["lang"], clip["source"]), ([("cut", "media.mp4", 1.5, 3.0)], "en", {"kind": "film", "video": FILM, "title": "Street market", "url": "/youtube/v/%s/#t=1" % FILM, "start": 1.5, "end": 3.0}), "from its own file, with a link to the moment")
    left = disk()
    got = [door.post("/youtube/api/" + w, {"video": v, "start": 0, "end": 1}) for w in ("clip", "peaks") for v in (TUBE, "../../etc")]
    t.eq([(r.status, r.json["error"]) for r in got], [(400, "only a film on this machine can be cut"), (404, "no such video")] * 2, "a YouTube video has no file to cut: said")
    audiofile.ffmpeg = lambda: None
    got = [door.post(p, dict(b, start=1, end=2)).json for p, b in ((BOOK + "cut", {}), (BOOK + "peaks", {}), ("/youtube/api/clip", {"video": FILM}), ("/youtube/api/peaks", {"video": FILM}))]
    t.eq((got, disk()), ([{"ok": False, "error": "ffmpeg is not installed", "record": True}] * 4, left), "without ffmpeg the page is told to record it instead")


@test("a recording inside a note")
def _(t):
    import bundle
    t.eq(([e for e in audiofile.EXTS if "." + e not in bundle.NOTES_EXTS], ".svg" in bundle.NOTES_EXTS), ([], False), "a book or a video carries every kind of recording its notes can hold, and no drawing that could hold a program")
