# SPDX-License-Identifier: GPL-3.0-or-later
"""A FILM OR A SOUND OF ONE'S OWN (youtube/lib/filmkind.py, filmdoor.py; lib/bundle.py): what a file is taken for, how it becomes a
video's, how it is sent, served, carried and named.

What is inside a file is said by ffprobe and a playable copy is made by ffmpeg, two programs: here stand-ins read what the test wrote in
the file ("SOUND aac", "FILM"); that the programs say so of real files is journey/videos-sound.mjs's."""
import io
import json
import os
import re
import shutil
import time
import zipfile

import audiofile
import bundle
import filmkind
from fn import ROOT, test

TUBE = "eN5wX7zA9bC"
WORDS = (ROOT / "tests/fixtures/videos/english" / TUBE / "transcript.txt").read_text(encoding="utf-8")
SOUND, FILM, WMA, JUNK = b"SOUND mp3 " + bytes(500), b"FILM h264 " + bytes(900), b"SOUND wmav2 " + bytes(700), b"nothing anybody can read"


def programs(ffmpeg=True):
    """ffmpeg and ffprobe stood in for, or not installed -> what each was asked to look into"""
    looked = []

    def probe(path):
        looked.append(os.path.basename(path))
        with open(path, "rb") as f:
            kind, _, rest = f.read(40).partition(b" ")
        if kind not in (b"SOUND", b"FILM"):
            return None
        return {"video": kind == b"FILM", "audio": True, "acodec": rest.split(b" ")[0].decode() if kind == b"SOUND" else "aac", "seconds": 3.0}

    def convert(src, out):
        if not probe(src):
            raise ValueError("ffmpeg could not read this sound, so no playable copy was made")
        with open(out, "wb") as f:
            f.write(b"SOUND mp3 made of " + os.path.basename(src).encode())
    audiofile.ffmpeg = lambda: "ffmpeg" if ffmpeg else None
    audiofile.best_output = lambda: (".mp3", [])
    filmkind.ffprobe = lambda: "ffprobe" if ffmpeg else None
    filmkind.probe, filmkind._convert = probe if ffmpeg else lambda _p: None, convert
    return looked


def put(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return str(p)


def video(t, vid="v-a1b2c3", **more):
    d = t.tmp / "made" / vid
    put(d / "video.json", json.dumps(dict({"id": vid, "url": "", "title": "T", "language": "en", "gloss": "en"}, **more), indent=2).encode() + b"\n")
    return d


def holds(d):
    return sorted(n for n in os.listdir(d) if n.startswith("media"))


def meta(d):
    return json.loads((d / "video.json").read_text(encoding="utf-8"))


def why(fn, *a):
    try:
        fn(*a)
        return "nothing"
    except ValueError as e:
        return str(e)


@test("which files are a film or a sound")
def _(t):
    import ytpages
    programs()
    sounds = ".mp3 .m4a .aac .ogg .oga .opus .wav .flac .wma .aiff .aif .amr .mka .weba .caf".split()
    films = ".mp4 .m4v .webm .mkv .mov .avi .ogv".split()
    t.eq([e for e in sounds + films if not (bundle.is_media_name("media" + e) and bundle.is_media_name("media" + e.upper()))], [], "every kind there is, whatever the case of its name")
    no = ["media.html", "media.js", "media.svg", "media.txt", "media", "media.mp3.part", "media.mp3.html", "x.mp3", "media-orig.mp3", "media-new.mp3", "Media.mp3x"]
    t.eq([n for n in no if bundle.is_media_name(n)], [], "and nothing else is taken for one")
    t.eq([bundle.is_orig_name(n) for n in ("media-orig.wma", "media.wma", "media-orig.html")], [True, False, False], "what was kept of a sound before its copy is known by its own name")
    t.eq([e for e in sounds if e not in bundle.AUDIO_EXTS], [".wma", ".aiff", ".aif", ".amr", ".mka", ".weba", ".caf"], "a book's narration is taken only in the kinds every browser plays: no copy of it is made")
    taken = [e for e in sounds + films for p in [put(t.tmp / ("lesson" + e), b"x")] if ytpages.check_film(p) == ytpages.check_film('  "%s" ' % p) == (p, e)]
    t.eq(taken, sounds + films, "each is taken by its path, with the quotes a paste brings too")
    said = {e: why(ytpages.check_film, put(t.tmp / ("page" + e), b"x")) for e in (".html", ".js", ".svg", ".txt", ".exe", ".pdf", "")}
    t.eq([e for e, s in said.items() if not all(x in s for x in ("is not a video this can play", "sound", ".mp3", ".mp4"))], [], "a page, a program, a text: refused, and told what can be")
    t.eq([why(ytpages.check_film, x)[:15] for x in (None, "", "   ")] + ["no file at" in why(ytpages.check_film, str(t.tmp / "gone.mp3")), "has to be text" in why(ytpages.check_film, 5)], ["name the film: "[:15]] * 3 + [True, True], "no path, one that leads nowhere, no text: each said")


@test("a picture or a sound alone")
def _(t):
    d = video(t)
    t.eq(bundle.film_kind(str(d)), "", "no file: neither")
    got = {}
    for name, said in (("media.mp4", None), ("media.mkv", None), ("media.ogg", None), ("media.mp3", None), ("media.wma", None), ("media.ogg", "audio"), ("media.mp3", "video"), ("media.mp4", "hologram")):
        for old in holds(d):
            (d / old).unlink()
        put(d / name, b"")
        got[name, said] = bundle.film_kind(str(d), {"id": "x", **({"kind": said} if said else {})})
    t.eq(list(got.values()), ["video", "video", "video", "audio", "audio", "audio", "video", "video"], "what the video says of itself, and where it says nothing its file's name")
    t.eq([filmkind.kind_of(e, None) for e in (".mp3", ".wav", ".ogg", ".wma", ".mp4", ".mkv", ".webm")], ["audio"] * 4 + ["video"] * 3, "a new file nobody can look into: its name")
    t.eq([filmkind.kind_of(".mp4", {"video": False}), filmkind.kind_of(".ogg", {"video": True})], ["audio", "video"], "and where it can be looked into, what is inside")


@test("a file becomes the video's")
def _(t):
    import ytpages
    programs()
    ytpages.VIDEOS = str(t.tmp / "videos")
    src = put(t.tmp / "in.mp3", SOUND)
    for ext, data in ((".mp3", SOUND), (".m4a", b"SOUND aac "), (".wav", b"SOUND pcm_s16le "), (".ogg", b"SOUND vorbis "), (".flac", b"SOUND flac "), (".mp4", b"SOUND aac "), (".webm", b"SOUND opus ")):
        d = video(t, "keeps%s-a1b2c3" % ext[1:])
        got = ytpages.attach_film(str(d), put(t.tmp / ("a" + ext), data))
        t.eq((got["film"], got["kind"], got["converted"], got["original"], holds(d), (d / ("media" + ext)).read_bytes() == data, meta(d)["kind"]), ("media" + ext, "audio", False, "", ["media" + ext], True, "audio"), "%s with a sound alone: kept as it is, and the video says it is a sound" % ext)
    for ext, data in ((".wma", WMA), (".aiff", b"SOUND pcm_s16be "), (".mka", b"SOUND aac "), (".mkv", b"SOUND aac "), (".m4a", b"SOUND alac ")):
        d = video(t, "made%s-a1b2c3" % ext[1:])
        got = ytpages.attach_film(str(d), put(t.tmp / ("b" + ext), data))
        t.eq((got["film"], got["kind"], got["converted"], got["original"], holds(d), (d / ("media-orig" + ext)).read_bytes() == data), ("media.mp3", "audio", True, "media-orig" + ext, ["media-orig" + ext, "media.mp3"], True), "%s a browser cannot play (%s): a playable copy, and the file itself beside it" % (ext, data.decode().split()[1]))
    d = video(t)
    before = (d / "video.json").read_bytes()
    film = put(t.tmp / "film.mp4", FILM)
    got = ytpages.attach_film(str(d), film)
    t.eq((got["film"], got["kind"], (d / "video.json").read_bytes() == before), ("media.mp4", "video", True), "a film: nothing is written of it, as it always was")
    ytpages.attach_film(str(d), src)
    t.eq((holds(d), meta(d)["kind"]), (["media.mp3"], "audio"), "a sound put in a film's place: the film goes")
    ytpages.attach_film(str(d), put(t.tmp / "c.wma", WMA))
    ytpages.attach_film(str(d), src)
    t.eq(holds(d), ["media.mp3"], "another in the place of a copy: the copy's original goes with it")
    ytpages.attach_film(str(d), film)
    t.eq((holds(d), "kind" in meta(d)), (["media.mp4"], False), "and a film again: the video is no longer said to be a sound")
    t.eq(("ffmpeg could not read this sound" in why(ytpages.attach_film, str(d), put(t.tmp / "junk.wma", JUNK)), holds(d), "kind" in meta(d)), (True, ["media.mp4"], False), "a sound nobody can read: refused, and the video keeps the film it had")
    programs(ffmpeg=False)
    look = filmkind.look(put(t.tmp / "d.wma", WMA))
    got = ytpages.attach_film(str(d), str(t.tmp / "d.wma"))
    t.eq((look["kind"], look["playable"], look["copy"], got["film"], got["converted"], meta(d)["kind"]), ("audio", False, "none", "media.wma", False, "audio"), "without ffmpeg it is added as it is")
    t.ok("not installed" in look["note"] and "not installed" in got["note"], "and it is said, before and after, that it may stay silent", [look["note"], got["note"]])


@test("what was sent and waits")
def _(t):
    videos = str(t.tmp / "videos")
    here = t.tmp / "videos/.incoming"
    sent, mine, deep = put(here / "tok1/lesson.mp3", SOUND), put(t.tmp / "mine.mp3", SOUND), put(here / "tok2/a/b.mp3", SOUND)
    t.eq([filmkind.staged(p, videos) for p in (sent, mine, deep)], [True, False, False], "only a file that was sent is the server's to take away")
    filmkind.release(mine, videos)
    filmkind.release(sent, videos)
    t.eq((os.path.exists(mine), (here / "tok1").exists(), here.is_dir()), (True, False, True), "used, it goes with its folder; the person's own file stays")
    old, new = put(here / "old/a.mp3.part", b"half"), put(here / "new/a.mp3.part", b"half")
    past = time.time() - 3 * 86400
    for p in (old, os.path.dirname(old)):
        os.utime(p, (past, past))
    for p in (new, os.path.dirname(new)):
        os.utime(p, (time.time(), time.time()))
    filmkind.sweep(videos)
    t.eq((os.path.exists(old), os.path.exists(new)), (False, True), "never used, it goes after two days, and what is being written now stays")


def hub(t):
    """The hub with a YouTube video on its shelf, and the two programs stood in for -> (door, what they looked into, send, its waiting files)"""
    door = t.door()
    looked = programs()
    import filmdoor
    filmdoor._free = lambda _where: 10 ** 12
    videos = door.tree / "root/youtube/videos"
    shutil.copytree(ROOT / "tests/fixtures/videos/english" / TUBE, videos / "english" / TUBE)

    def send(name, data, more="", **k):
        return door.post("/youtube/api/film?name=" + name + more, data, headers=dict({"Content-Type": "application/octet-stream"}, **k))
    waits = lambda: sorted(str(p.relative_to(videos / ".incoming")) for p in (videos / ".incoming").rglob("*"))
    return door, looked, send, waits


def add(door, path, vid=None, **more):
    r = door.post("/youtube/api/local", dict({"path": path, "lang": "en", "gloss": "en", "transcript": WORDS}, **({"id": vid} if vid else {}), **more)).json
    return r, door.tree / "root/youtube/videos" / r["folder"] / r["id"]


@test("a file looked at before it is added")
def _(t):
    door, _looked, _send, waits = hub(t)
    import filmdoor
    look = lambda body: door.post("/youtube/api/film/look", body)
    want = {FILM: ("video", True, ""), SOUND: ("audio", True, ""), WMA: ("audio", False, "made")}
    for ext, data in ((".mp4", FILM), (".mp3", SOUND), (".wma", WMA)):
        r = look({"path": put(t.tmp / ("in" + ext), data)}).json
        t.eq((r["ok"], r["ext"], (r["kind"], r["playable"], r["copy"]), r["seconds"], r["bytes"], "playable copy" in r["note"]), (True, ext, want[data], 3.0, len(data), data is WMA), "%s: what it is, how long, how large, and what will be done" % ext)
    r = [look({"path": p}) for p in (str(t.tmp / "gone.mp3"), put(t.tmp / "x.txt", b"x"))]
    t.eq([(x.status, w in x.json["error"]) for x, w in zip(r, ("no file at", "is not a video this can play"))], [(400, True)] * 2, "one that is not there, or no film: said")
    r = look({"name": "lesson 1.MP3", "bytes": 5000000}).json
    t.eq((r["ok"], r["kind"], r["ext"], r["bytes"], r["free"]), (True, "audio", ".mp3", 5000000, 10 ** 12), "one about to be sent: its kind and the room there is")
    r = [look(b) for b in ({"name": "a.txt", "bytes": 10}, {"name": "a.mp3", "bytes": 0}, {"name": "a.mp3", "bytes": "10"}, {"name": "a.mp3", "bytes": True})]
    t.eq([(x.status, x.json["error"][:30]) for x in r], [(400, "name the file with its extension: a video"[:30])] + [(400, "that file is empty: nothing would be sent"[:30])] * 3, "no film, or nothing in it: refused before it is sent")
    filmdoor._free = lambda _where: 10 << 20
    r = look({"name": "a.mp4", "bytes": 900 << 20})
    t.eq((r.status, "no room on this computer's disk" in r.json["error"], "10 MB is free" in r.json["error"], waits()), (507, True, True, []), "no room for it: said with the room there is")


@test("a file sent")
def _(t):
    door, _looked, send, waits = hub(t)
    import filmdoor
    for name, data in (("lesson.mp3", SOUND), ("picture.mp4", FILM), ("radio.wma", WMA)):
        r = send(name, data)
        j = r.json
        t.eq((r.status, j["ok"], j["kind"], j["bytes"], open(j["path"], "rb").read() == data, [w.split("/")[1] for w in waits() if "/" in w]), (200, True, "video" if data is FILM else "audio", len(data), True, [name]), "%s: whole, and it waits under its own name" % name)
        got, d = add(door, j["path"])
        t.eq((waits(), sorted(os.listdir(d)), got["kind"]), ([], sorted(["annotations.json", "transcript.txt", "video.json"] + (["media-orig.wma", "media.mp3"] if data is WMA else ["media" + name[-4:]])), j["kind"]), "%s: made a video by the door a path goes through, nothing waits any more" % name)
        t.eq((got["converted"], "playable copy was made" in got["note"]), (data is WMA,) * 2, "%s: and whether a copy was made is said" % name)
    bad = [send("page.html", b"<script>"), send("noext", b"abc"), send("lesson.mp3", b""), send("lesson.mp3", JUNK)]
    t.eq(([(r.status, r.json["ok"]) for r in bad], [r.json["error"].split(":")[0] for r in bad], waits()), ([(400, False)] * 4, ["name the file with its extension"] * 2 + ["that file is empty", "that is not a video or a sound ffmpeg can read"], []), "no film, nothing, or what cannot be read: refused in words, and nothing is kept")
    r = door.raw("POST", "/youtube/api/film?name=half.mp3", SOUND[:200], {"Host": "127.0.0.1:8000", "Content-Type": "application/octet-stream", "Content-Length": str(len(SOUND)), "Origin": "http://127.0.0.1:8000", "Sec-Fetch-Site": "same-origin"})
    t.eq((r.status, "cut short" in r.json["error"], waits()), (400, True, []), "cut half way: nothing is kept")
    for site in ("cross-site", "same-site"):
        r = [send("lesson.mp3", SOUND, **{"Sec-Fetch-Site": site}), door.post("/youtube/api/film/look", {"path": "/x.mp3"}, headers={"Sec-Fetch-Site": site})]
        t.eq(([(x.status, x.json["ok"]) for x in r], waits()), ([(403, False)] * 2, []), "from a page elsewhere (%s): refused, and nothing is kept" % site)
    door.serve.MAX_BODY = 64
    t.eq(send("long.mp3", SOUND).json["ok"], True, "larger than any other writing may be: taken, the disk is the only limit")
    door.serve.MAX_BODY = 32 << 20
    was = waits()
    filmdoor._free = lambda _where: 1 << 20
    r = send("lesson.mp3", SOUND)
    t.eq((r.status, "no room on this computer's disk" in r.json["error"], waits()), (507, True, was), "no room on the disk: refused, nothing written")
    kind, label, after = door.serve.long_work("POST", "/youtube/api/film", {"name": ["lesson 1.mp3"]}, 4 << 20)
    t.eq((kind, "lesson 1.mp3" in label, "MB" in label, bool(after), door.serve.long_work("POST", "/youtube/api/film/look", {}, 40)), ("upload", True, True, True, None), "while it arrives it is on the list of what the computer does, with its size; a look is not")


@test("a file sent to a video that is here")
def _(t):
    door, _looked, send, waits = hub(t)
    _r, d = add(door, put(t.tmp / "in.mp4", FILM), "lesson-a1b2c3")
    to = "&video=lesson-a1b2c3"
    r = send("a.mp3", SOUND, to).json
    t.eq((r["film"], r["kind"], r["video"], holds(d), meta(d)["kind"], waits()), ("media.mp3", "audio", "lesson-a1b2c3", ["media.mp3"], "audio", []), "a sound takes the film's place")
    page = lambda: door.get("/youtube/v/lesson-a1b2c3/").text
    (d / "media.mp3").unlink()
    t.eq([x in page() for x in ('data-kind="audio"', '"media": ""', '"local": true')], [True] * 3, "its file gone, it is still said to be a sound, with nothing to play")
    r = send("b.mp4", FILM, to).json
    t.eq((r["film"], r["kind"], holds(d), "kind" in meta(d)), ("media.mp4", "video", ["media.mp4"], False), "given a film, it has one again")
    r = send("junk.mp3", JUNK, to)
    t.eq((r.status, "ffmpeg can read" in r.json["error"], holds(d), (d / "media.mp4").read_bytes() == FILM), (400, True, ["media.mp4"], True), "one that cannot be read: it keeps the film it had")
    r = [send("a.mp3", SOUND, "&video=" + v) for v in (TUBE, "nothing-here-a1b2c3")]
    t.eq(([(x.status, x.json["error"][:24]) for x in r], holds(d.parent.parent / "english" / TUBE)), ([(400, "this video is on YouTube"), (404, "no such video")], []), "a video of YouTube's is given none, and there is no other")


@test("a sound on the shelf and in the player")
def _(t):
    door, _looked, _send, _waits = hub(t)
    got, d = add(door, put(t.tmp / "in.mp3", SOUND), "sound-a1b2c3", title="A sound")
    film, df = add(door, put(t.tmp / "in.mp4", FILM), "a-film-a1b2c3")
    url = "/youtube/videos/%s/sound-a1b2c3/media.mp3" % got["folder"]
    r, part = door.get(url), door.ask("GET", url, headers={"Range": "bytes=10-99"})
    t.eq((r.status, r.headers["content-type"], r.body == SOUND, part.status, part.headers["content-range"], part.body == SOUND[10:100]), (200, "audio/mpeg", True, 206, "bytes 10-99/%d" % len(SOUND), True), "its sound is served as a sound, whole or in pieces")
    types = {}
    for ext in (".m4a", ".aac", ".oga", ".opus", ".wav", ".flac", ".wma", ".aiff", ".aif", ".amr", ".mka", ".weba", ".caf", ".ogg"):
        put(d / ("media" + ext), SOUND)
        types[ext] = door.get(url[:-4] + ext).headers["content-type"].split("/")[0]
        (d / ("media" + ext)).unlink()
    t.eq([e for e, k in types.items() if k != "audio"], [".ogg"], "every other kind too, but .ogg, which older films had")
    t.eq(door.get(url.replace("sound-a1b2c3/media.mp3", "a-film-a1b2c3/media.mp4")).headers["content-type"], "video/mp4", "and a film as a film")
    page = door.get("/youtube/v/sound-a1b2c3/").text
    cfg = json.loads(re.search(r"<script>window\.YTFRANK=(\{.*?\})</script>", page, re.S)[1])
    t.eq(('data-kind="audio"' in page.split(">")[1] + ">" + page[:400], cfg["kind"], cfg["media"].endswith("/media.mp3"), cfg["local"], cfg["accept"].startswith("audio/*,video/*,"), ".mp3" in cfg["accept"]), (True, "audio", True, True, True, True), "the player is told it is a sound, here, and what may be sent in its place")
    t.has(door.get("/youtube/v/a-film-a1b2c3/").text[:400], 'data-kind="video"', "and a film that it is one")
    for shelf in ("/youtube/c/on-this-machine/", "/m/videos/on-this-machine/"):
        cards = {v: next((c for c in re.split(r"<a ", door.get(shelf).text) if "/v/%s-a1b2c3/" % ("a-film" if v == "film" else v) in c), "") for v in ("sound", "film")}
        t.eq({v: "&#9834; a sound" in c for v, c in cards.items()}, {"sound": True, "film": False}, "%s: the sound's card says so where a picture would be, the film's does not" % shelf)
    import check_annotations
    errors, warnings, _n = check_annotations.check(str(d))
    t.eq((errors, [w for w in warnings if "kind" in w]), ([], []), "the checker finds nothing wrong with it")
    r = door.post("/youtube/api/editmeta", {"video": "sound-a1b2c3", "fields": {"title": "Another", "blurb": "A sound."}}).json
    t.eq((r["ok"], meta(d)["title"], meta(d)["kind"]), (True, "Another", "audio"), "its title changed, it is still a sound")
    import offline
    rec = offline.video(str(d), "sound-a1b2c3", "/youtube")
    t.eq([m["url"] for m in rec["media"] if "/media." in m["url"]], [url], "another device keeps its sound with it")
    (d / "media.mp3").unlink()
    r = [door.post("/youtube/api/film/wave", {"video": v}) for v in ("nothing-a1b2c3", TUBE, "sound-a1b2c3")]
    t.eq([(x.status, x.json["error"]) for x in r], [(404, "no such video")] + [(400, "this video has no film or sound here")] * 2, "no picture is drawn of a sound that is not here")


@test("the bar's picture of a sound")
def _(t):
    door, _looked, _send, _waits = hub(t)
    _r, d = add(door, put(t.tmp / "in.mp3", SOUND), "a-wave-a1b2c3")
    asked = []
    audiofile.duration = lambda _p: 3.0
    audiofile.envelope = lambda src, s, e, rate: asked.append((os.path.basename(src), s, e, rate)) or [0.1, 0.4, 0.2]
    wave = lambda **k: door.post("/youtube/api/film/wave", dict({"video": "a-wave-a1b2c3"}, **k))
    r = wave(buckets=300).json
    t.eq((asked, r["seconds"], r["peaks"]), ([("media.mp3", 0, 3.0, 100)], 3.0, [0.25, 1.0, 0.5]), "the whole sound, its loudest moment filling the bar")
    t.eq((wave(buckets=300).json, len(asked)), (r, 1), "asked again, it is not read again")
    (d / "media.mp3").write_bytes(SOUND + b"more")
    wave(buckets=300)
    t.eq(len(asked), 2, "but another sound in its place is")
    audiofile.ffmpeg = lambda: None
    r = wave(buckets=300)
    t.eq((r.status, "ffmpeg is not installed" in r.json["error"]), (409, True), "without ffmpeg: said, and the page draws a plain line")


@test("a sound in the prompt and on the page that adds one")
def _(t):
    door, looked, _send, _waits = hub(t)
    says = "a %s on the reader's own machine"
    for ext, data, it, other in ((".mp3", SOUND, "recording", "film"), (".mp4", FILM, "film", "recording")):
        r = door.post("/youtube/api/prepare", {"path": put(t.tmp / ("in" + ext), data), "lang": "en", "gloss": "en", "transcript": WORDS}).json
        t.eq((r["ok"], r["local"], says % it + ", not on YouTube" in r["prompt"], says % other in r["prompt"]), (True, True, True, False), "%s: the prompt calls it a %s" % (ext, it))
    t.eq(looked, [], "and nobody looks into the file for it: the page asks at every key")
    page = door.get("/youtube/add/").text
    t.eq([x for x in ("A video or a sound on this machine", "The video or sound", "media-orig.&lt;ext&gt;", 'id="filmsend"', 'id="filmlook"') if x not in page], [], "the page speaks of a sound too, and has where to look at one and send one")
    accept = re.search(r'data-accept="([^"]*)"', page)[1].split(",")
    t.eq((accept[:2], [e for e in bundle.MEDIA_EXTS if e not in accept]), (["audio/*", "video/*"], []), "what can be chosen is every kind there is")
    t.eq([door.serve.static_ok("/youtube/" + p) for p in ("lib/addfilm.js", "lib/addfilm.css", "lib/filmdoor.py", "videos/.incoming/x/lesson.mp3")], [True, True, False, False], "its own files are served; a program and what waits are not")
    files = re.findall(r'(?:src|href)="(/youtube/lib/addfilm\.[a-z]+)"', page)
    t.eq((sorted(files), [f for f in files if not (ROOT / f[1:]).is_file()]), (["/youtube/lib/addfilm.css", "/youtube/lib/addfilm.js"], []), "and the page asks for files that are there")
    import sttjobs
    p = put(t.tmp / "lesson.wav", b"SOUND pcm_s16le ")
    t.eq([sttjobs.source_of({"source": "film", "path": x, "lang": "en"}) for x in (p, str(t.tmp / "in.mp3"))], [({"kind": "film", "path": x}, "en") for x in (p, str(t.tmp / "in.mp3"))], "a sound can be transcribed as a film is")
    try:
        said = str(sttjobs.source_of({"source": "film", "path": put(t.tmp / "x.txt", b""), "lang": "en"}))
    except sttjobs.Refusal as e:
        said = str(e)
    t.has(said, "is not a video this can play", "and what is neither is refused in the same words")


@test("a video with a sound, carried")
def _(t):
    door, _looked, _send, _waits = hub(t)
    _r, d = add(door, put(t.tmp / "in.wma", WMA), "carried-a1b2c3")
    names = lambda data: sorted(n.split("/", 1)[1] for n in zipfile.ZipFile(io.BytesIO(data)).namelist() if n.split("/", 1)[1:] and "media" in n)
    data, name = bundle.pack_video(str(d))
    t.eq((name.endswith("-full.zip"), names(data), names(bundle.pack_video(str(d), "text")[0]), names(door.get("/youtube/v/carried-a1b2c3/__download").body)), (True, ["media.mp3"], [], ["media.mp3"]), "with the copy that plays, not the original; or its words alone")
    t.eq(zipfile.ZipFile(io.BytesIO(data)).getinfo("carried-a1b2c3/media.mp3").compress_type, zipfile.ZIP_STORED, "a sound is not squeezed again")

    def install(data):
        into = t.tmp / ("into%d" % len(os.listdir(t.tmp)))
        (into / "youtube/videos").mkdir(parents=True)
        r = bundle.install(data, root=str(into))
        return r, into / r["dir"]
    r, back = install(data)
    t.eq((r["dropped"], (back / "media.mp3").read_bytes() == (d / "media.mp3").read_bytes(), meta(back)["kind"], bundle.film_kind(str(back))), ([], True, "audio", "audio"), "on another computer it is there, and a sound")
    m = meta(d)
    del m["kind"]
    (d / "video.json").write_text(json.dumps(m), encoding="utf-8")
    t.eq(bundle.film_kind(str(install(bundle.pack_video(str(d))[0])[1])), "audio", "one made before videos said so: its file's name says it")
    was, bundle.MEDIA_EXTS = bundle.MEDIA_EXTS, bundle.VIDEO_EXTS
    try:
        r, back = install(data)
    finally:
        bundle.MEDIA_EXTS = was
    t.eq((r["ok"], r["dropped"], any("media.mp3" in n and "left out" in n for n in r["notes"]), holds(back), (back / "annotations.json").is_file()), (True, ["media.mp3"], True, [], True), "a Parseh that knows no sounds takes its words, and says what it left out")
