# SPDX-License-Identifier: GPL-3.0-or-later
"""The Words door's practice pack on a device (a0.8.0, lane F; docs/words.md "The pack on a device").

A device may hold a practice pack without the corpus it was made from: a few
megabytes instead of hundreds.  It gets one in either of two ways -- built here
from its own corpus (lib/wordpack.py's build, which the door's page runs), or
built by a paired computer and fetched "through the jobs a device already
sends" (lib/syncjobs.py, the kind `words-pack`).  This module is what the
second way needs on both sides, and what tells either kind of pack is behind:

    pack_state(code, gloss)       what the pack here is: missing, of another format, current or behind, why,
                                  and the action that fits ("build" here, or "fetch" it again)
    wordpack_stale(code, gloss)   "" when the pack here is current, else why it is behind, in words
    corpora_here()                the pairs this computer can build a pack for (its capabilities)
    packs_here()                  what this computer says of each of those pairs to a device (capabilities)
    estimate_size(code, gloss, pairs)   a pack's size before it is built, from the packs measured
    can_build(code, gloss)        (bool, why) -- a computer offered the job asks this
    build_for_job(...)            the taker's work: its own pack, built again only when behind, copied out
    install(src, code, gloss, built_on)   the asker's: a fetched pack checked, then put in place atomically
    pack_pictogram_ids(code, gloss), words_pictogram_ids(), pictures_plan(), start_pictures(update)
                                  pictures for Words only: those of the packs' words, not 160 MB of them

A CORPUS REBUILT REBUILDS THE PACK.  When the reading help fetches a pair's
sentences again and the pair has a pack, a build of that pack follows as a task
of its own (serve.py, wordspage.rebuild_after_corpus), with its progress and
Cancel like every build; it never holds up the corpus's own success, and a
build stopped or failed leaves the old pack.  What remains for the learner to
start is what no download here foresees: a dictionary (and what lane I's lists
add) installed after the pack.  The pack records the build stamps of the
corpus and the dictionary it was made from (meta `corpus_built`, `dict_built`),
and `wordpack_stale` compares them, and the files' times, with what is here now.

A PACK FETCHED FROM ANOTHER COMPUTER (meta `fetched_from`, `fetched_from_id`,
`made_at`) was made from THAT computer's corpus.  It is behind when this device
has sentences or a dictionary newer than those it was made from (build it here),
or -- for a device with none -- when the computer that built it last said
(its capabilities' `word_packs`, never a call from here) that its own sentences,
dictionary or pack changed since (fetch it again).  Never heard from: not behind.

Standard library only (wordpack, corpus, lookup and getarasaac are imported
where they are used, so a device without a piece still answers).
"""
import contextlib
import json
import os
import secrets
import shutil
import sqlite3
import sys
import time

LIB = os.path.dirname(os.path.abspath(__file__))
if LIB not in sys.path:
    sys.path.insert(0, LIB)

import languages                                              # noqa: E402
import wordpack                                               # noqa: E402

KIND = "words-pack"            # the job's kind (lib/syncjobs.py KINDS)
PACK_FILE = "pack.words.db"    # the job's one output file
SLACK = 2.0                    # seconds: a file's time this much after the pack's is "after it"


class WordsJobError(ValueError):
    """A request about a pack that cannot be done; the message says why, in plain words."""


# ------------------------------------------------------------------ the pair
def check_pair(code, gloss):
    """(code, gloss) of a pair a pack can be made for, as the pack's file names it
    (`it`, `en`; `ar.egy`, `en`), or WordsJobError.  Never the registry's default
    for a code it does not know: a job naming a language this Parseh lacks would
    build the wrong pack."""
    if not isinstance(code, str) or not isinstance(gloss, str):
        raise WordsJobError("which pair of languages?")
    base, _, var = code.partition(".")
    if base not in languages.LANGS or gloss not in languages.LANGS:
        raise WordsJobError("this Parseh does not know the languages %s and %s" % (code, gloss))
    if var:
        L = languages.LANGS[base]
        if not L.variety_of(var):
            raise WordsJobError("this Parseh does not know the variety %s" % code)
    return code, gloss


def pair_words(code, gloss):
    """"Italian–English", "Egyptian Arabic–English": a pair as the pages say it."""
    base, _, var = code.partition(".")
    L = languages.get_or_default(base)
    return "%s–%s" % ((var and L.variety_name_of(var)) or L.name, languages.get_or_default(gloss).name)


# ------------------------------------------------------------------ is it behind?
def _meta(path):
    """The meta of a pack file, or None when it is no pack this Parseh reads."""
    try:
        c = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    except sqlite3.Error:
        return None
    try:
        return {r[0]: r[1] for r in c.execute("SELECT key, value FROM meta")}
    except sqlite3.Error:
        return None
    finally:
        c.close()


def _mtime(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return None


def _behind(code, gloss, meta, pack_time):
    """Why a pack built HERE is behind what is installed here now, or ""."""
    import corpus
    cpath = corpus.path_for(code, gloss)
    if os.path.isfile(cpath):
        built = (corpus.about(code, gloss) or {}).get("built", "")
        t = _mtime(cpath)
        if built != meta.get("corpus_built", "") or (t and pack_time and t > pack_time + SLACK):
            return "the sentences (the corpus) were fetched again after the pack was built"
    try:
        import lookup
        dpath = lookup.path_for(code)
    except Exception:                                   # noqa: BLE001 -- no dictionary reader: nothing to compare
        dpath = None
    if dpath and os.path.isfile(dpath):
        built = (lookup.about(code) or {}).get("built", "")
        t = _mtime(dpath)
        if not meta.get("dict_built"):
            return "a dictionary was installed after the pack was built"
        if built != meta.get("dict_built", "") or (t and pack_time and t > pack_time + SLACK):
            return "the dictionary was fetched again after the pack was built"
    # A FREQUENCY LIST RANKS THE WORDS (lib/getfreq.py, lane I): one installed, fetched again or removed after the
    # pack moves every word's rank and level.  A CEFR list does not: it only names the bands (lib/wordlevels.py)
    fpath = os.path.join(wordpack.CORPUS_DIR, "%s.freq.txt" % languages.get_or_default(code).key)
    try:
        has = json.loads(meta.get("has") or "{}") or {}
        # read, whether or not it ranked: a list the build left unused (its words not the sentences', wordpack
        # FREQ_COVER) was there all the same, and building again would leave it unused again
        had = bool(has.get("frequency_list")) or "frequency_list_cover" in has
    except (ValueError, AttributeError):
        had = False
    t = _mtime(fpath)
    if t is not None and not had:
        return "a frequency list was installed after the pack was built"
    if t is not None and pack_time and t > pack_time + SLACK:
        return "the frequency list was fetched again after the pack was built"
    if t is None and had:
        return "the frequency list was removed after the pack was built"
    return ""


def _built_here(code):
    """The dictionary's build stamp here, "" when there is none (or no reader for it)."""
    try:
        import lookup
        if os.path.isfile(lookup.path_for(code)):
            return (lookup.about(code) or {}).get("built", "") or ""
    except Exception:                                   # noqa: BLE001 -- no dictionary reader: nothing to compare
        pass
    return ""


def _heard(pid):
    """What the computer `pid` last said of itself (lib/syncjobs.py's cache of
    its capabilities), or None.  Never a call: a page's state must not wait on
    a computer that may be off; the pair's page asks it again in the background."""
    if not pid:
        return None
    try:
        import syncjobs
        return syncjobs.heard_caps(pid)
    except Exception:                                   # noqa: BLE001 -- no jobs here: nothing heard
        return None


def _behind_fetched(code, gloss, meta):
    """Why a pack FETCHED from another computer is behind, and what fits -> (why, "build" | "fetch"),
    or ("", "").  Dates are compared as dates (YYYY-MM-DD): two devices fetch their
    sentences on different days, so a stamp that merely DIFFERS from the pack's says
    nothing here -- only a newer one does."""
    import corpus
    if corpus.available(code, gloss):
        # this device has sentences of its own: judged against them, and built here
        built = (corpus.about(code, gloss) or {}).get("built", "") or ""
        if built and built > (meta.get("corpus_built") or ""):
            return ("the sentences here are newer than those it was built from on %s"
                    % (meta.get("fetched_from") or "another computer")), "build"
        dbuilt = _built_here(code)
        if dbuilt and (not meta.get("dict_built") or dbuilt > meta.get("dict_built")):
            return "the dictionary here is newer than the one it was built with", "build"
        return "", ""
    # no sentences here: what the computer that built it last said of that pair
    who = meta.get("fetched_from") or "the computer that built it"
    row = ((_heard(meta.get("fetched_from_id")) or {}).get("word_packs") or {}).get("%s-%s" % (code, gloss))
    if not isinstance(row, dict):
        return "", ""
    if row.get("corpus_built") and row["corpus_built"] != (meta.get("corpus_built") or ""):
        return "%s has fetched its sentences again since it built this pack" % who, "fetch"
    if row.get("dict_built") and row["dict_built"] != (meta.get("dict_built") or ""):
        return "%s has fetched its dictionary again since it built this pack" % who, "fetch"
    own = row.get("pack") if isinstance(row.get("pack"), dict) else {}
    if own.get("state") in ("behind", "old format"):
        # its own pack is behind what it has (a corpus fetched again the same day, say): so is this copy
        return "%s has newer sentences or a newer dictionary than this pack was built from" % who, "fetch"
    try:
        made, theirs = float(meta.get("made_at") or 0), float(own.get("made_at") or 0)
    except (TypeError, ValueError):
        made = theirs = 0
    if made and theirs > made + SLACK:
        return "%s has built the pack again since" % who, "fetch"
    return "", ""


def pack_state(code, gloss):
    """What the pack of a pair is on this device ->
    {"state": "missing" | "old format" | "current" | "behind",
     "why": "" or a sentence, "action": "" | "build" | "fetch", "built", "size", "words",
     "fetched_from", "fetched_from_id", "fetched_at", "corpus": bool}

    `corpus` says whether this device has the corpus, so whether it can build the
    pack itself; `fetched_from` names the computer that built a fetched one (and
    `fetched_from_id` is its install id, to ask it again); `action` is what brings
    a pack that is behind up to date: built here, or fetched again from there."""
    import corpus
    code, gloss = check_pair(code, gloss)
    path = wordpack.path_for(code, gloss)
    out = {"state": "missing", "why": "", "action": "", "built": "", "size": 0, "words": 0, "fetched_from": "",
           "fetched_from_id": "", "fetched_at": "", "corpus": corpus.available(code, gloss)}
    if not os.path.isfile(path):
        return out
    meta = _meta(path)
    out["size"] = os.path.getsize(path)
    if meta is None or meta.get("format") != str(wordpack.PACK_FORMAT):
        out.update(state="old format", why="it was made by another version of Parseh")
        return out
    out.update(built=meta.get("built", ""), fetched_from=meta.get("fetched_from", ""),
               fetched_from_id=meta.get("fetched_from_id", ""), fetched_at=meta.get("fetched_at", ""))
    with contextlib.suppress(sqlite3.Error):
        c = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
        try:
            out["words"] = c.execute("SELECT COUNT(*) FROM word").fetchone()[0]
        finally:
            c.close()
    if out["fetched_from"]:
        why, action = _behind_fetched(code, gloss, meta)
    else:
        why, action = _behind(code, gloss, meta, _mtime(path)), "build"
    out.update(state="behind" if why else "current", why=why, action=action if why else "")
    return out


def wordpack_stale(code, gloss):
    """"" when the pack here is current (or there is none: missing is not
    behind), else why it should be built again, in words."""
    st = pack_state(code, gloss)
    return st["why"] if st["state"] in ("behind", "old format") else ""


# ------------------------------------------------------------------ the computer's side of the job
def corpora_here():
    """Every pair this computer has a corpus for, named as its pack is (`it-en`)."""
    try:
        import corpus
        return sorted("%s-%s" % (c, g) for c, g in corpus.installed())
    except Exception:                                   # noqa: BLE001 -- a capability is never worth a failure
        return []


# THE SIZE OF A PACK BEFORE IT IS BUILT.  Measured on the owner's data (docs/words.md "The practice pack",
# 3 December 2026): the pack's bytes and the corpus's pairs.  A pack grows with its corpus's pairs, but not
# by one rate: Japanese words carry readings, and a small pair is mostly its dictionary's part (Persian's
# 4 MB from 8,464 pairs).  So a pair measured is scaled by its own rate; a language written without spaces
# by Japanese's; any other by Italian's; and never under the smallest pack measured.
MEASURED_PACKS = {"it-en": (721_766, 29_000_000), "ja-en": (280_448, 48_000_000), "fa-en": (8_464, 4_000_000)}
PACK_FLOOR = 4_000_000


def estimate_size(code, gloss, pairs=None):
    """A pack's size before it is built -> bytes, or None when nothing says it.
    `pairs`: the corpus's pairs (the computer's answer, or this device's corpus);
    without them a measured pair answers its measured size, any other None."""
    key = "%s-%s" % (code, gloss)
    try:
        pairs = int(pairs) if pairs not in (None, "") else None
    except (TypeError, ValueError):
        pairs = None
    if pairs is None:
        return MEASURED_PACKS[key][1] if key in MEASURED_PACKS else None
    if key in MEASURED_PACKS:
        n, size = MEASURED_PACKS[key]
    else:
        base = languages.LANGS.get(code.partition(".")[0])
        n, size = MEASURED_PACKS["ja-en" if base is not None and not base.spaced else "it-en"]
    return max(PACK_FLOOR, int(size / n * pairs))


def packs_here():
    """What this computer says to a device of every pair it has sentences for
    (its capabilities' `word_packs`): {"it-en": {"corpus_built", "dict_built",
    "pairs", "pack": None | {"state", "size", "made_at"}, "dict_fetch"}}.  A device judges by it
    whether a pack it fetched from here is behind, and how big one would be.  `dict_fetch`: the
    bytes this computer downloads first when it builds the pack (a thin pair with no dictionary here,
    build_for_job), 0 when none; the device's sheet says it before anything is asked."""
    import corpus
    out = {}
    for name in corpora_here():
        code, _, gloss = name.rpartition("-")
        with contextlib.suppress(Exception):
            about = corpus.about(code, gloss) or {}
            row = {"corpus_built": about.get("built", "") or "", "dict_built": _built_here(code),
                   "pairs": about.get("pairs", "") or "", "pack": None}
            path = wordpack.path_for(code, gloss)
            if os.path.isfile(path):
                st = pack_state(code, gloss)
                row["pack"] = {"state": st["state"], "size": st["size"], "made_at": _mtime(path) or 0}
            row["dict_fetch"] = 0
            if not (row["pack"] and row["pack"]["state"] == "current"):
                import wordspage
                dp = wordspage.dict_plan(code, gloss) or {}
                if dp.get("fetch"):
                    row["dict_fetch"] = int((dp.get("plan") or {}).get("download") or 0) or None
            out[name] = row
    return out


def can_build(code, gloss):
    """(True, "") when this computer can build the pack of a pair, else (False, why)."""
    try:
        code, gloss = check_pair(code, gloss)
    except WordsJobError as e:
        return False, str(e)
    import corpus
    if not corpus.available(code, gloss):
        return False, "this computer has no %s sentences (corpus): get them on its reading-help page first" \
            % pair_words(code, gloss)
    return True, ""


def build_for_job(args, workdir, say, progress=None, stopped=None):
    """The taker's work -> (the copy of the pack in `workdir`, what it says of itself).

    This computer's own pack is used as it is when it is current -- the computer
    studies with it too, and a build is minutes -- and built again first when it
    is missing or behind.  The copy is what travels: the computer may rebuild its
    own while the device is still fetching."""
    code, gloss = check_pair((args or {}).get("lang"), (args or {}).get("gloss"))
    ok, why = can_build(code, gloss)
    if not ok:
        raise WordsJobError(why)
    st = pack_state(code, gloss)
    if st["state"] != "current" or st["fetched_from"]:
        say("building the practice pack of %s…" % pair_words(code, gloss))

        def meter(done, total=None, _phase=None):
            if progress:
                progress(done, total)
        # a thin pair's missing dictionary, then its frequency list, come first, as on the pair's page
        # (lib/wordspage.py fetch_dict_for_pack, lib/getfreq.py fetch_for_pack); this computer's network, never
        # the device's, and the pack is built without them when they cannot come.  The device's sheet said the
        # dictionary's size before it asked (packs_here's `dict_fetch`)
        import getfreq
        import wordspage
        wordspage.fetch_dict_for_pack(code, gloss, say=say, progress=meter, cancel=stopped)
        getfreq.fetch_for_pack(code, gloss, say=say, progress=meter, cancel=stopped)
        wordpack.build(code, gloss, say=lambda *_a: None, progress=meter, cancel=stopped)
    else:
        say("the practice pack is current here: sending it")
    os.makedirs(workdir, exist_ok=True)
    out = os.path.join(workdir, PACK_FILE)
    shutil.copyfile(wordpack.path_for(code, gloss), out)
    meta = _meta(out) or {}
    # `made_at`: when this computer's pack was written; the device keeps it, and calls its copy behind once
    # this computer says (packs_here) that its own was written again after
    return out, {"lang": code, "gloss": gloss, "built": meta.get("built", ""), "size": os.path.getsize(out),
                 "made_at": _mtime(wordpack.path_for(code, gloss)) or 0}


# ------------------------------------------------------------------ the device's side: installing it
def install(src, code, gloss, built_on="", built_by="", made_at=0):
    """A pack fetched from another computer, put where this device's door reads
    it -> its path.  Checked first (a pack of this format, of this very pair,
    whole), then copied beside the old one under a hidden name, told where it
    came from (meta `fetched_from`, `fetched_at`; `fetched_from_id`, the
    computer's install id, and `made_at`, when it wrote its own, by which a
    later answer of that computer says this copy is behind), flushed, and swapped in with
    one os.replace: a learner studying meanwhile reads the old pack or the new,
    never half of one.  WordsJobError, and nothing touched, when it is not one."""
    code, gloss = check_pair(code, gloss)
    L, G = languages.get_or_default(code), languages.get_or_default(gloss)
    meta = _meta(src)
    if meta is None or meta.get("format") != str(wordpack.PACK_FORMAT):
        raise WordsJobError("what arrived is not a practice pack this Parseh reads")
    if meta.get("lang") != L.key or meta.get("gloss") != G.code:
        raise WordsJobError("what arrived is the pack of another pair (%s-%s)"
                            % (meta.get("lang"), meta.get("gloss")))
    dest = wordpack.path_for(code, gloss)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = os.path.join(os.path.dirname(dest), ".%s.%s.part" % (os.path.basename(dest), secrets.token_hex(4)))
    try:
        shutil.copyfile(src, tmp)
        c = sqlite3.connect(tmp)
        try:
            ok = c.execute("PRAGMA quick_check").fetchone()
            if not ok or ok[0] != "ok":
                raise WordsJobError("the pack arrived damaged")
            c.executemany("INSERT OR REPLACE INTO meta VALUES (?, ?)",
                          (("fetched_from", built_on or "another computer"),
                           ("fetched_from_id", str(built_by or "")),
                           ("made_at", str(made_at or "")),
                           ("fetched_at", time.strftime("%Y-%m-%d %H:%M"))))
            c.commit()
        finally:
            c.close()
        with open(tmp, "rb+") as fh:
            os.fsync(fh.fileno())
        os.replace(tmp, dest)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return dest


# ------------------------------------------------------------------ pictures for Words only
def _pict_ids(path):
    try:
        c = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    except sqlite3.Error:
        return set()
    try:
        r = c.execute("SELECT value FROM meta WHERE key = 'format'").fetchone()
        if not r or r[0] != str(wordpack.PACK_FORMAT):
            return set()
        return {int(p) for (p,) in c.execute("SELECT DISTINCT pid FROM pict") if isinstance(p, int) and p > 0}
    except sqlite3.Error:
        return set()
    finally:
        c.close()


def pack_pictogram_ids(code, gloss):
    """The ARASAAC pictograms the pack of a pair names (its `pict` table), sorted."""
    code, gloss = check_pair(code, gloss)
    return sorted(_pict_ids(wordpack.path_for(code, gloss)))


def _packs():
    """[(pair name, path)] of every pack on this device."""
    try:
        names = sorted(os.listdir(wordpack.CORPUS_DIR))
    except OSError:
        return []
    return [(n[:-len(".words.db")], os.path.join(wordpack.CORPUS_DIR, n)) for n in names
            if n.endswith(".words.db") and not n.startswith(".")]


def words_pictogram_ids():
    """Every pictogram any pack here names, sorted: what "pictures for Words only" fetches."""
    out = set()
    for _name, path in _packs():
        out |= _pict_ids(path)
    return sorted(out)


def _picture_locales():
    """The word lists fetched with those pictures: English (the studio's) and every
    pack's language ARASAAC offers."""
    import getarasaac
    out = [getarasaac.BASE_LOCALE]
    for name, _path in _packs():
        base = name.rpartition("-")[0].partition(".")[0]
        with contextlib.suppress(Exception):
            if base not in out and getarasaac.offered(base)[0]:
                out.append(base)
    return out


def pictures_plan():
    """What "pictures for Words only" would fetch -> {"ids", "locales", "resolution", "plan"}:
    the size before, measured, as every download of Settings says it."""
    import download
    import getarasaac
    ids = words_pictogram_ids()
    res = getarasaac.manifest().get("resolution") or getarasaac.DEFAULT_RESOLUTION
    mean = getarasaac.MEASURED["png"][res]
    plan = download.plan(download=len(ids) * mean, measured=True, kept=len(ids) * mean)
    return {"ids": len(ids), "locales": _picture_locales(), "resolution": res, "plan": plan}


def start_pictures(update=False):
    """Fetch (or, `update`, look again at) the pictures of the packs' words only,
    as the Settings job getarasaac.start runs -> (answer, HTTP status)."""
    import getarasaac
    ids = words_pictogram_ids()
    if not ids:
        return {"ok": False, "error": "No practice pack here names a pictogram yet: get a pack first, "
                "on the Words page.", "code": "no-pack"}, 400
    res = getarasaac.manifest().get("resolution") or getarasaac.DEFAULT_RESOLUTION
    return getarasaac.start(_picture_locales(), res, ids=ids, refresh=bool(update))


def about_job(rec):
    """What a finished pack job says, for its notification."""
    a = (rec or {}).get("args") or {}
    try:
        return "The practice pack of %s" % pair_words(a.get("lang") or "", a.get("gloss") or "")
    except Exception:                                   # noqa: BLE001
        return "The practice pack"
