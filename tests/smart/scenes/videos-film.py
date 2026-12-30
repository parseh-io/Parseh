# SPDX-License-Identifier: GPL-3.0-or-later
"""A sound in place of a video (page/videos-film.mjs): a lesson of 44 s whose tone swells and falls, a film, a sound no browser plays, a
video whose file has gone.  The files are real, made once a run by ffmpeg; what Parseh asks of ffmpeg and ffprobe in a scene is answered
from what is known of them (that the programs answer so: journey/videos-sound.mjs)."""
import json
import math
import os
import shutil
from pathlib import Path

from scene import scene, shelf

SECS, WORDS = 44.0, Path(__file__).parents[2] / "fixtures/videos/english/eN5wX7zA9bC/transcript.txt"
LOUD = lambda at: 0.12 + 0.88 * abs(math.sin(2 * math.pi * 0.35 * at))


@shelf("videos-film")
def made(tree):
    d = Path(tree) / "in"
    d.mkdir()
    from cardkit_harness import ff
    ff("-f", "lavfi", "-i", "aevalsrc=sin(2*PI*220*t)*(0.12+0.88*abs(sin(2*PI*0.35*t))):d=44:s=22050", "-b:a", "48k", d / "lesson.mp3")
    ff("-i", d / "lesson.mp3", "-b:a", "32k", d / "radio.wma")
    ff("-i", d / "lesson.mp3", "-ss", "0", "-t", "1.5", d / "clip.mp3")
    ff("-f", "lavfi", "-i", "testsrc=duration=44:size=160x90:rate=2", "-i", d / "lesson.mp3", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "32k", d / "picture.mp4")


def hub(s, ffmpeg=True):
    s.door()
    (s.tree / "root/youtube/lib").symlink_to(Path(__file__).parents[3] / "youtube/lib")
    import audiofile
    import clips
    import filmkind
    import getstt
    getstt.GPU_PLATFORMS = ()                       # the graphics card is not looked at: a program of its own would do it
    here = s.tree / "in"
    kinds = {(here / n).read_bytes()[:64]: k for n, k in (("lesson.mp3", (False, "mp3")), ("radio.wma", (False, "wmav2")), ("picture.mp4", (True, "aac")))}

    def probe(path):
        with open(path, "rb") as f:
            got = kinds.get(f.read(64))
        return got and {"video": got[0], "audio": True, "acodec": got[1], "seconds": SECS}

    def extract(_src, _start, _end, out):
        shutil.copy(here / "clip.mp3", out + ".mp3")
        return out + ".mp3"
    audiofile.ffmpeg = lambda: "ffmpeg" if ffmpeg else None
    audiofile.best_output = lambda: (".mp3", [])
    audiofile.duration = lambda _p: SECS
    audiofile.envelope = lambda _src, start, end, rate: [LOUD(start + n / rate) for n in range(int((end - start) * rate))]
    audiofile.peaks = lambda _src, start, end, n: [LOUD(start + (end - start) * k / n) for k in range(n)]
    audiofile.extract = extract
    clips.plays = lambda _p: 1.5
    filmkind.ffprobe = lambda: "ffprobe"
    filmkind.probe = probe
    filmkind._convert = lambda _src, out: shutil.copy(here / "lesson.mp3", out)
    for n in ("lesson.mp3", "radio.wma", "picture.mp4"):
        s.note(n, str(here / n))
    s.note("words", WORDS.read_text(encoding="utf-8"))


def video(s, name, title):
    r = s.doors.post("/youtube/api/local", {"path": s.notes[name], "id": title.lower().replace(" ", "-") + "-a1b2c3", "title": title, "lang": "en", "gloss": "en", "transcript": s.notes["words"]}).json
    s.opens(s.note("video", "/youtube/v/%s/" % r["id"]))
    return s.tree / "root/youtube/videos" / r["folder"] / r["id"]


def files(s):
    root = s.tree / "root/youtube/videos"
    return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())


@scene("videos-film/add", shelf="videos-film")
def add(s):
    hub(s)
    s.opens("/youtube/add/?src=film&by=empty")


add.later("what is on the disk")(files)


@scene("videos-film/sound", shelf="videos-film")
def sound(s):
    hub(s)
    video(s, "picture.mp4", "A film")
    video(s, "lesson.mp3", "A lesson")


@sound.later("the deck")
def deck(s):
    out = {"items": [], "audio": 0, "images": 0}
    for p in sorted((s.tree / "exercises").rglob("*")):
        if p.is_file() and p.parent.name == "items":
            if p.suffix == ".json":
                out["items"].append(json.loads(p.read_text(encoding="utf-8")))
        elif p.is_file() and p.parent.name in ("audio", "images"):
            out[p.parent.name] += 1
    return out


@scene("videos-film/no ffmpeg", shelf="videos-film")
def plain(s):
    hub(s, ffmpeg=False)
    video(s, "lesson.mp3", "A lesson")


@scene("videos-film/film", shelf="videos-film")
def film(s):
    hub(s)
    video(s, "picture.mp4", "A film")


@scene("videos-film/gone", shelf="videos-film")
def gone(s):
    hub(s)
    (video(s, "picture.mp4", "Lost film") / "media.mp4").unlink()


gone.later("what is on the disk")(files)


@gone.later("its file goes")
def goes(s):
    for p in (s.tree / "root/youtube/videos").rglob("media.*"):
        os.unlink(p)


@scene("videos-film/cannot play", shelf="videos-film")
def cannot(s):
    hub(s, ffmpeg=False)
    video(s, "radio.wma", "Radio one")
