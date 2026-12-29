# SPDX-License-Identifier: GPL-3.0-or-later
"""HOW COMMON EACH MEANING IS, COUNTED ON A PRESS (a0.8.7, lever L2; the door of lane dict's lib/glosscorpus.py).

    import glosscount
    glosscount.state("fa", "en")        # what the Reading help's row draws
    glosscount.start("fa", "en")        # the count, as a task (lib/tasks.py, kind "glosscount")
    glosscount.act(tid, "stop")         # stop | go-on | close

WHAT IT IS, in the row's own words: Parseh reads the sentences people translated (the Words door's collection for the
pair) word by word and counts which meaning each word is usually given, so that a gloss Parseh writes takes the usual
meaning before a rare one.  lib/glosscorpus.py does it (glosscorpus.compile); this module only runs it as a task:
started from Settings' Reading help, never by itself on a page load and never by the first glossing of a pair (which
glosses without the counts and says they can be made: glossjob.installed); its progress said as the compiler says it
(reading, aligning, counting, naming, writing, composing), stoppable (Stop keeps what was read in the work folder) and
resumable (Go on, and after a restart the record is stopped with what was done: Go on reads nothing twice).  The file
it makes is lexicon/<key>-<gloss>.corpus.db; until core wires it into the lexicon, it is only made.

A PAIR WITHOUT ITS OWN COLLECTION: one whose glosses are not English is composed through English (fa-it from fa-en
and en-it), so it needs both of those counted first, and says which are missing; any other pair without a collection
is refused, naming the Reading help's "Sentences people translated" row that fetches one.

ANOTHER DEVICE (a device let in, and the app mode) sees the row and cannot start or stop it: the count runs on the
computer (lib/settingspage.py "reading.count", RUN; the app mode answers device: true and runs nothing).
"""
import os
import time

import languages
import tasks

KIND = "glosscount"
STEPS = {"reading": "Reading the sentences", "aligning": "Pairing their words", "counting": "Counting the meanings",
         "naming": "Asking the dictionaries", "writing": "Writing the counts", "composing": "Composing through English"}
WHAT = ("Parseh reads the sentences people translated, word by word, and counts which meaning each word is usually "
        "given, so that a gloss it writes takes the usual meaning before a rare one.")
# what lane dict measured: seconds per pair read, on 8 workers; memory
SECONDS_PER_PAIR = 1619.0 / 522961
MEMORY = "up to 3 GB of memory while it runs"
# a Stop is heard between two chunks of sentences: the first one, while the workers load the dictionaries, takes up to
# a minute, so the row says it is stopping until the task ends
_WANTED = set()         # counts somebody asked for while they were running: a job that began one no longer ends it
_STOPPING = set()


def _gc():
    import glosscorpus
    return glosscorpus


def _names(code, gloss):
    L = languages.get_or_default(code)
    G = languages.gloss_or_default(gloss)
    lname = getattr(L, "variety_name", None) if getattr(L, "variety", None) else None
    return lname or L.name, G.name


def _pairs_of(code, gloss):
    """The collection's pairs, or None where there is none (corpus.about)."""
    gc = _gc()
    if not os.path.isfile(gc.corpus_path(code, gloss)):
        return None
    import sqlite3
    try:
        c = sqlite3.connect("file:%s?mode=ro" % gc.corpus_path(code, gloss), uri=True)
        try:
            tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            # Tatoeba's own pairs and the outside collections' (the pairs glosscorpus reads)
            return sum(c.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0] for t in ("pair", "xpair") if t in tables)
        finally:
            c.close()
    except sqlite3.Error:               # an older or busy corpus: its size is not said
        return 0


def _when(at):
    """A day, as a person writes it: 23 December 2026."""
    try:
        t = time.strptime(str(at), "%Y-%m-%d") if isinstance(at, str) else time.localtime(float(at))
    except (TypeError, ValueError):
        return ""
    return "%d %s" % (t.tm_mday, time.strftime("%B %Y", t))


def possible(code, gloss):
    """(True, "") where the count can run for this pair, else (False, the reason in a sentence)."""
    src, gl = _names(code, gloss)
    if languages.get_or_default(code).code == languages.gloss_or_default(gloss).code:
        return False, "A language glossed in itself has no translations to count."
    if _pairs_of(code, gloss) is not None:
        return True, ""
    L, G = languages.get_or_default(code), languages.gloss_or_default(gloss)
    if L.code != "en" and G.code != "en":
        # composed through English: both halves counted first
        gc = _gc()
        need = []
        for a, b in ((code, "en"), ("en", gloss)):
            if not os.path.isfile(gc.path_for(a, b)):
                need.append("%s–%s" % _names(a, b))
        if not need:
            return True, ""
        return False, ("%s → %s is counted through English, so it needs %s counted first%s." % (
            src, gl, " and ".join(need),
            "" if all(_pairs_of(a, b) is not None for a, b in ((code, "en"), ("en", gloss)))
            else ": get their sentences under “Sentences people translated”, in Reading help"))
    return False, ("There are no sentences people translated for %s → %s on this computer: get them under "
                   "“Sentences people translated”, in Reading help (the Words door's sentences), then count." % (src, gl))


def _live(code, gloss):
    """The newest task for this pair, live or ended, or None."""
    got = [t for t in tasks.find(kind=KIND, code=code, gloss=gloss)]
    got.sort(key=lambda t: t.get("at") or 0)
    return got[-1] if got else None


def state(code, gloss, device=False):
    """What the row draws -> {"pair", "what", "can", "why", "done": {"at", "when", "words", "earned"} or None,
    "task": the record or None, "about": the time and memory it will take, "device"}."""
    src, gl = _names(code, gloss)
    can, why = possible(code, gloss)
    done = None
    try:
        m = _gc().about(code, gloss)
    except Exception:                   # noqa: BLE001 -- a file from another format: counted again
        m = None
    if m and m.get("state", "done") == "done":
        at = m.get("built") or None
        done = {"at": at, "when": _when(at), "words": m.get("words"), "earned": m.get("words_earned"),
                "pairs": m.get("pairs")}
    n = _pairs_of(code, gloss)
    if n:
        minutes = max(1, int(round(n * SECONDS_PER_PAIR / 60.0)))
        about = "About %d minute%s on this computer, %s." % (minutes, "" if minutes == 1 else "s", MEMORY)
    elif can:
        about = "Under a minute: it is composed from the counts already made."
    else:
        about = ""
    t = _live(code, gloss)
    if t and t.get("state") in ("running", "waiting") and t["id"] in _STOPPING:
        t = dict(t, stopping=True)
    return {"pair": "%s → %s" % (src, gl), "code": code, "gloss": gloss, "what": WHAT, "can": can and not device,
            "why": why, "done": done, "task": t, "about": about, "device": bool(device)}


def _work(t):
    a = t.args
    code, gloss = a["code"], a["gloss"]
    gc = _gc()

    def say(step, done, total):
        t(STEPS.get(step, step.capitalize()), done=done, total=total)
    t("Starting")
    got = gc.compile(code, gloss, say=say, cancel=t.cancelled, force=bool(a.get("fresh")))
    st = got.get("state")
    if st == "stopped":
        raise tasks.Stopped("Stopped: what was read is kept, and Go on reads on from there")
    if st == "no collection":
        raise RuntimeError(possible(code, gloss)[1] or "there are no sentences for this pair")
    if st == "too few pairs":
        raise RuntimeError("Too few sentences for this pair to count meanings from")
    words = got.get("words") or 0
    return {"line": "Counted: %s words" % format(words, ","), "words": words, "pairs": got.get("pairs"),
            "seconds": got.get("seconds"), "state": st}


def start(code, gloss, lent=None):
    """The count for the pair, as a task -> its id.  One a pair: a live one is answered again.  `lent`: the id of
    the paired computer's job this call is for, kept in the record when it begins the count; that job's cancel then ends
    it (lib/syncjobs.py _end_lent) -- until somebody else asks for the same (wanted)."""
    can, why = possible(code, gloss)
    if not can:
        raise ValueError(why)
    t = _live(code, gloss)
    if t and t.get("state") in ("running", "waiting"):
        _WANTED.add(t["id"])
        return t["id"]
    import jobplace
    src, gl = _names(code, gloss)
    tid = tasks.start(KIND, "Starting", _work, expect=None, resume={"kind": KIND, "code": code, "gloss": gloss},
                       label="Counting the meanings, %s → %s%s" % (src, gl, jobplace.here_said()), act="build", code=code, gloss=gloss,
                       **({"lent": lent} if lent else {}))
    return tid


def wanted(tid):
    """Has anybody asked for this count since the one who began it?"""
    return tid in _WANTED


def act(tid, do):
    """stop | go-on | close on the pair's task -> its record."""
    t = tasks.get(tid)
    if not t or t.get("kind") != KIND:
        raise KeyError("no such count")
    if do == "stop":
        if tasks.stop(tid):
            _STOPPING.add(tid)
    elif do == "go-on":
        if tasks.again(tid) is None:
            raise ValueError("It cannot go on yet: it is still stopping" if (tasks.get(tid) or {}).get("state")
                             in ("running", "waiting") else "It cannot go on")
        _STOPPING.discard(tid)
    elif do == "close":
        tasks.cancel(tid)
    else:
        raise ValueError("no such action %r (stop, go-on, close)" % do)
    return tasks.get(tid)


def counted(code, gloss):
    """Has this pair been counted here (the file made)?  For the glossing sheet's line."""
    try:
        return os.path.isfile(_gc().path_for(code, gloss))
    except Exception:                   # noqa: BLE001
        return False


tasks.resumer(KIND, _work, final=True)
