# SPDX-License-Identifier: GPL-3.0-or-later
"""The Words door's practice pack on a device (a0.8.0; docs/words.md "The pack on a device").

A PACK IS ASSEMBLED ON A COMPUTER ONLY (the brief after the second evaluation, workstream 6).  A device -- an
install in the app mode -- never builds one, whatever it holds: it gets the pack of a paired computer, and the sync
keeps it up to date (lib/syncpacks.py).  This module is what both sides share:

    pack_state(code, gloss)       what the pack here is: missing, of another format, current or behind, why,
                                  and the action that fits ("build" on a computer; "sync" on a device, whose newer
                                  pack comes with the next sync)
    wordpack_stale(code, gloss)   "" when the pack here is current, else why it is behind, in words
    can_build(code, gloss)        (bool, why): never on a device
    install(src, code, gloss, built_on, built_by, made_at)   a fetched pack checked, then put in place atomically
    pack_pictogram_ids(code, gloss), words_pictogram_ids(), pictures_plan(), start_pictures(update)
                                  pictures for Words only: those of the packs' words, not 160 MB of them

A CORPUS REBUILT REBUILDS THE PACK, on a computer.  When the reading help fetches a pair's sentences again and
the pair has a pack, a build of that pack follows as a task of its own (serve.py, wordspage.rebuild_after_corpus),
with its progress and Cancel like every build; it never holds up the corpus's own success, and a build stopped or
failed leaves the old pack.  What remains for the learner to start is what no download here foresees: a
dictionary (and what lane I's lists add) installed after the pack.  The pack records the build stamps of the
corpus and the dictionary it was made from (meta `corpus_built`, `dict_built`), and `wordpack_stale` compares
them, and the files' times, with what is here now.  A device's sentences serve its reading help only.

A PACK FETCHED FROM A COMPUTER (meta `fetched_from`, `fetched_from_id`, `made_at`) is behind on a device when that
computer offered a newer one at its last sync (lib/syncpacks.py newer) -- which that very sync replaces, unless a
rule held it back (room, mobile data): then the page says why, and the next sync tries again.

Standard library only (wordpack, corpus, lookup, syncpacks and getarasaac are imported where they are used, so a
device without a piece still answers).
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


def assembled(meta, path):
    """When the pack was assembled: its file's time, or -- once its machine readings were written into it, which
    changes that time (lib/wordmachine.py) -- the time kept in its meta `assembled_at` before they were."""
    try:
        return float((meta or {}).get("assembled_at") or "") or _mtime(path)
    except (TypeError, ValueError):
        return _mtime(path)


def _written_behind(code, gloss, meta):
    """Why the pair's written file makes a pack built here behind, or ""."""
    if not (wordpack.RULE_WRITTEN_SENSES or wordpack.RULE_WRITTEN_UNITS):
        return ""
    try:
        import writtensource
        now = writtensource.stamp(code, gloss)
        was = (json.loads(meta.get("has") or "{}") or {}).get("written") or {}
    except Exception:                                   # noqa: BLE001 -- nothing to compare
        return ""
    if not now:
        # the file taken away (a0.8.7, lane written-words): a pack built with it still teaches what it gave
        return "the written entries (an AI model's) were taken away after the pack was built" if was.get("digest") else ""
    if was.get("digest") == now["digest"]:
        return ""
    if was.get("digest"):
        return "the written entries (an AI model's) were enlarged or changed after the pack was built"
    return "written entries (an AI model's) came with Parseh after the pack was built"


def _behind(code, gloss, meta, pack_time):
    """Why a pack built HERE is behind what is installed here now, or ""."""
    import corpus
    old = wordpack.rules_lacked(meta)
    if old:
        # BUILT BY OLDER RULES (wordpack.PACK_RULES): the same format, read as it is, but a word may be taught
        # there with a meaning its sentence does not have (rules 1, a0.8.1, workstream 3), or with what the
        # a0.8.3 fixes of the Words evaluation took out (rules 2), or without what the owner's answers of
        # 2026-12-11 gave back (rules 3)
        return old
    # WHAT PARSEH MAKES IT WITH MOVED (lib/madeof.py): the lookup rules, the spoken tables, the blocked sentences ... each
    # by what its files say, as the pack recorded them (meta `made_of`); a pack without the record says nothing
    import madeof
    L = languages.get_or_default(code)
    moved = madeof.changed(meta.get(madeof.KEY), madeof.pack(L.key, gloss)) if meta.get(madeof.KEY) else []
    if moved:
        return madeof.why(moved, L.name)
    cpath = corpus.path_for(code, gloss)
    if os.path.isfile(cpath):
        built = (corpus.about(code, gloss) or {}).get("built", "")
        t = _mtime(cpath)
        # CUT INTO WORDS AGAIN where they are (lib/recut.py, Chinese and Japanese): the same sentences, other words
        if corpus.cut_rules(code, gloss) != int(meta.get("corpus_cut") or 1) and built == meta.get("corpus_built", ""):
            return "the sentences were cut into words again after the pack was built"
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
    # THE WRITTEN ENTRIES GREW (a0.8.7, lane written-use; wordpack RULE_WRITTEN_SENSES): the pair's written file is
    # recorded by the digest of its bytes (meta has.written); a Parseh that ships it larger or changed makes the pack
    # behind, and building it again takes the new entries in: no code names a file or a language
    why = _written_behind(code, gloss, meta)
    if why:
        return why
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
    # YOUR BOOKS AND VIDEOS MOVED (a0.8.5, own books first A4): a book or video glossed, changed or removed after the
    # build gives the pack no new sentence until it is built again -- the pack records what it read (meta
    # shelf_read), and the shelf is read again to compare; one the pair leaves out of the build does not count
    if meta.get("shelf_read"):
        try:
            import wordstore
            choice = wordstore.settings(code, gloss).get("shelf_build")
        except Exception:                                   # noqa: BLE001 -- no store: everything is used
            choice = None
        moved = wordpack.shelf_moved(meta, wordpack.shelf_fingerprint(code, gloss), choice)
        if moved:
            # each title isolated (U+2068 .. U+2069): Persian titles in a list do not turn its commas around
            return "your books and videos changed after the pack was built (%s)" % ", ".join(
                "\u2068%s\u2069" % t for t in moved[:5]) + (
                " and %d more" % (len(moved) - 5) if len(moved) > 5 else "")
    return ""


def _unread(c, code):
    """THE SENTENCES WHOSE TRANSLITERATION LINE KEEPS A GAP (a0.8.3, workstream A), for the pair's page: a Persian or
    Arabic pack's `reading` table -> {"lines", "of", "by_analyzer", "analyzer": "" | "installed" | "not installed"}, or
    None for a pack without the table (another language, or built before it).  `analyzer` is said only where the
    language's analyzer reads the line's words (lib/wordsound.py: Arabic) and the pack was built without it."""
    import wordsound
    try:
        lines = c.execute("SELECT COUNT(DISTINCT src_h) FROM reading WHERE sound = ''").fetchone()[0]
        read = c.execute("SELECT COUNT(*) FROM reading WHERE sound != ''").fetchone()[0]
    except sqlite3.Error:
        return None
    if not wordsound.has_table(code):
        return None
    of = c.execute("SELECT COUNT(DISTINCT src) FROM sent").fetchone()[0]
    out = {"lines": lines, "of": of, "by_analyzer": read, "analyzer": ""}
    # a0.8.5 (the seven points, A7): the share of words as well, from the same function as the line (meta
    # `line_words`, a pack of rules 6); a pack built before says the sentences only
    try:
        row = c.execute("SELECT value FROM meta WHERE key = 'line_words'").fetchone()
        lw = json.loads(row[0]) if row else None
    except (sqlite3.Error, ValueError, TypeError):
        lw = None
    if lw and lw.get("words"):
        out["words"], out["word_gaps"] = int(lw["words"]), int(lw.get("gaps") or 0)
    if wordsound.reads_by_analyzer(code) and not read and lines:
        try:
            import analyzer
            out["analyzer"] = "installed" if analyzer.available(code) else "not installed"
        except Exception:
            out["analyzer"] = "not installed"
    return out


def pack_state(code, gloss):
    """What the pack of a pair is here ->
    {"state": "missing" | "old format" | "current" | "behind",
     "why": "" or a sentence, "action": "" | "build" | "sync", "built", "size", "words",
     "fetched_from", "fetched_from_id", "fetched_at", "corpus": bool, "unread": _unread's (a computer's only)}

    `corpus` says whether this Parseh has the pair's sentences; `fetched_from` names the computer a device's pack
    came from (and `fetched_from_id` is its install id); `action` is what brings a pack that is behind up to date:
    built again here (a computer), the next sync with that computer (a device, which never builds), or -- a
    fetched pack built by older rules (wordpack.PACK_RULES) whose computer offers nothing newer, on a device --
    "maker": that computer must assemble it again (a0.8.3)."""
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
    # WHETHER THE SENTENCE MODEL BUILT IT (a0.8.5, meta `model`; absent before a0.8.5): {"used": bool}
    try:
        out["model"] = {"used": bool((json.loads(meta.get("model") or "{}") or {}).get("used"))}
    except (ValueError, AttributeError):
        out["model"] = {"used": False}
    # WHETHER THE WORD ANALYZER BUILT IT (a0.8.5, the function-words brief: meta `has` holds "roles" where the build
    # read its sentences with the analyzer, the count of the readings kept): {"used": bool}
    try:
        out["analyzer"] = {"used": "roles" in (json.loads(meta.get("has") or "{}") or {})}
    except (ValueError, TypeError):
        out["analyzer"] = {"used": False}
    with contextlib.suppress(sqlite3.Error):
        c = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
        try:
            out["words"] = c.execute("SELECT COUNT(*) FROM word").fetchone()[0]
            if not _device():
                out["unread"] = _unread(c, code)
        finally:
            c.close()
    if _device() or meta.get("fetched_from_id"):
        # a device never builds: its pack is behind only the newer one its computer offered (lib/syncpacks.py).  So
        # is a pack a computer FETCHED from another (a0.8.2): it follows the computer that made it, and what this
        # computer's own sentences or dictionary say of it is beside the point -- it was not made from them
        import syncpacks
        why, action = syncpacks.newer(code, gloss, meta), "sync"
        old = "" if why else wordpack.rules_lacked(meta)
        if old and _device():
            # A FETCHED PACK BUILT BY OLDER RULES (a0.8.3), whose computer offers nothing newer: the rules travel
            # inside the pack's meta, so the copy says what its maker's would.  A device cannot build: the
            # computer that made it must assemble it again (action "maker"), and the sync then brings it
            why, action = "%s; %s must assemble it again, and the new one comes with the sync" % (
                old, meta.get("fetched_from") or "the computer it came from"), "maker"
        elif old:
            # a computer that fetched it can build it again here, from its own sentences
            why, action = old, "build"
    else:
        why, action = _behind(code, gloss, meta, assembled(meta, path)), "build"
    out.update(state="behind" if why else "current", why=why, action=action if why else "")
    return out


def wordpack_stale(code, gloss):
    """"" when the pack here is current (or there is none: missing is not
    behind), else why it should be built again, in words."""
    st = pack_state(code, gloss)
    return st["why"] if st["state"] in ("behind", "old format") else ""


# ------------------------------------------------------------------ who builds
def _device():
    """True on a device (the app mode): it never builds a pack (lib/syncpacks.py is_device)."""
    import syncpacks
    return syncpacks.is_device()


def can_build(code, gloss):
    """(True, "") when this Parseh can build the pack of a pair, else (False, why).  Never a device."""
    try:
        code, gloss = check_pair(code, gloss)
    except WordsJobError as e:
        return False, str(e)
    if _device():
        return False, "a practice pack is made on a computer, and comes to this device from a paired one"
    import corpus
    if not corpus.available(code, gloss):
        return False, "this computer has no %s sentences (corpus): get them on its reading-help page first" \
            % pair_words(code, gloss)
    return True, ""


# ------------------------------------------------------------------ deleting a pack (a0.8.2)
def delete(code, gloss):
    """The pair's practice pack removed from this Parseh -> the bytes freed (0 when there was none).  The owner
    (a0.8.2): "another missing thing is the ability to delete a built [pack] (currently we can only rebuild it)".

    Only the pack goes.  A word's progress is kept by the word (wordstore), the pair's settings and its sentences
    (the corpus, which the reading help uses too) stay, so building it again -- or getting it again from a computer
    -- takes the study up where it was.  On a device it is then a pair the device does not have: the sync brings
    it back only on a tap (lib/syncpacks.py).  WordsJobError while the pack is being built or fetched."""
    code, gloss = check_pair(code, gloss)
    import syncpacks
    import tasks
    import wordstore
    pair = wordstore.pair_name(code, gloss)
    for t in tasks.find(kind="words", pair=pair) + tasks.find(kind="wordmachine", pair=pair):
        if t.get("state") in ("running", "waiting") and t.get("kind") == "wordmachine":
            raise WordsJobError("the pack's machine readings are being made: stop them, then delete it")
        if t.get("state") in ("running", "waiting"):
            raise WordsJobError("the pack is being %s: wait for it to end, or cancel it, then delete it"
                                % ("fetched" if t.get("get_from") else "built"))
    path = wordpack.path_for(code, gloss)
    try:
        size = os.path.getsize(path)
    except OSError:
        return 0
    try:
        os.remove(path)
    except OSError as e:
        raise WordsJobError("the pack could not be deleted (%s): close what studies it and try again"
                            % (e.strerror or e))
    syncpacks.forget_held(code, gloss)
    return size


# ------------------------------------------------------------------ the device's side: installing it
def install(src, code, gloss, built_on="", built_by="", made_at=0, source_sha=""):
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
                           # the sha of the pack its maker built: this copy's own bytes differ (this meta), and
                           # a copy is known as the same pack by it (lib/syncpacks.py offers, a0.8.2)
                           ("source_sha", str(source_sha or "")),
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
