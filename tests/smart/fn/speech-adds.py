# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT SPEECH TO TEXT GIVES A VIDEO THAT IS ADDED, by the add page's own doors (youtube/lib/ytpages.py): its panel read back, its waveform (youtube/lib/wavefile.py) and the times of its
words, given to the video they belong to and to no other; and the page of a computer that has none of it.  The block at work: page/speech-adding.mjs."""
import json
import re
import runpy
import shutil
import sys
from unittest import mock

import filmkind
import speechconfig
import speechmodels
import sttpanel
import wavefile
import wordtimes
import ytpages
from fn import ROOT, test
from scene import LOADED

FIX = ROOT / "tests" / "fixtures" / "videos"
JA, TOKEN = "aB3dE5fG7hI", "Zk3xQ9wLm2Vb7RtY"           # (a token as a transcription's is made: 16 of [A-Za-z0-9_-])
PEAKS = [1.0 if i == 7 else round((i % 20) / 20.0, 3) for i in range(241)]


class Shelf:
    """An empty shelf, and the Japanese video of the fixtures ready to be added to it with a chatbot's answer."""
    def __init__(self, t):
        self.d, self.videos, self.src = t.door(), t.tmp / "root" / "youtube" / "videos", FIX / "japanese" / JA
        LOADED["reader-shelf"].built_here()                    # what a door runs, it runs in this program, as where there is no second Python
        ytpages.oembed = lambda _vid: {}
        filmkind.probe = lambda _path: {"video": True, "audio": True, "acodec": "", "seconds": 4}
        (t.tmp / "root" / "youtube" / "lib").symlink_to(ROOT / "youtube" / "lib")
        self.dest = self.videos / "japanese" / JA

    def ask(self, path, body):
        r = self.d.post("/youtube/api/" + path, body)
        return r.status, r.json

    def add(self, **more):
        parts = json.loads((self.src / "parts" / "01.json").read_text(encoding="utf-8"))
        answer = json.dumps({"video": {"level": "beginner"}, "captions": [{"i": i, "start": p["start"], "chunks": p["chunks"]} for i, p in enumerate(parts)]}, ensure_ascii=False)
        return self.ask("add", dict({"url": JA, "lang": "ja", "gloss": "en", "transcript": (self.src / "transcript.txt").read_text(encoding="utf-8"), "answer": "```json\n%s\n```" % answer}, **more))

    def hold(self, peaks=PEAKS):
        wavefile.hold(TOKEN, 20.0, peaks, videos=str(self.videos))

    def held(self):
        return bool(wavefile.held(TOKEN, videos=str(self.videos)))

    def wave(self, where=None):
        p = (where or self.dest) / "waveform.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


@test("a waveform goes with its video")
def _(t):
    s = Shelf(t)
    s.hold()
    code, j = s.add(answer="not the LLM's answer", wave=TOKEN)
    t.eq([code, s.held(), s.dest.is_dir()], [400, True, False], "an answer that is refused spends nothing")
    code, j = s.add()
    t.eq([code, "waveform" in j, s.wave(), s.held()], [200, False, None, True], "one nobody asked for is not given, and not spent")
    shutil.rmtree(s.dest)
    code, j = s.add(wave=TOKEN)
    t.eq([code, j["ok"], j["waveform"], s.wave(), s.held()], [200, True, {"kept": True, "buckets": 241}, {"rate": 20.0, "peaks": PEAKS}, False], "asked for, it is beside the video, and held no more")
    t.eq([p.name for p in s.videos.iterdir() if p.name.startswith(".staging-")], [], "nothing half made is left")
    rate, peaks = wavefile.clean(**s.wave())
    t.eq([rate, len(peaks)], [20.0, 241], "the player reads it as any other")
    s.hold([.5] + PEAKS[1:])
    t.eq([s.add(wave=TOKEN, replace=True)[0], s.wave()["peaks"][0]], [200, .5], "the video replaced has the new one")
    t.eq(len(list((s.videos / ".trash").rglob("waveform.json"))), 1, "and the old one is in the trash with the old video")


@test("a waveform that is not its own")
def _(t):
    s = Shelf(t)
    for token in ("AAAAAAAAAAAAAAAA", "not a token", "../../etc/passwd", "", 7, None, ["x"]):
        shutil.rmtree(s.dest, ignore_errors=True)
        code, j = s.add(wave=token)
        t.eq([code, j.get("waveform"), s.wave()], [200, {"kept": False}, None], "%r names none: the video is added without" % (token,))
    s.hold()
    film = t.tmp / "lesson.mp4"
    film.write_bytes(b"\0" * 64)
    code, j = s.add(wave=TOKEN, url="", path=str(film))
    t.eq([code, "waveform" in j, s.wave(s.videos / "japanese" / j["id"]), s.held()], [200, False, None, True], "a film draws its own: the one held waits for its video")


@test("the times of the words, from the subtitles")
def _(t):
    import ytcaptions
    s = Shelf(t)
    captions = ytpages.parse_transcript_text((s.src / "transcript.txt").read_text(encoding="utf-8"), "ja")
    events = [{"tStartMs": round(c["start"] * 1000), "segs": [{"utf8": c["text"]}]} for c in captions]
    word = captions[1]["text"]
    events[1]["segs"] = [{"utf8": word[0]}, {"utf8": word[1:], "tOffsetMs": 125}]          # (more than 32 characters with no time of their own come before it)
    with mock.patch.object(ytcaptions, "_list", return_value=[{"id": ".ja", "automatic": False}]), mock.patch.object(ytcaptions, "_signed_track", return_value=json.dumps({"events": events}).encode()):
        token = ytcaptions.subtitles(JA, "ja", ".ja")["words"]
    t.eq([s.add(wordtimes=token, answer="incomplete")[0], bool(wordtimes.held(token))], [400, True], "an answer that is refused spends nothing")
    code, j = s.add(wordtimes=token)
    t.eq([code, j["wordtimes"]["kept"], bool(wordtimes.held(token))], [200, True, False], "the video has them")
    atoms = json.loads((s.dest / "wordtimes.json").read_text(encoding="utf-8"))["atoms"]
    t.eq([(a["surface"], a["start"]) for a in atoms if a["time_source"] == "youtube"], [("こ", 5), ("ん", 5.125)], "each at the time YouTube gave it")


@test("what Whisper wrote is a transcript like any other")
def _(t):
    s = Shelf(t)
    panel, notes = sttpanel.segments_to_panel([{"start": a, "end": b, "text": w} for a, b, w in (
        (0.0, 2.0, " سلام دنیا"), (2.0, 4.0, " "), (2.5, 4.0, " خداحافظ"), (4.0, 5.0, " ۱۲:۳۰"), (65.4, 69.0, " تا فردا"), (65.4, 70.0, " و بعد"))])      # (no words; a clock; two at one time)
    code, j = s.ask("transcript", {"transcript": panel, "lang": "fa"})
    starts = [c["start"] for c in j["captions"]]
    t.eq([code, j["text"] == panel, starts == sorted(set(starts)), j["captions"][0]["text"]], [200, True, True, "سلام دنیا"], "the editor opens it unchanged, each caption after the one before")
    code, j = s.ask("prepare", {"url": "aB3dE5fG7hJ", "lang": "fa", "gloss": "en", "transcript": panel})
    t.eq([code, j["ok"], j["captions"] >= 3, "سلام دنیا" in j["prompt"]], [200, True, True, True], "a prompt is made of it")
    t.ok(any("12:30" in n or "۱۲:۳۰" in n for n in notes), "words that read as a clock were joined to those beside them, and it is said", notes)
    from draft import video_from_transcript
    made = video_from_transcript(panel, "fa", video_id="aB3dE5fG7hJ", into=str(s.videos))
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()) as said, mock.patch.object(sys, "argv", ["check_annotations.py", made["dir"]]):
        try:
            runpy.run_path(str(ROOT / "youtube/lib/check_annotations.py"), run_name="__main__")
            rc = 0
        except SystemExit as e:
            rc = e.code or 0
    t.ok(rc == 0, "and the checker passes the video made of it", said.getvalue()[-600:])


@test("a computer with no speech to text")
def _(t):
    import getstt
    s = Shelf(t)
    getstt.STT_DIR, getstt._run_probe = str(t.tmp / "stt"), lambda timeout=30: {"error": "not looked at"}
    got = s.d.post("/lookup/api/speech", {}).json
    t.eq([got["installed"], tuple(m["id"] for m in got["models"]) == speechmodels.MODELS, [m["id"] for m in got["models"] if m["ready"]], got["default_model"], got["settings"]], [False, True, [], None, "/settings/speech/"], "says so, and where to get it")
    page = s.d.get("/youtube/add/").text
    t.eq(['<div id="stt" class="stt" hidden></div>' in page, re.findall(r'\bid="stt_', page), 'id="transcript"' in page, 'id="subedit"' in page], [True, [], True, True], "its add page has an empty place for it, and no button that does nothing")
    for path in re.findall(r'(?:src|href)="(/youtube/lib/[^"]+)"', page):
        r = s.d.get(path)
        t.ok(r.status == 200 and len(r.body) > 500, path + ": is served", r.status)
    code, j = s.ask("prepare", {"url": "aB3dE5fG7hJ", "lang": "fa", "gloss": "en", "transcript": "0:01\nسلام دنیا\n0:05\nخداحافظ\n"})
    t.eq([code, j["captions"]], [200, 2], "a pasted transcript is prepared as ever")
    code, j = s.ask("transcribe/start", {"source": "youtube", "url": "aB3dE5fG7hJ", "lang": "fa", "model": "large-v3-turbo", "processing": "auto"})
    t.eq([code, j["code"], j["error"]], [409, "not-installed", "Speech to text is not installed."], "and a transcription is refused in words")


@test("a video's own page says nothing of it")
def _(t):
    s = Shelf(t)
    s.add()
    trace, html = re.compile(r"whisper|speech[- ]to[- ]text|transcribe|addstt|lookup/api/speech", re.I), s.d.get("/youtube/v/%s/" % JA).text
    said = {"the page": trace.findall(html)}
    for path in re.findall(r'<script[^>]*\bsrc="(/(?:youtube/)?lib/[^"?]+)', html):
        said[path] = trace.findall(s.d.get(path).text)
    t.eq([{k: v for k, v in said.items() if v}, len(said) > 5], [{}, True], "neither it nor any script it loads")


@test("the stand-in of the browser suites says what the computer says")
def _(t):
    import addstt_fakes
    import getstt
    LOADED["speech-door"].WORLD["stt"] = t.tmp / "stt"
    getstt.STT_DIR, getstt._run_probe = str(t.tmp / "stt"), lambda timeout=30: {"error": "not looked at"}
    speechconfig.CONFIG = t.tmp / "speech.json"
    keys = lambda s: {k: sorted(v[0] if isinstance(v, list) and v and isinstance(v[0], dict) else v) if isinstance(v, (list, dict)) else None for k, v in s.items() if k != "preferences"}          # noqa: E731
    fake, real = addstt_fakes.make(str(t.tmp / "fake")).summary(), getstt.summary()
    t.eq(keys(fake), keys(real), "the same things, by the same names")
    same = ("id", "label", "tag", "hint", "languages", "option", "available", "source", "package_revision", "licence", "download")
    t.eq([[m[k] for k in same] for m in fake["models"]], [[m[k] for k in same] for m in real["models"]], "the same models")
    t.eq([fake["preferences"], [p["id"] for p in fake["processing"]]], [real["preferences"], [p["id"] for p in real["processing"]]], "the same choices")
