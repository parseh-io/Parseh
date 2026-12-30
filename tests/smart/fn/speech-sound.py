# SPDX-License-Identifier: GPL-3.0-or-later
"""SOUND FILES (lib/audiofile.py): what a file is by its bytes, the names they are kept under, and what ffmpeg makes of them -- cuts, copies in a format every browser plays, the picture drawn
under a timing and the one the estimate reads.  What ffmpeg did is tests/sound_harness.py's: every number here was read by audiofile from a recording ffmpeg wrote on this computer."""
import json
import wave
from unittest import mock

import audiofile as af
from fn import test

EXT = lambda n: {"mp2": ".mp3", "aac": ".aac"}.get(n.split(".")[1], "." + n.split(".")[1])     # noqa: E731


def real(t):
    d = t.shelf("speech-sound")
    return d / "heads", json.loads((d / "seeded.json").read_text(encoding="utf-8"))


def refused(t, fn, words, name):
    try:
        fn()
        t.ok(False, name)
    except af.AudioError as e:
        t.has(str(e), words, name)


@test("a file is what its bytes say")
def _(t):
    heads, _said = real(t)
    for p in sorted(heads.iterdir()):
        data, want = p.read_bytes(), {"liar.mp3": ".wav", "a.mka": None}.get(p.name, EXT(p.name))
        t.eq([af.kind(data, p.name), af.kind(data, "renamed.bin"), af.kind(data), af.kind(data[:4096])], [want] * 4, "%s, whatever its name, by its first 4096 bytes" % p.name)
    bare = [p.name for p in heads.iterdir() if p.suffix in (".mp3", ".mp2", ".aac") and p.name not in ("a.mp3", "liar.mp3")]
    t.all(bare, lambda n: (heads / n).read_bytes()[0] == 0xFF, "(with no tag in front, the frames are all there is to go by)")
    ogg, opus = (heads / "a.ogg").read_bytes(), (heads / "a.opus").read_bytes()
    t.eq([af.kind(ogg, "x.oga"), af.kind(opus, "x.ogg"), af.kind(opus, "x"), af.kind(ogg, "x")], [".oga", ".ogg", ".opus", ".ogg"], "the Ogg family keeps the spelling it came with")


def adts(n, rate=4):
    return bytes([0xFF, 0xF1, (1 << 6) | (rate << 2), (2 << 6) | (n >> 11) & 3, (n >> 3) & 0xFF, ((n & 7) << 5) | 0x1F, 0xFC])


@test("what is no recording")
def _(t):
    words = "Shall I compare thee to a summer's day? Thou art more lovely.\n" * 40
    head = b"\xff\xfb\x90\x64"
    frame, aac = head + b"\0" * 413, adts(200) + b"\0" * 193
    utf = b"\xff\xfe" + words.encode("utf-16-le")
    for name, data in {"a picture": b"\x89PNG\r\n\x1a\n" + b"\0" * 64, "a PDF": b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj\n", "a JPEG": b"\xff\xd8\xff\xe0\0\x10JFIF\0" + b"\0" * 32, "another JPEG": b"\xff\xd8\xff\xdb" + b"\0" * 20, "words": b"not audio at all, only words",
                       "a page": b"<!doctype html><script>alert(1)</script>", "the start of a WAV": b"RIFF\0\0", "nothing": b"", "none": None, "a text in UTF-16": utf, "its beginning": utf[:4096], "one frame and a text": frame + words.encode(), "less than a frame": head + b"\0" * 100,
                       "two frames of two streams": frame + b"\xff\xf3\x90\x64" + b"\0" * 400, "one AAC frame and a text": adts(200) + words.encode(), "an AAC rate there is not": (adts(200, 13) + b"\0" * 193) * 3, "an AAC frame shorter than its header": (adts(5) + b"\0") * 600,
                       **{"a header with " + k: v * 1024 for k, v in {"bitrate 15": b"\xff\xfb\xf0\x64", "a free bitrate": b"\xff\xfb\0\x64", "sample rate 3": b"\xff\xfb\x9c\x64", "version 01": b"\xff\xeb\x90\x64", "emphasis 2": b"\xff\xfb\x90\x66"}.items()}}.items():
        t.eq(af.kind(data, "x.mp3"), None, name)
    t.eq([af.kind(frame * 2), af.kind((frame * 20)[:4096]), af.kind(aac * 3, "x.aac")], [".mp3", ".mp3", ".aac"], "two frames one after another are a stream")


@test("names")
def _(t):
    for said, want in (("Hello World!.mp3", "hello-world"), ("Café crème.m4a", "cafe-creme"), ("../../etc/passwd", "passwd"), ("سلام.mp3", "audio"), ("--._x_.--", "x"), ("a" * 200, "a" * 80)):
        t.eq(af.clean_stem(said), want, "%.20s" % said)
    t.eq([af.clean_stem("سلام", "clip"), af.clean_stem("word " * 30, limit=10)], ["clip", "word-word"], "another word for a name with no Latin letter; a shorter limit")
    t.all([af.clean_stem(s) for s in ("A b", "é", "x.y.z", "-")], lambda s: af.NAME_RE.match(s + ".mp3"), "always a name that is allowed")
    d, one, two = str(t.tmp), b"RIFF one", b"RIFF two"
    first = af.free_name(d, "w", ".wav", one)
    (t.tmp / "w.wav").write_bytes(one)
    second = af.free_name(d, "w", ".wav", two)
    (t.tmp / "w-2.wav").write_bytes(two)
    t.eq([first, second, af.free_name(d, "w", ".wav", one), af.free_name(d, "w", ".wav", two), af.free_name(d, "w", ".wav", b"three"), af.free_name(d, "w", ".wav")], ["w.wav", "w-2.wav", "w.wav", "w-2.wav", "w-3.wav", "w-3.wav"], "the same sound is the same file, another is the next one")
    t.eq([af.mime_for(n) for n in ("a.MP3", "audio/x.opus", "x.webm", "x.png")], ["audio/mpeg", "audio/ogg", "audio/webm", None], "what each is served as")
    t.all(af.EXTS, lambda e: "." + e in af.ACCEPT.split(",") and e in af.MIME, "every kind can be chosen and served")
    t.eq([bool(af.NAME_RE.match(n)) for n in ("word.mp3", "a-b_c.2.m4a", "9.flac", "Word.mp3", "-x.mp3", ".x.mp3", "x.mp4", "x.mp3.png", "a/b.mp3", "x")], [True] * 3 + [False] * 7, "a name")
    t.eq([bool(af.PATH_RE.match(p)) for p in ("audio/word.mp3", "audio/Word.MP3", "audio/../x.mp3", "images/x.mp3", "audio/x.wma", "audio/sub/x.mp3", "audio/.x.mp3")], [True] * 2 + [False] * 5, "a path")
    import mdparser
    paths = ["audio/%s.%s" % (s, e) for s in ("word", "Word", "a-b_c.2", "9", "-x", ".x", "a/b", "") for e in af.EXTS + ("MP3", "Opus", "wma", "mp4", "png")] + ["images/x.mp3", "audio/x.mp3/", "audio/x.mp3 ", " audio/x.mp3", "audio/"]
    t.all(paths, lambda p: bool(mdparser.AUDIO_PATH_RE.match(p)) == bool(af.PATH_RE.match(p)), "a document names a sound as this does")


@test("a computer without ffmpeg")
def _(t):
    src = str(t.tmp / "a.wav")
    with wave.open(src, "wb") as w:
        w.setparams((1, 2, 8000, 0, "NONE", ""))
        w.writeframes(b"\x10\0" * 8000)
    with mock.patch.object(af, "ffmpeg", lambda: None):
        t.eq([af.have_ffmpeg(), af.encoders(), af.best_output()[0], af.duration(src)], [False, set(), ".wav", 1.0], "it is said; a WAV's length is still read")
        for name, job in {"a cut": lambda: af.extract(src, 0, .5, str(t.tmp / "o")), "a copy": lambda: af.transcode(src, str(t.tmp / "o")), "a drawing": lambda: af.peaks(src, 0, .5, 10), "the estimate's picture": lambda: af.envelope(src, 0, 1)}.items():
            refused(t, job, "ffmpeg is not installed", name)


@test("a cut holds its sound from the first moment")
def _(t):
    _h, r = real(t)
    for name, start, first, last, length in r["cuts"]:
        tone = 5.0 if start > 1 else .6
        t.ok(first is not None and abs(first - max(0, tone - start)) <= .012 and abs(last - (tone + .1 - start)) <= .012 and abs(length - .3) <= .03, "%s from %s s: the tone whole, where it is" % (name, start), [first, last, length])
    six, cuts = r["six"]
    t.near(six, 6, .06, "a recording's length")
    for want, got, ext, kind in cuts:
        t.ok(abs(got - want) <= .06 and ext == kind == r["best"], "a cut of %s s, in this computer's best format" % want, [got, ext, kind])
    t.eq(r["best"] if r["mp3"] else ".mp3", ".mp3", "an MP3 where it can be written")
    t.near(r["film"][0], 1.5, .06, "cut from a film")
    t.eq([r["film"][1], r["backwards"]], [["audio"], "the end must come after the start"], "its sound alone; and never backwards")
    for ext, kind, secs in r["browser"]:
        t.ok(ext == kind == r["best"] and abs(secs - 3) <= .08, "a browser's recording, copied", [ext, kind, secs])


@test("the picture drawn under a timing")
def _(t):
    p = real(t)[1]["peaks"]
    t.eq([len(p["all"]), max(p["all"]), p["past"], p["many"]], [30, 1.0, [0.0] * 8, [4000, 4000]], "as many slices as were asked, 4000 at most; silence past the end")
    t.all(p["all"][:9] + p["all"][21:], lambda v: v > .5, "tall where the tone is")
    t.all(p["all"][11:19], lambda v: v < .05, "flat where it is not")
    t.eq(max(p["half"]), 1.0, "each window to its own loudest")
    for n in ("vbr.mp3", "cbr.mp3"):
        for got in p[n]:
            t.ok(min(got[:4]) > .5 and max(got[6:]) < .05, "%s: the sound a window starts on" % n, got)


@test("the picture the estimate reads")
def _(t):
    e = real(t)[1]["envelope"]

    def shape(key, loud, quiet, name):
        g = e[key]
        t.eq([[i for i in loud if g[i] <= .4], [i for i in quiet if g[i] >= .01]], [[], []], "%s (%s)" % (name, key))
    for n in ("wav", "mp3"):
        t.eq([len(e[n + " 0 3"]), len(e[n + " 1.5 3"])], [300, 150], "a number every 10 ms")
        shape(n + " 0 3", [*range(3, 97), *range(204, 297)], range(104, 196), "tone, silence, tone, where they are")
        shape(n + " 1.5 3", range(53, 147), range(47), "from the middle of the file")
        shape(n + " 2 2.5", range(48), [], "starting on the tone")
        shape(n + " 1.9 2.4", range(12, 38), range(8), "starting just before it")
    shape("film 0 3", range(10, 90), range(110, 190), "a film's sound")
    shape("off", range(48), range(52, 100), "silence past the end")
    shape("at 20", [], range(21, 39), "twenty a second")
    t.eq([len(e["at 20"]), e["past"], e["how many"]], [60, [0.0] * 100, [123, 124, 25, 1]], "how many numbers")
    t.ok(abs(max(e["wav .2 .8"]) - .5) <= .02 and abs(min(e["wav .2 .8"]) - .5) <= .05, "over full scale, never the window's own loudest", [max(e["wav .2 .8"]), min(e["wav .2 .8"])])
    t.eq([e["no numpy"] == e["mp3 0.13 2.97"], e["wav in parts"] == e["wav 0.13 2.97"], len(e["mp3 in parts"])], [True, True, 284], "the same without NumPy, a little held at a time, and read in five parts at once")
    t.ok(max(abs(a - b) for a, b in zip(e["mp3 0.13 2.97"], e["mp3 in parts"])) < .02, "an MP3's parts too, each found by a seek of its own")
    t.has(e["backwards"], "end must come after", "never backwards")
    t.has(e["nothing"], "ffmpeg failed", "a file that is not there")
