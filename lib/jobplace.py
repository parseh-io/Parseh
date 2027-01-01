#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""WHERE A HEAVY JOB RUNS, CHOSEN BY THE PERSON AND SAID (a0.8.8; docs/sync.md "Where a job runs").

One answer for every kind of job of lib/syncjobs.py, read by the one piece of page that draws it (lib/jobs.js
ParsehJobs.where) and by the doors that start the work (decide):

    places(kind, args, remote) -> {"kind", "send", "app", "here": {...} | None, "computers": [...], "chosen", "lost",
                                   "off"}: what POST /__jobs/where answers
    decide(kind, args, body)   -> ("here" | "send" | "ask" | "refused", why): what a door does with a press
    keep(kind, place)          the person's last choice of this kind; kept(kind) reads it

NOTHING IS DECIDED SILENTLY.  A press carries its place in `send_to`: "here", or a paired computer's id.  A press
that names none runs here only where no other computer could have done it; where one could, the door asks (409 with
the same choices) and the page draws them.

THE LAST CHOICE is this install's, one per kind, in config/sync/jobs-places.json: never synced, since "this computer"
means another one on each.  It is a start and no more: a remembered computer that does not answer, or no longer takes
the job, is said (`lost`) and nothing is chosen in its place.

WHAT EACH COMPUTER HAS (`has`) and HOW LONG IT TAKES (`time`) are what that computer said of itself: for glossing
its parts for the pair, by the names of the cards in Settings -> Reading help, and its own measured pace.  Where
nothing was measured there, that is what is said.

Standard library only."""
import contextlib
import json
import os
import threading
import time

HERE = "here"
FRESH = 10.0            # a partner's own account of itself older than this is asked again when a page draws the choice
PAGE_WORDS = 250        # "a page of a book", as the pair's card says the time (lib/glossladder.py)

# the parts of glossing by the names their cards have in Settings -> Reading help (lib/glossladder.js NAMES:
# tests/test_jobplace.py holds the two together)
PARTS = (("dictionary", "Dictionaries"), ("analyzer", "Word analyzer"), ("corpus", "Translated sentences"),
         ("translator", "Translator"), ("sentence", "Sentence model"), ("similar", "Second sentence model"),
         ("writing", "Writing model"))

OFF_LINK = "/settings/devices/#jobs"

_LOCK = threading.Lock()


def _sj():
    import syncjobs
    return syncjobs


def _app():
    with contextlib.suppress(Exception):
        import appmode
        return bool(appmode.on())
    return False


# ------------------------------------------------------------------ the last choice, per kind
def _path():
    import synclog
    return os.path.join(synclog.home(), "jobs-places.json")


def _read():
    try:
        with open(_path(), encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def kept(kind):
    """{"place": "here" | a computer's id, "name"} or None."""
    got = _read().get(kind)
    return got if isinstance(got, dict) and isinstance(got.get("place"), str) else None


def keep(kind, place, name=""):
    with _LOCK:
        d = _read()
        d[kind] = {"place": place, "name": name}
        p = _path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(d, fh, ensure_ascii=False, sort_keys=True)
        os.replace(p + ".tmp", p)


# ------------------------------------------------------------------ which computer made it, after
def mine():
    """This install's id ("" before it has one)."""
    with contextlib.suppress(Exception):
        import syncid
        return (syncid.identity(make=False) or {}).get("install") or ""
    return ""


def stamp():
    """What a record of something made here says of this computer: {"id", "name"}, or None before it has an id.  THE ID,
    since a computer can be renamed and two can carry one name; AND THE NAME IT HAD, since the record outlives the
    pairing.  A copy made for someone else (lib/bundle.py) carries neither."""
    me = mine()
    if not me:
        return None
    import syncid
    return {"id": me, "name": syncid.name()}


def on_said(made):
    """The computers that made something (stamp()s, or ids), by name: "Desk", "Desk and Mac" -- by the name the computer
    has now where it is this one or a paired one, by the name it had where it is paired no more; this one by its name
    too, since the page that says it may be open in another device's browser; "" where the record names none, or where
    this install is paired with nothing and made it itself (there is one computer, and nothing to say)."""
    had = {}
    for m in made:
        i, n = (m.get("id"), m.get("name")) if isinstance(m, dict) else (m, "")
        if isinstance(i, str) and i:
            had[i] = had.get(i) or (n if isinstance(n, str) else "")
    ids = list(had)
    if not ids:
        return ""
    names = {p["id"]: p.get("name") or p["id"][:8] for p in _sj()._partners()}
    if ids == [mine()] and not names:
        return ""
    import syncid
    names[mine()] = syncid.name()
    said = list(dict.fromkeys(names.get(i) or had[i] or "a computer no longer paired" for i in ids))
    return said[0] if len(said) == 1 else ", ".join(said[:-1]) + " and " + said[-1]


def for_viewer(say, remote):
    """A sentence that says "on this computer", as another device's browser must read it: by the computer's name."""
    import syncid
    return say.replace("on this computer", "on " + (syncid.name() or "the computer")) if remote and say else say


def here_said():
    """" on Desk" for the label of work that runs on this computer, in the list of tasks every page shows; "" where this
    install is paired with nothing."""
    with contextlib.suppress(Exception):
        name = on_said([mine()])
        return " on %s" % name if name else ""
    return ""


# ------------------------------------------------------------------ what a computer has, and how long it takes
def parts_said(levels):
    names = [w for n, w in PARTS if n in (levels or ())]
    return ", ".join(names)


def _pair_key(args):
    return "%s-%s" % (args.get("code") or "", args.get("gloss") or "en") + \
        (".%s" % args["variety"] if args.get("variety") else "")


def has(kind, args, caps):
    """What this computer has for the job, in a few words, where that changes the result or the time; "" else."""
    if kind == "gloss":
        return parts_said(_sj().gloss_levels(caps, args))
    if kind in ("transcribe", "record-transcribe"):
        out = []
        have = caps.get("whisper") or []
        if have:
            out.append("Whisper %s" % ", ".join(have))
        if args.get("lang") and args["lang"] in (caps.get("aligners") or []):
            out.append("exact word times")
        if caps.get("gpu"):
            out.append("a graphics card")
        return ", ".join(out)
    return ""


def lacks(kind, args, caps):
    """The dictionaries a computer that glosses could have for the pair and has not, in words (a0.8.11): "without the
    Persian dictionary in Persian"; "" where it has them, and where an older Parseh there does not say."""
    gone = caps.get("own_missing") if kind == "gloss" else None
    if not isinstance(gone, list):
        return ""
    import glossjob
    pair = dict.fromkeys(str(args.get(k) or d).split("-")[0].split(".")[0] for k, d in (("code", ""), ("gloss", "en")))
    names = [glossjob.own_name(c) for c in pair if c and c in gone]
    return "without " + " and ".join(names) if names else ""


def time_said(kind, args, caps, name):
    """How long, from the pace measured on that computer with what it has now; that nothing was measured, where that
    is so; "" for a kind that is never timed."""
    if kind != "gloss":
        return ""
    rate = (caps.get("gloss_pace") or {}).get(_pair_key(args))
    if not isinstance(rate, (int, float)) or rate <= 0:
        return "not timed yet on %s" % name
    import glossjob
    words = args.get("words")
    if isinstance(words, int) and not isinstance(words, bool) and words > 0:
        return "%s for %s" % (glossjob.duration(rate * words), "one word" if words == 1 else "these %s words" % format(words, ","))
    return "%s for a page of a book" % glossjob.duration(rate * PAGE_WORDS)


def gloss_paces():
    """{"fa-en": seconds a word, ...}: this computer's measured paces, those made with what is installed now
    (lib/glossjob.py keeps them by pair and parts): one of its capabilities, so a partner can say it."""
    out = {}
    with contextlib.suppress(Exception):
        import glossjob
        for sig in glossjob._pace_read():
            code, gloss, variety = (sig.split("|") + ["", "", ""])[:3]
            with contextlib.suppress(Exception):
                if code and gloss and glossjob._signature(code, gloss, variety or None) == sig:
                    got = glossjob.pace_kept(sig)
                    rate = got["s_per_word"]
                    per = glossjob.write_cost(code, gloss)
                    if per:                 # a writing model's own seconds a chunk, about four words (glossladder)
                        rate = max(rate, per / 4.0)
                    out[_pair_key({"code": code, "gloss": gloss, "variety": variety})] = rate
    return out


def why_not(kind, args, caps, name):
    """Why a paired computer that answered cannot take this job, in words that name it."""
    if not caps.get("accepts"):
        return "%s does not accept jobs: turn on \u201cAccept jobs from paired devices\u201d there, in Settings \u2192 " \
               "Devices" % name
    if kind in ("gloss", "choose"):
        return "%s has no dictionary for this pair" % name
    if kind == "translate":
        import languages
        return "%s has no translator for %s into %s that runs on it: Settings \u2192 Reading help there gets one" % (
            name, languages.get_or_default(args.get("from")).name, languages.gloss_or_default(args.get("to")).name)
    if kind in ("transcribe", "record-transcribe"):
        if not caps.get("whisper"):
            return "%s has no speech to text" % name
        return "%s has no Whisper model %s" % (name, args.get("model") or "")
    if kind == "word-align":
        return "%s has no aligner for this language" % name
    if kind in ("book-build", "doc-build", "latex-draw"):
        if kind == "book-build" and not caps.get("reader"):
            return "%s has no reading environment to build with" % name
        return "%s has no LaTeX for this" % name
    if kind == "estimate":
        return "%s lacks NumPy or ffmpeg" % name
    if kind == "gloss-count":
        return "%s has no sentences people translated for this pair" % name
    if kind == "review":
        return "%s has an older Parseh, which cannot do this" % name
    if kind == "narration-align":
        return "%s has an older Parseh, which cannot do this" % name
    return "%s cannot do this" % name


# ------------------------------------------------------------------ the choices
def _ask_again():
    """Each paired computer whose account of itself is older than FRESH asked for it now, all at once: a page that
    names what a computer has must not name what it had."""
    sj = _sj()
    old = [p["id"] for p in sj._partners()
           if p["id"] not in sj._CAPS or time.time() - sj._CAPS[p["id"]]["at"] > FRESH]

    def one(pid):
        with contextlib.suppress(Exception):
            sj._ask_caps(pid)
    if not sj.ASK_IN_BACKGROUND or len(old) < 2:
        for pid in old:
            one(pid)
        return
    ts = [threading.Thread(target=one, args=(pid,), daemon=True) for pid in old]
    for t in ts:
        t.start()
    for t in ts:
        t.join(timeout=6)


def rows(kind, args):
    """Every paired computer for this job: those that can first -> [{"id", "name", "can", "reachable", "why", "has",
    "lacks", "time"}]."""
    sj = _sj()
    if kind == "latex-draw" and not args.get("blocks"):
        args = dict(args, blocks=[{"compiler": c} for c in ("xelatex", "lualatex", "pdflatex")])
    out = []
    for p in sj.who_can(kind, args):
        caps = (sj._CAPS.get(p["id"]) or {}).get("caps") or {}
        name = p["name"]
        row = {"id": p["id"], "name": name, "can": p.get("can"), "reachable": p.get("reachable") is not False,
               "why": "", "has": "", "lacks": "", "time": ""}
        if p.get("can") is None:
            row["why"] = "%s does not answer just now, so what it can do is not known" % name
        elif not p["can"]:
            row["why"] = why_not(kind, args, caps, name)
        else:
            row["has"] = has(kind, args, dict(caps, gloss={sj._gloss_pair(args): p["levels"]})
                             if p.get("levels") else caps)
            row["lacks"] = lacks(kind, args, caps)
            row["time"] = time_said(kind, args, caps, name)
            if not row["reachable"]:
                row["why"] = "%s does not answer just now: a job sent there waits until it does" % name
        out.append(row)
    out.sort(key=lambda r: (r["can"] is not True, not r["reachable"], r["name"]))
    return out


def here(kind, args, remote=False):
    """This computer's own row, or None on a device in the app mode for what it never does itself."""
    import syncid
    sj = _sj()
    can, why = sj.can_here(kind, args)
    if not can and _app():
        return None
    name = syncid.name()
    caps = sj.capabilities()
    row = {"id": HERE, "name": name, "can": bool(can), "why": "" if can else why,
           # another device's browser shows this page: "this computer" would be the wrong one there
           "label": name if remote else "this %s" % ("device" if _app() else "computer"),
           "has": has(kind, args, caps) if can else "", "time": ""}
    if can:
        row["time"] = time_said(kind, args, caps, row["label"])
    return row


def places(kind, args, remote=False):
    sj = _sj()
    if kind not in sj.KINDS:
        raise ValueError("no such job: %s" % kind)
    args = args if isinstance(args, dict) else {}
    send = bool(sj.switches()["send"])
    mine = here(kind, args, remote)
    out = {"kind": kind, "send": send, "app": _app(), "here": mine, "computers": [], "chosen": None, "lost": "",
           "off": ""}
    pairs = sj._partners()
    if not send:
        # NO JOB LEAVES A COMPUTER WHOSE SWITCH IS OFF, and nobody is asked anything: only that it could
        if pairs:
            names = " or ".join(p.get("name") or p["id"][:8] for p in pairs)
            out["off"] = ("%s could be asked to do it, once sending jobs to paired computers is turned on here" % names)
            out["off_link"] = OFF_LINK
        out["chosen"] = HERE if mine and mine["can"] else None
        return out
    _ask_again()
    out["computers"] = rows(kind, args)
    out["chosen"], out["lost"] = _start(kind, mine, out["computers"])
    out["kept"] = bool(kept(kind))
    if kind in BEFORE and (args.get("what") or "pdf") == "pdf":
        _remember(kind, out)
    return out


# ------------------------------------------------------------------ the choice a page opens with (a0.8.8)
# A quiet choice in a bar at the head of a page (a book's reader, a studio document) was drawn when its answer came: the
# bar grew a row and the page's text went down 42 px under the reader's eyes.  So the last answer is kept here and goes
# WITH the page, in a cookie (serve.py send_header), and lib/jobs.js draws it as the page opens, not to be used until
# the fresh answer is there.  warm() has it ready before any page is opened: a pairing, the switch, a start.
BEFORE = {"book-build": {"what": "pdf"}, "doc-build": {}}
COOKIE = "parseh_where_"
COOKIE_MAX = 3000            # a browser takes 4,096 bytes for a cookie, its name and attributes included
WARM_AGAIN = 60.0            # a computer that did not answer is asked again no sooner
_WARM = {"for": None, "at": 0.0, "again": False}


def _before_path():
    return os.path.join(os.path.dirname(_path()), "jobs-before.json")


def _before():
    try:
        with open(_before_path(), encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _remember(kind, out):
    """The answer of places(), kept where some computer can do it, taken away where none can.  Never fails."""
    row = None
    if any(c.get("can") is True for c in out["computers"]):
        row = {"here": out["here"], "computers": out["computers"]}
    with contextlib.suppress(OSError), _LOCK:
        d = _before()
        if d.get(kind) == row:
            return
        d[kind] = row
        p = _before_path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "w", encoding="utf-8") as fh:
            json.dump({k: v for k, v in d.items() if v}, fh, ensure_ascii=False, sort_keys=True)
        os.replace(p + ".tmp", p)


def warm(now=None):
    """Asks the paired computers once after a start, a pairing, a computer that came back and the switch turned on
    (syncjobs' own thread; never a page's), and again where one of them did not answer."""
    sj = _sj()
    now = time.time() if now is None else now
    pairs = sj._partners() if sj.switches()["send"] else []
    key = sorted((p["id"], str(p.get("name")), p.get("reachable") is not False) for p in pairs)
    if key == _WARM["for"] and not (_WARM["again"] and now - _WARM["at"] > WARM_AGAIN):
        return
    _WARM.update({"for": key, "at": now, "again": False})
    if not pairs:
        return
    for kind, args in BEFORE.items():
        got = places(kind, args)
        _WARM["again"] = _WARM["again"] or any(c["can"] is None for c in got["computers"])


def opens_with(kind, remote=False):
    """What a page draws of this choice before it has asked -> {"here", "computers", "chosen", "lost"} or None.  Asks
    nobody.  A computer unpaired since, and the switch turned off, count at once; so does the last place chosen."""
    d = _before().get(kind)
    sj = _sj()
    if not d or not sj.switches()["send"]:
        return None
    paired = {p["id"] for p in sj._partners()}
    comps = [c for c in d.get("computers") or [] if c.get("id") in paired]
    if not any(c.get("can") is True for c in comps):
        return None
    mine = d.get("here")
    if mine:
        mine = dict(mine, label=mine["name"] if remote else "this %s" % ("device" if _app() else "computer"))
    chosen, lost = _start(kind, mine, comps)
    return {"here": mine, "computers": comps, "chosen": chosen, "lost": lost}


def cookies(has, remote=False):
    """The Set-Cookie values a page's answer carries, only where the browser holds something else.  `has(name)`: the
    value the browser sent, "" for none."""
    import urllib.parse
    out = []
    for kind in BEFORE:
        name, got = COOKIE + kind, None
        with contextlib.suppress(Exception):
            got = opens_with(kind, remote)
        value = urllib.parse.quote(json.dumps(got, ensure_ascii=False, separators=(",", ":")), safe="") if got else ""
        if len(value) > COOKIE_MAX:
            value = ""
        if value and value != has(name):
            out.append("%s=%s; Path=/; SameSite=Strict" % (name, value))
        elif not value and has(name):
            out.append("%s=; Path=/; SameSite=Strict; Max-Age=0" % name)
    return out


def _start(kind, mine, comps):
    """(the place the choice starts on or None, why the last one is not it)."""
    able = {c["id"]: c for c in comps}
    last = kept(kind)
    if last and last["place"] != HERE:
        c = able.get(last["place"])
        name = (c or {}).get("name") or last.get("name") or "a computer"
        if c is None:
            return None, "Last time it ran on %s, which is no longer paired: choose where it runs." % name
        if c["can"] and c["reachable"]:
            return c["id"], ""
        return None, "Last time it ran on %s. %s. Choose where it runs." % (name, c["why"] or "It cannot now")
    if mine and mine["can"]:
        return HERE, ""
    can = [c for c in comps if c["can"] and c["reachable"]]
    return (can[0]["id"], "") if len(can) == 1 and len([c for c in comps if c["can"] is not False]) == 1 else (None, "")


# ------------------------------------------------------------------ the doors
CHOOSE = "This can be done on more than one of your computers: choose where it runs."


def decide(kind, args, body):
    """What a door does with a press -> (what, why).  "here": it does the work itself, as ever (and says itself why
    it cannot, where it cannot and nothing may be sent); "send": the place is a paired computer; "ask": 409 with the
    choices; "refused": 409 with `why`.  The choice a press carries is kept as this kind's last."""
    sj = _sj()
    to = body.get("send_to") if isinstance(body, dict) else None
    send = bool(sj.switches()["send"])
    can, why = sj.can_here(kind, args)
    def ask(said):
        body.pop("send_to", None) if isinstance(body, dict) else None      # the place named cannot be had: asked anew
        return "ask", said
    if to == HERE:
        if can or not send:
            keep(kind, HERE)
            return "here", ""
        return ask(why)
    if isinstance(to, str) and to:
        if not send:
            return "refused", ("Sending jobs to paired computers is off here: Settings \u2192 Devices turns it on, "
                               "under Jobs.")
        p = next((r for r in sj.who_can(kind, args) if r["id"] == to), None)
        if p is None:
            return ask("That computer is not paired with this one any more.")
        keep(kind, to, p["name"])
        return "send", why
    if not can:
        return ("ask", why) if send else ("here", "")
    if send and any(r.get("can") for r in sj.who_can(kind, args)):
        return "ask", CHOOSE
    return "here", ""
