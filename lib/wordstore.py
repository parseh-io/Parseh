#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The Words door's personal state, and what to study next.

    words/<code>-<gloss>/
        pair.json              {"settings": {sparse}, "placement": {"rank": N, "at": iso}}
        blocked.json           {"refs": {ref: {"at": iso, "src": "...", "said"?: a chunk's own text}}}
        schedule/<file>.json   one word or one sense of it (docs/words.md "The store")
        undo/<id>.json         a0.8.4: what a reset or a forgetting deleted, kept UNDO_DAYS here (never synced)
        here.json              a0.8.4: {"reset_at": iso} after a reset on this device only (never synced)

THE DOOR STORES ONE SCHEDULE PER WORD AND NOTHING ELSE.  Exercises are drawn
fresh from the practice pack every time (lib/wordgen.py); what a learner has
done is these files, keyed by words and never by ids, so a rebuilt pack -- or
another device's pack, built over another corpus at another date -- finds them
all again.  Every answer is written at once (a temp file, then os.replace): an
engine Android stops a moment later loses nothing.  A file is written only once
a word has been answered, or added by hand; no file means "not studied yet".

THE API (every time is `now`, a timezone-aware datetime; nothing here reads the
clock except _clock() when a caller passes None, as decks.py does):

    next(code, gloss, filter, now, skip=())       what to study now, with its exercise
    answer(code, gloss, unit, outcome, now, reps)  one answer: rating, schedule, history, splits
    hub_counts(code, gloss, now), hub_stats(now)   the due count of a pair, of the door
    levels(code, gloss, now), topics(code, gloss, now)   the rows of the door's page
    add_word(code, gloss, text), add_confirm(...), bring_forward(...)   adding by hand
    study_again(code, gloss, unit, now), study_again_undo(code, gloss, copy_id, now)   a word back to learning (a0.8.5)
    cram_plan(code, gloss, topic), cram(...), cram_exercise(...), cram_answer(...)   review that writes nothing (a0.8.5)
    block(code, gloss, ref, src, now), blocked(code, gloss)              Bad sentence
    placement_items(code, gloss, seed), placement_done(code, gloss, answers, now)
    word_page(code, gloss, key)                    a word's page
    settings(code, gloss), set_settings(code, gloss, changes)
    word_list(code, gloss, q, stage, level, topic, order, offset, limit, now)   Your words (a0.8.4)
    forget(code, gloss, key, unit, now, quiet), reset(code, gloss, now, quiet, by)   and their *_plan
    bring_back(code, gloss, copy_id, now), forgotten(...), resets(...)   undoing them, on this device
    placement_rank(code, gloss)                    the placement marker as this device counts it

`filter` (next, and the counts of a level or topic) is a dict:
    {}                       every level, the commonest first
    {"level": 2}             one level;  {"levels": [2, 3]} several
    {"topic": "noun.food"}   one topic (a pack topic name), with levels too if given
    {"added": true}          the words added by hand only
    {"below": true}          also the words below the placement marker
A missing pack is never an exception: the answer is {"state": "no pack", ...}.

THE ORDER OF A SESSION (specification, "Scheduling, sessions and settings"):
the words added by hand and waiting first, whatever the filter (outside the
day's new-word limit), then the words studied again (study_again, a0.8.5: even
past the day's review limit), then today's reviews and due learning steps (srs.queue
over the pair's files, with the door's own limits), then new words, up to
new_per_day, ordered by the curriculum rule -- the word that makes the most pack
sentences fully readable given the words the learner knows -- then, with nothing
else left, learning steps ahead of time.  A filter holds for all but the first:
the reviews, the new words, the words ahead and the counts are the filter's.
"""
import bisect
import hashlib
import json
import os
import collections
import re
import random
import secrets
import sqlite3
import sys
import threading
import unicodedata
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "markdown", "app"))
import languages                                              # noqa: E402
import onewriter                                              # noqa: E402
import topicorder                                             # noqa: E402
import wordgen                                                # noqa: E402
import wordsense                                              # noqa: E402
import wordpack                                               # noqa: E402
import srs                                                    # noqa: E402
import storeguard                                             # noqa: E402

try:
    import synctouch                                          # noqa: E402
except ImportError:                                           # pragma: no cover
    synctouch = None

WORDS_DIR = os.path.join(ROOT, "words")
# THE SHAPE OF words/ (lib/version.py, parseh-words; a0.8.7): pair.json, schedule/, sets/, sentences/, undo/,
# blocked.json and here.json as this module writes them.  The files carry no number of their own; this one says the
# shape a Parseh writes, so an update that changes it copies words/ first and one going back is warned.
WORDS_FORMAT = 1

DEFAULTS = {"direction": "production", "new_per_day": 20, "reviews_per_day": 200,
            "build_sentence": False, "full_sentence": True, "typed": True, "pictures": True,
            "lowest_source": 6, "reading": "cards", "cards": "typed", "line_sound": "written",
            # a0.8.1, lane D: the types of exercise unticked on the pair's page (workstream 6; wordgen.TYPES)
            "types_off": [],
            # a0.8.1, lane D: how the pair is practised (workstream 7): the door's own way, or recall
            "practice": "door",
            # a0.8.3, item 8: which glossed books and videos the build uses, and which of those the pack holds the
            # study uses (wordpack.shelf_choice; docs/words.md "Which books and videos a pack uses")
            "shelf_build": wordpack.SHELF_ALL, "shelf_study": wordpack.SHELF_ALL,
            # a0.8.5: Cram…'s last choice, the sheet's pre-selected one: the words met (True) or every word (False)
            "cram_met": True,
            # a0.8.5 (the sentence-model brief, E): the pair page's tick "Build with the sentence model", on by
            # default; read at the build only where the model is installed (wordspage._build_work)
            "sentence_model": True,
            # a0.8.5 (the seven points, point 6): "Your sentences first", his own sentences first in the draw
            # (wordgen.SOURCE_PLACE); off, among the others
            "own_sentences_first": True,
            # a0.8.5 (the seven points, point 5): WHAT TO STUDY, a topic and levels chosen together, one choice per
            # pair, studied by next() when the page names no filter of its own: {"topic", "levels", "only"}; {} is
            # every topic at every level (choices(), study_choice())
            "study_choice": {}}
# THE SCALE A STORED "lowest source" IS ON: 6 since sentences with no translation came in as source 5
# (a0.8.0 improvements), when the word alone moved from 5 to 6.  A pair file without this mark was written
# on the older scale of five, where a stored 5 meant "everything": it is read as 6.
SOURCE_SCALE = 6
# a0.8.5 (the transliteration brief, C): the transliteration line as written or as spoken, the card's "Written |
# Spoken" switch, kept per pair (pair.json travels with sync)
_CHOICES = {"direction": ("production", "comprehension"), "reading": ("cards", "always", "off"),
            "cards": ("typed", "flip"), "practice": ("door", "recall"), "line_sound": ("written", "spoken")}
_BOOLS = ("build_sentence", "full_sentence", "typed", "pictures", "cram_met", "sentence_model",
          "own_sentences_first")

RESULTS = ("right", "hint", "wrong", "typo", "near", "self")
TOPIC_MIN = 20                 # words with sentences for a topic to be offered
# THE NEXT WORD IS DRAWN (a0.8.5; the owner: "Random, commoner
# likelier"): the lowest level's waiting words in the order of their rank, the one at place i with weight
# 1 / (i + NEW_SPREAD) -- the commonest about twice as likely as the twentieth, every word of the level possible; a
# review drawn among those due, each as likely; the draw seeded from the pair's state (draw_seed)
NEW_SPREAD = 20
COMPOUND_EVERY = 10            # D7 (a0.8.4): a compound of the learner's level once in every this many new words
PLACEMENT_ITEMS = 12
EVIDENCE = 3                   # failed answers on one translation that split it off


class WordsError(ValueError):
    """A request the store cannot do; the message says why, in plain words."""


class Conflict(WordsError):
    """The answer is to a state the word has already left (another tab, a resent request)."""

    def __init__(self, message, reason):
        super().__init__(message)
        self.reason = reason


# ---------------------------------------------------------------- files

def _wall():
    """The one read of the clock, for a caller that passes no `now` (tests replace it)."""
    return datetime.now().astimezone()


def _clock(now=None):
    if now is None:
        return _wall()
    if not isinstance(now, datetime) or now.utcoffset() is None:
        raise ValueError("now must be a timezone-aware datetime")
    return now


def _stamp(now):
    return now.isoformat(timespec="microseconds")


def pair_name(code, gloss):
    """`it-en`, `ar.egy-en`: the folder of a pair, named as its pack is."""
    return "%s-%s" % (languages.get_or_default(code).key, languages.get_or_default(gloss).code)


def pair_ok(name):
    """Whether a folder's name is a pair this Parseh can study: two languages of the registry, not one twice
    (`en-en`, `ar.egy-ar`), named as pair_name names it.  The door, the hub's count and the sync's walker skip
    every other folder and leave it as it is (a0.8.1, workstream 8; docs/words.md "Choosing the pair")."""
    code, _, gloss = (name or "").rpartition("-")
    if not code:
        return False
    try:
        L, G = languages.get(code), languages.get(gloss)
    except KeyError:
        return False
    return L.code != G.code and pair_name(code, gloss) == name


def pair_dir(code, gloss):
    return os.path.join(WORDS_DIR, pair_name(code, gloss))


def file_of(key):
    """The schedule file's name of a unit key: the key in UTF-8, percent-encoded
    with nothing left as it is but ASCII letters and digits, and `.json`.  So
    `cane|dog` is `cane%7Cdog.json` and every script is a safe file name on
    every file system (no case folding can merge two keys: capitals never occur
    in a folded key, and a percent sign is itself encoded)."""
    out = []
    for b in key.encode("utf-8"):
        c = chr(b)
        out.append(c if (c.isascii() and c.isalnum()) else "%%%02X" % b)
    return "".join(out) + ".json"


def key_of(name):
    """The unit key of a schedule file's name (file_of's inverse), or None."""
    if not name.endswith(".json") or name.startswith("."):
        return None
    raw = name[:-5]
    try:
        out, i = bytearray(), 0
        while i < len(raw):
            if raw[i] == "%":
                out.append(int(raw[i + 1:i + 3], 16))
                i += 3
            else:
                out.append(ord(raw[i]))
                i += 1
        return out.decode("utf-8")
    except (ValueError, IndexError, UnicodeDecodeError):
        return None


def _write_json(path, obj):
    """Atomic: a sibling temp file, flushed to the disk, then os.replace."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = os.path.join(os.path.dirname(path), ".%s.%s.tmp" % (os.path.basename(path), secrets.token_hex(4)))
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(obj, ensure_ascii=False, indent=1) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    if synctouch is not None:
        synctouch.touch(path)


def _write_many(items):
    """MANY FILES AT ONCE, each as atomic as _write_json: every temp file written, all flushed to the disk together
    (_flush_all: each file's own data, never the whole filesystem's), then each put in place, and last the folders,
    which hold the names (storeguard._sync_dir).  An fsync a file one after another cost 30 to 90 ms each on this computer's disk (bringing back a reset of 313 words: 15 to 30 s, and
    the pair's page gave up waiting).  `items`: [(path, obj)]."""
    done = []
    try:
        for path, obj in items:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp = os.path.join(os.path.dirname(path), ".%s.%s.tmp" % (os.path.basename(path), secrets.token_hex(4)))
            done.append((path, tmp))
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(obj, ensure_ascii=False, indent=1) + "\n")
        if done:
            _flush_all([tmp for _path, tmp in done])
        for path, tmp in done:
            os.replace(tmp, path)
        for folder in dict.fromkeys(os.path.dirname(path) for path, _tmp in done):
            storeguard._sync_dir(folder)
    finally:
        for _path, tmp in done:
            if os.path.exists(tmp):
                os.unlink(tmp)
    if synctouch is not None:
        for path, _tmp in done:
            synctouch.touch(path)


def _flush_all(paths):
    """Put the data of every file in `paths` on the disk: theirs, and never the whole filesystem's.  A flush of the
    filesystem (syncfs, os.sync) waits for every other program's writes left in the page cache -- 4 to 8 s for ONE
    word brought back here while the disk was busy (tests/test_words_list.py TheDisk) -- and the pair's lock is held
    meanwhile.
    Their data goes out together where the system can (Linux: _write_out, the disk's queue sorting it), then EACH file
    has its own fsync, eight at a time.  Its own, not one for all, as it was until a0.8.8: the fsync of one file holds
    the others only where one journal holds every file (ext4); on btrfs it says nothing of them, and a power cut could
    lose words said to be back.  (A Mac's fsync is the writeout; one F_FULLFSYNC of the last then flushes its disk's
    cache.)"""
    if not paths:
        return
    _write_out(paths)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(min(8, len(paths))) as pool:
        list(pool.map(_fsync, paths))
    try:
        import fcntl
        full = getattr(fcntl, "F_FULLFSYNC", None)
    except ImportError:
        full = None
    if full is not None:
        fd = os.open(paths[-1], os.O_RDWR)
        try:
            fcntl.fcntl(fd, full)
        except OSError:
            pass
        finally:
            os.close(fd)


def _fsync(path):
    fd = os.open(path, os.O_RDWR)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


_SRF = []


def _write_out(paths):
    """Linux's sync_file_range(WAIT_BEFORE | WRITE | WAIT_AFTER) on each file: its data on the disk, its metadata
    left to the file's own fsync after.  False (nothing assumed done) where there is none, or a file refuses it."""
    if not sys.platform.startswith("linux"):
        return False
    if not _SRF:
        try:
            import ctypes
            libc = ctypes.CDLL(None, use_errno=True)
            f = libc.sync_file_range
            f.argtypes = [ctypes.c_int, ctypes.c_int64, ctypes.c_int64, ctypes.c_uint]
            f.restype = ctypes.c_int
            _SRF.append(f)
        except (OSError, AttributeError, ImportError):
            _SRF.append(None)
    f = _SRF[0]
    if f is None:
        return False
    for p in paths:
        fd = os.open(p, os.O_RDONLY)
        try:
            if f(fd, 0, 0, 1 | 2 | 4) != 0:
                return False
        finally:
            os.close(fd)
    return True


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError, RecursionError):
        return None
    return data if isinstance(data, dict) else None


_LOCKS = {}
_LOCKS_GUARD = threading.Lock()


def _lock(d):
    """The one lock of a pair's folder, of this process and of any other Parseh on it (lib/onewriter.py): a hidden
    file beside the folder."""
    with _LOCKS_GUARD:
        got = _LOCKS.get(d)
        if got is None:
            got = _LOCKS[d] = onewriter.beside(d)
        return got


# THE SCHEDULES OF A PAIR, READ ONCE.  A phone's hub asks for the due count often
# and a pair may hold thousands of files: they are kept in memory and a file is
# read again only when its size or time on disk changed -- so a file synced in
# from another device is seen at the next call, and an unchanged pair costs one
# directory listing.
_SCHED = {}


def _schedules(d):
    """{key: schedule} of a pair folder (cached; callers must not change them)."""
    sdir = os.path.join(d, "schedule")
    cache = _SCHED.setdefault(sdir, {})
    seen = set()
    try:
        entries = list(os.scandir(sdir))
    except OSError:
        entries = []
    for e in entries:
        key = key_of(e.name)
        if key is None:
            continue
        try:
            st = e.stat()
        except OSError:
            continue
        seen.add(e.name)
        mark = (st.st_mtime_ns, st.st_size)
        got = cache.get(e.name)
        if got is None or got[0] != mark:
            data = _read_json(e.path)
            if data is None:
                cache.pop(e.name, None)
                continue
            data["key"] = key           # the name decides, whatever the file says
            if not isinstance(data.get("state"), dict):
                data["state"] = srs.new_state()
            if not isinstance(data.get("history"), list):
                data["history"] = []
            cache[e.name] = (mark, data)
    for name in list(cache):
        if name not in seen:
            del cache[name]
    return {v[1]["key"]: v[1] for v in cache.values()}


def _read_sched(d, key):
    data = _read_json(os.path.join(d, "schedule", file_of(key)))
    if data is None:
        return None
    data["key"] = key
    if not isinstance(data.get("state"), dict):
        data["state"] = srs.new_state()
    if not isinstance(data.get("history"), list):
        data["history"] = []
    return data


def _write_sched(d, sched):
    _write_json(os.path.join(d, "schedule", file_of(sched["key"])), sched)


def _base(key):
    return key.partition("|")[0]


# ---------------------------------------------------------------- settings

def _pair(code, gloss):
    data = _read_json(os.path.join(pair_dir(code, gloss), "pair.json")) or {}
    if not isinstance(data.get("settings"), dict):
        data["settings"] = {}
    if data.get("source_scale") != SOURCE_SCALE:
        # written on the scale of five: its 5 ("the word alone: everything") is today's 6, its 1-4 the same
        if data["settings"].get("lowest_source") == 5:
            data["settings"]["lowest_source"] = 6
        data["source_scale"] = SOURCE_SCALE
    return data


def _check(key, value):
    if key in _CHOICES:
        if value not in _CHOICES[key]:
            raise WordsError("%s must be one of %s" % (key, ", ".join(_CHOICES[key])))
    elif key in _BOOLS:
        if not isinstance(value, bool):
            raise WordsError("%s must be true or false" % key)
    elif key == "lowest_source":
        if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= SOURCE_SCALE:
            raise WordsError("lowest_source must be a whole number from 1 to 6")
    elif key == "types_off":
        if not isinstance(value, list) or any(v not in wordgen.TYPE_IDS for v in value):
            raise WordsError("types_off must be a list of the types of exercise (%s)" % ", ".join(wordgen.TYPE_IDS))
        value = [v for v in wordgen.TYPE_IDS if v in value]
    elif key in ("shelf_build", "shelf_study"):
        try:
            value = wordpack.shelf_choice(value)
        except ValueError as e:
            raise WordsError("%s: %s" % (key, e))
    elif key == "study_choice":
        value = study_choice(value)
    elif key in ("new_per_day", "reviews_per_day"):
        try:
            srs.settings({key: value})
        except srs.SettingsError as e:
            raise WordsError(str(e))
    else:
        raise WordsError("unknown setting %s" % key)
    return value


def settings(code, gloss):
    """The pair's settings: DEFAULTS overlaid with what was changed, plus
    `lang` and `gloss` (what wordgen.make needs) and `explicit` (the keys set)."""
    raw = _pair(code, gloss)["settings"]
    out = dict(DEFAULTS)
    for k in ("shelf_build", "shelf_study"):
        out[k] = {"off": [], "videos": True}
    for k, v in raw.items():
        try:
            out[k] = _check(k, v)
        except WordsError:
            pass                       # a value another version wrote: the default stands
    # ONE CHOICE OF THE BOOKS AND VIDEOS (a0.8.11, lib/wordown.py): an older Parseh kept two; what either leaves out is out
    import wordown
    out["shelf_study"] = wordown.choice_of(out)
    out["shelf_build"] = dict(out["shelf_study"])
    out["lang"], out["gloss"] = languages.get_or_default(code).code, languages.get_or_default(gloss).code
    out["explicit"] = sorted(k for k in raw if k in DEFAULTS)
    return out


def set_settings(code, gloss, changes):
    """Change some settings; a value of None puts a setting back to its default.
    Only what differs from DEFAULTS is stored (sparse).  WordsError on a bad one."""
    if not isinstance(changes, dict):
        raise WordsError("settings must be an object of named options")
    d = pair_dir(code, gloss)
    shelf = [k for k in ("shelf_study", "shelf_build") if k in changes]
    if shelf:
        # the one choice, written where an older Parseh reads its two
        changes = dict(changes, shelf_study=changes[shelf[0]], shelf_build=changes[shelf[0]])
    with _lock(d):
        data = _pair(code, gloss)
        cur = dict(data["settings"])
        for k, v in changes.items():
            if v is None:
                cur.pop(k, None)
            else:
                cur[k] = _check(k, v)
        # AT LEAST ONE TYPE OF EXERCISE STAYS (workstream 6): the page's last box does not untick, and this says why
        # to any other caller
        # (a match is never the only way a word is asked: it does not count as the type that stays)
        if not set(wordgen.LADDER_IDS) - wordgen.types_off(dict(DEFAULTS, **cur)):
            raise WordsError("At least one type of exercise stays ticked: with none, no word could be asked.")
        data["settings"] = cur
        _write_json(os.path.join(d, "pair.json"), data)
    return settings(code, gloss)


def pictured():
    """The ARASAAC pictures on this disk (arasaacsearch.pictured()), or None where that
    cannot be asked: wordgen shows only those (a pack names its words' pictograms
    whether or not their pictures were fetched)."""
    try:
        import arasaacsearch
        return arasaacsearch.pictured()
    except Exception:                                          # noqa: BLE001 -- a help, never a fault
        return None


def gen_cfg(cfg):
    """The settings as wordgen.make takes them: with the pictures on this disk."""
    return dict(cfg, pictured=pictured())


def _srs_cfg(cfg):
    return srs.settings({"new_per_day": cfg["new_per_day"], "reviews_per_day": cfg["reviews_per_day"]})


# ---------------------------------------------------------------- the pack

def _open_pack(code, gloss):
    """The pair's practice pack, read-only, or None (missing, or of another format)."""
    path = wordpack.path_for(code, gloss)
    if not os.path.isfile(path):
        return None
    try:
        import wordfixes                                       # noqa: E402  (it imports this module)
        c = sqlite3.connect("file:%s?mode=ro" % path, uri=True, check_same_thread=False, factory=wordfixes.Pack)
        r = c.execute("SELECT value FROM meta WHERE key = 'format'").fetchone()
    except sqlite3.Error:
        return None
    if not r or str(r[0]) != str(wordpack.PACK_FORMAT):
        c.close()
        return None
    import wordown                              # noqa: E402  (the same)
    # the books' and videos' sentences, in a file of their own (a0.8.11), and the meanings the person's reviews corrected
    return wordown.onto(wordfixes.onto(c, code, gloss), code, gloss)


def _no_pack(code, gloss):
    path = wordpack.path_for(code, gloss)
    why = "out of date" if os.path.isfile(path) else "missing"
    return {"state": "no pack", "pack": why, "pair": pair_name(code, gloss)}


class _Pack:
    """What the store keeps in memory of a pack, built once per pack file."""

    def __init__(self, c):
        self.words = {}               # key -> (rank, level, nsent)
        self.by_rank = []             # (rank, key), commonest first
        for key, rank, level, nsent in c.execute("SELECT key, rank, level, nsent FROM word"):
            self.words[key] = (rank or 0, level or 0, nsent or 0)
            self.by_rank.append((rank or 0, key))
        self.by_rank.sort()
        self.ranks = [r for r, _k in self.by_rank]
        self.topics = None
        self.topic_sources = {}       # topic -> the sources that tagged it (wiktionary, arasaac, wordnet, book:…)
        self.sources = {}             # lowest source -> the keys with a sentence that high (with_source)
        self.compounds = None         # the pack's compounds (D7): words of several words and separable verbs
        self.lock = threading.Lock()

    def topic_map(self, c):
        if self.topics is None:
            t, src = {}, {}
            for key, topic, source in c.execute("SELECT key, topic, source FROM topic"):
                t.setdefault(topic, set()).add(key)
                src.setdefault(topic, set()).add(source or "")
            self.topic_sources = {k: sorted(v) for k, v in src.items()}
            self.topics = t
        return self.topics

    def with_source(self, c, lowest):
        """The keys that have a sentence of rank `lowest` or better (wordgen.SOURCES) that can
        introduce them: a sentence with no translation of a word with several meanings only reviews
        (wordgen._one_sense), so it brings no new word in.  Kept per rank, as the topics are: built
        on first need."""
        got = self.sources.get(lowest)
        if got is None:
            got = set()
            for key, source, trans, origin in c.execute(
                    "SELECT key, source, trans, origin FROM sent WHERE source <= ? OR source = ?",
                    (lowest, _own())):
                if key in got:
                    continue
                if source == wordgen.SOLO and not trans and not wordgen._one_sense(
                        {"source": source, "origin": origin}):
                    continue
                got.add(key)
            self.sources[lowest] = got
        return got

    def recallable(self, c):
        """The keys recall can ask (a0.8.1, workstream 7): those with a sentence a person translated directly
        (wordgen.recall_ok).  Built on first need, as the topics are."""
        got = self.sources.get("recall")
        if got is None:
            got = {k for (k,) in c.execute("SELECT DISTINCT key FROM sent WHERE source < ? AND dst != ''",
                                           (wordgen.PIVOT,))}
            self.sources["recall"] = got
        return got

    def placed(self, rank):
        """The keys below the placement marker."""
        return {k for _r, k in self.by_rank[:bisect.bisect_right(self.ranks, rank)]} if rank else set()


_PACKS = {}


def _pack_info(c, code, gloss):
    path = wordpack.path_for(code, gloss)
    st = os.stat(path)
    mark = (path, st.st_mtime_ns, st.st_size, getattr(c, "own", None))
    got = _PACKS.get(path)
    if got is None or got[0] != mark:
        got = (mark, _Pack(c))
        _PACKS[path] = got
    return got[1]


def _filter_keys(info, c, flt, scheds):
    """The pack words a filter names, as (level, rank, key), commonest first."""
    flt = flt or {}
    levels = None
    if flt.get("level") is not None:
        levels = {int(flt["level"])}
    elif flt.get("levels"):
        levels = {int(x) for x in flt["levels"]}
    keys = None
    if flt.get("set_keys") is not None:
        keys = set(flt["set_keys"])                     # a set of the learner's own (a0.8.4)
    elif flt.get("topic"):
        keys = info.topic_map(c).get(flt["topic"], set())
    out = []
    for rank, key in info.by_rank:
        if keys is not None and key not in keys:
            continue
        lvl = info.words[key][1]
        if levels is not None and lvl not in levels:
            continue
        out.append((lvl, rank, key))
    out.sort()
    return out


def _studied(scheds):
    """The words (base keys) the learner has met: any unit of them answered."""
    return {_base(k) for k, s in scheds.items() if s.get("history") or s["state"].get("state") != "new"}


def _known(info, scheds, placement):
    return _studied(scheds) | info.placed(placement)


def _choice_only(s):
    """A file that holds only a choice about a word never studied (keep_on_form1 before its
    first exercise): the word is still new, and the curriculum may still offer it."""
    return not s.get("history") and s["state"].get("state", "new") == "new" and not s.get("added")


def _filter_units(info, c, flt):
    """The filter as a test on a word being studied: (unit key, schedule) -> bool, or None for
    no filter.  "Travel, levels 2 to 3" is the session the learner chose, so its reviews, its
    learning words and its words studied ahead are those of travel at levels 2 and 3, and the
    counts at the top of the page are theirs -- not the whole pair's (a0.8.0 review, lane L).
    A word studied is judged by the level it had when it was first shown (stored with its
    schedule: "A level is fixed when a word is first shown"), as levels() counts it; a
    topic by its word, so every sense of a word in the topic is in it; "Added by me" by the
    `added` mark.  The words added by hand and waiting for their first exercise are not
    tested at all: the specification says they ignore the level and topic filters."""
    flt = flt or {}
    levels = None
    if flt.get("level") is not None:
        levels = {int(flt["level"])}
    elif flt.get("levels"):
        levels = {int(x) for x in flt["levels"]}
    keys = info.topic_map(c).get(flt["topic"], set()) if flt.get("topic") else None
    if flt.get("set_keys") is not None:
        keys = set(flt["set_keys"])                     # a set of the learner's own (a0.8.4)
    sh = shelf_of(flt)
    if keys is not None and sh and flt.get("only"):
        keys = keys & shelf_keys(c, sh["name"])          # only the book's sentences: only the words it has some for
    added = bool(flt.get("added"))
    if levels is None and keys is None and not added:
        return None

    def ok(k, s):
        b = _base(k)
        if added and not isinstance(s.get("added"), dict):
            return False
        if keys is not None and b not in keys:
            return False
        if levels is not None and (s.get("level") or (info.words.get(b) or (0, 0, 0))[1]) not in levels:
            return False
        return True
    return ok


def recall_reach(code, gloss):
    """HOW MUCH OF EACH LEVEL RECALL CAN REACH (workstream 7), for the pair's page: per level of the pack, its words
    and those with no sentence a person translated (recall leaves them for later).  [] with no pack."""
    c = _open_pack(code, gloss)
    if c is None:
        return []
    try:
        info = _pack_info(c, code, gloss)
        rc = info.recallable(c)
        by = {}
        for key, level in c.execute("SELECT key, level FROM word"):
            row = by.setdefault(level, [0, 0])
            row[0] += 1
            if key not in rc:
                row[1] += 1
        return [{"level": lv, "words": n, "without": w} for lv, (n, w) in sorted(by.items())]
    finally:
        c.close()


def shelf_of(flt):
    """The book or the video a filter's topic is (`book:<slug>`, `video:<id>`), as {"topic", "name"}, or None."""
    t = str((flt or {}).get("topic") or "")
    kind, _sep, name = t.partition(":")
    return {"topic": t, "name": name, "kind": kind} if kind in ("book", "video") and name else None


def shelf_keys(c, name):
    """The words that have a sentence of this book or video among their sentences in the pack (its chunks:
    ref `chunk:<slug|id>:<place>`)."""
    at = "chunk:%s:" % name                     # (not LIKE: a video's id may hold an underscore)
    return {r[0] for r in c.execute("SELECT DISTINCT key FROM sent WHERE source = 3 AND substr(ref, 1, ?) = ?", (len(at), at))}


def shelf_held(c):
    """The books and videos the pack holds, {topic: title}: its meta "shelf", and the `book:`/`video:` topics of a
    pack built before that meta."""
    try:
        titles = json.loads((c.execute("SELECT value FROM meta WHERE key='shelf'").fetchone() or ["{}"])[0] or "{}")
    except (sqlite3.Error, ValueError):
        titles = {}
    out = dict(titles) if isinstance(titles, dict) else {}
    for (t,) in c.execute("SELECT DISTINCT topic FROM topic WHERE topic LIKE 'book:%' OR topic LIKE 'video:%'"):
        out.setdefault(t, t.partition(":")[2])
    return out


def shelf_off(c, cfg, choice=None):
    """WHICH BOOKS AND VIDEOS THE STUDY LEAVES OUT (a0.8.3, item 8): of those the pack holds, the topics the pair's
    `shelf_study` (or `choice`) leaves out."""
    choice = choice if choice is not None else (cfg or {}).get("shelf_study")
    return {t for t in shelf_held(c) if wordpack.shelf_left_out(choice, t)}


def _chunk_name(ref):
    """`chunk:<slug|id>:<place>` -> the book's or video's name, else ''."""
    if not ref or not ref.startswith("chunk:"):
        return ""
    return ref[6:].rpartition(":")[0]


# HIS OWN BOOKS AND VIDEOS AT EVERY "lowest source" (a0.8.5, own books first B6): the setting limits the outside
# sources only (wordgen.source_allowed); 0 matches no source, where the rule is off
def _own():
    return 3 if wordgen.RULE_PICK_DRAWN else 0


def shelf_gone(c, cfg, off):
    """The words left with no sentence the pair may use (within its lowest source) once the books and videos `off`
    (topics) are left out: every one of their sentences came from those."""
    names = {t.partition(":")[2] for t in off}
    if not names:
        return set()
    lowest = int((cfg or {}).get("lowest_source") or wordgen.ALONE)
    hit, kept = set(), set()
    for key, ref in c.execute("SELECT key, ref FROM sent WHERE source <= ? OR source = ?", (lowest, _own())):
        if _chunk_name(ref) in names:
            hit.add(key)
        else:
            kept.add(key)
    return hit - kept


def _new_candidates(info, c, flt, scheds, placement, skip, lowest=wordgen.ALONE, recall=False, gone=()):
    have = {_base(k) for k, s in scheds.items() if not _choice_only(s)}
    below = bool((flt or {}).get("below"))
    # "Lowest source the door may use" above rank 6 (the word alone, wordgen.make): a word with no
    # sentence of an allowed rank has no exercise, and is not brought in as new at all -- rather
    # than counted among today's new words and skipped one by one when its turn comes
    allowed = info.with_source(c, lowest) if lowest < wordgen.ALONE else None
    if recall:
        # recall brings in only a word with a sentence a person translated (workstream 7)
        rc = info.recallable(c)
        allowed = rc if allowed is None else allowed & rc
    sh = shelf_of(flt)
    if sh and (flt or {}).get("only"):
        # ONLY SENTENCES FROM THIS BOOK (workstream 10.2): a word with none of its sentences there is not brought in;
        # the study page counts it and says so
        mine = shelf_keys(c, sh["name"])
        allowed = mine if allowed is None else allowed & mine
    if gone and allowed is not None:
        # A WORD WHOSE SENTENCES ALL CAME FROM A BOOK OR VIDEO LEFT OUT (a0.8.3, item 8) has none of an allowed rank
        # left: it is not brought in, as any word with none (where the word alone is allowed, it is asked alone)
        allowed = allowed - set(gone)
    out = []
    for lvl, rank, key in _filter_keys(info, c, flt, scheds):
        if key in have or key in skip or (allowed is not None and key not in allowed):
            continue
        if placement and rank <= placement and not below:
            continue
        out.append((lvl, rank, key))
    return out


def _compound_keys(info, c):
    """The pack's compounds: its words of several words (word.multi) and the keys its `compound` table names (a
    separable verb's one-word key, a0.8.4); cached with the pack."""
    if info.compounds is None:
        got = {k for (k,) in c.execute("SELECT key FROM word WHERE multi = 1")}
        try:
            got |= {k for (k,) in c.execute("SELECT DISTINCT key FROM compound")}
        except sqlite3.Error:
            pass                    # a pack built before a0.8.4
        info.compounds = frozenset(got)
    return info.compounds


def _since_compound(scheds, compounds):
    """New words brought in since the last compound, newest first (all of them where none was)."""
    order = sorted((s.get("introduced") or "", _base(k)) for k, s in scheds.items()
                   if isinstance(s, dict) and s.get("introduced"))
    n, seen = 0, set()
    for _at, k in reversed(order):
        if k in seen:
            continue
        seen.add(k)
        if k in compounds:
            return n
        n += 1
    return n


def _spread(n):
    return [1.0 / (i + NEW_SPREAD) for i in range(n)]


def _weighted(items, weights, rng):
    x = rng.random() * sum(weights)
    for it, wt in zip(items, weights):
        x -= wt
        if x < 0:
            return it
    return items[-1]


def draw_new(cands, rng):
    """THE NEXT NEW WORD, DRAWN (C1): among the candidates (level, rank, key) of the lowest level, in the order of their
    rank, the one at place i with weight 1 / (i + NEW_SPREAD).  None with no candidate."""
    if not cands:
        return None
    first = min(x[0] for x in cands)
    level = sorted((x for x in cands if x[0] == first), key=lambda x: (x[1], x[2]))
    return _weighted(level, _spread(len(level)), rng)[2]


def draw_review(due, rng):
    """THE NEXT REVIEW, DRAWN (C3): each review due now as likely as another."""
    return due[int(rng.random() * len(due))] if due else None


def draw_order(units, rank, rng):
    """THE SAME DRAW, AS AN ORDER (C6, Cram): `units` drawn one after another without putting back, by
    1 / (place + NEW_SPREAD) in the order of their rank -- every unit once, the commoner likelier early."""
    left = sorted(units, key=lambda u: (rank(u), u))
    out = []
    while left:
        u = _weighted(left, _spread(len(left)), rng)
        left.remove(u)
        out.append(u)
    return out


def draw_seed(every, now, scfg, skip=()):
    """The seed of a session's draw (C5): the day, the answers given in the pair so far, the words skipped -- asked
    twice with nothing answered, the same word; after an answer, another draw; two devices in step, the same."""
    answers = sum(len(s.get("history") or ()) for s in every.values() if isinstance(s, dict))
    return "%d|%d|%s" % (srs.day_number(now, scfg), answers, ",".join(sorted(skip or ())))


def _new_word(info, c, cands, scheds, rng):
    """The new word to teach next among the candidates (C1, C2): drawn (draw_new).  D7 (a0.8.4): where
    COMPOUND_EVERY - 1 new words came since the last compound, a compound of the lowest level comes now, drawn the
    same way among them."""
    if not cands:
        return None
    first = min(x[0] for x in cands)
    if scheds is not None and COMPOUND_EVERY:
        compounds = _compound_keys(info, c)
        if compounds and _since_compound(scheds, compounds) >= COMPOUND_EVERY - 1:
            mine = [x for x in cands if x[0] == first and x[2] in compounds]
            if mine:
                return draw_new(mine, rng)
    return draw_new(cands, rng)


# ---------------------------------------------------------------- splitting

def _sent_trans(c, word):
    return {r[0] for r in c.execute("SELECT DISTINCT trans FROM sent WHERE key = ?", (word,))}


def _children(scheds, word):
    return {k.partition("|")[2]: s for k, s in scheds.items() if _base(k) == word and "|" in k}


def _last_at(s):
    for h in reversed(s.get("history") or []):
        if isinstance(h, dict) and h.get("at"):
            return h["at"]
    return ""


_EPOCH = datetime(1970, 1, 2, tzinfo=timezone.utc)


def _parse(at):
    try:
        t = datetime.fromisoformat(str(at).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.utcoffset() is not None else t.astimezone()


def _answered(s):
    """The time of the newest answer a schedule reflects (its own history, or the
    state it inherited), as a datetime: two devices may be in two time zones."""
    times = [_parse(h.get("at")) for h in s.get("history") or [] if isinstance(h, dict) and h.get("at")]
    times.append(_parse((s.get("state") or {}).get("last_review")) if (s.get("state") or {}).get("last_review")
                 else None)
    times = [t for t in times if t is not None]
    return max(times) if times else None


def _answered_on(s, trans):
    """The newest answer in `s`'s own history given on a sentence of translation `trans`."""
    times = [_parse(h.get("at")) for h in s.get("history") or []
             if isinstance(h, dict) and h.get("at") and h.get("trans") == trans]
    times = [t for t in times if t is not None]
    return max(times) if times else None


RULE_POS_SPLIT_FIRST_KEEPS = True


def _pos_keeper(c, word, marked, rows, parent):
    """The part a split BY PART OF SPEECH leaves the word's schedule to (a0.8.5, the seven points B: the owner's rule
    of 2026-12-21), or None for a split whose parts are of one part of speech (each inherits, as before): the part
    with the word's first meaning -- the translation most of its answers were given on, else the first of the pack's
    order.  -> (keeper, {translation: its part of speech}); (None, {}) for a split of one kind.  Only a part of a part
    of speech other than the keeper's starts new (the coordinator, 2026-12-21: پیش's ahead, an adverb like ago,
    inherits)."""
    kinds = {t: wordgen.unit_pos(c, "%s|%s" % (word, t)) for t in marked}
    if len({p for p in kinds.values() if p}) < 2:
        return None, {}
    said = collections.Counter(h.get("trans") for h in parent.get("history") or () if h.get("trans") in marked)
    if said:
        return said.most_common(1)[0][0], kinds
    order = [t for t, _s in rows if t in marked]
    return (order[0] if order else None), kinds


def _reconcile(d, c, word, now):
    """Split a word by its pack's translations, or merge it back, lazily: called
    for a word about to be shown and after an answer.  Returns True when a file
    was written.

    A split by the pack (two translations or more marked `split`) gives each such
    translation a unit `word|trans` that inherits the whole word's schedule; the
    whole word keeps the other translations and the unsorted sentences, and rests
    (`retired: "split"`) when none are left.  A split the pack no longer supports,
    and one by evidence whose translation the pack no longer has, is merged back:
    the whole word takes the state with the newest answer, the part rests
    (`retired: "merged"`)."""
    scheds = _schedules(d)
    parent = scheds.get(word)
    kids = _children(scheds, word)
    if parent is None and not kids:
        return False
    # (a row trans_ok hides is no part of its own: fixes.md 29)
    rows = [(t["trans"], t["split"]) for t in wordgen._trans(c, word) if wordgen.trans_ok(t)]
    have = {t for t, _s in rows}
    marked = {t for t, s in rows if s}
    if len(marked) < 2:
        marked = set()
    # a0.8.5 (the meanings brief E): a translation reviewed in another's unit ({member: leader}, the pack's `meaning`)
    um = {t: u for t, u in wordgen.unit_map(c, word).items() if u != t and u in marked}
    wrote = False
    stamp = _stamp(now)
    # merge back what the pack no longer supports
    newest = parent
    merged = []
    for t, k in kids.items():
        if k.get("retired"):
            continue
        if k.get("split") == "pack" and t in um:
            continue                    # now a meaning of another unit: merged into that one below
        gone = (k.get("split") == "pack" and t not in marked) or (k.get("split") == "evidence" and t not in have)
        if gone:
            merged.append(k)
            if newest is None or _last_at(k) > _last_at(newest):
                newest = k
    if merged:
        base = dict(parent) if parent else {"key": word, "head": merged[0].get("head", word), "trans": "",
                                            "level": merged[0].get("level"), "rank": merged[0].get("rank"),
                                            "introduced": merged[0].get("introduced"), "history": []}
        base["state"] = dict(newest["state"])
        base.pop("retired", None)
        base["key"] = word
        _write_sched(d, base)
        for k in merged:
            k = dict(k, retired="merged", retired_at=stamp)
            _write_sched(d, k)
        wrote = True
        scheds = _schedules(d)
        parent, kids = scheds.get(word), _children(scheds, word)
    # split what the pack marks
    if parent is not None and marked:
        keeper, kinds = _pos_keeper(c, word, marked, rows, parent) if RULE_POS_SPLIT_FIRST_KEEPS else (None, {})
        for t in sorted(marked):
            k = kids.get(t)
            if k is not None and not k.get("retired"):
                continue
            child = {"key": "%s|%s" % (word, t), "head": parent.get("head", word), "trans": t,
                     "level": parent.get("level"), "rank": parent.get("rank"),
                     "introduced": parent.get("introduced"), "split": "pack", "split_at": stamp,
                     "state": dict(parent["state"]), "history": []}
            if keeper is not None:
                # SPLIT BY PART OF SPEECH (a0.8.5, the owner's rule): the part with the word's first meaning keeps its
                # schedule and its history; a part of ANOTHER part of speech is a new word; a part of the keeper's own
                # kind (or of none) inherits the state, as a split within one part of speech always did
                if t == keeper:
                    child["history"] = list(parent.get("history") or [])
                elif kinds.get(t) and kinds[t] != kinds.get(keeper):
                    child.update(state=srs.new_state(), introduced=None)
            if k is not None:
                # A PART MERGED BACK AND SPLIT AGAIN keeps its own answers: two devices
                # whose packs disagree about a split hand the word back and forth as
                # each studies it (sync carries every file), and neither may lose the
                # part's history doing so.  Its state is the whole word's, which took
                # the newest when it was merged.
                child["history"] = list(k.get("history") or [])
            if parent.get("added"):
                child["added"] = parent["added"]
            if parent.get("form1"):
                child["form1"] = parent["form1"]          # the word's choice, for each of its parts
            _write_sched(d, child)
            wrote = True
        scheds = _schedules(d)
        kids = _children(scheds, word)
    # A UNIT OF NEAR MEANINGS (E): a part split off on a translation the pack now reviews in another's unit (عدد|figur,
    # now a meaning of عدد|number) is merged into that unit's schedule, which takes the newest answer of the two; the
    # part rests (`retired: "merged"`), its history kept
    for t, lead in sorted(um.items()):
        k, into = kids.get(t), kids.get(lead)
        if k is None or k.get("retired") or into is None or into.get("retired"):
            continue
        if _last_at(k) > _last_at(into):
            _write_sched(d, dict(into, state=dict(k["state"])))
        _write_sched(d, dict(k, retired="merged", retired_at=stamp))
        wrote = True
    if um:
        scheds = _schedules(d)
        kids = _children(scheds, word)
    # the whole word rests when its parts took every translation it had
    if parent is not None:
        active = {t for t, k in kids.items() if not k.get("retired")}
        active |= {t for t, lead in um.items() if lead in active}
        # unsorted sentences review a word, never keep one alive: a whole word left
        # with nothing but them would be a third schedule of the same word
        left = _sent_trans(c, word) - active - {""}
        rest = bool(active) and not left
        if rest and not parent.get("retired"):
            # THE WHOLE WORD ANSWERED ELSEWHERE AFTER IT RESTED: another device,
            # whose pack does not split it, answered the whole word, and sync
            # brought its file back to life here (newest answer wins).  Before it
            # rests again, each part whose translation that device answered on
            # takes the whole word's state, when that answer is newer than
            # anything the part has seen; nothing answered is lost to the split.
            for t, k in kids.items():
                if k.get("retired"):
                    continue
                theirs = _answered_on(parent, t)
                if theirs is not None and theirs > (_answered(k) or _EPOCH):
                    _write_sched(d, dict(k, state=dict(parent["state"])))
            _write_sched(d, dict(parent, retired="split", retired_at=stamp))
            wrote = True
        elif not rest and parent.get("retired") == "split":
            p = dict(parent)
            p.pop("retired", None)
            p.pop("retired_at", None)
            _write_sched(d, p)
            wrote = True
    return wrote


def _evidence(d, c, sched, now):
    """Split a translation off on evidence: the learner's last EVIDENCE answers on
    its sentences all failed while another translation's last answer passed."""
    key = sched["key"]
    if "|" in key:
        return None
    by = {}
    for h in sched.get("history") or []:
        if isinstance(h, dict) and h.get("trans"):
            by.setdefault(h["trans"], []).append(h.get("rating"))
    have = {r[0] for r in c.execute("SELECT trans FROM trans WHERE key = ?", (key,))}
    kids = _children(_schedules(d), key)
    for t, ratings in by.items():
        if t not in have or (t in kids and not kids[t].get("retired")):
            continue
        tail = ratings[-EVIDENCE:]
        if len(tail) == EVIDENCE and all(r == "again" for r in tail) and any(
                r2 and r2[-1] in ("hard", "good", "easy") for t2, r2 in by.items() if t2 != t):
            child = {"key": "%s|%s" % (key, t), "head": sched.get("head", key), "trans": t,
                     "level": sched.get("level"), "rank": sched.get("rank"),
                     "introduced": sched.get("introduced"), "split": "evidence", "split_at": _stamp(now),
                     "state": dict(sched["state"]), "history": list((kids.get(t) or {}).get("history") or [])}
            if sched.get("form1"):
                child["form1"] = sched["form1"]
            _write_sched(d, child)
            return child["key"]
    return None


def _unit_for(scheds, key):
    """The unit wordgen is given: a whole word leaves the sentences of its parts."""
    if "|" in key:
        return {"key": key}
    kids = _children(scheds, key)
    return {"key": key, "exclude": [t for t, k in kids.items() if not k.get("retired")]}


# ---------------------------------------------------------------- counting

def _today(scheds, now, scfg):
    """New words and reviews answered today; a word added by hand is not counted
    against the day's new words (its first answer carries `added`)."""
    today = srs.day_number(now, scfg)
    out = {"new": 0, "review": 0}
    for s in scheds.values():
        for h in reversed(s.get("history") or []):
            if not isinstance(h, dict):
                continue
            try:
                at = datetime.fromisoformat(h.get("at") or "")
            except (TypeError, ValueError):
                continue
            if at.utcoffset() is None:
                continue
            if srs.day_number(at.astimezone(now.tzinfo), scfg) != today:
                break                  # history is in order: the rest is older
            if h.get("before") in out and not h.get("added"):
                out[h["before"]] += 1
    return out


def _active(scheds):
    return {k: s for k, s in scheds.items() if not s.get("retired")}


def _held(every, now, scfg):
    """THE OTHER UNITS OF A WORD ANSWERED TODAY WAIT FOR TOMORROW, as Anki buries the
    siblings of a card it has just shown (srs.buried_today).  A word the pack splits
    is split at its first answer and every part inherits that answer's state (docs/words.md
    "Splitting lazily"): without this, one wrong answer on the park's banca put banca,
    banca|bench and banca|bank in front of the learner as three due words the same day.

    Which unit was answered is told by the translation of each answer given today, the
    split's own included (`every` holds the rested whole word too): the part of that
    translation goes on; the whole word goes on when an answer today was on a sentence
    that is still its own; every other active unit of the word is held."""
    by = {}
    for k, sc in every.items():
        by.setdefault(_base(k), []).append((k, sc))
    held = set()
    for units in by.values():
        active = [(k, sc) for k, sc in units if not sc.get("retired")]
        if len(active) < 2:
            continue
        answered = set()
        for _k, sc in units:
            for h in reversed(sc.get("history") or []):
                if not isinstance(h, dict):
                    continue
                if not srs.answered_today([h], now, scfg):
                    break                  # history is in order: the rest is older
                answered.add(h.get("trans") or "")
        if not answered:
            continue
        parts = {k.partition("|")[2] for k, _sc in active if "|" in k}
        for k, _sc in active:
            mine = k.partition("|")[2] in answered if "|" in k else bool(answered - parts)
            if not mine:
                held.add(k)
    return held


def _queue(scheds, now, scfg, skip=(), every=None):
    """srs.queue over the active units; `every` (all the pair's files, rested ones too)
    names the siblings held until tomorrow (_held)."""
    entries = [(k, s.get("introduced") or "", s["state"]) for k, s in scheds.items()
               if s["state"].get("state") in ("learning", "relearning", "review") and k not in skip]
    held = _held(every if every is not None else scheds, now, scfg)
    done = _today(every if every is not None else scheds, now, scfg)
    q = srs.queue(entries, now, scfg, done, buried=held)
    q["reviews"] = _due_reviews(entries, now, scfg, done, held)
    return q


def _due_reviews(entries, now, scfg, done, held):
    """THE REVIEWS DUE TODAY within the day's limit, as srs.queue counts them, soonest due first (a0.8.5, own books
    first C3: the next review is drawn among them).  Read here, over srs's own rules, so that the decks' scheduler
    answers as it did."""
    cfg = srs._conf(scfg)
    today = srs.day_number(now, cfg)
    rows = []
    for k, created, st in entries:
        card = srs._normal(st)
        if card["state"] != "review" or k in held:
            continue
        due = srs.due_at(card) or now
        if srs._due_day(due, now, cfg) <= today:
            rows.append((srs._utc(due), srs._created_key(created), str(k), k))
    rows.sort()
    room = max(0, cfg["reviews_per_day"] - srs._count((done or {}).get("review")))
    return [r[-1] for r in rows[:room]]


def _due_now(sched, now):
    st = sched["state"]
    if st.get("state") == "review":
        return True
    due = srs.due_at(st)
    return due is None or due <= now


def _added_waiting(scheds, skip=()):
    rows = [(s["added"].get("at") or "", k) for k, s in scheds.items()
            if isinstance(s.get("added"), dict) and s["state"].get("state", "new") == "new"
            and not s.get("history") and k not in skip and not _waits_in_set(s)]
    return [k for _a, k in sorted(rows)]


def hub_counts(code, gloss, now=None):
    """The pair's counts for the hub: `due` is learning steps and reviews due
    today (within the day's review limit), as a deck's due count; `new` the new
    words still allowed today; `added` the words added by hand waiting.  Reads
    the schedule files only, never the pack."""
    now = _clock(now)
    d = pair_dir(code, gloss)
    cfg = settings(code, gloss)
    scfg = _srs_cfg(cfg)
    with _lock(d):
        every = _schedules(d)
    scheds = _active(every)
    q = _queue(scheds, now, scfg, every=every)
    done = _today(every, now, scfg)
    return {"due": q["counts"]["learning"] + q["counts"]["review"], "learning": q["counts"]["learning"],
            "review": q["counts"]["review"], "added": len(_added_waiting(scheds)),
            "new_room": max(0, cfg["new_per_day"] - done["new"]), "next_due": q["next_due"],
            "studied": len(scheds)}


def hub_stats(now=None):
    """The door's line on the hub: {"pairs", "due", "by_pair": {name: counts}}; never creates WORDS_DIR."""
    now = _clock(now)
    out = {"pairs": 0, "due": 0, "by_pair": {}}
    try:
        names = sorted(os.listdir(WORDS_DIR))
    except OSError:
        return out
    for name in names:
        if not os.path.isdir(os.path.join(WORDS_DIR, name, "schedule")):
            continue
        if not pair_ok(name):
            continue                    # one language twice, or a language since removed: never counted (a0.8.1)
        code, _, gloss = name.rpartition("-")
        row = hub_counts(code, gloss, now)
        out["by_pair"][name] = row
        out["pairs"] += 1
        out["due"] += row["due"]
    return out


def hub_pairs(studied=()):
    """The pairs the hub's language row counts (a0.8.8): the `studied` ones (hub_stats "by_pair") and those with a
    practice pack here, each once.  File names alone are read."""
    end = ".words.db"
    try:
        packs = [n[:-len(end)] for n in os.listdir(wordpack.CORPUS_DIR) if n.endswith(end) and not n.startswith(".")]
    except OSError:
        packs = []
    return sorted(set(studied) | {n for n in packs if pair_ok(n)})


def _stage_of(s):
    st = wordgen.stage(s)
    return "known" if st == "mature" else ("new" if st == "new" else "learning")


def levels(code, gloss, now=None):
    """One row per level: {level, words, with_sentences, new, learning, known, placed, ready}.
    `ready` is the pack's verdict that the band has enough words with sentences
    (wordpack.BAND_MIN_WORDS); a row is given for every level the pack has words in.
    A word studied counts under the level it had when it was first shown."""
    now = _clock(now)
    c = _open_pack(code, gloss)
    if c is None:
        return _no_pack(code, gloss)
    try:
        info = _pack_info(c, code, gloss)
        bands = {}
        try:
            for b in json.loads((c.execute("SELECT value FROM meta WHERE key='bands'").fetchone() or ["[]"])[0]):
                bands[int(b.get("level"))] = b
        except (ValueError, TypeError, AttributeError):
            pass
    finally:
        c.close()
    d = pair_dir(code, gloss)
    with _lock(d):
        scheds = _active(_schedules(d))
    placement = placement_rank(code, gloss)
    rows = {}
    for key, (rank, lvl, nsent) in info.words.items():
        r = rows.setdefault(lvl, {"level": lvl, "words": 0, "with_sentences": 0, "new": 0, "learning": 0,
                                  "known": 0, "placed": 0})
        r["words"] += 1
        r["with_sentences"] += 1 if nsent else 0
    seen = set()
    for k, s in scheds.items():
        b = _base(k)
        if b in seen:
            continue
        seen.add(b)
        lvl = s.get("level") or (info.words.get(b) or (0, 0, 0))[1]
        r = rows.setdefault(lvl, {"level": lvl, "words": 0, "with_sentences": 0, "new": 0, "learning": 0,
                                  "known": 0, "placed": 0})
        st = _stage_of(s)
        if st != "new":
            r[st] += 1
    for key in info.placed(placement):
        if key not in seen:
            rows[info.words[key][1]]["placed"] += 1
    for r in rows.values():
        r["new"] = max(0, r["words"] - r["learning"] - r["known"] - r["placed"])
        b = bands.get(r["level"])
        r["ready"] = bool(b.get("ready")) if isinstance(b, dict) and "ready" in b else \
            r["with_sentences"] >= wordpack.BAND_MIN_WORDS
    return {"state": "ok", "levels": [rows[k] for k in sorted(rows) if k]}


def topics(code, gloss, now=None, min_words=TOPIC_MIN):
    """The topics offered: those with at least `min_words` words that have
    sentences, each {topic, words, with_sentences, new, learning, known}; and
    "added" (Added by me) when anything was added.  `hidden` says how many
    topics were too small to offer."""
    c = _open_pack(code, gloss)
    if c is None:
        return _no_pack(code, gloss)
    try:
        info = _pack_info(c, code, gloss)
        tmap = info.topic_map(c)
        # a book or a video switched off (a0.8.3, item 8) gives no topic
        off = shelf_off(c, settings(code, gloss))
        # a book's or a video's topic is shown by its title, which the pack keeps (meta "shelf");
        # a pack built before it had none, and shows the address as it always did
        try:
            titles = json.loads((c.execute("SELECT value FROM meta WHERE key='shelf'").fetchone() or ["{}"])[0])
        except (sqlite3.Error, ValueError):
            titles = {}
    finally:
        c.close()
    d = pair_dir(code, gloss)
    with _lock(d):
        scheds = _active(_schedules(d))
    stage = {}
    for k, s in scheds.items():
        st = _stage_of(s)
        b = _base(k)
        if stage.get(b) != "learning":
            stage[b] = st
    rows, hidden, common = [], 0, {}
    for name, keys in sorted(tmap.items()):
        if name in off:
            continue
        withs = sum(1 for k in keys if info.words.get(k, (0, 0, 0))[2])
        if withs < min_words:
            hidden += 1
            continue
        r = {"topic": name, "name": titles.get(name) or name, "words": len(keys), "with_sentences": withs,
             "new": 0, "learning": 0, "known": 0, "sources": info.topic_sources.get(name, [])}
        # A LEVEL INSIDE A TOPIC (a0.8.1, workstream 10): the topic's words of each level, for its checkboxes
        by_level = {}
        for k in keys:
            r[stage.get(k, "new")] += 1
            lv = info.words.get(k, (0, 0, 0))[1]
            if lv:
                by_level[lv] = by_level.get(lv, 0) + 1
        r["levels"] = [{"level": lv, "words": n} for lv, n in sorted(by_level.items())]
        if name.startswith(("book:", "video:")):
            r["shelf"] = True
        # HOW COMMON ITS WORDS ARE: the median rank of those that have one (lib/topicorder.py orders by it)
        ranks = sorted(info.words[k][0] for k in keys if info.words.get(k, (0,))[0])
        if ranks:
            common[name] = ranks[len(ranks) // 2]
        rows.append(r)
    # THE ORDER IS MADE HERE, AT READ TIME (a0.8.1, workstream 9): everyday topics first, a sensitive kind never
    # among the first, by one rule for every language; a pack built before shows it with no rebuild
    rows = topicorder.order(rows, common)
    # SETS OF THE LEARNER'S OWN (a0.8.4): right after "Added by me", whatever their size
    for st_ in reversed(sets(code, gloss)):
        r = {"topic": st_["topic"], "name": st_["name"], "words": st_["words"], "with_sentences": None,
             "new": 0, "learning": 0, "known": 0, "own_set": True, "set": st_["id"]}
        for m in _set_members(d, st_["id"]):
            r[stage.get(m["key"], "new")] += 1
        rows.insert(0, r)
    added = [s for s in scheds.values() if isinstance(s.get("added"), dict) and not _waits_in_set(s)]
    if added:
        r = {"topic": "added", "name": "Added by me", "words": len(added), "with_sentences": None,
             "new": 0, "learning": 0, "known": 0}
        for s in added:
            r[_stage_of(s)] += 1
        rows.insert(0, r)
    return {"state": "ok", "topics": rows, "hidden": hidden, "min_words": min_words}


# ---------------------------------------------------------------- what to study: a topic and levels together

# A0.8.5, THE SEVEN POINTS, POINT 5 (the owner: "one must be able to select the intersection between levels and theme
# for studying, currently it seems like theme and levels are independent things").  next() always crossed them (a
# word in the topic AND at a level ticked); the pages chose them in three places and kept the choice on one device.
# Now ONE choice per pair, in pair.json (which sync carries), the counts of every crossing to choose it by, and a
# crossing that runs out offering the nearest widening.
LEVEL_MAX = 99


def study_choice(value):
    """A choice as the pair keeps it: {"topic": "" | a topic | "added" | "book:…" | "video:…", "levels": [n, …]
    (none: every level), "only": bool (a book's or a video's own sentences only)}.  WordsError on another shape.  A
    set is not a choice: it keeps its own order and ignores both."""
    if not isinstance(value, dict):
        raise WordsError("study_choice must be an object: topic, levels, only")
    topic = value.get("topic") or ""
    levels = value.get("levels") or []
    only = value.get("only", False)
    if not isinstance(topic, str) or len(topic) > 300 or set_of_topic(topic) is not None:
        raise WordsError("study_choice: the topic must be a topic's name (a set is studied from its own row)")
    if not isinstance(levels, list) or any(not isinstance(x, int) or isinstance(x, bool) or not 1 <= x <= LEVEL_MAX
                                           for x in levels):
        raise WordsError("study_choice: levels must be a list of level numbers")
    if not isinstance(only, bool):
        raise WordsError("study_choice: only must be true or false")
    return {"topic": topic, "levels": sorted(set(levels)), "only": bool(only and shelf_of({"topic": topic}))}


def choice_filter(choice):
    """next()'s filter for a pair's choice."""
    ch = choice or {}
    flt = {}
    if ch.get("topic") == "added":
        flt["added"] = True
    elif ch.get("topic"):
        flt["topic"] = ch["topic"]
        if ch.get("only"):
            flt["only"] = True
    if ch.get("levels"):
        flt["levels"] = list(ch["levels"])
    return flt


def _due_today(s, now, scfg):
    """A unit met and due now: a learning step whose time has come, a review due today."""
    st = s["state"]
    if st.get("state", "new") == "new":
        return False
    due = srs.due_at(st)
    if due is None:
        return True
    if st.get("state") == "review":
        return srs.due_day(st.get("due"), now, scfg) <= srs.day_number(now, scfg)
    return due <= now


def _tally(info, scheds, now, placement, scfg):
    """Per word (base key): the level it is counted at (the one fixed when it was first shown, else the pack's), whether
    it waits as new (never met, not below the start, with a sentence or a picture to ask it by: the pack's nsent), and
    how many of its units are due now."""
    placed = info.placed(placement)
    met = _studied(scheds)
    due, lv = {}, {}
    for k, s in scheds.items():
        b = _base(k)
        if s.get("level"):
            lv[b] = s["level"]
        if _due_today(s, now, scfg):
            due[b] = due.get(b, 0) + 1
    return {"placed": placed, "met": met, "due": due, "lv": lv}


def _cells(info, keys, tally):
    """{level: {"words", "new", "due"}} and the sum, for the words `keys` (None: every word of the pack)."""
    cells, tot = {}, {"words": 0, "new": 0, "due": 0}
    pool = info.words.keys() if keys is None else keys
    for k in pool:
        w = info.words.get(k)
        lvl = tally["lv"].get(k) or (w[1] if w else 0)
        if not lvl:
            if w is None and keys is not None:
                # a word of one's own the filter names (a set's, Added by me's: put in from Add a word): not in the
                # pack, of no level, but studied there -- counted in the whole, never in a level (the integration,
                # a0.8.5: a set's head said 1 word where its card said 2)
                tot["words"] += 1
                if k not in tally["met"] and k not in tally["placed"]:
                    tot["new"] += 1
                tot["due"] += tally["due"].get(k, 0)
            continue
        c = cells.setdefault(lvl, {"words": 0, "new": 0, "due": 0})
        if w:
            c["words"] += 1
            tot["words"] += 1
        if w and k not in tally["met"] and k not in tally["placed"] and w[2]:
            c["new"] += 1
            tot["new"] += 1
        n = tally["due"].get(k, 0)
        c["due"] += n
        tot["due"] += n
    return cells, tot


def _count_of(cells, tot, levels):
    if not levels:
        return dict(tot)
    out = {"words": 0, "new": 0, "due": 0}
    for lv in levels:
        for f in out:
            out[f] += cells.get(lv, {}).get(f, 0)
    return out


def _keys_of(info, c, flt, scheds):
    """The words a filter's topic names (None: every word), as choices() counts them."""
    if flt.get("added"):
        return {_base(k) for k, s in scheds.items() if isinstance(s.get("added"), dict)}
    if flt.get("set_keys") is not None:
        return set(flt["set_keys"])
    if flt.get("topic"):
        keys = info.topic_map(c).get(flt["topic"], set())
        sh = shelf_of(flt)
        if sh and flt.get("only"):
            keys = keys & shelf_keys(c, sh["name"])
        return keys
    return None


def _levels_of(flt):
    if flt.get("level") is not None:
        return [int(flt["level"])]
    return sorted({int(x) for x in flt.get("levels") or ()})


def _said_with_count(info, c, flt, scheds, now, placement, scfg):
    """filter_said, said always (Every topic, every level: {}), with the crossing's count {"words", "new", "due"}."""
    out = dict(filter_said(info, c, flt) or {})
    tally = _tally(info, scheds, now, placement, scfg)
    cells, tot = _cells(info, _keys_of(info, c, flt, scheds), tally)
    out["count"] = _count_of(cells, tot, _levels_of(flt))
    return out


def _widen(info, c, flt, scheds, now, placement, room, scfg):
    """THE NEAREST WIDENINGS of a crossing that ran out, those that hold something now (due, or new while the day has
    room for new words), two at most, nearest first: the topic's next level, the topic at every level, every topic at
    the same levels, everything.  [] for a set, Added by me, or a choice already as wide as it goes."""
    if flt.get("set_keys") is not None or flt.get("added"):
        return []
    levels, topic = _levels_of(flt), flt.get("topic") or ""
    if not levels and not topic:
        return []
    tally = _tally(info, scheds, now, placement, scfg)
    tries = []
    if topic and levels:
        nxt = max(levels) + 1
        tries.append({"topic": topic, "levels": [nxt]})
        tries.append({"topic": topic, "levels": []})
        tries.append({"topic": "", "levels": levels})
    elif topic:
        tries.append({"topic": "", "levels": []})
    else:
        tries.append({"topic": "", "levels": [max(levels) + 1]})
        tries.append({"topic": "", "levels": []})
    out = []
    for t in tries:
        f = dict({"topic": t["topic"]} if t["topic"] else {}, **({"levels": t["levels"]} if t["levels"] else {}))
        if flt.get("only") and t["topic"]:
            f["only"] = True
        cells, tot = _cells(info, _keys_of(info, c, f, scheds), tally)
        n = _count_of(cells, tot, t["levels"])
        if n["words"] and (n["due"] or (room and n["new"])):
            said = filter_said(info, c, f) or {}
            out.append({"topic": t["topic"], "levels": t["levels"], "only": bool(f.get("only")),
                        "name": said.get("name") or "", "count": n})
        if len(out) == 2:
            break
    return out


def choices(code, gloss, now=None, min_words=TOPIC_MIN):
    """WHAT TO STUDY, EVERY CROSSING COUNTED (point 5): {"state": "ok", "levels": [n, …], "rows": [{"topic", "name",
    "kind": every|added|book|video|topic, "all": count, "cells": {"<level>": count}, "only": {"all", "cells"} for a book
    or a video: asked only with its own sentences}], "choice": the pair's, "said": the choice as next() says it, with its
    count, "hidden", "min_words"}; a count is {"words", "new", "due"}.  The rows: Every topic, Added by me, then the topics as topics()
    orders them (his books and videos among them); never a set (a set keeps its own order)."""
    now = _clock(now)
    t = topics(code, gloss, now, min_words)
    if t.get("state") != "ok":
        return t
    c = _open_pack(code, gloss)
    if c is None:
        return _no_pack(code, gloss)
    try:
        info = _pack_info(c, code, gloss)
        cfg = settings(code, gloss)
        d = pair_dir(code, gloss)
        with _lock(d):
            scheds = _active(_schedules(d))
        tally = _tally(info, scheds, now, placement_rank(code, gloss), _srs_cfg(cfg))
        levels = sorted({w[1] for w in info.words.values() if w[1]})

        def row(topic, name, kind, keys):
            cells, tot = _cells(info, keys, tally)
            return {"topic": topic, "name": name, "kind": kind, "all": tot,
                    "cells": {str(lv): cells.get(lv, {"words": 0, "new": 0, "due": 0}) for lv in levels}}
        rows = [row("", "Every topic", "every", None)]
        for r in t["topics"]:
            if r.get("own_set"):
                continue
            tp = r["topic"]
            if tp == "added":
                rows.append(row("added", "Added by me", "added", _keys_of(info, c, {"added": True}, scheds)))
                continue
            kind = "book" if tp.startswith("book:") else "video" if tp.startswith("video:") else "topic"
            rows.append(row(tp, r.get("name") or tp, kind, _keys_of(info, c, {"topic": tp}, scheds)))
            if kind != "topic":
                # asked only with its own sentences: the words that have one there
                o = row(tp, "", kind, _keys_of(info, c, {"topic": tp, "only": True}, scheds))
                rows[-1]["only"] = {"all": o["all"], "cells": o["cells"]}
        placement = placement_rank(code, gloss)
        said = _said_with_count(info, c, choice_filter(cfg["study_choice"]), scheds, now, placement, _srs_cfg(cfg))
        return {"state": "ok", "levels": levels, "rows": rows, "choice": cfg["study_choice"], "said": said,
                "hidden": t.get("hidden", 0), "min_words": t.get("min_words", min_words)}
    finally:
        c.close()


# ---------------------------------------------------------------- next and answer

def _blocked_refs(d):
    data = _read_json(os.path.join(d, "blocked.json")) or {}
    refs = data.get("refs")
    return refs if isinstance(refs, dict) else {}


# A CHUNK OF A BOOK IS NAMED BY ITS PLACE, AND ITS PLACE MOVES (a0.8.11): one chunk added before it, and the sentence put away
# came back under another number while a good one was silenced under its own.  So a report of a chunk keeps the chunk's own
# text ("said"; `src` is what the page showed), and is followed by the text.  Its entry stands under the place, which an
# older Parseh reads, and under the place and the text, so that two reports of one place, here or on two devices, are two.
def _report_key(ref, said):
    return "%s#%s" % (ref, hashlib.sha1(said.encode("utf-8", "replace")).hexdigest()[:8])


def _report(refs, ref, entry, said):
    """A reported chunk written down: its text once, under a name of its own (two devices that number a book differently keep
    both), and the place, which a Parseh before a0.8.11 goes by, naming that."""
    key = _report_key(ref, said)
    refs[ref] = dict(entry, key=key)
    refs[key] = {"at": entry.get("at") or "", "said": said}


def _chunk_text(c, ref):
    """What the chunk `ref` says in the deck `c`, whether or not it is among the sentences chosen for a word; "" when it is not
    there."""
    r = c.execute("SELECT src FROM sent WHERE ref = ? AND source = 3", (ref,)).fetchone()
    if r is None and getattr(c, "own", None):
        name, _sep, place = ref[6:].rpartition(":")
        r = c.execute("SELECT src FROM own.chunk WHERE place = ? AND topic IN (?, ?)",
                      (place, "book:" + name, "video:" + name)).fetchone()
    return r[0] if r else ""


def _letters(text):
    """A text's letters and figures alone, small: what two writings of one sentence share."""
    return "".join(x for x in unicodedata.normalize("NFKC", text or "").casefold() if unicodedata.category(x)[0] in "LNM")


def _shows(card, src, dst=""):
    """How much the text of a card (`card`, its _letters) says of a chunk, 0 where it is another's: its translation or the
    whole of it, all but the word the card asks for, or its words in another order (a sentence to put together)."""
    t, ws = _letters(src), [x for x in map(_letters, src.split()) if x]
    if t and t in card:
        return 3 * len(t)
    if len(_letters(dst)) > 3 and _letters(dst) in card:
        return 2 * len(t) + 1
    if len(ws) > 1:
        rests = ["".join(ws[:i] + ws[i + n:]) for n in (1, 2) for i in range(n - 1, len(ws) - 2 * (n - 1))]
        shuffled = all(w in card for w in ws)
    else:                       # (written without spaces: the word asked for is a few letters, wherever they stand)
        rests = [t[:i] + t[i + n:] for n in range(1, 5) for i in range(len(t) - n + 1)]
        twos = [t[i:i + 2] for i in range(len(t) - 1)]
        shuffled = len(twos) > 3 and sum(x in card for x in twos) >= 0.75 * len(twos)
    if any(len(x) >= max(4, len(t) / 2) and x in card for x in rests):
        return 2 * len(t)
    return len(t) if shuffled and len(t) > 7 else 0


def _said_by(c, ref, src):
    """THE CHUNK A REPORT WAS MADE OF -> its text, or "" where that cannot be told.  `src`: what the card said when it was
    reported; the chunk now at the reported place is another where the book has changed since, and the report then goes to
    the chunk of the same title the card shows."""
    here = _chunk_text(c, ref)
    card = _letters(src)
    if not card:
        return here
    name, _sep, place = ref[6:].rpartition(":")
    if getattr(c, "own", None):
        rows = c.execute("SELECT place, src, dst FROM own.chunk WHERE topic IN (?, ?)", ("book:" + name, "video:" + name)).fetchall()
    else:
        head = "chunk:%s:" % name
        rows = [(f[len(head):], x, y) for f, x, y in c.execute(
            "SELECT DISTINCT ref, src, dst FROM sent WHERE source = 3") if f.startswith(head)]
    got = {(p, x): _shows(card, x, y) for p, x, y in rows}
    best = max(got, key=got.get, default=None)
    if best is None or not got[best]:
        return ""
    return here if got.get((place, here), 0) >= got[best] else best[1]


def reports(refs):
    """How many sentences a blocked.json's refs are: a chunk's two entries are one report."""
    return sum(1 for r in refs if not (r.startswith("chunk:") and "#" in r))


def _blocked_now(c, d):
    """The refs never to offer, as the deck `c` numbers its sentences today.  A report with a `key` is its other entry's,
    which has the chunk's text."""
    refs = _blocked_refs(d)
    out, said = set(), set()
    for ref, e in refs.items():
        if ref.startswith("chunk:") and isinstance(e, dict) and e.get("said"):
            said.add(e["said"])
        elif not (isinstance(e, dict) and e.get("key") in refs):
            out.add(ref)
    if said:
        out |= {ref for ref, src in c.execute("SELECT ref, src FROM sent WHERE source = 3") if src in said}
    return out


def settle_reports(code, gloss):
    """The reports of chunks made before they kept the chunk's text are given it, by the deck as it is numbered now: called
    before a book or a video is read again (lib/wordown.py), while the places are still those reported.  A report whose card
    said something else than the chunk now at its place goes to the chunk it said (_said_by), or stays as it is."""
    d = pair_dir(code, gloss)
    old = [r for r, e in _blocked_refs(d).items() if r.startswith("chunk:") and isinstance(e, dict)
           and not e.get("said") and not e.get("key")]
    if not old:
        return 0
    c = _open_pack(code, gloss)
    if c is None:
        return 0
    try:
        texts = {r: x for r, x in ((r, _said_by(c, r, str(_blocked_refs(d).get(r, {}).get("src") or ""))) for r in old) if x}
    finally:
        c.close()
    if not texts:
        return 0
    with _lock(d):
        refs = dict(_blocked_refs(d))
        for ref, said in texts.items():
            if isinstance(refs.get(ref), dict) and not refs[ref].get("said") and not refs[ref].get("key"):
                _report(refs, ref, refs[ref], said)
        _write_json(os.path.join(d, "blocked.json"), {"refs": refs})
    return len(texts)


def next(code, gloss, filter=None, now=None, skip=()):          # noqa: A001  (the door's own word)
    """What to study now.

    {"state": "ok", "unit": key, "kind": "review"|"learning"|"added"|"new"|"ahead",
     "exercise": wordgen.make's dict, "post": {"unit", "form", "ref", "trans", "reps",
     "first_sight"}  -- what the page sends back with answer(),
     "counts": {"review", "learning", "new", "added"}, "next_due": iso|None}
    {"state": "done", "counts", "next_due"} when nothing is left today (`reading` true while the person's books are being
    read into the deck, `why` where that stopped: it is not the end then), and
    {"state": "no pack", ...} when the pair has no pack.  `skip`: unit keys (and
    word keys) not to offer now, e.g. the one just shown."""
    now = _clock(now)
    c = _open_pack(code, gloss)
    if c is None:
        return _no_pack(code, gloss)
    try:
        return _next(c, code, gloss, _study_filter(c, code, gloss, filter), now, set(skip or ()))
    except sqlite3.DatabaseError:
        import wordown
        if not wordown.heal(code, gloss):
            raise
    finally:
        c.close()
    return next(code, gloss, filter, now, skip)     # (the books' file was damaged and is made again: the deck is the pack)


def _study_filter(c, code, gloss, filter):
    """The filter a session studies: the page's own, else the pair's choice."""
    flt = dict(filter or {})
    if not flt:
        # WHAT TO STUDY (a0.8.5, point 5): no filter of the page's own studies the pair's choice, a topic and
        # levels together; a set, Cram… and a link with its own filter still win for their session
        flt = choice_filter(settings(code, gloss)["study_choice"])
    if flt.get("topic") and flt["topic"] in shelf_off(c, settings(code, gloss)):
        # a book or a video switched off has no topic: a filter that still names it studies everything
        flt.pop("topic", None)
        flt.pop("only", None)
    elif shelf_of(flt) and flt["topic"] not in shelf_held(c):
        # nor has one that is no longer on the shelf (one still to be read is waited for: _next_once)
        import wordown
        if not wordown.on_shelf(code, gloss, flt["topic"]):
            flt.pop("topic", None)
            flt.pop("only", None)
    return flt


def another(code, gloss, unit, shown, form=None, direction=None, filter=None, cram=None, now=None):
    """ANOTHER SENTENCE FOR THE SAME UNIT (a0.8.5, the seven points, point 7): the card made again on another sentence
    of `unit`, drawn by the generator's own draw (wordgen.make -> wordgen._pick_sentence along
    wordgen.sentence_order), never one in `shown` (the sentences already shown on this card) nor a blocked one, of
    the kind `form` where that sentence allows it, in `direction`.  `filter` is the session's (next()'s); `cram`, a
    cram's topic ("" for every topic), makes it as cram_exercise does.  Nothing is written.

    -> next()'s {"state": "ok", "unit", "kind": "another", "exercise", "post", ...}, or {"state": "none", "unit"}
    when the unit has no other sentence."""
    now = _clock(now)
    if not isinstance(unit, str) or not unit or len(unit) > 400:
        raise WordsError("unit must be a word's key")
    if not isinstance(shown, (list, tuple)) or len(shown) > 200 or \
            not all(isinstance(x, str) and len(x) <= 300 for x in shown):
        raise WordsError("shown must be the sentences shown on the card")
    if direction not in (None, "production", "comprehension"):
        raise WordsError("direction must be production or comprehension")
    c = _open_pack(code, gloss)
    if c is None:
        return _no_pack(code, gloss)
    try:
        d = pair_dir(code, gloss)
        cfg = settings(code, gloss)
        info = _pack_info(c, code, gloss)
        placement = placement_rank(code, gloss)
        with _lock(d):
            if cram is not None:
                flt = _set_filter(d, {"topic": cram} if cram else {})
            else:
                flt = _set_filter(d, _study_filter(c, code, gloss, filter))
            every = _schedules(d)
        scheds = _active(every)
        made = _exercise_of(c, d, cfg, flt, every, scheds, _known(info, scheds, placement), shelf_off(c, cfg), unit,
                            now, shown=list(shown), prefer_form=form if form in (5, 8) else None,
                            direction=direction)
        if made is None:
            return {"state": "none", "unit": unit}
        ex, sched, state = made
        post = {"unit": unit, "form": ex["form"], "ref": ex["sentence"], "trans": ex["trans"],
                "reps": int(state.get("reps") or 0),
                "first_sight": not (sched or {}).get("history") and state.get("state", "new") == "new"}
        return {"state": "ok", "unit": unit, "kind": "another", "exercise": ex, "post": post,
                "form1": on_form1(sched), "counts": None, "next_due": None, "filter": None,
                "preview": {k: v["label"] for k, v in srs.preview(state, now, _srs_cfg(cfg), seed=unit).items()}}
    finally:
        c.close()


def _next(c, code, gloss, flt, now, skip):
    """A WORD NOTHING CAN BE MADE OF IS PASSED OVER IN A LOOP, not by calling again: after the lowest
    source is lowered, hundreds of reviews may have no sentence left, and one call deeper per word
    was slow and could reach Python's recursion limit (lane M's finding).  Every turn adds the word
    to `skip`, so the loop ends when something is made or nothing is left."""
    skip = set(skip)
    while True:
        r = _next_once(c, code, gloss, flt, now, skip)
        if r.get("state") != "skip":
            return r
        skip.add(r["unit"])


def _next_once(c, code, gloss, flt, now, skip):
    d = pair_dir(code, gloss)
    cfg = settings(code, gloss)
    scfg = _srs_cfg(cfg)
    info = _pack_info(c, code, gloss)
    placement = placement_rank(code, gloss)
    with _lock(d):
        flt = _set_filter(d, flt or {})
        for _turn in range(3):
            every = _schedules(d)
            scheds = _active(every)
            inside = _filter_units(info, c, flt)
            q = _queue(scheds if inside is None else {k: s for k, s in scheds.items() if inside(k, s)},
                       now, scfg, skip, every)
            done = _today(every, now, scfg)
            added = _added_waiting(scheds, skip)
            off = shelf_off(c, cfg)
            if flt.get("added"):
                cands = []
            else:
                cands = _new_candidates(info, c, flt, scheds, placement, skip,
                                        int(cfg.get("lowest_source") or wordgen.ALONE),
                                        recall=cfg.get("practice") == "recall", gone=shelf_gone(c, cfg, off))
            if flt.get("set_keys") is not None:
                # A SET'S SESSION (a0.8.4): its new words are those not studied yet, IN THE ORDER PUT IN -- the pack's
                # words and the typed words waiting in it alike -- never the curriculum's choice
                order = {k: i for i, k in enumerate(flt["set_keys"])}
                sid = set_of_topic(flt.get("topic"))
                typed = [(order[_base(k)], 0, k) for k, s in scheds.items()
                         if _waits_in_set(s) and s["added"].get("set") == sid and _base(k) in order and k not in skip]
                cands = sorted([(order[k], rank, k) for _l, rank, k in cands if k in order] + typed)
                # the words added by hand outside the set wait for an ordinary session: the learner chose the set
                added = [k for k in added if _base(k) in order]
            room = max(0, cfg["new_per_day"] - done["new"])
            counts = {"review": q["counts"]["review"], "learning": q["counts"]["learning"],
                      "new": min(room, len(cands)), "added": len(added)}
            known = _known(info, scheds, placement)
            again = _again_waiting(scheds, skip, inside)
            seed = draw_seed(every, now, scfg, skip)
            pick, kind = None, None
            # A WORD ADDED BY HAND COMES FIRST (the specification, "Adding a word by hand", step
            # 3: "goes to the front of the next session"): the learner met it today and wants
            # it now, not after two hundred reviews.  Several added in a row come in the order
            # they were added; each leaves this list at its first answer.
            if added:
                pick, kind = added[0], "added"
            elif again:
                # STUDIED AGAIN (a0.8.5): first in the session, ahead of the words due earlier and past the day's
                # review limit -- the learner asked for it
                pick, kind = again[0], "again"
            elif q["next"] is not None and _due_now(scheds[q["next"]], now):
                pick = q["next"]
                kind = "review" if scheds[pick]["state"].get("state") == "review" else "learning"
                if kind == "review" and q.get("reviews"):
                    # a review drawn among those due (C3); a learning step due now came first, as srs.queue says
                    pick = draw_review(q["reviews"], random.Random("%s|review" % seed))
            elif room and cands and flt.get("set_keys") is not None:
                pick, kind = cands[0][2], "new"
            elif room and cands:
                pick, kind = _new_word(info, c, cands, scheds, random.Random("%s|new" % seed)), "new"
            elif q["next"] is not None:
                pick, kind = q["next"], "ahead"
            if pick is None:
                out = {"state": "done", "counts": counts, "next_due": q["next_due"],
                       "filter": _said_with_count(info, c, flt, scheds, now, placement, scfg)}
                import wordown
                if wordown.being_read(c, code, gloss, (shelf_of(flt) or {}).get("topic") or ""):
                    # not the end: the person's books are being read into the deck (a new pack), and will have more
                    out["reading"] = True
                else:
                    why = wordown.why_out(c, code, gloss, (shelf_of(flt) or {}).get("topic") or "")
                    if why:
                        out["why"] = why
                # A CROSSING THAT RUNS OUT (a0.8.5, point 5) says so and offers the nearest widenings that hold
                # something; nothing changes until one is chosen
                wid = _widen(info, c, flt, scheds, now, placement, room, scfg)
                if wid:
                    out["widen"] = wid
                return out
            # a word about to be shown is split or merged first; then ask again
            if kind != "new" and _reconcile(d, c, _base(pick), now):
                continue
            break
        made = _exercise_of(c, d, cfg, flt, every, scheds, known, off, pick, now)
        if made is None:
            # nothing can be made of it (no sentence, no meaning, no picture): skip it this time
            return {"state": "skip", "unit": pick}
        ex, sched, state = made
        post = {"unit": pick, "form": ex["form"], "ref": ex["sentence"], "trans": ex["trans"],
                "reps": int(state.get("reps") or 0),
                # a part split off its word inherits its state with no answers of its own: seen, not new
                "first_sight": not (sched or {}).get("history") and state.get("state", "new") == "new"}
        return {"state": "ok", "unit": pick, "kind": kind, "exercise": ex, "post": post, "form1": on_form1(sched),
                "counts": counts, "next_due": q["next_due"],
                "filter": _said_with_count(info, c, flt, scheds, now, placement, scfg),
                "preview": {k: v["label"] for k, v in srs.preview(state, now, scfg, seed=pick).items()}}


def _exercise_of(c, d, cfg, flt, every, scheds, known, off, pick, now, turn=None, shown=None, prefer_form=None,
                 direction=None):
    """One unit's exercise, as a session makes it -> (exercise, schedule, state), or None when nothing can be made of
    it.  `turn` (the cram's) gives another exercise each time a word comes back.  `shown` (another(), point 7): the
    sentences already shown on the card, never drawn again; the card needs a sentence, of the kind `prefer_form`
    where it can, in `direction`."""
    with _lock(d):
        sched = scheds.get(pick)
        gcfg = gen_cfg(cfg)
        # A MATCH (workstream 11) takes its other words among those met already, of the filter's topic first
        gcfg["met"] = sorted(_studied(scheds))
        if off:
            # THE BOOKS AND VIDEOS SWITCHED OFF (a0.8.3, item 8): their sentences never asked, their topics no match's
            gcfg["shelf_off"] = sorted(off)
        if flt.get("topic"):
            gcfg["topic"] = flt["topic"]
        sh = shelf_of(flt)
        if sh:
            # A BOOK'S OR A VIDEO'S TOPIC (workstream 10.2): its own sentences first where the word has some there,
            # or, asked so, only them
            gcfg["shelf"] = {"name": sh["name"], "only": bool(flt.get("only"))}
        asked = direction
        direction = cfg["direction"]
        if "direction" not in cfg["explicit"] and _fresh(every):
            direction = "comprehension"     # a pair never studied starts with recognising (see _start_direction)
        direction = asked or direction       # another sentence: the card's own direction
        seed = "%s|%s|%d" % (pick, now.date().isoformat(), len((sched or {}).get("history") or []))
        if turn is not None:
            seed += "|cram%d" % turn
        avoid = _blocked_now(c, d)
        if shown is not None:
            seed += "|another%d" % len(shown)
            avoid |= set(shown)
        ex = wordgen.make(c, _unit_for(scheds, pick), sched, gcfg, known, seed=seed,
                          direction=direction, avoid=avoid, need_sentence=shown is not None,
                          prefer_form=prefer_form, keep_meaning_of=shown[-1] if shown else None)
        if ex is None:
            return None
        return ex, sched, (sched or {}).get("state") or srs.new_state()


def filter_said(info, c, flt):
    """WHAT THE STUDY PAGE NAMES OVER THE EXERCISE (workstream 10): the topic by its name, the levels ticked, and for
    a book's or a video's topic asked only with its own sentences, how many of its words have none there (they are
    not asked).  None with no filter."""
    flt = flt or {}
    out = {}
    if flt.get("topic"):
        t = flt["topic"]
        try:
            titles = json.loads((c.execute("SELECT value FROM meta WHERE key='shelf'").fetchone() or ["{}"])[0])
        except (sqlite3.Error, ValueError):
            titles = {}
        out["topic"] = t
        out["name"] = titles.get(t) or t
    if flt.get("added"):
        out["topic"], out["name"] = "added", "Added by me"
    if set_of_topic(flt.get("topic")) is not None:
        out["name"] = flt.get("set_name") or out.get("name")
        out["own_set"] = True
    if flt.get("level") is not None:
        out["levels"] = [int(flt["level"])]
    elif flt.get("levels"):
        out["levels"] = sorted({int(x) for x in flt["levels"]})
    sh = shelf_of(flt)
    if sh and flt.get("only"):
        keys = info.topic_map(c).get(sh["topic"], set())
        lv = set(out.get("levels") or ())
        if lv:
            keys = {k for k in keys if info.words.get(k, (0, 0, 0))[1] in lv}
        mine = shelf_keys(c, sh["name"])
        out["only"] = {"words": len(keys), "without": len(keys - mine)}
    return out or None


def _fresh(every):
    """No word of the pair has been answered yet.  A file that holds only a choice (a word
    kept on form 1 before its first exercise) or a word added by hand and still waiting is
    not study: the pair is still one the learner has no schedule in."""
    return not any(s.get("history") for s in every.values())


def _start_direction(code, gloss, d, cfg):
    """COMPREHENSION FIRST, FOR A PAIR NEVER STUDIED (the specification's settings: "Direction:
    Production; comprehension offered first for a pair the learner has no schedule in").  It is
    the direction the pair's setting starts at, not the direction of one exercise: at the first
    answer in such a pair it is written into the pair's settings, so it lasts -- the Settings
    show it chosen, and the learner turns to production there when recognising is easy.  Left
    unwritten, it held only while the folder was empty and ended at the first answer, or as soon
    as a word was kept on form 1.  A pair studied before, or a direction chosen, is left alone."""
    if "direction" in cfg["explicit"] or not _fresh(_schedules(d)):
        return
    data = _pair(code, gloss)
    data["settings"] = dict(data["settings"], direction="comprehension")
    _write_json(os.path.join(d, "pair.json"), data)


def rating_of(outcome, sched):
    """The scheduler's rating for an answer (the specification's table), or None
    when the answer asks for another try (a synonym: right, but another word is
    wanted).  A learner's override of a judgement counts as right."""
    result = outcome.get("result")
    if result not in RESULTS:
        raise WordsError("result must be one of %s" % ", ".join(RESULTS))
    if result == "self":
        rating = outcome.get("rating")
        if rating not in srs.RATINGS:
            raise WordsError("a self-rated answer needs a rating: %s" % ", ".join(srs.RATINGS))
        return rating
    if outcome.get("override") and result in ("wrong", "typo", "near"):
        # "I was right": right -- and right after the hint when a hint was shown (`hinted`, sent by the page)
        result = "hint" if outcome.get("hinted") else "right"
    if result == "near":
        return None
    if result in ("wrong", "typo"):
        return "again"
    if result == "hint":
        return "hard"
    first = outcome.get("first_sight")
    if first is None:
        first = not (sched or {}).get("history") and \
            ((sched or {}).get("state") or {}).get("state", "new") == "new"
    return "easy" if first else "good"


def answer(code, gloss, unit, outcome, now=None, reps=None):
    """One answer to `unit`: rate it, schedule it, add a history row, write the file.

    outcome: {"form": 1..8, "result": right|hint|wrong|typo|near|self,
              "rating": again|hard|good|easy (self only), "override": bool,
              "typed": str, "ref": sentence ref, "trans": folded translation,
              "hinted": bool (a hint was shown: an override counts as right after the hint),
              "first_sight": bool (default: the word has no answer yet),
              "also": the sentences shown on the card before the one answered ("Another sentence")}
    Returns {"state": "again"} for a synonym (nothing written: try again), else
    {"state": "ok", "rating", "schedule": the file, "split": key|None}.
    Conflict("reviewed") when `reps` is given and the word has moved on."""
    now = _clock(now)
    if not isinstance(outcome, dict):
        raise WordsError("the outcome must be an object")
    if not isinstance(unit, str) or not unit or len(unit) > 400:
        raise WordsError("unit must be a word's key")
    also = outcome.get("also") or []
    if not isinstance(also, list) or len(also) > 200 or not all(isinstance(x, str) and len(x) <= 300 for x in also):
        raise WordsError("also must be the sentences shown before the one answered")
    also = [x for x in dict.fromkeys(also) if x != outcome.get("ref")]
    d = pair_dir(code, gloss)
    cfg = settings(code, gloss)
    scfg = _srs_cfg(cfg)
    with _lock(d):
        sched = _read_sched(d, unit)
        if sched is not None and sched.get("retired") == "merged":
            raise Conflict("this sense was merged back into its word — showing what comes next", "moved")
        state = (sched or {}).get("state") or srs.new_state()
        if reps is not None and (not isinstance(reps, int) or isinstance(reps, bool)
                                 or reps != int(state.get("reps") or 0)):
            raise Conflict("this word was already answered — showing what comes next", "reviewed")
        rating = rating_of(outcome, sched)
        if rating is None:
            return {"state": "again", "result": "near"}
        _start_direction(code, gloss, d, cfg)
        c = _open_pack(code, gloss)
        try:
            if sched is None:
                sched = {"key": unit, "head": unit, "trans": unit.partition("|")[2], "state": state,
                         "history": []}
            if not sched.get("introduced"):
                # A LEVEL IS FIXED WHEN A WORD IS FIRST SHOWN: another device's
                # pack may put the word in another band; this one travels with it.
                w = c.execute("SELECT head, level, rank FROM word WHERE key = ?",
                              (_base(unit),)).fetchone() if c is not None else None
                if w:
                    sched["head"] = sched.get("added") and sched.get("head") or w[0]
                    sched["level"], sched["rank"] = w[1], w[2]
                else:
                    sched.setdefault("level", None)
                    sched.setdefault("rank", None)
                sched["introduced"] = _stamp(now)
            before = state.get("state") if state.get("state") in srs.STATES else "new"
            new = srs.answer(state, rating, now, scfg, seed=unit)
            row = {"at": _stamp(now), "rating": rating, "result": outcome.get("result"), "before": before,
                   "form": outcome.get("form"), "ref": outcome.get("ref"), "trans": outcome.get("trans") or ""}
            if also:
                # ANOTHER SENTENCE (a0.8.5, point 7): one answer for the unit; every sentence drawn on its card counts
                # as shown (wordgen.sentence_order, "never twice running")
                row["also"] = also
            if isinstance(outcome.get("typed"), str) and outcome["typed"]:
                row["typed"] = outcome["typed"][:500]
            if outcome.get("override"):
                row["override"] = True
            if before == "new" and isinstance(sched.get("added"), dict) and not sched["history"] \
                    and not sched["added"].get("set"):
                row["added"] = True         # outside the day's new-word limit
            if _again_open(sched):
                # STUDIED AGAIN (a0.8.5): its first answer since is one of the day's reviews, as the brief says
                row["before"], row["again"] = "review", True
            sched = dict(sched, state=new, history=list(sched["history"]) + [row])
            _write_sched(d, sched)
            split = None
            if c is not None:
                split = _evidence(d, c, sched, now)
                _reconcile(d, c, _base(unit), now)
        finally:
            if c is not None:
                c.close()
        return {"state": "ok", "rating": rating, "schedule": sched, "split": split}


# ---------------------------------------------------------------- adding by hand

def _pack_key(c, word, code):
    f = wordgen.fold(word, code)
    if c is not None and f:
        r = c.execute("SELECT key FROM form WHERE form = ? LIMIT 1", (f,)).fetchone() or \
            c.execute("SELECT key FROM word WHERE key = ?", (f,)).fetchone()
        if r:
            return r[0]
    return f


def _studying(scheds, word):
    """Is the learner studying this word (base key) already?  -> None, or {"key": the unit
    whose review comes soonest, "waiting": an added word not yet shown}.  A file that holds
    only a choice (keep_on_form1 on a word never studied) is not study: such a word can still
    be added, and "already" for it led to a bring-forward that could do nothing."""
    units = [(k, s) for k, s in scheds.items() if _base(k) == word and not _choice_only(s)]
    if not units:
        return None
    waiting = [k for k, s in units if isinstance(s.get("added"), dict) and not s.get("history")
               and s["state"].get("state", "new") == "new"]
    going = sorted((s["state"].get("due") or "", k) for k, s in units if s["state"].get("state", "new") != "new")
    return {"key": going[0][1] if going else (waiting or sorted(k for k, _s in units))[0],
            "waiting": not going and bool(waiting)}


def add_word(code, gloss, text):
    """What the door found for a word the learner typed -- in the language being
    learned, or its meaning in the gloss language.

    {"state": "ok"|"no pack", "query", "found": [{"key", "head", "level", "rank", "gloss",
     "meanings": [{"trans", "shown", "n"}], "sentences", "by": "word"|"meaning",
     "studying": bool, "unit": the unit studied (bring_forward's) | None, "waiting": bool}],
     "dictionary": [{"headword", "senses"}]}"""
    text = (text or "").strip()
    if not text or len(text) > 200:
        raise WordsError("type a word, or its meaning")
    c = _open_pack(code, gloss)
    d = pair_dir(code, gloss)
    found, seen = [], set()
    scheds = _active(_schedules(d))
    try:
        if c is not None:
            hits = []
            k = _pack_key(c, text, code)
            if c.execute("SELECT 1 FROM word WHERE key = ?", (k,)).fetchone():
                hits.append((k, "word"))
            # A translation is stored under the gloss index's key, which for English is a stem
            # ("happy" is kept as "happi", "house" as "hous"): the typed meaning is folded the
            # same way, and its plain spelling is asked for too, as the shown form keeps it.
            g = wordgen.fold_text(text, gloss)
            gx = wordsense.GlossIndex(gloss)
            g2 = " ".join(k for _s, k in gx.tokens(text))
            for (k2,) in c.execute("SELECT key FROM trans WHERE trans IN (?, ?) OR lower(shown) = ? "
                                   "GROUP BY key ORDER BY max(n) DESC LIMIT 12", (g, g2, text.lower())):
                hits.append((k2, "meaning"))
            hits += [(k2, "meaning") for k2, fx in sorted((getattr(c, "fixes", None) or {}).items())
                     if any(d.get("now") and wordgen.fold_text(d["now"], gloss) == g for d in fx.values())]
            for k2, by in hits:
                if k2 in seen:
                    continue
                seen.add(k2)
                w = wordgen._word(c, k2)
                st = _studying(scheds, k2)
                # (fixes.md 29: a meaning the exercises would not show is not shown here either)
                found.append({"key": k2, "head": w["head"], "level": w["level"], "rank": w["rank"],
                              "gloss": w["gloss"] if wordgen.gloss_ok(w) else "", "sentences": w["nsent"], "by": by,
                              "meanings": [{"trans": t["trans"], "shown": t["shown"], "n": t["n"]}
                                           for t in wordgen._trans(c, k2) if wordgen.trans_ok(t)],
                              "studying": st is not None, "unit": (st or {}).get("key"),
                              "waiting": bool((st or {}).get("waiting"))})
    finally:
        if c is not None:
            c.close()
    return {"state": "ok" if c is not None else "no pack", "query": text, "found": found,
            "dictionary": _dictionary(code, text)}


def _dictionary(code, text):
    try:
        import lookup                                          # noqa: E402
        if not lookup.available(code):
            return []
        res = lookup.look_up(code, text) or {}
    except Exception:                                          # the dictionary is a help, never a fault
        return []
    out = []
    for w in res.get("words") or ():
        for h in (w.get("hits") or ())[:4]:
            out.append({"headword": h.get("headword") or "", "senses": list(h.get("senses") or [])[:6]})
    return out


def add_confirm(code, gloss, word, meaning, sentence=None, now=None, own=None):
    """Add a word by hand, with the meaning the learner met it in and, if they
    like, a sentence of their own.  It goes to the front of the next session,
    outside the day's new-word limit, and into the topic "Added by me".

    `own`: the learner typed the meaning (True) or tapped one the door offered (False); kept as
    `added.own`, so the ⓘ sheet names a meaning they typed as theirs.  None: not said (an
    older page), and wordgen.own_meaning judges by the meaning itself.

    {"state": "added", "key"} or, for a word already studied,
    {"state": "already", "key", "due", "waiting"}: bring_forward() then brings its next review
    forward; `waiting` says it was added and is first in the next session already.  A word kept
    on form 1 before it was ever studied is added, and keeps that choice."""
    now = _clock(now)
    word = (word or "").strip()
    meaning = (meaning or "").strip()
    if not word or len(word) > 200:
        raise WordsError("the word is missing")
    if len(meaning) > 300 or (sentence and len(sentence) > 400):
        raise WordsError("the meaning or the sentence is too long")
    d = pair_dir(code, gloss)
    c = _open_pack(code, gloss)
    try:
        key = _pack_key(c, word, code)
        if not key:
            raise WordsError("the word is missing")
        with _lock(d):
            scheds = _active(_schedules(d))
            st = _studying(scheds, key)
            if st is not None:
                return {"state": "already", "key": st["key"], "due": scheds[st["key"]]["state"].get("due"),
                        "waiting": st["waiting"]}
            # the word's choice of form 1, if it made one before it was studied, goes with it
            # (the module's own next() hides the builtin: a list, not next(iter))
            form1 = ([s["form1"] for k, s in sorted(scheds.items())
                      if _base(k) == key and isinstance(s.get("form1"), dict)] or [None])[0]
            unit, head = key, word
            if c is not None:
                w = wordgen._word(c, key)
                if w:
                    head = w["head"]
                t = wordgen.fold_text(meaning, gloss)
                lead = wordgen.unit_map(c, key).get(t) or t          # (a meaning of another's unit: E)
                r = c.execute("SELECT trans FROM trans WHERE key = ? AND trans = ? AND split = 1",
                              (key, lead)).fetchone()
                if r:
                    unit = "%s|%s" % (key, r[0])
            sched = {"key": unit, "head": head, "trans": unit.partition("|")[2], "level": None, "rank": None,
                     "introduced": None,
                     "added": dict({"at": _stamp(now), "meaning": meaning, "sentence": (sentence or "").strip()},
                                   **({"own": bool(own)} if own is not None else {})),
                     "state": srs.new_state(), "history": []}
            if form1:
                sched["form1"] = form1
            _write_sched(d, sched)
            return {"state": "added", "key": unit}
    finally:
        if c is not None:
            c.close()


def bring_forward(code, gloss, unit, now=None):
    """Make a word studied already due now (the answer to "already").  -> {"state": "ok", "key",
    "due", "moved"}: `moved` false for a word not yet shown (added and waiting), which is first in
    the next session already and has no review to bring forward."""
    now = _clock(now)
    d = pair_dir(code, gloss)
    with _lock(d):
        sched = _read_sched(d, unit)
        if sched is None:
            raise WordsError("that word is not being studied")
        st = dict(sched["state"])
        moved = st.get("state", "new") != "new"
        if moved:
            st["due"] = now.isoformat()
            sched = dict(sched, state=st, brought=_stamp(now))
            _write_sched(d, sched)
        return {"state": "ok", "key": unit, "due": st.get("due"), "moved": moved}


def keep_on_form1(code, gloss, word, on, now=None):
    """Keep a word on the bank cloze (form 1), or let it be typed again.

    The specification, "Typed answers": "Where typing the target script is a barrier, the
    learner can keep a word on form 1."  It is the WORD's choice, so it is written into every
    schedule file of the word (the whole word and its parts; a part split later inherits it)
    as `form1: {"on", "at"}` -- a schedule file, so it travels with sync like the rest of the
    schedule, and its `at` lets the newer choice win between two devices that both changed it
    without answering.  A word never studied gets a file of its own, as a word added by hand
    does, so the choice is kept before its first exercise.  -> {"state": "ok", "on", "units"}"""
    now = _clock(now)
    word = _base((word or "").strip())
    if not word:
        raise WordsError("the word is missing")
    d = pair_dir(code, gloss)
    mark = {"on": bool(on), "at": _stamp(now)}
    with _lock(d):
        scheds = _schedules(d)
        units = [k for k in sorted(scheds) if _base(k) == word]
        if not units:
            head = word
            c = _open_pack(code, gloss)
            try:
                w = wordgen._word(c, word) if c is not None else None
            finally:
                if c is not None:
                    c.close()
            if w is None:
                raise WordsError("the door does not know that word")
            _write_sched(d, {"key": word, "head": w["head"], "trans": "", "level": None, "rank": None,
                             "introduced": None, "form1": mark, "state": srs.new_state(), "history": []})
            return {"state": "ok", "on": mark["on"], "units": [word]}
        for k in units:
            _write_sched(d, dict(scheds[k], form1=mark))
        return {"state": "ok", "on": mark["on"], "units": units}


def on_form1(sched):
    """Is this schedule's word kept on the bank cloze (keep_on_form1)?"""
    f = (sched or {}).get("form1")
    return bool(f.get("on")) if isinstance(f, dict) else False


# ---------------------------------------------------------------- studying a word again (a0.8.5)

def _again_open(s):
    """A word studied again (study_again) and not answered since -> the time it was asked, else None."""
    a = (s or {}).get("again")
    at = _parse(a.get("at")) if isinstance(a, dict) and a.get("at") else None
    if at is None:
        return None
    last = _answered(s)
    return at if last is None or last < at else None


def _again_moot(s, now):
    """Study again would change nothing (a0.8.5's look-and-use review): the unit is learning on its first step and due
    now -- where study_again would put it -- or studied again and not answered since."""
    if _again_open(s) is not None:
        return True
    st = (s or {}).get("state") or {}
    if st.get("state") not in ("learning", "relearning"):
        return False
    try:
        if int(st.get("step") or 0) != 0:
            return False
    except (TypeError, ValueError):
        return False
    due = _parse(st.get("due")) if st.get("due") else None
    return due is not None and due <= now


def _again_waiting(scheds, skip=(), inside=None):
    """The units studied again and waiting for their answer, in the order asked for (oldest first)."""
    rows = []
    for k, s in scheds.items():
        at = _again_open(s)
        if at is None or k in skip or _base(k) in skip or (inside is not None and not inside(k, s)):
            continue
        rows.append((at, k))
    return [k for _at, k in sorted(rows)]


def _studied_unit(s):
    return bool(s) and not s.get("retired") and bool(s.get("history")) and \
        (s.get("state") or {}).get("state", "new") != "new"


def _write_text(path, text):
    """A file put back exactly as it was (Undo of Study again): atomic, as _write_json."""
    tmp = os.path.join(os.path.dirname(path), ".%s.%s.tmp" % (os.path.basename(path), secrets.token_hex(4)))
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    if synctouch is not None:
        synctouch.touch(path)


def study_again(code, gloss, unit, now=None):
    """STUDY AGAIN (a0.8.5, docs/words.md "Study again"): a word studied already goes back to the scheduler's first
    relearning step (a review: relearning, its interval the one a lapse would give; a word still learning: its first
    learning step), due now, and comes first in the next session, even past the day's review limit.  Its answers,
    its history, its ease, its counts, its sets and its choices are kept: nothing is lost, so the page asks nothing.
    The change is the schedule's, so it syncs as any change of it does (`brought`: newest wins between two copies
    with the same answers; an answer given on another device meanwhile is newer and wins).  `unit` is a unit's key,
    or a word's: then every sense of it studied.  The files as they were are kept in undo/ (study_again_undo, this
    device only).  -> {"state": "ok", "key", "units", "due", "stage", "undo": the copy's id}"""
    now = _clock(now)
    if not isinstance(unit, str) or not unit or len(unit) > 400:
        raise WordsError("unit must be a word's key")
    d = pair_dir(code, gloss)
    scfg = _srs_cfg(settings(code, gloss))
    with _lock(d):
        every = _schedules(d)
        units = [unit] if _studied_unit(every.get(unit)) else \
            sorted(k for k, s in every.items() if _base(k) == unit and "|" in k and _studied_unit(s))
        if not units:
            raise WordsError("only a word studied already can be studied again: a new word, or one added and "
                             "waiting, comes first in the next session already")
        texts = {}
        for k in units:
            with open(os.path.join(d, "schedule", file_of(k)), encoding="utf-8", newline="") as fh:
                texts[file_of(k)] = fh.read()
        doc = _new_copy(d, "again", now, {}, key=unit, texts=texts,
                        answers={file_of(k): len(every[k].get("history") or []) for k in units})
        writes = []
        for k in units:
            sched = _read_sched(d, k)
            st = sched["state"]
            lapse = srs.answer(st, "again", now, scfg, seed=k)
            new = dict(st, state=lapse["state"], step=0, interval=lapse.get("interval", st.get("interval")),
                       due=now.isoformat())
            writes.append((os.path.join(d, "schedule", file_of(k)),
                           dict(sched, state=new, brought=_stamp(now), again={"at": _stamp(now)})))
        _write_many(writes)
    stage = wordgen.stage(writes[0][1])
    return {"state": "ok", "key": unit, "units": units, "due": now.isoformat(), "stage": stage, "undo": doc["id"]}


def study_again_undo(code, gloss, copy_id, now=None):
    """UNDO OF STUDY AGAIN: the word's files put back byte for byte, unless it was answered since (then it is left
    as it is: the answer is newer).  The copy is then thrown away.  -> {"state": "ok", "back": units}"""
    now = _clock(now)
    if not isinstance(copy_id, str) or not _UNDO_ID.match(copy_id):
        raise WordsError("which copy?")
    d = pair_dir(code, gloss)
    with _lock(d):
        doc = next_of(x for x in _copies(d, now) if x.get("id") == copy_id and x.get("kind") == "again")
        if doc is None:
            raise WordsError("there is nothing to undo")
        every = _schedules(d)
        back = []
        for name, text in sorted((doc.get("texts") or {}).items()):
            key = key_of(name)
            if key is None or not isinstance(text, str):
                continue
            if len((every.get(key) or {}).get("history") or []) != int((doc.get("answers") or {}).get(name) or 0):
                continue                         # answered since: that answer stands
            _write_text(os.path.join(d, "schedule", name), text)
            back.append(key)
        try:
            os.unlink(os.path.join(_undo_dir(d), doc["id"] + ".json"))
        except OSError:
            pass
    return {"state": "ok", "back": back}


# ---------------------------------------------------------------- cram (a0.8.5)

def _cram_draw(c, d, code, gloss, topic, cfg):
    """A cram's words -> (met units, every unit, the filter, its name).  `met`: answered at least once.  `every`: the
    met ones, the words added by hand and waiting, and every word of the topic the pack can make an exercise for --
    as a session would bring it in, whatever the levels, the placement marker and the day's limits."""
    if not isinstance(topic, str) or not topic or len(topic) > 200:
        raise WordsError("which topic?")
    sid = set_of_topic(topic)
    if sid is not None and _set_doc(d, sid) is None:
        raise WordsError("there is no such set")
    info = _pack_info(c, code, gloss)
    flt = _set_filter(d, {"topic": topic})
    every = _schedules(d)
    scheds = _active(every)
    if flt.get("set_keys") is not None:
        keys = set(flt["set_keys"])
    elif topic == "added":
        keys = {_base(k) for k, s in scheds.items() if isinstance(s.get("added"), dict)}
    else:
        keys = set(info.topic_map(c).get(topic) or ())
    met = sorted(k for k, s in scheds.items() if _base(k) in keys and
                 (s.get("history") or s["state"].get("state", "new") != "new"))
    waiting = sorted(k for k, s in scheds.items() if _base(k) in keys and isinstance(s.get("added"), dict)
                     and not s.get("history") and s["state"].get("state", "new") == "new")
    off = shelf_off(c, cfg)
    cands = [] if topic == "added" else _new_candidates(
        info, c, dict(flt, below=True), scheds, None, set(), int(cfg.get("lowest_source") or wordgen.ALONE),
        recall=cfg.get("practice") == "recall", gone=shelf_gone(c, cfg, off))
    allw = sorted(set(met) | set(waiting) | {k for _l, _r, k in cands})
    said = filter_said(info, c, flt) or {}
    return met, allw, flt, said.get("name") or topic


def cram_plan(code, gloss, topic, now=None):
    """What Cram… would draw -> {"met": words met at least once, "all": every word, "name"}."""
    c = _open_pack(code, gloss)
    d = pair_dir(code, gloss)
    if c is None:
        doc = _set_doc(d, set_of_topic(topic)) if set_of_topic(topic) is not None else None
        return {"met": 0, "all": 0, "name": (doc or {}).get("name") or topic}
    try:
        with _lock(d):
            met, allw, _flt, name = _cram_draw(c, d, code, gloss, topic, settings(code, gloss))
        return {"met": len(met), "all": len(allw), "name": name}
    finally:
        c.close()


def cram(code, gloss, topic, met_only, seed="", now=None):
    """A CRAM'S ORDER (a0.8.5): every word of the choice once, in a random order of its own -> {"units", "name"}.
    It writes nothing (the last choice is the page's to keep, a pair setting: cram_met)."""
    c = _open_pack(code, gloss)
    if c is None:
        return _no_pack(code, gloss)
    d = pair_dir(code, gloss)
    try:
        with _lock(d):
            met, allw, _flt, name = _cram_draw(c, d, code, gloss, topic, settings(code, gloss))
    finally:
        c.close()
    units = list(met if met_only else allw)
    # THE SAME DRAW AS A SESSION'S (a0.8.5, own books first C6): every word once, the commoner likelier early
    info = _PACKS.get(wordpack.path_for(code, gloss))
    words = getattr(info and info[-1], "words", None) or {}
    units = draw_order(units, lambda u: (words.get(_base(u)) or (10 ** 9,))[0],
                       random.Random(str(seed) or secrets.token_hex(8)))
    return {"state": "ok", "units": units, "name": name}


def cram_exercise(code, gloss, unit, topic, now=None, turn=0):
    """One cram exercise: the form the word's own stage gives (a word never met: a new word's), made as a session
    makes it -- and nothing written.  -> next()'s {"state": "ok", "unit", "kind": "cram", "exercise", "post", ...},
    {"state": "skip", "unit"} when nothing can be made of it."""
    now = _clock(now)
    if not isinstance(unit, str) or not unit or len(unit) > 400:
        raise WordsError("unit must be a word's key")
    c = _open_pack(code, gloss)
    if c is None:
        return _no_pack(code, gloss)
    try:
        d = pair_dir(code, gloss)
        cfg = settings(code, gloss)
        info = _pack_info(c, code, gloss)
        placement = placement_rank(code, gloss)
        with _lock(d):
            flt = _set_filter(d, {"topic": topic} if topic else {})
            every = _schedules(d)
        scheds = _active(every)
        off = shelf_off(c, cfg)
        made = _exercise_of(c, d, cfg, flt, every, scheds, _known(info, scheds, placement), off, unit, now,
                            turn=int(turn or 0))
        if made is None:
            return {"state": "skip", "unit": unit}
        ex, sched, state = made
        post = {"unit": unit, "form": ex["form"], "ref": ex["sentence"], "trans": ex["trans"],
                "reps": int(state.get("reps") or 0),
                "first_sight": not (sched or {}).get("history") and state.get("state", "new") == "new"}
        return {"state": "ok", "unit": unit, "kind": "cram", "exercise": ex, "post": post, "form1": on_form1(sched),
                "counts": None, "next_due": None, "filter": filter_said(info, c, flt), "preview": {}}
    finally:
        c.close()


def cram_answer(code, gloss, unit, outcome):
    """A cram's judgement, written nowhere -> {"state": "ok", "rating", "again": the word comes back before the end},
    or {"state": "again"} for a synonym (try again), as answer() says it."""
    if not isinstance(outcome, dict):
        raise WordsError("the outcome must be an object")
    d = pair_dir(code, gloss)
    with _lock(d):
        sched = _schedules(d).get(unit) if isinstance(unit, str) else None
    rating = rating_of(outcome, sched)
    if rating is None:
        return {"state": "again", "result": "near"}
    return {"state": "ok", "rating": rating, "again": rating == "again"}


# ---------------------------------------------------------------- bad sentences

def block(code, gloss, ref, src="", now=None):
    """Bad sentence: the pair `ref` is never offered again, on any device (the
    list is combined by union).  A pivoted pair is dropped for good the same way."""
    now = _clock(now)
    if not isinstance(ref, str) or not ref or len(ref) > 200:
        raise WordsError("which sentence?")
    d = pair_dir(code, gloss)
    entry, said = {"at": _stamp(now), "src": (src or "")[:400]}, ""
    if ref.startswith("chunk:"):
        c = _open_pack(code, gloss)
        if c is not None:
            try:
                said = _said_by(c, ref, src) or _chunk_text(c, ref)
            finally:
                c.close()
    with _lock(d):
        data = _read_json(os.path.join(d, "blocked.json")) or {}
        refs = data.get("refs") if isinstance(data.get("refs"), dict) else {}
        refs[ref] = entry
        if said:
            _report(refs, ref, entry, said)
        _write_json(os.path.join(d, "blocked.json"), {"refs": refs})
    return {"state": "ok", "blocked": reports(refs)}


def blocked(code, gloss):
    """{ref: {"at", "src"}} of the pair."""
    return dict(_blocked_refs(pair_dir(code, gloss)))


# ---------------------------------------------------------------- placement

def placement_items(code, gloss, seed="", n=PLACEMENT_ITEMS):
    """A short placement test: `n` meaning choices from ascending ranks (spread
    evenly on a log scale from the commonest words to the rarest).

    {"state": "ok", "items": [{"key", "head", "rank", "level", "markdown",
     "options": [meaning, ...], "answer": index}]}"""
    import math
    import random
    c = _open_pack(code, gloss)
    if c is None:
        return _no_pack(code, gloss)
    try:
        info = _pack_info(c, code, gloss)
        G = languages.get_or_default(gloss)
        rng = random.Random("placement|%s" % seed)
        top = info.ranks[-1] if info.ranks else 0
        items, used = [], set()
        lo = min(50, max(1, top))
        for i in range(n):
            target = lo * (top / lo) ** (i / max(1, n - 1)) if top > lo else lo
            j = bisect.bisect_left(info.ranks, target)
            for k in sorted(range(len(info.ranks)), key=lambda x: abs(x - j))[:60]:
                key = info.by_rank[k][1]
                if key in used:
                    continue
                w = wordgen._word(c, key)
                t = [x for x in wordgen._trans(c, key) if wordgen.trans_ok(x)]       # (fixes.md 29)
                right = (t[0]["shown"] if t else "") or (w["gloss"] if wordgen.gloss_ok(w) else "")
                if not right:
                    continue
                others = wordgen._distractors(c, w, wordgen.OPTIONS - 1, rng, want="gloss",
                                              right=[x["shown"] for x in t] + [w["gloss"]])
                if len(others) < 2:
                    continue
                opts = [right] + [v for v, _k in others]
                rng.shuffle(opts)
                used.add(key)
                md = wordgen._block("single-choice", [
                    ("prompt", "What does %s mean?" % wordgen._tl(w["head"]))],
                    ["- [%s] %s" % ("x" if o == right else " ", wordgen._gl(o, G)) for o in opts])
                items.append({"key": key, "head": w["head"], "rank": w["rank"], "level": w["level"],
                              "markdown": md, "options": opts, "answer": opts.index(right)})
                break
        items.sort(key=lambda x: x["rank"])
        return {"state": "ok", "items": items}
    finally:
        c.close()


def placement_done(code, gloss, answers, now=None):
    """Store the placement marker from the test's answers ([{"rank", "right"}]):
    walking up the ranks, the learner "starts to miss" where two of three answers
    in a row are wrong; the marker is the rank of the last right answer before
    the first miss of that stretch.  Words up to it are never scheduled unless
    asked for.  An empty list clears the marker."""
    now = _clock(now)
    if not isinstance(answers, list):
        raise WordsError("answers must be a list")
    rows = sorted(((int(a.get("rank") or 0), bool(a.get("right"))) for a in answers if isinstance(a, dict)))
    rank, last_right, window = 0, 0, []
    for i, (r, ok) in enumerate(rows):
        window = (window + [(r, ok)])[-3:]
        if ok:
            last_right = r
        if sum(1 for _r, o in window if not o) >= 2:
            first_miss = _first(w for w in window if not w[1])
            rank = max([x for x, o in rows[:i + 1] if o and x < first_miss[0]] or [0])
            break
    else:
        rank = last_right
    d = pair_dir(code, gloss)
    with _lock(d):
        data = _pair(code, gloss)
        if rows:
            data["placement"] = {"rank": rank, "at": _stamp(now)}
        else:
            data.pop("placement", None)
        _write_json(os.path.join(d, "pair.json"), data)
    return {"state": "ok", "rank": rank if rows else None}


def _first(it):
    for x in it:
        return x
    return None


# ---------------------------------------------------------------- your words: the list, forgetting, the reset (a0.8.4)
#
# docs/words.md "Your words, forgetting a word, resetting a pair".  The list is every word of the pair the person
# has met: the words studied (a schedule file), the words added by hand and waiting, and the words the placement
# test counted as known (below the marker, no file).  Forgetting a word deletes its schedule files; resetting the
# pair deletes every schedule, sends the words added by hand back to waiting and takes the placement marker away.
# Both first copy what they delete into words/<pair>/undo/ (never a unit of sync: docs/sync.md "anything else in a
# pair's folder"), kept UNDO_DAYS days, so they can be brought back where they were done.  "On this device only"
# is the sync's business (lib/wordlist.py hands `quiet` in: syncexchange.change_quietly); this module only writes
# the files, with the one mark a reset on this device alone needs: here.json's `reset_at`, which hides a placement
# marker older than it on this device and travels nowhere.

UNDO_DAYS = 30                 # how long a reset or a forgotten word can be brought back (the owner: "Yes, undoable")
UNDO_DIR = "undo"              # words/<pair>/undo/<id>.json: the copies; never synced
HERE_FILE = "here.json"        # words/<pair>/here.json: this device's own marks about the pair; never synced
LIST_PAGE = 50                 # rows of the list the server answers at a time
LIST_PAGE_MAX = 200
LIST_STAGES = ("new", "learning", "young", "mature", "known")
LIST_ORDERS = ("due", "alpha", "last")
# the step of the exercise ladder a word last reached: the type of its last answer (wordgen.TYPES' names; forms 6
# and 8 are two types each, and the history keeps the form only)
FORM_SAID = {1: "Choose the missing word", 2: "Type the missing word", 3: "Build the sentence",
             4: "Translate the whole sentence", 5: "Choose the meaning", 6: "A card: the word or its meaning",
             7: "The word for a picture", 8: "A picture to choose"}
_UNDO_ID = __import__("re").compile(r"^[0-9]{8}T[0-9]{6}-[0-9a-f]{8}$")


def _here(d):
    return _read_json(os.path.join(d, HERE_FILE)) or {}


def placement_rank(code, gloss):
    """The placement marker's rank as this device counts it, 0 for none: a marker set before a reset made on this
    device only (here.json `reset_at`) is not counted here; a placement test taken since (a newer `at`, here or on
    another device) is."""
    d = pair_dir(code, gloss)
    p = _pair(code, gloss).get("placement") or {}
    rank = p.get("rank") or 0
    cut = _parse(_here(d).get("reset_at")) if _here(d).get("reset_at") else None
    if rank and cut is not None:
        at = _parse(p.get("at")) if p.get("at") else None
        if at is None or at <= cut:
            return 0
    return rank


def search_fold(text, code):
    """A search typed in the list, and what it is matched against, folded alike (docs/words.md "Your words"): the
    door's spelling fold (the dictionary's fold: case and the language's marks; the spelling table: hamza seats, ة,
    ى, the nukta, ı; the accents of the accented languages; the keyboards' letters), then for every language the
    marks on a Latin, Greek or Cyrillic letter, and the Arabic and Persian letters that are one letter to a person
    searching (ي ى ی, ك ک, ة ه ۀ, the alef's seats).  Not a judge of answers: only what is found."""
    import unicodedata
    t = wordgen.spelling_fold(text or "", code)
    out = []
    for ch in unicodedata.normalize("NFD", t):
        if unicodedata.category(ch).startswith("M") and out and (ord(out[-1]) < 0x0590 or 0x1E00 <= ord(out[-1]) < 0x2000):
            continue
        out.append(ch)
    t = unicodedata.normalize("NFC", "".join(out))
    return t.translate(_ONE_LETTER).casefold()


_ONE_LETTER = str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک", "ة": "ه",
                             "ۀ": "ه", "أ": "ا", "إ": "ا", "آ": "ا",
                             "ٱ": "ا", "ـ": None, "‌": None, "‍": None})


def _uid(code, gloss, key):
    """The sync unit of a schedule (lib/syncunits.py `wordprog:<pair>/<file>`)."""
    return "wordprog:%s/%s" % (pair_name(code, gloss), file_of(key)[:-5])


def _unit_stage(s):
    st = (s.get("state") or {}).get("state")
    if st in ("learning", "relearning"):
        return "learning"
    if st == "review":
        return "mature" if wordgen.stage(s) == "mature" else "young"
    return "new"


def _step_of(units):
    rows = [(h.get("at") or "", h.get("form")) for _k, s in units for h in s.get("history") or []
            if isinstance(h, dict) and h.get("form")]
    if not rows:
        return None
    form = max(rows)[1]
    return {"form": form, "said": FORM_SAID.get(form, "")}


_MEANINGS = {}                 # pack path -> (mark, {key: (head, [meanings])}): what the list shows of a pack's word
_SOUNDS = {}                   # (code, head) -> the word's sound from the dictionary, or ""
_SOUND_FROM = {}               # (code, head) -> the name of the list of sounds that gave _SOUNDS's (a0.8.5)


def _pack_words(c, code, gloss, keys):
    """{key: (head, [meanings shown])} of these pack words, as the exercises would show them (fixes.md 29: no meaning
    the door hides), kept per pack file."""
    path = wordpack.path_for(code, gloss)
    st = os.stat(path)
    mark = (st.st_mtime_ns, st.st_size, getattr(c, "stamp", ()), getattr(c, "own", None))
    got = _MEANINGS.get(path)
    if got is None or got[0] != mark:
        got = _MEANINGS[path] = (mark, {})
    cache = got[1]
    for k in keys:
        if k in cache:
            continue
        w = wordgen._word(c, k)
        if w is None:
            cache[k] = None
            continue
        means = [t["shown"] for t in wordgen._trans(c, k) if wordgen.trans_ok(t) and t.get("shown")]
        if not means and w.get("gloss") and wordgen.gloss_ok(w):
            means = [w["gloss"]]
        cache[k] = (w["head"], means)
    return {k: cache.get(k) for k in keys}


def _sound(code, head):
    """The word's sound where the language's line has one (the reading, else the transliteration the dictionary
    gives), or "".  Asked of the dictionary once per word and kept: a device without one has none."""
    L = languages.get_or_default(code)
    if not (L.reading or L.require_tr):
        return ""
    k = (L.key, head)
    if k not in _SOUNDS:
        r = wordgen.reading_of(code, head) or {}
        _SOUNDS[k] = (r.get("reading") or r.get("translit") or "").strip()
        if _SOUNDS[k] and r.get("from"):
            _SOUND_FROM[k] = r["from"]          # a list of sounds' (a0.8.5, wordgen.reading_of): marked whose
    return _SOUNDS[k]


_WARMING = {}                   # language key -> the thread asking the dictionary for the sounds of a list's words


def _warm_sounds(code, heads):
    """Ask the dictionary for every listed word's sound in the background, once a list is opened: the first search
    would otherwise wait for all of them (measured on a real Persian pack of 410 words: 1.3 s, then 0.1 s).  One
    thread a language; returns it, or None when nothing is left to ask."""
    L = languages.get_or_default(code)
    if not (L.reading or L.require_tr):
        return None
    todo = [h for h in dict.fromkeys(heads) if (L.key, h) not in _SOUNDS]
    if not todo:
        return None
    with _LOCKS_GUARD:
        t = _WARMING.get(L.key)
        if t is not None and t.is_alive():
            return t

        def run():
            for h in todo:
                _sound(code, h)
        t = _WARMING[L.key] = threading.Thread(target=run, name="words-sounds-" + L.key, daemon=True)
        t.start()
    return t


def _rows(code, gloss, now):
    """Every word of the pair the person has met, one row a word (docs/words.md "Your words": the row's fields)."""
    d = pair_dir(code, gloss)
    cfg = settings(code, gloss)
    scfg = _srs_cfg(cfg)
    today = srs.day_number(now, scfg)
    with _lock(d):
        every = _schedules(d)
        # the sets of the learner's own (a0.8.4): each word's sets by name, and their words not met yet
        in_sets = {}
        for sid in _set_ids(d):
            doc = _set_doc(d, sid)
            if doc is None:
                continue
            for m in _set_members(d, sid):
                in_sets.setdefault(m["key"], []).append(doc["name"])
    by = {}
    for k, s in every.items():
        if _choice_only(s):
            continue                    # a choice about a word never studied (keep_on_form1): not met
        by.setdefault(_base(k), []).append((k, s))
    c = _open_pack(code, gloss)
    try:
        info = _pack_info(c, code, gloss) if c is not None else None
        placed = info.placed(placement_rank(code, gloss)) - set(by) if info is not None else set()
        only_set = set(in_sets) - set(by) - placed
        packw = _pack_words(c, code, gloss, sorted(set(by) | placed | only_set)) if c is not None else {}
    finally:
        if c is not None:
            c.close()
    rows = []
    for word, units in by.items():
        active = [(k, s) for k, s in units if not s.get("retired")] or units
        stages = [_unit_stage(s) for _k, s in active]
        going = [x for x in stages if x != "new"]
        waiting = not going and all(isinstance(s.get("added"), dict) and not s.get("history") for _k, s in active)
        in_set = waiting and all(_waits_in_set(s) for _k, s in active)
        order = ("learning", "young", "mature")
        stage = min(going, key=order.index) if going else "new"
        dues = [srs.due_at(s["state"]) for _k, s in active if _unit_stage(s) != "new"]
        dues = [x for x in dues if x is not None]
        due = min(dues) if dues else None
        last = [t for t in (_answered(s) for _k, s in units) if t is not None]
        pw = packw.get(word)
        heads = [s.get("head") for k, s in units if "|" not in k and s.get("head")] + \
                [s.get("head") for _k, s in units if s.get("head")]
        head = (pw[0] if pw else None) or (heads[0] if heads else word)
        means = []
        for _k, s in units:
            if isinstance(s.get("added"), dict) and s["added"].get("meaning"):
                means.append(s["added"]["meaning"])
        means += list(pw[1]) if pw else []
        senses = sorted(k.partition("|")[2] for k, _s in active if "|" in k)
        lvl = next_of(s.get("level") for _k, s in units if s.get("level")) or (info.words.get(word, (0, 0, 0))[1]
                                                                                  if info is not None else 0)
        rows.append({"key": word, "file": file_of(word)[:-5], "head": head, "meanings": _uniq(means),
                     "kind": "set" if in_set else "added" if waiting else "studied",
                     "stage": "new" if waiting else stage, "sets": in_sets.get(word, []),
                     "step": _step_of(units), "due": due.isoformat() if due else None,
                     "due_in": (srs.day_number(due.astimezone(now.tzinfo), scfg) - today) if due else None,
                     "last": max(last).isoformat() if last else None, "level": lvl or 0,
                     "rank": (info.words.get(word, (0, 0, 0))[0] if info is not None else 0) or 0,
                     "answers": sum(len(s.get("history") or []) for _k, s in units),
                     "senses": senses, "units": sorted(k for k, _s in units),
                     # STUDIED AGAIN (a0.8.5) and not answered since: first in the next session
                     "again": any(_again_open(s) is not None for _k, s in units),
                     # Study again would change nothing for any of its units: the button is not drawn
                     "again_moot": all(_again_moot(s, now) for _k, s in active),
                     # the rows Your words draws for it: one a unit reviewed (_per_unit), at least one
                     "n_meanings": max(1, len(active))})
    for word in placed:
        pw = packw.get(word)
        rank, lvl, _n = info.words[word]
        # a word the placement test counted as known and the learner put in a set: one to learn in that set
        in_one = word in in_sets
        rows.append({"key": word, "file": file_of(word)[:-5], "head": pw[0] if pw else word,
                     "meanings": list(pw[1]) if pw else [], "kind": "set" if in_one else "known",
                     "stage": "new" if in_one else "known", "step": None,
                     "due": None, "due_in": None, "last": None, "level": lvl or 0, "rank": rank or 0, "answers": 0,
                     "senses": [], "units": [], "sets": in_sets.get(word, [])})
    for word in only_set:
        # A WORD PUT IN A SET AND NOT STUDIED YET (a0.8.4): "in Colours, not studied yet"
        pw = packw.get(word)
        rank, lvl, _n = info.words.get(word, (0, 0, 0)) if info is not None else (0, 0, 0)
        rows.append({"key": word, "file": file_of(word)[:-5], "head": pw[0] if pw else word,
                     "meanings": list(pw[1]) if pw else [], "kind": "set", "stage": "new", "step": None,
                     "due": None, "due_in": None, "last": None, "level": lvl or 0, "rank": rank or 0, "answers": 0,
                     "senses": [], "units": [], "sets": in_sets[word]})
    return rows, info


def next_of(it):
    """The first true item of an iterable, or None (the module's own next() is the door's)."""
    for x in it:
        if x:
            return x
    return None


def _uniq(items):
    seen, out = set(), []
    for x in items:
        f = (x or "").casefold()
        if f and f not in seen:
            seen.add(f)
            out.append(x)
    return out


def _per_unit(code, gloss, page, now):
    """ONE ROW PER UNIT on Your words (a0.8.5, the meanings brief H): each row of the page gets `per_unit`, one item
    per unit the word is reviewed in -- {"unit": its key, "meaning": what it reviews (the pack's units through
    `wordgen.unit_map`: "bank, bench" for a unit that holds both), "stage", "step", "due", "due_in", "last",
    "answers", "again"} -- a retired part left out, as the row leaves it.  A pack built before a0.8.5 (no `meaning`):
    one item per schedule.  A word with no schedule (known, or only in a set): [].  Additive: the row's own fields
    are as they were."""
    d = pair_dir(code, gloss)
    scfg = _srs_cfg(settings(code, gloss))
    today = srs.day_number(now, scfg)
    with _lock(d):
        every = _schedules(d)
    c = _open_pack(code, gloss)
    try:
        for r in page:
            units = [(k, every[k]) for k in r.get("units") or [] if k in every]
            active = [(k, x) for k, x in units if not x.get("retired")] or units
            um = wordgen.unit_map(c, r["key"]) if c is not None else {}
            trans = [t for t in (wordgen._trans(c, r["key"]) if c is not None else [])
                     if wordgen.trans_ok(t) and t.get("shown")]
            shown = {t["trans"]: t["shown"] for t in trans}
            split = set()
            for k, _x in active:
                if "|" in k:
                    split |= wordgen.members_of(um, k.partition("|")[2])
            items = []
            for k, x in active:
                added = x.get("added") if isinstance(x.get("added"), dict) else None
                if added and added.get("meaning"):
                    meaning = added["meaning"]
                elif "|" in k:
                    lead = k.partition("|")[2]
                    mem = wordgen.members_of(um, lead)
                    names = [shown.get(lead, lead)] + [t["shown"] for t in trans if t["trans"] in mem and
                                                       t["trans"] != lead]
                    meaning = ", ".join(_uniq(names))
                else:
                    own = [t["shown"] for t in trans if t["trans"] not in split]
                    meaning = ", ".join(_uniq(own or r.get("meanings") or []))
                st = _unit_stage(x)
                due = srs.due_at(x["state"]) if st != "new" and isinstance(x.get("state"), dict) else None
                last = _answered(x)
                items.append({"unit": k, "meaning": meaning, "stage": "new" if added and not x.get("history") else st,
                              "step": _step_of([(k, x)]), "due": due.isoformat() if due else None,
                              "due_in": (srs.day_number(due.astimezone(now.tzinfo), scfg) - today) if due else None,
                              "last": last.isoformat() if last else None,
                              "answers": len(x.get("history") or []), "again": _again_open(x) is not None,
                              "again_moot": _again_moot(x, now)})
            r["per_unit"] = items
    finally:
        if c is not None:
            c.close()


def word_list(code, gloss, q="", stage=None, level=None, topic=None, order="due", offset=0, limit=LIST_PAGE,
              now=None, sounds=True):
    """YOUR WORDS: a page of the pair's list -> {"state": "ok", "rows": [row], "total" (the rows the search and the
    filters match), "offset", "limit", "order", "counts": {"all", "studied", "added", "known", "new", "learning",
    "young", "mature"} (of the whole list, before the search), "forgotten": [the words forgotten recently that
    can be brought back here], "pack": bool}.  Each row of the page carries `per_unit` (_per_unit, a0.8.5).

    q       matched, as typed, with the language's folding (search_fold), against the word as written, its key, its
            sound and its meanings in the gloss language: a part of any of them
    stage   one of LIST_STAGES or a list of them; level: a number or a list; topic: a pack topic (`added`: the words
            added by hand)
    order   due (when it comes back: the words added and waiting first, then by the due, the known ones last),
            alpha (the word, folded), last (the last answer, newest first)"""
    now = _clock(now)
    if order not in LIST_ORDERS:
        raise WordsError("order must be one of %s" % ", ".join(LIST_ORDERS))
    try:
        offset = max(0, int(offset or 0))
        limit = max(1, min(LIST_PAGE_MAX, int(limit or LIST_PAGE)))
    except (TypeError, ValueError):
        raise WordsError("offset and limit are whole numbers")
    q = (q or "").strip()
    if len(q) > 200:
        raise WordsError("the search is too long")
    stages = None
    if stage:
        stages = set(stage if isinstance(stage, (list, tuple)) else [stage])
        bad = stages - set(LIST_STAGES)
        if bad:
            raise WordsError("stage must be one of %s" % ", ".join(LIST_STAGES))
    levels_ = None
    if level not in (None, "", []):
        try:
            levels_ = {int(x) for x in (level if isinstance(level, (list, tuple)) else [level])}
        except (TypeError, ValueError):
            raise WordsError("level must be a number")
    rows, info = _rows(code, gloss, now)
    # the meanings beside the words (a0.8.5's look-and-use review): a word reviewed in two units is two rows
    counts = {"all": len(rows), "meanings": sum(r.get("n_meanings", 1) for r in rows), "studied": 0, "added": 0,
              "set": 0, "known": 0, "new": 0, "learning": 0, "young": 0, "mature": 0}
    for r in rows:
        counts[r["kind"]] += 1
        if r["stage"] in counts and r["kind"] not in ("known", "set"):
            counts[r["stage"]] += 1
    keys = None
    if topic:
        if set_of_topic(topic) is not None:
            d = pair_dir(code, gloss)
            with _lock(d):
                keys = {m["key"] for m in _set_members(d, set_of_topic(topic))}
        elif topic == "added":
            d = pair_dir(code, gloss)
            with _lock(d):
                every = _schedules(d)
            keys = {_base(k) for k, s in every.items() if isinstance(s.get("added"), dict)}
        elif info is not None:
            c = _open_pack(code, gloss)
            try:
                keys = set(info.topic_map(c).get(topic, set())) if c is not None else set()
            finally:
                if c is not None:
                    c.close()
        else:
            keys = set()
    fq = (search_fold(q, code), search_fold(q, gloss)) if q else None
    out = []
    for r in rows:
        if stages is not None and r["stage"] not in stages:
            continue
        if levels_ is not None and r["level"] not in levels_:
            continue
        if keys is not None and r["key"] not in keys:
            continue
        if fq is not None:
            mine = [search_fold(r["head"], code), search_fold(r["key"], code)]
            if sounds:
                snd = _sound(code, r["head"])
                if snd:
                    mine.append(search_fold(snd, code))
            theirs = [search_fold(m, gloss) for m in r["meanings"]]
            if not ((fq[0] and any(fq[0] in x for x in mine)) or (fq[1] and any(fq[1] in x for x in theirs))):
                continue
        out.append(r)
    if order == "alpha":
        out.sort(key=lambda r: (search_fold(r["head"], code), r["key"]))
    elif order == "last":
        out.sort(key=lambda r: (r["last"] is None, -(_parse(r["last"]).timestamp() if r["last"] else 0), r["key"]))
    else:
        group = {"added": 0, "studied": 1, "set": 2, "known": 3}
        out.sort(key=lambda r: (group[r["kind"]], _parse(r["due"]).timestamp() if r["due"] else 0,
                                r["rank"] or 10 ** 9, r["key"]))
    page = out[offset:offset + limit]
    _per_unit(code, gloss, page, now)
    L0 = languages.get_or_default(code)
    if sounds:
        for r in page:
            r["sound"] = _sound(code, r["head"])
            if _SOUND_FROM.get((L0.key, r["head"])):
                r["sound_from"] = _SOUND_FROM[(L0.key, r["head"])]
        if fq is None:
            _warm_sounds(code, [r["head"] for r in rows])
    L = languages.get_or_default(code)
    return {"state": "ok", "rows": page, "total": len(out), "total_meanings": sum(r.get("n_meanings", 1) for r in out),
            "offset": offset, "limit": limit, "order": order,
            "counts": counts, "forgotten": forgotten(code, gloss, now), "pack": info is not None,
            "sound_line": bool(L.reading or L.require_tr)}


# ---- the copies kept for bringing back

def _undo_dir(d):
    return os.path.join(d, UNDO_DIR)


def _copies(d, now):
    """The copies kept, newest first; one past its time is thrown away here, by itself."""
    out = []
    try:
        names = sorted(os.listdir(_undo_dir(d)))
    except OSError:
        return out
    for name in names:
        if not name.endswith(".json") or not _UNDO_ID.match(name[:-5]):
            continue
        p = os.path.join(_undo_dir(d), name)
        doc = _read_json(p)
        until = _parse(doc.get("until")) if doc and doc.get("until") else None
        if doc is None or until is None or until <= now:
            try:
                os.unlink(p)
            except OSError:
                pass
            continue
        out.append(doc)
    out.sort(key=lambda x: x.get("at") or "", reverse=True)
    return out


def _new_copy(d, kind, now, files, **extra):
    """Write the copy BEFORE anything is deleted -> its id."""
    cid = "%s-%s" % (now.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S"), secrets.token_hex(4))
    doc = dict({"id": cid, "kind": kind, "at": _stamp(now), "until": _stamp(now + timedelta(days=UNDO_DAYS)),
                "files": files}, **extra)
    _write_json(os.path.join(_undo_dir(d), cid + ".json"), doc)
    return doc


def _raw(d, key):
    return _read_json(os.path.join(d, "schedule", file_of(key)))


def forgotten(code, gloss, now=None):
    """The words forgotten recently that can be brought back on this device: [{"id", "at", "until", "key", "head",
    "meaning", "units", "since": a schedule of the word is here again (studied since: bringing back leaves it),
    "here_only"}], newest first."""
    now = _clock(now)
    d = pair_dir(code, gloss)
    out = []
    with _lock(d):
        for doc in _copies(d, now):
            if doc.get("kind") != "forget":
                continue
            names = list((doc.get("files") or {}))
            since = any(os.path.isfile(os.path.join(d, "schedule", n)) for n in names)
            out.append({"id": doc["id"], "at": doc.get("at"), "until": doc.get("until"), "key": doc.get("key"),
                        "head": doc.get("head") or doc.get("key"), "meaning": doc.get("meaning") or "",
                        "units": len(names), "since": since, "here_only": bool(doc.get("here_only"))})
    return out


def resets(code, gloss, now=None):
    """What the pair's page says of resets -> {"here": the newest reset made on this device that can be brought back
    ({"id", "at", "until", "words", "here_only"}) or None, "elsewhere": a reset made on another device, which can
    be undone there ({"at", "by"}) or None}."""
    now = _clock(now)
    d = pair_dir(code, gloss)
    with _lock(d):
        mine = [x for x in _copies(d, now) if x.get("kind") == "reset"]
    here = None
    if mine:
        x = mine[0]
        here = {"id": x["id"], "at": x.get("at"), "until": x.get("until"), "words": int(x.get("words") or 0),
                "added": int(x.get("added") or 0), "here_only": bool(x.get("here_only"))}
    mark = _pair(code, gloss).get("reset")
    elsewhere = None
    if isinstance(mark, dict) and mark.get("id") and not any(x["id"] == mark["id"] for x in mine):
        until = _parse(mark.get("until")) if mark.get("until") else None
        if until is not None and until > now:
            elsewhere = {"at": mark.get("at"), "by": mark.get("by") or "another device"}
    return {"here": here, "elsewhere": elsewhere}


def forget_plan(code, gloss, key, unit=None):
    """What "Forget this word" would delete -> {"key", "head", "units": [keys], "answers", "uids", "known": a word the
    placement test counted as known, with nothing to forget}."""
    word = _base(key or "")
    d = pair_dir(code, gloss)
    with _lock(d):
        every = _schedules(d)
    units = sorted(k for k in every if _base(k) == word and (unit is None or k == unit))
    heads = [every[k].get("head") for k in units if every[k].get("head")]
    return {"key": word, "head": heads[0] if heads else word, "units": units,
            "answers": sum(len(every[k].get("history") or []) for k in units),
            "uids": [_uid(code, gloss, k) for k in units]}


def forget(code, gloss, key, unit=None, now=None, quiet=None):
    """FORGET ONE WORD: delete its schedule files (every sense of it, or the one `unit`), so the word is new again.
    A copy goes first into undo/ (bring_back, for UNDO_DAYS days).  `quiet(uids, do)`: on this device only -- the
    sync records the deletion with no change of this install's (syncexchange.change_quietly); None: the deletion
    is an ordinary one, a tombstone every partner takes.  -> {"state": "ok", "key", "forgot": units, "copy",
    "until"}"""
    now = _clock(now)
    word = _base((key or "").strip())
    if not word:
        raise WordsError("which word?")
    d = pair_dir(code, gloss)
    with _lock(d):
        every = _schedules(d)
        units = sorted(k for k in every if _base(k) == word and (unit is None or k == unit))
        if not units:
            raise WordsError("that word has no schedule to forget")
        files = {file_of(k): _raw(d, k) for k in units}
        files = {n: v for n, v in files.items() if v is not None}
        head = next_of(every[k].get("head") for k in units) or word
        c = _open_pack(code, gloss)
        try:
            pw = _pack_words(c, code, gloss, [word]).get(word) if c is not None else None
        finally:
            if c is not None:
                c.close()
        meaning = next_of(((every[k].get("added") or {}).get("meaning") if isinstance(every[k].get("added"), dict)
                           else None) for k in units) or (pw[1][0] if pw and pw[1] else "")
        copy = _new_copy(d, "forget", now, files, key=word, head=(pw[0] if pw else head), meaning=meaning,
                         here_only=quiet is not None)
        paths = [os.path.join(d, "schedule", n) for n in files]

        def do():
            for p in paths:
                try:
                    os.unlink(p)
                except FileNotFoundError:
                    pass
                if synctouch is not None:
                    synctouch.touch(p)
        if quiet is not None:
            quiet([_uid(code, gloss, k) for k in units], do)
        else:
            do()
    return {"state": "ok", "key": word, "forgot": units, "copy": copy["id"], "until": copy["until"]}


def reset_plan(code, gloss, now=None):
    """What "Reset this pair…" would do, in numbers -> {"words": studied words forgotten, "units", "added": words
    added by hand that go back to waiting, "waiting": added words still waiting (they stay), "placement": the marker
    is taken away, "uids": the sync units the reset changes}."""
    d = pair_dir(code, gloss)
    with _lock(d):
        every = _schedules(d)
    gone, back, waiting = set(), set(), set()
    units = []
    for k, s in every.items():
        if _choice_only(s):
            continue
        added = isinstance(s.get("added"), dict)
        if added and not s.get("history") and (s.get("state") or {}).get("state", "new") == "new":
            waiting.add(_base(k))
            continue
        units.append(k)
        (back if added else gone).add(_base(k))
    gone -= back
    return {"words": len(gone), "added": len(back), "waiting": len(waiting - back - gone), "units": len(units),
            "placement": bool(placement_rank(code, gloss)),
            "known": sum(1 for r in _rows(code, gloss, _clock(now))[0] if r["kind"] == "known"),
            "uids": sorted(_uid(code, gloss, k) for k in units)}


def _waiting_again(s):
    """A word added by hand, sent back to waiting by a reset: its own mark, head and choice kept, its schedule
    new and its answers gone."""
    keep = {k: s[k] for k in ("key", "head", "trans", "added", "form1") if k in s}
    return dict(keep, level=None, rank=None, introduced=None, state=srs.new_state(), history=[])


def reset(code, gloss, now=None, quiet=None, by=""):
    """RESET THE PAIR: every schedule goes (the words added by hand go back to waiting) and the placement marker is
    taken away, so the pair starts from the beginning, the placement test included.  Kept: the practice pack, the
    pair's other settings, the sentences flagged as bad, a word's choice of form 1.  The copy goes first (undo/).
    `quiet` as forget's: on this device only -- the placement marker is then hidden here (here.json) instead of
    taken out of pair.json, which would travel.  `by`: this device's name, written with the reset into pair.json so
    another device can say where it can be undone.  -> {"state": "ok", "words", "added", "placement", "copy",
    "until"}"""
    now = _clock(now)
    d = pair_dir(code, gloss)
    with _lock(d):
        every = _schedules(d)
        plan = reset_plan(code, gloss, now)
        units = [k for k, s in every.items() if _uid(code, gloss, k) in set(plan["uids"])]
        files = {file_of(k): _raw(d, k) for k in units}
        files = {n: v for n, v in files.items() if v is not None}
        pair = _pair(code, gloss)
        placement = pair.get("placement") if plan["placement"] else None
        copy = _new_copy(d, "reset", now, files, words=plan["words"], added=plan["added"], placement=placement,
                         here_only=quiet is not None)

        def do():
            for k in units:
                p = os.path.join(d, "schedule", file_of(k))
                s = files.get(file_of(k))
                if s is not None and isinstance(s.get("added"), dict):
                    _write_json(p, _waiting_again(s))
                    continue
                try:
                    os.unlink(p)
                except FileNotFoundError:
                    pass
                if synctouch is not None:
                    synctouch.touch(p)
        if quiet is not None:
            quiet([_uid(code, gloss, k) for k in units], do)
            here = _here(d)
            here["reset_at"] = _stamp(now)
            _write_json(os.path.join(d, HERE_FILE), here)
        else:
            do()
            pair.pop("placement", None)
            pair["reset"] = {"id": copy["id"], "at": copy["at"], "until": copy["until"], "by": by or ""}
            _write_json(os.path.join(d, "pair.json"), pair)
    return {"state": "ok", "words": plan["words"], "added": plan["added"], "placement": plan["placement"],
            "copy": copy["id"], "until": copy["until"]}


def bring_back(code, gloss, copy_id, now=None):
    """BRING BACK a reset or a forgotten word from its copy, on the device where it was done.  A word studied again
    since (a schedule with an answer is here now, from this device or through sync) is left as it is now, and
    counted; a word added by hand that the reset sent back to waiting gets its schedule back.  The placement
    marker comes back unless a placement test was taken since.  The files are written as any change is, so sync
    carries them over the deletions that went out (docs/sync.md "Bringing back a reset").  The copy is then
    thrown away.  -> {"state": "ok", "kind", "back": words, "left": words studied since, "placement": bool}"""
    now = _clock(now)
    if not isinstance(copy_id, str) or not _UNDO_ID.match(copy_id):
        raise WordsError("which copy?")
    d = pair_dir(code, gloss)
    with _lock(d):
        doc = next_of(x for x in _copies(d, now) if x.get("id") == copy_id)
        if doc is None:
            raise WordsError("there is nothing to bring back: a copy is kept %d days on the device where it was "
                             "made" % UNDO_DAYS)
        back, left, writes = set(), set(), []
        for name, sched in sorted((doc.get("files") or {}).items()):
            key = key_of(name)
            if key is None or not isinstance(sched, dict):
                continue
            now_s = _raw(d, key)
            if now_s is not None and (now_s.get("history") or ((now_s.get("state") or {}).get("state")
                                                               not in (None, "new"))):
                left.add(_base(key))
                continue
            writes.append((os.path.join(d, "schedule", name), sched))
            back.add(_base(key))
        _write_many(writes)                     # every schedule in one batch (_write_many says why)
        back -= left
        placed = False
        if doc.get("kind") == "reset":
            pair = _pair(code, gloss)
            cur = pair.get("placement") or {}
            cur_at = _parse(cur.get("at")) if cur.get("at") else None
            since = cur_at is not None and cur_at > _parse(doc["at"])
            if doc.get("here_only"):
                here = _here(d)
                if here.pop("reset_at", None) is not None:
                    _write_json(os.path.join(d, HERE_FILE), here)
                placed = bool(doc.get("placement")) and not since
            else:
                changed = False
                if isinstance(doc.get("placement"), dict) and not since:
                    pair["placement"] = doc["placement"]
                    placed = changed = True
                if isinstance(pair.get("reset"), dict) and pair["reset"].get("id") == doc["id"]:
                    pair.pop("reset")
                    changed = True
                if changed:
                    _write_json(os.path.join(d, "pair.json"), pair)
        try:
            os.unlink(os.path.join(_undo_dir(d), doc["id"] + ".json"))
        except OSError:
            pass
    return {"state": "ok", "kind": doc.get("kind"), "back": len(back), "left": len(left), "placement": placed}


# ---------------------------------------------------------------- a word's page

def _shelf_titles(c):
    """The pack's titles of its books and videos (meta "shelf": {"book:<slug>": title}), {} for a pack before them."""
    try:
        return json.loads((c.execute("SELECT value FROM meta WHERE key='shelf'").fetchone() or ["{}"])[0]) or {}
    except (sqlite3.Error, ValueError):
        return {}


def word_page(code, gloss, key, now=None):
    """A word's page: {"state", "key", "head", "pos", "rank", "level", "gloss",
    "senses": [{"trans", "shown", "n", "split", "unit"}],
    "units": [{"key", "stage", "state", "due", "level", "introduced", "added", "split",
               "retired", "answers"}],
    "sentences": [{"ref", "src", "dst", "trans", "source", "origin", "blocked"}],
    "topics": [...], "pictograms": [ids], "dictionary": wordgen.entries}"""
    # `now`: the caller's time, for `again_moot` only (the page's server passes it); None reads no clock and says
    # nothing of it (False), as a word's page asked by a test or a tool does
    word = _base(key or "")
    d = pair_dir(code, gloss)
    with _lock(d):
        scheds = _schedules(d)
    units = []
    for k, s in sorted(scheds.items()):
        if _base(k) != word:
            continue
        units.append({"key": k, "stage": wordgen.stage(s), "state": s["state"].get("state", "new"),
                      "due": s["state"].get("due"), "level": s.get("level"),
                      "introduced": s.get("introduced"), "added": s.get("added"), "split": s.get("split"),
                      "retired": s.get("retired"), "answers": len(s.get("history") or []),
                      "form1": on_form1(s), "again": _again_open(s) is not None, "again_moot": now is not None and _again_moot(s, now)})
    c = _open_pack(code, gloss)
    if c is None:
        out = _no_pack(code, gloss)
        out.update({"key": word, "units": units})
        return out
    try:
        w = wordgen._word(c, word)
        if w is None and not units:
            return {"state": "unknown", "key": word, "units": []}
        bl = _blocked_now(c, d)
        held = shelf_held(c)
        off = {t.partition(":")[2]: held[t] for t in shelf_off(c, settings(code, gloss))}
        active = {u["key"] for u in units if not u["retired"]}
        # (fixes.md 29: the page shows what the exercises may show: no hidden meaning, no withheld gloss)
        rows = wordgen._trans(c, word)
        hidden = {t["trans"] for t in rows if not wordgen.trans_ok(t)}
        um = wordgen.unit_map(c, word)
        senses = [dict(t, unit=("%s|%s" % (word, um.get(t["trans"]) or t["trans"]))
                       if "%s|%s" % (word, um.get(t["trans"]) or t["trans"]) in active else word)
                  for t in rows if t["trans"] not in hidden]
        sents = [{"ref": s["ref"], "src": s["src"], "dst": s["dst"], "trans": s["trans"],
                  "source": s["source"], "origin": wordgen.origin_of(s), "blocked": s["ref"] in bl,
                  # from a book or a video switched off (a0.8.3, item 8): its title, and never asked
                  "left_out": off.get(_chunk_name(s["ref"])) or ""}
                 for s in wordgen._sentences(c, word) if not (s["trans"] and s["trans"] in hidden)]
        live = [u for u in units if not u["retired"]]
        out = {"state": "ok", "key": word, "units": units, "senses": senses, "sentences": sents,
               # Study again would change nothing for any unit still studied (a0.8.5's look-and-use review)
               "again_moot": bool(live) and all(u["again_moot"] for u in live),
               "topics": sorted(t for t in wordgen._topics(c, word)
                                if not (t.startswith(("book:", "video:")) and t.partition(":")[2] in off)),
               "pictograms": [p for p, _n in wordgen._pictures(c, word)],
               # a book's or a video's topic by its title, as the pair's topics show it (a0.8.5's look-and-use review)
               "topic_titles": _shelf_titles(c),
               # a0.8.5 (the meanings brief G): the dictionary's entries the pack keeps, and where each meaning
               # comes from ({"entries": [], "meanings": []} for a pack built before)
               "dictionary": wordgen.entries(c, word)}
        # the meanings the word is not taught with any more (a0.8.11, lib/wordfixes.py), for the page's way back
        out["dropped"] = [t for t in rows if t.get("dropped")]
        out.update({k: (w or {}).get(k) for k in ("head", "pos", "rank", "level", "gloss")})
        if w is not None and not wordgen.gloss_ok(w):
            out["gloss"] = ""
        if w is None:
            out["head"] = units[0]["key"]
        return out
    finally:
        c.close()


# ---------------------------------------------------------------- sets of your own (a0.8.4, the second brief)
#
# docs/words.md "Sets of your own".  A set belongs to a pair: a name the learner gives and its words in the order
# they were put in.  It is the learner's own state, beside pair.json, never in the practice pack:
#
#     words/<pair>/sets/<id>.json             {"id", "name", "made"}            sync unit wordset:<pair>/<id>
#     words/<pair>/sets/<id>/<file>.json      {"key", "head", "at", ...}         sync unit wordsetword:<pair>/<id>/<stem>
#
# one file a word, so putting a word in, taking it out and deleting the set are each an ordinary change or deletion
# of its own unit (docs/sync.md).  A word the learner TYPED with its own meaning, put in a set, also gets a schedule
# file as Add a word writes one, marked `added.set`: it is not waiting (it comes only in the set's sessions, the
# owner's answer "Only when I study the set") and not in "Added by me" until it is studied.  A pack word put in a
# set gets nothing but its line in the set: the set only groups it.

SETS_DIR = "sets"
SET_NAME_MAX = 60
SET_TOPIC = "set:"            # the topic of a set, as a filter and on the Topics card: "set:<id>"
_SET_ID = re.compile(r"[0-9a-f]{8}")


def _sets_dir(d):
    return os.path.join(d, SETS_DIR)


def _set_path(d, sid):
    return os.path.join(_sets_dir(d), sid + ".json")


def _set_ok(sid):
    return isinstance(sid, str) and bool(_SET_ID.fullmatch(sid))


def set_of_topic(topic):
    """The set's id a topic names ("set:<id>"), or None."""
    if isinstance(topic, str) and topic.startswith(SET_TOPIC) and _set_ok(topic[len(SET_TOPIC):]):
        return topic[len(SET_TOPIC):]
    return None


def _set_doc(d, sid):
    doc = _read_json(_set_path(d, sid)) if _set_ok(sid) else None
    if not doc or not isinstance(doc.get("name"), str):
        return None
    return dict(doc, id=sid)


def _set_members(d, sid):
    """The set's words in the order they were put in: [{"key", "head", "at", "meaning"?, "own"?, "file"}]."""
    folder = os.path.join(_sets_dir(d), sid)
    out = []
    try:
        names = os.listdir(folder)
    except OSError:
        names = []
    for n in names:
        if not n.endswith(".json") or n.startswith("."):
            continue
        key = key_of(n)
        doc = _read_json(os.path.join(folder, n))
        if key is None or doc is None:
            continue
        out.append(dict(doc, key=key, file=n))
    out.sort(key=lambda m: (str(m.get("at") or ""), m["key"]))
    return out


def _set_ids(d):
    try:
        names = os.listdir(_sets_dir(d))
    except OSError:
        return []
    return sorted(n[:-5] for n in names if n.endswith(".json") and _set_ok(n[:-5]))


def _set_uid(code, gloss, sid):
    return "wordset:%s/%s" % (pair_name(code, gloss), sid)


def _member_uid(code, gloss, sid, key):
    return "wordsetword:%s/%s/%s" % (pair_name(code, gloss), sid, file_of(key)[:-5])


def _clean_name(name):
    name = " ".join(str(name or "").split())
    if not name:
        raise WordsError("give the set a name")
    if len(name) > SET_NAME_MAX:
        raise WordsError("a set's name is at most %d letters" % SET_NAME_MAX)
    return name


def _waits_in_set(s):
    """A schedule written for a typed word put in a set, not yet studied: it waits in the set, not in the session."""
    a = s.get("added")
    return isinstance(a, dict) and bool(a.get("set")) and not s.get("history") \
        and s["state"].get("state", "new") == "new"


def sets(code, gloss, now=None):
    """The pair's sets, oldest first: [{"id", "name", "made", "words", "studied", "waiting", "topic"}].
    `studied` counts the words with an answer, `waiting` the others (not studied yet)."""
    d = pair_dir(code, gloss)
    with _lock(d):
        scheds = _active(_schedules(d))
        studied = _studied(scheds)
        out = []
        for sid in _set_ids(d):
            doc = _set_doc(d, sid)
            if doc is None:
                continue
            members = _set_members(d, sid)
            n = sum(1 for m in members if m["key"] in studied)
            out.append({"id": sid, "name": doc["name"], "made": doc.get("made") or "", "words": len(members),
                        "studied": n, "waiting": len(members) - n, "topic": SET_TOPIC + sid})
    out.sort(key=lambda r: (r["made"], r["name"].casefold()))
    return out


def set_words(code, gloss, sid):
    """{"id", "name", "words": the members in the order put in, each with "studied"} or WordsError."""
    d = pair_dir(code, gloss)
    with _lock(d):
        doc = _set_doc(d, sid)
        if doc is None:
            raise WordsError("there is no such set")
        studied = _studied(_active(_schedules(d)))
        words = [dict({k: m.get(k) for k in ("key", "head", "at", "meaning", "own")}, studied=m["key"] in studied)
                 for m in _set_members(d, sid)]
    return {"id": sid, "name": doc["name"], "words": words}


def sets_of(code, gloss, key):
    """The sets a word is in: [{"id", "name"}]."""
    d = pair_dir(code, gloss)
    name = file_of(key)
    out = []
    with _lock(d):
        for sid in _set_ids(d):
            doc = _set_doc(d, sid)
            if doc is not None and os.path.isfile(os.path.join(_sets_dir(d), sid, name)):
                out.append({"id": sid, "name": doc["name"]})
    return out


def make_set(code, gloss, name, now=None):
    """A new set -> {"state": "ok", "id", "name"}.  Two sets of one pair never share a name (case ignored)."""
    now = _clock(now)
    name = _clean_name(name)
    d = pair_dir(code, gloss)
    with _lock(d):
        for sid in _set_ids(d):
            doc = _set_doc(d, sid)
            if doc and doc["name"].casefold() == name.casefold():
                raise WordsError("there is a set called %s already" % doc["name"])
        sid = secrets.token_hex(4)
        while os.path.exists(_set_path(d, sid)):
            sid = secrets.token_hex(4)
        _write_json(_set_path(d, sid), {"id": sid, "name": name, "made": _stamp(now)})
    return {"state": "ok", "id": sid, "name": name}


def rename_set(code, gloss, sid, name):
    name = _clean_name(name)
    d = pair_dir(code, gloss)
    with _lock(d):
        doc = _set_doc(d, sid)
        if doc is None:
            raise WordsError("there is no such set")
        for other in _set_ids(d):
            o = _set_doc(d, other)
            if other != sid and o and o["name"].casefold() == name.casefold():
                raise WordsError("there is a set called %s already" % o["name"])
        _write_json(_set_path(d, sid), dict({k: v for k, v in doc.items() if k != "id"}, id=sid, name=name))
    return {"state": "ok", "id": sid, "name": name}


def _unlink(p):
    try:
        os.unlink(p)
    except FileNotFoundError:
        return False
    if synctouch is not None:
        synctouch.touch(p)
    return True


def delete_set_plan(code, gloss, sid):
    """What deleting the set does, for its sheet: {"id", "name", "words", "typed": the typed words never studied
    that move to "Added by me", "uids": the sync units it deletes}."""
    d = pair_dir(code, gloss)
    with _lock(d):
        doc = _set_doc(d, sid)
        if doc is None:
            raise WordsError("there is no such set")
        members = _set_members(d, sid)
        scheds = _schedules(d)
        typed = [k for k, s in scheds.items() if _waits_in_set(s) and s["added"].get("set") == sid]
    return {"id": sid, "name": doc["name"], "words": len(members), "typed": len(typed),
            "uids": [_set_uid(code, gloss, sid)] + [_member_uid(code, gloss, sid, m["key"]) for m in members]}


def delete_set(code, gloss, sid, quiet=None):
    """Delete a set: the grouping only, never a word's schedule.  A typed word that was waiting in it and was never
    studied becomes an ordinary word added by hand (its meaning is the learner's, never thrown away).  `quiet`:
    lib/wordlist.py's hook for "on this device only", as forget()'s.  -> {"state": "ok", "words", "typed"}"""
    d = pair_dir(code, gloss)
    with _lock(d):
        plan = delete_set_plan(code, gloss, sid)
        members = _set_members(d, sid)
        folder = os.path.join(_sets_dir(d), sid)

        def do():
            for m in members:
                _unlink(os.path.join(folder, m["file"]))
            _unlink(_set_path(d, sid))
            try:
                os.rmdir(folder)
            except OSError:
                pass
        if quiet is not None:
            quiet(plan["uids"], do)
        else:
            do()
        # the typed words that waited in it: ordinary words added by hand from now on (an ordinary change, everywhere)
        for k, s in list(_schedules(d).items()):
            if _waits_in_set(s) and s["added"].get("set") == sid:
                a = {x: y for x, y in s["added"].items() if x != "set"}
                _write_sched(d, dict(s, added=a))
    return {"state": "ok", "words": plan["words"], "typed": plan["typed"]}


def put_in_set(code, gloss, sid, word, meaning="", sentence="", own=None, now=None):
    """Put a word in a set (the Words door only: Add a word's chooser, the word's page, Your words).
    A pack word, or a word studied already, gets only its line in the set: its schedule stays as it is.  A word
    the pack does not have, with a meaning the learner typed, also gets a schedule as Add a word writes one,
    marked to wait in the set.  -> {"state": "ok"|"already", "key", "head", "set", "name"}"""
    now = _clock(now)
    word = (word or "").strip()
    meaning = (meaning or "").strip()
    if not word or len(word) > 200:
        raise WordsError("the word is missing")
    if len(meaning) > 300 or len(sentence or "") > 400:
        raise WordsError("the meaning or the sentence is too long")
    d = pair_dir(code, gloss)
    c = _open_pack(code, gloss)
    try:
        key = _pack_key(c, word, code)
        if not key:
            raise WordsError("the word is missing")
        w = wordgen._word(c, key) if c is not None else None
        head = (w or {}).get("head") or word
        with _lock(d):
            doc = _set_doc(d, sid)
            if doc is None:
                raise WordsError("there is no such set")
            p = os.path.join(_sets_dir(d), sid, file_of(key))
            if os.path.isfile(p):
                return {"state": "already", "key": key, "head": head, "set": sid, "name": doc["name"]}
            scheds = _active(_schedules(d))
            line = {"key": key, "head": head, "at": _stamp(now)}
            if meaning:
                line["meaning"] = meaning
            if own is not None:
                line["own"] = bool(own)
            if w is None and _studying(scheds, key) is None:
                if not meaning:
                    raise WordsError("the pack does not have this word: give it a meaning")
                _write_sched(d, {"key": key, "head": head, "trans": "", "level": None, "rank": None,
                                 "introduced": None,
                                 "added": dict({"at": _stamp(now), "meaning": meaning,
                                                "sentence": (sentence or "").strip(), "set": sid},
                                               **({"own": bool(own)} if own is not None else {})),
                                 "state": srs.new_state(), "history": []})
            _write_json(p, line)
        return {"state": "ok", "key": key, "head": head, "set": sid, "name": doc["name"]}
    finally:
        if c is not None:
            c.close()


def remove_from_set(code, gloss, sid, key):
    """Take a word out of a set; its schedule stays, except a typed word that waited only in this set and was never
    studied, whose schedule goes with it (nothing of it was learned).  -> {"state": "ok"|"absent"}"""
    d = pair_dir(code, gloss)
    with _lock(d):
        if _set_doc(d, sid) is None:
            raise WordsError("there is no such set")
        if not _unlink(os.path.join(_sets_dir(d), sid, file_of(key))):
            return {"state": "absent", "key": key}
        for k, s in list(_schedules(d).items()):
            if _base(k) == key and _waits_in_set(s) and s["added"].get("set") == sid:
                _unlink(os.path.join(d, "schedule", file_of(k)))
    return {"state": "ok", "key": key}


def _set_filter(d, flt):
    """The filter with its set read: `set_keys`, the members' base keys in the order put in.  Others unchanged."""
    sid = set_of_topic((flt or {}).get("topic"))
    if sid is None:
        return flt
    doc = _set_doc(d, sid)
    return dict(flt, set_keys=[m["key"] for m in _set_members(d, sid)] if doc else [], below=True,
                set_name=(doc or {}).get("name") or "")
