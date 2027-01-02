#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Jobs lent between paired computers (a0.7.0, lane D; docs/sync.md "Jobs").

A computer that cannot do a heavy piece of work -- build a book's PDF without
LaTeX, estimate by the sound without NumPy or ffmpeg, align a narration, build a
studio document's PDF without XeLaTeX, make the LaTeX drawings nobody made -- may
send it to a paired Parseh that can, and the result comes back.  Two switches,
both OFF on a fresh install and never synced (config/sync/jobs.json is this
device's): "send heavy jobs to paired computers" and "accept jobs from paired
devices".

    switches() -> {"send", "accept"};  set_switches(send=None, accept=None)
    capabilities(partner_id=None) -> {"whisper": [models], "latex", "aligners": [codes],
                                      "analyzers": [codes], "gpu", "accepts", ...}
    jobs() -> [{"id", "kind", "title", "state", "asked_by", "asked_by_name",
                "taken_by", "taken_by_name", "reason", "at", ...}]
    cancel(job_id) -> {"ok"};  waiting_here() -> [jobs asked here, not finished]
    ask(kind, args, title, unit=None, prefer=None) -> the job;  view(job_id)
    can_here(kind, args) -> (bool, why);  who_can(kind, args) -> [partners]

THE RECORD IS THE ASKER'S, AND TRAVELS BY ITS OWN OPS -- NOT AS A SYNCED UNIT.
A job is a record: what to do (`kind`, `args`), on what (`unit` and the hash it
had when asked, or the values in `args`), who asked, who can do it, its state.
It lives in the asking computer's config/sync/jobs.json, and that computer
alone decides who has it.  Taking is therefore an exchange, not a race: the
asker offers the job to ONE partner at a time (`jobs.offer`), and only an
answer "taken" makes that partner its holder.  An offer that got no answer is
asked about (`jobs.state`) before the job is offered to anyone else.  A synced
record would have made every computer an author of the same state, and two
partners taking one job a conflict for lane C's rules to settle after the fact.

THE STATES (said in words on the page that started it):
    waiting   -> "waiting for a computer"   nobody has it; it waits, whatever
                 the silence, and never fails for want of a partner
    taken     -> "on <partner>"             the partner answers `jobs.state`;
                 one silent for longer than DEADLINE gives it back (waiting)
    done      -> "done"                     the result is here
    failed    -> the reason, in words       the partner said why
    cancelled                               asked away here

THE RESULT COMES BACK AS ORDINARY CHANGES.  A job on a unit (a book's source)
runs on the partner's own copy, which it first HOLDS at the asker's version
(syncexchange.fetch: a partner that left the book out takes it in); what the
pipeline writes into that unit reaches the asker through the exchange
(sync_from the taker, at once, as well as by the scheduler).  What sync never
carries -- a built PDF, a reader (docs/sync.md: built pages never sync) -- comes
back as the job's OUTPUT FILES (`jobs.blob`, by sha256, in chunks), written into
the asker's own copy of the unit.  A small answer (an estimate's times) comes
back in `result`.

Standard library only; the pipelines are imported where a job runs.
"""
import contextlib
import hashlib
import json
import os
import secrets
import shutil
import sys
import threading
import time
import traceback

LIB = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(LIB)
if LIB not in sys.path:
    sys.path.insert(0, LIB)

import stopping    # noqa: E402  a cancel stops the work, whatever kind it is (a0.8.8)
import syncid      # noqa: E402
import workstate
import synclog     # noqa: E402
import syncunits   # noqa: E402

DEADLINE = 120.0        # seconds a partner that took a job may stay silent before it is given back
TICK = 2.0              # how often the asker looks at its jobs
TIMEOUT = 10.0          # one call to a partner
CAPS_TTL = 60.0         # how long a partner's capabilities are trusted before they are asked again
KEEP_DONE = 24 * 3600   # a finished job stays on the list for a day
CHUNK = 1 << 20         # one piece of an output file
MAX_DOING = 1           # jobs this computer works on for others at once
# A JOB THAT IS A BUTTON (a0.8.3, the Words door's sentence read by a linked computer's translator): followed every
# QUICK_TICK while one is open, never counted against MAX_DOING, never on the activity list, Settings -> Jobs or
# the device's notifications -- the page that asked says it, and nothing else does
QUICK = ("translate", "choose")
QUICK_TICK = 0.2
QUICK_KEEP = 600
TRANSLATE_MAX = 2000    # the longest text a translate job carries (an exercise's sentence is far shorter)

STATES = ("waiting", "taken", "done", "failed", "cancelled")
OPEN = ("waiting", "taken")

_LOCK = threading.RLock()
_DOCS = {}              # the file's path -> its contents (one install; several in a test's one process)
_CAPS = {}              # partner id -> {"caps", "at", "name"}
_HERE = {}              # the file's path -> {"caps", "at"}: this computer's own, worked out
_LOOP = {"thread": None, "stop": None, "wake": threading.Event()}
CAPS_FORCE = {}         # a test's seam: install id (or "*") -> keys put over that computer's own capabilities
INLINE = False          # a test's seam: a taken job runs in the offer's own call, and a fetch too
ON_APPLIED = []         # callbacks(job) after a job's output files were written here (serve.py: the library page)
ON_ENDED = []           # callbacks(job) once, when a job asked here has ended (lib/jobsdoors.py: the film it pinned)
FINISH = {}             # kind -> fn(args, result) -> what the page that asked is answered (serve.py: the estimate)
DOC_BUILD = None        # fn(doc folder, args) -> the studio's build answer (serve.py: the studio's build_pdf, lane J)


class _LacksInput(Exception):
    """An input named by its content that neither the asker nor the taker has."""


class JobFailed(Exception):
    """A job that ran and could not be done; the message is said to the person."""


# ------------------------------------------------------------------ this device's file
def _path():
    return os.path.join(synclog.home(), "jobs.json")


def _doc():
    p = _path()
    if p not in _DOCS:
        try:
            with open(p, encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, ValueError):
            doc = {}
        doc = doc if isinstance(doc, dict) else {}
        doc = {"asked": doc.get("asked") if isinstance(doc.get("asked"), dict) else {},
               "doing": doc.get("doing") if isinstance(doc.get("doing"), dict) else {}}
        # a job this computer was working on for another did not survive a
        # restart: forgotten, so the asker hears "unknown" and puts it back in its
        # queue, for any computer, this one included (a0.7.5 P4.1: never dropped for
        # good).  Its input files stay here, so an offer of it again finds them and
        # nothing is sent twice (_inputs_needed, _fetch_file)
        # ... and a button's job in any state: its answer was never in the file
        for jid in [j for j, r in doc["doing"].items() if r.get("state") == "taken" or r.get("kind") in QUICK]:
            doc["doing"].pop(jid)
            shutil.rmtree(_made(jid), ignore_errors=True)       # stopped as it was made ready to be fetched
        # a transcription asked by the add page of a COMPUTER lived in that page's job
        # (lib/sttjobs.py), in memory, and its recording in a temporary file a restart
        # sweeps: it cannot come back to anything, so it is taken back from whoever has
        # it.  A device's film job (lib/jobsdoors.py) keeps its film until it ends, and
        # its result comes back to the page that follows it: it goes on (a0.7.5 P4.1)
        for r in doc["asked"].values():
            if r.get("state") not in OPEN:
                continue
            if r.get("kind") in QUICK:           # the page that waited for it is gone, and so is its sentence
                r["drops"] = list(dict.fromkeys((r.get("drops") or []) + [
                    x for x in (r.get("taken_by"), r.get("asked_of")) if x]))
                r.update(state="cancelled", reason="Parseh was restarted", say="cancelled")
            elif r.get("kind") in ("transcribe", "word-align") and not _inputs_kept(r):
                r["drops"] = list(dict.fromkeys((r.get("drops") or []) + [
                    x for x in (r.get("taken_by"), r.get("asked_of")) if x]))
                r.update(state="cancelled", reason="Parseh was restarted, so the recording is gone",
                         say="cancelled")
            else:
                r["resumed"] = True
        _DOCS[p] = doc
        for rec in doc["asked"].values():
            _job_work(rec)
    return _DOCS[p]


def _inputs_kept(rec):
    """A job whose input files outlive a restart: a device's film (args.source.kind "film"), still where it was."""
    if ((rec.get("args") or {}).get("source") or {}).get("kind") != "film":
        return False
    files = rec.get("inputs") or {}
    return bool(files) and all(f.get("path") and os.path.isfile(f["path"]) for f in files.values())


def at_start():
    """Read at a start, before the first answer (serve.py _after_bind): the jobs left open are in /__work from it."""
    if os.path.isfile(_path()):
        with _LOCK:
            _doc()


_WORK = {}


def _job_work(rec):
    key = (_path(), rec["id"])
    old = _WORK.get(key)
    if rec.get("state") != "taken" or rec.get("waits") == "person":
        if old:
            _WORK.pop(key).close()
        return
    # THE PARTNER'S STAGE AND COUNT (a0.7.3 P4), as its jobs.state said them at the last look (_follow, every TICK):
    # `stage` its words ("building the PDF…", "drawing 2 of 5…"), done/total where it counts, else 0/0 and the
    # shell draws an indeterminate bar with the stage named
    progress = rec.get("progress") if isinstance(rec.get("progress"), (list, tuple)) else [0, 0]
    progress = (list(progress) + [0, 0])[:2]
    done, total = (_whole(x) for x in progress)
    fields = dict(phase="job", title=rec.get("title") or "Sent job", kind=rec["kind"],
                  partner_name=rec.get("taken_by_name"), done=min(done, total), total=total,
                  stage=rec.get("their_say") or "taken by %s" % (rec.get("taken_by_name") or "a computer"))
    if rec.get("resumed"):
        fields["resumed"] = True
    if old:
        old.update(**fields)
    else:
        _WORK[key] = workstate.Work("job", rec.get("taken_by"), **fields)


def _whole(x):
    try:
        return max(0, int(x or 0))
    except (TypeError, ValueError):
        return 0


def _save():
    p = _path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({k: {j: _written(r) for j, r in d.items()} for k, d in _DOCS[p].items()}, fh,
                  ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(tmp, p)


QUICK_ARGS = ("from", "to", "code", "gloss")      # what a button's job says of itself: never its sentence


def _written(rec):
    """A job as jobs.json keeps it: a button's (QUICK) without its sentence and its answer, which are held in memory
    alone (a0.8.11), on the computer that asks and on the one that answers."""
    if rec.get("kind") not in QUICK:
        return rec
    return dict(rec, args={k: v for k, v in (rec.get("args") or {}).items() if k in QUICK_ARGS}, result=None)


def _files_dir(jid):
    return os.path.join(synclog.home(), "jobs", jid)


# ------------------------------------------------------------------ the switches
# config/sync/jobs-switches.json, read at every ask: a small file of its own,
# so that what is written there holds at once (a test, or a page of lane E's)
def _switches_path():
    return os.path.join(synclog.home(), "jobs-switches.json")


def switches():
    """{"send": "send heavy jobs to paired computers", "accept": "accept jobs
    from paired devices"}: both False on a fresh install; this device's."""
    try:
        with open(_switches_path(), encoding="utf-8") as fh:
            sw = json.load(fh)
    except (OSError, ValueError):
        sw = {}
    sw = sw if isinstance(sw, dict) else {}
    send, accept = sw.get("send") is True, sw.get("accept") is True
    with contextlib.suppress(Exception):
        import appmode
        if appmode.on():
            # A DEVICE HAS NO "SEND" SWITCH (a0.7.1 4B, the owner's decision 5): every job is asked by a
            # tap on the thing's own page, so a paired computer is enough for the buttons.  AND IT NEVER
            # ACCEPTS ONE (fix A): it only calls, so nobody could hand it a job, and it could run none
            send, accept = True, False
    return {"send": send, "accept": accept}


def set_switches(send=None, accept=None):
    with _LOCK:
        sw = switches()
        if send is not None:
            sw["send"] = bool(send)
        if accept is not None:
            sw["accept"] = bool(accept)
        p = _switches_path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(sw, fh)
        os.replace(p + ".tmp", p)
    wake()
    return switches()


# ------------------------------------------------------------------ what a computer can do
def _caps_here():
    caps = {"whisper": [], "latex": False, "aligners": [], "analyzers": [], "gpu": False,
            "accepts": switches()["accept"], "reader": False, "estimate": False, "ffmpeg": False,
            "narration": True, "send_only": False, "compilers": []}
    with contextlib.suppress(Exception):
        caps["send_only"] = bool(syncid.device().get("send_only"))
    with contextlib.suppress(Exception):
        import getstt
        import speechmodels
        if getstt.runtime_ready():
            caps["whisper"] = [m for m in speechmodels.MODELS if getstt.model_ready(m)]
        caps["aligners"] = [c for c in getstt.ALIGNERS if getstt.aligner_ready(c)]
        hw = getstt._HW.get("data")          # the last look; never a probe from here
        caps["gpu"] = bool(isinstance(hw, dict) and hw.get("ready"))
    with contextlib.suppress(Exception):
        import runtime
        prefix, python = runtime.find_env()
        caps["latex"] = bool(runtime.tool("lualatex", prefix))
        caps["reader"] = bool(python)
    with contextlib.suppress(Exception):
        # the TeX compilers this computer has (lib/latexdraw.py): a studio document's PDF needs
        # XeLaTeX, a LaTeX block's drawing the compiler of its theme (lane J)
        import latexdraw
        caps["compilers"] = sorted(c for c, info in latexdraw.compilers().items() if info)
    with contextlib.suppress(Exception):
        import importlib.util
        caps["estimate"] = (importlib.util.find_spec("numpy") is not None
                            and os.path.isfile(os.path.join(LIB, "wavealign.py")))
    with contextlib.suppress(Exception):
        import audiofile
        caps["ffmpeg"] = bool(audiofile.have_ffmpeg())
    with contextlib.suppress(Exception):
        import analysispins
        import analyzer
        caps["analyzers"] = [c for c in analysispins.UDPIPE_MODELS if analyzer.available(c)]
    with contextlib.suppress(Exception):
        # a0.7.1 4B: a Chromium to record a YouTube video's sound by itself (1E's list); the
        # transcript's model and exact times as the device's send sheet shows them
        import jobsrecord
        caps["recorder"] = bool(jobsrecord.find_chrome())
    caps["translate"] = _translate_dirs()
    caps["gloss"] = _gloss_pairs()
    with contextlib.suppress(Exception):
        import jobplace
        caps["gloss_pace"] = jobplace.gloss_paces()      # its own measured paces, so a page can say how long there
    caps["own_missing"] = _own_missing()
    caps["choose"] = bool(caps["gloss"])          # and says what it would choose for one word (a0.8.7, 27 December)
    caps["choose_now"] = caps["choose"]           # ... in the call itself, no job (a0.8.11, op_choose)
    caps["gloss_count"] = _count_pairs()
    caps["reads"] = _reads()
    caps["reviews"] = REVIEW_V if _here_review({})[0] else False
    caps.update(CAPS_FORCE.get("*") or {})
    caps.update(CAPS_FORCE.get(syncid.install_id()) or {})
    caps["accepts"] = switches()["accept"]
    return caps


def capabilities(partner_id=None):
    """What this computer (None) or a partner can do: worked out from what
    Settings has installed, never typed.  A partner's are what it last said
    (asked again after CAPS_TTL); one never heard from answers all-false
    with "known": False."""
    if partner_id is None:
        with _LOCK:
            got = _HERE.get(_path())
            if got is None or time.time() - got["at"] > CAPS_TTL:
                got = _HERE[_path()] = {"caps": _caps_here(), "at": time.time()}
            return dict(got["caps"], known=True, accepts=switches()["accept"])
    got = _CAPS.get(partner_id)
    if got is None or time.time() - got["at"] > CAPS_TTL:
        with contextlib.suppress(Exception):
            got = _ask_caps(partner_id)
    if got is None:
        return {"whisper": [], "latex": False, "aligners": [], "analyzers": [], "gpu": False,
                "accepts": False, "compilers": [], "known": False}
    return dict(got["caps"], known=True)


_ASKING = set()          # the partners whose capabilities are being asked again in the background


def heard_caps(pid):
    """What a partner last said of itself (its capabilities), or None -- never a
    call from the caller's thread: a page drawing a pack's state must not wait on
    a computer that may be off.  An answer older than CAPS_TTL, or none, is asked
    again in a thread of its own, so the next look has it."""
    got = _CAPS.get(pid)
    if (got is None or time.time() - got["at"] > CAPS_TTL) and ASK_IN_BACKGROUND:
        with _LOCK:
            go = pid not in _ASKING
            _ASKING.add(pid)
        if go:
            def ask():
                try:
                    _ask_caps(pid)
                except Exception:                     # noqa: BLE001 -- not heard: asked at the next look
                    pass
                finally:
                    with _LOCK:
                        _ASKING.discard(pid)
            threading.Thread(target=ask, daemon=True).start()
    return got["caps"] if got else None


def caps_changed():
    """What this computer can do has just changed (a pack built, sentences fetched again): its capabilities
    are worked out afresh at the next ask, not CAPS_TTL later -- a device that has just fetched a pack would
    otherwise hear, for a minute, that the pack it holds is behind."""
    with _LOCK:
        _HERE.pop(_path(), None)


ASK_IN_BACKGROUND = True   # a test's seam: the fake world swaps installs in one thread, so no thread may ask


def _ask_caps(pid):
    ans, _ = _call(pid, "jobs.caps", {}, timeout=5.0)
    rec = {"caps": ans.get("caps") or {}, "at": time.time(), "name": ans.get("name") or ""}
    _CAPS[pid] = rec
    return rec


# ------------------------------------------------------------------ the kinds of job
def _book_args(args):
    return args.get("what") if args.get("what") in ("pdf", "html") else "pdf"


def _need_book(caps, args):
    return bool(caps.get("reader")) and (_book_args(args) == "html" or bool(caps.get("latex")))


def _here_book(args):
    caps = capabilities()
    if not caps.get("reader"):
        return False, "this computer cannot build a book's reader: Parseh's reading environment is not installed"
    if _book_args(args) == "pdf" and not caps.get("latex"):
        return False, "this computer cannot build the PDF: LaTeX (lualatex) is not installed"
    return True, ""


def _need_estimate(caps, args):
    return bool(caps.get("estimate")) and (args.get("values") is not None or bool(caps.get("ffmpeg")))


def _here_estimate(args):
    caps = capabilities()
    if not caps.get("estimate"):
        return False, "this computer cannot estimate by the sound: NumPy is not installed"
    if args.get("values") is None and not caps.get("ffmpeg"):
        return False, "this computer cannot read the recording: ffmpeg is not installed"
    return True, ""


def _run_book(rec, say):
    import bookbuild
    d = syncunits.locate(rec["unit"]).where
    what = _book_args(rec["args"])
    t0 = time.time()
    bookbuild.start(d, what, stopped=lambda: _stopped(rec))      # one already running here is only followed
    while True:
        stopping.check()
        st = bookbuild.status(d)
        if st.get("state") != "running":
            break
        last = next((ln.strip() for ln in reversed(st.get("log") or []) if ln.strip()), "")
        say(last or "building…")
        time.sleep(1.0)
    if st.get("state") != "done":
        lines = [ln.strip() for ln in (st.get("log") or []) if ln.strip()]
        err = next((ln for ln in lines if ln.startswith("!") or "FAILED" in ln), None)
        raise JobFailed("the build failed on %s: %s" % (syncid.name(), err or " / ".join(lines[-2:]) or "no log"))
    return {"result": {"what": what, "took": round(time.time() - t0, 1)}, "outputs": _built_files(d, what)}


def _built_files(d, what):
    """What a book's build made that sync never carries: its PDF and its reader."""
    out = {}
    if what == "pdf":
        for f in sorted(os.listdir(d)):
            if f.endswith(".pdf") and os.path.isfile(os.path.join(d, f)):
                out[f] = os.path.join(d, f)
    reader = os.path.join(d, "reader")
    for here, dirs, files in os.walk(reader):
        dirs[:] = [x for x in dirs if not x.startswith(".")]
        for f in files:
            if f.startswith(".") or f.endswith((".tmp", ".part")):
                continue
            p = os.path.join(here, f)
            out[os.path.relpath(p, d).replace(os.sep, "/")] = p
    return out


def _run_estimate(rec, say):
    import wavealign
    a = rec["args"]
    values, times = a.get("values"), a.get("times")
    if values is None:
        import audiofile
        u = syncunits.locate(rec["unit"])
        src = syncunits.path_of(u, a["inner"])
        values = audiofile.envelope(src, a["start"], a["end"], a.get("rate") or 100)
    say("estimating…")
    try:
        res = wavealign.estimate_pieces(values, a["end"] - a["start"], a["texts"], a["kind"],
                                        sample_times=times)
    except MemoryError:
        raise JobFailed("this stretch is too long to estimate by the sound at once")
    except ValueError as e:
        raise JobFailed(str(e))
    return {"result": json.loads(json.dumps(res, default=float))}


def _run_align(rec, say):
    """The narration's alignment, as the reader's align button runs it
    (serve.py _narration_align): lib/timestamp.py, then the reader."""
    import subprocess
    d = syncunits.locate(rec["unit"]).where
    a = rec["args"]
    cmd = [sys.executable, os.path.join(LIB, "timestamp.py")]
    if a.get("narration"):
        cmd += ["--narration", str(a["narration"])]
    if a.get("force"):
        cmd.append("--force")
    with contextlib.suppress(Exception):
        import audiofile
        if not audiofile.have_ffmpeg():
            cmd.append("--no-snap")
    # a cancel ends the alignment; once its times are in the book, the reader that shows them is made all the same
    for what, c, go in (("aligning", cmd, stopping.run),
                        ("the reader", [sys.executable, os.path.join(LIB, "tex2html.py")], subprocess.run)):
        say(what + "…")
        r = go(c, cwd=d, capture_output=True, text=True, timeout=3600)
        if r.returncode:
            tail = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()[-1:] or ["no output"]
            raise JobFailed("%s failed on %s: %s" % (what, syncid.name(), tail[0]))
        if c is cmd:
            # the times are the book's from now, not from the job's end: a program wrote them, which tells the change log
            # nothing, and an edit made elsewhere while the reader is made would count as older than they are
            with contextlib.suppress(Exception):
                synclog.refresh(rec["unit"])
    return {"result": {}, "outputs": _built_files(d, "html")}


def _need_stt(caps, args):
    have = caps.get("whisper") or []
    return bool(have) and (not args.get("model") or args.get("model") in have)


def _here_stt(args):
    import sttjobs
    gs = sttjobs._getstt()
    if not gs.runtime_ready():
        return False, "this computer cannot transcribe: speech to text is not installed"
    if args.get("model") and not gs.model_ready(args["model"]):
        return False, "this computer cannot transcribe: the model %s is not installed" % args["model"]
    if not args.get("model") and not capabilities().get("whisper"):
        return False, "this computer cannot transcribe: no Whisper model is installed"
    # `again`: the one running is this very one, waiting for another computer and chosen again (sttjobs.move)
    if sttjobs.busy() and args.get("again") is not True:
        return False, "%s is transcribing something else" % syncid.name()
    return True, ""


def _run_stt(rec, say):
    """A recording made on the asking computer, transcribed here by the add
    page's own pipeline (lib/sttjobs.py run_lent): the recording is fetched
    from the asker first (jobs.input, by sha256, in pieces)."""
    import sttjobs
    files = _pull_inputs(rec, say)
    out = os.path.join(_files_dir(rec["id"]), "out")
    os.makedirs(out, exist_ok=True)
    return sttjobs.run_lent(rec, files, out, say, lambda: rec.get("state") != "taken")


def _need_words(caps, args):
    return bool(args.get("lang")) and args.get("lang") in (caps.get("aligners") or [])


def _here_words(args):
    if _need_words(capabilities(), args):
        return True, ""
    return False, "this computer has no aligner for exact word times in %s" % (args.get("lang") or "that language")


def _run_words(rec, say):
    """Exact word times for a transcription made on the asking computer: its
    recording and Whisper's segments are fetched (jobs.input), this computer's
    aligner (lib/ctcalign.py, in the speech runtime as the worker runs it)
    makes the words, and the segments go back as the output segments.json.
    The asker's review takes them in; the video's wordtimes.json then travels
    with the video like any edit (a0.7.0 lane G)."""
    import subprocess
    import getstt
    a = rec["args"]
    files = _pull_inputs(rec, say)
    audio = files.get(a.get("audio") or "")
    segs = files.get("segments.json")
    if not audio or not segs:
        raise JobFailed("the recording did not arrive")
    folder = getstt.aligner_path(a.get("lang"))
    if not folder:
        raise JobFailed("%s has no aligner for %s any more" % (syncid.name(), a.get("lang")))
    out_dir = os.path.join(_files_dir(rec["id"]), "out")
    os.makedirs(out_dir, exist_ok=True)
    spec = os.path.join(_files_dir(rec["id"]), "align.json")
    out = os.path.join(out_dir, "segments.json")
    with open(spec, "w", encoding="utf-8") as fh:
        json.dump({"audio": audio, "audio_kind": "pcm16" if a.get("audio") == "audio.pcm" else "media",
                   "segments": segs, "aligner": folder, "out": out}, fh)
    env = dict(os.environ)
    with contextlib.suppress(Exception):
        env.update(getstt.worker_env())
    env.update(PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    say("making exact word times…")
    r = stopping.run([sys.executable, "-B", os.path.join(LIB, "ctcalign.py"), spec], env=env,
                     capture_output=True, text=True, timeout=3600, stdin=subprocess.DEVNULL)
    if r.returncode or not os.path.isfile(out):
        tail = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()[-1:] or ["no output"]
        raise JobFailed("the aligner failed on %s: %s" % (syncid.name(), tail[0]))
    result = {}
    with contextlib.suppress(ValueError, IndexError):
        result = json.loads((r.stdout or "").strip().splitlines()[-1])
    return {"result": result, "outputs": {"segments.json": out}}


def _need_doc(caps, args):
    return "xelatex" in (caps.get("compilers") or [])


def _here_doc(args):
    if _need_doc(capabilities(), args):
        return True, ""
    return False, ("this computer cannot build the PDF: it has no XeLaTeX, which makes a studio "
                   "document's PDF")


def _run_doc(rec, say):
    """A studio document's PDF, built here by the studio's own build_pdf
    (serve.py hands it in as DOC_BUILD) on this computer's copy of the
    document, held at the asker's version.  What the build writes into
    meta.json goes back through sync; the PDF and its .tex as output files,
    with the source they were built from recorded on the asker (lane J)."""
    u = syncunits.locate(rec["unit"])
    if u.kind != "doc":
        raise JobFailed("only a studio document is built to a PDF")
    if DOC_BUILD is None:
        raise JobFailed("%s cannot build a studio document's PDF" % syncid.name())
    say("building the PDF…")
    got = DOC_BUILD(u.where, rec["args"]) or {}
    if got.get("status") != "ok":
        raise JobFailed("the build failed on %s: %s" % (syncid.name(), got.get("error") or "no reason given"))
    import syncbuilds
    return {"result": {"build": got}, "outputs": syncbuilds.part_files(u, "pdf")}


def _draw_compilers(args):
    return {b.get("compiler") for b in args.get("blocks") or [] if isinstance(b, dict)}


def _need_draw(caps, args):
    return bool(_draw_compilers(args) & set(caps.get("compilers") or []))


TEX_NAMES = {"xelatex": "XeLaTeX", "lualatex": "LuaLaTeX", "pdflatex": "pdfLaTeX"}


def _here_draw(args):
    if _need_draw(capabilities(), args):
        return True, ""
    need = sorted(TEX_NAMES.get(c, c) for c in _draw_compilers(args) if c)
    return False, "this computer has no %s" % (" or ".join(need) or "LaTeX")


DRAWING_FILES = ("svg", "pdf", "json", "tex", "log")


def _run_draw(rec, say):
    """The LaTeX drawings of a document that no computer of the asker's has
    made: each block drawn here by lib/latexdraw.py as the page draws it,
    and sent back filed by its CONTENT KEY, the key the asker found missing.
    A block this computer resolves to another content (its theme is not the
    asker's) or cannot draw is said, and the others still go (lane J)."""
    import latexdraw
    blocks = [b for b in rec["args"].get("blocks") or [] if isinstance(b, dict)]
    outputs, drawn, failed = {}, {}, {}
    for i, b in enumerate(blocks, 1):
        ck = str(b.get("ck") or "")
        if not latexdraw.KEY_RE.match(ck):
            continue
        stopping.check()
        say("drawing %d of %d…" % (i, len(blocks)), progress=[i - 1, len(blocks)])
        tex, theme, inline = str(b.get("tex") or ""), b.get("theme") or None, bool(b.get("inline"))
        p = latexdraw.plan(tex, theme, inline=inline)
        if not p.get("ok") or p.get("elsewhere"):
            failed[ck] = p.get("said") or "this drawing cannot be made on %s" % syncid.name()
            continue
        if p.get("content") != ck:
            failed[ck] = ('the theme "%s" is not the same on %s' % (p["resolved"].get("name") or "", syncid.name()))
            continue
        r = latexdraw.draw(tex, theme, inline=inline)
        if not r.get("ok"):
            failed[ck] = r.get("said") or "this drawing could not be made"
            continue
        where = latexdraw.paths(r["key"])
        for name in DRAWING_FILES:
            f = where["meta" if name == "json" else name]
            if os.path.isfile(f):
                outputs["%s/%s" % (ck, name)] = f
        drawn[ck] = {"key": r["key"], "compiler": p["resolved"]["compiler"]}
    if not drawn:
        why = next(iter(failed.values()), "there was nothing to draw")
        raise JobFailed("no drawing could be made on %s: %s" % (syncid.name(), why))
    return {"result": {"drawn": drawn, "failed": failed}, "outputs": outputs}


def _apply_draw(rec, staged, result):
    """The drawings a partner made, written here as lane G writes the ones
    sync brings (syncbuilds.put_drawing): filed by their content key, so the
    page finds them although this computer cannot make them."""
    import syncbuilds
    for ck, d in ((result or {}).get("drawn") or {}).items():
        if not isinstance(d, dict):
            continue
        files = {n: staged[ck + "/" + n] for n in DRAWING_FILES if (ck + "/" + n) in staged}
        syncbuilds.put_drawing(ck, d.get("key"), d.get("compiler") or "", files)



# ------------------------------------------------------------------ a0.7.1 4B: the jobs a device sends
# A YouTube video's transcript RECORDED HERE (record-transcribe) and a transcript REVIEWED HERE before it goes
# back (`review` on it and on transcribe).  Both may wait on a person at this computer: the record's `waits`
# says so ("person"), its `stage` says what it waits for, and this computer's Activity lists it with its
# buttons (activity_entries).  docs/app-ui.md "The jobs a device sends (4B)".
REVIEW_POLL = 0.5
LOCAL_BASE = None       # this server's own address for its recorder page (serve.py sets it: http://127.0.0.1:<port>)


def _yt_id(url):
    import re
    m = re.search(r"(?:youtu\.be/|v=|/shorts/|/embed/|/live/)([A-Za-z0-9_-]{11})", url or "") \
        or re.match(r"^([A-Za-z0-9_-]{11})$", (url or "").strip())
    return m.group(1) if m else ""


def _need_record(caps, args):
    return _need_stt(caps, args)


def _here_record(args):
    if not _yt_id(args.get("url") or args.get("id") or ""):
        return False, "not a YouTube address"
    return _here_stt(args)


def _stage(rec, stage, words=None, progress=None, waits=None):
    with _LOCK:
        rec["stage"] = stage
        rec["waits"] = waits
        rec["progress"] = progress
        if words is not None:
            rec["say"] = str(words)[:300]
        rec["touched"] = time.time()


def _best_model(lang):
    """"<computer>'s own choice" (the device's More fold folded, decision 7): its best installed model that
    suits the language -- a model made for it first, then the standard ones in their order."""
    import speechmodels
    have = list(capabilities().get("whisper") or [])
    ok = [m for m in have if speechmodels.compatible(m, lang)] if lang else have
    own = [m for m in ok if m not in speechmodels.STANDARD_MODELS]
    std = [m for m in speechmodels.STANDARD_MODELS if m in ok]
    pick = (own + std + have)
    return pick[0] if pick else speechmodels.DEFAULT_MODEL


def _with_model(rec):
    """The record itself, its args given the model (in place: the runner's `stopped` reads this record)."""
    a = rec.setdefault("args", {})
    if not a.get("model"):
        a["model"] = _best_model(a.get("lang"))
    return rec


def _stopped(rec):
    return rec.get("state", "taken") != "taken"


# A LENT JOB WHOSE WORK IS A TASK (a count, a glossing: lib/tasks.py): the task's record names the job (`lent`), on the
# disk from its start.  The job's thread only follows it, a look a second; the cancel tells the task itself, before it
# is answered, so a kill in between leaves nothing to go on with -- and so does one that arrives after a restart, which
# forgot the job (_doc) and went on with its task.
def _lent(rec):
    return {"lent": rec["id"]} if rec.get("id") else {}


def _end_lent(jid):
    """The task this job began is told to stop; never one it only joined, or that somebody here asked for since."""
    if not jid:
        return
    import tasks
    for t in tasks.live():
        if t.get("lent") != jid:
            continue
        if t.get("kind") == "glosscount":
            import glosscount
            if not glosscount.wanted(t["id"]):
                tasks.cancel(t["id"])
        else:
            tasks.stop(t["id"])                 # what is glossed is kept


def _own_tasks(jid):
    """The tasks that carry this job's name, running, ended, or on the disk alone."""
    import tasks
    return tasks.find(lent=jid) if jid else []


def _taken_up(rec):
    """A JOB OFFERED AGAIN GOES ON WITH ITS OWN TASK: this computer was restarted and went on with it, or was silent
    and the job was given back.  -> the task's id, running (one told to stop has ended first, and goes on from what it
    kept) or ended with what it made; None where the job has none, and its runner starts it."""
    import tasks
    own = _own_tasks(rec.get("id"))
    if not own:
        return None
    for th in threading.enumerate():            # the thread that followed it before the job was given back stops it
        while th.name == "job-%s" % rec["id"] and th is not threading.current_thread() and th.is_alive() \
                and not _stopped(rec):
            th.join(0.2)
    tid = max(own, key=lambda t: t.get("at_again") or t.get("at") or 0)["id"]
    while not _stopped(rec):
        t = tasks.get(tid) or {}
        if not t.get("asked"):                  # nobody's stop is still being heard
            if t.get("state") == "stopped" and t.get("offer") != "confirm":
                tasks.again(tid)
            break
        time.sleep(0.2)
    return tid


def _record_here(rec, say):
    """The sound of the job's YouTube video, recorded on this computer -> the
    path of the whole recording (16 kHz mono 16-bit): by itself where a
    Chromium is found, else (or handed over) by a person's "Record it now"."""
    import jobsrecord
    jid, name = rec["id"], syncid.name()
    hand = ""
    auto = bool(capabilities().get("recorder")) and not rec.get("hand")
    if auto and LOCAL_BASE:
        _stage(rec, "recording", "recording by itself", waits=None)
        url = "%s/__jobs/record/%s?auto=1" % (LOCAL_BASE, jid)
        ok, hand = jobsrecord.headless(jid, url, lambda: ("cancelled" if _stopped(rec)
                                                          else "stopped" if rec.get("hand") else ""))
        if ok:
            return jobsrecord.pcm_path(jid)
        if _stopped(rec):
            raise JobFailed("taken back by %s" % (rec.get("asked_by_name") or "the asker"))
    elif auto:
        hand = "this computer's address is not known to its recorder"
    with _LOCK:
        rec["tried_auto"] = bool(auto)
        rec["hand_why"] = hand
    _stage(rec, "person", "waiting for somebody at %s to record it" % name, waits="person")
    while True:
        if _stopped(rec):
            raise JobFailed("taken back by %s" % (rec.get("asked_by_name") or "the asker"))
        if rec.get("declined"):
            raise JobFailed("Nobody at %s recorded it" % name)
        if jobsrecord.whole(jid):
            return jobsrecord.pcm_path(jid)
        st = jobsrecord.state(jid)
        if st and not st.get("ended") and st.get("have"):
            _stage(rec, "recording", "recorded by a person here", progress=[st.get("at") or 0, st.get("of")],
                   waits=None)
        elif st and st.get("ended"):
            _stage(rec, "person", "the recording stopped (%s): waiting for somebody at %s to record it again"
                   % (st.get("reason") or "?", name), waits="person")
            jobsrecord.forget(jid)
        time.sleep(REVIEW_POLL)


def _run_record(rec, say):
    import json as _json
    import sttjobs
    import jobsrecord
    a = dict(rec.get("args") or {})
    vid = _yt_id(a.get("url") or a.get("id") or "")
    pcm = _record_here(rec, say)
    st = jobsrecord.state(rec["id"]) or {}
    a.update(source={"kind": "youtube", "id": vid}, duration=st.get("of") or a.get("duration"))
    with contextlib.suppress(ValueError):
        marks = _json.loads(jobsrecord.marks_json(rec["id"]))
        if marks:
            a["marks"] = marks
    sub = _with_model(dict(rec, args=a))
    out = os.path.join(_files_dir(rec["id"]), "out")
    os.makedirs(out, exist_ok=True)
    _stage(rec, "transcribing", "transcribing", waits=None)
    got = sttjobs.run_lent(sub, {"audio.pcm": pcm}, out, _say_into(rec, "transcribing"), lambda: _stopped(rec))
    jobsrecord.forget(rec["id"])
    return _reviewed(rec, got)


def _say_into(rec, stage):
    def say(words, **kw):
        _stage(rec, kw.get("stage") or stage, words, progress=kw.get("progress"), waits=kw.get("waits"))
    return say


def _run_stt_reviewed(rec, say):
    _stage(rec, "transcribing", "transcribing", waits=None)
    got = _run_stt(_with_model(rec), _say_into(rec, "transcribing"))
    return _reviewed(rec, got)


def _reviewed(rec, got):
    """`review` asked: the finished transcript waits here for a person to
    review it (this computer's Activity: "a transcript from <device> to
    review"); the job's result is the REVIEWED text, sent once they say they
    are done.  Not asked: Whisper's, as it is."""
    if not (rec.get("args") or {}).get("review"):
        return got
    import sttjobs
    path = (got.get("outputs") or {}).get(sttjobs.LENT_FILE)
    if not path:
        return got
    with _LOCK:
        rec["review_file"] = path
        rec["review_at"] = time.time()
    _stage(rec, "review", "waiting for the review on %s" % syncid.name(), waits="person")
    while not rec.get("reviewed_text"):
        if _stopped(rec):
            raise JobFailed("taken back by %s" % (rec.get("asked_by_name") or "the asker"))
        time.sleep(REVIEW_POLL)
    with open(path, encoding="utf-8") as fh:
        record = json.load(fh)
    job = record.get("job") or {}
    if job.get("text") != rec["reviewed_text"]:
        job["text"] = rec["reviewed_text"]
        record["reviewed"] = True
        # a0.7.1 fix B: THE WORD TIMES GO THROUGH THE REVIEW where the words did not change (the add page's review
        # keeps them as it edits, rec["reviewed_timings"]; else Whisper's own, matched to the reviewed text)
        kept = _times_through(rec.pop("reviewed_timings", None) or record.get("timings"), rec["reviewed_text"],
                              (rec.get("args") or {}).get("lang") or job.get("lang") or "")
        if kept is not None:
            record["timings"] = kept
            record["timings_kept"] = True
    record["job"] = job
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(record, fh, ensure_ascii=False)
    res = dict(got.get("result") or {}, reviewed=True)
    return {"result": res, "outputs": got.get("outputs")}


def _times_through(doc, text, lang):
    """Word times made for one text, carried to the reviewed one (youtube/lib/wordtimes.py, as every edit of a
    transcript carries them): the words that did not change keep their times, new words get honest guesses.
    None when there is nothing to carry."""
    if not isinstance(doc, dict):
        return None
    try:
        import wordtimes
        import ytpages
        if doc.get("panel_sha256") != wordtimes.panel_hash(text):
            doc = wordtimes.sync(doc, ytpages.parse_transcript_text(text, lang), lang)
            doc["panel_sha256"] = wordtimes.panel_hash(text)
        return doc
    except Exception:                                   # noqa: BLE001 -- never the transcript
        return None


def review_text(jid):
    """A transcript waiting here for its review -> {"id", "text", "lang", "device", "title", "url"} or None."""
    with _LOCK:
        rec = _doc()["doing"].get(jid)
        if rec is None or rec.get("stage") != "review" or not rec.get("review_file"):
            return None
        path = rec["review_file"]
        out = {"id": jid, "lang": (rec.get("args") or {}).get("lang") or "", "title": rec.get("title") or "",
               "device": rec.get("asked_by_name") or rec.get("asked_by"),
               "url": (rec.get("args") or {}).get("url") or "",
               "film": ((rec.get("args") or {}).get("film_name") or "")}
    with open(path, encoding="utf-8") as fh:
        out["text"] = (json.load(fh).get("job") or {}).get("text") or ""
    return out


def review_done(jid, text, timings=None):
    """"Done: send it to <device>": the reviewed text ends the job (with the word times the review kept, if any)."""
    if not isinstance(text, str) or not text.strip():
        return {"ok": False, "error": "The transcript is empty."}
    with _LOCK:
        rec = _doc()["doing"].get(jid)
        if rec is None or rec.get("stage") != "review":
            return {"ok": False, "error": "This transcript is not waiting for a review here."}
        if isinstance(timings, dict):
            rec["reviewed_timings"] = timings
        rec["reviewed_text"] = text
    return {"ok": True}


def hand_to_person(jid):
    """"Stop" on an automatic recording: the job then waits for "Record it now"."""
    with _LOCK:
        rec = _doc()["doing"].get(jid)
        if rec is None or rec.get("kind") != "record-transcribe" or rec["state"] != "taken":
            return {"ok": False, "error": "no such recording here"}
        rec["hand"] = True
    return {"ok": True}


def decline(jid):
    """"Not this one": nobody here will record it; the job fails for the device, in those words."""
    with _LOCK:
        rec = _doc()["doing"].get(jid)
        if rec is None or rec["state"] != "taken":
            return {"ok": False, "error": "no such job here"}
        rec["declined"] = True
    return {"ok": True}


def doing(jid):
    with _LOCK:
        rec = _doc()["doing"].get(jid)
        return dict(rec) if rec else None


# what a finished job announces on the device (the app posts it; docs/app-ui.md "The end")
NEWS_TITLE = {"record-transcribe": "Transcript ready", "transcribe": "Transcript ready",
              "book-build": "PDF ready", "doc-build": "PDF ready", "latex-draw": "Drawings ready"}
# a review's two jobs end in their own words
NEWS_REVIEW = {"prepare": ("The review is ready", "the folder is prepared on %s for your AI assistant"),
               "take": ("Review taken in", "the corrected glosses came from %s")}
NEWS_KIND = {"record-transcribe": "Transcript", "transcribe": "Transcript", "book-build": "PDF",
             "doc-build": "PDF", "latex-draw": "Drawings", "narration-align": "Alignment"}


def _news_of(rec):
    meta = rec.get("meta") or {}
    who = rec.get("taken_by_name") or "the computer"
    thing = meta.get("thing") or rec.get("title") or ""
    link = meta.get("link") or "/m/settings/jobs/"
    if rec["state"] == "done":
        title = NEWS_TITLE.get(rec["kind"], "Job done")
        made = "drawn" if rec["kind"] == "latex-draw" else "made"
        text = "%s — %s on %s%s." % (thing, made, who, " (reviewed there)"
                                     if (rec.get("args") or {}).get("review") else "")
        if rec["kind"] == "review":
            title, end = NEWS_REVIEW[(rec.get("args") or {}).get("do") or "prepare"]
            text = "%s — %s." % (thing, end % who)
        if rec["kind"] in ("record-transcribe", "transcribe"):
            text += " Tap to go on adding the video."
        elif rec["kind"] == "book-build":
            text += " Tap to open the book."
    else:
        title = "%s not made" % NEWS_KIND.get(rec["kind"], "Job")
        text = "%s — %s: %s. Tap to choose another way." % (thing, who, (rec.get("reason") or "it failed")
                                                             .rstrip("."))
    return {"id": rec["id"], "title": title, "text": text, "link": link, "state": rec["state"],
            "kind": rec["kind"]}


def news():
    """The jobs asked here that ended (done or failed) and were not announced
    yet -> [{"id", "title", "text", "link"}] (GET /__jobs/news)."""
    with _LOCK:
        return [_news_of(r) for r in sorted(_doc()["asked"].values(), key=lambda r: r.get("at") or 0)
                if r["state"] in ("done", "failed") and r.get("news") and not r.get("seen") and r["kind"] not in QUICK]


def news_seen(ids):
    with _LOCK:
        n = 0
        for jid in ids or []:
            rec = _doc()["asked"].get(jid)
            if rec is not None and not rec.get("seen"):
                rec["seen"] = time.time()
                n += 1
        if n:
            _save()
    return {"ok": True, "seen": n}


def remove(jid):
    """"Remove from the list": an ended job asked here, gone from Settings → Jobs."""
    with _LOCK:
        rec = _doc()["asked"].get(jid)
        if rec is None or rec["state"] in OPEN:
            return {"ok": False, "error": "only an ended job can be removed"}
        if rec.get("drops"):
            rec["hidden"] = True
        else:
            _doc()["asked"].pop(jid)
        _save()
    return {"ok": True}


# ------------------------------------------------------------------ a sentence read by this computer's translator (a0.8.3)
def _server_translators(a, b):
    """The translators of a -> b installed here that run ON THIS COMPUTER (lib/translators.py `runs: "server"`), in
    the order they are asked: the one chosen for the direction on Settings -> Reading help first.  A translator that
    runs in a page (in WebAssembly) cannot serve a job: no page is open on the computer that takes it."""
    import translators
    return [p for p in translators.installed_for(a, b) if p.PROVIDER.get("runs", "page") == "server"]


def _translate_dirs():
    """["<a>-<b>"]: every direction a translator that runs on this computer has installed (capabilities' "translate")."""
    out = set()
    with contextlib.suppress(Exception):
        import translators
        for p in translators.providers():
            if p.PROVIDER.get("runs", "page") != "server":
                continue
            for d in translators._safe(p.installed, default=[]) or []:
                a, b = d[0], d[1]
                if translators._safe(p.can, a, b) and translators._safe(p.available, a, b):
                    out.add("%s-%s" % (a, b))
    return sorted(out)


def _translate_args(args):
    # WHERE A PAIR CAN BE TRANSLATED is asked before there is a sentence (lib/jobplace.py; the Dictionary's "Translations
    # run on"): a text that is not said is none yet, not a wrong one
    a, b, text = args.get("from"), args.get("to"), args.get("text", "")
    if not (isinstance(a, str) and isinstance(b, str) and isinstance(text, str)) or not a or not b or a == b:
        return None
    return a, b, text


def _lang_name(code):
    with contextlib.suppress(Exception):
        import languages
        return languages.get_or_default(code).name
    return code


def _need_translate(caps, args):
    got = _translate_args(args)
    return bool(got) and "%s-%s" % got[:2] in (caps.get("translate") or [])


def _here_translate(args):
    got = _translate_args(args)
    if not got:
        return False, "not a sentence to translate"
    a, b, text = got
    if len(text) > TRANSLATE_MAX:
        return False, "the text is longer than one sentence"
    if not _server_translators(a, b):
        return False, "%s has no translator for %s into %s" % (syncid.name(), _lang_name(a), _lang_name(b))
    return True, ""


def _run_translate(rec, say):
    """One sentence, read by the translator in use here for its direction (Settings -> Reading help), the next one
    where it fails, as the page's seam does (lib/mt.js) -> {"text", "by": that translator's credit and its own caution
    sentence}.  Nothing of it is kept here: the record goes when the asker drops it."""
    import translators
    a, b, text = _translate_args(rec.get("args") or {}) or (None, None, "")
    if not text.strip():                       # the question where a pair can be translated has none; a job has
        raise JobFailed("no sentence to translate was sent")
    ps = _server_translators(a, b) if a else []
    if not ps:
        raise JobFailed("%s has no translator for %s into %s any more" % (syncid.name(), _lang_name(a), _lang_name(b)))
    say("translating…")
    why = memory = ""
    for p in ps:
        pid = p.PROVIDER["id"]
        try:
            out = translators.translate(pid, a, b, [text])
        except Exception as e:                        # noqa: BLE001 -- the next one makes it, as in the page
            translators.fault(pid, a, b, e)
            why = str(e)
            # A TRANSLATOR THAT REFUSED FOR MEMORY (a0.8.4) is said as it is, naming the computer it ran on: the
            # asker reads it on another device, where "this computer" would be the wrong one
            facts = getattr(e, "facts", None) or {}
            if not memory and facts.get("kind") == "memory":
                import ct2translate
                memory = ct2translate.memory_sentence(p.PROVIDER.get("name") or pid, facts.get("need") or 0,
                                                      facts.get("free") or 0, where=syncid.name())
            continue
        by = translators.credit(p)
        by["runs"] = "server"
        return {"result": {"text": (out or [""])[0], "by": by, "from": a, "to": b}}
    if memory:
        raise JobFailed(memory)
    raise JobFailed("the translator failed on %s: %s" % (syncid.name(), why or "no answer"))


# ------------------------------------------------------------------ what Parseh chose here (a0.8.7, 27 December)
def _need_choose(caps, args):
    return bool(caps.get("choose")) and _gloss_pair(args) in (caps.get("gloss") or {})


def _run_choose(rec, say):
    """What Parseh itself chooses for a chunk's words, or for one word of a Words sentence, read here for a device that
    has no analyzer and no models (lib/glosspage.py).  Nothing of it is kept."""
    import glosspage
    return {"result": glosspage.here(rec.get("args") or {})}


CHOOSE_MAX = 4000        # code points of a question's sentence and of its text taken together


def op_choose(partner, payload, body):
    """What Parseh chooses here, answered in the call (a0.8.11): no job, and neither side writes the sentence down."""
    if not switches()["accept"]:
        return {"ok": False, "error": "%s does not accept jobs" % syncid.name()}, None
    q = payload.get("q")
    if not isinstance(q, dict) or len(str(q.get("sentence") or "")) + len(str(q.get("text") or "")) > CHOOSE_MAX:
        return {"ok": False, "error": "not a chunk in its sentence"}, None
    ok, why = can_here("choose", q)
    if not ok:
        return {"ok": False, "error": why}, None
    try:
        import glosspage
        return {"ok": True, "result": glosspage.here(q)}, None
    except Exception as e:                            # noqa: BLE001 -- said, never a traceback to the other side
        traceback.print_exc()
        return {"ok": False, "error": "%s could not do it: %s" % (syncid.name(), e)}, None


def choose_now(q, lacks, deadline=30.0):
    """What a paired computer chooses for `q` (glosspage.here's question), asked inside the page's own request -> (its
    answer, None), or (None, why in words): the first that can, those that answer before those that do not; one that is
    silent or refuses leaves the question to the next, all within `deadline` seconds.  ONE CALL AND ITS ANSWER: no job
    is made of it, so the sentence is never in jobs.json (read_word's way).  A computer whose Parseh is older than
    a0.8.11 knows only the quick job (ask_now).  `lacks`: why_nobody's sentence."""
    if not switches()["send"]:
        return None, SEND_OFF
    who = who_can("choose", q)
    can = asked_first([w for w in who if w["can"]])
    if not can:
        return None, why_nobody(lacks, who)["say"]
    end, said = time.monotonic() + deadline, []
    for w in can:
        left = end - time.monotonic()
        if left <= 0:
            break
        if not (heard_caps(w["id"]) or {}).get("choose_now"):
            got, why = ask_now("choose", q, w, left)
            if why is None:
                return got, None
            said.append(why)
            continue
        try:
            ans, _ = _call(w["id"], "jobs.choose", {"q": q}, timeout=left)
        except _transport_errors() as e:
            said.append(no_answer(e, w["name"]))
            continue
        if ans.get("ok") and isinstance(ans.get("result"), dict):
            return dict(ans["result"], on=w["name"]), None       # and which computer answered, which the page says
        said.append(str(ans.get("error") or "%s could not do it." % w["name"]))
    return None, " ".join(x if x.endswith(".") else x + "." for x in dict.fromkeys(said)) or \
        "%s did not answer in %d seconds." % (can[0]["name"], deadline)


def no_answer(e, name):
    """What a call to the computer `name` that gave none of what was asked ended with, in words: its silence, or the "no" it
    said (an op's {"ok": False, "error"} comes as syncpeer.Refused, the error its reason)."""
    return str(getattr(e, "reason", "") or "") if isinstance(e, _transport_errors()[1]) else "%s did not answer" % name


SEND_OFF = "Sending jobs to paired computers is off here: Settings \u2192 Devices turns it on, under Jobs."


def ask_now(kind, args, to, deadline=30.0):
    """A QUICK job asked of the computer `to` (who_can's row) and waited for inside the page's own request -> (its result,
    None), or (None, why in words); silence is given up at `deadline` seconds.  The sentence and the answer leave the
    record at once (forget_result), and were never in its file (_written)."""
    jid = ask(kind, args, KINDS[kind]["title"], first=to["id"])["id"]
    end = time.time() + deadline
    try:
        while time.time() < end:
            v = view(jid)
            if v is None or v["state"] == "cancelled":
                break
            if v["state"] == "done":
                got = v.get("result")        # and which computer answered, which the page says
                return (dict(got, on=v.get("taken_by_name") or "") if isinstance(got, dict) else got), None
            if v["state"] == "failed":
                return None, v.get("reason") or "%s could not do it." % to["name"]
            time.sleep(0.05)
        return None, "%s did not answer in %d seconds." % (to["name"], deadline)
    finally:
        cancel(jid)                    # still open: taken back first (an ended one is left as it is)
        forget_result(jid)


def asked_first(rows):
    """Who is asked a one-word question, for which the page offers no choice (a0.8.8): the computer last chosen for
    glossing where it is one of them, then the others as ever, those that answer first."""
    last = None
    with contextlib.suppress(Exception):
        import jobplace
        last = (jobplace.kept("gloss") or {}).get("place")
    return sorted(rows, key=lambda w: (w.get("reachable") is False, w["id"] != last))


APPLY = {"latex-draw": _apply_draw}   # kind -> fn(rec, staged files, result): outputs that are not a unit's


# kind -> words, what a computer needs (from its capabilities), whether this one can, the runner
# ------------------------------------------------------------------ Parseh glosses a stretch (a0.8.7, part A)
def _gloss_pairs():
    """{"fa-en": [the levels installed, glossjob's names], ...}: every pair this computer can gloss (a dictionary at
    the least), worked out from what Settings has installed.  A device in the app mode glosses nothing: {}."""
    with contextlib.suppress(Exception):
        import appmode
        if appmode.on():
            return {}
    out = {}
    with contextlib.suppress(Exception):
        import glossjob
        import languages
        for L in languages.LANGS.values():
            for g in languages.GLOSS_CODES:
                if g == L.code:
                    continue
                with contextlib.suppress(Exception):
                    got = glossjob.installed(L.code, g)
                    if got.get("can"):
                        out["%s-%s" % (L.code, g)] = list(got.get("levels") or [])
    return out


def _own_missing():
    """[code, ...]: the languages whose own dictionary this computer could have and has not (glossquality.own_missing):
    with the pairs it glosses, so that another device can say what a gloss made here would go without (a0.8.11)."""
    with contextlib.suppress(Exception):
        import appmode
        if not appmode.on():
            import glossquality
            import languages
            return [c for c in dict.fromkeys([*languages.LANGS, *languages.GLOSS_CODES]) if glossquality.own_missing(c, c)]
    return []


GLOSS_SURFACES = ("book", "video", "text", "sentences")      # a0.8.7 part B: a text, and sentences with a source


def _gloss_pair(args):
    return "%s-%s" % (args.get("code") or "", args.get("gloss") or "en")


def _need_gloss(caps, args):
    return args.get("surface") in GLOSS_SURFACES and _gloss_pair(args) in (caps.get("gloss") or {})


def _here_gloss(args):
    with contextlib.suppress(Exception):
        import appmode
        if appmode.on():
            return False, "this device glosses nothing itself: a computer does"
    import glossjob
    try:
        got = glossjob.installed(args.get("code") or "", args.get("gloss") or "en", args.get("variety") or None)
    except (KeyError, ValueError) as e:
        return False, str(e)
    return bool(got.get("can")), "" if got.get("can") else got.get("say") or "Parseh cannot gloss this here"


def gloss_levels(caps, args):
    """The levels a computer said it has for the job's pair ([] where it has none): the send sheet names them."""
    return list((caps.get("gloss") or {}).get(_gloss_pair(args)) or [])


def _run_gloss(rec, say):
    """glossjob.start on this computer's own copy of the book or the video (held at the asker's version), followed
    until it ends, saying how far it is.  A re-gloss was asked knowingly on the asking device, so the confirmation
    the job waits for is given here.  The glosses go back by ordinary sync (the .tex or the captions, and
    glossing.json); a book's reader, which sync never carries, comes back as the job's files."""
    import glossjob
    import tasks
    a = rec["args"]
    surface = a.get("surface")
    if surface not in GLOSS_SURFACES:
        raise JobFailed("not a book, a video, a text or sentences")
    if surface in ("text", "sentences"):
        return _run_gloss_sentences(rec, say)
    where = syncunits.locate(rec["unit"]).where
    try:
        tid = _taken_up(rec) or glossjob.start(surface, where, a.get("first"), a.get("last"), a.get("mode") or "fill",
                                               **_lent(rec))
    except Exception as e:                          # noqa: BLE001 -- glossjob.Refused, glossregion's: said
        raise JobFailed(str(e))
    unit = "captions" if surface == "video" else "sentences"
    confirmed = False
    t0 = time.time()
    while True:
        if _stopped(rec):               # its asker cancelled it, or took it back: what is glossed is kept
            _end_lent(rec.get("id"))    # (told already by the cancel, unless the task began after it)
            raise JobFailed("cancelled")
        t = tasks.get(tid)
        st = glossjob.view(t) if t else {}
        state = st.get("state")
        if st.get("total"):
            say("Glossing — %d of %d %s" % (st.get("done") or 0, st["total"], unit))
        else:
            say("Starting…")
        if state == "stopped" and st.get("offer") == "confirm":
            if not confirmed:
                confirmed = True
                glossjob.act(tid, "confirm")
        elif state in ("done", "failed", "stopped") or (not st and time.time() - t0 > 10):
            break
        time.sleep(1.0)
    if state != "done":
        raise JobFailed("Parseh could not gloss it on %s: %s" % (syncid.name(), st.get("error") or st.get("line")
                                                                  or state or "the job is gone"))
    glossjob.act(tid, "close")
    out = {"result": {"landed": st.get("landed") or {}, "done": st.get("done"), "total": st.get("total"),
                      "took": round(time.time() - t0, 1)}}
    if surface == "book":
        out["outputs"] = _built_files(where, "html")
    return out


def _run_gloss_sentences(rec, say):
    """A text of the Texts shelf (its unit, held at the asker's version) or a list of sentences with a source (a
    dictionary entry's: docs/texts.md), glossed into THIS computer's sentence store by texts.gloss_sentences and
    followed until it ends.  The records go back by ordinary sync (textsent units); nothing else comes back."""
    import tasks
    import texts
    a = rec["args"]
    code, gloss, variety = a.get("code") or "", a.get("gloss") or "en", a.get("variety") or None
    if a.get("surface") == "text":
        u = syncunits.locate(rec["unit"])
        folder, tid_ = rec["unit"].split(":", 1)[1].split("/", 1)
        t = texts.read_text(folder, tid_)
        if t is None:
            raise JobFailed("the text is not on %s" % syncid.name())
        code, gloss, variety = t["code"], t["gloss"], t.get("variety")
        sentences = [x for _h, x in texts.text_sentences(t, bool(a.get("again")))]
        source = "text:%s/%s" % (folder, tid_)
        del u
    else:
        sentences = [x for x in (a.get("sentences") or []) if isinstance(x, str)]
        source = a.get("source") or ""
        if not sentences:
            raise JobFailed("no sentences to gloss")
    t0 = time.time()
    try:
        tid = _taken_up(rec) or texts.gloss_sentences(code, gloss, sentences, source, variety,
                                                      again=bool(a.get("again")), **_lent(rec))
    except ValueError as e:
        raise JobFailed(str(e))
    if tid is None:
        return {"result": {"glossed": 0, "total": len(sentences), "took": 0.0}}
    while True:
        if _stopped(rec):
            _end_lent(rec.get("id"))
            raise JobFailed("cancelled")
        st = tasks.get(tid) or {}
        if st.get("total"):
            say("Glossing — %d of %d sentences" % (st.get("done") or 0, st["total"]))
        else:
            say("Starting…")
        if st.get("state") in ("done", "failed", "stopped", "cancelled") or not st:
            break
        time.sleep(1.0)
    if st.get("state") != "done":
        raise JobFailed("Parseh could not gloss them on %s: %s" % (syncid.name(), st.get("error") or st.get("line")
                                                                   or st.get("state") or "the job is gone"))
    return {"result": {"glossed": st.get("total") or 0, "total": len(sentences), "took": round(time.time() - t0, 1)},
            "sentences": _sentence_units(texts.code_of(code, variety), gloss, sentences)}


# HOW COMMON EACH MEANING IS, COUNTED ON A COMPUTER (a0.8.7, part A; lib/glosscount.py): the Reading help's row on a
# device sends the count to a paired computer that has the pair's sentences.  The counts stay over there: they are
# the computer's, read when it glosses -- which, from a device, is the computer's work too.  Nothing comes back but
# the count's own line (how many words), and the row on the device draws it from the job.
def _count_pairs():
    """["fa-en", ...]: every pair whose meanings this computer can count (lib/glosscount.possible); none in the app."""
    with contextlib.suppress(Exception):
        import appmode
        if appmode.on():
            return []
    # glosscount.possible's own test, by the files alone: it also counts each collection's rows, which on a
    # computer with the Words door's collections takes most of a minute -- too slow for every capabilities answer
    # (the job's run asks possible itself, and refuses in its words)
    out = []
    with contextlib.suppress(Exception):
        import glosscorpus
        import languages
        has = lambda a, b: os.path.isfile(glosscorpus.corpus_path(a, b))          # noqa: E731
        made = lambda a, b: os.path.isfile(glosscorpus.path_for(a, b))           # noqa: E731
        for L in languages.LANGS.values():
            for g in languages.GLOSS_CODES:
                if g == L.code:
                    continue
                with contextlib.suppress(Exception):
                    if has(L.code, g) or (L.code != "en" and g != "en" and made(L.code, "en") and made("en", g)):
                        out.append("%s-%s" % (L.code, g))
    return out


def _need_count(caps, args):
    return _gloss_pair(args) in (caps.get("gloss_count") or [])


def _here_count(args):
    import appmode
    if appmode.on():
        return False, "this device counts nothing itself: a computer does"
    import glosscount
    can, why = glosscount.possible(args.get("code") or "", args.get("gloss") or "en")
    # said on the device that sent it: "this computer" is this one, named
    return can, why.replace("on this computer", "on %s" % syncid.name())


def _run_count(rec, say):
    import glosscount
    import tasks
    a = rec["args"]
    code, gloss = a.get("code") or "", a.get("gloss") or "en"
    try:
        tid = _taken_up(rec) or glosscount.start(code, gloss, **_lent(rec))
    except ValueError as e:
        raise JobFailed(str(e))
    last = None
    while True:
        if _stopped(rec):
            _end_lent(rec.get("id"))
        stopping.check()
        t = tasks.get(tid) or {}
        st = t.get("state")
        if st in ("done", "failed", "stopped", "paused", "cancelled") or not t:
            break
        line = t.get("line") or "Starting"
        if t.get("total"):
            line = "%s — %s of %s" % (line, format(int(t.get("done") or 0), ","), format(int(t["total"]), ","))
        if line != last:
            say(line)
            last = line
        time.sleep(1.0)
    if st != "done":
        raise JobFailed("The meanings could not be counted on %s: %s" % (syncid.name(), t.get("error")
                                                                          or t.get("line") or st or "the task is gone"))
    res = t.get("result") or {}
    return {"result": {"words": res.get("words"), "pairs": res.get("pairs"), "line": res.get("line") or "Counted"}}


# THE REVIEW BY AN AI ASSISTANT, ASKED FROM A DEVICE (the owner, 2026-12-27; lib/glossreview.py).  The assistant works in
# a folder, so the folder is made on a computer: "prepare" makes it there and answers where it is and the request to
# send; "take" reads its answers in, as the computer's own page does.  One kind for a book, a video, a text and an
# entry.  The corrected glosses come back as a glossing's do: by the exchange, a book's reader as the job's files.
REVIEW_V = 3            # what a computer says it can prepare: true, the doubtful passages alone (a0.8.7); 2, every level;
                        # 3, a practice deck's meanings too (a0.8.11)


def _need_review(caps, args):
    """A level above the first is never sent to a computer that would prepare the doubtful passages in its place; nor an
    entry to one that would take the row of that number in its own dictionary for it (a0.8.7: glossreview.sent_entry)."""
    n = caps.get("reviews")
    if args.get("surface") == "deck":           # an older Parseh knows no deck's review
        return bool(n) and n is not True and n >= 3
    return bool(n) and ((args.get("level") in (None, "", "doubted") and args.get("surface") != "entry")
                        or (n is not True and n >= 2))


def _here_review(args):
    with contextlib.suppress(Exception):
        import appmode
        if appmode.on():
            return False, "an AI assistant works in a folder on a computer: this device has none"
    return True, ""


def _run_review(rec, say):
    import glossreview
    a = rec["args"]
    surface, do, part = a.get("surface"), a.get("do"), a.get("part")
    if surface not in ("book", "video", "text", "entry", "deck") or do not in ("prepare", "take"):
        raise JobFailed("not a review")
    try:
        if surface == "entry":
            where = str(a.get("where") or "")
            if isinstance(a.get("sentences"), list) and a["sentences"]:        # the sender's entry, never this row here
                where = glossreview.sent_entry(where, a.get("headword"), a["sentences"])
        elif surface == "text":
            where = rec["unit"].split(":", 1)[1]
        elif surface == "deck":                 # the pair: the meanings are this computer's pack's, the corrections sync
            where = str(a.get("where") or "")
        else:
            where = syncunits.locate(rec["unit"]).where
        if surface in glossreview.STORED:
            glossreview.keep_records(surface, where, a.get("records"))      # its glosses, where sync has not brought them
        if do == "take":
            say("Taking the answers in…")
            got = glossreview.take(surface, where)
            out = {"result": {k: got[k] for k in ("changed", "kept", "dropped", "line")}}
            if surface == "book" and got["changed"]:
                out["outputs"] = _built_files(where, "html")
            if surface in glossreview.STORED:
                out["sentences"] = _sentence_units(*glossreview._store_of(surface, where),
                                                   [u["s"] for u in glossreview.units(surface, where)[0]])
            if surface == "deck":
                import wordreview
                out["sentences"] = wordreview.sync_units(where)
            return out
        say("Preparing the folder…")
        if not glossreview.select(surface, where, a.get("share"), a.get("count"), part, a.get("level"),
                                  a.get("older") is True)["glossed"]:
            raise JobFailed("the glosses of this %s have not reached %s yet: sync the two, then ask again"
                            % (glossreview.NOUN[surface], syncid.name()))
        got = glossreview.prepare(surface, where, a.get("share"), a.get("count"), False, part, a.get("level"),
                                  a.get("older") is True)
        got["request"] = glossreview.state(surface, where)["request"]
        return {"result": {k: got.get(k) for k in ("folder", "request", "chunks", "tokens", "part", "level", "level_name")}}
    except JobFailed:
        raise
    except Exception as e:                          # noqa: BLE001 -- glossreview.Refused, a book gone: said
        raise JobFailed(str(e))


KINDS = {
    "book-build": {"title": "Build a book", "need": _need_book, "here": _here_book, "run": _run_book},
    "estimate": {"title": "Estimate by the sound", "need": _need_estimate, "here": _here_estimate,
                 "run": _run_estimate},
    "narration-align": {"title": "Align a narration", "need": lambda caps, a: bool(caps.get("narration")),
                        "here": lambda a: (True, ""), "run": _run_align},
    "transcribe": {"title": "Transcribe a video", "need": _need_stt, "here": _here_stt, "run": _run_stt_reviewed},
    "record-transcribe": {"title": "Record and transcribe a YouTube video", "need": _need_record,
                          "here": _here_record, "run": _run_record},
    "word-align": {"title": "Exact word times", "need": _need_words, "here": _here_words, "run": _run_words},
    "doc-build": {"title": "Build a document's PDF", "need": _need_doc, "here": _here_doc, "run": _run_doc},
    "latex-draw": {"title": "Make LaTeX drawings", "need": _need_draw, "here": _here_draw, "run": _run_draw},
    "gloss": {"title": "Gloss a stretch", "need": _need_gloss, "here": _here_gloss, "run": _run_gloss},
    "gloss-count": {"title": "Count how common each meaning is", "need": _need_count, "here": _here_count,
                    "run": _run_count},
    "review": {"title": "Prepare a review", "need": _need_review, "here": _here_review, "run": _run_review},
    "translate": {"title": "Translate a sentence", "need": _need_translate, "here": _here_translate,
                  "run": _run_translate},
    "choose": {"title": "What Parseh chose for a word", "need": _need_choose, "here": _here_gloss, "run": _run_choose},
}
# asked and answered in one call, never a job on the list: who_can reads these too
ASKS = {"read-word": {"need": lambda caps, a: a.get("code") in (caps.get("reads") or [])}}
RUNNERS = {k: v["run"] for k, v in KINDS.items()}      # a test may put a fake runner here


def can_here(kind, args):
    k = KINDS.get(kind)
    if k is None:
        return False, "no such job: %s" % kind
    return k["here"](args or {})


def _told_apart(partners):
    """The paired computers, each under a name of its own (a0.8.8): a computer may be renamed to what another is called,
    and "Desk" twice in a choice, or "waiting for Desk", would not say which.  Two of one name carry the start of their
    ids, "Desk (3f2a)"; so does one named as this computer is."""
    names = [p.get("name") for p in partners]
    with contextlib.suppress(Exception):
        import syncid
        names.append((syncid.identity(make=False) or {}).get("name"))
    return [dict(p, name="%s (%s)" % (p["name"], p["id"][:4])) if p.get("name") and names.count(p["name"]) > 1 else p
            for p in partners]


def _names():
    try:
        import syncpeer
        return {p["id"]: p.get("name") or p["id"] for p in
                _told_apart([p for p in syncpeer.partners() if isinstance(p, dict) and p.get("id")])}
    except Exception:                                 # noqa: BLE001 -- no transport: no partner
        return {}


def _partners():
    try:
        import syncpeer
        # never a partner that removed this computer (lane H): no offer, no question, until paired again;
        # never one that only calls (a0.7.1): it takes no job, and nothing here ever calls it
        return _told_apart([p for p in syncpeer.partners() if isinstance(p, dict) and p.get("id") and not p.get("removed_you")
                            and (p.get("device") or {}).get("calls_only") is not True])
    except Exception:                                 # noqa: BLE001
        return []


def who_can(kind, args):
    """Every paired computer, with whether it can do this job from what it
    last said: [{"id", "name", "reachable", "can": True | False | None}]
    (None: never heard from, so not known)."""
    k = KINDS.get(kind) or ASKS.get(kind)
    out = []
    for p in _partners():
        got = _CAPS.get(p["id"])
        if got is None and p.get("reachable") is not False:
            with contextlib.suppress(Exception):
                got = _ask_caps(p["id"])
        can = None if got is None else bool(k and got["caps"].get("accepts") and k["need"](got["caps"], args or {}))
        row = {"id": p["id"], "name": p.get("name") or (got or {}).get("name") or p["id"],
               "reachable": p.get("reachable"), "can": can}
        if got is not None:
            row["accepts"] = bool(got["caps"].get("accepts"))
        if kind == "gloss" and got is not None:
            row["levels"] = gloss_levels(got["caps"], args or {})
        out.append(row)
    return out


# A WORD READ IN ITS SENTENCE, ASKED OF A PAIRED COMPUTER (the owner, 2026-12-27: the sentence picks the right word on
# a device too): the Dictionary door's question where this install has no analyzer for the language (lib/dictdoor.py
# read_in).  One call and its answer, no job; the sentence goes to the person's own paired computer and nowhere else,
# and that computer keeps nothing of it.
READ_TIMEOUT = 8.0
READ_MAX = 1000          # code points of a sentence taken (the door trims to dictdoor.SENTENCE_MAX)
_READ = {}               # (code, text, at, len) -> the answer, the last few of this run


def _reads():
    """[code, ...]: the languages whose sentences an analyzer installed here reads; none in the app."""
    with contextlib.suppress(Exception):
        import analyzer
        import appmode
        import languages
        if not appmode.on():
            return [c for c, L in languages.LANGS.items()
                    if (L.analysis or {}).get("morphology") and analyzer.available(c)]
    return []


def op_read(partner, payload, body):
    code, text, at, n = (payload.get(k) for k in ("code", "text", "at", "len"))
    if not switches()["accept"]:
        return {"ok": False, "error": "%s does not accept jobs" % syncid.name()}, None
    if not (isinstance(code, str) and isinstance(text, str) and type(at) is int and type(n) is int
            and 0 <= at and 0 < n and at + n <= len(text) <= READ_MAX):
        return {"ok": False, "error": "not a word in its sentence"}, None
    import dictdoor
    reading, why, token = dictdoor.read_here(code, {"text": text, "at": at, "len": n})
    return {"ok": True, "reading": reading, "why": why, "token": token, "name": syncid.name()}, None


def read_word(code, sent):
    """-> (reading, why, token), as dictdoor.read_here gives them, from the first paired computer that reads the
    language, the reading's "by" its name; None where this install sends nothing (a computer that lends no work)."""
    if not switches()["send"]:
        return None
    import languages
    name = languages.get_or_default(code).name
    key = (code, sent["text"], sent["at"], sent["len"])
    if key in _READ:
        return _READ[key]
    rows = asked_first(who_can("read-word", {"code": code}))
    for r in rows:
        heard_caps(r["id"])                       # an analyzer it got since: known at the next word
    silent, refused = [], []
    for r in rows:
        if not r.get("can") or r.get("reachable") is False:
            continue
        try:
            ans, _ = _call(r["id"], "jobs.read", {"code": code, "text": sent["text"], "at": sent["at"],
                                                  "len": sent["len"]}, timeout=READ_TIMEOUT)
        except _transport_errors() as e:
            if isinstance(e, _transport_errors()[1]):
                refused.append(no_answer(e, r["name"]))
                continue
            ans = {}
        if not ans.get("ok"):
            silent.append(r["name"])
            continue
        reading, why = ans.get("reading"), ans.get("why")
        if isinstance(reading, dict) and reading.get("lemma"):
            got = dict(lemma=str(reading["lemma"]), upos=str(reading.get("upos") or ""), by=r["name"]), None, \
                ans.get("token")
        elif isinstance(why, dict):
            got = None, {"what": str(why.get("what") or "unread"), "why": str(why.get("why") or "")}, None
        else:
            silent.append(r["name"])
            continue
        while len(_READ) >= 64:
            _READ.pop(next(iter(_READ)), None)
        _READ[key] = got
        return got
    if not silent and not refused:
        silent = [r["name"] for r in rows if r.get("can")]
    if silent or refused:
        said = (["%s did not answer" % " and ".join(silent)] if silent else []) + [x.rstrip(".") for x in refused]
        return None, {"what": "away", "why": "The sentence was not used: %s, so the word is answered "
                      "as typed alone." % "; ".join(said)}, None
    no = why_nobody("%%s has no linguistic analyzer for %s." % name, rows)
    return None, {"what": no["why"], "why": "The sentence was not used: a computer with a linguistic analyzer for %s "
                  "reads it. %s" % (name, no["say"])}, None


def why_nobody(lacks, rows):
    """Why no paired computer can take a job (`rows`: who_can's, none of them "can"): {"why", "say"}, what a person
    does next, in the words the Dictionary door uses.  `why` is "pair" (none is paired: mended on this device, in
    Settings -> Devices, which the page links), "accept", "lacks" (`lacks`: the sentence that says what they have not,
    %s their names) or "away" (none has said).  The app always sends (switches(): it has no such switch)."""
    if not rows:
        return {"why": "pair", "say": "No computer is paired with this device."}
    names = lambda rs: " and ".join(r["name"] for r in rs)
    ready = [r for r in rows if r.get("accepts")]
    if ready:
        return {"why": "lacks", "say": lacks % names(ready)}
    shut = [r for r in rows if r.get("accepts") is False]
    if shut:
        return {"why": "accept", "say": "%s %s not accept jobs: there, in Settings \u2192 Devices, turn on "
                "\u201cAccept jobs from paired devices\u201d." % (names(shut), "does" if len(shut) == 1 else "do")}
    return {"why": "away", "say": "%s %s not answered yet, so this device does not know if it can be done there."
            % (names(rows), "has" if len(rows) == 1 else "have")}


# ------------------------------------------------------------------ the transport
def _call(pid, op, payload, timeout=None, body=None):
    import syncpeer
    got, data = syncpeer.call(pid, op, payload, body=body, timeout=timeout or TIMEOUT)
    if not isinstance(got, dict):
        raise syncpeer.Refused("an answer that is not an object")
    return got, data


def _transport_errors():
    import syncpeer
    return syncpeer.Unreachable, syncpeer.Refused


# ------------------------------------------------------------------ asking
def _unit_hash(uid):
    with contextlib.suppress(Exception):
        synclog.refresh(uid)
    row = synclog.get(uid)
    return row["hash"] if row and not row.get("deleted") else None


def book_unit(book_dir):
    """A book's folder -> its unit id ("book:<language folder>/<slug>"), or None."""
    root = syncunits.SHELVES.get("books")
    if not root:
        return None
    rel = os.path.relpath(os.path.abspath(book_dir), os.path.abspath(root)).replace(os.sep, "/")
    if rel.startswith("..") or rel.count("/") != 1:
        return None
    return "book:" + rel


def video_unit(video_dir):
    root = syncunits.SHELVES.get("videos")
    if not root:
        return None
    rel = os.path.relpath(os.path.abspath(video_dir), os.path.abspath(root)).replace(os.sep, "/")
    if rel.startswith("..") or rel.count("/") != 1:
        return None
    return "video:" + rel


def ask(kind, args, title, unit=None, prefer=None, inputs=None, deliver=None, meta=None, first=None):
    """A new job, asked here -> its record.  It waits until a partner that can
    takes it.  `prefer` is THE COMPUTER THE PERSON CHOSE: the job is offered to that one and to no other, ever
    (a0.8.8) -- silent, busy or restarted, it is waited for, which the job says, until the person takes it back.
    `first` is only who is asked first, where nobody chose (ask_now): refused there, the others are asked.

    `inputs` {inner: path}: files on THIS computer the partner needs (a tab's
    recording), which it fetches with jobs.input, by sha256, in pieces.  Or
    {inner: {"sha", "size"}} (input_of): a heavy file this device holds its unit
    WITHOUT, named by its content -- a taker that has it takes it from its own
    shelf and nothing is sent (docs/sync.md "What a device holds", Jobs).
    `deliver` (a folder here): where the output files of a job on no unit are
    put once they have arrived, for the code that asked to take them.
    `meta` (a0.7.1 4B) {"link", "thing"}: where the end's notification lands
    and what it names (the page that asked says)."""
    if kind not in KINDS:
        raise ValueError("no such job: %s" % kind)
    files = {}
    for inner, path in (inputs or {}).items():
        if not _safe_inner(inner):
            raise ValueError("not a file's name: %s" % inner)
        if isinstance(path, dict):
            sha = str(path.get("sha") or "")
            if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
                raise ValueError("not a file's content: %s" % inner)
            files[inner] = {"path": None, "sha": sha, "size": int(path.get("size") or 0),
                            "name": str(path.get("name") or inner)}
            continue
        files[inner] = {"path": os.path.abspath(path), "sha": _sha(path), "size": os.path.getsize(path)}
    now = time.time()
    rec = {"id": secrets.token_hex(8), "kind": kind, "title": title or KINDS[kind]["title"],
           "args": args or {}, "unit": unit, "unit_hash": _unit_hash(unit) if unit else None,
           "asked_by": syncid.install_id(), "asked_by_name": syncid.name(), "state": "waiting",
           "taken_by": None, "taken_by_name": None, "reason": "", "say": _waits({"prefer": prefer}),
           "at": now, "asked_at": now, "heard": None, "asked_of": None, "prefer": prefer,
           "first": first, "since": now,
           "drops": [], "result": None, "note": "", "inputs": files, "deliver": deliver,
           "meta": _clean_meta(meta)}
    with _LOCK:
        _doc()["asked"][rec["id"]] = rec
        _save()
    wake()
    return dict(rec)


def input_of(uid, inner):
    """A file of unit `uid` as a job's input -> its path here, or, for a heavy
    file this device holds the unit without (its record, .held-without.json),
    {"sha", "size", "name"}: the input named by its content, taken by a taker
    that has it (_take_by_content) without a byte sent.  ValueError when it is
    neither here nor recorded."""
    u = syncunits.locate(uid)
    p = syncunits.path_of(u, inner)
    if os.path.isfile(p):
        return p
    rec = syncunits.absent_of(u).get(inner) or {}
    if rec.get("sha"):
        return {"sha": rec["sha"], "size": int(rec.get("size") or 0), "name": inner.rsplit("/", 1)[-1]}
    raise ValueError("%s is not on this device" % inner)


def _clean_meta(meta):
    if not isinstance(meta, dict):
        return {}
    out = {}
    for k in ("link", "asked_at"):           # `asked_at`: the page it was asked from (a0.8.8), where it is chosen again
        link = meta.get(k)
        if isinstance(link, str) and link.startswith("/") and not link.startswith("//") and chr(92) not in link \
                and len(link) < 600:
            out[k] = link
    if isinstance(meta.get("thing"), str):
        out["thing"] = meta["thing"][:200]
    return out


# the args a page may read back (never a path of this computer's)
_SHOWN_ARGS = ("url", "lang", "variety", "review", "model", "exact", "what", "film_name", "film_size", "gloss")


def _public(rec, mine=True):
    out = {k: rec.get(k) for k in ("id", "kind", "title", "state", "asked_by", "asked_by_name",
                                   "taken_by", "taken_by_name", "reason", "at", "unit", "say")}
    out["mine"] = mine
    # a0.7.1 4B: what the device's card and Settings → Jobs say (docs/app-ui.md "The waiting state")
    for k in ("stage", "progress", "waits", "heard", "asked_at", "meta", "note", "asked_of", "prefer",
              "seen", "hidden", "sending", "since"):
        out[k] = rec.get(k)
    out["args"] = {k: v for k, v in (rec.get("args") or {}).items() if k in _SHOWN_ARGS}
    # a0.7.5 (P4.6): a job that went on after Parseh restarted says so; one waiting for Wi-Fi offers to go on
    out["resumed"] = bool(rec.get("resumed")) and rec.get("state") in OPEN
    out["wifi"] = rec.get("stage") == "wifi" and rec.get("state") == "waiting"
    names = _names() if mine and (rec.get("asked_of") or rec.get("prefer")) else {}
    out["asked_of_name"] = names.get(rec.get("asked_of")) if rec.get("asked_of") else None
    out["prefer_name"] = names.get(rec.get("prefer")) if rec.get("prefer") else None
    if not out["say"]:
        out["say"] = _say(rec)
    # THE COMPUTER CHOSEN DOES NOT TAKE IT NOW (a0.8.8): the page offers to take it back and choose again
    out["stuck"] = bool(rec.get("prefer") and (rec.get("quiet") or (rec.get("state") == "waiting" and rec.get("note")
                                                                    and not rec.get("bringing"))))
    return out


def _say(rec):
    s = rec.get("state")
    if s == "waiting":
        return "waiting for a computer"
    if s == "taken":
        return "on %s" % (rec.get("taken_by_name") or rec.get("taken_by"))
    if s == "done":
        return "done"
    if s == "failed":
        return rec.get("reason") or "failed"
    return "cancelled"


def jobs():
    """Every job this computer asked, and every job it works on for another,
    newest first."""
    with _LOCK:
        d = _doc()
        out = [_public(r, True) for r in d["asked"].values() if r.get("kind") not in QUICK]
        out += [_public(r, False) for r in d["doing"].values() if r.get("kind") not in QUICK]
    return sorted(out, key=lambda r: -(r.get("at") or 0))


def waiting_here():
    """The jobs this computer asked that have not finished (waiting, or on a
    partner): lane C's "make identical" lists and cancels these."""
    return [j for j in jobs() if j["mine"] and j["state"] in OPEN]


def view(job_id):
    """A job as the page that asked follows it -> {"id", "kind", "state",
    "say", "reason", "taken_by_name", "result"?} or None."""
    with _LOCK:
        rec = _doc()["asked"].get(job_id)
        if rec is None:
            return None
        out = _public(rec)
        if rec["state"] == "done":
            fin = FINISH.get(rec["kind"])
            out["result"] = fin(rec["args"], rec.get("result")) if fin else rec.get("result")
        return out


def latest_for(kind, unit):
    """The newest job of this kind on this unit asked here, or None."""
    with _LOCK:
        got = [r for r in _doc()["asked"].values() if r["kind"] == kind and r.get("unit") == unit]
    if not got:
        return None
    return view(max(got, key=lambda r: r["at"])["id"])


def latest_asked(kind, also=None, **args):
    """The newest job of this kind asked here whose args hold these values (a job with no unit: the meaning count's
    pair), or whose args `also` says yes to; or None."""
    with _LOCK:
        got = [r for r in _doc()["asked"].values() if r["kind"] == kind
               and (all((r.get("args") or {}).get(k) == v for k, v in args.items())
                    or (also is not None and also(r.get("args") or {})))]
    if not got:
        return None
    return view(max(got, key=lambda r: r["at"])["id"])


def cancel(job_id):
    """Cancel a job: asked here, it is taken back from whoever has it; done
    here for another, the work's result is not sent."""
    with _LOCK:
        d = _doc()
        rec = d["asked"].get(job_id)
        if rec is not None:
            if rec["state"] in OPEN:
                for p in (rec.get("taken_by"), rec.get("asked_of")):
                    if p and p not in rec["drops"]:
                        rec["drops"].append(p)
                rec.update(state="cancelled", reason="cancelled here", say="cancelled", at=time.time())
                _job_work(rec)
                _save()
            wake()
            return {"ok": True}
        rec = d["doing"].get(job_id)
        if rec is not None:
            rec.update(state="cancelled", reason="cancelled on %s" % syncid.name(), at=time.time())
            _save()
    if rec is None:
        return {"ok": False, "error": "no such job"}
    _end_lent(job_id)
    return {"ok": True}


# ------------------------------------------------------------------ the partner's side: the ops
def _caller_name(pid):
    return _names().get(pid) or pid


def op_caps(partner, payload, body):
    caps = capabilities()
    # the directions it translates, worked out NOW (a model got a moment ago is offered at once, not CAPS_TTL later)
    caps["translate"] = _translate_dirs()
    caps.update({k: v for k, v in (CAPS_FORCE.get("*") or {}).items() if k == "translate"})
    caps.update({k: v for k, v in (CAPS_FORCE.get(syncid.install_id()) or {}).items() if k == "translate"})
    return {"ok": True, "caps": caps, "name": syncid.name(), "install": syncid.install_id()}, None


def op_offer(partner, payload, body):
    job = payload.get("job") if isinstance(payload.get("job"), dict) else {}
    jid, kind = job.get("id"), job.get("kind")
    if not isinstance(jid, str) or not jid.isalnum() or len(jid) > 40:
        return {"ok": True, "taken": False, "why": "not a job"}, None
    with _LOCK:
        d = _doc()
        if _cancelled_there(partner, jid):
            return {"ok": True, "taken": False, "why": "the job was cancelled"}, None
        mine = d["doing"].get(jid)
        if mine is not None and mine.get("asked_by") == partner and mine["state"] != "cancelled":
            return {"ok": True, "taken": True, "name": syncid.name()}, None
        if not switches()["accept"]:
            return {"ok": True, "taken": False, "why": "%s does not accept jobs" % syncid.name()}, None
        if syncid.device().get("send_only"):
            # a device that only sends (a phone) never works for another
            return {"ok": True, "taken": False, "why": "%s only sends jobs" % syncid.name()}, None
        if kind not in KINDS:
            return {"ok": True, "taken": False, "why": "%s does not know this job" % syncid.name()}, None
        ok, why = can_here(kind, job.get("args") or {})
        if not ok:
            return {"ok": True, "taken": False, "why": why}, None
        busy = sum(1 for r in d["doing"].values() if r["state"] == "taken" and r.get("waits") != "person"
                   and r.get("kind") not in QUICK)
        if busy >= MAX_DOING and kind not in QUICK:
            return {"ok": True, "taken": False, "why": "%s is busy with another job" % syncid.name()}, None
    uid = job.get("unit")
    if uid and not _own_tasks(jid):     # (its own task began at the asker's version, and has written here since)
        # THE PARTNER HOLDS THE UNIT, AT THE ASKER'S VERSION, before it works on it
        try:
            syncunits.locate(uid)
        except KeyError:
            return {"ok": True, "taken": False, "why": "not a unit that syncs"}, None
        if _unit_hash(uid) != job.get("unit_hash") and _asker_calls_only(partner):
            # an asker that only calls is never pulled from: it sends its version, then offers again
            return {"ok": True, "taken": False, "retry": True, "send": True,
                    "why": "%s waits for the asker's version, which it sends first" % syncid.name()}, None
        if _unit_hash(uid) != job.get("unit_hash") and INLINE:
            _fetch_quietly(uid, partner)
        if _unit_hash(uid) != job.get("unit_hash"):
            threading.Thread(target=_fetch_quietly, args=(uid, partner), daemon=True).start()
            return {"ok": True, "taken": False, "why": "%s is bringing in the asker's version first"
                    % syncid.name(), "retry": True}, None
    inputs = [f for f in (job.get("inputs") or []) if isinstance(f, dict)
              and _safe_inner(str(f.get("inner") or ""))]
    if job.get("pushed") or _asker_calls_only(partner):
        # THE INPUT TRAVELS WITH THE OFFER (a0.7.1): an asker that only calls is never
        # asked for it (jobs.input); it puts it here first (jobs.put), and the job is
        # taken only once every file is here, whole and checked
        _take_by_content(jid, inputs)
        need = _inputs_needed(jid, inputs)
        if need:
            return {"ok": True, "taken": False, "need": need,
                    "why": "%s waits for the job's files" % syncid.name()}, None
    rec = {"id": jid, "kind": kind, "title": job.get("title") or KINDS[kind]["title"],
           "args": job.get("args") or {}, "unit": uid, "asked_by": partner,
           "asked_by_name": job.get("asked_by_name") or _caller_name(partner),
           "taken_by": syncid.install_id(), "taken_by_name": syncid.name(), "state": "taken",
           "say": "starting…", "reason": "", "at": time.time(), "result": None, "outputs": {},
           "inputs": inputs}
    with _LOCK:
        if _cancelled_there(partner, jid):            # cancelled while its unit or its files were looked at
            return {"ok": True, "taken": False, "why": "the job was cancelled"}, None
        _doc()["doing"][jid] = rec
        _save()
    if INLINE:
        _work(jid)
    else:
        threading.Thread(target=_work, args=(jid,), name="job-%s" % jid, daemon=True).start()
    return {"ok": True, "taken": True, "name": syncid.name()}, None


def _asker_calls_only(partner):
    try:
        import syncexchange
        return syncexchange.calls_only(partner)
    except Exception:                                 # noqa: BLE001
        return False


def _input_path(jid, inner):
    return os.path.join(_files_dir(jid), "in", *inner.split("/"))


def _take_by_content(jid, inputs):
    """The taker's side: an input it already has on its own shelf, by its
    sha256 (syncexchange.local_file), is copied into jobs/<id>/in/ -- a film the
    asking device holds its video without costs no upload (docs/sync.md "What a
    device holds", Jobs).  Never fails: what is not found is asked for as before."""
    for f in inputs:
        sha, inner = str(f.get("sha") or ""), str(f.get("inner") or "")
        dst = _input_path(jid, inner)
        if len(sha) != 64 or (os.path.isfile(dst) and os.path.getsize(dst) == int(f.get("size") or 0)):
            continue
        try:
            import syncexchange
            src = syncexchange.local_file(sha)
            if not src:
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            tmp = dst + ".bycontent"
            shutil.copyfile(src, tmp)
            if _sha(tmp) != sha:
                os.remove(tmp)
                continue
            os.replace(tmp, dst)
            with contextlib.suppress(OSError):
                os.remove(dst + ".up")
        except Exception:                             # noqa: BLE001 -- asked for as before
            continue


def _inputs_needed(jid, inputs):
    """The job's files not yet here whole -> [{"inner", "have"}] (have: the
    bytes already here, from a send cut off earlier)."""
    need = []
    for f in inputs:
        dst = _input_path(jid, f["inner"])
        if os.path.isfile(dst) and os.path.getsize(dst) == int(f.get("size") or 0):
            continue
        part = dst + ".up"
        need.append({"inner": f["inner"], "have": os.path.getsize(part) if os.path.isfile(part) else 0})
    return need


MAX_INPUT = 8 << 30     # the most one input file put by an asker may weigh


def op_put(partner, payload, body):
    """A piece of a job's input file, PUT by an asker that only calls before
    it offers the job again (a0.7.1) -> {"ok", "have", "done"}.  Kept beside
    the files a taker would have fetched (jobs.input), so the runner finds it."""
    jid, inner = payload.get("id"), str(payload.get("inner") or "")
    sha = str(payload.get("sha") or "")
    if not isinstance(jid, str) or not jid.isalnum() or len(jid) > 40 or not _safe_inner(inner) \
            or len(sha) != 64:
        return {"ok": False, "error": "not a job's file"}, None
    if not switches()["accept"] or syncid.device().get("send_only"):
        return {"ok": False, "error": "%s does not accept jobs" % syncid.name()}, None
    try:
        offset, size = int(payload.get("offset") or 0), int(payload.get("size") or 0)
    except (TypeError, ValueError):
        return {"ok": False, "error": "bad request"}, None
    if size < 0 or size > MAX_INPUT:
        return {"ok": False, "error": "a file too large for a job"}, None
    with _LOCK:
        held = _doc()["doing"].get(jid)
        if held is not None and held.get("asked_by") != partner:
            return {"ok": False, "error": "no such job here"}, None
    dst = _input_path(jid, inner)
    part = dst + ".up"
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    data = body or b""
    with _PUTLOCK:
        if os.path.isfile(dst) and os.path.getsize(dst) == size:
            return {"ok": True, "have": size, "done": True}, None
        have = os.path.getsize(part) if os.path.isfile(part) else 0
        if offset != have:
            return {"ok": True, "have": have, "done": False}, None
        if hashlib.sha256(data).hexdigest() != payload.get("chunk"):
            return {"ok": False, "error": "a piece of %s arrived damaged" % inner}, None
        if have + len(data) > size:
            return {"ok": False, "error": "more of %s than its size" % inner}, None
        with open(part, "ab") as fh:
            fh.write(data)
        have += len(data)
        if have < size:
            return {"ok": True, "have": have, "done": False}, None
        if _sha(part) != sha:
            os.remove(part)
            return {"ok": False, "error": "%s arrived damaged" % inner}, None
        os.replace(part, dst)
    return {"ok": True, "have": have, "done": True}, None


_PUTLOCK = threading.Lock()
PUT_CUT = None          # a test's seam: fn(inner, offset) may raise, as a link cut mid-send does


def _put_inputs(rec, pid, need, work):
    """The asker's side (a device that only calls): the job's files put to
    `pid` in pieces, from where its copy there stopped."""
    files = rec.get("inputs") or {}
    for n in need:
        f = files.get(n.get("inner"))
        if f is None:
            raise JobFailed("%s asked for a file this job does not have" % pid)
        if not f.get("path"):
            # named by its content, absent here, and the taker has it neither
            raise _LacksInput("neither this device nor %s has %s: fetch it to this device first"
                              % (_names().get(pid, pid), f.get("name") or n["inner"]))
        if not os.path.isfile(f["path"]):
            raise JobFailed("the file %s is no longer here" % n["inner"])
        off = max(0, int(n.get("have") or 0))
        with open(f["path"], "rb") as fh:
            while True:
                if _ended(rec):
                    return              # cancelled while its files went: no more of them
                work.update(bytes_done=off, bytes_total=f["size"])
                if PUT_CUT is not None:
                    PUT_CUT(n["inner"], off)
                fh.seek(off)
                data = fh.read(CHUNK)
                ans, _ = _call(pid, "jobs.put", {"id": rec["id"], "inner": n["inner"], "sha": f["sha"],
                                                 "size": f["size"], "offset": off,
                                                 "chunk": hashlib.sha256(data).hexdigest()}, body=data)
                if not ans.get("ok"):
                    raise _transport_errors()[1](ans.get("error") or "the file was refused")
                with _LOCK:
                    rec["sending"] = [int(ans.get("have") or 0), int(f["size"])]
                if ans.get("done"):
                    break
                if int(ans.get("have") or 0) == off and data:
                    raise _transport_errors()[1]("%s took none of %s" % (pid, n["inner"]))
                off = int(ans.get("have") or 0)


_FETCHING = set()


def _fetch_quietly(uid, partner):
    import syncexchange
    key = (uid, partner)
    if key in _FETCHING:
        return
    _FETCHING.add(key)
    try:
        syncexchange.fetch(uid, partner)
    except Exception as e:                            # noqa: BLE001 -- the asker offers again
        print("!! jobs: could not bring in %s: %s" % (uid, e), flush=True)
    finally:
        _FETCHING.discard(key)


def _work(jid):
    with _LOCK:
        rec = _doc()["doing"].get(jid)
        if rec is None:
            return

    def say(words, progress=None, **_kw):
        # `progress` [done, total] where the runner counts (drawings, a transcription's seconds); jobs.state hands
        # both to the asker, whose /__work draws the bar (a0.7.3 P4)
        with _LOCK:
            rec["say"] = str(words)[:300]
            rec["progress"] = list(progress) if progress else None

    try:
        if rec["kind"] in WRITES:
            with contextlib.suppress(Exception):
                rec.setdefault("from_seq", synclog.last_seq())
        with stopping.job(lambda: _stopped(rec)):
            out = RUNNERS[rec["kind"]](rec, say)
        if not isinstance(out, dict):                 # a runner that answered True, or nothing
            out = {}
        outputs, files, made = {}, out.get("outputs") or {}, {}
        if files and rec.get("unit"):
            files, made = _keep(rec, files)
        for inner, path in files.items():
            outputs[inner] = {"path": path, "sha": _sha(path), "size": os.path.getsize(path)}
        if rec.get("unit"):
            with contextlib.suppress(Exception):
                synclog.refresh(rec["unit"])           # recorded now, not 2 s from now
        wrote = _wrote(rec, out.get("sentences") or ())
        with _LOCK:
            if rec["state"] == "taken":
                rec.update(state="done", say="done", result=out.get("result"), outputs=outputs,
                           made_from=made, wrote=wrote, at=time.time())
    except stopping.Stopped as e:                     # its asker cancelled it; or Parseh itself is stopping
        with _LOCK:
            if rec["state"] == "taken":
                rec.update(state="failed", reason="%s was stopped" % syncid.name(), say=str(e), at=time.time())
    except JobFailed as e:
        with _LOCK:
            rec.update(state="failed", reason=str(e), say=str(e), at=time.time())
    except Exception as e:                            # noqa: BLE001 -- said, never a traceback
        traceback.print_exc()
        with _LOCK:
            rec.update(state="failed", reason="the job failed on %s: %s" % (syncid.name(), e),
                       at=time.time())
    with _LOCK:
        gone = jid not in _doc()["doing"]
        if not gone:
            _save()
    if rec["state"] != "done":
        shutil.rmtree(_made(jid), ignore_errors=True)
    if gone:                                          # dropped while it ran: its files go too
        shutil.rmtree(_files_dir(jid), ignore_errors=True)
    if rec.get("kind") in QUICK:
        return                                        # no unit: nothing for a sync to bring
    with contextlib.suppress(Exception):
        import syncexchange
        syncexchange.request(rec["asked_by"], "a job's result")


def _made(jid):
    return os.path.join(_files_dir(jid), "made")


def _keep(rec, files):
    """The reader and the PDF made in this computer's copy of a book, kept beside the job until it goes (`_made`): an
    edit of the asker's that sync brings before they are fetched replaces them there, and the asker, told of other
    files, never had the job over -> ({inner: path}, {part: the text it was made from}).  A reader's file is linked: a
    new one is moved over it, never written into it.  LaTeX writes into the PDF there is, so that one is copied."""
    import syncbuilds
    kept = {}
    shutil.rmtree(_made(rec["id"]), ignore_errors=True)
    with syncbuilds._LOCK:              # no partner's build comes in between the files and what is said of them
        made = {k: v.get("source") for k, v in syncbuilds.read_record(syncunits.locate(rec["unit"])).items()}
        for inner, path in files.items():
            kept[inner] = dst = os.path.join(_made(rec["id"]), *inner.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            try:
                (os.link if inner.startswith("reader/") else shutil.copyfile)(path, dst)
            except OSError:             # another disk, or one that has no links (a full one refuses this too)
                shutil.copyfile(path, dst)
    return kept, made


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def op_state(partner, payload, body):
    with _LOCK:
        rec = _doc()["doing"].get(payload.get("id"))
        if rec is None or rec.get("asked_by") != partner:
            return {"ok": True, "state": "unknown"}, None
        out = {"ok": True, "state": {"taken": "running"}.get(rec["state"], rec["state"]),
               "say": rec.get("say") or "", "reason": rec.get("reason") or "",
               "stage": rec.get("stage"), "progress": rec.get("progress"), "waits": rec.get("waits")}
        if rec["state"] == "done":
            out["result"] = rec.get("result")
            out["outputs"] = [{"inner": k, "sha": v["sha"], "size": v["size"]}
                              for k, v in sorted(rec["outputs"].items())]
            out["made_from"] = rec.get("made_from") or {}
            out["wrote"] = rec.get("wrote") or {}
        return out, None


def op_blob(partner, payload, body):
    with _LOCK:
        rec = _doc()["doing"].get(payload.get("id"))
        if rec is None or rec.get("asked_by") != partner or rec["state"] != "done":
            return {"ok": False, "error": "no such job here"}, None
        f = rec["outputs"].get(payload.get("inner"))
    if f is None:
        return {"ok": False, "error": "no such file in this job"}, None
    off, n = int(payload.get("offset") or 0), min(int(payload.get("length") or CHUNK), 8 * CHUNK)
    with open(f["path"], "rb") as fh:
        fh.seek(off)
        data = fh.read(n)
    return {"ok": True, "size": f["size"], "chunk": hashlib.sha256(data).hexdigest()}, data


# JOBS THEIR ASKER CANCELLED (a0.8.8), by (asker, id): a computer that was silent finds the offer and the drop waiting
# together, and may read the drop first.  Kept in memory: an offer on its way does not outlive this Parseh either.  A
# job only given back is not here: it may be offered again.
_CANCELLED = {}


def _cancelled_there(partner, jid):
    return (partner, jid) in _CANCELLED


def op_drop(partner, payload, body):
    with _LOCK:
        d = _doc()
        if payload.get("cancelled") is True and isinstance(payload.get("id"), str):
            _CANCELLED[(partner, payload["id"][:40])] = True
            while len(_CANCELLED) > 500:
                _CANCELLED.pop(next(iter(_CANCELLED)))
        rec = d["doing"].get(payload.get("id"))
        if rec is not None and rec.get("asked_by") == partner:
            if rec["state"] == "taken":
                rec.update(state="cancelled", reason="given back to %s" % rec.get("asked_by_name"))
            d["doing"].pop(rec["id"], None)
            _save()
    # A REAL CANCEL stops the task before it is answered, whether or not the job is still known here.  A DROP AFTER A
    # FAILURE, or a job given back, says only that the asker no longer follows it: what goes on goes on (_taken_up)
    if payload.get("cancelled") is True and (rec is None or rec.get("asked_by") == partner):
        _end_lent(payload.get("id"))
    if rec is not None and rec.get("asked_by") == partner:
        # (cancelled: its runner may be reading what it was sent; it takes the rest away itself, _work)
        shutil.rmtree(_made(rec["id"]) if rec["state"] == "cancelled" else _files_dir(rec["id"]), ignore_errors=True)
    return {"ok": True}, None


def op_input(partner, payload, body):
    """A piece of a file the job needs, served by the computer that ASKED it
    (a tab's recording), to the partner it was offered to or that has it."""
    with _LOCK:
        rec = _doc()["asked"].get(payload.get("id"))
        if rec is None or partner not in (rec.get("asked_of"), rec.get("taken_by")) \
                or rec["state"] not in OPEN:
            return {"ok": False, "error": "no such job here"}, None
        f = (rec.get("inputs") or {}).get(payload.get("inner"))
    if f is None or not f.get("path") or not os.path.isfile(f["path"]):
        return {"ok": False, "error": "no such file in this job"}, None
    off, n = int(payload.get("offset") or 0), min(int(payload.get("length") or CHUNK), 8 * CHUNK)
    with open(f["path"], "rb") as fh:
        fh.seek(off)
        data = fh.read(n)
    return {"ok": True, "size": f["size"], "chunk": hashlib.sha256(data).hexdigest()}, data


def _fetch_file(pid, op, jid, inner, size, sha, dst):
    """One file of a job brought from `pid` in pieces, each piece and the whole
    checked by its sha256 (jobs.blob from the taker, jobs.input from the asker)."""
    _Unreachable, Refused = _transport_errors()
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.isfile(dst) and _sha(dst) == sha:
        return dst
    # a0.7.5 (P4.1): a piece fetched before a restart or a cut stays, and the rest is asked from its offset
    have = os.path.getsize(dst + ".part") if os.path.isfile(dst + ".part") else 0
    if have > size:
        have = 0
    with open(dst + ".part", "ab" if have else "wb") as out:
        off = have
        while off < size or (off == 0 and size == 0):
            got, data = _call(pid, op, {"id": jid, "inner": inner, "offset": off, "length": CHUNK})
            if not got.get("ok"):
                raise Refused(got.get("error") or "the file was refused")
            data = data or b""
            if hashlib.sha256(data).hexdigest() != got.get("chunk"):
                raise Refused("a piece of %s arrived damaged" % inner)
            out.write(data)
            off += len(data)
            if not data:
                break
    if _sha(dst + ".part") != sha:
        os.remove(dst + ".part")
        raise Refused("%s arrived damaged" % inner)
    os.replace(dst + ".part", dst)
    return dst


def _pull_inputs(rec, say):
    """The partner's side: the job's input files fetched from the asker ->
    {inner: path here}.  One that cannot be brought ends the job "failed", in
    words."""
    Unreachable, Refused = _transport_errors()
    folder = os.path.join(_files_dir(rec["id"]), "in")
    files = {}
    who = rec.get("asked_by_name") or rec["asked_by"]
    _take_by_content(rec["id"], rec.get("inputs") or [])
    for f in rec.get("inputs") or []:
        inner = f["inner"]
        say("receiving the recording from %s…" % who)
        try:
            files[inner] = _fetch_file(rec["asked_by"], "jobs.input", rec["id"], inner, int(f["size"]),
                                       f["sha"], os.path.join(folder, *inner.split("/")))
        except (Unreachable, Refused) as e:
            raise JobFailed("the recording could not be brought from %s: %s" % (who, e))
    return files


OPS = {"jobs.caps": op_caps, "jobs.offer": op_offer, "jobs.state": op_state, "jobs.put": op_put,
       "jobs.blob": op_blob, "jobs.drop": op_drop, "jobs.input": op_input,
       "jobs.read": op_read, "jobs.choose": op_choose}


def register():
    import syncroutes
    for op, h in OPS.items():
        syncroutes.register(op, h)


# ------------------------------------------------------------------ the asker's loop
def wake():
    _LOOP["wake"].set()


def step(kinds=None):
    """One look at every job asked here (the loop calls it every TICK; tests call it); `kinds`: at those only (the
    loop's quick look, every QUICK_TICK while a QUICK job is open)."""
    with _LOCK:
        ids = [j for j, r in _doc()["asked"].items() if kinds is None or r.get("kind") in kinds]
    for jid in ids:
        with _LOCK:
            rec = _doc()["asked"].get(jid)
        if rec is None:
            continue
        try:
            _drops(rec)
            if rec["state"] == "waiting":
                _place(rec)
            elif rec["state"] == "taken":
                _follow(rec)
        except Exception as e:                        # noqa: BLE001 -- one job never stops the others
            traceback.print_exc()
            with _LOCK:
                rec["note"] = str(e)
                if rec["state"] == "waiting":
                    rec["say"] = _waits(rec, rec["note"])
        if rec["state"] not in OPEN and not rec.get("ended_heard"):
            # a0.7.5 (P4.2): told once that it ended -- the staged film a device's job pinned is let go
            for cb in list(ON_ENDED):
                try:
                    cb(dict(rec))
                except Exception as e:                # noqa: BLE001
                    print("!! jobs: a listener failed: %s" % e, flush=True)
            with _LOCK:
                rec["ended_heard"] = True
                _save()
    _prune()


def _set(rec, **kw):
    """The loop's change to a job asked here -> whether it was made.  NEVER ON A JOB THAT HAS ENDED: the loop asks a
    computer and waits for its answer, and the person may have cancelled the job meanwhile (a0.8.8: the late "taken"
    was written over the cancel, and the job was done and recorded)."""
    with _LOCK:
        if rec["state"] not in OPEN:
            return False
        rec.update(kw)
        _job_work(rec)
        _save()
    return True


def _ended(rec):
    with _LOCK:
        return rec["state"] not in OPEN


def _tell_dropped(rec, pid):
    """A job cancelled while `pid` was answering the offer: it may have taken it, so it is told to drop it."""
    with _LOCK:
        if pid not in rec["drops"]:
            rec["drops"].append(pid)
        _save()
    wake()


def _drops(rec):
    Unreachable, Refused = _transport_errors()
    for pid in list(rec.get("drops") or []):
        try:
            # a cancelled one says so: the offer may still be on its way there, and arrive after this (op_drop)
            _call(pid, "jobs.drop", {"id": rec["id"], "cancelled": rec["state"] == "cancelled"})
        except Unreachable:
            continue
        except Refused:
            pass
        with _LOCK:
            if pid in rec["drops"]:
                rec["drops"].remove(pid)
            _save()


def _place(rec):
    Unreachable, Refused = _transport_errors()
    names = _names()
    pid = rec.get("asked_of")
    if pid:
        # AN OFFER THAT GOT NO ANSWER: asked about before anyone else is offered it
        try:
            ans, _ = _call(pid, "jobs.state", {"id": rec["id"]})
        except Unreachable:
            if rec.get("prefer") and not _ended(rec):
                with _LOCK:
                    rec["note"], rec["say"] = SILENT, _waits(rec, SILENT)
            if time.time() - (rec.get("offered_at") or 0) > DEADLINE:
                if pid not in rec["drops"]:
                    rec["drops"].append(pid)
                _set(rec, asked_of=None)
            return
        except Refused:
            _set(rec, asked_of=None)
            return
        if ans.get("state") in ("running", "done", "failed"):
            if not _set(rec, state="taken", taken_by=pid, taken_by_name=names.get(pid, pid), asked_of=None,
                        heard=time.time(), at=time.time(), say="on %s" % names.get(pid, pid)):
                return _tell_dropped(rec, pid)
            return _follow(rec)
        _set(rec, asked_of=None)
    partners = _partners()
    chosen = rec.get("prefer")
    partners.sort(key=lambda p: (p["id"] != rec.get("first"), p.get("reachable") is False))
    if chosen:
        # NEVER MOVED TO ANOTHER COMPUTER (a0.8.8): the place was the person's choice, and so is another one
        partners = [p for p in partners if p["id"] == chosen]
        if not partners:
            rec["note"] = "the computer chosen is not paired with this one any more"
    for p in partners:
        pid = p["id"]
        if pid in (rec.get("drops") or []):
            if chosen:
                rec["note"] = SILENT
            continue
        try:
            caps = capabilities(pid)
        except Exception:                             # noqa: BLE001
            continue
        if not caps.get("known") or not caps.get("accepts") or not KINDS[rec["kind"]]["need"](caps, rec["args"]):
            if chosen:
                import jobplace
                rec["note"] = SILENT if not caps.get("known") else \
                    jobplace.why_not(rec["kind"], rec["args"], caps, names.get(pid, pid))
            continue
        if not _set(rec, asked_of=pid, offered_at=time.time()):
            return                                    # cancelled since this look began: offered to nobody
        if rec.get("unit"):
            # AS IT IS NOW, not as it was when asked (a0.8.8): the partner brings in the newest version, so a unit
            # changed since the ask never matched, and the job waited for good
            rec["unit_hash"] = _unit_hash(rec["unit"])
        offer = {k: rec.get(k) for k in ("id", "kind", "title", "args", "unit", "unit_hash", "asked_by_name")}
        offer["inputs"] = [{"inner": k, "sha": v["sha"], "size": v["size"]}
                           for k, v in sorted((rec.get("inputs") or {}).items())]
        pushed = _calls_only_here()
        if pushed:
            offer["pushed"] = True                    # the files travel with the offer (a0.7.1)
        try:
            ans, _ = _call(pid, "jobs.offer", {"job": offer})
            if pushed and ans.get("need") and not ans.get("taken") and _wifi_wait(rec, ans["need"]):
                _set(rec, asked_of=None)
                return
            if pushed and ans.get("need") and not ans.get("taken"):
                with _LOCK:
                    rec["say"] = "sending the job's files to %s…" % names.get(pid, pid)
                    rec["stage"] = "sending"
                with workstate.working("job", pid, phase="sending", partner_name=names.get(pid, pid),
                                       title=rec["title"], kind=rec["kind"]) as work:
                    _put_inputs(rec, pid, ans["need"], work)
                if _ended(rec):
                    return _tell_dropped(rec, pid)
                ans, _ = _call(pid, "jobs.offer", {"job": offer})
        except _LacksInput as e:
            _set(rec, asked_of=None, note=str(e))     # another partner may have it; said in words
            continue
        except Unreachable:
            if chosen and not _ended(rec):
                with _LOCK:
                    rec["note"], rec["say"] = SILENT, _waits(rec, SILENT)
            return                                    # asked about at the next look
        except Refused as e:
            _set(rec, asked_of=None, note=str(e))
            continue
        if ans.get("taken"):
            name = names.get(pid) or ans.get("name") or pid       # as every page calls it (_told_apart)
            if not _set(rec, state="taken", taken_by=pid, taken_by_name=name, asked_of=None, heard=time.time(),
                        at=time.time(), say="on %s" % name, note=""):
                _tell_dropped(rec, pid)
            return
        if not _set(rec, asked_of=None, note=ans.get("why") or "", bringing=bool(ans.get("retry"))):
            return
        if ans.get("send") and pushed and rec.get("unit"):
            # this device's version of the unit is sent first (it is never pulled from)
            import syncexchange
            syncexchange.push(pid, only=syncexchange.owner_of(rec["unit"]), why="a job's unit")
        if ans.get("retry"):
            with _LOCK:
                rec["say"] = _waits(rec, BRINGING)
            return
    if rec["kind"] in QUICK and rec.get("note"):
        # A BUTTON IS ANSWERED, NOT QUEUED: refused (it does not accept jobs, it has no translator for the
        # direction), the job ends with the computer's own words, which the page shows at once
        _set(rec, state="failed", reason=rec["note"], say=rec["note"], at=time.time())
        return
    with _LOCK:
        if rec["state"] not in OPEN:
            return
        rec["say"] = _waits(rec, rec.get("note"))
        if rec.get("stage") == "wifi":
            rec["stage"] = None         # no computer takes it now: it waits for one, not for Wi-Fi


SILENT = "it does not answer"
BRINGING = "it is bringing in the newest version first"


def _waits(rec, note=""):
    """What a waiting job says: which computer it waits for, where the person chose one, since when, and why it waits:
    "waiting for Desk since 14:20: it does not answer".  It never gives up by itself (the coordinator's ruling for
    a0.8.8), so a job of hours or days must say how old its waiting is, wherever it is read."""
    who = _names().get(rec.get("prefer")) if rec.get("prefer") else None
    since = " since %s" % _since(rec["since"]) if note and rec.get("since") else ""
    return "waiting for %s%s" % (who or "a computer", since) + (": " + note if note else "")


def _since(at):
    """A time of day, with its day where that is not today: "14:20", "Mon 14:20", "3 Dec 14:20"."""
    t, now = time.localtime(at), time.localtime()
    hour = time.strftime("%H:%M", t)
    if t[:3] == now[:3]:
        return hour
    return "%s %s" % (time.strftime("%a", t) if time.time() - at < 6 * 86400 else
                      "%d %s" % (t.tm_mday, time.strftime("%b", t)), hour)


def _wifi_wait(rec, need):
    """THE MOBILE-DATA RULE (lib/metered.py) on a job's files sent again after a restart: over a metered network
    with the setting off, a resumed job waits ("Waiting for Wi-Fi — 340 MB left") unless its Go on over mobile data
    was pressed.  A job sent by the person now (not resumed) is never held back."""
    try:
        import metered
    except Exception:                                 # noqa: BLE001
        return False
    if not rec.get("resumed"):
        return False
    metered._grace()                # in the first seconds after a start, the shell's report of the network first
    if not metered.is_metered() or metered.allowed() or metered.forced(rec["id"]):
        return False
    files = rec.get("inputs") or {}
    left = sum(max(0, int((files.get(n.get("inner")) or {}).get("size") or 0) - int(n.get("have") or 0))
               for n in need)
    with _LOCK:
        rec.update(stage="wifi", say=metered.line(left), note="")
        _save()
    return True


def _calls_only_here():
    return bool(syncid.device().get("calls_only"))


def _give_back(rec, why, drop=True):
    """The job back in the queue.  `drop`: the computer that had it is told to drop it (and offered it again only
    once it has); not for one that no longer has it -- it restarted -- which may take it again at once."""
    pid = rec.get("taken_by")
    with _LOCK:
        if rec["state"] not in OPEN:
            return                      # cancelled since it was asked about: never back in the queue
        if drop and pid and pid not in rec["drops"]:
            rec["drops"].append(pid)
        # waited for since it was last heard, not since this look gave up on it
        rec["since"] = rec.get("heard") or time.time()
        rec.update(state="waiting", taken_by=None, taken_by_name=None, heard=None, note=why, their_say="", quiet=False,
                   say=_waits(rec, why), at=time.time())
        _job_work(rec)
        _save()


def _follow(rec):
    Unreachable, Refused = _transport_errors()
    pid, name = rec["taken_by"], rec.get("taken_by_name") or rec["taken_by"]
    try:
        ans, _ = _call(pid, "jobs.state", {"id": rec["id"]})
    except Unreachable:
        if _ended(rec):
            return
        with _LOCK:
            rec["quiet"] = True                       # the job stays that computer's: said, and offered to be taken back
            rec["say"] = "on %s: %s just now" % (name, SILENT)
        if time.time() - (rec.get("heard") or 0) > DEADLINE:
            _give_back(rec, SILENT if rec.get("prefer") else "%s went silent, so the job was given back" % name)
        return
    except Refused as e:
        return _give_back(rec, "%s refused: %s" % (name, e))
    if _ended(rec):
        return                          # cancelled while it answered: cancel() has it told
    with _LOCK:
        rec["heard"] = time.time()
        rec["quiet"] = False
    st = ans.get("state")
    if st == "running":
        with _LOCK:
            rec["say"] = "on %s" % name + (": " + ans["say"] if ans.get("say") else "")
            rec["their_say"] = ans.get("say") or ""
            for k in ("stage", "progress", "waits"):
                rec[k] = ans.get(k)
            _job_work(rec)
        return
    if st == "unknown":
        # it restarted (or never kept it): back in the queue for any computer, that one included (a0.7.5 P4.1)
        return _give_back(rec, "%s restarted, so the job is back in the queue" % name, drop=False)
    if st == "cancelled":
        return _give_back(rec, "%s no longer had the job" % name)
    if st == "failed":
        _set(rec, state="failed", reason=ans.get("reason") or "it failed on %s" % name, at=time.time(),
             say=ans.get("reason") or "failed", drops=rec["drops"] + [pid], news=True, waits=None)
        return
    if st != "done":
        return
    _collect(rec, pid, ans)


def _collect(rec, pid, ans):
    """The result of a job done on `pid` brought here: its output files
    written into this computer's copy of the unit, and the unit's own changes
    pulled through the exchange."""
    Unreachable, Refused = _transport_errors()
    staged = {}
    name = rec.get("taken_by_name") or "the other computer"
    folder = _files_dir(rec["id"])
    for f in ans.get("outputs") or []:
        inner = f.get("inner") or ""
        if not _safe_inner(inner):
            continue
        dst = os.path.join(folder, *inner.split("/"))
        staged[inner] = _fetch_file(pid, "jobs.blob", rec["id"], inner, int(f["size"]), f["sha"], dst)
    pulled = {}
    if rec.get("unit"):
        import syncexchange
        with contextlib.suppress(Exception):
            pulled = syncexchange.sync_from(pid, only=syncexchange.owner_of(rec["unit"]), why="a job's result")
        if syncunits.kind_of(rec["unit"]) == "text":
            # a text's glosses are its sentences' own units (textsent, shared by every text that has the sentence,
            # docs/texts.md), not the text's: the whole pull brings them, the unchanged rows costing nothing
            with contextlib.suppress(Exception):
                pulled = syncexchange.sync_from(pid, why="a text's glosses")
    elif (rec["kind"], (rec.get("args") or {}).get("surface")) in (("gloss", "sentences"), ("review", "entry"), ("review", "deck")):
        # sentences with a source (a dictionary entry's) are of no unit, and their glosses are textsent units too (and a
        # deck's corrected meanings are wordmean units):
        # nothing pulled them, so the page that asked waited for a sync that came whenever the next one did
        import syncexchange
        with contextlib.suppress(Exception):
            pulled = syncexchange.sync_from(pid, why="an entry's glosses")
    if _ended(rec):                     # cancelled while its files came: nothing of it is written here
        shutil.rmtree(folder, ignore_errors=True)
        return
    if rec["kind"] in APPLY:
        try:
            APPLY[rec["kind"]](rec, staged, ans.get("result"))
        except JobFailed as e:
            # what came back cannot be used here (a pack of another pair, a damaged file): the job ends
            # failed, said in words, and is not fetched again at every look
            shutil.rmtree(folder, ignore_errors=True)
            _set(rec, state="failed", reason=str(e), say=str(e), at=time.time(), drops=rec["drops"] + [pid],
                 news=True, stage=None, waits=None, progress=None)
            return
    elif staged and rec.get("unit"):
        _write_outputs(rec, staged, ans.get("made_from") or {})
    elif staged and rec.get("deliver"):
        # a job on no unit (a transcription): its files handed to the code that asked
        for inner, src in staged.items():
            dst = os.path.join(rec["deliver"], *inner.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            os.replace(src, dst)
    shutil.rmtree(folder, ignore_errors=True)
    why = _edited_over(rec, pid, ans, pulled, name)
    if why:
        _set(rec, state="failed", reason=why, say=why, at=time.time(), drops=rec["drops"] + [pid], news=True,
             stage=None, waits=None, progress=None)
        return
    if not _set(rec, state="done", result=ans.get("result"), say="done", at=time.time(), reason="",
                drops=rec["drops"] + [pid], news=True, stage="back", waits=None, progress=None):
        return
    for cb in list(ON_APPLIED):
        with contextlib.suppress(Exception):
            cb(dict(rec))


# THE JOBS THAT WRITE INTO A BOOK, A VIDEO OR A TEXT over there (a0.8.8) -> what they did to it, what of theirs is lost when a
# newer version is kept, and what to do then.  (A review's answers are read in once: the folder is prepared again.)
WRITES = {"narration-align": ("aligned it", "the new times", "Align it again"),
          "gloss": ("glossed it", "the new glosses", "Gloss it again"),
          "review": ("taken the review's answers in", "the corrected glosses", "Prepare the review again")}


def _sentence_units(code, gloss, sentences):
    import texts
    return ["textsent:%s-%s/%s" % (code, gloss, texts.sentence_hash(code, gloss, s)) for s in sentences]


def _wrote(rec, sentences=()):
    """What a job of WRITES changed here -> {unit: [the hash of each version of its own, oldest first]}, so that its asker
    can tell whether the last of them reached it."""
    out = {}
    if rec["kind"] in WRITES:
        with contextlib.suppress(Exception):
            synclog.flush()
            mine, units, seq = syncid.install_id(), {rec.get("unit"), *sentences}, rec["from_seq"]
            while True:
                rows = synclog.changes_since(seq)
                if not rows:
                    break
                seq = rows[-1]["seq"]
                for c in rows:
                    if c["unit"] in units and c["install"] == mine and c["hash"]:
                        out.setdefault(c["unit"], []).append(c["hash"])
    return out


def _edited_over(rec, pid, ans, pulled, name):
    """A JOB'S WRITING THAT WAS NOT KEPT (a0.8.8): an edit made after it wins over it whole (docs/sync.md "Both"), on
    whichever of the two computers they met -> why, in words, or "".  Said only when it is known: the sync after the
    job went through, and neither the job's last version nor a later one of that computer's has come here."""
    if rec["kind"] not in WRITES or not (pulled or {}).get("complete"):
        return ""
    wrote = ans.get("wrote") or {}
    aligned = (ans.get("made_from") or {}).get("reader")
    if not wrote and rec["kind"] == "narration-align" and aligned:           # a computer that does not say it yet
        wrote = {rec["unit"]: [aligned]}
    unsettled = {*pulled.get("held", ()), *pulled.get("waiting", ()), *pulled.get("elsewhere", ()), *pulled.get("failed", ())}
    since = rec.get("asked_at") or 0
    lost = [u for u, h in wrote.items() if h and u not in unsettled and not synclog.came(u, h[-1], pid, since, h[:-1])]
    if not lost:
        return ""
    # some of it is here: other sentences of the text, or an earlier version, with what was written by then
    some = len(lost) < len(wrote) or any(synclog.came(u, h, pid, since) for u in lost for h in wrote[u][:-1])
    what = (rec.get("args") or {}).get("surface") or syncunits.kind_of(rec.get("unit") or "")
    did, those, again = WRITES[rec["kind"]]
    return "the %s was changed after %s had %s, and the newer version is the one kept: %s are not %sin it. %s" % (
        {"entry": "entry", "sentences": "entry"}.get(what, what), name, did, those, "all " if some else "", again)


def _safe_inner(inner):
    parts = inner.split("/")
    return bool(inner) and not inner.startswith("/") and all(p not in ("", ".", "..") for p in parts) \
        and "\\" not in inner and "\0" not in inner


def _write_outputs(rec, staged, made):
    """The reader and the PDF a lent job made, put in place here, each recorded with the text it was made from (`made`,
    as the other computer said).  THE BOOK MAY HAVE BEEN EDITED HERE MEANWHILE (a0.8.8): a reader of another text than
    the one here now is not taken, and one is made here where there is none of this text; a PDF of another text is
    taken, and says it is out of date, unless the one here is of this text."""
    import syncbuilds
    u = syncunits.locate(rec["unit"])
    parts = {"reader": {}, "pdf": {}}
    for inner, src in staged.items():
        parts["reader" if inner.startswith("reader/") else "pdf"][inner] = src
    # a computer before a0.8.8 does not say: it built the text it was sent; what it aligned or glossed is not known
    unsaid = rec.get("unit_hash") if rec["kind"] == "book-build" else ""
    import pathlock
    with pathlock.held(u.where):
        began, now = time.time_ns(), syncbuilds.source_hash(u)
        for part, files in parts.items():
            of = made.get(part) or unsaid or ""
            there = (syncbuilds.read_record(u).get(part) or {}).get("source")
            if files and (of == now or part == "pdf" and there != now) \
                    and syncbuilds._write_part(u, part, {i: i for i in files}, files, began):
                syncbuilds.record(u, [part], of)
        there = (syncbuilds.read_record(u).get("reader") or {}).get("source")
    import glossjob
    if parts["reader"] and there != now and glossjob.REBUILD:
        got = glossjob.REBUILD(u.where)
        if got and not got.get("ok"):
            print("!! jobs: the reader of %s could not be made again: %s" % (rec["unit"], got.get("error")), flush=True)


def _prune():
    now = time.time()
    with _LOCK:
        d = _doc()
        # a button's job (QUICK) is kept ten minutes once ended, not KEEP_DONE: nobody looks it up afterwards
        def keep(r):
            return QUICK_KEEP if r.get("kind") in QUICK else KEEP_DONE
        gone = [j for j, r in d["asked"].items()
                if r["state"] not in OPEN and not r.get("drops") and now - r["at"] > keep(r)]
        gone_doing = [j for j, r in d["doing"].items() if r["state"] != "taken" and now - r["at"] > keep(r)]
        for j in gone:
            d["asked"].pop(j)
        for j in gone_doing:
            d["doing"].pop(j)
        if gone or gone_doing:
            _save()
        known = set(d["asked"]) | set(d["doing"])
    # the files an asker that only calls put here for a job it never offered again
    top = os.path.join(synclog.home(), "jobs")
    try:
        left = [j for j in os.listdir(top) if j not in known]
    except OSError:
        left = []
    for j in left:
        p = os.path.join(top, j)
        try:
            if now - os.path.getmtime(p) > KEEP_DONE:
                shutil.rmtree(p, ignore_errors=True)
        except OSError:
            continue


def start(tick=None):
    """The asker's loop, on a thread; registers the ops."""
    if _LOOP["thread"] is not None and _LOOP["thread"].is_alive():
        return _LOOP["thread"]
    with contextlib.suppress(Exception):
        register()
    tick = TICK if tick is None else tick
    stop_ev = threading.Event()
    home = synclog.home()

    def run():
        full = 0.0
        while not stop_ev.is_set():
            if synclog.home() != home:
                break
            try:
                if _LOOP["wake"].is_set() or time.time() - full >= tick or not _quick_open():
                    _LOOP["wake"].clear()
                    full = time.time()
                    step()
                else:
                    step(QUICK)                       # a button's job, looked at often; the others every TICK
            except Exception as e:                    # noqa: BLE001 -- never stops Parseh
                print("!! jobs: %s" % e, flush=True)
            with contextlib.suppress(Exception):
                import jobplace
                jobplace.warm()                       # what the pages open with, asked before one is opened
            _LOOP["wake"].wait(timeout=min(tick, QUICK_TICK) if _quick_open() else tick)

    t = threading.Thread(target=run, name="syncjobs", daemon=True)
    _LOOP.update(thread=t, stop=stop_ev)
    t.start()
    return t


def _quick_open():
    with _LOCK:
        return any(r.get("kind") in QUICK and r["state"] in OPEN for r in _doc()["asked"].values())


def forget_result(job_id):
    """The page that asked a QUICK job has its answer: the sentence and its reading go from the record (never stored,
    docs/words.md), which stays only until the computer that made it is told to drop it, and is pruned as any."""
    with _LOCK:
        rec = _doc()["asked"].get(job_id)
        if rec is None or rec.get("kind") not in QUICK:
            return {"ok": False, "error": "no such job"}
        if rec["state"] in OPEN:
            return cancel(job_id)
        rec["args"] = _written(rec)["args"]
        rec["result"] = None
        rec["hidden"] = True
        _save()
    return {"ok": True}


def stop(timeout=10):
    if _LOOP["stop"] is not None:
        _LOOP["stop"].set()
        _LOOP["wake"].set()
        if _LOOP["thread"] is not None:
            _LOOP["thread"].join(timeout=timeout)
    _LOOP.update(thread=None, stop=None)


def forget():
    """Drop what is held in memory (a test that moves the stores)."""
    with _LOCK:
        for work in _WORK.values():
            work.close()
        _WORK.clear()
        _DOCS.clear()
        _CANCELLED.clear()
        _CAPS.clear()
        _HERE.clear()


# ------------------------------------------------------------------ the activity list
def activity_entries(entry, keep, now=None):
    """The jobs, in lib/activity.py's shape: kind `job`; running while open,
    finished (with ok) for `keep` seconds after."""
    now = time.time() if now is None else now
    out = []
    for j in jobs():
        if j["state"] not in OPEN and j["state"] != "taken" and now - (j["at"] or 0) > keep:
            continue
        if j["mine"] and j["kind"] in ("transcribe", "word-align"):
            continue        # the add page's own entry says it (lib/sttjobs.py), with the job's words
        if j["mine"]:
            label = "%s — %s" % (j["title"], j["say"] or _say(j))
        else:
            label = "%s, for %s" % (j["title"], j.get("asked_by_name") or j["asked_by"])
        running = j["state"] in OPEN if j["mine"] else j["state"] == "taken"
        if not j["mine"] and running and j["kind"] in ("record-transcribe", "transcribe"):
            out.append(_person_entry(entry, j))
            continue
        e = entry("job-%s" % j["id"], "job", label, j["at"], stage=None if j["mine"] else j.get("say"),      # its own label says it
                  page="/settings/", finished=None if running else j["at"], ok=j["state"] == "done")
        if j["mine"] and running and j["stuck"]:
            # the computer chosen does not take it: what the person can do about it, from any page (a0.8.8)
            e["act"] = [{"label": "Cancel", "post": "/__jobs/cancel", "id": j["id"]},
                        {"label": "Choose again", "post": "/__jobs/cancel", "id": j["id"], "then": _asked_at(j)}]
        out.append(e)
    return out


def _asked_at(j):
    """The page a job is asked from again: the one it was asked from where that is known, else its book's, video's or
    text's, else the Jobs of Settings."""
    import urllib.parse
    meta = j.get("meta") or {}
    link = meta.get("asked_at") or meta.get("link")
    kind, _, name = str(j.get("unit") or "").partition(":")
    name = urllib.parse.quote(name)
    return link or {"book": "/books/%s/reader/" % name if j.get("kind") != "book-build" else "/books/",
                    "video": "/youtube/v/%s/" % name.rsplit("/", 1)[-1], "text": "/texts/"}.get(kind) \
        or "/settings/devices/#jobs"


def _clock(s):
    s = max(0, int(round(float(s or 0))))
    return "%d:%02d" % (s // 60, s % 60)


def _person_entry(entry, j):
    """A job a device sent, as this computer's Activity row (a0.7.1 4B): a
    row that WAITS FOR A PERSON here (`waits: "person"`, amber, kept until it
    is done) with its own buttons (`act`), or the automatic recording with
    Stop.  docs/app-ui.md "On the computer"."""
    dev = j.get("asked_by_name") or j["asked_by"]
    args = j.get("args") or {}
    what = args.get("url") or args.get("film_name") or j.get("title") or ""
    what = what.replace("https://", "").replace("http://", "").replace("www.", "")
    lang = args.get("lang") or ""
    rec = doing(j["id"]) or {}
    st = j.get("stage")
    act, waits = [], None
    if st == "person":
        label = "Record a YouTube video for %s" % dev
        why = rec.get("hand_why") or ("no Chrome found" if not rec.get("tried_auto") else "")
        stage = "%s · %s · asked %s.%s" % (what, lang, time.strftime("%H:%M", time.localtime(j.get("at") or 0)),
                                           (" This computer cannot record it by itself (%s)." % why) if why else "")
        act = [{"label": "Record it now", "href": "/__jobs/record/%s" % j["id"], "primary": True},
               {"label": "Not this one", "post": "/__jobs/decline", "id": j["id"]}]
        waits = "person"
    elif st == "review":
        label = "A transcript from %s to review" % dev
        stage = "%s · %s · Whisper done %s; %s waits for it." % (
            what, lang, time.strftime("%H:%M", time.localtime(rec.get("review_at") or j.get("at") or 0)), dev)
        act = [{"label": "Review it", "href": "/__jobs/review/%s" % j["id"], "primary": True}]
        waits = "person"
    elif st == "recording":
        p = j.get("progress") or [0, None]
        label = "Recording %s for %s" % (what, dev)
        stage = ("by itself, silent · " if not rec.get("hand_why") and rec.get("tried_auto") is not False
                 else "") + _clock(p[0]) + (" of " + _clock(p[1]) if p and len(p) > 1 and p[1] else "")
        if not rec.get("hand"):
            act = [{"label": "Stop", "post": "/__jobs/stop", "id": j["id"]}]
    else:
        label = "%s, for %s" % (j["title"], dev)
        stage = j.get("say")
    e = entry("job-%s" % j["id"], "job", label, j["at"], stage=stage, page=None)
    if act:
        e["act"] = act
    if waits:
        e["waits"] = waits
    p = j.get("progress")
    if st == "recording" and p and len(p) > 1 and p[1]:
        e.update(done=int(p[0] or 0), total=int(p[1]), unit="items")
    return e
