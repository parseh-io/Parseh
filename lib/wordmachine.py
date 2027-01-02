#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE PACK'S MACHINE READINGS (a0.8.3, the owner's decision of 2026-12-12): a computer that assembles a pair's
practice pack also makes the machine's reading of every sentence of it nobody translated (source 5), with the
translator in use on that computer for the direction, and the pack keeps them.  A pack goes to another device by
the sync as it does today, so a phone shows the computer's readings without a translator of its own.

    docs/words.md, "A machine's reading of a source 5 sentence", says the contract; this module is all of it but
    the generator's one line (lib/wordgen.py `ex["machine"]`, through offer()) and the pages' words.

IN THE PACK.  One table, keyed as the transliteration line's readings are (wordgen.sentence_hash: eight bytes of
the sentence's SHA-1), so the pack does not grow by the sentences' text:

    CREATE TABLE machine (src_h INTEGER PRIMARY KEY, text TEXT NOT NULL)

and one meta row, `machine`, the credit read at assembly from the translator itself (lib/translators.py credit and
reliability, the model's version and date from its about()): {"provider", "name", "source", "licence",
"licence_note", "engine", "engine_licence", "reliability", "reliability_card", "reliability_credit", "from", "to",
"model", "model_built", "made", "made_on", "count", "of", "bytes"}.  lib/words.js names no model: it shows these.

WHICH TRANSLATOR.  The one in use on this computer for studied language -> gloss language, as a tap gets it
(translators.serving: the person's choice on the Reading help page, else the one got last).  No second choice.  It
must run on this computer (`runs: "server"`); one that runs in a page (`runs: "page"`, in the browser or the app)
cannot serve a build, and the pair's page says so.  A pack fetched from another computer follows its maker and
is never given readings here; a device makes none.

THE WORK is a task (lib/tasks.py, resume kind TASK_KIND): it counts the sentences, says how far it is, stops on
**Stop** keeping what was read, goes on after a restart, and stops in words when the translation program refuses
for want of memory (lib/ct2translate.py Refused: one model at a time, the memory said).  What was read is kept
beside the pack in <pack>.machine.part (the same table, and the translator it was read with), so a stop, a restart
or a rebuild of the pack reads only the sentences it lacks; at the end the pack is copied, the readings written
into the copy, and the copy put in place with one os.replace -- a learner studying meanwhile reads the old pack or
the new, never half of one.  The file's time changes, so the next sync carries the pack to every device
(lib/syncpacks.py offered: `made_at` is the file's time).  The pack's assembly time is kept in meta `assembled_at`,
which lib/wordjobs.py compares with the corpus's and the dictionary's in place of the file's time.
"""
import contextlib
import io
import json
import os
import shutil
import sqlite3
import sys
import threading
import time

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import jobplace             # noqa: E402
import languages          # noqa: E402
import wordpack           # noqa: E402

TABLE_SQL = "CREATE TABLE IF NOT EXISTS machine (src_h INTEGER PRIMARY KEY, text TEXT NOT NULL)"
META = "machine"
TASK_KIND = "wordmachine"           # the resume kind (lib/tasks.py) and the pair's page's piece (lib/tasklist.js)
# sentences asked at once: a Stop is heard within one batch (NLLB: about 4 s).  PARSEH_WORDMACHINE_BATCH sets it for a
# suite that stops the work between two sentences (tests/smart/journey/words-away.mjs)
BATCH = max(1, int(os.environ.get("PARSEH_WORDMACHINE_BATCH") or 8))
# THE TRANSLATOR'S FIELDS KEPT WITH THE READINGS (translators.credit): who made them, under which licence, and what it
# says of its own reliability -- shown on a device that may not have this translator at all
CREDIT_KEYS = ("provider", "name", "source", "licence", "licence_note", "engine", "engine_licence", "reliability",
               "reliability_card", "reliability_credit")

_LOCK = threading.Lock()                # the pack's write: one at a time
_START = threading.Lock()               # one task per pair


class MachineError(ValueError):
    """Why the readings cannot be made now, in a sentence a person reads."""

    def __init__(self, why, status=409):
        ValueError.__init__(self, why)
        self.status = status


# ---------------------------------------------------------------- reading them (the generator, the pages)

def credit_of(meta):
    """The credit kept with a pack's readings (its meta `machine`), or None."""
    try:
        got = json.loads((meta or {}).get(META) or "null")
    except (TypeError, ValueError):
        return None
    return got if isinstance(got, dict) and got.get("provider") else None


def _pack_credit(pack):
    try:
        row = pack.execute("SELECT value FROM meta WHERE key = ?", (META,)).fetchone()
    except sqlite3.Error:
        return None
    return credit_of({META: row[0]}) if row else None


def stored(pack, src):
    """The pack's machine reading of sentence `src` (its text as the pack holds it), or ""."""
    if pack is None:
        return ""
    import wordgen
    try:
        row = pack.execute("SELECT text FROM machine WHERE src_h = ?", (wordgen.sentence_hash(src),)).fetchone()
    except sqlite3.Error:                                         # a pack with no readings has no such table
        return ""
    return (row[0] or "") if row else ""


def offer(pack, src, text, when):
    """The exercise's `machine` (lib/wordgen.py): {"text", "when"}, and where the pack holds this sentence's reading,
    "stored" (the reading) and "by" (who made it: the credit, without the counts)."""
    out = {"text": text, "when": when}
    said = stored(pack, src)
    if said:
        cr = _pack_credit(pack) or {}
        out["stored"] = said
        out["by"] = dict({k: cr.get(k, "") for k in CREDIT_KEYS}, runs="pack", made=cr.get("made", ""),
                         made_on=cr.get("made_on", ""))
    return out


# ---------------------------------------------------------------- the sentences and the translator

def sentences(conn):
    """The pack's sentences nobody translated (source 5), each once: [src]."""
    return [r[0] for r in conn.execute(
        "SELECT DISTINCT src FROM sent WHERE source = ? AND dst = '' ORDER BY src", (wordpack.SOURCE_SOLO,))]


def _ro(path):
    import urllib.parse
    return sqlite3.connect("file:%s?mode=ro" % urllib.parse.quote(os.path.abspath(path)), uri=True)


def _device():
    import syncpacks
    return syncpacks.is_device()


def translator(code, gloss):
    """(provider, "") -- the translator that makes this pair's readings here: the one in use for the direction,
    when it runs on this computer -- or (None, why) in a sentence."""
    import translators
    a, b = languages.get_or_default(code).key, languages.get_or_default(gloss).code
    L, G = languages.get_or_default(code).name, languages.get_or_default(gloss).name
    p = translators.serving(a, b)
    if p is None:
        return None, ("No translator on this computer reads %s into %s: get one in Settings → Reading help, and "
                      "the pack’s machine readings can be made here." % (L, G))
    if p.PROVIDER.get("runs", "page") != "server":
        return None, ("%s reads %s into %s here, in the browser: a pack’s machine readings are made by a translator "
                      "that runs on the computer itself. Choose one in Settings → Reading help." % (
                          p.PROVIDER["name"], L, G))
    return p, ""


def ident(p, code, gloss):
    """What names a set of readings: the translator, its model and the direction.  Readings of another are made
    again only when a person asks (the pair's page)."""
    import translators
    a, b = languages.get_or_default(code).key, languages.get_or_default(gloss).code
    m = translators._safe(p.about, a, b, default={}) or {}
    return {"provider": p.PROVIDER["id"], "model": str(m.get("version") or ""), "model_built": str(m.get("built") or ""),
            "from": a, "to": b}


def _same(cr, idn):
    return bool(cr) and all(str(cr.get(k) or "") == str(idn.get(k) or "") for k in ("provider", "model", "from", "to"))


# ---------------------------------------------------------------- what the pair's page says

def _part_path(code, gloss):
    return wordpack.path_for(code, gloss) + ".machine.part"


def _part_count(code, gloss, idn):
    path = _part_path(code, gloss)
    if not os.path.isfile(path):
        return 0
    with contextlib.suppress(sqlite3.Error):
        c = _ro(path)
        try:
            row = c.execute("SELECT value FROM meta WHERE key = 'ident'").fetchone()
            if row and idn and _same(json.loads(row[0]), idn):
                return c.execute("SELECT COUNT(*) FROM machine").fetchone()[0]
        finally:
            c.close()
    return 0


def task(code, gloss):
    """The pair's newest readings task, live or ended and not closed, as the page needs it, or None."""
    import tasks
    import wordstore
    pair = wordstore.pair_name(code, gloss)
    try:
        found = [t for t in tasks.find(kind=TASK_KIND, pair=pair) if not t.get("dismissed")]
    except Exception:                                              # noqa: BLE001
        return None
    if not found:
        return None
    t = max(found, key=lambda t: t.get("at") or 0)
    return {k: t.get(k) for k in ("id", "state", "line", "done", "total", "error", "at")}


def state(code, gloss):
    """What the pair's page says of the pack's machine readings, or None where there is no pack:
    {"count", "of", "by": the credit kept (None: no readings), "bytes", "current": made by the translator in use now,
    "can": the action is offered here, "again": it would make them again with another, "translator": {"provider",
    "name"} of the one that would make them (None), "why": why nothing is offered (""), "fetched_from": a pack made
    elsewhere, "task": task(), "before": built before a0.8.3's rules (rules below 3), when its readings were not made
    at assembly}."""
    path = wordpack.path_for(code, gloss)
    if not os.path.isfile(path):
        return None
    try:
        c = _ro(path)
    except sqlite3.Error:
        return None
    try:
        meta = {k: v for k, v in c.execute("SELECT key, value FROM meta")}
        if meta.get("format") != str(wordpack.PACK_FORMAT):
            return None
        cr = credit_of(meta)
        try:
            count = c.execute("SELECT COUNT(*) FROM machine").fetchone()[0] if cr else 0
        except sqlite3.Error:
            count = 0
        of = int(cr.get("of") or 0) if cr else 0
        if not of:
            of = c.execute("SELECT COUNT(DISTINCT src) FROM sent WHERE source = ? AND dst = ''",
                           (wordpack.SOURCE_SOLO,)).fetchone()[0]
    except sqlite3.Error:
        return None
    finally:
        c.close()
    out = {"count": count, "of": of, "by": ({k: cr.get(k, "") for k in CREDIT_KEYS + ("made", "made_on", "model")}
                                            if cr else None),
           "bytes": int(cr.get("bytes") or 0) if cr else 0, "current": False, "can": False, "again": False,
           "translator": None, "why": "", "fetched_from": meta.get("fetched_from", "") if meta.get("fetched_from_id") else "",
           "task": task(code, gloss), "kept": 0,
           # ASSEMBLED BEFORE THE READINGS WERE MADE WITH THE PACK (a0.8.4, the card's wording): built by rules below 3,
           # before a0.8.3 -- its readings come only from the button on its computer (the owner, 2026-12-12: "Keep the
           # button"); said on every install, a device and a fetched pack included
           "before": wordpack.rules_of(meta) < 3}
    if _device():
        return out
    if out["fetched_from"]:
        return out
    if not of:
        return out
    p, why = translator(code, gloss)
    if p is None:
        out["why"] = why
        return out
    idn = ident(p, code, gloss)
    out["translator"] = {"provider": idn["provider"], "name": p.PROVIDER["name"]}
    out["current"] = _same(cr, idn)
    out["can"] = not (out["current"] and count + int(cr.get("empty") or 0) >= of)
    out["again"] = bool(cr) and not out["current"]
    out["kept"] = _part_count(code, gloss, idn)
    return out


# ---------------------------------------------------------------- making them

def keep_old(code, gloss):
    """Before the pack is built again (lib/wordspage.py _build_work): its readings go into the part, under the
    translator that made them, so the new pack's readings are read only for the sentences it adds."""
    path = wordpack.path_for(code, gloss)
    if not os.path.isfile(path):
        return 0
    try:
        c = _ro(path)
        try:
            cr = _pack_credit(c)
            rows = c.execute("SELECT src_h, text FROM machine").fetchall() if cr else []
        finally:
            c.close()
    except sqlite3.Error:
        return 0
    if not rows:
        return 0
    idn = {k: cr.get(k, "") for k in ("provider", "model", "model_built", "from", "to")}
    part = _open_part(code, gloss, idn)
    try:
        part.executemany("INSERT OR IGNORE INTO machine VALUES (?, ?)", rows)
        part.commit()
    finally:
        part.close()
    return len(rows)


def _open_part(code, gloss, idn):
    """The readings read so far, kept beside the pack: emptied when they were read by another translator."""
    path = _part_path(code, gloss)
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    c.execute(TABLE_SQL)
    row = c.execute("SELECT value FROM meta WHERE key = 'ident'").fetchone()
    try:
        had = json.loads(row[0]) if row else None
    except ValueError:
        had = None
    if not _same(had, idn):
        c.execute("DELETE FROM machine")
        c.execute("INSERT OR REPLACE INTO meta VALUES ('ident', ?)", (json.dumps(idn, sort_keys=True),))
    c.commit()
    return c


def _stamp(path):
    st = os.stat(path)
    return (st.st_mtime_ns, st.st_size)


def _made_on():
    try:
        import syncid
        doc = syncid.identity(make=False)
        return str((doc or {}).get("name") or syncid.default_name() or "")
    except Exception:                                              # noqa: BLE001 -- a courtesy
        return ""


def make(code, gloss, say=print, progress=None, cancel=None):
    """Make the pair's readings and write them into its pack -> {"count", "of", "bytes", "seconds", "asked"}.
    MachineError when it cannot be made here; lib/ct2translate.py Refused passes through (the memory rule)."""
    import translators
    import wordgen
    L, G = languages.get_or_default(code), languages.get_or_default(gloss)
    code, gloss = L.key, G.code
    path = wordpack.path_for(code, gloss)
    if _device():
        raise MachineError("A pack’s machine readings are made on the computer that assembles it.")
    if not os.path.isfile(path):
        raise MachineError("There is no practice pack of %s glossed in %s here." % (L.name, G.name))
    p, why = translator(code, gloss)
    if p is None:
        raise MachineError(why)
    idn = ident(p, code, gloss)
    cr = dict(translators.credit(p), **idn)
    t0 = time.time()
    asked = 0
    for _round in range(3):                       # the pack replaced meanwhile (a build): read what the new one adds
        stamp = _stamp(path)
        c = _ro(path)
        try:
            meta = {k: v for k, v in c.execute("SELECT key, value FROM meta")}
            if meta.get("fetched_from_id"):
                raise MachineError("This pack came from %s: its machine readings are made there, and come with it."
                                   % (meta.get("fetched_from") or "another computer"))
            srcs = sentences(c)
            old = _pack_credit(c)
            seed = c.execute("SELECT src_h, text FROM machine").fetchall() if _same(old, idn) else []
        except sqlite3.OperationalError:
            seed = []
        finally:
            c.close()
        part = _open_part(code, gloss, idn)
        try:
            if seed:
                part.executemany("INSERT OR IGNORE INTO machine VALUES (?, ?)", seed)
                part.commit()
            have = {r[0] for r in part.execute("SELECT src_h FROM machine")}
            hashes = [wordgen.sentence_hash(s) for s in srcs]
            todo = [(h, s) for h, s in zip(hashes, srcs) if h not in have]
            total, done = len(srcs), len(srcs) - len(todo)
            if progress:
                progress(done, total)
            say("Reading %d of %d sentences with %s" % (done, total, p.PROVIDER["name"]))
            for i in range(0, len(todo), BATCH):
                if cancel and cancel():
                    import tasks
                    raise tasks.Cancelled("Cancelled")
                batch = todo[i:i + BATCH]
                said = _translate(p.PROVIDER["id"], code, gloss, [wordgen._clean(s) for _h, s in batch])
                asked += len(batch)
                # an empty answer is no reading: kept as '' so that it is not asked again, never written into the
                # pack, and that sentence keeps the reading on a tap
                part.executemany("INSERT OR REPLACE INTO machine VALUES (?, ?)",
                                 [(h, " ".join(str(x).split())) for (h, _s), x in zip(batch, said)])
                part.commit()
                done += len(batch)
                if progress:
                    progress(done, total)
                say("Reading %d of %d sentences with %s" % (done, total, p.PROVIDER["name"]))
            rows = dict(part.execute("SELECT src_h, text FROM machine"))
        finally:
            part.close()
        keep = [(h, rows[h]) for h in hashes if rows.get(h)]
        empty = sum(1 for h in hashes if h in rows and not rows[h])
        with _LOCK:
            if _stamp(path) != stamp:
                continue                          # rebuilt meanwhile: its new sentences are read in the next round
            got = _write(path, keep, dict(cr, made=time.strftime("%Y-%m-%d"), made_on=_made_on(), count=len(keep),
                                          of=len(srcs), empty=empty), meta)
        with contextlib.suppress(OSError):
            os.remove(_part_path(code, gloss))
        return {"count": len(keep), "of": len(srcs), "bytes": got, "seconds": round(time.time() - t0, 1),
                "asked": asked}
    raise MachineError("The practice pack kept changing while its machine readings were made: make them again.")


def _translate(pid, code, gloss, texts, wait=None):
    """translators.translate, once more if the translation program stopped under it.  A RESTART OF PARSEH takes the
    program down a moment before Parseh itself (driven 2026-12-12 with NLLB-200: "it stopped", and the task ended as
    failed instead of going on by itself at the next start).  So the work waits a moment and asks again: on a restart
    Parseh is gone by then and the task, still running in its record, goes on when Parseh starts; on a program that
    died alone a new one is started and the work goes on.  A second failure is said in words, what was read kept."""
    import translators
    try:
        return translators.translate(pid, code, gloss, texts)
    except Exception as e:                                       # noqa: BLE001 -- sorted just below
        if _refusal(e):
            raise
        first = e
    time.sleep(WAIT_AGAIN if wait is None else wait)
    try:
        return translators.translate(pid, code, gloss, texts)
    except Exception as e:                                       # noqa: BLE001
        if _refusal(e):
            raise
        raise MachineError("The translation program stopped twice (%s). What was read is kept: Start again goes on "
                           "from there." % (str(e) or str(first) or "no answer"))


def _refusal(e):
    try:
        import ct2translate
    except Exception:                                            # noqa: BLE001
        return False
    return isinstance(e, ct2translate.Refused)


WAIT_AGAIN = float(os.environ.get("PARSEH_WORDMACHINE_WAIT") or 5)


def _write(path, rows, credit, meta):
    """The readings into a copy of the pack, the copy put in place -> the bytes they take in it."""
    tmp = os.path.join(os.path.dirname(path), ".%s.machine-write.part" % os.path.basename(path))
    shutil.copyfile(path, tmp)
    try:
        c = sqlite3.connect(tmp)
        try:
            had = c.execute("SELECT 1 FROM sqlite_master WHERE name = 'machine'").fetchone()
            if had:
                c.execute("DROP TABLE machine")
                c.commit()
                c.execute("VACUUM")
            c.commit()
            base = os.path.getsize(tmp)
            c.execute(TABLE_SQL)
            c.executemany("INSERT INTO machine VALUES (?, ?)", rows)
            # WHEN THE PACK WAS ASSEMBLED, kept before its file's time changes (lib/wordjobs.py _behind compares it
            # with the corpus's and the dictionary's; lib/syncpacks.py offers the file's time, so the sync carries it)
            if not meta.get("assembled_at"):
                c.execute("INSERT OR REPLACE INTO meta VALUES ('assembled_at', ?)", (repr(os.path.getmtime(path)),))
            c.commit()
            size = os.path.getsize(tmp)
            credit = dict(credit, bytes=max(0, size - base))
            c.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (META, json.dumps(credit, ensure_ascii=False,
                                                                                      sort_keys=True)))
            c.commit()
        finally:
            c.close()
        with io.open(tmp, "rb+") as fh:
            os.fsync(fh.fileno())
        import wordown
        # (whoever reads a book for this pack lets go of it: on Windows an open file is not replaced)
        key, _sep, gloss = os.path.basename(path)[:-len(".words.db")].rpartition("-")
        with wordown.still(key, gloss):
            os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return credit["bytes"]


# ---------------------------------------------------------------- the task

def _work(t, code, gloss):
    import tasks
    try:
        import ct2translate
        refused = ct2translate.Refused
    except Exception:                                              # noqa: BLE001
        refused = ()

    def say(line):
        t(str(line)[:300])

    def progress(done, total=None):
        t(t.record.get("line") or "Reading", done=done, total=total)
    try:
        got = make(code, gloss, say=say, progress=progress, cancel=t.cancelled)
    except MachineError as e:
        raise tasks.Stopped(str(e))
    except refused as e:                           # the memory rule, said in words; Start again tries again
        raise tasks.Stopped("%s What was read is kept: Start again goes on from there." % e)
    line = "The pack carries a machine’s reading of %d of its %d sentences nobody translated" % (got["count"], got["of"])
    return dict(got, line=line)


def start(code, gloss, after_build=False):
    """Make the pair's readings, as a task -> its id (the live one's, if one runs).  MachineError in words."""
    import tasks
    import wordstore
    L, G = languages.get_or_default(code), languages.get_or_default(gloss)
    st = state(L.key, G.code)
    if st is None:
        raise MachineError("There is no practice pack of %s glossed in %s here." % (L.name, G.name))
    if _device():
        raise MachineError("A pack’s machine readings are made on the computer that assembles it.")
    if st["fetched_from"]:
        raise MachineError("This pack came from %s: its machine readings are made there, and come with it."
                           % st["fetched_from"])
    if st["why"]:
        raise MachineError(st["why"])
    if not st["of"]:
        raise MachineError("Every sentence of this pack has a person’s translation: there is nothing to read.")
    pair = wordstore.pair_name(L.key, G.code)
    with _START:
        for t in tasks.live():
            if t.get("kind") == TASK_KIND and t.get("pair") == pair:
                return t["id"]
            if not after_build and t.get("kind") == "words" and t.get("pair") == pair:
                raise MachineError("The pack is being built: its machine readings are made when it is ready.")
        label = "Making the machine’s readings: %s glossed in %s%s" % (L.name, G.name, jobplace.here_said())
        return tasks.start(TASK_KIND, "Starting", lambda t: _work(t, L.key, G.code), unit="items",
                           resume={"kind": TASK_KIND, "code": L.key, "gloss": G.code}, label=label, pair=pair,
                           act="install")


def after_build(code, gloss):
    """MADE WHEN THE PACK IS ASSEMBLED (the owner, 2026-12-12): a build that ended well starts its readings where a
    translator on this computer can make them -> the task id, or None (none can: the pack is whole without them)."""
    try:
        st = state(code, gloss)
        if not st or not st["can"] or st["fetched_from"]:
            return None
        return start(code, gloss, after_build=True)
    except Exception:                                              # noqa: BLE001 -- the pack is ready all the same
        return None


def resume(t):
    """lib/tasks.py's resumer: goes on from what was read (the part beside the pack)."""
    return _work(t, t.args["code"], t.args["gloss"])
