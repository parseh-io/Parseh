# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TRANSCRIPTION'S WORKER ON THE TEST'S CLOCK.  lib/sttworker.py is a program of its own; here it is the same code in a thread, over the stand-in
faster-whisper of tests/fixtures/stt_runtime, whose delays the clock passes at once.  What it says goes to the job as its lines do.  (That two programs
are at work, and that one ends with the other, is journey/speech-stopped.mjs's.)

    worker = LOADED["speech-worker"];  worker.at_work(delay=4, load_delay=1, segments=[...])     what WhisperModel does, from the next start on
    worker.SEEN                        what it was built with and asked, oldest first
"""
import io
import json
import queue
import sys
import threading
from pathlib import Path

PERSIAN = [[0.0, 2.0, " سلام دنیا"], [2.5, 4.0, " خداحافظ"]]
SEEN = []
_NOW = threading.local()


class Killed(BaseException):
    """The worker was ended from outside."""


class Lines:
    """One end of a pipe: lines put, lines read, the end of it."""
    def __init__(self):
        self.q, self.closed, self.over = queue.Queue(), False, False

    def write(self, text):
        self.q.put(text)

    def flush(self):
        pass

    def readline(self, _most=None):
        line = "" if self.over else self.q.get()
        self.over = self.over or not line
        return line

    def close(self):
        self.closed = True


class Worker:
    """What the job holds of its worker."""
    pid = 0

    def __init__(self, spec, log):
        import sttworker
        self.stdin, self.stdout, self.rc, self.dead, self.log = Lines(), Lines(), None, False, log
        self.thread = threading.Thread(target=self.run, args=(sttworker, spec), daemon=True)
        self.thread.start()

    def run(self, sttworker, spec):
        _NOW.worker = self
        try:
            rc = sttworker.main(["sttworker", spec])
        except Killed:
            rc = -9
        self.ended(rc)

    def ended(self, rc):
        if self.rc is None:
            self.rc = rc
            self.stdout.write("")

    def kill(self):
        self.dead = True
        self.ended(-9)

    def poll(self):
        return self.rc

    def wait(self, _limit=None):
        return self.rc


class Here:
    """The worker's own `sys`: its input is the job's end of the pipe, what it says of itself goes to its log."""
    def __getattr__(self, name):
        if name == "stdin":
            return _NOW.worker.stdin
        if name == "stderr":
            return _NOW.worker.log
        return getattr(sys, name)


def at_work(**cfg):
    import faster_whisper
    faster_whisper.CONFIG = dict({"segments": PERSIAN}, **cfg)


def put():
    """The worker in place of the program, over the stand-in faster-whisper."""
    fixtures = str(Path(__file__).resolve().parents[2] / "fixtures" / "stt_runtime")
    if fixtures not in sys.path:
        sys.path.insert(0, fixtures)
    import faster_whisper
    import sttjobs
    import sttworker

    def send(message):
        if _NOW.worker.dead:
            raise Killed()
        _NOW.worker.stdout.write(json.dumps(message) + "\n")

    def spawn(_gs, job, spec):
        with sttjobs.LOCK:
            if job["cancelled"]:
                return None
            job["proc"] = Worker(spec, io.StringIO())
            sttjobs.CHILDREN.add(job["proc"])
        return job["proc"]
    faster_whisper._log = lambda kind, **said: SEEN.append(dict(said, kind=kind))
    sttworker.send, sttworker.sys, sttworker.watch_parent = send, Here(), lambda _pid: None
    sttjobs._spawn, sttjobs._kill = spawn, lambda proc: proc.kill()
    SEEN.clear()
    at_work()


def film(path, seconds=3):
    """A film of so many seconds: a tone."""
    import stt_fakes
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    return stt_fakes.write_wav(str(path), seconds)


def long(path):
    """How many seconds such a film is."""
    import wave
    try:
        with wave.open(str(path)) as w:
            return w.getnframes() / w.getframerate()
    except (OSError, wave.Error, EOFError):
        return None
