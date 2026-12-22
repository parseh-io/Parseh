#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""GLOSSES WRITTEN BY PARSEH ITSELF, AS A JOB (a0.8.7, workstream I; docs/glossing.md "I. The pages").

"Parseh itself" is one more way to have a stretch of a book or a video glossed, beside the external LLM: the same
fields, the same landing rules, not marked differently on the page (the brief's 2.1).  The pages start it where they
offer the LLM (the reader's and the player's "gloss a stretch" sheet, adding a video, a book started by hand) and this
module runs it as a TASK (lib/tasks.py): it has progress, it survives a page reload and a restart, it can be stopped
and taken up again (Go on), and every sentence lands whole or not at all.

    tid   = glossjob.start(surface, where, first, last, mode="fill")       # surface "book" | "video"
    rec   = glossjob.state(surface, where)        # the newest job of this book or video, for its page, or None
    glossjob.act(tid, do)                          # "stop" | "go-on" | "confirm" | "close"
    words = glossjob.installed(code, gloss, variety)   # what is installed, in words, for the option

THE WORK.  The region is read by glossland.region (glossregion's own units and `todo`), glossed by
glossing.gloss_units a few sentences at a time, and each batch is landed by glossland.land with the job's mode -- so
written, kept, dropped and half glossed are decided in glossregion and only there.  A Stop asked in the middle of a
batch ends it after the sentence being glossed: the finished sentences land, the rest wait for Go on, which reads the
region again (a fill finds what is still blank; a re-gloss skips the sentences it has kept).

A RE-GLOSS replaces what somebody wrote, so it asks first, as the LLM's sheet does: every sentence is glossed (kept
in a side file, so a Stop loses nothing), then landed once WITHOUT confirm; glossregion answers how many glosses would
be replaced, the job stops with that number (`offer: "confirm"`), and the page's button says it ("Replace 12
glosses").  Pressed, the job lands the same answer with confirm.  Nothing is written before that.

THE RECORD.  Each landing writes, under the book's or video's own lock, `glossing.json` beside reading.json /
annotations.json (docs/glossing.md "The record of evidence"): which way and which level wrote each chapter (a book)
or caption (a video), and for each chunk Parseh wrote its evidence and its words.  The LLM's door writes the same
record with "by": "llm" (record_llm).  It is never shown on the page.

Nothing here runs on a device: the app never offers it (the brief's 2.6).
"""
import json
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
YT_LIB = os.path.join(os.path.dirname(HERE), "youtube", "lib")
for _p in (HERE, YT_LIB):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pathlock                                                 # noqa: E402
import tasks                                                    # noqa: E402

KIND = "gloss"                  # the task's kind and its recipe's
RECORD = "glossing.json"
RECORD_V = 1
SURFACES = ("book", "video")
MODES = ("fill", "perfield", "regloss")
BATCH = 6                       # sentences glossed between two landings: a Stop loses none, the page sees them land
REBUILD = None                  # serve.py: fn(book_dir) -> {"ok", "error"}, the reader built again after a landing
WHO = None                      # serve.py: fn(surface, where) -> what the job is called ("Glossing The Bell")
CHUNK_RECORDS = 400             # the newest written chunks a book's page repaints from, kept in the record

_LOCK = threading.Lock()


class Refused(Exception):
    """A start that cannot be: the sentence says why."""


# ------------------------------------------------------------------------------------------------ the language
def language_of(surface, where):
    """-> (code, gloss, variety) of a book or a video, as glossregion reads them."""
    if surface == "book":
        import books
        b = books.Book(where)
        return b.language, b.gloss or "en", b.variety or None
    import annwrite
    import check_annotations as CA
    meta = annwrite._meta(where)
    try:
        ann = annwrite.read(where)
    except (OSError, ValueError):
        ann = None
    L = CA.video_language(where, meta, ann)
    G = CA.video_gloss(meta)
    v = meta.get("variety") if isinstance(meta.get("variety"), str) and L.variety_of(meta["variety"]) else None
    return L.code, G.code, v


# ------------------------------------------------------------------------------------------------ what is installed
_LEVEL_WORDS = {
    "dictionary": "dictionaries",
    "analyzer": "the word analyzer",
    "corpus": "translated sentences (a corpus or a Words pack)",
    "translator": "a translator",
    "sentence": "a sentence model",
    "writing": "a writing model",
}
LEVELS_ORDER = ("dictionary", "analyzer", "corpus", "translator", "sentence", "writing")


def installed(code, gloss, variety=None):
    """What the option says it will use, in words, from glosslevels.installed.
    -> {"can": bool, "levels": [...], "have": "…", "missing": "…", "say": "…", "json": as_json()}
    `can` is false only with no dictionary at all: then nothing can be glossed."""
    import glosslevels
    import languages
    got = glosslevels.installed(code, gloss, variety)
    j = got.as_json()
    names = list(got.names())
    d = j.get("dictionary") or {}
    have = []
    for n in names:
        if n == "dictionary":
            both = [w for w, k in (("bilingual", "bilingual"), ("the language's own", "own")) if d.get(k)]
            have.append("dictionaries (%s)" % " and ".join(both) if both else "dictionaries")
        elif n == "sentence" and isinstance(j.get("sentence"), dict) and j["sentence"].get("name"):
            have.append("a sentence model (%s)" % j["sentence"]["name"])
        elif n == "writing" and isinstance(j.get("writing"), dict) and j["writing"].get("name"):
            have.append("a writing model (%s)" % j["writing"]["name"])
        else:
            have.append(_LEVEL_WORDS.get(n, n))
    missing = [_LEVEL_WORDS[n] for n in LEVELS_ORDER if n not in names]
    L = languages.get_or_default(code)
    G = languages.gloss_or_default(gloss)
    lname = getattr(L, "variety_name", None) if variety else None
    pair = "%s → %s" % (lname or L.name, G.name)
    can = "dictionary" in names
    if can:
        say = "For %s Parseh has %s." % (pair, _join(have))
        if missing:
            say += " Not installed: %s." % _join(missing)
    else:
        say = "For %s no dictionary is installed, so Parseh cannot gloss it yet." % pair
    return {"can": can, "levels": names, "have": _join(have), "missing": _join(missing), "say": say,
            "pair": pair, "json": j}


def _join(xs):
    xs = list(xs)
    if len(xs) <= 1:
        return "".join(xs)
    return ", ".join(xs[:-1]) + " and " + xs[-1]


# ------------------------------------------------------------------------------------------------ the record
def _record_path(where):
    return os.path.join(where, RECORD)


def read_record(where):
    try:
        with open(_record_path(where), encoding="utf-8") as f:
            doc = json.load(f)
        if isinstance(doc, dict) and doc.get("v") == RECORD_V:
            return doc
    except (OSError, ValueError):
        pass
    return {"v": RECORD_V}


def _write_record(where, doc):
    p = _record_path(where)
    tmp = pathlock.tmp(p) if hasattr(pathlock, "tmp") else p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    os.replace(tmp, p)


def _snapshot(units):
    """{key: {j: (fa, kana, tr, voc, en)}} of a region as glossland.region reads it."""
    out = {}
    for u in units:
        out[str(u["key"])] = {c["j"]: (c["fa"],) + tuple((c.get("vals") or {}).get(f, "") for f in
                                                          ("kana", "tr", "voc", "en")) for c in u["chunks"]}
    return out


def _changed(before, after):
    """[(key, j)] whose fields differ between two snapshots: what a landing wrote."""
    out = []
    for key, chunks in after.items():
        was = before.get(key) or {}
        for j, now in chunks.items():
            if was.get(j) != now:
                out.append((key, j))
    return out


def _owner(surface, key):
    """The record's address of a sentence: a book's chapter (`ch1` of `ch1:1.2`), a video's caption."""
    return str(key).split(":", 1)[0] if surface == "book" else str(key)


def note_landing(surface, where, written, by, level=None, glossed=None, rules=None):
    """The record after a landing: `written` [(key, j)], `by` "parseh" | "llm", `glossed` the seam's answer for
    Parseh's (the evidence and words of each chunk).  Called with the book's or video's lock held."""
    if not written:
        return
    doc = read_record(where)
    side = "chapters" if surface == "book" else "captions"
    owners = doc.setdefault(side, {})
    chunks = doc.setdefault("chunks", {})
    by_key = {}
    for u in glossed or ():
        by_key[str(u["key"])] = u
    now = int(time.time())
    for key, j in written:
        o = owners.setdefault(_owner(surface, key), {})
        o["by"] = by
        o["at"] = now
        ways = o.setdefault("ways", {})
        ways[by] = ways.get(by, 0) + 1
        if by == "parseh":
            o["level"] = list(level or [])
            o["rules"] = rules if rules is not None else 1
        else:
            o.pop("level", None)
            o.pop("rules", None)
        addr = "%s#%s" % (key, j)
        u = by_key.get(str(key))
        c = None
        if u is not None:
            c = next((x for x in u.get("chunks") or () if x.get("j") == j), None)
        if by == "parseh" and c is not None and c.get("evidence"):
            ev = c["evidence"]
            words = u.get("words") or []
            mine = [words[i] for i in (ev.get("words") or []) if isinstance(i, int) and 0 <= i < len(words)]
            chunks[addr] = {"fa": c.get("fa", ""), "evidence": ev,
                            "words": [{k: v for k, v in w.items() if k != "voc"} for w in mine]}
        else:
            chunks.pop(addr, None)          # written by another way now: Parseh's evidence is not its
    _write_record(where, doc)


def record_llm(surface, where, before, after):
    """The LLM's door landed (serve.py's region apply): the chapters or captions it wrote say so."""
    note_landing(surface, where, _changed(_snapshot(before), _snapshot(after)), "llm")


# ------------------------------------------------------------------------------------------------ the job
def _side(tid):
    return os.path.join(tasks.where(), tid + ".gloss.jsonl")


def _side_read(tid):
    out = []
    try:
        with open(_side(tid), encoding="utf-8") as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    except OSError:
        pass
    return out


def _side_add(tid, items):
    os.makedirs(tasks.where(), exist_ok=True)
    with open(_side(tid), "a", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")


def _drop_side(record):
    for p in (_side(record.get("id", "")), _side(record.get("id", "")) + ".confirm"):
        try:
            os.remove(p)
        except OSError:
            pass


def whole(surface, where):
    """(first, last) of a whole book (its chunks, as the reader numbers them) or a whole video (its captions)."""
    if surface == "book":
        import texwrite
        numbered = [c for c in texwrite.book_chapters(where) if c["first"] is not None]
        return 0, (numbered[-1]["last"] if numbered else 0)
    import annwrite
    return 0, max(0, len(annwrite.read(where).get("segments") or []) - 1)


def _same(surface, where):
    return "gloss:%s:%s" % (surface, os.path.realpath(where))


def _live_for(surface, where):
    same = _same(surface, where)
    for t in tasks.each():
        if t.get("same") == same and t.get("state") in tasks.LIVE:
            return t
    return None


def start(surface, where, first, last, mode="fill", label=None):
    """A job glossing this stretch -> its task id.  Refused while another runs on the same book or video."""
    if surface not in SURFACES:
        raise Refused("no surface %r" % surface)
    if mode not in MODES:
        raise Refused("no mode %r (the modes: %s)" % (mode, ", ".join(MODES)))
    for name, v in (("first", first), ("last", last)):
        if not isinstance(v, int) or isinstance(v, bool) or v < 0:
            raise Refused("%s must be a whole number" % name)
    code, gloss, variety = language_of(surface, where)
    if not installed(code, gloss, variety)["can"]:
        raise Refused(installed(code, gloss, variety)["say"])
    with _LOCK:
        if _live_for(surface, where):
            raise Refused("Parseh is already glossing this %s: stop that first" % surface)
        recipe = {"kind": KIND, "surface": surface, "where": os.path.realpath(where), "first": first,
                  "last": min(last, first + 10 ** 7), "mode": mode}
        name = label or (WHO(surface, where) if WHO else "Glossing with Parseh")
        return tasks.start(KIND, "Starting", _work, resume=recipe, label=name, act="build", unit="items",
                           same=_same(surface, where), surface=surface, where=os.path.realpath(where),
                           landed={"filled": 0, "completed": 0, "replaced": 0, "kept": 0, "dropped": 0},
                           seq=0)


def _work(t):
    a = t.args
    surface, where, mode = a["surface"], a["where"], a["mode"]
    import glossing
    import glossland
    import glosslevels
    code, gloss, variety = language_of(surface, where)
    level = list(glosslevels.installed(code, gloss, variety).names())
    for k in ("offer", "replace", "fill", "error"):
        t.record.pop(k, None)
    t.update(level=level, code=code, gloss=gloss)
    context = {"surface": surface, "dir": where}

    units = glossland.region(surface, where, a["first"], a["last"], mode)
    kept = _side_read(t.id)
    done_keys = {str(k["key"]) for k in kept}
    todo = [u for u in units if any(c["todo"] for c in u["chunks"])]
    # Go on, or a resume after a restart: the count of the job as it was started
    total = t.record.get("total") or len(todo)
    left = [u for u in todo if str(u["key"]) not in done_keys]
    done = total - len(left) if total >= len(left) else 0
    t("Glossing", done=done, total=total)
    if not total:
        return {"line": "Nothing here needs glossing", "empty": True}

    regloss = mode == "regloss"
    i = 0
    while i < len(left):
        if t.cancelled():
            break
        batch = left[i:i + BATCH]
        said = [done]

        def say(n, _total, base=done):
            said[0] = base + n
            t("Glossing", done=said[0], total=total)
        glossed = glossing.gloss_units(code, gloss, batch, variety=variety, context=context, say=say,
                                       cancel=t.cancelled)
        finished = [g for g in glossed if g is not None]      # a Stop inside the batch: the sentences done
        if regloss:
            _side_add(t.id, [{"key": str(g["key"]), "glossed": g} for g in finished])
        else:
            _land(t, surface, where, a, mode, finished, level, confirm=False)
            _side_add(t.id, [{"key": str(g["key"])} for g in finished])
        done += len(finished)
        t("Glossing", done=done, total=total)
        i += len(batch)
        if len(finished) < len(batch):
            break
    t.check()                                           # a Stop: what landed stays, Go on does the rest

    if regloss:
        allg = [k["glossed"] for k in _side_read(t.id) if k.get("glossed")]
        t("Writing", done=done, total=total)
        r = _land(t, surface, where, a, mode, allg, level, confirm=os.path.exists(_side(t.id) + ".confirm"))
        if r.get("confirm_needed"):
            n = r.get("replace") or 0
            raise tasks.Stopped("%d gloss%s already written would be replaced" % (n, "" if n == 1 else "es"),
                                offer="confirm", replace=n, fill=r.get("fill") or 0)
    _drop_side(t.record)
    L = t.record.get("landed") or {}
    return {"line": "Done: %d filled, %d completed, %d replaced" % (L.get("filled", 0), L.get("completed", 0),
                                                                    L.get("replaced", 0))}


def _whole(code, glossed):
    """WHOLE SENTENCES OR NONE: glossregion drops a chunk that would be left half glossed and lands the rest of its
    sentence; Parseh's answer is not let in so.  A sentence with any chunk to write that lacks a field every written
    chunk of the language carries (en; tr where the language requires it; kana where it has a reading) is held back
    whole -> (the sentences to land, what was held, as the landing's `dropped` lists it)."""
    import languages
    L = languages.get_or_default(code)
    need = (["kana"] if getattr(L, "reading", False) else []) + (["tr"] if getattr(L, "require_tr", False) else []) \
        + ["en"]
    keep, held = [], []
    for g in glossed:
        # only a field the answer carries (per field asks for the blank ones alone; the others are the page's)
        short = [(c, [f for f in need if f in c and not (c.get(f) or "").strip()]) for c in g.get("chunks") or ()
                 if any(f in c for f in ("kana", "tr", "voc", "en"))]
        short = [(c, m) for c, m in short if m]
        if not short:
            keep.append(g)
            continue
        c, m = short[0]
        held.append({"where": "%s, chunk %d «%s»" % (g["key"], c.get("j", 0) + 1, c.get("fa", "")), "at": g["key"],
                     "chunk": c.get("j", 0),
                     "why": "Parseh had no %s for it: the sentence is left whole, as it was" % " or ".join(m)})
    return keep, held


def _land(t, surface, where, a, mode, glossed, level, confirm):
    """One landing through glossland.land, under the lock, with the record and the reader after it."""
    import glossing
    import glossland
    glossed, held = _whole(t.record.get("code") or language_of(surface, where)[0], glossed or [])
    if not glossed:
        if held:
            _tally(t, surface, {"dropped": held})
        return {}
    with pathlock.held(where):
        before = glossland.region(surface, where, a["first"], a["last"], mode)
        r = glossland.land(surface, where, a["first"], a["last"], glossing.landable(glossed), mode=mode,
                           confirm=confirm)
        if r.get("confirm_needed"):
            return r
        after = glossland.region(surface, where, a["first"], a["last"], mode) if r.get("wrote") else before
        written = _changed(_snapshot(before), _snapshot(after))
        if written:
            note_landing(surface, where, written, "parseh", level, glossed, getattr(glossing, "RULES", 1))
        if r.get("wrote") and surface == "book" and REBUILD:
            rb = REBUILD(where)
            if rb and not rb.get("ok"):
                t.update(reader_error=rb.get("error") or "the reader would not rebuild")
    if held:
        r = dict(r, dropped=list(r.get("dropped") or []) + held)
    _tally(t, surface, r)
    return r


def _tally(t, surface, r):
    """A landing's report added to the job's counts and lists, and its written chunks to the page's records."""
    L = dict(t.record.get("landed") or {})
    for k in ("filled", "completed", "replaced"):
        L[k] = L.get(k, 0) + (r.get(k) or 0)
    L["kept"] = L.get("kept", 0) + len(r.get("kept") or [])
    L["dropped"] = L.get("dropped", 0) + len(r.get("dropped") or [])
    lists = dict(t.record.get("lists") or {})
    for k in ("kept", "dropped", "notes"):
        lists[k] = (lists.get(k) or []) + list(r.get(k) or [])
        lists[k] = lists[k][-200:]
    fields = {"landed": L, "lists": lists, "seq": (t.record.get("seq") or 0) + 1}
    if surface == "book":
        recs = dict(t.record.get("chunks") or {})
        recs.update(r.get("chunks") or {})
        if len(recs) > CHUNK_RECORDS:
            recs = dict(sorted(recs.items(), key=lambda kv: int(kv[0]))[-CHUNK_RECORDS:])
        fields["chunks"] = recs
    else:
        segs = dict(t.record.get("segments") or {})
        segs.update(r.get("segments") or {})
        fields["segments"] = segs
    t.update(**fields)
    return r


def _resume(t):
    return _work(t)


tasks.resumer(KIND, _resume)
tasks.canceller(KIND, _drop_side)


# ------------------------------------------------------------------------------------------------ for the pages
def state(surface, where):
    """The newest gloss job of this book or video that the page should show, or None."""
    same = _same(surface, where)
    best = None
    for t in tasks.find(same=same):
        if t.get("dismissed"):
            continue
        if best is None or (t.get("at_again") or t.get("at") or 0) > (best.get("at_again") or best.get("at") or 0):
            best = t
    if best is None:
        return None
    live = tasks.get(best["id"]) or best
    return view(live)


def view(t):
    """What the page draws: one sentence, the numbers, and the buttons by meaning."""
    st = t.get("state")
    offers = []
    if st in tasks.LIVE:
        offers = ["stop"]
    elif st == "stopped" and t.get("offer") == "confirm":
        offers = ["confirm", "close"]
    elif st in ("stopped", "failed"):
        offers = ["go-on", "close"]
    elif st == "done":
        offers = ["close"]
    out = {k: t.get(k) for k in ("id", "state", "line", "label", "done", "total", "landed", "lists", "seq",
                                 "replace", "fill", "offer", "level", "reader_error", "resumed", "error")}
    out["offers"] = offers
    out["mode"] = (t.get("resume") or {}).get("mode")
    out["first"] = (t.get("resume") or {}).get("first")
    out["last"] = (t.get("resume") or {}).get("last")
    out["chunks"] = t.get("chunks") or {}
    out["segments"] = t.get("segments") or {}
    return out


def act(tid, do):
    """-> (status, answer) for one of the page's buttons."""
    t = tasks.get(tid)
    if not t or t.get("kind") != KIND:
        return 404, {"ok": False, "error": "that glossing job is not known here"}
    if do == "stop":
        tasks.stop(tid)
        return 200, {"ok": True}
    if do == "go-on":
        if not tasks.again(tid):
            return 409, {"ok": False, "error": "this job cannot go on from here"}
        return 200, {"ok": True}
    if do == "confirm":
        if t.get("offer") != "confirm":
            return 409, {"ok": False, "error": "there is nothing waiting to be confirmed"}
        # the press is kept beside the job's glosses: the landing that follows writes them with confirm
        os.makedirs(tasks.where(), exist_ok=True)
        with open(_side(tid) + ".confirm", "w") as f:
            f.write(str(int(time.time())))
        if not tasks.again(tid):
            return 409, {"ok": False, "error": "this job cannot go on from here"}
        return 200, {"ok": True}
    if do == "close":
        tasks.cancel(tid)
        return 200, {"ok": True}
    return 400, {"ok": False, "error": "no such action"}
