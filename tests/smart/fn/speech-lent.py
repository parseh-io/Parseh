# SPDX-License-Identifier: GPL-3.0-or-later
"""A TRANSCRIPTION LENT TO ANOTHER COMPUTER (lib/syncjobs.py "transcribe" and "word-align", lib/sttjobs.py): the recording goes there by its sound, its own Whisper hears it, and the words
come back into the review of the computer that asked.  Two whole Parseh, paired and synced (partner.py), each with its own speech to text; the worker is lib/sttworker.py itself over a
stand-in faster-whisper (scenes/speech-worker.py), and the aligner's words are spread evenly.  The call between them is partner.py's:
no recording is carried over real TLS here."""
import json
import os

from fn import test
from scene import LOADED

TURBO, RUN = "large-v3-turbo", "/youtube/api/transcribe/"
SEGMENTS = [[0.0, 1.5, " uno due tre"], [2.0, 3.5, " quattro cinque"]]
ASKED = {"source": "youtube", "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "lang": "it", "model": TURBO, "processing": "auto"}
BYTES = 16000 * 2                       # a second of the recording


def speech(s, installed, send, accept, aligner=False):
    """This computer's speech to text, and whether it asks others and does their work."""
    import getstt
    import syncjobs
    import ytpages
    door, worker = LOADED["speech-door"], LOADED["speech-worker"]
    door.WORLD.update(stt=s.tree / "stt", card="none", why="")
    getstt.STT_DIR = str(s.tree / "stt")
    getstt._run_probe = lambda timeout=30: dict(door.CARDS["none"])
    getstt.hardware(refresh=True)
    door.lay("ready" if installed else "absent", **({"turbo": "ready"} if installed else {}))
    ytpages.oembed_why = lambda vid: ({"title": "A video", "channel": "A channel"}, "")
    worker.put()
    worker.at_work(segments=SEGMENTS)
    if aligner:
        syncjobs.CAPS_FORCE["*"] = {"aligners": ["it"]}
        syncjobs.RUNNERS["word-align"] = aligned
    syncjobs.set_switches(send=send, accept=accept)
    syncjobs.caps_changed()
    syncjobs.start()


def aligned(rec, say):
    """An aligner: each caption's words, one after another in its time."""
    import syncjobs
    files = syncjobs._pull_inputs(rec, say)
    with open(files["segments.json"], encoding="utf-8") as fh:
        segments = json.load(fh)
    if os.path.getsize(files[rec["args"]["audio"]]) != 4 * BYTES:
        raise syncjobs.JobFailed("not the recording that was made")
    for g in segments:
        words = g["text"].split()
        one = (g["end"] - g["start"]) / len(words)
        g["words"] = [{"text": w, "start": round(g["start"] + k * one, 3), "end": round(g["start"] + (k + 1) * one, 3), "score": .9} for k, w in enumerate(words)]
    out = os.path.join(syncjobs._files_dir(rec["id"]), "aligned.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(segments, fh)
    return {"result": {"made": 5}, "outputs": {"segments.json": out}}


def kept(s):
    """What is kept of others' recordings, and of a review put off."""
    names = lambda p: sorted(x.name for x in p.iterdir()) if p.is_dir() else []         # noqa: E731
    return names(s.tree / "config/sync/jobs"), names(s.tree / "root/youtube/videos/.pending-transcriptions")


class Two:
    def __init__(self, t, here, desk):
        self.t, self.s = t, t.stand()
        self.desk = self.s.partner("Desk")
        self.desk.do(speech, *desk)
        speech(self.s, *here)
        import syncjobs
        import syncpeer
        t.clock.move(syncjobs.CAPS_TTL + 1)             # what each knew of the other before it had any speech to text is asked again
        self.id = syncpeer.partners()[0]["id"]

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        import syncjobs
        self.desk.back()
        syncjobs.stop()

    def post(self, path, body, **k):
        r = self.s.doors.post(RUN + path, body, **k)
        return r.status, r.json

    def record(self, job):
        import stt_fakes
        data, got = stt_fakes.pcm(4), None
        for at in range(0, len(data), 64000):
            part = data[at:at + 64000]
            code, got = self.post("audio?job=%s&offset=%d%s" % (job, at // 2, "&last=1" if at + 64000 >= len(data) else ""), part, headers={"Content-Type": "application/octet-stream"})
            if code != 200:
                raise AssertionError(got)
        return got

    def until(self, job, done, most=400):
        """The clock moved until `done` of what the page is told; -> that, and all it was told on the way."""
        said = []
        for _ in range(most):
            s = self.post("status", {"job": job})[1]
            if not said or said[-1] != s["say"]:
                said.append(s["say"])
            if done(s) or s["state"] in ("failed", "cancelled"):
                break
            self.t.clock.move(.5)
        return s, said


def lent(two, t):
    code, no = two.post("start", ASKED)
    t.eq([code, no["code"], [(p["id"], p["can"]) for p in no["jobs"]["send"]]], [409, "not-installed", [(two.id, True)]], "nothing to hear it with here: the computer that can is offered")
    code, got = two.post("start", dict(ASKED, send_to=two.id))
    t.eq([code, got.get("lent"), got.get("need")], [202, {"to": two.id}, "audio"], "sent there, the recording is what is wanted")
    return got["job"]


@test("a recording heard on another computer")
def _(t):
    with Two(t, (False, True, False), (True, False, True)) as two:
        slim = two.s.doors.post("/lookup/api/speech", {}).json
        t.eq([(p["id"], p["models"]) for p in slim["lend"]], [(two.id, [TURBO])], "the add page knows what the other has")
        job = lent(two, t)
        t.eq(two.post("marks", {"job": job, "marks": [[0, 0.0], [64000, 4.0]]})[0], 200, "where the recording stands in the film")
        t.eq(two.record(job)["state"], "queued", "all of it is here")
        s, said = two.until(job, lambda s: s["state"] == "done")
        t.eq([s["state"], any(x.startswith("On Desk") for x in said)], ["done", True], "it is done there, as the page says")
        code, res = two.post("result", {"job": job})
        t.eq([code, res["text"]], [200, "0:00\nuno due tre\n0:02\nquattro cinque\n"], "and its words are here")
        t.has(res["notes"], "Transcribed on Desk.", "with where they were made")
        t.eq([res["words"]["held"], bool(res["review"]["evidence"])], [True, True], "the time of each word too, and what a review goes by")
        t.eq(sorted(n for n in kept(two.s)[1] if n.startswith(job)), [job + ".json", job + ".pcm"], "kept with its recording till it is used")
        t.clock.move(30)
        t.eq(two.desk.do(kept), ([], []), "and the other keeps nothing of it")


@test("the other computer falls silent as it works")
def _(t):
    import syncjobs
    with Two(t, (False, True, False), (True, False, True)) as two:
        two.desk.do(lambda _s: LOADED["speech-worker"].at_work(segments=SEGMENTS, delay=30))
        job = lent(two, t)
        two.record(job)
        s, _said = two.until(job, lambda s: s["say"].startswith("On Desk"))
        t.has(s["say"], "On Desk", "it is at work")
        two.desk.silent()
        t0 = t.clock.now()
        s, _said = two.until(job, lambda s: s["say"].startswith("Waiting for Desk"), 2000)
        t.has(s["say"], "Waiting for Desk", "no answer: the job is taken back")
        t.has(s["say"], "does not answer", "and why is said")
        t.ok(t.clock.now() - t0 >= syncjobs.DEADLINE - syncjobs.TICK, "not before it had its time", t.clock.now() - t0)
        t.clock.move(600)
        t.eq(two.post("status", {"job": job})[1]["state"], "queued", "with nobody to do it, it waits and does not fail")
        two.desk.back()
        s, _said = two.until(job, lambda s: s["state"] == "done", 4000)
        t.eq([s["state"], "uno due tre" in two.post("result", {"job": job})[1]["text"]], ["done", True], "there again, it does it")


@test("the exact time of each word, made on another computer")
def _(t):
    with Two(t, (True, True, False), (False, False, True, True)) as two:
        asked = dict(ASKED, exact=True)
        code, no = two.post("start", asked)
        t.eq([code, no["code"], no["jobs"]["kind"], [(p["id"], p["can"]) for p in no["jobs"]["send"]]], [409, "aligner-elsewhere", "word-align", [(two.id, True)]], "no aligner here: the computer that has one is offered")
        code, got = two.post("start", dict(asked, send_to=two.id, send_kind="word-align"))
        t.eq([code, got.get("code"), got.get("error")], [200, None, None], "it is heard here")
        two.record(got["job"])
        s, said = two.until(got["job"], lambda s: s["state"] == "done")
        t.eq([s["state"], any(x.startswith("Making exact word times") for x in said)], ["done", True], "and its times are made there, as the page says")
        res = two.post("result", {"job": got["job"]})[1]
        t.has(res["notes"], "Exact word times made on Desk.", "with where")
        t.eq([res["text"], res["words"]["held"], res["words"].get("source")], ["0:00\nuno due tre\n0:02\nquattro cinque\n", True, "aligner"], "the words are Whisper's, their times the aligner's")
        code, got = two.post("start", dict(asked, align_here=True))
        t.eq(code, 200, "«Not now»: Whisper's own times, and no question")
        two.post("cancel", {"job": got["job"]})
