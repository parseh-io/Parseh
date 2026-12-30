# SPDX-License-Identifier: GPL-3.0-or-later
"""Recordings in the studio (page/studio-audio.mjs, fn/studio-audio.py): a document's own, and the clips waiting in the tray.
Each is a WAV written here, of the length its name says, or the starters' own MP3."""
import io
import json
import urllib.parse
import wave
import zipfile
from pathlib import Path

from scene import scene

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / "tests" / "fixtures" / "studio" / "audio"
MP3 = (ROOT / "markdown" / "exlex" / "starters" / "assets" / "audio" / "starter-chime.mp3").read_bytes()
PNG = b"\x89PNG\r\n\x1a\n" + b"pixels"
HERE = {"host": "127.0.0.1:8000", "content-type": "application/octet-stream"}


def mp3(n):
    """The same sound in another file: no two of the same n differ, and every n is its own."""
    return MP3 + b"\0" * n


def wav(seconds, level=1):
    """A WAV of that many seconds; another `level` is another file."""
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(bytes([level % 251, 0]) * int(8000 * seconds))
    return out.getvalue()


def zip_of(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


def made(d, doc, name, data, kind="audio"):
    """A file sent into a document as its page sends it."""
    return d.raw("POST", "/studio/api/docs/%s/%s?name=%s" % (doc, kind, urllib.parse.quote(name)), data, {**HERE, "content-length": len(data)})


def clip(s, note, hint, data, **more):
    """A clip in the tray, as a card's sheet puts it there."""
    q = urllib.parse.urlencode({"kind": "audio", "hint": hint, "lang": "fa", "source": json.dumps({"kind": "book", "title": "A Persian reader"}), **more})
    r = s.doors.raw("POST", "/clips/api/upload?" + q, data, {**HERE, "content-length": len(data)})
    if r.status != 201:
        raise AssertionError(r.text)
    return s.note(note, r.json["clip"])


def document(s, body, recordings=(), title="Listening", note="doc"):
    one = s.note(note, s.doors.post("/studio/api/docs", {"markdown": "---\ntitle: %s\ntarget: fa\n---\n\n%s" % (title, body)}).json["meta"]["id"])
    for name, data in recordings:
        r = made(s.doors, one, name, data, "images" if name.endswith(".png") else "audio")
        if r.status != 201:
            raise AssertionError(r.text)
    return one


def tray(s):
    clip(s, "hello", "hello", wav(3, 5), text="سلام")
    clip(s, "bye", "goodbye", wav(3, 7), text="خداحافظ")
    clip(s, "ciao", "ciao", wav(1, 9), text="ciao", lang="it")


TONE = "![didascalia](audio/tone.wav)\n"


@scene("studio/audio: an editor, nothing recorded")
def bare(s):
    s.door()
    s.opens("/studio/doc/%s/edit" % document(s, "A page with recordings.\n"))


@scene("studio/audio: an editor, two recordings and the tray")
def full(s):
    s.door()
    one = document(s, "A page with recordings.\n\n" + TONE, [("tone.wav", wav(4)), ("spare.wav", wav(3, 3))])
    tray(s)
    s.opens("/studio/doc/%s/edit" % one)


@full.later("another page has emptied the tray")
def emptied(s):
    s.doors.post("/clips/api/empty", {})


@scene("studio/audio: an editor, a card's clip in the tray")
def card(s):
    s.door()
    one = document(s, "A page with recordings.\n", [("tone.wav", wav(4))])
    clip(s, "wound", "wound", wav(2, 11), text="wound")
    s.opens("/studio/doc/%s/edit" % one)


@scene("studio/audio: a page with a stretch")
def stretch(s):
    s.door()
    s.opens("/studio/doc/" + document(s, "![didascalia](audio/tone.wav){width=60 align=center offset=0 start=1.2 end=2.05}\n\n"
                                         "![late](audio/tone.wav){width=60 align=center offset=0 start=10}\n\n![open](audio/tone.wav){width=60 align=center offset=0 start=2}\n", [("tone.wav", wav(4))]))


@scene("studio/audio: a page of recordings and cards")
def rich(s):
    s.door()
    text = (FIXTURE / "audio.md").read_text(encoding="utf-8").split("---\n", 2)[2]
    s.opens("/studio/doc/" + document(s, text, [(f.name, f.read_bytes()) for k in ("audio", "images") for f in sorted((FIXTURE / k).iterdir())], "Recordings"))


@scene("studio/audio: the clip tray")
def the_tray(s):
    s.door()
    tray(s)
    clip(s, "frame", "frame", (FIXTURE / "images" / "swatch.png").read_bytes(), kind="image", lang="it", text="a frame")
    # one of them in a document already
    document(s, "![سلام](%s)\n" % s.notes["hello"]["path"])
    s.opens("/")


@scene("studio/audio: a document not saved yet")
def new(s):
    s.door()
    s.opens("/studio/new?target=fa")
