# SPDX-License-Identifier: GPL-3.0-or-later
"""The card kit over the page it is used from (page/cardkit.mjs): tests/cardkit_harness.py's book with its recording and its film, whose
sound is a tone of 0.6 s at every whole second from 1 to 7.  What ffmpeg would do is answered from that (that it does so:
journey/videos-sound.mjs); a cut is what was asked for, as long as was asked."""
import contextlib
import io
import json
import os
from pathlib import Path

from scene import scene, shelf

LOUD = lambda at: 0.8 if 1 <= at < 7.6 and at % 1 < 0.6 else 0.0
BOOK, FILM = "/books/english/mini-en/reader/", "/youtube/v/street-market-a1b2c3/"


@shelf("cardkit")
def made(tree):
    import cardkit_harness
    was, said = os.getcwd(), io.StringIO()
    with contextlib.redirect_stdout(said):
        cardkit_harness.build(Path(tree))
    os.chdir(was)
    (Path(tree) / "seeded.json").write_text(said.getvalue().strip().splitlines()[-1], encoding="utf-8")


def tools(ffmpeg=True):
    import audiofile
    import clips
    cut = {}

    def extract(_src, start, end, out):
        with open(out + ".mp3", "wb") as f:
            f.write(b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x00" + bytes(400))
        cut["secs"] = end - start
        return out + ".mp3"
    audiofile.ffmpeg = lambda: "ffmpeg" if ffmpeg else None
    audiofile.best_output = lambda: (".mp3", [])
    audiofile.duration = lambda _p: 8.0
    audiofile.envelope = lambda _src, start, end, rate: [LOUD(start + n / rate) for n in range(int((end - start) * rate))]
    audiofile.peaks = lambda _src, start, end, n: [LOUD(start + (end - start) * (k + 0.5) / n) for k in range(n)]
    audiofile.extract = extract
    clips.plays = lambda _p: cut["secs"]


def stand(s, ffmpeg=True):
    s.door()
    import getstt
    getstt.GPU_PLATFORMS = ()
    tools(ffmpeg)
    s.note("film", FILM)
    s.opens(BOOK)


@scene("cardkit/book", shelf="cardkit")
def book(s):
    stand(s)


@scene("cardkit/no ffmpeg", shelf="cardkit")
def without(s):
    stand(s, ffmpeg=False)


@book.later("the tray")
def tray(s):
    d = s.tree / "tray"
    out = {}
    for p in sorted(d.glob("*.json")) if d.is_dir() else []:
        r = json.loads(p.read_text(encoding="utf-8"))
        out[p.name[:-5]] = {"there": (d / p.name[:-5]).is_file(), **{k: r.get(k) for k in ("lang", "label", "text", "duration", "source")}}
    return out


@book.later("the decks")
def decks(s):
    return {str(p.parent.parent.name): len(list(p.parent.glob("*.json"))) for p in (s.tree / "exercises").rglob("items/*.json")}
