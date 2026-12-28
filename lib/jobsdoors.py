#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The doors of the jobs a device sends (a0.7.1, lane 4B; docs/app-ui.md "The jobs a device sends (4B)").

serve.py hands every /__jobs/... request here (`handle(h, method, path)`), so the hot file carries one line.

ON THE DEVICE (the asker, a Parseh that only calls):
    GET  /__jobs/state?id=          the job as its card follows it (+ "now", for "last heard …")
    POST /__jobs/cancel {id}        taken back
    GET  /__jobs/who?kind=&lang=&model=   the paired computers for the send sheet: can, why not, how (recorder,
                                    models, aligners), last heard; and the review choice last made here
    POST /__jobs/send {kind, args, title, to, meta, film}   a transcript asked (record-transcribe, transcribe)
    GET  /__jobs/list               every job asked here (Settings → Jobs), newest first
    GET  /__jobs/latest?kind=&page= the newest job of a kind on the thing a page shows (a book, a document)
    GET  /__jobs/transcript?id=     a transcript come back -> its text, the word times held for the add flow
    GET  /__jobs/news   POST /__jobs/news/seen {ids}   the ends to announce (the app posts them)
    POST /__jobs/remove {id}        an ended job off the list
    POST /__jobs/prefs {review}     the review choice remembered (decision 1)

ON THE COMPUTER (the taker), the two things a person there may have to do:
    GET  /__jobs/record/<id>[?auto=1]   the recorder page (1E's headless take, or "Record it now")
    POST /__jobs/recording/begin|end {id, reason, marks}; POST /__jobs/recording?id=&offset=&at=&of= (the sound)
    POST /__jobs/stop {id}          the automatic recording handed to a person
    POST /__jobs/decline {id}       "Not this one"
    GET  /__jobs/review/<id>        the review: the add page's own review on that result (fix B), else a text field;
                                    GET .../text; POST /__jobs/review/done {id, text, words}

ON EITHER (a0.7.1 fix B):
    POST /__jobs/draw {markdown, look | send_to, job_meta, title}   the drawings of a text not saved anywhere (the
                                    editor's buffer, an exercise's form) that this Parseh cannot make, drawn by a
                                    paired computer: {look} -> {send, missing}; with send_to 202 and the job
"""
import contextlib
import html
import io
import json
import math
import os
import re
import secrets
import struct
import time
import wave

LIB = os.path.dirname(os.path.abspath(__file__))
JID = re.compile(r"^[A-Za-z0-9]{1,40}$")
FAKE_SECONDS = None     # a test's seam (PARSEH_JOBREC_FAKE=<seconds>): the recorder plays a tone, not YouTube


def _fake():
    v = FAKE_SECONDS if FAKE_SECONDS is not None else os.environ.get("PARSEH_JOBREC_FAKE")
    with contextlib.suppress(TypeError, ValueError):
        return float(v) if v else None
    return None


def _sj():
    import syncjobs
    return syncjobs


def _body(h):
    try:
        b = h._json_body()
    except ValueError:
        return None
    return b if isinstance(b, dict) else None


def _q(h, k, d=""):
    return (h.query.get(k) or [d])[0]


# ------------------------------------------------------------------ prefs of the device (the review choice)
def _prefs_path():
    import synclog
    return os.path.join(synclog.home(), "jobs-prefs.json")


def prefs():
    try:
        with open(_prefs_path(), encoding="utf-8") as fh:
            p = json.load(fh)
    except (OSError, ValueError):
        p = {}
    return p if isinstance(p, dict) else {}


def set_prefs(**kw):
    p = prefs()
    p.update({k: v for k, v in kw.items() if v is not None})
    os.makedirs(os.path.dirname(_prefs_path()), exist_ok=True)
    tmp = _prefs_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(p, fh)
    os.replace(tmp, _prefs_path())
    return p


# ------------------------------------------------------------------ the partners for a send sheet
def who(kind, args):
    """[{"id", "name", "can", "why", "heard", "caps": {...}}] -- the paired computers, those that
    can first, the most recently heard first among them."""
    sj = _sj()
    out = []
    heard = {}
    with contextlib.suppress(Exception):
        import syncpeer
        for p in syncpeer.partners():
            if isinstance(p, dict) and p.get("id"):
                heard[p["id"]] = p.get("last_seen")
    if kind == "latex-draw" and not args.get("blocks"):
        # the sheet does not know the page's drawings: a computer with any TeX compiler is offered (the job
        # itself names the compilers, and a computer without the right one refuses the offer in words)
        args = dict(args, blocks=[{"compiler": c} for c in ("xelatex", "lualatex", "pdflatex")])
    for p in sj.who_can(kind, args):
        caps = sj.capabilities(p["id"]) if p.get("can") is not None else {}
        why = ""
        if p.get("can") is False:
            if not caps.get("accepts"):
                why = "it does not accept jobs (its Settings → Devices)"
            elif kind in ("transcribe", "record-transcribe") and not caps.get("whisper"):
                why = "it has no speech to text installed"
            elif kind in ("transcribe", "record-transcribe"):
                why = "it has no Whisper model %s" % (args.get("model") or "")
            elif kind in ("doc-build", "latex-draw", "book-build"):
                why = "it has no LaTeX for this"
            else:
                why = "it cannot do this job"
        out.append({"id": p["id"], "name": p["name"], "can": p["can"], "why": why,
                    "reachable": p.get("reachable"), "heard": heard.get(p["id"]),
                    "caps": {k: caps.get(k) for k in ("recorder", "whisper", "aligners", "gpu", "latex",
                                                      "compilers", "known")}})
    out.sort(key=lambda p: (p["can"] is not True, p.get("reachable") is False, -(p.get("heard") or 0)))
    return out


# ------------------------------------------------------------------ asking a transcript
def _film_ok(path):
    """A film the add flow copied in (youtube/lib/filmdoor.py's staging) -> its real path, else None."""
    try:
        import filmkind
        import ytpages
        top = os.path.realpath(filmkind.staging(ytpages.VIDEOS))
    except Exception:                                 # noqa: BLE001
        return None
    real = os.path.realpath(path or "")
    if real.startswith(top + os.sep) and os.path.isfile(real):
        return real
    return None


def send(body):
    sj = _sj()
    kind = body.get("kind")
    if kind not in ("record-transcribe", "transcribe"):
        return {"ok": False, "error": "not a job this door sends"}, 400
    a = body.get("args") if isinstance(body.get("args"), dict) else {}
    args = {k: a[k] for k in ("url", "lang", "variety", "model") if isinstance(a.get(k), str) and a[k]}
    args["review"] = bool(a.get("review"))
    args["exact"] = a.get("exact") is not False
    inputs = None
    if kind == "record-transcribe":
        vid = sj._yt_id(args.get("url") or "")
        if not vid:
            return {"ok": False, "error": "That is not a YouTube address."}, 400
        args["id"] = vid
        title = "The transcript of youtu.be/%s" % vid
    else:
        film = _film_ok(body.get("film"))
        if not film:
            return {"ok": False, "error": "The film is not on this device any more."}, 400
        ext = os.path.splitext(film)[1].lower() or ".mp4"
        inputs = {"film" + ext: film}
        args["source"] = {"kind": "film"}
        args["film_name"] = os.path.basename(film)
        args["film_size"] = os.path.getsize(film)
        title = "The transcript of %s" % args["film_name"]
    if not args.get("lang"):
        return {"ok": False, "error": "The video's language is not chosen."}, 400
    import synclog
    deliver = os.path.join(synclog.home(), "jobs-back", secrets.token_hex(8))
    os.makedirs(deliver, exist_ok=True)
    to = body.get("to") if isinstance(body.get("to"), str) else None
    rec = sj.ask(kind, args, str(body.get("title") or title)[:200], prefer=to, inputs=inputs, deliver=deliver,
                 meta=body.get("meta"))
    if inputs:
        # a0.7.5 (P4.2): THE FILM IS PINNED BY ITS JOB until the job ends (youtube/lib/filmkind.py sweep leaves it);
        # then it stays for the video being added to the shelf, or goes when it was sent only for its words
        _pin(film, rec["id"], "words" if body.get("film_for") == "words" else "shelf")
    set_prefs(review=args["review"])
    return {"ok": True, "job": sj.view(rec["id"])}, 202


PIN = ".job.json"


def _pin(film, jid, why):
    p = os.path.join(os.path.dirname(film), PIN)
    with open(p + ".tmp", "w", encoding="utf-8") as fh:
        json.dump({"job": jid, "for": why, "film": os.path.basename(film)}, fh)
    os.replace(p + ".tmp", p)


def film_job_ended(rec):
    """A job asked here ended (lib/syncjobs.py ON_ENDED): the staged film it pinned is let go -- kept for the video
    being added (its staging age counts from now), or deleted when it was sent only for its words."""
    for f in (rec.get("inputs") or {}).values():
        path = f.get("path")
        if not path or not _film_ok(path):
            continue
        pin = os.path.join(os.path.dirname(path), PIN)
        try:
            with open(pin, encoding="utf-8") as fh:
                said = json.load(fh)
        except (OSError, ValueError):
            continue
        if said.get("job") != rec.get("id"):
            continue
        if said.get("for") == "words":
            import filmkind
            import ytpages
            filmkind.release(path, ytpages.VIDEOS)
            with contextlib.suppress(OSError):
                os.unlink(pin)
            with contextlib.suppress(OSError):
                os.rmdir(os.path.dirname(path))
        else:
            with contextlib.suppress(OSError):
                os.unlink(pin)
            with contextlib.suppress(OSError):
                os.utime(path)


def transcript(jid):
    """A transcript that came back -> {"text", "words": {"token", "count"}, "lines", "model", "reviewed"}."""
    sj = _sj()
    with sj._LOCK:
        rec = sj._doc()["asked"].get(jid)
        rec = dict(rec) if rec else None
    if rec is None or rec["state"] != "done" or not rec.get("deliver"):
        return None
    import sttjobs
    try:
        with open(os.path.join(rec["deliver"], sttjobs.LENT_FILE), encoding="utf-8") as fh:
            record = json.load(fh)
    except (OSError, ValueError):
        return None
    job = record.get("job") or {}
    text = job.get("text") or ""
    words = {"token": None, "count": 0}
    timings = record.get("timings")
    if isinstance(timings, dict) and (not record.get("reviewed") or record.get("timings_kept")):
        # THE WORD TIMES, held here under a token of this device's (as lib/sttjobs.py _adopt holds a lent
        # transcription's): the add flow names it, and the video made from this very text takes them in
        # (wordtimes.adopt checks the text is the one they were made for: a review carries them to its text, fix B)
        try:
            import wordtimes
            token = secrets.token_urlsafe(12)
            other = job.get("id") or ""
            if isinstance(other, str) and re.match(r"^[A-Za-z0-9_-]{16}$", other):
                timings = json.loads(json.dumps(timings, ensure_ascii=False).replace(other, token))
            timings["job"] = token
            wordtimes.hold(token, timings)
            words = {"token": token, "count": len(timings.get("atoms") or timings.get("words") or [])}
        except Exception as e:                        # noqa: BLE001 -- never the transcript
            words = {"token": None, "count": 0, "why": str(e)[:200]}
    lines = sum(1 for ln in text.splitlines() if ln.strip() and not re.match(r"^\s*(\d+:)?\d+:\d\d", ln))
    return {"ok": True, "text": text, "words": words, "lines": lines, "reviewed": bool(record.get("reviewed")),
            "model": (job.get("whisper_source") or {}).get("model") if isinstance(job.get("whisper_source"), dict)
            else (rec.get("args") or {}).get("model"), "by": rec.get("taken_by_name")}


# ------------------------------------------------------------------ the thing a page shows -> its unit
def unit_of_page(page):
    """A book's reader or a studio document's page -> (kind, unit id, folder) or (None, None, None)."""
    sj = _sj()
    page = (page or "").split("?")[0]
    m = re.match(r"^/books/(.+?)/reader/", page)
    if m:
        with contextlib.suppress(Exception):
            import books
            d = os.path.join(books.BOOKS_DIR, *m.group(1).split("/"))
            u = sj.book_unit(d)
            if u:
                return "book", u, d
    m = re.match(r"^/studio/doc/([a-z0-9\-]+)", page)
    if m:
        with contextlib.suppress(Exception):
            import sys
            store = sys.modules["store"]      # the studio's store (markdown/app/store.py), loaded by serve.py
            import syncbuilds
            d = str(store.doc_dir(m.group(1)))
            u = syncbuilds.unit_of_dir(d)
            if u is not None:
                return "doc", u.id, d
    return None, None, None


def pdf_here(kind, folder, page=""):
    """The PDF this thing has here -> {"name", "size", "at", "url"} or None."""
    if not folder or not os.path.isdir(folder):
        return None
    page = (page or "").split("?")[0]
    if kind == "doc":
        p = os.path.join(folder, "build", "main.pdf")
        m = re.match(r"^/studio/doc/([a-z0-9\-]+)", page)
        found = [(p, "/studio/pdf/%s" % m.group(1) if m else None)] if os.path.isfile(p) else []
    else:
        base = re.sub(r"reader/.*$", "", page)
        names = [os.path.basename(folder) + ".pdf", "main.pdf"]
        names += sorted(n for n in os.listdir(folder) if n.lower().endswith(".pdf"))
        found = [(os.path.join(folder, n), base + n) for n in names if os.path.isfile(os.path.join(folder, n))]
    if not found:
        return None
    path, url = found[0]
    st = os.stat(path)
    return {"name": os.path.basename(path), "size": st.st_size, "at": st.st_mtime, "url": url}


# ------------------------------------------------------------------ the test's tone (the recorder's stand-in)
def tone_wav(seconds):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        n = int(seconds * 16000)
        w.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(2 * math.pi * 440 * i / 16000)))
                               for i in range(n)))
    return buf.getvalue()


# ------------------------------------------------------------------ the two pages of the computer
PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>%(title)s</title>
<link rel="stylesheet" href="/lib/parseh.css"><script src="/lib/parseh.js"></script>
<style>
main.jb{max-width:52rem;margin:0 auto;padding:1.2rem 1rem 7rem}
.jb h1{font-size:1.35rem;margin:.2rem 0 .4rem}.jb .jb-dim{color:var(--dim,#666)}
.jb-frame{position:relative;width:100%%;max-width:40rem;aspect-ratio:16/9;background:#000;margin:.8rem 0}
.jb-frame>*{position:absolute;inset:0;width:100%%;height:100%%}
.jb-row{display:flex;flex-wrap:wrap;gap:.6rem;align-items:center;margin:.6rem 0}
.jb button{font:inherit;min-height:44px;padding:.4rem 1rem;border-radius:.45rem;border:1px solid var(--rule,#bbb);
  background:transparent;color:inherit;cursor:pointer}
.jb button.jb-go{background:var(--accent,#be3455);border-color:var(--accent,#be3455);color:var(--accent-fg,#fff)}
.jb-say{font-weight:600;margin:.4rem 0}.jb-bad{color:var(--danger,#b00020)}
.jb textarea{width:100%%;min-height:55vh;font:15px/1.5 ui-monospace,monospace;padding:.6rem;box-sizing:border-box;
  border:1px solid var(--rule,#bbb);border-radius:.4rem;background:var(--card,#fff);color:inherit}
.jb-bar{position:fixed;left:0;right:0;bottom:0;background:var(--card,#fff);border-top:2px solid #c98a00;
  padding:.7rem 1rem;display:flex;flex-wrap:wrap;gap:.6rem;align-items:center;z-index:56}
.jb-bar .jb-grow{flex:1 1 18rem}
</style></head><body><main class="jb">%(body)s</main>%(script)s</body></html>"""


def record_page(jid, auto):
    sj = _sj()
    rec = sj.doing(jid)
    if rec is None or rec.get("kind") != "record-transcribe":
        return None
    a = rec.get("args") or {}
    dev = rec.get("asked_by_name") or "the device"
    fake = _fake()
    body = ("<h1>Record a YouTube video for %s</h1>"
            "<p class='jb-dim'>%s · %s. The recording takes as long as the video; leave this tab playing. "
            "The sound is transcribed here by Whisper, then sent back to %s.</p>"
            "<div class='jb-frame' id='frame'><div id='yt'></div></div>"
            "<div class='jb-row'><button type='button' class='jb-go' id='go'>Record it now</button>"
            "<button type='button' id='no'>Not this one</button></div>"
            "<p class='jb-say' id='say' role='status' aria-live='polite'></p>"
            % tuple(html.escape(x) for x in (dev, a.get("url") or "", a.get("lang") or "", dev)))
    cfg = {"id": jid, "vid": a.get("id") or "", "auto": bool(auto), "fake": fake, "device": dev}
    script = ("<script src='/youtube/lib/tabcapture.js'></script><script>window.JOBREC=%s;</script>"
              "<script>%s</script>" % (json.dumps(cfg), RECORD_JS))
    return PAGE % {"title": "Record it now", "body": body, "script": script}


RECORD_JS = r"""
(function () {
  var C = window.JOBREC, T = window.ParsehTabCapture, say = document.getElementById('say');
  var go = document.getElementById('go'), no = document.getElementById('no');
  function post(u, b, raw) {
    return fetch(u, {method: 'POST', credentials: 'same-origin', cache: 'no-store',
      headers: {'Content-Type': raw ? 'application/octet-stream' : 'application/json'},
      body: raw ? b : JSON.stringify(b || {})}).then(function (r) { return r.json(); });
  }
  function clock(s) { s = Math.max(0, Math.round(s || 0)); return Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2); }
  function fakePlayer(seconds) {
    // THE TEST'S STAND-IN FOR YOUTUBE'S PLAYER (PARSEH_JOBREC_FAKE): a tone from this server, played in the tab
    var a = new Audio('/__jobs/tone.wav?s=' + seconds); a.preload = 'auto';
    document.getElementById('yt').appendChild(a);
    var ended = false; a.onended = function () { ended = true; };
    var rate = 1, vol = 100, muted = false;
    return new Promise(function (ok) {
      a.oncanplaythrough = function () { ok({
        getDuration: function () { return a.duration || seconds; }, getCurrentTime: function () { return a.currentTime; },
        seekTo: function (t) { a.currentTime = t; }, playVideo: function () { a.play(); }, pauseVideo: function () { a.pause(); },
        getPlayerState: function () { return ended ? 0 : a.paused ? 2 : 1; },
        getPlaybackRate: function () { return rate; }, setPlaybackRate: function (r) { rate = r; a.playbackRate = r; },
        isMuted: function () { return muted; }, mute: function () { muted = true; a.muted = true; },
        unMute: function () { muted = false; a.muted = false; }, getVolume: function () { return vol; },
        setVolume: function (v) { vol = v; a.volume = v / 100; }}); };
      a.load();
    });
  }
  var player = null, marks = [], busy = false;
  var ready = (C.fake ? fakePlayer(C.fake) : T.embed(document.getElementById('yt'), C.vid, {
    onError: function (code, words) { say.textContent = words || ('YouTube error ' + code); say.className = 'jb-say jb-bad'; }
  })).then(function (p) { player = p; return p; });
  function start() {
    if (busy) return; busy = true; go.disabled = true; no.disabled = true;
    say.textContent = 'Starting…'; say.className = 'jb-say';
    ready.then(function () { return post('/__jobs/recording/begin', {id: C.id}); }).then(function () {
      var off = 0, chain = Promise.resolve(), at = 0, of = null;
      var r = T.record({player: player, wave: false, pcm: {chunkSeconds: 2}, keepShare: false, unmute: true,
        wakeLock: false, guardUnload: !C.auto,
        onProgress: function (s, d) { at = s; of = d; say.textContent = 'Recording · ' + clock(s) + ' of ' + clock(d); },
        onMark: function (frame, sec) { marks.push([frame, sec]); },
        onChunk: function (pcm) {
          var bytes = new Uint8Array(pcm.buffer, pcm.byteOffset, pcm.byteLength).slice();
          chain = chain.then(function () {
            return post('/__jobs/recording?id=' + C.id + '&offset=' + off + '&at=' + at + (of ? '&of=' + of : ''), bytes, true)
              .then(function (j) { if (j && j.have >= 0) off = j.have; });
          });
          return chain;
        }});
      return r.promise.then(function (res) {
        return chain.then(function () { return post('/__jobs/recording/end', {id: C.id, reason: res.reason, marks: marks, of: of}); })
          .then(function () { say.textContent = res.reason === 'ended' ? 'Recorded. Whisper transcribes it now; this tab may be closed.' : 'It stopped: ' + res.reason; });
      }, function (e) {
        return post('/__jobs/recording/end', {id: C.id, reason: (e && e.reason) || 'error', marks: marks}).then(function () {
          say.textContent = (e && e.message) || 'The recording failed.'; say.className = 'jb-say jb-bad';
          busy = false; go.disabled = false; no.disabled = false;
        });
      });
    }).catch(function (e) { say.textContent = String(e && e.message || e); say.className = 'jb-say jb-bad'; busy = false; go.disabled = false; no.disabled = false; });
  }
  go.addEventListener('click', start);
  no.addEventListener('click', function () {
    post('/__jobs/decline', {id: C.id}).then(function () { say.textContent = 'Given back: ' + C.device + ' is told nobody recorded it.'; go.disabled = no.disabled = true; });
  });
  if (C.auto) start();
})();
"""


# ------------------------------------------------------------------ the review, on the add page's own tools (fix B)
# "A transcript from <device> to review" opens THE ADD PAGE'S REVIEW on that result (docs/app-ui.md 4B): the finished
# transcript is put where the add page keeps a review to continue (lib/asrpending.py), under a token made from the
# job's id and marked `for_job` (so no "Continue pending transcription" card shows it), and the add page itself is
# served at /__jobs/review/<id>, with its draft kept apart from the person's own (REVIEW_HEAD) and a bar at its foot
# (REVIEW_TAIL): "For <device> … Done: send it to <device>".  The steps after the transcript are not shown.  Done sends
# the box's text and the word times the page kept as it was edited (the token's, youtube/lib/wordtimes.py).
def review_token(jid):
    import base64
    import hashlib
    return base64.urlsafe_b64encode(hashlib.sha256(("parseh-jobreview:" + jid).encode()).digest()).decode()[:16]


def review_pending(jid):
    """The job's transcript as a review the add page opens -> its token, or None (no evidence to review with: the
    plain text page)."""
    sj = _sj()
    rec = sj.doing(jid)
    if not rec or rec.get("stage") != "review" or not rec.get("review_file"):
        return None
    try:
        import asrpending
    except ImportError:
        return None
    token = review_token(jid)
    with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
        if asrpending.path(token).is_file() and asrpending.load(token).get("for_job") == jid:
            return token
    try:
        with open(rec["review_file"], encoding="utf-8") as fh:
            record = json.load(fh)
    except (OSError, ValueError):
        return None
    job = dict(record.get("job") or {})
    if not job.get("review_evidence") or job.get("kind") not in ("film", "youtube") or not isinstance(job.get("text"), str):
        return None
    job["id"] = token
    out = {"format_version": asrpending.FORMAT, "job": job, "timings": record.get("timings"), "wave": None,
           "for_job": jid}
    p = asrpending.path(token)
    try:
        with asrpending.LOCK:
            p.parent.mkdir(parents=True, exist_ok=True)
            os.chmod(p.parent, 0o700)
            tmp = p.with_suffix(".json.tmp")
            with tmp.open("w", encoding="utf-8") as fh:
                os.chmod(tmp, 0o600)
                json.dump(out, fh, ensure_ascii=False)
            os.replace(tmp, p)
        asrpending.load(token)
    except (OSError, ValueError, KeyError, TypeError):
        with contextlib.suppress(Exception):
            asrpending.remove(token)
        return None
    return token


def review_forget(jid):
    """The review's own copies, once the job ended or was sent: the pending review, its word times, its job here."""
    token = review_token(jid)
    with contextlib.suppress(Exception):
        import asrpending
        asrpending.remove(token)
    with contextlib.suppress(Exception):
        import wordtimes
        wordtimes.drop(token)
    with contextlib.suppress(Exception):
        import sttjobs
        with sttjobs.LOCK:
            sttjobs.JOBS.pop(token, None)


def to_review():
    """The transcripts waiting here for a review (the videos library's dashed cards), newest first; the copies of
    reviews whose job is gone are taken away on the way."""
    sj = _sj()
    with sj._LOCK:
        # a review sent ("Done") is not waiting any more, even before the job's thread has taken it on
        rows = [dict(r) for r in sj._doc()["doing"].values() if r.get("stage") == "review" and r.get("review_file")
                and not r.get("reviewed_text")]
    out = []
    for r in rows:
        a = r.get("args") or {}
        out.append({"id": r["id"], "device": r.get("asked_by_name") or r.get("asked_by") or "a device",
                    "what": (a.get("url") or "").replace("https://", "") or a.get("film_name") or r.get("title") or "",
                    "lang": a.get("lang") or "", "at": r.get("review_at") or r.get("at") or 0})
    with contextlib.suppress(Exception):
        import asrpending
        live = {review_token(r["id"]) for r in out}
        for f in asrpending.folder().glob("*.json"):
            if f.stem in live:
                continue
            with contextlib.suppress(Exception):
                if json.loads(f.read_text(encoding="utf-8")).get("for_job"):
                    asrpending.remove(f.stem)
    return sorted(out, key=lambda r: -float(r["at"] or 0))


REVIEW_HEAD = r"""<script>
(function () {
  /* THE ADD PAGE AS A DEVICE'S REVIEW (lib/jobsdoors.py): its draft and its speech block's state are kept apart from
     the person's own add page, under this job's name; the review opens by the add page's own ?pending= */
  var C = window.JOBREV = %(conf)s;
  var P = Storage.prototype, g = P.getItem, s = P.setItem, r = P.removeItem, ns = 'parseh-jobreview-' + C.id + ':';
  var own = {yt_add_draft: 1, yt_add_stt_state: 1};
  function k(x) { return own[x] ? ns + x : x; }
  P.getItem = function (x) { return g.call(this, k(x)); };
  P.setItem = function (x, v) { return s.call(this, k(x), v); };
  P.removeItem = function (x) { return r.call(this, k(x)); };
  var used = false;
  try { used = !!g.call(localStorage, ns + 'used'); } catch (e) {}
  try {
    var u = new URL(location.href);
    if (used) u.searchParams.delete('pending'); else u.searchParams.set('pending', C.token);
    history.replaceState(null, '', u);
  } catch (e) {}
})();
</script>
<style>
#q2lab,#q2,#nopath,#step-llm-3,#step-llm-4,#step-empty-3,.stt-pending-list,#stt_continue_pending{display:none!important}
body{padding-bottom:7rem}
.jb-bar{position:fixed;left:0;right:0;bottom:0;background:var(--card,#fff);border-top:2px solid #c98a00;
  padding:.7rem 1rem;display:flex;flex-wrap:wrap;gap:.6rem;align-items:center;z-index:56;font:15px/1.4 system-ui,sans-serif}
.jb-bar .jb-grow{flex:1 1 18rem}
.jb-bar button{font:inherit;min-height:44px;padding:.4rem 1rem;border-radius:.45rem;border:1px solid var(--rule,#bbb);
  background:transparent;color:inherit;cursor:pointer}
.jb-bar button.jb-go{background:var(--accent,#be3455);border-color:var(--accent,#be3455);color:var(--accent-fg,#fff)}
.jb-bar .jb-say{flex:1 0 100%%;margin:0;font-weight:600}.jb-bar .jb-bad{color:var(--danger,#b00020)}
</style>
"""

REVIEW_TAIL = r"""<div class="jb-bar" id="jb-bar"><span class="jb-grow" id="jb-for"></span>
<button type="button" id="later">Leave it for later</button><button type="button" class="jb-go" id="done"></button>
<p class="jb-say" id="say" role="status" aria-live="polite"></p></div>
<script>
(function () {
  var C = window.JOBREV, ns = 'parseh-jobreview-' + C.id + ':';
  var box = document.getElementById('transcript'), say = document.getElementById('say');
  var h1 = document.querySelector('h1'); if (h1) h1.textContent = 'A transcript from ' + C.device + ' to review';
  document.title = 'Review: a transcript from ' + C.device;
  var f = document.getElementById('jb-for');
  f.innerHTML = '<b></b> · <span></span> · the transcript comes back to it when you are done; it is not added here.';
  f.firstChild.textContent = 'For ' + C.device; f.children[1].textContent = C.what + (C.lang ? ' · ' + C.lang : '');
  var done = document.getElementById('done'); done.textContent = 'Done: send it to ' + C.device;
  // once Whisper's transcript is in the box (Use), a reload finds the box, not the review again
  setInterval(function () { if (box && box.value.trim()) { try { localStorage.setItem(ns + 'used', '1'); } catch (e) {} } }, 500);
  document.getElementById('later').addEventListener('click', function () { location.href = '/'; });
  done.addEventListener('click', function () {
    var text = box ? box.value : '';
    if (!text.trim()) {
      say.textContent = 'The box is empty: choose “Use this transcript” in the review above first.'; say.className = 'jb-say jb-bad'; return;
    }
    done.disabled = true;
    fetch('/__jobs/review/done', {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({id: C.id, text: text, words: C.token})}).then(function (r) { return r.json(); }).then(function (j) {
      if (!j.ok) { say.textContent = j.error; say.className = 'jb-say jb-bad'; done.disabled = false; return; }
      try { Object.keys(localStorage).forEach(function (k) { if (k.indexOf(ns) === 0) localStorage.removeItem(k.slice(0)); }); } catch (e) {}
      say.textContent = 'Sent: ' + C.device + ' receives it when it next calls.'; say.className = 'jb-say';
      if (box) box.readOnly = true;
    }, function () { done.disabled = false; say.textContent = 'Parseh cannot be reached.'; say.className = 'jb-say jb-bad'; });
  });
})();
</script>
"""


def review_add_page(jid):
    """The add page, as the review of a transcript from a device -> html, or None (the plain page then)."""
    sj = _sj()
    got = sj.review_text(jid)
    token = review_pending(jid) if got else None
    if token is None:
        return None
    try:
        import ytpages
        page = ytpages.add_page()
    except Exception:                                   # noqa: BLE001 -- the plain page then
        return None
    what = got["url"].replace("https://", "") or got.get("film") or got["title"]
    conf = json.dumps({"id": jid, "token": token, "device": got["device"] or "the device", "what": what,
                       "lang": got["lang"]}).replace("</", "<\\/")
    head = REVIEW_HEAD % {"conf": conf}
    at = page.find("<script")
    page = page[:at] + head + page[at:] if at >= 0 else head + page
    end = page.rfind("</body>")
    return page[:end] + REVIEW_TAIL + page[end:] if end >= 0 else page + REVIEW_TAIL


def review_page(jid):
    page = review_add_page(jid)
    if page is not None:
        return page
    sj = _sj()
    got = sj.review_text(jid)
    if got is None:
        return None
    dev = got["device"]
    what = got["url"].replace("https://", "") or got.get("film") or got["title"]
    body = ("<h1>A transcript from %s to review</h1>"
            "<p class='jb-dim'>%s · %s. Listen to it where it plays and correct the lines; the times stay as "
            "Whisper wrote them.</p>"
            "<textarea id='text' dir='auto' spellcheck='false' aria-label='The transcript'></textarea>"
            "<p class='jb-say' id='say' role='status' aria-live='polite'></p>"
            "<div class='jb-bar'><span class='jb-grow'><b>For %s</b> · %s · the transcript comes back to it when you "
            "are done; it is not added here.</span><button type='button' id='later'>Leave it for later</button>"
            "<button type='button' class='jb-go' id='done'>Done: send it to %s</button></div>"
            % tuple(html.escape(x) for x in (dev, what, got["lang"], dev, what, dev)))
    script = "<script>window.JOBREV=%s;</script><script>%s</script>" % (
        json.dumps({"id": jid, "text": got["text"], "device": dev}), REVIEW_JS)
    return PAGE % {"title": "Review the transcript", "body": body, "script": script}


REVIEW_JS = r"""
(function () {
  var C = window.JOBREV, t = document.getElementById('text'), say = document.getElementById('say');
  var KEY = 'parseh-jobreview-' + C.id;
  var kept = null; try { kept = localStorage.getItem(KEY); } catch (e) {}
  t.value = kept != null ? kept : C.text;
  t.addEventListener('input', function () { try { localStorage.setItem(KEY, t.value); } catch (e) {} });
  document.getElementById('later').addEventListener('click', function () { location.href = '/'; });
  document.getElementById('done').addEventListener('click', function () {
    var b = this; b.disabled = true;
    fetch('/__jobs/review/done', {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({id: C.id, text: t.value})}).then(function (r) { return r.json(); }).then(function (j) {
      if (!j.ok) { say.textContent = j.error; say.className = 'jb-say jb-bad'; b.disabled = false; return; }
      try { localStorage.removeItem(KEY); } catch (e) {}
      say.textContent = 'Sent: ' + C.device + ' receives it when it next calls.';
      t.readOnly = true;
    }, function () { b.disabled = false; say.textContent = 'Parseh cannot be reached.'; });
  });
})();
"""


# ------------------------------------------------------------------ the drawings of a text not saved (fix B)
def undrawable(markdown):
    """The drawings of `markdown` this Parseh cannot make (it lacks the theme's compiler) and that no computer made
    yet -> [{"tex", "theme", "inline", "ck", "compiler"}], one per content key (the studio's own _undrawable)."""
    import htmlgen
    import latexdraw
    import latexthemes
    out = {}
    for tex, theme, inline in htmlgen.latex_wanted(markdown):
        p = latexdraw.plan(tex, theme, inline=inline)
        if p.get("ok") or p.get("kind") != "compiler":
            continue
        resolved = latexthemes.resolve(theme)
        if resolved is None:
            continue
        ck = latexdraw.content_key(tex, resolved, inline)
        out.setdefault(ck, {"tex": tex, "theme": theme or None, "inline": bool(inline), "ck": ck,
                            "compiler": resolved["compiler"]})
    return list(out.values())


def draw(h, body):
    """POST /__jobs/draw: the drawings of a text the page holds (the editor's buffer, the exercise form's card),
    drawn on a paired computer as one latex-draw job.  The drawings come back filed by their content, so the page's
    next preview shows them.  Nothing is compiled here."""
    sj = _sj()
    md = body.get("markdown")
    if not isinstance(md, str) or len(md) > (4 << 20):
        return h.send_json({"ok": False, "error": "send the text as `markdown`"}, 400)
    try:
        missing = undrawable(md)
    except Exception as e:                              # noqa: BLE001 -- said, never a 500
        return h.send_json({"ok": False, "error": "the text could not be read: %s" % e}, 400)
    on = bool(sj.switches().get("send"))
    if body.get("look"):
        return h.send_json({"ok": True, "send": on, "missing": len(missing)})
    if not missing:
        return h.send_json({"ok": True, "missing": 0})
    if not on:
        return h.send_json({"ok": False, "error": "These drawings cannot be made here, and sending work to a paired "
                            "computer is off (Settings → Devices)."}, 409)
    args = {"blocks": missing}
    can, why = sj.can_here("latex-draw", args)
    if can:
        return h.send_json({"ok": True, "missing": 0})
    n = len(missing)
    why = "%s: %s." % ("This drawing cannot be made here" if n == 1 else "These %d drawings cannot be made here" % n, why)
    title = str(body.get("title") or "a text")[:200]
    return h._lend("latex-draw", args, why, "Draw the LaTeX of “%s”" % title, None, body)


# ------------------------------------------------------------------ the dispatch
def handle(h, method, path):
    sj = _sj()
    if path == "/__jobs/state":
        if method != "GET":
            return h._method_not_allowed()
        got = sj.view(_q(h, "id"))
        if got is None:
            return h.send_json({"ok": False, "error": "no such job here"}, 404)
        return h.send_json(dict(got, ok=True, now=time.time()))
    if path == "/__jobs/list" and method == "GET":
        mine = [j for j in sj.jobs() if j["mine"] and not j.get("hidden")]
        return h.send_json({"ok": True, "jobs": mine, "now": time.time()})
    if path == "/__jobs/who" and method == "GET":
        args = {k: _q(h, k) for k in ("lang", "model", "what") if _q(h, k)}
        return h.send_json({"ok": True, "partners": who(_q(h, "kind"), args), "now": time.time(),
                            "review": bool(prefs().get("review"))})
    if path == "/__jobs/where":
        # WHERE A HEAVY JOB RUNS (a0.8.8, lib/jobplace.py): the choices for one kind, drawn by lib/jobs.js before the press
        if method != "POST":
            return h._method_not_allowed()
        body = _body(h) or {}
        import jobplace
        import network
        try:
            if body.get("keep"):            # a choice made on the page alone: the person's last, kept
                names = {p["id"]: p.get("name") or "" for p in sj._partners()}
                if body["keep"] == jobplace.HERE or body["keep"] in names:
                    jobplace.keep(str(body.get("kind") or ""), body["keep"], names.get(body["keep"], ""))
                return h.send_json({"ok": True})
            got = jobplace.places(str(body.get("kind") or ""), body.get("args"), h._where() != network.SELF)
        except ValueError as e:
            return h.send_json({"ok": False, "error": str(e)}, 400)
        return h.send_json(dict(got, ok=True))
    if path == "/__jobs/latest" and method == "GET":
        kind, unit, folder = unit_of_page(_q(h, "page"))
        job = sj.latest_for(_q(h, "kind"), unit) if unit else None
        return h.send_json({"ok": True, "unit": unit, "job": job, "pdf": pdf_here(kind, folder, _q(h, "page")),
                            "now": time.time()})
    if path == "/__jobs/transcript" and method == "GET":
        got = transcript(_q(h, "id"))
        if got is None:
            return h.send_json({"ok": False, "error": "no transcript has come back for this job"}, 404)
        return h.send_json(got)
    if path == "/__jobs/news" and method == "GET":
        return h.send_json({"ok": True, "news": sj.news()})
    if path == "/__jobs/tone.wav" and method == "GET" and _fake():
        data = tone_wav(min(60.0, float(_q(h, "s", "3") or 3)))
        h.send_response(200)
        h.send_header("Content-Type", "audio/wav")
        h.send_header("Content-Length", str(len(data)))
        h.end_headers()
        h.wfile.write(data)
        return None
    m = re.match(r"^/__jobs/(record|review)/([A-Za-z0-9]{1,40})(/text)?$", path)
    if m and method == "GET":
        if m.group(1) == "record":
            page = record_page(m.group(2), _q(h, "auto") == "1")
        elif m.group(3):
            got = sj.review_text(m.group(2))
            return h.send_json(dict(got, ok=True) if got else {"ok": False, "error": "no such review"},
                               200 if got else 404)
        else:
            page = review_page(m.group(2))
        if page is None:
            return h.send_html("<!doctype html><meta charset=utf-8><title>Not here</title>"
                               "<p>This job is not waiting here any more.</p><p><a href='/'>Parseh</a></p>")
        return h.send_html(page)
    if method != "POST":
        return h._method_not_allowed()
    if path == "/__jobs/recording":
        jid = _q(h, "id")
        if not JID.match(jid) or sj.doing(jid) is None:
            return h.send_json({"ok": False, "error": "no such job here"}, 404)
        import jobsrecord
        try:
            off = int(_q(h, "offset", "0"))
            at = float(_q(h, "at")) if _q(h, "at") else None
            of = float(_q(h, "of")) if _q(h, "of") else None
        except ValueError:
            return h.send_json({"ok": False, "error": "bad request"}, 400)
        have = jobsrecord.piece(jid, off, h._raw or b"", at, of)
        return h.send_json({"ok": have >= 0, "have": have})
    body = _body(h)
    if body is None:
        return h.send_json({"ok": False, "error": "the body is not JSON"}, 400)
    jid = body.get("id") if isinstance(body.get("id"), str) and JID.match(body.get("id") or "") else None
    if path == "/__jobs/cancel":
        if not jid or sj.view(jid) is None:
            return h.send_json({"ok": False, "error": "no such job here"}, 404)
        return h.send_json(sj.cancel(jid))
    if path == "/__jobs/send":
        ans, code = send(body)
        return h.send_json(ans, code)
    if path == "/__jobs/news/seen":
        ids = [i for i in (body.get("ids") or []) if isinstance(i, str)]
        return h.send_json(sj.news_seen(ids))
    if path == "/__jobs/remove":
        return h.send_json(sj.remove(jid) if jid else {"ok": False, "error": "no such job"})
    if path == "/__jobs/prefs":
        return h.send_json({"ok": True, "prefs": set_prefs(review=bool(body.get("review")))})
    if path == "/__jobs/recording/begin":
        if not jid or sj.doing(jid) is None:
            return h.send_json({"ok": False, "error": "no such job here"}, 404)
        import jobsrecord
        jobsrecord.begin(jid)
        return h.send_json({"ok": True})
    if path == "/__jobs/recording/end":
        if not jid:
            return h.send_json({"ok": False, "error": "no such job"}, 404)
        import jobsrecord
        if body.get("of"):
            jobsrecord.progress(jid, of=body.get("of"))
        return h.send_json({"ok": jobsrecord.end(jid, body.get("reason"), body.get("marks"))})
    if path == "/__jobs/stop":
        return h.send_json(sj.hand_to_person(jid) if jid else {"ok": False})
    if path == "/__jobs/decline":
        return h.send_json(sj.decline(jid) if jid else {"ok": False})
    if path == "/__jobs/review/done":
        if not jid:
            return h.send_json({"ok": False})
        timings = None
        if isinstance(body.get("words"), str) and body["words"] == review_token(jid):
            with contextlib.suppress(Exception):
                import wordtimes
                timings = wordtimes.load(body["words"])
        got = sj.review_done(jid, body.get("text"), timings)
        if got.get("ok"):
            review_forget(jid)
        return h.send_json(got)
    if path == "/__jobs/draw":
        return draw(h, body)
    return h.send_json({"ok": False, "error": "no such door"}, 404)
