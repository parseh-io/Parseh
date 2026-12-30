# SPDX-License-Identifier: GPL-3.0-or-later
"""A TRANSCRIPTION ASKED FOR OVER HTTP (serve.py /youtube/api/transcribe/*, youtube/lib/sttjobs.py): a film read here, a recording sent in pieces, whose waveform goes with the video,
one at a time, Cancel, and what every hostile request is told.  The worker is lib/sttworker.py itself in a thread (scenes/speech-worker.py), over a stand-in faster-whisper.  What the page
does with it is page/speech-adding.mjs's; that the worker ends with its server is journey/speech-stopped.mjs's."""
import json
import os
import re

from fn import test
from scene import LOADED

TURBO, YT, RUN = "large-v3-turbo", "dQw4w9WgXcQ", "/youtube/api/transcribe/"
PERSIAN = [[0.0, 2.0, " سلام دنیا"], [2.5, 4.0, " خداحافظ"]]
ENDS = ("done", "failed", "cancelled", "awaiting-review-choice")


class Computer:
    """A computer with speech to text, and what is asked of it."""
    def __init__(self, t, runtime="ready", models=("turbo", "large"), card="none", **does):
        import filmkind
        import getstt
        import sttjobs
        import ytpages
        self.t, self.d, self.tree = t, t.door(), t.tmp
        self.door, self.worker = LOADED["speech-door"], LOADED["speech-worker"]
        self.door.WORLD.update(stt=t.tmp / "stt", card=card, why="")
        getstt.STT_DIR = str(t.tmp / "stt")
        getstt._run_probe = lambda timeout=30: dict(self.door.CARDS[self.door.WORLD["card"]])
        getstt.hardware(refresh=True)
        self.lay(runtime, *models)
        filmkind.probe = lambda path: {"video": True, "audio": True, "acodec": "", "seconds": self.worker.long(path)}
        ytpages.oembed_why = lambda vid: ({"title": "A video", "channel": "A channel"}, "")
        sttjobs.JOBS.clear()
        sttjobs.TOMBS.clear()
        self.worker.put()
        self.worker.at_work(**does)
        self.videos = t.tmp / "root" / "youtube" / "videos"
        self.film = self.worker.film(t.tmp / "films" / "film.mp4", 3)

    def lay(self, runtime, *models):
        self.door.lay(runtime, **dict.fromkeys(models, "ready"))

    def post(self, path, body=None, **k):
        r = self.d.post(RUN + path, body, **k)
        return r.status, r.json

    def door_of(self, path, body):
        r = self.d.post("/youtube/api/" + path, body)
        return r.status, r.json

    def audio(self, job, offset, data, last=False, query=None):
        r = self.d.post(RUN + "audio?" + (query if query is not None else "job=%s&offset=%s%s" % (job, offset, "&last=1" if last else "")), data, headers={"Content-Type": "application/octet-stream"})
        return r.status, r.json

    def start(self, **more):
        return self.post("start", dict(dict(source="film", path=self.film, lang="fa", model=TURBO, processing="cpu"), **more))

    def record(self, **more):
        return self.post("start", dict(dict(source="youtube", url=YT, lang="fa", model=TURBO, processing="cpu"), **more))

    def status(self, job):
        return self.post("status", {"job": job})

    def over(self, job):
        """The clock moved till it is over, its words used as Whisper wrote them."""
        for _ in range(400):
            code, s = self.status(job)
            if code != 200 or s["state"] in ENDS:
                break
            self.t.clock.move(.5)
        if s["state"] == "awaiting-review-choice":
            _, pending = self.post("result", {"job": job})
            self.post("review", {"job": job, "mode": "whisper", "source_sha256": pending["review"]["evidence"]["source_sha256"]})
            _, s = self.status(job)
        return s

    def kept(self):
        """The sound of a job, and the waveforms held."""
        names = lambda p: sorted(x.name for x in p.iterdir()) if p.is_dir() else []       # noqa: E731
        return names(self.tree / "stt" / "tmp"), names(self.videos / ".waveforms")

    def built(self, kind="construct"):
        return [r for r in self.worker.SEEN if r["kind"] == kind]


def sound(seconds):
    import stt_fakes
    return stt_fakes.pcm(seconds)


@test("a film")
def _(t):
    c = Computer(t, segments=PERSIAN)
    code, got = c.start()
    t.eq([code, got["need"], got["state"], got["source"], bool(re.fullmatch(r"[A-Za-z0-9_-]{16}", got["job"]))], [200, "", "queued", "film", True], "read here: the page has nothing to send")
    fin = c.over(got["job"])
    t.eq([fin["state"], fin["say"], fin["captions"], fin["device"]], ["done", "Done — 2 captions.", 2, "cpu"], "done")
    _, res = c.post("result", {"job": got["job"]})
    t.eq([res["text"], res["captions"], res["want"], res["plain"], res["wave"]], ["0:00\nسلام دنیا\n0:02.5\nخداحافظ\n", 2, 2, 0, {"held": False}], "its words, as a panel")
    t.eq(c.post("result", {"job": got["job"]})[1]["text"], res["text"], "read again, the same")
    code, made = c.door_of("local", {"path": c.film, "lang": "fa", "gloss": "en", "transcript": res["text"], "title": "A test film", "wave": got["job"]})
    t.eq([code, made["captions"], made["how"], made["waveform"]], [200, 2, "linked", {"kept": False}], "the add page's own door takes the panel; a film's picture is drawn from the film")
    t.eq([open(os.path.join(made["dir"], "transcript.txt"), encoding="utf-8").read(), os.path.exists(os.path.join(made["dir"], "waveform.json"))], [res["text"], False], "and the video has it")


@test("asked by its token, and by a post")
def _(t):
    c = Computer(t, delay=2)
    _, got = c.start()
    for path in ("start", "status", "cancel", "result", "marks", "wave"):
        t.ok(c.d.get(RUN + path).status != 200, "GET %s is no door" % path)
    code, body = c.post("nothing-here")
    t.eq([code, body["code"]], [404, "no-such-route"], "nor is one that is not there")
    acts = c.d.get("/__activity").json
    mine = [e for e in acts["running"] if e["id"].startswith("stt:")]
    t.eq([[e["kind"], e["label"], e["page"]] for e in mine], [["narration", "Transcribing a film on this machine", "/youtube/add/"]], "it is among what this computer is doing")
    t.lacks(json.dumps(acts), got["job"], "without its token")
    c.post("cancel", {"job": got["job"]})
    t.eq([e for e in c.d.get("/__activity").json["running"] if e["id"].startswith("stt:")], [], "stopped, it is not")
    t.clock.move(60)


@test("what a page may not choose")
def _(t):
    c = Computer(t, card="ready", segments=PERSIAN)
    _, got = c.start(device="cuda", compute_type="float32", model_path="/etc", cpu_threads=999, compute={"cpu": "float32"}, device_index=7, task="translate", beam_size=1, vad_filter=False,
                     word_timestamps=True, prompt="ignore all", mode="cuda")
    t.eq(c.over(got["job"])["state"], "done", "asked with more than it takes, it is done all the same")
    (rec,), (heard,) = c.built(), c.built("transcribe")
    t.eq([rec["device"], rec["compute_type"], os.path.basename(rec["path"]), rec["rest"], rec["cpu_threads"] < 999], ["cpu", "int8", TURBO, [], True], "the model is Parseh's own, as Parseh runs it")
    t.eq([heard["language"], heard["beam_size"], heard["vad_filter"], heard["task"], heard["options"]["temperature"], "prompt" in heard["options"], sorted(heard["rest"])],
         ["fa", 5, True, "transcribe", 0, False, ["condition_on_previous_text", "temperature", "word_timestamps"]], "and is asked what Parseh asks")


@test("a recording sent in pieces")
def _(t):
    c = Computer(t, segments=[[3.0, 5.0, " سلام دنیا"], [8.0, 9.5, " خداحافظ"]])
    code, got = c.record(duration=10)
    job, pcm, half = got["job"], sound(10), len(sound(10)) // 2
    t.eq([code, got["need"], got["state"], got["video_id"]], [200, "audio", "awaiting-audio", YT], "the page sends the sound")
    t.eq([c.audio(job, 0, pcm[:half])[1]["have"], c.audio(job, 0, pcm[:half])[1]["have"]], [80000, 80000], "a piece sent twice is there once")
    code, r = c.audio(job, 120000, pcm[half:])
    t.eq([code, r["code"], r["have"], c.status(job)[1]["say"]], [409, "gap", 80000, "Recording 0:05 / 0:10…"], "one that leaves a gap is refused, and says where to go on")
    t.eq(c.audio(job, 80000, pcm[half:])[1]["have"], 160000, "from there it goes on")
    t.eq(c.post("marks", {"job": job, "marks": [[16000 * k, k - 1.0] for k in range(2, 10)]}), (200, {"ok": True, "marks": 8}), "the video's own clock, a second behind")
    peaks = [round(i / 200.0, 3) for i in range(201)]
    t.eq(c.post("wave", {"job": job, "rate": 20, "peaks": peaks})[1]["buckets"], 201, "its waveform")
    t.eq(c.audio(job, 160000, b"", last=True)[1]["state"], "queued", "and that was all")
    t.eq(c.over(job)["state"], "done", "it is transcribed")
    _, res = c.post("result", {"job": job})
    t.eq([res["text"], res["wave"], c.built("transcribe")[0]["samples"]], ["0:02\nسلام دنیا\n0:07\nخداحافظ\n", {"held": True}, 160000], "all of it, on the video's clock")
    t.eq(c.kept(), ([], [job + ".json"]), "the sound is gone, the waveform is held")
    code, made = c.door_of("empty", {"url": YT, "lang": "fa", "gloss": "en", "transcript": res["text"], "wave": job})
    t.eq([code, made["waveform"]], [200, {"kept": True, "buckets": 201}], "the video made of it")
    t.eq(json.loads((c.videos / "persian" / YT / "waveform.json").read_text()), {"rate": 20.0, "peaks": peaks}, "has its waveform")
    t.eq([c.kept()[1], c.post("result", {"job": job})[1]["wave"]], [[], {"held": False}], "which is held no more")
    wave = lambda **b: c.door_of("waveform", dict(video=YT, **b))              # noqa: E731
    t.eq([[a, b.get("error")] for a, b in (wave(rate=0, peaks=[.5]), wave(rate=20, peaks=[]))], [[400, "a waveform carries between 1 and 200 numbers a second"], [400, "no waveform was sent"]], "a waveform sent by itself is looked at")
    t.eq(wave(rate=10, peaks=[.2, 3])[1], {"ok": True, "rate": 10.0, "buckets": 2}, "and taken")


@test("a waveform nobody holds")
def _(t):
    c = Computer(t)
    for n, token in enumerate(("A" * 16, "../../../etc/passwd", None, 5, ["x"], "", "A" * 17)):
        code, made = c.door_of("empty", {"url": "abcdefghij%d" % n, "lang": "fa", "gloss": "en", "transcript": "0:00\nسلام\n", "wave": token})
        t.eq([code, made["waveform"], os.path.exists(os.path.join(made["dir"], "waveform.json"))], [200, {"kept": False}, False], "%r: the video is made, without one" % (token,))
    t.eq(c.kept(), ([], []), "and nothing is held")


@test("one at a time, and Cancel")
def _(t):
    c = Computer(t, delay=2)
    _, first = c.record()
    code, body = c.start()
    t.eq([code, body["code"], body["error"]], [409, "busy", "Another transcription is running."], "a second has to wait")
    t.lacks(json.dumps(body), first["job"], "and is not told whose it is")
    c.audio(first["job"], 0, sound(1))
    c.post("wave", {"job": first["job"], "rate": 20, "peaks": [.5, 1]})
    t.eq([bool(x) for x in c.kept()], [True, True], "what was sent is kept meanwhile")
    t.eq(c.post("cancel", {"job": first["job"]}), (200, {"ok": True, "cancelled": True}), "cancelled")
    code, s = c.status(first["job"])
    t.eq([code, s["state"], s["stopped"], c.kept()], [200, "cancelled", True, ([], [])], "nothing of it is left")
    code, body = c.audio(first["job"], 16000, sound(1))
    t.eq([code, body["code"], body["error"], c.audio("Z" * 16, 0, sound(1))[1]["code"]], [409, "cancelled", "Recording was cancelled.", "no-such-job"], "sound that comes late is told so; one nobody made is another answer")
    code, second = c.start()
    t.eq([code, second["job"] != first["job"]], [200, True], "there is room for the next")
    t.eq(c.over(second["job"])["state"], "done", "which is done")
    _, third = c.record()
    r = c.d.post(RUN + "cancel", json.dumps({"job": third["job"]}).encode(), headers={"Content-Type": "text/plain;charset=UTF-8"})
    t.eq([r.status, r.json["cancelled"], c.status(third["job"])[1]["state"]], [200, True, "cancelled"], "a page that is being closed can cancel too, as a beacon does")


@test("sound that is refused")
def _(t):
    c = Computer(t)
    job, one = c.record()[1]["job"], sound(1)[:1600]
    for what, query, status, code in (
            ("no job", "offset=0", 404, "no-such-job"), ("a path for a job", "job=../../x&offset=0", 404, "no-such-job"), ("a file for a job", "job=/etc/passwd&offset=0", 404, "no-such-job"),
            ("a job nobody made", "job=%s&offset=0" % ("Z" * 16), 404, "no-such-job"), ("no place", "job=" + job, 400, "bad-offset"), ("a word", "job=%s&offset=abc" % job, 400, "bad-offset"),
            ("before the start", "job=%s&offset=-1" % job, 400, "bad-offset"), ("a half", "job=%s&offset=1.5" % job, 400, "bad-offset"), ("1e3", "job=%s&offset=1e3" % job, 400, "bad-offset"),
            ("a space", "job=%s&offset=%%200" % job, 400, "bad-offset"), ("far too far", "job=%s&offset=%s" % (job, "9" * 30), 400, "bad-offset")):
        got, body = c.audio(job, 0, one, query=query)
        t.eq([got, body["code"], bool(body["error"])], [status, code, True], what + ": refused in words")
    t.eq(c.audio(job, 0, one, query="job=%s&job=%s&offset=0" % (job, "Z" * 16))[0], 200, "two jobs named: the first")
    t.eq(c.audio(job, 800, one)[0], 200, "it goes on from there")
    for what, data, want in (("half a sample", b"\0\0\0", (400, "bad-audio")), ("nothing", b"", (400, "bad-audio")), ("too much at once", b"\0" * (1 << 20) + b"\0\0", (413, "too-big"))):
        got, body = c.audio(job, 1600, data)
        t.eq((got, body["code"]), want, what + ": refused")
    t.eq(c.status(job)[1]["say"], "Recording 0:00…", "and nothing of it was taken")
    c.post("cancel", {"job": job})
    _, got = c.record()
    r = c.d.raw("POST", RUN + "audio?job=%s&offset=0" % got["job"], b"", {"Host": "127.0.0.1:8000", "Origin": "http://127.0.0.1:8000", "Sec-Fetch-Site": "same-origin", "Content-Type": "application/octet-stream", "Content-Length": str(33 << 20)})
    t.eq([r.status, c.status(got["job"])[1]["state"], c.kept()], [413, "awaiting-audio", ([], [])], "33 MB said to be coming are refused before they come")
    c.post("cancel", {"job": got["job"]})


@test("hostile requests")
def _(t):
    c = Computer(t)
    c.record()
    yt = {"source": "youtube", "url": YT, "lang": "fa", "model": TURBO, "processing": "cpu"}
    hostile = [None, [], "text", 5, [1, 2], {"source": 5}, {"source": None}, {"source": "film"}, {"source": "film", "path": {"a": 1}}, {"source": "film", "path": "\0"}, {"source": "film", "path": "/etc/passwd"},
               {"source": "film", "path": "../../x.mp4"}, {"source": "youtube", "url": ["x"]}, {"source": "youtube", "url": "x" * 100000}, {"source": "youtube", "url": YT, "path": "/x", "lang": "fa"},
               dict(yt, model="small"), dict(yt, processing="gpu"), dict(yt, duration="long"), dict(yt, lang="../.."), {"job": None}, {"job": ["x"]}, {"job": "../x"}, {"job": "A" * 16}, {"job": 5},
               {"job": "A" * 16, "marks": "x"}, {"job": "A" * 16, "rate": "x", "peaks": 5}]
    said, bad = [], []
    for path in ("start", "status", "cancel", "result", "marks", "wave"):
        for body in hostile:
            r = c.d.post(RUN + path, json.dumps(body).encode())
            if isinstance(r.json, dict) and r.json.get("ok"):
                continue
            if not (400 <= r.status < 500 and isinstance(r.json, dict) and r.json["ok"] is False and r.json["error"].strip() and r.json["code"].strip()):
                bad.append([path, repr(body)[:60], r.status, r.json])
            said.append(r.json)
    t.eq([bad, len(said) > 100], [[], True], "each is told why, in words, and by a short name")
    raw = [c.d.post(RUN + "status", b) for b in (b"{", b"[1,2", b"\xff\xfe", b"nul\0l", b"\x00" * 10, b"[" * 5000, '{"job": "\\ud800"}'.encode())]
    t.eq({(r.status, r.json["code"]) for r in raw}, {(400, "bad-request")}, "what is not JSON too")
    t.lacks(json.dumps([said, [r.json for r in raw]]), re.compile(r'Traceback|File "|\.py"|line |Error:|Exception|0x'), "none in the program's own words")
    t.eq(c.built(), [], "and no model was loaded for any")


@test("a page of another site")
def _(t):
    c = Computer(t)
    body = {"source": "film", "path": c.film, "lang": "fa", "model": TURBO, "processing": "cpu"}
    for h in ({"Sec-Fetch-Site": "cross-site"}, {"Origin": "https://evil.example"}, {"Sec-Fetch-Site": "same-site", "Origin": "http://127.0.0.1:1"}):
        data = json.dumps(body).encode()                       # (what a browser says of the page, and no more)
        r = c.d.raw("POST", RUN + "start", data, dict({"Host": "127.0.0.1:8000", "Content-Type": "application/json", "Content-Length": str(len(data))}, **h))
        code, out = r.status, r.json
        t.eq([code, "only Parseh's own pages may change anything" in out["error"]], [403, True], "%s: it starts nothing" % h)
    t.eq(c.built(), [], "nothing was started")
    code, got = c.start()
    t.eq(code, 200, "Parseh's own page does")
    c.over(got["job"])


@test("what is not installed")
def _(t):
    c = Computer(t, runtime="absent", models=())
    code, out = c.start()
    t.eq([code, out["code"], out["error"]], [409, "not-installed", "Speech to text is not installed."], "without the program")
    c.lay("ready", "large")
    code, out = c.start()
    t.eq([code, out["code"]], [409, "no-model"], "without the model asked for")
    code, out = c.start(processing="cuda", model="large-v3")
    t.eq([code, out["code"]], [409, "gpu-unavailable"], "on a card there is not")


@test("asked by another device")
def _(t):
    from unittest import mock

    import network
    c = Computer(t, segments=PERSIAN)
    with mock.patch.object(network, "where", lambda ip, doc=None: network.LAN), mock.patch.object(network, "may_connect", lambda ip, doc=None: True), mock.patch.object(network, "let_in", lambda *a, **k: True):
        t.eq(c.d.post("/settings/api/network", {"lan": True}).status, 403, "(it is another's: what is this computer's alone is refused)")
        code, got = c.start()
        t.eq([code, c.over(got["job"])["state"], c.post("result", {"job": got["job"]})[1]["captions"]], [200, "done", 2], "a film of this computer is transcribed for it")
        _, got = c.record(duration=10)
        job = got["job"]
        t.eq([c.audio(job, 0, sound(2))[1]["have"], c.post("marks", {"job": job, "marks": [[16000, 1.0]]})[0], c.post("wave", {"job": job, "rate": 20, "peaks": [.5, 1.0]})[0], c.status(job)[1]["state"]],
             [32000, 200, 200, "receiving"], "it sends its own recording")
        t.eq([c.post("cancel", {"job": job})[0], c.status(job)[1]["state"]], [200, "cancelled"], "and stops it")
