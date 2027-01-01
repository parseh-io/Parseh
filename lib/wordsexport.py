# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A PERSON MADE IN WORDS, FOR OTHER PEOPLE (a0.8.11; docs/words-files.md "The export").

    wordsexport.survey(code, gloss)            what one pair has that somebody else could use, for the ticks
    wordsexport.pack(code, gloss, choice)      a zip in a temporary file: (path, name, notes)
    got = wordsexport.read(path_or_bytes)      checked whole, or BackupError in words
    wordsexport.plan(got)                      what taking it in would add, and what is here already
    wordsexport.take_in(got)                   adds what is not here; never overwrites, never deletes

WHAT MAY BE IN IT: sentences of one's own with their translation and the words they count for; sets of one's own; words
added by hand; the meanings typed, and the pack's meanings corrected.  ONLY THE FIELDS NAMED HERE ARE WRITTEN
(SENT_FIELDS, LINK_FIELDS, WORD_FIELDS, MEAN_FIELDS):
nothing is copied from a file as it is, so what a later Parseh adds to those files never leaves by itself.  Never in
it: an answer, a schedule, a date, how far a word is, a setting, a flagged sentence, an id of this computer, the name
of a book or a video.  (The backup, which is for oneself, is lib/wordsbackup.py.)

CREDITS.  A sentence that is, word for word, one of a collection's in the practice pack here (Tatoeba, Wiktionary, and
the others lib/wordgen.py names) goes with that collection's credit and licence, and keeps them where it is taken in.
A dictionary whose licence allows no altered version ("derive": false, owndict.whole_only, its one test) gives
nothing to an export: no item that names it, no sentence made from it, no piece of one of its entries.

TAKEN IN, a thing is the other person's: a sentence says so in its list and under an exercise (`taken`, `credit`).
The words that come with no set go in a set, FROM_OTHERS, and wait in it: they never fill the next session by
themselves.  Ids are made from what a thing is, so two computers of one person that take in the same file agree."""
import hashlib
import json
import os
import re
import sqlite3
import unicodedata
import zipfile
from datetime import timedelta

import languages
import scratch
import srs
import storeswap
import wordgen
import wordpack
import wordsbackup
import wordsentences
import wordstore
from wordsbackup import BackupError

FORMAT = "parseh-words-export/1"
MANIFEST = "parseh-words-export.json"
WORDS = "words.json"
WHAT = "an export of somebody's Words"
FROM_OTHERS = "Words from others"
GROUPS = ("sentences", "sets", "words", "meanings")
SENT_FIELDS = ("src", "dst", "words", "credit")
LINK_FIELDS = ("at", "len", "form", "pieces", "key", "head", "meaning", "own", "word_own", "ties")
WORD_FIELDS = ("key", "head", "meaning", "own", "sentence", "credit")
# a meaning of the practice pack corrected (lib/wordfixes.py): `trans` is the meaning as the pack folds it
MEAN_FIELDS = ("key", "head", "trans", "was", "now", "outcome", "why")
# what of an origin is a credit; the book or video a sentence of one's own shelf comes from is none of them
CREDIT_FIELDS = ("collection", "group", "name", "credit", "link", "link_other", "cite", "licence", "tatoeba", "via",
                 "mid", "entry", "source", "of")
MAX_ITEMS = 50000
_DAMAGED = "The list inside that file is not what Parseh writes: the file is damaged, and nothing was taken from it."


# ------------------------------------------------------------------ what may not leave
def names_barred(v):
    """Does anything in this item name a source never derived from ("zh.moe", "zh.moe:12", "dictionary:zh.moe:12")?"""
    if isinstance(v, dict):
        return any(names_barred(x) for x in v.values())
    if isinstance(v, (list, tuple)):
        return any(names_barred(x) for x in v)
    if not isinstance(v, str) or len(v) > 80:
        return False
    m = re.fullmatch(r"(?:dictionary:)?([a-z]{2,3}(?:-[a-z]+)?\.[a-z0-9-]+)(?::[0-9]+)?", v)
    import owndict
    return bool(m) and owndict.whole_only(m.group(1))


class _Barred(object):
    """What of such a dictionary this computer has, for one pair: the sentences Texts keeps of it, and its entries."""
    def __init__(self, code, gloss):
        import owndict
        import texts
        self.code, self.gloss = code, gloss
        self.lang = code.partition(".")[0]
        self.keys = {s for s in ("%s.%s" % (self.lang, x["key"]) for x in owndict._all(self.lang))
                     if owndict.whole_only(s)}
        self.hashes = set()
        if self.keys:
            free = set(texts._text_refs().get("%s-%s" % (code, gloss)) or ())
            for source, hs in texts._index(code, gloss)["sources"].items():
                (self.hashes if names_barred(source) else free).update(hs)
            self.hashes -= free

    def sentence(self, src):
        import texts
        return bool(self.hashes) and texts.sentence_hash(self.code, self.gloss, src) in self.hashes

    def meaning(self, head, meaning):
        """Is this meaning a piece of such a dictionary's entry of the word?"""
        m = _flat(meaning)
        if not self.keys or len(m) < 4:
            return False
        import owndict
        try:
            got = owndict.entries(self.lang, head, quoted=True)        # (asked only; nothing of it is taken)
        except (OSError, ValueError, KeyError, sqlite3.Error):
            return False
        return any(e.get("source") in self.keys and m in _flat(json.dumps(e, ensure_ascii=False, default=str))
                   for e in got)


def _flat(s):
    return re.sub(r"[\s\W]+", "", unicodedata.normalize("NFC", str(s or "")))


# ------------------------------------------------------------------ whose a sentence is
def _credits(code, gloss, srcs):
    """{(src, dst) or src: credit} for every text that is a collection's sentence in the pack here; a sentence of a
    book or a video of one's own (source 3) is nobody's credit, and its name is not said."""
    path, out = wordpack.path_for(code, gloss), {}
    srcs = sorted(set(srcs))
    if not srcs or not os.path.isfile(path):
        return out
    try:
        c = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
        try:
            for i in range(0, len(srcs), 400):
                part = srcs[i:i + 400]
                for src, dst, source, origin, ref in c.execute(
                        "SELECT src, dst, source, origin, ref FROM sent WHERE source != 3 AND src IN (%s) "
                        "ORDER BY source, id" % ",".join("?" * len(part)), part):
                    o = wordgen.origin_of({"source": source, "origin": origin, "ref": ref})
                    if _of_their_own(o) or o.get("source") == "dictionary":
                        continue
                    o = {k: o[k] for k in CREDIT_FIELDS if o.get(k) not in (None, "", [])}
                    out.setdefault((src, dst), dict(o, of="both" if dst else "sentence"))
                    out.setdefault(src, dict(o, of="sentence"))
        finally:
            c.close()
    except sqlite3.Error:
        return {}
    return out


def _of_their_own(o):
    """An origin that is the person's own book, video or sentence: nobody's credit, and its name is never said."""
    return bool(o.get("book") or o.get("slug")) or o.get("source") in ("chunk", "added", "mine")


def _credit(found, src, dst, kept=None):
    if isinstance(kept, dict) and kept and not _of_their_own(kept):
        return {k: kept[k] for k in CREDIT_FIELDS if k in kept}
    return found.get((src, dst)) or found.get(src)


def credit_said(credit):
    """A credit in one line, as the note under an exercise says it: "Tatoeba #12 by ann; CC BY 2.0 FR"."""
    if not isinstance(credit, dict) or not credit:
        return ""
    o = dict(credit, says="")
    o.setdefault("source", "tatoeba")
    line = wordgen._note(o).partition(": ")[2].strip().rstrip(".")
    if not line:
        return ""
    return line + (": the sentence; the translation is their own" if credit.get("of") == "sentence" else "")


# ------------------------------------------------------------------ what this pair has
def _fixes(d):
    """{file name without .json: the correction} of a pair's folder."""
    out = {}
    try:
        names = sorted(os.listdir(os.path.join(d, "meanings")))
    except OSError:
        return out
    for n in names:
        rel = "meanings/" + n
        if wordsbackup.store_of(rel) == "meanings":
            doc = wordstore._read_json(os.path.join(d, "meanings", n))
            if wordsbackup._shape_ok(rel, doc):
                out[n[:-5]] = doc
    return out


def _gather(code, gloss):
    """{"sentences": {id: item}, "sets": {id: item}, "words": {key: item}}, every item with the fields of an export
    only, and the notes of what is left out."""
    d = wordstore.pair_dir(code, gloss)
    with wordstore._lock(d):
        sents = {sid: wordsentences._doc(d, sid) for sid in wordsentences._ids(d)}
        sets = {sid: (wordstore._set_doc(d, sid), wordstore._set_members(d, sid)) for sid in wordstore._set_ids(d)}
        scheds = wordstore._active(wordstore._schedules(d))
        fixes = _fixes(d)
    barred, left = _Barred(code, gloss), 0
    added, in_set = {}, {}
    for key, s in sorted(scheds.items()):
        a = s.get("added")
        if isinstance(a, dict):
            (in_set if a.get("set") else added).setdefault(wordstore._base(key), (s, a))
    srcs = [x["src"] for x in sents.values() if x]
    srcs += [" ".join(str(a.get("sentence") or "").split()) for _s, a in list(added.values()) + list(in_set.values())]
    found = _credits(code, gloss, [x for x in srcs if x])
    out = {g: {} for g in GROUPS}
    for sid, doc in sents.items():
        if doc is None:
            continue
        dst = doc.get("dst") or ""
        item = {"src": doc["src"], "dst": dst,
                "words": [{k: w[k] for k in LINK_FIELDS if k in w} for w in doc["words"] if isinstance(w, dict)]}
        if names_barred(doc) or barred.sentence(doc["src"]) or any(
                barred.meaning(w.get("head") or w.get("form"), w.get("meaning")) for w in item["words"]):
            left += 1
            continue
        credit = _credit(found, doc["src"], dst, doc.get("credit"))
        if credit:
            item["credit"] = credit
        out["sentences"][sid] = item

    def word(key, head, meaning, own, a=None):
        nonlocal left
        item = {"key": key, "head": head or key}
        if meaning:
            if barred.meaning(head or key, meaning):
                left += 1
                return None
            item["meaning"] = meaning
            if own is not None:
                item["own"] = bool(own)
        text = " ".join(str((a or {}).get("sentence") or "").split())
        if text and not barred.sentence(text):
            item["sentence"] = text
            credit = _credit(found, text, "", a.get("credit"))
            if credit:
                item["credit"] = dict(credit, of="sentence")
        return item
    for key, (s, a) in added.items():
        item = None if names_barred(a) else word(key, s.get("head"), a.get("meaning"), a.get("own"), a)
        if item:
            out["words"][key] = item
    for sid, (doc, members) in sets.items():
        if doc is None:
            continue
        rows = []
        for m in members:
            s, a = in_set.get(m["key"]) or added.get(m["key"]) or ({}, {})
            own = m.get("own") if m.get("meaning") else a.get("own")
            item = None if names_barred(m) or names_barred(a) else \
                word(m["key"], m.get("head"), m.get("meaning") or a.get("meaning"), own, a)
            if item:
                rows.append(item)
        out["sets"][sid] = {"name": doc["name"], "words": rows}
    for stem, x in fixes.items():
        if not wordsbackup.corrected(x):
            continue
        item = {k: x[k] for k in MEAN_FIELDS if isinstance(x.get(k), str) and x[k]}
        if names_barred(x) or any(barred.meaning(x.get("head") or x["key"], x.get(k)) for k in ("was", "now", "why")):
            left += 1
            continue
        out["meanings"][stem] = item
    notes = []
    if left:
        notes.append("%s left out: %s text of a dictionary whose licence allows no altered version"
                     % (("1 thing was", "it holds") if left == 1 else ("%d things were" % left, "they hold")))
    return out, notes


def survey(code, gloss):
    """What the export's page draws: each group's items with their id and their words, the newest nowhere said."""
    got, notes = _gather(code, gloss)
    sents = [{"id": sid, "src": x["src"], "dst": x["dst"], "credit": credit_said(x.get("credit"))}
             for sid, x in got["sentences"].items()]
    sets = [{"id": sid, "name": x["name"], "words": [w["head"] for w in x["words"]]} for sid, x in got["sets"].items()]
    words = [{"id": k, "head": x["head"], "meaning": x.get("meaning") or "", "own": bool(x.get("own")),
              "sentence": x.get("sentence") or ""} for k, x in got["words"].items()]
    means = [{"id": k, "head": x.get("head") or x["key"], "was": x.get("was") or x["trans"], "now": x.get("now") or "",
              "dropped": x["outcome"] == "dropped"} for k, x in got["meanings"].items()]
    means.sort(key=lambda x: x["head"])
    sents.sort(key=lambda x: x["src"])
    sets.sort(key=lambda x: x["name"].casefold())
    words.sort(key=lambda x: x["head"])
    said = sum(1 for x in got["words"].values() if x.get("sentence")) + \
        sum(1 for x in got["sets"].values() for w in x["words"] if w.get("sentence"))
    return {"sentences": sents, "sets": sets, "words": words, "meanings": means, "said": said, "notes": notes,
            "pack": os.path.isfile(wordpack.path_for(code, gloss))}


def pack(code, gloss, choice, now=None):
    """The chosen things in a zip -> (path, name, notes).  `choice`: {"sentences": [ids], "sets": [ids], "words":
    [keys], "said": the sentences kept with the words go too}.  Nothing chosen: BackupError."""
    import version
    now = wordstore._clock(now)
    got, notes = _gather(code, gloss)
    want = {g: set(str(x) for x in (choice.get(g) or ()) if isinstance(x, str)) for g in GROUPS}
    said = bool(choice.get("said"))

    def bare(w):
        return w if said else {k: v for k, v in w.items() if k not in ("sentence", "credit")}
    doc = {"sentences": sorted((x for i, x in got["sentences"].items() if i in want["sentences"]),
                               key=lambda x: (x["src"], x["dst"])),
           "sets": sorted(({"name": x["name"], "words": [bare(w) for w in x["words"]]}
                           for i, x in got["sets"].items() if i in want["sets"]), key=lambda x: x["name"].casefold()),
           "words": sorted((bare(x) for i, x in got["words"].items() if i in want["words"]), key=lambda x: x["key"]),
           "meanings": sorted((x for i, x in got["meanings"].items() if i in want["meanings"]),
                              key=lambda x: (x["key"], x["trans"]))}
    if not any(doc.values()):
        raise BackupError("Nothing is ticked: tick at least one thing to export.")
    # what Parseh writes, Parseh reads: each thing by the very reader of the other side
    readers = {"sentences": lambda x: _read_sentence(x, gloss), "sets": _read_set, "words": _read_word, "meanings": _read_meaning}
    for g, read_ in readers.items():
        good = []
        for x in doc[g]:
            try:
                read_(x)
                good.append(x)
            except (ValueError, KeyError, TypeError, AttributeError, wordstore.WordsError):
                notes = notes + ["“%s” is not in the file: Parseh could not read it back" % str(x.get("name") or x.get("src") or x.get("key"))[:60]]
        doc[g] = good
    if sum(len(v) for v in doc.values()) > MAX_ITEMS:
        raise BackupError("An export holds at most %d things: tick fewer." % MAX_ITEMS)
    raw = json.dumps(doc, ensure_ascii=False, indent=1).encode("utf-8")
    L, G = languages.get(code), languages.get(gloss)
    man = {"format": FORMAT, "software": "Parseh", "version": version.VERSION, "exported": now.strftime("%Y-%m-%d"),
           "pair": {"code": L.key, "gloss": G.code, "name": L.name, "gloss_name": G.name},
           "holds": {g: len(doc[g]) for g in GROUPS},
           "files": {WORDS: {"sha256": wordsbackup._sha(raw), "size": len(raw)}}}
    fd, path = scratch.mkstemp(prefix="parseh-words-export-", suffix=".zip")
    os.close(fd)
    day = (now.year, now.month, now.day, 0, 0, 0)                  # no hour anywhere in it
    try:
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
            for name, data in ((MANIFEST, json.dumps(man, ensure_ascii=False, indent=1).encode("utf-8")), (WORDS, raw)):
                info = zipfile.ZipInfo(name, day)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                zf.writestr(info, data)
    except BaseException:
        os.unlink(path)
        raise
    name = "parseh-words-%s-%s.zip" % (wordstore.pair_name(code, gloss), now.strftime("%Y%m%d"))
    return path, name, notes


# ------------------------------------------------------------------ reading one
class Export(object):
    def __init__(self, code, gloss, doc, manifest):
        self.code, self.gloss, self.doc, self.manifest = code, gloss, doc, manifest
        self.pair = wordstore.pair_name(code, gloss)


def _str(v, most, empty=True):
    if not isinstance(v, str) or len(v) > most or (not empty and not v.strip()):
        raise ValueError("not a text")
    return unicodedata.normalize("NFC", v)


def _read_word(w):
    key, head = _str(w.get("key"), 200, False), _str(w.get("head") or w.get("key"), 200, False)
    if "|" in key or key.startswith("."):
        raise ValueError("not a word's key")
    out = {"key": key, "head": head}
    if w.get("meaning"):
        out["meaning"] = _str(w["meaning"], 300)
        if "own" in w:
            out["own"] = w["own"] is True
    if w.get("sentence"):
        out["sentence"] = _str(w["sentence"], 400)
    return _with_credit(out, w)


def _read_meaning(x):
    out = {"key": _str(x.get("key"), 200, False), "trans": _str(x.get("trans"), 300, False)}
    if "|" in out["key"] or out["key"].startswith(".") or x.get("outcome") not in ("changed", "dropped"):
        raise ValueError("not a corrected meaning")
    out.update(head=_str(x.get("head") or out["key"], 200, False), was=_str(x.get("was") or out["trans"], 300),
               now=" ".join(_str(x.get("now") or "", 120).split()), outcome=x["outcome"], why=_str(x.get("why") or "", 600))
    if out["outcome"] == "changed" and not out["now"]:
        raise ValueError("no meaning")
    return out


def _with_credit(out, x):
    c = x.get("credit")
    if isinstance(c, dict):
        c = {k: c[k] for k in CREDIT_FIELDS if k in c}
        rows = c.pop("tatoeba", None)
        if any(not isinstance(v, str) or len(v) > 600 for v in c.values()):
            raise ValueError("not a credit")
        # a link is drawn as one: the web's and nothing else (an export is a stranger's file)
        c = {k: v for k, v in c.items() if not (k.startswith("link") and not re.match(r"https?://", v))}
        if isinstance(rows, list):
            c["tatoeba"] = [{"no": int(t["no"]), "by": None if t.get("by") is None else _str(t["by"], 100),
                             "lang": _str(t.get("lang") or "", 10)} for t in rows[:3]]
        out["credit"] = c
    return out


def _read_set(x):
    return {"name": wordstore._clean_name(x["name"]), "words": [_read_word(w) for w in x["words"]]}


def _read_sentence(x, gloss):
    src, dst = _str(x.get("src"), wordsentences.MAX_TEXT, False), _str(x.get("dst"), wordsentences.MAX_TEXT, False)
    links = []
    if not isinstance(x.get("words"), list) or not 0 < len(x["words"]) <= wordsentences.MAX_LINKS:
        raise ValueError("no word")
    for w in x["words"]:
        at, n = wordsentences._span((w.get("at"), w.get("len")), src, "sentence")
        meaning = _str(w.get("meaning"), 300, False)
        link = {"at": at, "len": n, "form": src[at:at + n], "key": _str(w.get("key"), 200, False),
                "head": _str(w.get("head") or src[at:at + n], 200), "meaning": meaning,
                "trans": wordgen.fold_text(meaning, gloss), "own": w.get("own") is True,
                "ties": [wordsentences._span(t, dst, "translation") for t in (w.get("ties") or [])]}
        pieces = [wordsentences._span(p, src, "sentence") for p in (w.get("pieces") or [])][:6]
        if len(pieces) > 1:
            link["pieces"] = pieces
        if w.get("word_own") is True:
            link["word_own"] = True
        links.append(link)
    return _with_credit({"src": src, "dst": dst, "words": links}, x)


def read(source):
    """An export -> Export; BackupError in words for what is not one, is damaged, is newer, or is for a language this
    Parseh has not."""
    with wordsbackup.open_zip(source) as zf:
        man, listed, infos = wordsbackup.manifest_of(zf, MANIFEST, FORMAT, WHAT)
        if set(listed) != {WORDS}:
            raise BackupError(_DAMAGED)
        raw = wordsbackup.member(zf, infos, WORDS, listed[WORDS])
    about = man.get("pair") if isinstance(man.get("pair"), dict) else {}
    code, gloss = str(about.get("code") or ""), str(about.get("gloss") or "")
    if not wordstore.pair_ok("%s-%s" % (code, gloss)):
        raise BackupError("That export is for %s glossed in %s, and this Parseh does not have that pair: add the "
                          "language in Settings → Languages, then choose the file again." % (
                              str(about.get("name") or code)[:60], str(about.get("gloss_name") or gloss)[:60]))
    try:
        doc = json.loads(raw.decode("utf-8"))
        lists = {g: doc.get(g, []) for g in GROUPS}
        if not all(isinstance(v, list) for v in lists.values()) or sum(len(v) for v in lists.values()) > MAX_ITEMS:
            raise ValueError("not lists")
        out = {"sentences": [_read_sentence(x, gloss) for x in lists["sentences"]],
               "sets": [_read_set(x) for x in lists["sets"]],
               "words": [_read_word(w) for w in lists["words"]],
               "meanings": [_read_meaning(x) for x in lists["meanings"]]}
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise BackupError(_DAMAGED)
    return Export(code, gloss, out, man)


# ------------------------------------------------------------------ taking one in
def _id(kind, *what):
    return hashlib.sha256("\0".join((kind,) + what).encode("utf-8")).hexdigest()[:8]


def _free_id(kind, what, taken):
    n, sid = 0, _id(kind, *what)
    while sid in taken:
        n += 1
        sid = _id(kind, *(what + (str(n),)))
    return sid


def _work_out(got, now):
    """-> ({rel: bytes}, counts) for lib/storeswap.py; the caller holds the pair's lock."""
    code, gloss, doc = got.code, got.gloss, got.doc
    d, at = wordstore.pair_dir(code, gloss), wordstore._stamp(now)
    n = {"sentences": 0, "sentences_here": 0, "look": 0, "sets": 0, "sets_here": 0, "words": 0, "words_here": 0,
         "from_others": 0, "bare": 0, "unchecked": 0, "meanings": 0, "meanings_here": 0}
    w = {}
    scheds = {k: s for k, s in wordstore._active(wordstore._schedules(d)).items() if not wordstore._choice_only(s)}
    choices = {wordstore._base(k): s["form1"] for k, s in wordstore._schedules(d).items()
               if wordstore._choice_only(s) and isinstance(s.get("form1"), dict)}
    have = {wordstore._base(k) for k in scheds}
    sets = {sid: wordstore._set_doc(d, sid) for sid in wordstore._set_ids(d)}
    names = {x["name"].casefold(): sid for sid, x in sets.items() if x}
    members = {sid: {m["key"] for m in wordstore._set_members(d, sid)} for sid, x in sets.items() if x}
    before = have.union(*members.values())              # the words that were here, in a set or not, before this file
    c = wordstore._open_pack(code, gloss)

    def key_of(x):
        """The word's key in the pack here, and whether the pack here has it (None: no pack to ask)."""
        if c is None:
            return x["key"], None
        for k in (x["key"], wordstore._pack_key(c, x.get("head") or x.get("form") or x["key"], code)):
            if k and wordgen._word(c, k):
                return k, True
        return x["key"], False

    def the_set(name):
        sid = names.get(name.casefold())
        if sid is None:
            sid = _free_id("set", (name.casefold(),), set(sets))
            names[name.casefold()], sets[sid], members[sid] = sid, {"name": name}, set()
            w["sets/%s.json" % sid] = wordsbackup._dump({"id": sid, "name": name, "made": at})
            return sid, True
        return sid, False
    last = [0]

    def put(sid, x):
        """A word's line in a set, and, where the pack cannot teach it with this meaning, its schedule waiting there."""
        key, packed = key_of(x)
        if key in members[sid]:
            return False
        members[sid].add(key)
        last[0] += 1                       # a set's order is its words' hours: a millionth of a second apart, as they came
        line = {"key": key, "head": x["head"], "at": wordstore._stamp(now + timedelta(microseconds=last[0]))}
        for k in ("meaning", "own"):
            if k in x:
                line[k] = x[k]
        w["sets/%s/%s" % (sid, wordstore.file_of(key))] = wordsbackup._dump(line)
        if key in have:
            return True
        if x.get("meaning") and (packed is False or x.get("own")):
            added = {"at": at, "meaning": x["meaning"], "sentence": x.get("sentence") or "", "set": sid, "taken": True,
                     "own": bool(x.get("own"))}
            if x.get("credit") and added["sentence"]:
                added["credit"] = x["credit"]
            sched = {"key": key, "head": x["head"], "trans": "", "level": None, "rank": None, "introduced": None,
                     "added": added, "state": srs.new_state(), "history": []}
            if key in choices:
                sched["form1"] = choices[key]
            w["schedule/" + wordstore.file_of(key)] = wordsbackup._dump(sched)
            have.add(key)
        elif packed is False:
            n["bare"] += 1
        return True
    try:
        for x in doc["sets"]:
            sid, new = the_set(x["name"])
            n["sets" if new else "sets_here"] += 1
            for m in x["words"]:
                n["words" if put(sid, m) else "words_here"] += 1
        in_any = set().union(*members.values()) if members else set()
        loose = [x for x in doc["words"]]
        mine = {wordsbackup.sentence_key(s) for s in (wordsentences._doc(d, i) for i in wordsentences._ids(d)) if s}
        ids = set(wordsentences._ids(d))
        for x in doc["sentences"]:
            if wordsbackup.sentence_key(x) in mine:
                n["sentences_here"] += 1
                continue
            mine.add(wordsbackup.sentence_key(x))
            links = []
            for link in x["words"]:
                key, packed = key_of(link)
                new = dict(link, key=key)
                if link.get("word_own"):
                    if packed:                           # the pack here teaches the word: an ordinary link, his meaning
                        new.pop("word_own")
                        new["own"] = True
                    else:
                        loose.append({"key": key, "head": link["head"] or link["form"], "meaning": link["meaning"],
                                      "own": True, "sentence": x["src"], "credit": x.get("credit")})
                links.append(new)
            sid = _free_id("sentence", (x["src"], x["dst"]), ids)
            ids.add(sid)
            new = {"id": sid, "made": at, "at": at, "src": x["src"], "dst": x["dst"], "words": links, "taken": True}
            if x.get("credit"):
                new["credit"] = x["credit"]
            w["sentences/%s.json" % sid] = wordsbackup._dump(new)
            n["sentences"] += 1
            states = [wordsentences._found(c, gloss, y)["state"] for y in links]
            n["look"] += "look" in states
            n["unchecked"] += "unchecked" in states
        # a correction goes beside the pack, never in it; what was decided here of the same meaning stays, a
        # correction taken back too
        for x in doc["meanings"]:
            rel = "meanings/" + wordstore.file_of("%s|%s" % (x["key"], x["trans"]))
            if rel in w or os.path.lexists(os.path.join(d, rel)):
                n["meanings_here"] += 1
                continue
            w[rel] = wordsbackup._dump(dict(x, by="assistant", taken=True, at=at))
            n["meanings"] += 1
        seen = set()
        for x in loose:
            key, _packed = key_of(x)
            if key in seen:
                continue
            seen.add(key)
            if key in have or key in in_any:
                n["words_here"] += key in before         # (else it came a moment ago, with a set of this same file)
                continue
            sid, _new = the_set(FROM_OTHERS)
            put(sid, x)
            n["words"] += 1
            n["from_others"] += 1
    finally:
        if c is not None:
            c.close()
    return w, n


def plan(got, now=None):
    """What taking it in would do, for the sheet: {"pair", names, "day", "holds", "add": counts, "nothing", "pack":
    a practice pack is here}."""
    now = wordstore._clock(now)
    d = wordstore.pair_dir(got.code, got.gloss)
    with wordstore._lock(d):
        w, n = _work_out(got, now)
    L, G = languages.get(got.code), languages.get(got.gloss)
    return {"pair": got.pair, "code": L.key, "gloss": G.code, "name": L.name, "gloss_name": G.name,
            "day": str(got.manifest.get("exported") or "")[:10], "holds": {g: len(got.doc[g]) for g in GROUPS},
            "add": n, "nothing": not w, "pack": os.path.isfile(wordpack.path_for(got.code, got.gloss))}


def take_in(got, now=None):
    """What is not here is added, all of it or none -> the counts."""
    now = wordstore._clock(now)
    d = wordstore.pair_dir(got.code, got.gloss)
    pair = os.path.basename(d)
    with wordsbackup.changing(pair):
        w, n = _work_out(got, now)
        storeswap.apply(wordstore.WORDS_DIR, {"%s/%s" % (pair, rel): b for rel, b in w.items()})
    return n
