#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The chunks a person flagged to REVIEW LATER (a0.5.0).

Reading a book or watching a video, a person flags a chunk and goes on: the
pace is not broken, and the flashcard -- or the review -- comes later.  The
flags are listed in a sidebar beside the book or the video (lib/later.js), and
on a page of their own across every book and video (/later/,
lib/laterpage.py).

THE PERSON'S, NOT A BOOK'S (the owner, 2026-10-06).  A flag follows the person
from the phone to the computer, so it is kept by the toolbox like the reading
place is (lib/prefs.py), under a third top-level key of the same file:

    config/prefs.json
    {"settings": {...}, "places": {...},
     "later": {"items": {
        "later:book:/books/english/three-clocks/reader/:1.1-1ac09deff425:2:1x9k3": {
            "id": "later:book:/books/english/three-clocks/reader/:1.1-1ac09deff425:2:1x9k3",
            "kind": "book", "ref": "/books/english/three-clocks/reader/",
            "lang": "en", "glossLang": "fa", "title": "Three clocks",
            "at": 1758531600.0, "by": "Android phone · Chrome",
            "where": {"sub": "1.1-1ac09deff425", "k": 2, "para": "1:1",
                      "label": "1.1", "chapter": "Chapter 1", "t": 12.5},
            "text": "wound the clock", "kana": "", "tr": "", "en": "...",
            "voc": "", "sentence": "..."},
        "later:video:street-market-a1b2c3:2:1:9fz": {
            "kind": "video", "ref": "street-market-a1b2c3", "at": ...,
            "where": {"start": 2.0, "j": 1, "text": "The market opens early."}, ...},
        "later:book:...": {"gone": 1758540000.0, "kind": "book", "ref": "..."}   # a tombstone
     }}}

NEVER IN A BOOK, NEVER IN A BUNDLE.  The file is this machine's and no book's:
it is not in lib/bundle.py's allowlist, so a book handed on carries the
edition and not somebody's flags.

NO FORMAT NUMBER (lib/version.py FORMATS, tests/smart/fn/install-version.py).  `later` is a
key the older Parseh does not know, and prefs._read keeps every key it does
not know and prefs._write writes the whole document back: an older Parseh
reading this file ignores the flags and, writing, keeps them -- "a field
added that an older reader simply ignores is not such a change" -- so
prefs.STORE_FORMAT stays 1.  (The older Parseh does answer the flags to every
page at load, as part of /__prefs, which is only heavy and never wrong; this
one answers them at their own door, /__later.)

ONE RECORD IS ONE CHUNK.  The id is deterministic -- the kind, the book's
reader path or the video's id, where the chunk is, and a short hash of its
text, built by lib/later.js -- so a chunk flagged on two devices is ONE
record, and what each device sends is an operation on an id.

THE LAST CHANGE WINS, per id, by the moment it was made (`at`), as for the
settings in lib/prefs.py:
  * an `add` replaces a record of the same id that is not newer, revives a
    tombstone it is newer than, and is ignored by one that is as old or
    newer -- so a device that was away and still holds a chunk somebody
    removed in the meantime cannot bring it back;
  * a `remove` leaves a TOMBSTONE {gone: at, kind, ref}, kept for 90 days
    and dropped by the first write after that;
  * the flags are capped at 5000, the oldest dropped, and every text is
    clamped, so that a file made for a person's own use cannot grow without
    end.

FROM OTHER APPS (a0.7.1).  A third kind, `outside`: an entry another app sent
in a Review later exchange file (docs/later-exchange.md), by Android's share
sheet through the app's inbox, by POST /__later/receive, or by Import... on
/later/ -- all through receive() below.  Its ref is `@<the sender's id>`, its
`where` is {group, link, source}, its id is made here from what it is, and it
has no place in Parseh: nothing locates it or goes to it.  Every flag may carry
`sentenceEn`, the sentence's translation.  An older Parseh that receives one by
sync keeps it as an entry it cannot read (_sound: never shown, never counted,
never dropped) and hands it on unchanged (docs/sync.md).

The whole of a request is checked before any of it is applied: a body that
is wrong is refused in words and changes nothing.  Every read-change-write
holds prefs.LOCK, the one lock of the file.
"""
from collections import OrderedDict
import hashlib
import json
import math
import os
import re
import threading
import time

import prefs

# a book's chunk, a video's phrase, and -- a0.7.1 -- an entry another app sent
# (the Review later exchange file, docs/later-exchange.md): no place in Parseh
# and -- a0.8.7 -- a chunk of a text of the Texts shelf (docs/texts.md)
KINDS = ("book", "video", "outside", "text")
MAX_LIVE = 5000                    # the flags, oldest dropped past this
MAX_TOMBS = 20000                  # and the tombstones, for a client that removes without end
TOMB_SECONDS = 90 * 86400          # how long a removal is remembered
MAX_OPS = 1000                     # changes in one request: far more than a person makes
FUTURE = 60.0                      # a clock set wrong, or a value from the future: taken as at most this ahead

# every limit is in characters, after the whitespace has been squeezed
LIMIT = {"id": 300, "text": 600, "other": 600, "voc": 1200, "sentence": 800,
         "by": 60, "label": 80, "chapter": 300, "sub": 200, "para": 40}

# THE SHAPES, written once and read by lib/later.js's own checks: a reader's
# path as the toolbox serves it, and a video's id as the player's page is
# addressed (ytpages: an 11-character YouTube id, or a local film's name)
_SEG = r"[A-Za-z0-9][A-Za-z0-9._-]{0,80}"
BOOK_REF = re.compile(r"^/books/(?:%s/){1,2}reader/$" % _SEG)
VIDEO_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")
# an outside flag's place: `@` and the sender's reverse-DNS id -- one group per
# sender, never a colon (the id below is told apart by it)
_RDNS = r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+"
OUTSIDE_REF = re.compile(r"^@%s$" % _RDNS)
# a text's page (lib/textspage.py): /texts/<its language's folder>/<its id>/
_TEXT = r"/texts/[a-z][a-z0-9-]{0,60}/[0-9a-f]{12}/"
TEXT_REF = re.compile(r"^%s$" % _TEXT)
SENT_HASH = re.compile(r"^[0-9a-f]{20}$")
LANG = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,15}$")
KEYPART = re.compile(r"^[A-Za-z0-9._:@%+=~-]*$")        # a subparagraph's key, a paragraph's number
# an id: later:<kind>:<ref>:<where>:<k or j>:<hash>; the ref is told apart
# from the rest by its own shape, which has no colon in it, and is the shape
# of the kind it follows
ID = re.compile(r"^later:(?:(book):(/books/(?:%s/){1,2}reader/)|(video):([A-Za-z0-9][A-Za-z0-9._-]{0,120})|"
                r"(outside):(@%s)|(text):(%s)):"
                r"[A-Za-z0-9_.:/@%%+=~-]*$" % (_SEG, _RDNS, _TEXT))
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


# ----------------------------------------------------------------- checking
def _text(v, limit, lines=False):
    """A string squeezed and cut to `limit`: one line, or -- for a vocabulary
    line and a sentence -- the lines it had.  What is not text is nothing."""
    if isinstance(v, bool) or not isinstance(v, (str, int, float)):
        return ""
    s = str(v).replace("\r\n", "\n").replace("\r", "\n")
    s = _CONTROL.sub("", s)
    if lines:
        s = "\n".join(x for x in (" ".join(l.split()) for l in s.split("\n")) if x)
    else:
        s = " ".join(s.split())
    return s[:limit]


def _number(v, lo, hi, default):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if isinstance(v, bool) or not math.isfinite(x):
        return default
    return min(max(x, lo), hi)


def _whole(v, hi):
    return int(_number(v, 0, hi, 0))


def _key(v, limit):
    s = v if isinstance(v, str) else ""
    s = s.strip()[:limit]
    return s if KEYPART.match(s) else ""


def check_ref(ref, kind=None):
    """The reader's path or the video's id, or ValueError in words."""
    ref = ref if isinstance(ref, str) else ""
    if (kind in (None, "book")) and BOOK_REF.match(ref):
        return ref
    if (kind in (None, "video")) and VIDEO_REF.match(ref):
        return ref
    if (kind in (None, "outside")) and len(ref) <= 1 + SOURCE_ID_MAX and OUTSIDE_REF.match(ref):
        return ref
    if (kind in (None, "text")) and TEXT_REF.match(ref):
        return ref
    raise ValueError("a place is a book's reader path (/books/<folder>/<slug>/reader/), "
                     "a video's id, a text's page (/texts/<folder>/<id>/) or @<another app's id>" + ("" if kind is None else ", and this one is none of them"))


def _parts(rid):
    m = ID.match(rid) if isinstance(rid, str) and len(rid) <= LIMIT["id"] else None
    if not m:
        raise ValueError("that is not a flag's id (later:<book, video, outside or text>:<its place>:...)")
    return (m.group(1) or m.group(3) or m.group(5) or m.group(7)), (m.group(2) or m.group(4) or m.group(6) or m.group(8))


def _where(kind, w):
    w = w if isinstance(w, dict) else {}
    if kind == "book":
        t = w.get("t")
        return {"sub": _key(w.get("sub"), LIMIT["sub"]), "k": _whole(w.get("k"), 100000),
                "para": _key(w.get("para"), LIMIT["para"]),
                "label": _text(w.get("label"), LIMIT["label"]),
                "chapter": _text(w.get("chapter"), LIMIT["chapter"]),
                "t": None if t is None else _number(t, 0.0, 1e7, None)}
    if kind == "text":
        # the sentence (its hash in the sentence store, docs/texts.md) and the chunk's place in it
        h = w.get("h") if isinstance(w.get("h"), str) and SENT_HASH.match(w.get("h")) else ""
        return {"h": h, "j": _whole(w.get("j"), 100000)}
    if kind == "outside":
        # where in the sender it belongs, and the two links (drawn only by the
        # page's rule: lib/later.js linkable) -- plain text here
        return {"group": _text(w.get("group"), LIMIT["chapter"]),
                "link": _text(w.get("link"), LIMIT["other"]),
                "source": _text(w.get("source"), LIMIT["other"])}
    return {"start": _number(w.get("start"), 0.0, 1e7, 0.0), "j": _whole(w.get("j"), 100000),
            "text": _text(w.get("text"), LIMIT["text"])}


def clean_record(rec, now=None):
    """One flag as it is kept -> a new dict; ValueError, in words, for what
    cannot be one.  Everything that is only too long is cut."""
    now = time.time() if now is None else now
    if not isinstance(rec, dict):
        raise ValueError("a flag is an object")
    kind = rec.get("kind")
    if kind not in KINDS:
        raise ValueError("a flag's kind is 'book', 'video', 'outside' or 'text'")
    ref = check_ref(rec.get("ref"), kind)
    rid = rec.get("id")
    id_kind, id_ref = _parts(rid)
    if (id_kind, id_ref) != (kind, ref):
        raise ValueError("the flag's id belongs to another place than the flag does")
    text = _text(rec.get("text"), LIMIT["text"])
    if not text:
        raise ValueError("a flag has the chunk's text")
    at = _number(rec.get("at"), 0.0, now + FUTURE, now)
    lang, gloss = rec.get("lang"), rec.get("glossLang")
    return {"id": rid, "kind": kind, "ref": ref,
            "lang": lang if isinstance(lang, str) and LANG.match(lang) else "",
            "glossLang": gloss if isinstance(gloss, str) and LANG.match(gloss) else "",
            "title": _text(rec.get("title"), LIMIT["other"]),
            "at": at, "by": _text(rec.get("by"), LIMIT["by"]),
            "where": _where(kind, rec.get("where")),
            "text": text, "kana": _text(rec.get("kana"), LIMIT["other"]),
            "tr": _text(rec.get("tr"), LIMIT["other"]), "en": _text(rec.get("en"), LIMIT["other"]),
            "voc": _text(rec.get("voc"), LIMIT["voc"], lines=True),
            "sentence": _text(rec.get("sentence"), LIMIT["sentence"], lines=True),
            # the sentence's translation (a0.7.1): every kind may carry one
            "sentenceEn": _text(rec.get("sentenceEn"), LIMIT["sentence"], lines=True)}


def _clean_op(op, now, by):
    if not isinstance(op, dict):
        raise ValueError("a change is an object: {op: 'add', record} or {op: 'remove', id, at}")
    kind = op.get("op")
    if kind == "add":
        rec = clean_record(op.get("record"), now)
        if not rec["by"]:
            rec["by"] = by
        return ("add", rec)
    if kind == "remove":
        rid = op.get("id")
        _parts(rid)
        return ("remove", {"id": rid, "at": _number(op.get("at"), 0.0, now + FUTURE, now)})
    raise ValueError("a change is 'add' or 'remove'")


# ------------------------------------------------------------------ storing
def _items(doc):
    later = doc.get("later")
    items = later.get("items") if isinstance(later, dict) else None
    return items if isinstance(items, dict) else {}


def _is_tomb(e):
    return isinstance(e, dict) and "gone" in e


def _stamp(e):
    return e["gone"] if _is_tomb(e) else e["at"]


def _sound(rid, e):
    """An entry this Parseh can use.  What a hand-edited file, or a newer
    Parseh, may have left that it cannot is never shown and never counted --
    and never dropped (_tidy)."""
    if not isinstance(e, dict) or not isinstance(rid, str):
        return False
    stamp = e.get("gone") if "gone" in e else e.get("at")
    if isinstance(stamp, bool) or not isinstance(stamp, (int, float)) or not math.isfinite(stamp):
        return False
    if "gone" in e:
        return True
    return e.get("kind") in KINDS and isinstance(e.get("ref"), str) and isinstance(e.get("text"), str)


def _apply(items, op, rec):
    """One change onto `items` -> ('added' | 'removed' | 'ignored', whether
    `items` changed).  The same rule as lib/later.js's applyOp, which replays
    a device's own changes onto what the computer says."""
    if op == "add":
        was = items.get(rec["id"])
        if _sound(rec["id"], was):
            if _is_tomb(was):
                if not rec["at"] > was["gone"]:
                    return "ignored", False
            elif rec["at"] < was["at"] or rec == was:
                return "ignored", False
        items[rec["id"]] = rec
        return "added", True
    rid, at = rec["id"], rec["at"]
    was = items.get(rid)
    if _sound(rid, was):
        if _is_tomb(was):
            if at > was["gone"]:
                was["gone"] = at
                return "ignored", True
            return "ignored", False
        if at < was["at"]:
            return "ignored", False
        items[rid] = {"gone": at, "kind": was["kind"], "ref": was["ref"]}
        return "removed", True
    # a chunk this computer never heard of, removed: the tombstone is what
    # keeps a flag still on its way from another device out
    kind, ref = _parts(rid)
    items[rid] = {"gone": at, "kind": kind, "ref": ref}
    return "ignored", True


def _tidy(items, now):
    """What a write leaves behind: no tombstone older than 90 days, no more
    than MAX_TOMBS of them, no more than MAX_LIVE flags.  An entry this
    Parseh cannot read is left where it is -- it may be a newer Parseh's --
    and is never counted.  -> whether anything was dropped."""
    sound = {k: e for k, e in items.items() if _sound(k, e)}
    drop = [k for k, e in sound.items() if _is_tomb(e) and e["gone"] < now - TOMB_SECONDS]
    gone = set(drop)
    tombs = sorted((e["gone"], k) for k, e in sound.items() if _is_tomb(e) and k not in gone)
    drop += [k for _gone, k in tombs[:max(0, len(tombs) - MAX_TOMBS)]]
    live = sorted((e["at"], k) for k, e in sound.items() if not _is_tomb(e))
    drop += [k for _at, k in live[:max(0, len(live) - MAX_LIVE)]]
    for k in drop:
        del items[k]
    return bool(drop)


def apply_ops(ops, by=""):
    """What a device sends: [{op: 'add', record}, {op: 'remove', id, at}] ->
    {"added": n, "removed": n, "ignored": n, "live": n}.  ValueError, in
    words and naming the change, when any of them cannot be applied; then
    nothing is."""
    if not isinstance(ops, list):
        raise ValueError("ops is a list of changes: {op: 'add', record} and {op: 'remove', id, at}")
    if len(ops) > MAX_OPS:
        raise ValueError("%d changes at once; this door takes %d" % (len(ops), MAX_OPS))
    now = time.time()
    by = _text(by, LIMIT["by"])
    clean = []
    for i, op in enumerate(ops, 1):
        try:
            clean.append(_clean_op(op, now, by))
        except ValueError as e:
            raise ValueError("change %d: %s" % (i, e))
    said = {"added": 0, "removed": 0, "ignored": 0}
    with prefs.LOCK:
        doc = prefs._read()
        items = _items(doc)
        changed = False
        for op, rec in clean:
            result, moved = _apply(items, op, rec)
            said[result] += 1
            changed = changed or moved
        if _tidy(items, now):
            changed = True
        if changed:
            later = doc.get("later") if isinstance(doc.get("later"), dict) else {}
            later["items"] = items
            doc["later"] = later
            prefs._write(doc)
        said["live"] = sum(1 for k, e in items.items() if _sound(k, e) and not _is_tomb(e))
    return said


# ------------------------------------------------------------------ reading
def all_of(ref=None, tombstones=False):
    """The live flags, newest first -- of one book or video when `ref` is
    given -- and, with `tombstones`, the removals too, as {id, gone, kind,
    ref}: a device needs them to know what it must not bring back."""
    out = []
    for rid, e in _items(prefs._read()).items():
        if not _sound(rid, e):
            continue
        if _is_tomb(e):
            if tombstones and (ref is None or e.get("ref") == ref):
                out.append({"id": rid, "gone": e["gone"], "kind": e.get("kind", ""),
                            "ref": e.get("ref", "")})
        elif ref is None or e["ref"] == ref:
            out.append(dict(e, id=rid))
    out.sort(key=lambda e: (-_stamp(e), e["id"]))
    return out


def counts():
    """What there is, per book and video -> {"counts": [{ref, kind, title,
    lang, n, at}, ...], "total": n}, the one flagged last first."""
    per = {}
    for e in all_of():
        c = per.get(e["ref"])
        if c is None:
            # the first met is the newest: it names the book
            c = per[e["ref"]] = {"ref": e["ref"], "kind": e["kind"], "title": e["title"],
                                 "lang": e["lang"], "n": 0, "at": e["at"]}
        c["n"] += 1
    rows = sorted(per.values(), key=lambda c: (-c["at"], c["ref"]))
    return {"counts": rows, "total": sum(c["n"] for c in rows)}


def by_language():
    """The hub's door: how many flags, and how many in each language ->
    ({lang: n}, total)."""
    per, total = {}, 0
    for e in all_of():
        total += 1
        if e["lang"]:
            per[e["lang"]] = per.get(e["lang"], 0) + 1
    return per, total


# ================================================================ FROM OTHER APPS (a0.7.1)
# THE REVIEW LATER EXCHANGE FILE (docs/later-exchange.md, the contract with
# senders; do not change it without the owner): one UTF-8 JSON object,
# `.parseh-later.json`, `application/vnd.parseh.later+json`, at most 2 MB --
#
#   {"format": "parseh-later", "version": 1,
#    "source": {"id": "org.example.reader", "name": "Example Reader", "link"?},
#    "entries": [{"key"?, "lang", "glossLang"?, "text", "kana"?, "tr"?, "en"?, "voc"?,
#                 "sentence"?, "sentenceEn"?, "group"?, "link"?}, ...]}
#
# Each entry becomes a flag of kind `outside`, ref `@<source.id>`, whose id the
# SERVER makes (never the sender): the same thing sent twice is one flag, and one
# sender can never write over another's.  It is stamped with the moment it was
# RECEIVED, so the ordinary rule applies: a re-send revives a removed flag, and a
# key re-sent with a new meaning replaces it.  ALL OR NOTHING PER FILE: one bad
# entry refuses the whole file, in words naming it, and nothing of it is applied.
# Unknown fields are ignored at every level; what is only too long is cut; what is
# the wrong type or shape, or a required field missing or empty, refuses.
FORMAT = "parseh-later"
VERSION = 1
MIME = "application/vnd.parseh.later+json"
SUFFIX = ".parseh-later.json"
MAX_FILE = 2 * 1024 * 1024
SOURCE_ID_MAX = 100
SOURCE_NAME_MAX = 60
SOURCE_ID = re.compile(r"^%s$" % _RDNS)
ENTRY_KEY = re.compile(r"^[A-Za-z0-9._:@%+=~/-]{1,120}$")
# an entry's optional texts: (field, limit, lines kept)
_ENTRY_TEXTS = (("kana", LIMIT["other"], False), ("tr", LIMIT["other"], False), ("en", LIMIT["other"], False),
                ("voc", LIMIT["voc"], True), ("sentence", LIMIT["sentence"], True),
                ("sentenceEn", LIMIT["sentence"], True), ("group", LIMIT["chapter"], False),
                ("link", LIMIT["other"], False))


def _said(d, field, limit, lines=False, need=None):
    """A text field of the file: absent or null -> "", a string -> cleaned, cut to
    `limit`; anything else -> ValueError.  `need` is the words for one that is required."""
    v = d.get(field)
    if v is None:
        if need:
            raise ValueError(need)
        return ""
    if not isinstance(v, str):
        raise ValueError("%s is text, and this is %s" % (field, type(v).__name__ if not isinstance(v, bool)
                                                         else "true or false"))
    s = _text(v, limit, lines)
    if need and not s:
        raise ValueError(need)
    return s


def outside_id(source_id, key, lang, text, en):
    """later:outside:@<source.id>:<the first 16 hex digits of a SHA-256>, over the
    source's id and the entry's key -- or, without one, its language, text and
    meaning (after cleaning).  docs/later-exchange.md, "The id"."""
    tail = ("k:" + key) if key else ("t:" + lang + "\n" + text + "\n" + en)
    h = hashlib.sha256((source_id + "\n" + tail).encode("utf-8")).hexdigest()[:16]
    return "later:outside:@%s:%s" % (source_id, h)


def read_exchange(data):
    """The bytes of a Review later exchange file -> (source {id, name, link},
    [entry, ...] cleaned, each with its `id`); ValueError in words for a file
    that is refused."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    if not isinstance(data, (bytes, bytearray)):
        raise ValueError("not a Review later file")
    if len(data) > MAX_FILE:
        raise ValueError("the file is %.1f MB; a Review later file is at most 2 MB" % (len(data) / 1048576.0))
    try:
        doc = json.loads(bytes(data).decode("utf-8-sig"))
    except RecursionError:
        raise ValueError("not a Review later file: it nests too deep to be read")
    except (UnicodeDecodeError, ValueError):
        raise ValueError("not a Review later file: it is not JSON in UTF-8")
    if not isinstance(doc, dict) or doc.get("format") != FORMAT:
        raise ValueError("not a Review later file")
    v = doc.get("version")
    if isinstance(v, bool) or not isinstance(v, int):
        raise ValueError("a Review later file's version is a whole number; this Parseh reads version %d" % VERSION)
    if v > VERSION:
        raise ValueError("made for a newer Parseh (version %d); this one reads version %d" % (v, VERSION))
    if v < VERSION:
        raise ValueError("version %d is not one Parseh reads; this one reads version %d" % (v, VERSION))
    src = doc.get("source")
    if not isinstance(src, dict):
        raise ValueError("the file does not say which app sent it (source)")
    sid = src.get("id")
    if not isinstance(sid, str) or len(sid) > SOURCE_ID_MAX or not SOURCE_ID.match(sid):
        raise ValueError("the sending app's id (source.id) is a reverse-DNS name such as org.example.reader, "
                         "of at most %d characters" % SOURCE_ID_MAX)
    try:
        source = {"id": sid,
                  "name": _said(src, "name", SOURCE_NAME_MAX, need="the sending app has a name (source.name)"),
                  "link": _said(src, "link", LIMIT["other"])}
    except ValueError as e:
        raise ValueError("source: %s" % e)
    entries = doc.get("entries")
    if not isinstance(entries, list) or not entries:
        raise ValueError("the file has no entries")
    if len(entries) > MAX_OPS:
        raise ValueError("%d entries; a Review later file holds at most %d" % (len(entries), MAX_OPS))
    out = []
    for i, e in enumerate(entries, 1):
        try:
            if not isinstance(e, dict):
                raise ValueError("an entry is an object")
            key = e.get("key")
            if key is not None and (not isinstance(key, str) or not ENTRY_KEY.match(key)):
                raise ValueError("an entry's key is 1 to 120 letters, digits and ._:@%+=~/-")
            lang = e.get("lang")
            if not isinstance(lang, str) or not LANG.match(lang):
                raise ValueError("an entry says the language of its text (lang), as a code such as fa or en")
            gloss = e.get("glossLang")
            if gloss is None or gloss == "":
                gloss = ""
            elif not isinstance(gloss, str) or not LANG.match(gloss):
                raise ValueError("an entry's glossLang is a language's code such as en, or empty")
            ent = {"key": key or "", "lang": lang, "glossLang": gloss,
                   "text": _said(e, "text", LIMIT["text"], need="an entry has the text to review")}
            for field, limit, lines in _ENTRY_TEXTS:
                ent[field] = _said(e, field, limit, lines)
        except ValueError as err:
            raise ValueError("entry %d: %s" % (i, err))
        ent["id"] = outside_id(sid, ent["key"], lang, ent["text"], ent["en"])
        out.append(ent)
    return source, out


def _same(a, b):
    """Two flags that say the same thing: only when and by whom differ."""
    return {k: v for k, v in a.items() if k not in ("at", "by")} == \
        {k: v for k, v in b.items() if k not in ("at", "by")}


def receive(data, by=""):
    """A Review later exchange file received -> {"ok": True, "source": {id, name},
    "added": n, "ignored": n, "live": n, "ids": [...]}.  ValueError in words when it
    is refused; then nothing of it is applied.  The one function the door
    (POST /__later/receive), the inbox and Import... all end in."""
    source, entries = read_exchange(data)
    now = time.time()
    by = _text(by, LIMIT["by"])
    ops, ids = [], []
    for i, e in enumerate(entries):
        rec = {"id": e["id"], "kind": "outside", "ref": "@" + source["id"],
               "lang": e["lang"], "glossLang": e["glossLang"], "title": source["name"],
               # the moment of receipt; the entries of one file a microsecond apart, the
               # first the newest, so that the list shows them in the order they were sent
               "at": now - i * 1e-6, "by": by,
               "where": {"group": e["group"], "link": e["link"], "source": source["link"]},
               "text": e["text"]}
        for f in ("kana", "tr", "en", "voc", "sentence", "sentenceEn"):
            rec[f] = e[f]
        ops.append({"op": "add", "record": rec})
        ids.append(e["id"])
    # one entry sent twice in one file is one flag: the last of them says it
    last = {op["record"]["id"]: k for k, op in enumerate(ops)}
    ops = [op for k, op in enumerate(ops) if last[op["record"]["id"]] == k]
    with prefs.LOCK:
        # what is already listed, word for word, stays as it is (no new moment, nothing
        # to sync): only what is new, changed, or was removed is applied
        items = _items(prefs._read())
        fresh = []
        for op in ops:
            was = items.get(op["record"]["id"])
            if _sound(op["record"]["id"], was) and not _is_tomb(was) and \
                    _same(clean_record(op["record"], now), dict(was, id=op["record"]["id"])):
                continue
            fresh.append(op)
        said = apply_ops(fresh, by) if fresh else {
            "added": 0, "removed": 0, "ignored": 0,
            "live": sum(1 for k, x in items.items() if _sound(k, x) and not _is_tomb(x))}
    return {"ok": True, "source": {"id": source["id"], "name": source["name"]},
            "added": said["added"], "ignored": len(entries) - said["added"], "live": said["live"],
            "ids": sorted(set(ids), key=ids.index)}


# ---------------------------------------------------------------- the inbox
# THE APP'S INBOX (docs/app.md, PARSEH_APP_INBOX): a folder the Android app
# owns and writes each shared file into, as <any name>.parseh-later.json.part
# renamed to <any name>.parseh-later.json when whole.  The server takes it at
# start, on the app's poke (POST /__later/inbox), and when the Review later page
# or the hub is served.  Taken: deleted.  Refused: moved to refused/ with
# <name>.why.txt holding the words, said on Review later until dismissed, and
# deleted after 30 days.  The inbox never syncs and is in no backup or bundle:
# it is outside Parseh's tree.
INBOX_BATCH = 200
REFUSED_DAYS = 30
RECEIPT_SECONDS = 120
_RECEIPTS = OrderedDict()               # (inbox, filename) -> (monotonic time, result), oldest first
_INBOX_LOCK = threading.Lock()          # two takes at once would read one file twice


def _refused_dir(folder):
    return os.path.join(folder, "refused")


def _sweep_refused(folder, now):
    d = _refused_dir(folder)
    try:
        names = os.listdir(d)
    except OSError:
        return
    for n in names:
        p = os.path.join(d, n)
        try:
            if os.path.isfile(p) and os.path.getmtime(p) < now - REFUSED_DAYS * 86400:
                os.remove(p)
        except OSError:
            pass


def take_inbox(folder, by="", receipts=False):
    """Every whole file waiting in the inbox, oldest first, at most 200 ->
    [{"name", "ok", "source", "added", "ignored", "error"?}, ...]."""
    if not folder or not os.path.isdir(folder):
        return []
    out = []
    with _INBOX_LOCK:
        now = time.time()
        waiting = []
        for n in os.listdir(folder):
            p = os.path.join(folder, n)
            if not n.endswith(SUFFIX) or n.startswith("."):
                continue                        # a .part is still being written; anything else is not ours
            try:
                st = os.stat(p)
            except OSError:
                continue
            if os.path.isfile(p):
                waiting.append((st.st_mtime, n, st.st_size))
        waiting.sort()
        for _mt, n, size in waiting[:INBOX_BATCH]:
            p = os.path.join(folder, n)
            row = {"name": n, "ok": False, "source": None, "added": 0, "ignored": 0}
            try:
                if size > MAX_FILE:
                    raise ValueError("the file is %.1f MB; a Review later file is at most 2 MB" % (size / 1048576.0))
                with open(p, "rb") as fh:
                    data = fh.read(MAX_FILE + 1)
                got = receive(data, by)
            except ValueError as e:
                row["error"] = str(e)
                try:
                    os.makedirs(_refused_dir(folder), exist_ok=True)
                    os.replace(p, os.path.join(_refused_dir(folder), n))
                    with open(os.path.join(_refused_dir(folder), n + ".why.txt"), "w", encoding="utf-8") as fh:
                        fh.write(str(e) + "\n")
                except OSError:
                    pass
            except OSError as e:
                # the disk is this device's trouble, not the file's: it stays, and is taken next time
                row["error"] = "the flags could not be kept: %s" % e
            else:
                row.update(ok=True, source=got["source"], added=got["added"], ignored=got["ignored"])
                try:
                    os.remove(p)
                except OSError:
                    pass
            out.append(row)
        # The activity and a page may each be first to drain this inbox. Android matches its unique
        # filenames in the response. Replaying receipts also covers two concurrent receiver requests.
        at = time.monotonic()
        for row in out:
            key = (folder, row["name"])
            _RECEIPTS[key] = (at, row)
            _RECEIPTS.move_to_end(key)
        while _RECEIPTS:
            oldest = next(iter(_RECEIPTS.values()))[0]
            if at - oldest <= RECEIPT_SECONDS and len(_RECEIPTS) <= 5 * INBOX_BATCH:
                break
            _RECEIPTS.popitem(last=False)
        if receipts:
            out = [row for (box, _name), (_at, row) in _RECEIPTS.items() if box == folder]
        _sweep_refused(folder, now)
    return out


def inbox_refused(folder):
    """The files of the inbox that were refused, newest first -> [{"name", "why", "at"}]."""
    d = _refused_dir(folder) if folder else ""
    try:
        names = os.listdir(d) if d else []
    except OSError:
        return []
    out = []
    for n in names:
        p = os.path.join(d, n)
        if n.endswith(".why.txt") or not os.path.isfile(p):
            continue
        try:
            with open(p + ".why.txt", encoding="utf-8") as fh:
                why = fh.read().strip()
        except OSError:
            why = "it could not be read"
        try:
            at = os.path.getmtime(p)
        except OSError:
            at = 0.0
        out.append({"name": n, "why": why[:1000], "at": at})
    out.sort(key=lambda r: (-r["at"], r["name"]))
    return out


def inbox_dismiss(folder, name):
    """A refused file the person dismissed: it and its words deleted -> whether it was there."""
    if not folder or not isinstance(name, str) or not name or name != os.path.basename(name) \
            or name.startswith(".") or name.endswith(".why.txt"):
        raise ValueError("which refused file?")
    d = _refused_dir(folder)
    found = False
    for p in (os.path.join(d, name), os.path.join(d, name + ".why.txt")):
        try:
            os.remove(p)
            found = True
        except FileNotFoundError:
            pass
    return found
