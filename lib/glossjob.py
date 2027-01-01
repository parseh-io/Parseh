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
import traceback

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
    one_of_two = _translators_words(code, gloss) if "translator" in names else ""
    d = j.get("dictionary") or {}
    have = []
    for n in names:
        if n == "dictionary":
            both = [w for w, k in (("bilingual", "bilingual"), ("the language's own", "own")) if d.get(k)]
            have.append("dictionaries (%s)" % " and ".join(both) if both else "dictionaries")
        elif n == "sentence" and isinstance(j.get("sentence"), dict):
            have.append(_sentence_words(j["sentence"]))
        elif n == "writing" and isinstance(j.get("writing"), dict):
            have.append(_writing_words(j["writing"], code, gloss))
        else:
            have.append((one_of_two if n == "translator" else "") or _LEVEL_WORDS.get(n, n))
    missing = [_LEVEL_WORDS[n] for n in LEVELS_ORDER if n not in names]
    L = languages.get_or_default(code)
    G = languages.gloss_or_default(gloss)
    lname = getattr(L, "variety_name", None) if variety else None
    pair = "%s → %s" % (lname or L.name, G.name)
    can = "dictionary" in names
    import glossquality
    # the own dictionaries every measure was made with (glossquality.own_missing), named first among what is not
    # installed, each with the door it is fetched at (the pages make the name that link)
    own = _own_missing(L.code, gloss) if can else []
    if can:
        say = "For %s Parseh has %s." % (pair, _join(have))
        if own or missing:
            say += " Not installed: %s." % _join([m["name"] for m in own] + missing)
        if own and any("dictionary" in r["parts"] for r in glossquality.of_pair(L.code, gloss, variety)):
            say += " What was measured was measured with %s." % _join([m["name"] for m in own])
        say += _counts_line(code, gloss)
    else:
        say = "For %s no dictionary is installed, so Parseh cannot gloss it yet." % pair
    # what was measured (lib/glossquality.json, part D): said only where a row exists; the default way from it
    row = glossquality.reached(L.code, gloss, names, variety) if can else None
    return {"can": can, "levels": names, "have": _join(have), "missing": _join(missing), "say": say,
            "pair": pair, "json": j, "own_missing": own,
            "measured": glossquality.said(row, _LEVEL_WORDS),
            "measures": [dict(r, said=glossquality.said(r, _LEVEL_WORDS))
                         for r in glossquality.of_pair(L.code, gloss, variety)],
            "way": glossquality.way(L.code, gloss, names, variety) if can else "llm"}


def _translators_words(code, gloss):
    """The translators that read for the pair, by number where its glossing asks for two (a0.8.10): "one translator of
    the two it is best with (NLLB-200 is the other)", or "both translators"; "" where it asks for one."""
    try:
        import glosstranslate
        import translators
        a = glosstranslate.asked_for(code, gloss)
        gone = [p for p in a["ids"] if p not in a["reads"]]
        if a["want"] < 2 or not a["reads"]:
            return ""
        if not gone:
            return "both translators" if len(a["reads"]) == 2 else "%d translators" % len(a["reads"])
        return "one translator of the two it is best with (%s is the other)" % translators.get(gone[0]).PROVIDER["name"] \
            if a["want"] == 2 else ""
    except Exception:                   # noqa: BLE001 -- the words are a courtesy
        return ""


def own_name(code):
    """A language's own dictionary in words: "the French dictionary in French"."""
    import languages
    name = languages.get_or_default(code).name
    return "the %s dictionary in %s" % (name, name)


def _own_missing(code, gloss):
    """The own dictionaries of the pair not installed (glossquality.own_missing), each by the registry's names and
    the door it is fetched at: Reading help, at the language's card.
    -> [{"code", "name": "the French dictionary in French", "href": "/settings/reading-help/#lang-fr"}]"""
    import glossquality
    return [{"code": c, "name": own_name(c), "href": "/settings/reading-help/#lang-%s" % c}
            for c in glossquality.own_missing(code, gloss)]


SIZE_WORDS = {"small": "small", "medium": "medium", "large": "large", "own": "a file of your own"}


def _sentence_words(m):
    """The sentence model by its kind and name: the light one, or LaBSE."""
    name = m.get("name") or ""
    kind = "a light sentence model" if m.get("kind") == "light" else "a sentence model"
    return "%s (%s)" % (kind, name) if name else kind


def _writing_words(m, code, gloss):
    """The writing model with its size, and where it is not asked: it is asked only the questions it earned here
    for this language (glosslevels.earned), and none at all when it earned none."""
    import languages
    bits = [b for b in (m.get("name"), SIZE_WORDS.get(m.get("size") or "", m.get("size"))) if b]
    out = "a writing model (%s)" % ", ".join(bits) if bits else "a writing model"
    jobs = list(m.get("jobs") or ())
    # writing a chunk's gloss (write, write_alone) is earned like the others, but glosslevels.JOBS (core's) lists
    # only pick, order and smooth: asked of the models' door itself, so the sheet says it as soon as it is earned
    jobs += [x for x in _write_jobs(code, gloss) if x not in jobs]
    if not jobs:
        return out + ", which is not asked for %s: it earned none of its questions here" \
            % languages.get_or_default(code).name
    if "smooth" in jobs and gloss not in (m.get("glosses") or ()):
        jobs = [x for x in jobs if x != "smooth"]
    words = {"pick": "picking a meaning", "order": "ordering the meanings", "smooth": "smoothing the phrase",
             "write": "writing a chunk's gloss from the translation",
             "write_alone": "writing a chunk's gloss without a translation"}
    if "write" in jobs and "write_alone" in jobs:
        words["write"], jobs = "writing a chunk's gloss, with or without a translation", \
            [x for x in jobs if x != "write_alone"]
    return out + ", asked for %s" % _join(words[x] for x in jobs if x in words) if jobs else \
        out + ", which is not asked for %s: it earned none of its questions here" % languages.get_or_default(code).name


def _counts_line(code, gloss):
    """Where the pair has sentences to count from and they are not counted: it glosses without the counts, and they
    can be made (the Reading help's row; never started from here: lib/glosscount.py)."""
    try:
        import glosscount
        if glosscount.counted(code, gloss) or not glosscount.possible(code, gloss)[0]:
            return ""
    except Exception:                   # noqa: BLE001
        return ""
    return (" How common each meaning is has not been counted for this pair yet, so it glosses without that: "
            "Reading help, in Settings, counts it.")


def _write_jobs(code, gloss):
    try:
        import glossmodel
        return [x for x in glossmodel.earned_jobs(code, gloss) if x in ("write", "write_alone")]
    except Exception:                   # noqa: BLE001 -- no models' door here: nothing written by a model
        return []


def write_cost(code, gloss):
    """Seconds the writing model takes for one chunk here (glossmodel.write_cost), or None."""
    try:
        import glossmodel
        got = glossmodel.write_cost(code, gloss)
        return float(got) if got else None
    except Exception:                   # noqa: BLE001
        return None


def _join(xs):
    xs = list(xs)
    if len(xs) <= 1:
        return "".join(xs)
    return ", ".join(xs[:-1]) + " and " + xs[-1]


# ------------------------------------------------------------------------------------------------ how long it takes
# HOW LONG A STRETCH TAKES ON THIS COMPUTER is measured, never a constant: what is installed changes it tenfold (a
# writing model adds seconds a sentence).  The pace is seconds per word of the chunks to write, taken from the
# stretch's own first sentences (estimate) and from every batch a job glosses; it is kept per language and per what
# is installed, so the next stretch's estimate starts from the newest measure and a job's time left from its own.
_PACE = {}                      # signature -> {"s_per_word", "at"}
PACE_FRESH = 3600               # a measure older than this is taken again
PROBE_BUDGET = 8.0              # seconds the estimate goes on timing sentences after the first
PROBE_MOST = 3                  # sentences it times at most


def _signature(code, gloss, variety):
    import glosslevels
    try:
        got = glosslevels.installed(code, gloss, variety)
    except Exception:                   # noqa: BLE001 -- a pace kept by language alone, then
        return "|".join([code, gloss, variety or ""])
    w = got.writing or {}
    return "|".join([code, gloss, variety or "", ",".join(got.names()), (got.sentence or {}).get("kind") or "",
                     "%s:%s:%s" % (w.get("name") or "", w.get("size") or "", ",".join(w.get("jobs") or ()))])


def _words(units):
    """The words a job writes for these units: those of the chunks to do."""
    return sum(len((c.get("fa") or "").split()) for u in units for c in u["chunks"] if c.get("todo"))


# THE PACE IS KEPT (a0.8.7, part C): Settings says the time a page takes on THIS computer with what is installed, so
# the newest measure per signature (pair and set of parts) is written to config/glosspace.json; never synced (it says
# this computer's speed).  WHERE: beside prefs.STORE (one store root, which every harness already points), unless
# PACE_STORE is assigned.  063bcbb4 made it a constant of the tree's root because a unit module that glosses in
# process (test_glossdoubt) points no prefs.STORE and so wrote the checkout's config/: those modules assign PACE_STORE,
# and an assigned PACE_STORE still wins.  The constant alone let a harness that points prefs.STORE and not PACE_STORE
# (two of the browser suites' own did) write the checkout's config/glosspace.json.  The estimate still measures afresh past
# PACE_FRESH; Settings shows the kept measure, however old, with its date.
PACE_MAX = 200                  # signatures kept: the newest
PACE_FORMAT = 1                 # config/glosspace.json's number (lib/version.py, parseh-glosspace)


PACE_STORE = None               # assigned: the pace file; None: glosspace.json beside prefs.STORE


def _pace_file():
    if PACE_STORE:
        return PACE_STORE
    import prefs
    return os.path.join(os.path.dirname(prefs.STORE), "glosspace.json")


def _pace_read():
    try:
        with open(_pace_file(), encoding="utf-8") as f:
            doc = json.load(f)
        got = doc.get("paces") if isinstance(doc, dict) and doc.get("v") == PACE_FORMAT else None
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def _pace_keep(sig, rec):
    _PACE[sig] = rec
    try:
        got = _pace_read()
        got[sig] = rec
        got = dict(sorted(got.items(), key=lambda kv: -float((kv[1] or {}).get("at") or 0))[:PACE_MAX])
        p = _pace_file()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"v": PACE_FORMAT, "paces": got}, f, sort_keys=True)
        os.replace(p + ".tmp", p)
    except OSError:
        traceback.print_exc()


def _pace_note(sig, seconds, words):
    if words > 0 and seconds > 0:
        _pace_keep(sig, {"s_per_word": seconds / words, "at": time.time()})


def pace_kept(sig):
    """The newest measure for this signature, however old -> {"s_per_word", "at"} or None."""
    got = _PACE.get(sig) or _pace_read().get(sig)
    if isinstance(got, dict) and isinstance(got.get("s_per_word"), (int, float)) and got["s_per_word"] > 0:
        return got
    return None


def pace(sig):
    got = pace_kept(sig)
    if got and time.time() - got["at"] < PACE_FRESH:
        return got["s_per_word"]
    return None


def duration(seconds):
    """A time to wait, as a person says it: never a precise promise."""
    s = max(0, int(round(seconds)))
    if s < 45:
        return "less than a minute"
    if s < 90:
        return "about a minute"
    if s < 3300:
        return "about %d minutes" % int(round(s / 60.0))
    h, m = divmod(int(round(s / 60.0)), 60)
    m = int(m / 10.0 + 0.5) * 10
    if m == 60:
        h, m = h + 1, 0
    return "about %d hour%s" % (h, "" if h == 1 else "s") + (" %d minutes" % m if m else "")


def estimate(surface, where, first, last, mode="fill", cancel=None, only=None):
    """How long gloss this stretch would take here, before it starts -> {"sentences", "words", "seconds", "timed",
    "basis": "measured" (its own first sentences, glossed now and written nowhere) | "earlier" (the newest measure
    for this language with what is installed), "say"}.  Nothing is written."""
    import glossing
    import glossland
    if mode not in MODES:
        raise Refused("no mode %r (the modes: %s)" % (mode, ", ".join(MODES)))
    code, gloss, variety = language_of(surface, where)
    if not installed(code, gloss, variety)["can"]:
        raise Refused(installed(code, gloss, variety)["say"])
    todo = [u for u in _only(glossland.region(surface, where, first, last, mode), only)
            if any(c["todo"] for c in u["chunks"])]
    words = _words(todo)
    out = {"sentences": len(todo), "words": words, "timed": 0}
    if not todo:
        return dict(out, seconds=0, basis="none", say="Nothing in this stretch needs glossing.")
    sig = _signature(code, gloss, variety)
    rate, basis = pace(sig), "earlier"
    if rate is None:
        basis, times = "measured", []
        context = {"surface": surface, "dir": where}
        began = time.time()
        for u in todo[:PROBE_MOST]:
            if times and (time.time() - began > PROBE_BUDGET or (cancel and cancel())):
                break
            t0 = time.time()
            glossing.gloss_units(code, gloss, [u], variety=variety, context=context)
            times.append((time.time() - t0, _words([u])))
        # the first sentence also warms the dictionaries up: with more than one, the others say the pace
        use = times[1:] if len(times) > 1 else times
        rate = sum(x for x, _ in use) / max(1, sum(w for _, w in use))
        _pace_keep(sig, {"s_per_word": rate, "at": time.time()})
        out["timed"] = len(times)
    seconds = rate * words
    # a writing model earned here writes every chunk to do: at least its own measured seconds a chunk, whether or not
    # the sentences timed above went through it (a floor, never added twice)
    per = write_cost(code, gloss)
    if per:
        seconds = max(seconds, per * sum(1 for u in todo for c in u["chunks"] if c.get("todo")))
    n = len(todo)
    noun = "sentence" if surface == "book" else "caption"
    say = "%s for %d %s%s on this computer, with what is installed" % (
        duration(seconds).capitalize(), n, noun, "" if n == 1 else "s")
    say += (" (timed on its first %s%s)." % (noun, "" if out["timed"] == 1 else "s")) if basis == "measured" \
        else " (as the last stretch went)."
    return dict(out, seconds=round(seconds, 1), basis=basis, say=say)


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


_MADE_ON = {}           # record path -> (its time and size, the computers): the page asks once a second while a job runs


def made_on(where):
    """On which of the person's computers what Parseh glossed here was made, in words ("" with one computer, or for
    what was glossed before a0.8.8)."""
    import jobplace
    p = _record_path(where)
    try:
        st = os.stat(p)
        key = (st.st_mtime_ns, st.st_size)
    except OSError:
        return ""
    if (_MADE_ON.get(p) or (None,))[0] != key:
        doc, ids, by = read_record(where), {}, {}
        for side in ("chapters", "captions"):
            for o in (doc.get(side) or {}).values():
                on = o.get("on") if isinstance(o, dict) else None
                # of THIS landing: a Parseh older than a0.8.8 glossing the chapter again keeps the key it does not know
                # and writes its own `at`, and the computer named would be the one before
                if isinstance(on, dict) and on.get("id") and on.get("at") == o.get("at"):
                    ids[on["id"]], by[on["id"]] = ids.get(on["id"], 0) + 1, on
        _MADE_ON[p] = (key, [by[i] for i in sorted(ids, key=lambda i: -ids[i])])
    return jobplace.on_said(_MADE_ON[p][1])


# A WORD AS glossing.json KEEPS IT: what the engine CHOSE, and nothing that is read anew (the coordinator and core,
# 12-25; before it, 30bf52da's looser cut).  Kept: the lemma, part of speech, span and sound; the equivalent chosen;
# the sense by WHERE it is (its source, and core 0553492c's entry and line; until a sense carries them, its
# definition, the text a review matches against the dictionary) and never by the lexicon's row id, which a compile
# renumbers and every install numbers its own way; the unit's kind, certainty and entry ({dict, id, headword}: the
# headword stays beside the row id, which a dictionary downloaded again changes); the evidence's chose and weak.
# Everything else (feats, how, the alternatives, the endings, the unit's details, the proofs) is read anew from the
# dictionaries as they are that day, and after an update may differ from what the engine saw.  The chunk's evidence
# (its doubt record whole), the line Parseh wrote and the names are not touched.  A word's place in the list is
# kept: a doubt's certainty and written_sense are keyed by it.
WORD_KEPT = ("lemma", "upos", "span", "said", "equivalent", "sense", "unit", "evidence")
UNIT_KEPT = ("kind", "certainty", "entry")
EVIDENCE_KEPT = ("chose", "weak")


def _sense_kept(s):
    if not isinstance(s, dict):
        return s
    if "entry" in s:
        return {k: s[k] for k in ("source", "entry", "line", "dict") if k in s}     # dict: whose (its credit)
    return {k: s[k] for k in ("source", "definition") if k in s}


def slim_word(w):
    """One kept word in its slim form; a slim word is given back as it is (slimming twice is once)."""
    if not isinstance(w, dict):
        return w
    out = {k: v for k, v in w.items() if k in WORD_KEPT}
    if isinstance(out.get("unit"), dict):
        out["unit"] = {k: v for k, v in out["unit"].items() if k in UNIT_KEPT}
    if isinstance(out.get("evidence"), dict):
        out["evidence"] = {k: v for k, v in out["evidence"].items() if k in EVIDENCE_KEPT}
    if "sense" in out:
        out["sense"] = _sense_kept(out["sense"])
    return out


def _slim(doc):
    """Every chunk's words slim: a record written before a0.8.7's second round is read as it is and kept slim from
    its next write on."""
    for c in (doc.get("chunks") or {}).values():
        if isinstance(c, dict) and isinstance(c.get("words"), list):
            c["words"] = [slim_word(w) for w in c["words"]]
    return doc


def _write_record(where, doc):
    _slim(doc)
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


def glossing_mod():
    import glossing
    return glossing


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
            import jobplace
            on = jobplace.stamp()               # which of the person's computers glossed it, at this landing (made_on)
            if on:
                o["on"] = dict(on, at=now)
            else:
                o.pop("on", None)
        else:
            for k in ("level", "rules", "on"):
                o.pop(k, None)
        addr = "%s#%s" % (key, j)
        u = by_key.get(str(key))
        c = None
        if u is not None:
            c = next((x for x in u.get("chunks") or () if x.get("j") == j), None)
        if by == "parseh" and c is not None and c.get("evidence"):
            ev = c["evidence"]
            stored = getattr(glossing_mod(), "evidence_stored", None)
            if callable(stored):        # the doubt record in its stored form (the contract, dv 1), never the memory's
                ev = stored(ev)
            words = u.get("words") or []
            mine = [words[i] for i in (ev.get("words") or []) if isinstance(i, int) and 0 <= i < len(words)]
            # the line Parseh wrote: the quiet mark, and the review, leave the chunk once its line is not that one
            # (edited by hand, kept from before by a per-field fill).  Kept without a doubt too since a0.8.8, whose
            # review can read every chunk Parseh glossed
            chunks[addr] = {"fa": c.get("fa", ""), "en": c.get("en", ""), "evidence": ev,
                            "words": [slim_word(w) for w in mine]}
        else:
            chunks.pop(addr, None)          # written by another way now: Parseh's evidence is not its
    # a sentence landed again: a record of it whose chunk is no longer there, or holds other text now (chunks cut
    # again by hand), goes; the doubt goes with its chunk, never kept for a changed one (the contract's duty 2)
    for key, u in by_key.items():
        now = {x.get("j"): x.get("fa", "") for x in u.get("chunks") or ()}
        for addr in [a for a in chunks if a.rsplit("#", 1)[0] == key]:
            j = addr.rsplit("#", 1)[1]
            if not j.isdigit() or int(j) not in now or chunks[addr].get("fa") != now[int(j)]:
                chunks.pop(addr, None)
    _write_record(where, doc)


def _caption_text(sg):
    """A caption's chunks as their text, in order: what says it is the same caption (None: no chunks)."""
    chs = sg.get("chunks") if isinstance(sg, dict) else None
    if not isinstance(chs, list):
        return None
    return tuple((c.get("fa") or "") if isinstance(c, dict) else "" for c in chs)


def follow_captions(where, old_segments, new_segments):
    """A video's captions written again (annwrite.write: the text moved between captions, captions joined or cut):
    each caption's records follow it to its new number where its chunks are the same text, and every other record
    goes (the contract's duty 3: never a record at a number that now holds another caption).  Called with the
    video's lock held; nothing is done where the record does not exist or no caption moved."""
    if not os.path.isfile(_record_path(where)):
        return
    old = [_caption_text(sg) for sg in old_segments or ()]
    new = [_caption_text(sg) for sg in new_segments or ()]
    if old == new:
        return
    places = {}
    for i, txt in enumerate(old):
        if txt is not None:
            places.setdefault(txt, []).append(i)
    moved = {}                          # new number -> old number
    for i, txt in enumerate(new):
        if txt is None:
            continue
        if i < len(old) and old[i] == txt:
            moved[i] = i
        elif len(places.get(txt) or ()) == 1:
            moved[i] = places[txt][0]
    doc = read_record(where)
    was_c, was_o = doc.get("chunks") or {}, doc.get("captions") or {}
    chunks, owners = {}, {}
    for i, k in moved.items():
        if str(k) in was_o:
            owners[str(i)] = was_o[str(k)]
        for a, rec in was_c.items():
            if a.rsplit("#", 1)[0] == str(k):
                chunks["%d#%s" % (i, a.rsplit("#", 1)[1])] = rec
    if chunks == was_c and owners == was_o:
        return
    doc["chunks"], doc["captions"] = chunks, owners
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


def _only(units, only):
    """The units of a stretch, or only those whose key is in `only` (the names page's "Gloss those passages again":
    the passages that hold a word, lib/booknames.py), in the stretch's order."""
    if only is None:
        return units
    keep = {str(k) for k in only}
    return [u for u in units if str(u["key"]) in keep]


def start(surface, where, first, last, mode="fill", label=None, only=None, lent=None):
    """A job glossing this stretch -> its task id.  Refused while another runs on the same book or video.  With
    `only` (a list of passage keys) the job glosses those passages of the stretch alone.  `lent`: the id of the paired
    computer's job this is done for (lib/syncjobs.py _end_lent)."""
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
        if only is not None:
            recipe["only"] = sorted({str(k) for k in only})
        name = label or (WHO(surface, where) if WHO else "Glossing with Parseh")
        return tasks.start(KIND, "Starting", _work, resume=recipe, label=name, act="build", unit="items",
                           same=_same(surface, where), surface=surface, where=os.path.realpath(where),
                           landed={"filled": 0, "completed": 0, "replaced": 0, "kept": 0, "dropped": 0},
                           seq=0, **({"lent": lent} if lent else {}))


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

    units = _only(glossland.region(surface, where, a["first"], a["last"], mode), a.get("only"))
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

    if NAMES_KEPT and left:
        t("Reading the names", done=done, total=total)
        context.update(book_names_kept(surface, where, code, gloss, variety, todo, t.id))

    regloss = mode == "regloss"
    sig = _signature(code, gloss, variety)
    now = pace(sig)
    t.update(left_words=_words(left), pace=now or t.record.get("pace"),
             pace_from="earlier" if now else t.record.get("pace_from"),
             ran_s=0.0, ran_words=0)
    i = 0
    while i < len(left):
        if t.cancelled():
            break
        batch = left[i:i + BATCH]
        said = [done]
        t0 = time.time()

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
        # the job's own pace, for its time left: what this run took a word, landing included
        got = {str(g["key"]) for g in finished}
        ran_s = (t.record.get("ran_s") or 0.0) + (time.time() - t0)
        ran_w = (t.record.get("ran_words") or 0) + _words([u for u in batch if str(u["key"]) in got])
        if ran_w:
            _pace_note(sig, ran_s, ran_w)
        t.update(ran_s=ran_s, ran_words=ran_w, pace=(ran_s / ran_w) if ran_w else t.record.get("pace"),
                 pace_from="this job" if ran_w else t.record.get("pace_from"),
                 left_words=_words(left[i + len(batch):]))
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


# THE ONE SWITCH FOR A DEVICE'S BROWSER (the owner, 2026-12-25: "I think you can follow the recommendation, if I later
# decide it's too strong we can always change this").  A device's browser -- the mobile layer of a page this computer
# serves -- may have this computer gloss a stretch, Parseh's own way only; the LLM's copy-and-paste way and every
# other writing door stay shut there (lib/mobile.css, "THE PAGE'S WRITING DOORS, SHUT").  The state tells the page
# (mobile_stretch), the page draws the door only then (lib/mobile.css, "THE ONE EXCEPTION"), and with it False a start
# or an act sent from the mobile layer is refused (serve.py, _glossjob_answer).  False shuts it again, everywhere.
DEVICE_BROWSER_STRETCH = True

NAMES_KEPT = True       # the book's own list of names: made once, kept in glossing.json, handed to every batch
# THE LIST'S VERSION (core, 12-25): the names pass still takes common words for names (Turkish ve "We", ne "Now"), so
# no list is kept for good.  A list made by another version of the pass is made again at the next gloss; only a
# spelling the person gave by hand (its "by_hand") is kept.  Core says which version a mended pass makes: raise this.
NAMES_V = 1


def _names_current(kept):
    """The kept list if this version of the pass made it, else only what the person spelt by hand.  What the person
    did on the names page (lib/booknames.py) is kept whatever the version: a name they added ("added"), a spelling
    they gave ("by_hand"), a word they took off ("not_names": never a name of this list again, found or not)."""
    kept = kept if isinstance(kept, dict) else {}
    hand = {k: v for k, v in (kept.get("by_hand") or {}).items() if isinstance(k, str) and isinstance(v, str)}
    added = [n for n in (kept.get("added") or ()) if isinstance(n, str) and n]
    off = [n for n in (kept.get("not_names") or ()) if isinstance(n, str) and n]
    offs = set(off)
    if kept.get("v") == NAMES_V:
        names = set(kept.get("names") or ())
        spelt = dict(kept.get("book_names") or {})
    else:
        names, spelt = set(hand), {}
    names = (names | set(added)) - offs
    spelt.update(hand)
    spelt = {k: v for k, v in spelt.items() if k not in offs}
    return {"names": sorted(names), "book_names": spelt, "by_hand": hand, "added": sorted(set(added) - offs),
            "not_names": sorted(offs)}


def names_block(names, surface, gloss_name):
    """THE NAMES BLOCK an outside AI is handed (a0.8.7): from _names_current's
    answer, each name as the text writes it with its spelling where one is kept, and the words the person took off
    the list (`not_names`) as not names of this book or video.  The one writer of it: the gloss request for an outside
    LLM (lib/glossregion.py _about, and so the skill parseh-gloss's request) and the review folder's REVIEW.md
    (lib/glossreview.py _review_md).  -> its lines, [] for a text with no list (nothing is added)."""
    names = names if isinstance(names, dict) else {}
    spelt = {k: v for k, v in (names.get("book_names") or {}).items() if isinstance(k, str) and isinstance(v, str)}
    nm = [n for n in (names.get("names") or ()) if isinstance(n, str) and n]
    off = sorted({n for n in (names.get("not_names") or ()) if isinstance(n, str) and n} - set(nm) - set(spelt))
    noun = "book" if surface == "book" else "video" if surface == "video" else "text"
    if not (nm or spelt or off):
        return []
    lines = ["## The names of this %s" % noun]
    if nm or spelt:
        lines.append("Each name as the text writes it, and its spelling in %s where Parseh keeps one:" % gloss_name)
        for x in sorted(set(nm) | set(spelt)):
            lines.append("- %s%s" % (x, " = " + spelt[x] if spelt.get(x) else ""))
    if off:
        lines.append("Not names in this %s (the person took them off the list): %s." % (noun, ", ".join(off)))
    lines.append("Spell a name as it is listed here; gloss a word listed as not a name as an ordinary word.")
    return lines


_NAMES_TO_KEEP = {}     # task id -> the list to keep with that job's next landing


def _keep_names(tid, where, doc):
    """The job's grown list into the record being written (with the lock held)."""
    got = _NAMES_TO_KEEP.pop(tid, None)
    if got is not None:
        old = _names_current(doc.get("names"))
        spelt = dict(got["book_names"])
        spelt.update(old.get("book_names") or {})          # a spelling kept meanwhile wins: never changed
        off = set(old["not_names"])
        doc["names"] = {"v": NAMES_V, "names": sorted((set(got["names"]) | set(old.get("names") or ())) - off),
                        "book_names": {k: v for k, v in spelt.items() if k not in off}}
        for k in ("by_hand", "added", "not_names"):     # what the person did on the names page, as it was
            if old[k]:
                doc["names"][k] = old[k]


def book_names_kept(surface, where, code, gloss, variety, units, tid=None):
    """THE BOOK'S OWN LIST OF NAMES (the owner, 2026-12-24: "a book should keep a own list of names and reuse it
    across that book").  The list kept in the book's or video's glossing.json ("names": {"names": [the names in the
    text's script], "book_names": {a name as written: its spelling}}), grown by what these units add, kept again,
    and given back as gloss_units' context["names"] / ["book_names"], so every batch of the job, and every later job
    on another stretch or on chapters added, is glossed with the same list.  glossing makes a list only where its
    caller hands in none (an empty one counts as none there).  A spelling kept is never changed by a later job: the
    same name is spelt the same way across the book.  The list grown is kept with the job's first landing (tid), so
    a re-gloss writes nothing before it is confirmed."""
    import glossing
    with pathlock.held(where):
        stored = read_record(where).get("names") or {}
    kept = _names_current(stored)
    names = set(kept.get("names") or ())
    spelt = dict(kept.get("book_names") or {})
    try:
        _got, use = glossing._levels(code, gloss, variety, None)
        region = set(glossing._repeated_names(code, variety, units))
        if getattr(glossing, "BOOK_NAMES_UNITS", False):
            region |= set(glossing._units_book_names(code, gloss, units, use, {}))
        names |= region
        names -= set(kept["not_names"])             # a word the person took off is never put back
        if getattr(glossing, "NAMES", False) and getattr(glossing, "NAME_BOOK", False) and "translator" in use:
            new = glossing.book_names(code, gloss, units, variety, None, sorted(names))
            for n, sp in (new or {}).items():
                if n in names:
                    spelt.setdefault(n, sp)
    except Exception:                   # noqa: BLE001 -- no list grows: the one kept is used as it is
        traceback.print_exc()
    got = {"names": sorted(names), "book_names": spelt}
    if tid is not None and (stored.get("v") != NAMES_V or got != {"names": sorted(kept.get("names") or ()),
                                                                 "book_names": dict(kept.get("book_names") or {})}):
        _NAMES_TO_KEEP[tid] = got       # kept with the job's first landing: nothing is written before (a re-gloss)
    out = {}
    if got["names"]:
        out["names"] = got["names"]
    if got["book_names"]:
        out["book_names"] = got["book_names"]
    if kept["not_names"]:
        # for the engine: words never to take for names by any path (the parse, a capital, the translation).
        # Core's door (context["not_names"]); until glossing reads it, the list handed in leaves them out
        out["not_names"] = list(kept["not_names"])
    return out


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
        import glossreview              # a chunk an AI assistant reviewed is kept as it stands (lib/glossreview.py)
        glossed = glossreview.held(surface, where, glossed, before)
        r = glossland.land(surface, where, a["first"], a["last"], glossing.landable(glossed), mode=mode,
                           confirm=confirm)
        if r.get("confirm_needed"):
            return r
        after = glossland.region(surface, where, a["first"], a["last"], mode) if r.get("wrote") else before
        written = _changed(_snapshot(before), _snapshot(after))
        if written:
            note_landing(surface, where, written, "parseh", level, glossed, getattr(glossing, "RULES", 1))
        if t.id in _NAMES_TO_KEEP and r.get("wrote"):
            doc = read_record(where)
            _keep_names(t.id, where, doc)
            _write_record(where, doc)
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


tasks.resumer(KIND, _resume, final=True)
tasks.canceller(KIND, _drop_side)


# ------------------------------------------------------------------------------------------------ for the pages
def state(surface, where):
    """The newest gloss job of this book or video, or None once it was closed: closing a job never brings back an
    older one under it (a job started after another finished and was never closed left that one waiting there)."""
    same = _same(surface, where)
    best = None
    for t in tasks.find(same=same):
        if best is None or (t.get("at_again") or t.get("at") or 0) > (best.get("at_again") or best.get("at") or 0):
            best = t
    if best is None or best.get("dismissed"):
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
    # time left, from the job's own pace (or the newest measure before its first batch is done)
    p, lw = t.get("pace"), t.get("left_words")
    out["left_s"] = round(p * lw, 1) if st in tasks.LIVE and p and isinstance(lw, int) else None
    out["left_say"] = duration(out["left_s"]) + " left" if out["left_s"] is not None else ""
    out["pace_from"] = t.get("pace_from") if out["left_s"] is not None else None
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
