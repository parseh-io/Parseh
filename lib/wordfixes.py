# SPDX-License-Identifier: GPL-3.0-or-later
"""A MEANING OF A PRACTICE PACK, CORRECTED (a0.8.11; docs/words.md "A meaning corrected").

The pack is derived: built again, fetched from another computer or deleted, it is replaced whole.  What the person
corrected in it is theirs and is kept APART, beside their progress, a file a meaning:

    words/<pair>/meanings/<file>.json     sync unit wordmean:<pair>/<file name without .json>, rule `choice`
        {"key", "trans", "head", "was", "now", "outcome": "changed" | "dropped" | "kept" | "back", "by": "assistant",
         "level", "why", "class", "at"}

`key` is the word's key and `trans` the meaning as the pack folds it: what a rebuild does not change, never a row's
number.  The file is named as a schedule file is (wordstore.file_of) from "<key>|<trans>".

  changed   the card shows `now` where the pack says `was`; an assistant's review gave it (lib/wordreview.py)
  dropped   the word is not taught with this meaning: it is wrong, and the right one has a card of its own already
  kept      the assistant read it and found it right: it is not offered again
  back      the person took the correction back: the pack's own meaning again, and it is offered again.  A state and not
            a deletion, so that the newest change wins on every paired device

A correction whose meaning the pack no longer has is asleep: kept, shown nowhere, and awake again with the meaning.

HOW IT IS READ: wordstore._open_pack gives its connection the pair's corrections (`Pack.fixes`), and the readers of
lib/wordgen.py (_trans, _sentences, entries, the pictures) show them.  Nobody writes into the pack."""
import os
import re
import sqlite3
import threading

import wordstore

DIR = "meanings"
OUTCOMES = ("changed", "dropped", "kept", "back")
TAKEN = ("changed", "dropped")  # those that change what the cards show
MOST = 120                      # characters of a meaning: a card's, never an explanation
_CACHE = {}                     # folder -> (its stamp, {(key, trans): doc})
_LOCK = threading.Lock()


class Pack(sqlite3.Connection):
    """A practice pack as it is opened to be read: `fixes` is {key: {trans: the correction}}, and `stamp` says which
    they are, for whoever keeps what it read of the pack."""
    fixes = {}
    stamp = ()


def onto(c, code, gloss):
    """A pack just opened, given its pair's corrections."""
    got = every(code, gloss)
    if got:
        c.fixes = live(code, gloss)
        c.stamp = (len(got), max(d.get("at") or "" for d in got.values()))
    return c


def _dir(code, gloss):
    return os.path.join(wordstore.pair_dir(code, gloss), DIR)


def path_of(code, gloss, key, trans):
    return os.path.join(_dir(code, gloss), wordstore.file_of("%s|%s" % (key, trans)))


def _good(doc, name):
    return isinstance(doc, dict) and isinstance(doc.get("key"), str) and isinstance(doc.get("trans"), str) \
        and doc.get("outcome") in OUTCOMES and wordstore.file_of("%s|%s" % (doc["key"], doc["trans"])) == name \
        and (doc["outcome"] != "changed" or (isinstance(doc.get("now"), str) and doc["now"].strip()))


def every(code, gloss):
    """{(key, trans): the file} of a pair, whatever its outcome.  Read again when the folder changed."""
    d = _dir(code, gloss)
    try:
        with os.scandir(d) as it:
            files = {e.name: (e.stat().st_mtime_ns, e.stat().st_size) for e in it
                     if e.name.endswith(".json") and not e.name.startswith(".")}
    except OSError:
        return {}
    with _LOCK:
        had = _CACHE.get(d)
    if had and had[0] == files:
        return had[1]
    out = {}
    for n in files:
        doc = wordstore._read_json(os.path.join(d, n))
        if _good(doc, n):
            out[(doc["key"], doc["trans"])] = doc
    with _LOCK:
        _CACHE[d] = (files, out)
    return out


def live(code, gloss):
    """{key: {trans: the correction}}: what the cards show."""
    out = {}
    for (key, trans), doc in every(code, gloss).items():
        if doc["outcome"] in TAKEN:
            out.setdefault(key, {})[trans] = doc
    return out


def clean(text):
    """A meaning as a card may show it; ValueError with the reason, in words."""
    t = re.sub(r"\s+", " ", text if isinstance(text, str) else "").strip()
    if not t:
        raise ValueError("the meaning is empty")
    if len(t) > MOST:
        raise ValueError("a card's meaning is at most %d characters" % MOST)
    return t


def save(code, gloss, docs, now=None):
    """Write corrections, each {"key", "trans", "head", "was", "now", "outcome", "by", ...}."""
    at = wordstore._stamp(wordstore._clock(now))
    items = []
    for x in docs:
        doc = dict(x, at=at)
        if doc.get("outcome") == "changed":
            doc["now"] = clean(doc.get("now"))
        name = os.path.basename(path_of(code, gloss, doc["key"], doc["trans"]))
        if not _good(doc, name):
            raise wordstore.WordsError("that is not a meaning of a practice pack")
        items.append((path_of(code, gloss, doc["key"], doc["trans"]), doc))
    with wordstore._lock(wordstore.pair_dir(code, gloss)):
        wordstore._write_many(items)
    with _LOCK:
        _CACHE.pop(_dir(code, gloss), None)
    return [doc for _p, doc in items]


def take_back(code, gloss, key, trans, now=None):
    """The pack's own meaning again -> the file as it is now."""
    doc = every(code, gloss).get((key, trans))
    if doc is None or doc["outcome"] not in TAKEN:
        raise wordstore.WordsError("that meaning is not corrected now")
    return save(code, gloss, [dict(doc, outcome="back")], now)[0]


# ---------------------------------------------------------------- the pack read with them

def of(pack, key):
    """{trans: the correction} of a word of an open pack ({} for a plain connection)."""
    return (getattr(pack, "fixes", None) or {}).get(key) or {}


def rows(pack, key, got):
    """wordgen._trans's rows with the corrections in: `shown` the corrected meaning, `fixed` the file, `dropped` where the
    word is not taught with it (wordgen.trans_ok hides such a row, and its sentences with it)."""
    fx = of(pack, key)
    return [dict(t, shown=fx[t["trans"]].get("now") or t["shown"], fixed=fx[t["trans"]],
                 dropped=fx[t["trans"]]["outcome"] == "dropped") if t["trans"] in fx else t for t in got] if fx else got


def _words(text):
    return re.findall(r"\w+", (text or "").casefold())


def moved(fix):
    """Is the corrected meaning another meaning (God, amount), and not the same one better said (house, a house)?
    Then what hung on the old one, its pictures and the words that share it, is not the word's any more; nor is a sentence
    that does not say the new one."""
    if fix["outcome"] == "dropped":
        return True
    return not set(_words(fix.get("was"))) & set(_words(fix.get("now")))


def mark_in(dst, meaning):
    """The corrected meaning's own word in a sentence's translation, as written there ('' where it has none): what the
    card marks.  The old mark names the word the old meaning came from, which is the wrong one."""
    said = re.sub(r"\([^)]*\)", " ", meaning or "")
    for part in [p.strip() for p in re.split(r"[,;/]", said)] + _words(said):
        part = re.sub(r"^(?:to|an?|the)\s+(?=\w)", "", part, flags=re.I)
        if len(part) < 2 and part.isascii():
            continue
        if re.search(r"[\u3040-\u30ff\u3400-\u9fff]", part):       # written without spaces: no word edges to ask for
            tries = [re.escape(part)]
        else:                           # as written, with an ending, and with its last letter changed (anchovy, anchovies)
            tries = [r"(?<!\w)%s\w{0,3}(?!\w)" % re.escape(part)] + \
                ([r"(?<!\w)%s\w{1,4}(?!\w)" % re.escape(part[:-1])] if len(part) > 4 else [])
        for t in tries:
            m = re.search(t, dst or "", re.I)
            if m:
                return m.group(0)
    return ""


def sentences(pack, key, got):
    """wordgen._sentences's rows with the corrections in: the mark of a corrected meaning's sentence, and the meaning a
    harder word is glossed with where that one is corrected.  A SENTENCE OF A MEANING THAT WAS ANOTHER, whose translation
    does not say the new one, is left out: it was filed by the old meaning, and is often another word's (मान "respect" had
    मानो "believe it")."""
    every_ = getattr(pack, "fixes", None) or {}
    if not every_:
        return got
    import json
    fx = every_.get(key) or {}
    out = []
    for s in got:
        if s.get("trans") in fx:
            fix = fx[s["trans"]]
            if fix["outcome"] == "changed":
                s = dict(s, hit=mark_in(s.get("dst"), fix["now"]))
                if not s["hit"] and moved(fix) and s.get("dst"):
                    continue
        try:
            hs = json.loads(s.get("help") or "[]")
        except ValueError:
            hs = []
        new = []
        for h in hs:
            said = (h.get("gloss") or "").casefold()
            doc = next((d for t, d in (every_.get(h.get("key")) or {}).items()
                        if said in (t, (d.get("was") or "").casefold())), None)
            if doc and doc["outcome"] == "dropped":
                continue                # no gloss at all rather than a wrong one
            new.append(dict(h, gloss=doc["now"]) if doc else h)
        if new != hs:
            s = dict(s, help=json.dumps(new, ensure_ascii=False))
        out.append(s)
    return out
