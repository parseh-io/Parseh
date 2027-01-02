# SPDX-License-Identifier: GPL-3.0-or-later
"""THE WORDS DOOR IN ONE FILE, FOR ONESELF (a0.8.11; docs/words-files.md): what the person did in every pair, the
learning reached included.

    path, name, notes = wordsbackup.pack()       a zip in a temporary file; the caller deletes it
    got = wordsbackup.read(path_or_bytes)         checked whole, or BackupError in words; nothing is written
    wordsbackup.plan(got)                         what either button would do, in numbers
    wordsbackup.add(got)                          "Add what is missing": nothing done here changes
    wordsbackup.put_back(got)                     "Put back as it was": the door becomes the backup's; what is here
                                                  now is saved first under words/saved/ (saved(), saved_path())

WHAT IS IN IT: every file of every pair's folder that is the person's (STORES, the one table of them), byte for byte.
WHAT IS NOT: the practice packs, the dictionaries, the sounds and the models, which are built or fetched again; the
list names the packs that were there, so the page can say which.

AN EXPORT FOR SOMEBODY ELSE IS NOT THIS: lib/wordsexport.py, and it holds nothing of what was learned.

EVERY WRITE IS AN ORDINARY CHANGE.  The files go in through lib/storeswap.py (all of them or none) and are touched for
the sync like any answer, so a paired computer takes them by sync's own rules (docs/sync.md "The Words door"): what it
has not changed since it last agreed follows; a word answered there since keeps that answer, the newest."""
import contextlib
import hashlib
import io
import json
import os
import re
import sqlite3
import zipfile
from datetime import datetime

import scratch
import storeguard
import storeswap
import wordpack
import wordstore

FORMAT = "parseh-words-backup/1"
MANIFEST = "parseh-words-backup.json"
SAVED_DIR = "saved"            # words/saved/<name>.zip: what was here before a backup was put back.  No pair's name
SAVED_KEEP = 5
MAX_ENTRIES = 500000
MAX_TOTAL = 2 * 1024 * 1024 * 1024         # of all the files of a list, unpacked: what is packed is held to it too (fits())
MAX_LIST = 256 * 1024 * 1024

_PAIR = re.compile(r"[a-z][a-z0-9.-]{1,30}-[a-z][a-z0-9]{1,15}")
_STEM = r"(?:[A-Za-z0-9]|%[0-9A-Fa-f]{2})+"


def _dict(v):
    return isinstance(v, dict)


# EVERY FILE OF A PAIR'S FOLDER THAT IS THE PERSON'S: its name, its place, whether its content is one, and the kinds of
# lib/syncunits.py it is the unit of (tests/smart/fn/words-backup.py fails for a kind no row here names: a store added
# later is never forgotten by the backup)
STORES = (
    ("progress", re.compile(r"schedule/(%s)\.json" % _STEM),
     lambda d: _dict(d.get("state", {})) and isinstance(d.get("history", []), list), ("wordprog",)),
    ("settings", re.compile(r"pair\.json"), lambda d: _dict(d.get("settings", {})), ("wordpair",)),
    ("blocked", re.compile(r"blocked\.json"), lambda d: _dict(d.get("refs", {})), ("wordblock",)),
    ("sets", re.compile(r"sets/([0-9a-f]{8})\.json"), lambda d: isinstance(d.get("name"), str), ("wordset",)),
    ("set words", re.compile(r"sets/([0-9a-f]{8})/(%s)\.json" % _STEM), _dict, ("wordsetword",)),
    ("sentences", re.compile(r"sentences/([0-9a-f]{8})\.json"),
     lambda d: isinstance(d.get("src"), str) and isinstance(d.get("words"), list), ("wordsent",)),
    # a meaning of the pack corrected, or the correction taken back (a0.8.11, lib/wordfixes.py)
    ("meanings", re.compile(r"meanings/(%s)\.json" % _STEM),
     lambda d: all(isinstance(d.get(k), str) for k in ("key", "trans", "outcome")), ("wordmean",)),
    ("forgotten", re.compile(r"undo/([0-9]{8}T[0-9]{6}-[0-9a-f]{8})\.json"), _dict, ()),     # this device's copies
    ("here", re.compile(r"here\.json"), _dict, ()),                                          # and its own mark
)


class BackupError(Exception):
    """A backup refused, in words for the person who chose it."""


def fits(sizes, what="A backup of your Words"):
    """WHAT PARSEH WRITES, PARSEH READS: the same limits stand where a zip of ours is made and where it is read, and one
    that would pass them is not made."""
    sizes = list(sizes)
    if len(sizes) >= MAX_ENTRIES or sum(sizes) > MAX_TOTAL:
        raise BackupError("%s would hold %d files of %d MB, and one can be read again up to %d files and %d MB: it was not "
                          "made." % (what, len(sizes), sum(sizes) >> 20, MAX_ENTRIES, MAX_TOTAL >> 20))


def store_of(rel):
    """Which store a file of a pair's folder is (STORES' first column), or None."""
    for name, rx, _ok, _kinds in STORES:
        m = rx.fullmatch(rel)
        if m:
            if name in ("progress", "set words") and wordstore.key_of(rel.rpartition("/")[2]) is None:
                return None
            return name
    return None


def _shape_ok(rel, doc):
    for _name, rx, ok, _kinds in STORES:
        if rx.fullmatch(rel):
            return isinstance(doc, dict) and bool(ok(doc))
    return False


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def pairs_here():
    """The folders of words/ that are a pair's, a language this Parseh lacks included."""
    try:
        names = sorted(os.listdir(wordstore.WORDS_DIR))
    except OSError:
        return []
    return [n for n in names if _PAIR.fullmatch(n) and os.path.isdir(os.path.join(wordstore.WORDS_DIR, n))]


def _files(pair):
    """{rel: path} of a pair's files that are the person's; [names] of what else lies there."""
    d = os.path.join(wordstore.WORDS_DIR, pair)
    out, other = {}, []
    for here, dirs, files in os.walk(d):
        dirs[:] = sorted(x for x in dirs if not x.startswith("."))
        rel = os.path.relpath(here, d).replace(os.sep, "/")
        for n in sorted(files):
            if n.startswith(".") or n.endswith(".tmp") or storeguard.SUFFIX in n:      # (damaged(): said when it was set aside)
                continue
            r = n if rel == "." else rel + "/" + n
            if store_of(r):
                out[r] = os.path.join(here, n)
            else:
                other.append(r)
    return out, other


@contextlib.contextmanager
def _locks(pairs):
    """Every pair's own lock, in one order: no answer is written while a pair is read or changed as a whole."""
    with contextlib.ExitStack() as held:
        for p in sorted(set(pairs)):
            held.enter_context(wordstore._lock(os.path.join(wordstore.WORDS_DIR, p)))
        yield


@contextlib.contextmanager
def changing(*pairs):
    """Around every change of several files at once, from reading what is here to the end: every pair's lock, and what a
    change cut off before this one left undone first (it may be of any pair)."""
    with _locks({*pairs, *pairs_here()}):
        storeswap.ready(wordstore.WORDS_DIR)
        yield


# ------------------------------------------------------------------ what a pair holds, in numbers
def _base(rel):
    return wordstore._base(wordstore.key_of(rel.rpartition("/")[2]) or "")


def _answered(doc):
    """Is anything learned in this schedule (wordstore.bring_back's own question)?"""
    return bool(doc.get("history")) or (doc.get("state") or {}).get("state", "new") != "new"


def _only_choice(doc):
    """A file that holds only how a word never studied is asked (wordstore.keep_on_form1)."""
    return wordstore._choice_only(dict(doc, state=doc.get("state") or {}, history=doc.get("history") or []))


def corrected(doc):
    """Is this file of meanings/ a correction that changes what the cards show?  (Else the meaning was read and kept, or
    the correction was taken back.)"""
    return doc.get("outcome") == "dropped" or doc.get("outcome") == "changed" and isinstance(doc.get("now"), str)


def _numbers(docs):
    """{rel: doc} of a pair -> its words, those learned, its sets, sentences, corrected meanings and forgotten words."""
    words, studied = set(), set()
    out = {"sets": 0, "sentences": 0, "meanings": 0, "forgotten": 0}
    for rel, doc in docs.items():
        kind = store_of(rel)
        if kind == "progress" and not _only_choice(doc):
            words.add(_base(rel))
            if _answered(doc):
                studied.add(_base(rel))
        elif kind in ("sets", "sentences"):
            out[kind] += 1
        elif kind == "meanings":
            out["meanings"] += corrected(doc)
        elif kind == "forgotten":
            out["forgotten"] += doc.get("kind") in ("forget", "reset")
    return dict(out, words=len(words), studied=len(studied))


def _pack_built(pair):
    """When the pair's practice pack here was built, or None where there is none."""
    path = os.path.join(wordpack.CORPUS_DIR, pair + ".words.db")
    if not os.path.isfile(path):
        return None
    try:
        c = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
        try:
            r = c.execute("SELECT value FROM meta WHERE key = 'built'").fetchone()
        finally:
            c.close()
    except sqlite3.Error:
        return ""
    return str(r[0]) if r else ""


# ------------------------------------------------------------------ backing up
def present():
    """Whether there is anything of the person's here at all."""
    return any(_files(p)[0] for p in pairs_here())


def size():
    """The bytes of every file a backup would hold (the app says it before packing)."""
    n = 0
    for p in pairs_here():
        for path in _files(p)[0].values():
            with contextlib.suppress(OSError):
                n += os.path.getsize(path)
    return n


def pack(now=None, to=None):
    """The whole door as one zip -> (path to a temporary file, its name, notes), or None where there is nothing.
    A file that cannot be read is left out and said (`notes`), as the settings' backup does."""
    import version
    now = wordstore._clock(now)
    pairs = pairs_here()
    files, docs, notes, about = {}, {}, [], {}
    with _locks(pairs):
        for p in pairs:
            have, other = _files(p)
            docs[p] = {}
            for rel, path in have.items():
                try:
                    with open(path, "rb") as fh:
                        data = fh.read()
                    doc = json.loads(data.decode("utf-8"))
                    if not _shape_ok(rel, doc):
                        raise ValueError("not what such a file is")
                except (OSError, ValueError, RecursionError) as e:
                    notes.append("words/%s/%s could not be read (%s), and is not in this backup" % (p, rel, e))
                    continue
                docs[p][rel] = doc
                files["words/%s/%s" % (p, rel)] = data
            for rel in other:
                notes.append("words/%s/%s is not a file this Parseh knows, and is not in this backup" % (p, rel))
    if not files:
        return None
    fits(len(b) for b in files.values())
    for p in pairs:
        if docs[p]:
            about[p] = dict(_numbers(docs[p]), pack=_pack_built(p))
    manifest = {"format": FORMAT, "software": "Parseh", "version": version.VERSION,
                "words_format": wordstore.WORDS_FORMAT, "exported": now.isoformat(timespec="seconds"),
                "pairs": about, "files": {n: {"sha256": _sha(d), "size": len(d)} for n, d in files.items()},
                "notes": notes}
    if to is None:
        fd, to = scratch.mkstemp(prefix="parseh-words-", suffix=".zip")
        os.close(fd)
    try:
        with zipfile.ZipFile(to, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
            zf.writestr(MANIFEST, json.dumps(manifest, ensure_ascii=False, indent=1).encode("utf-8"))
            for n, d in sorted(files.items()):
                zf.writestr(n, d)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(to)
        raise
    return to, "parseh-words-backup-%s.zip" % now.strftime("%Y%m%d-%H%M"), notes


# ------------------------------------------------------------------ reading one
class Backup(object):
    """A backup read and checked whole: `pairs` {pair: {rel: (bytes, doc)}}, the manifest, when it was made."""

    def __init__(self, pairs, manifest):
        self.pairs, self.manifest = pairs, manifest
        self.made = str(manifest.get("exported") or "")

    def docs(self, pair):
        return {rel: d for rel, (_b, d) in self.pairs.get(pair, {}).items()}


def _reads(stamp, fmt):
    """None: another kind of file; False: a newer one; True: one this Parseh reads."""
    name, _s, n = fmt.rpartition("/")
    if not isinstance(stamp, str) or not re.fullmatch(re.escape(name) + r"/[0-9]{1,6}", stamp):
        return None
    return int(stamp.rpartition("/")[2]) <= int(n)


def open_zip(source):
    try:
        return (zipfile.ZipFile(io.BytesIO(bytes(source))) if isinstance(source, (bytes, bytearray, memoryview))
                else zipfile.ZipFile(source))
    except (zipfile.BadZipFile, ValueError, OSError, EOFError):
        raise BackupError("That is not a zip file.")


def manifest_of(zf, name, fmt, what):
    """The list of a zip of ours, its format judged, and {name: info} of what it lists, sizes sane."""
    infos = {i.filename: i for i in zf.infolist() if not i.is_dir()}
    if name not in infos:
        raise BackupError("That zip is not %s." % what)
    if len(infos) > MAX_ENTRIES or infos[name].file_size > MAX_LIST:
        raise BackupError("That zip is far larger than %s can be." % what)
    try:
        man = json.loads(zf.read(infos[name]).decode("utf-8"))
    except (ValueError, zipfile.BadZipFile, OSError, EOFError, RecursionError, RuntimeError, NotImplementedError):
        raise BackupError("The list inside that file cannot be read: the file is damaged, and nothing was taken from it.")
    ok = _reads(man.get("format") if isinstance(man, dict) else None, fmt)
    if ok is None:
        raise BackupError("That zip is not %s this Parseh reads." % what)
    if not ok:
        raise BackupError("That file was made by a newer Parseh (%s; this one reads %s). Update Parseh, then choose it "
                          "again." % (man["format"], fmt))
    listed = man.get("files")
    if not isinstance(listed, dict) or not all(isinstance(v, dict) for v in listed.values()):
        raise BackupError("The list inside that file cannot be read: the file is damaged, and nothing was taken from it.")
    if sum(infos[n].file_size for n in listed if n in infos) > MAX_TOTAL:
        raise BackupError("That zip is far larger than %s can be." % what)
    return man, listed, infos


def member(zf, infos, name, said):
    """One listed file's bytes, held against its checksum (how big they may be together: manifest_of)."""
    info = infos.get(name)
    try:
        if info is None:
            raise ValueError("missing")
        data = zf.read(info)
    except (zipfile.BadZipFile, OSError, EOFError, ValueError, RuntimeError, NotImplementedError):
        raise BackupError("“%s” in that file cannot be read: the file is damaged, and nothing was changed here." % name)
    if _sha(data) != said.get("sha256"):
        raise BackupError("“%s” in that file is not what was put in it: the file is damaged, and nothing was changed "
                          "here." % name)
    return data


def read(source):
    """A backup of the Words door -> Backup; BackupError in words for anything that is not one this Parseh can put
    back whole.  `source`: bytes or a path."""
    with open_zip(source) as zf:
        man, listed, infos = manifest_of(zf, MANIFEST, FORMAT, "a backup of your Words")
        if isinstance(man.get("words_format"), int) and man["words_format"] > wordstore.WORDS_FORMAT:
            raise BackupError("That backup was made by a newer Parseh, which keeps your words in a way this one does "
                              "not read. Update Parseh, then choose it again.")
        pairs = {}
        for name, said in sorted(listed.items()):
            top, _s, rest = name.partition("/")
            pair, _s, rel = rest.partition("/")
            if top != "words" or not _PAIR.fullmatch(pair) or not store_of(rel):
                raise BackupError("“%s” is not something a backup of your Words holds: nothing was changed here." % name)
            data = member(zf, infos, name, said)
            try:
                doc = json.loads(data.decode("utf-8"))
            except (ValueError, RecursionError):
                doc = None
            if not _shape_ok(rel, doc):
                raise BackupError("“%s” in that backup is not what such a file is: nothing was changed here." % name)
            pairs.setdefault(pair, {})[rel] = (data, doc)
    return Backup(pairs, man)


# ------------------------------------------------------------------ what each button would do
def _here(pair):
    """{rel: (bytes, doc)} of a pair on this disk; a file that is not what such a file is, is there with doc None."""
    out = {}
    for rel, path in _files(pair)[0].items():
        try:
            with open(path, "rb") as fh:
                data = fh.read()
        except OSError:
            continue
        try:
            doc = json.loads(data.decode("utf-8"))
        except (ValueError, RecursionError):
            doc = None
        out[rel] = (data, doc if _shape_ok(rel, doc) else None)
    return out


def _unread(pair, here):
    """The files of a pair here that cannot be read, as the page names them."""
    return ["%s/%s" % (pair, rel) for rel, (_raw, d) in sorted(here.items()) if d is None]


def _dump(doc):
    return (json.dumps(doc, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def sentence_key(doc):
    """What makes two sentences of one's own the same: both sides, their spaces made single."""
    return tuple(" ".join(str(doc.get(k) or "").split()) for k in ("src", "dst"))


def _add_pair(here, theirs, now):
    """ADD WHAT IS MISSING in one pair -> ({rel: bytes}, counts).  `here`, `theirs`: {rel: (bytes, doc)}.
    What was done here stays: a word answered here keeps its schedule whatever the backup says; a setting, a marker, a
    set's name, a sentence here stay; only what this door has not is written."""
    w, n = {}, {"words": 0, "words_kept": 0, "sets": 0, "sets_kept": 0, "sentences": 0, "sentences_kept": 0,
                "blocked": 0, "forgotten": 0, "settings": 0, "meanings": 0, "meanings_kept": 0}
    # the sets first: one of the same name here (case ignored) is the same set, and its id stands for the other's
    mine = {rel[5:13]: d for rel, (_b, d) in here.items() if store_of(rel) == "sets" and d}
    by_name = {d["name"].casefold(): sid for sid, d in mine.items() if isinstance(d.get("name"), str)}
    ids = {}
    for rel, (raw, d) in sorted(theirs.items()):
        if store_of(rel) != "sets":
            continue
        sid = rel[5:13]
        ids[sid] = sid if sid in mine else by_name.get(d["name"].casefold(), sid)
        if ids[sid] in mine:
            n["sets_kept"] += 1
        else:
            w[rel] = raw
            n["sets"] += 1
    for rel, (raw, _d) in sorted(theirs.items()):
        if store_of(rel) == "set words" and rel[5:13] in ids:
            to = "sets/%s/%s" % (ids[rel[5:13]], rel.rpartition("/")[2])
            if to not in here:
                w[to] = raw
    # the words, each as a whole: its senses are one schedule cut in parts, never half from here and half from there
    words = {}
    for rel, (raw, d) in theirs.items():
        if store_of(rel) == "progress":
            words.setdefault(_base(rel), {})[rel] = (raw, d)
    local = {}
    for rel, (raw, d) in here.items():
        if store_of(rel) == "progress":
            local.setdefault(_base(rel), {})[rel] = d
    for word, got in words.items():
        at = local.get(word, {})
        if at and all(d is not None and _only_choice(d) for d in at.values()) and set(at) <= set(got):
            pass                       # only its choice of form 1 is here: the word itself is missing
        elif any(d is None or _answered(d) for d in at.values()) or set(at) - set(got) or (
                at and not any(_answered(d) for _raw, d in got.values())):
            n["words_kept"] += 1
            continue
        for rel, (raw, d) in got.items():
            new = d
            if isinstance((d.get("added") or {}).get("set") if _dict(d.get("added")) else None, str):
                sid = ids.get(d["added"]["set"], d["added"]["set"])
                if sid != d["added"]["set"]:
                    new = dict(d, added=dict(d["added"], set=sid))
            for k in ("added", "form1"):        # what was typed or chosen here of a word not answered here stays
                if at.get(rel) and k in at[rel]:
                    new = dict(new, **{k: at[rel][k]})
            w[rel] = raw if new is d else _dump(new)
        n["words"] += 1
    have = {sentence_key(d) for rel, (_b, d) in here.items() if store_of(rel) == "sentences" and d}
    for rel, (raw, d) in sorted(theirs.items()):
        if store_of(rel) == "sentences":
            if rel in here or sentence_key(d) in have:
                n["sentences_kept"] += 1
            else:
                w[rel] = raw
                n["sentences"] += 1
        elif store_of(rel) == "meanings":
            # (a correction taken back here is a choice made here: it stays)
            if rel in here:
                n["meanings_kept"] += 1
            else:
                w[rel] = raw
                n["meanings"] += corrected(d)
        elif store_of(rel) == "forgotten" and rel not in here and _until(d, now):
            w[rel] = raw
            n["forgotten"] += 1
    if "blocked.json" in theirs:
        refs = dict((((here.get("blocked.json") or (b"", None))[1]) or {}).get("refs") or {})
        new = {k: v for k, v in (theirs["blocked.json"][1].get("refs") or {}).items() if k not in refs}
        if new and not ("blocked.json" in here and here["blocked.json"][1] is None):
            w["blocked.json"] = _dump({"refs": dict(refs, **new)})
            n["blocked"] = wordstore.reports(new)
    if "pair.json" in theirs:
        raw, d = theirs["pair.json"]
        mine_raw, cur = here.get("pair.json") or (None, {})
        if mine_raw is None:
            w["pair.json"] = raw
            n["settings"] = 1
            if "here.json" in theirs and "here.json" not in here:
                w["here.json"] = theirs["here.json"][0]
        elif cur is not None:
            new = dict(cur)
            if not cur.get("settings") and d.get("settings"):
                new["settings"] = d["settings"]
                if "source_scale" in d:
                    new["source_scale"] = d["source_scale"]
                else:
                    new.pop("source_scale", None)
            if "placement" not in cur and "reset" not in cur and _dict(d.get("placement")):
                new["placement"] = d["placement"]
            if new != cur:
                w["pair.json"] = _dump(new)
                n["settings"] = 1
    w.update({damaged(rel, now): here[rel][0] for rel in w if rel in here and here[rel][1] is None})
    return w, n


def _until(doc, now):
    at = wordstore._parse(doc.get("until")) if doc.get("until") else None
    return at is not None and at > now


def _put_back_pair(here, theirs, now):
    """PUT BACK AS IT WAS in one pair -> ({rel: bytes}, [rel]).  The copies of what was forgotten lately stay beside
    the backup's: they change nothing of the door, and each can still be brought back.  A file here that cannot be read
    is in no saved copy: it stays where it is, or, where the backup has one of its name, beside it."""
    w = {rel: raw for rel, (raw, d) in theirs.items()
         if (here.get(rel) or (None, None))[0] != raw and (store_of(rel) != "forgotten" or _until(d, now))}
    w.update({damaged(rel, now): here[rel][0] for rel in w if rel in here and here[rel][1] is None})
    return w, [rel for rel, (_raw, d) in here.items() if rel not in theirs and d is not None and store_of(rel) != "forgotten"]


def damaged(rel, now=None):
    """The name a file that cannot be read keeps its bytes under, beside the one put in its place: lib/storeguard.py's."""
    return "%s%s%s" % (rel, storeguard.SUFFIX, wordstore._clock(now).strftime(storeguard.STAMP))


def _unknown(pair):
    """A pair of a language this Parseh has not."""
    return not wordstore.pair_ok(pair)


def _learned(side):
    """{word: when it was last answered} of a pair's files, a word's senses together."""
    import syncrules
    out = {}
    for rel, (_raw, d) in side.items():
        if store_of(rel) == "progress" and d and _answered(d):
            out[_base(rel)] = max(out.get(_base(rel), ""), syncrules._latest_answer(d))
    return out


def plan(got, whole=True, now=None):
    """What the two buttons would do -> {"made", "pairs": [{"pair", the backup's numbers, "here": this door's numbers,
    "add": counts, "lose": words learned here that the backup does not have, "older": words answered here since, "pack": a pack was there, "pack_here",
    "unknown"}], "only_here": [pairs the backup has not], "unread": [files here that cannot be read], "nothing": add
    would change nothing, "same": put back would}."""
    now = wordstore._clock(now)
    rows, nothing, same, unread = [], True, True, []
    for pair in sorted(got.pairs):
        here, theirs = _here(pair), got.pairs[pair]
        unread += _unread(pair, here)
        adds, counts = _add_pair(here, theirs, now)
        w, gone = _put_back_pair(here, theirs, now)
        nothing, same = nothing and not adds, same and not w and not gone
        mine, back = _learned(here), _learned(theirs)
        about = (got.manifest.get("pairs") or {}).get(pair) or {}
        rows.append(dict(_numbers(got.docs(pair)), pair=pair, add=counts, lose=len(set(mine) - set(back)),
                         older=sum(1 for w, at in mine.items() if w in back and at > back[w]),
                         here=_numbers({r: d for r, (_b, d) in here.items() if d}), unknown=_unknown(pair),
                         pack=about.get("pack") is not None, pack_here=_pack_built(pair) is not None))
    only = [p for p in pairs_here() if p not in got.pairs and _files(p)[0]] if whole else []
    unread += [x for p in only for x in _unread(p, _here(p))]
    return {"made": got.made, "version": str(got.manifest.get("version") or ""), "pairs": rows, "only_here": only, "unread": unread,
            "nothing": nothing, "same": same and not only, "notes": [str(x) for x in got.manifest.get("notes") or ()][:20]}


# ------------------------------------------------------------------ the two buttons
def _apply(changes, here):
    """{pair: ({rel: bytes}, [rel])} put in place, all or none.  `here`: {pair: _here()}, what they were worked out from."""
    writes, deletes = {}, []
    for pair, (w, gone) in changes.items():
        writes.update(("%s/%s" % (pair, rel), b) for rel, b in w.items())
        deletes += ["%s/%s" % (pair, rel) for rel in gone]
    return storeswap.apply(wordstore.WORDS_DIR, writes, deletes,
                           seen={"%s/%s" % (pair, rel): raw for pair, files in here.items() for rel, (raw, _d) in files.items()})


def add(got, now=None):
    """ADD WHAT IS MISSING -> {"changed": files, "pairs": {pair: counts}}."""
    now = wordstore._clock(now)
    with changing(*got.pairs):
        changes, counts, here = {}, {}, {p: _here(p) for p in got.pairs}
        for pair, theirs in got.pairs.items():
            w, counts[pair] = _add_pair(here[pair], theirs, now)
            changes[pair] = (w, [])
        return {"changed": _apply(changes, here), "pairs": counts}


def put_back(got, whole=True, now=None):
    """PUT BACK AS IT WAS -> {"changed": files, "saved": the name under words/saved/ of what was here, or None where
    there was nothing, "unread": the files here that cannot be read, which are in no copy and stay}.  `whole`: a pair the backup has not goes too (the door becomes the backup's); False leaves such
    a pair alone (the backup of everything, whose Replace is about what it holds).  What is here is saved BEFORE the
    first change; where that fails nothing is changed."""
    now = wordstore._clock(now)
    pairs = set(got.pairs) | (set(pairs_here()) if whole else set())
    with changing(*pairs):
        here = {p: _here(p) for p in pairs}
        changes = {p: _put_back_pair(here[p], got.pairs.get(p, {}), now) for p in pairs}
        changes = {p: x for p, x in changes.items() if x[0] or x[1]}
        unread = [x for p in sorted(pairs) for x in _unread(p, here[p])]
        if not changes:
            return {"changed": 0, "saved": None, "unread": unread}
        name, made = _save(now)
        try:
            n = _apply(changes, here)
        except Exception as e:
            if made and not isinstance(e, storeswap.Stuck):  # all is as it was: nothing to go back to
                with contextlib.suppress(OSError):
                    os.unlink(os.path.join(_saved_dir(), name))
            raise
        _prune()
        return {"changed": n, "saved": name, "unread": unread}


# ------------------------------------------------------------------ what was here before
# ordered by the number, never by the day: a clock set back, or the end of summer time, would make the newest the oldest
_SAVED = re.compile(r"parseh-words-before-([0-9]{1,9})-([0-9]{8}-[0-9]{6})\.zip")


def _saved_dir():
    return os.path.join(wordstore.WORDS_DIR, SAVED_DIR)


def _holds(path):
    """{file: checksum} of a copy, by its own list."""
    with contextlib.suppress(OSError, ValueError, KeyError, AttributeError, zipfile.BadZipFile), zipfile.ZipFile(path) as zf:
        return {n: x["sha256"] for n, x in json.loads(zf.read(MANIFEST).decode("utf-8"))["files"].items()}


def _save(now):
    """-> (the name of a copy of what is here, or None where there is nothing; whether it was made now).  One that holds
    just this already is that copy: presses that failed or were cut make no more of them."""
    os.makedirs(_saved_dir(), exist_ok=True)
    have = saved()
    name = "parseh-words-before-%d-%s.zip" % (have[0]["n"] + 1 if have else 1, now.strftime("%Y%m%d-%H%M%S"))
    for n in os.listdir(_saved_dir()):                       # a copy whose making was cut
        if n.startswith(".") and n.endswith(".tmp"):
            with contextlib.suppress(OSError):
                os.unlink(os.path.join(_saved_dir(), n))
    tmp, to = os.path.join(_saved_dir(), "." + name + ".tmp"), os.path.join(_saved_dir(), name)
    try:
        if pack(now, to=tmp) is None:
            return None, False
        if have and _holds(tmp) == _holds(os.path.join(_saved_dir(), have[0]["name"])):
            return have[0]["name"], False
        storeswap._fsync(tmp)
        os.replace(tmp, to)
    finally:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
    storeguard._sync_dir(_saved_dir())
    return name, True


def _prune():
    """The first made go, once a backup IS put back: never for a press that failed (the one just made has the last number)."""
    for old in saved()[SAVED_KEEP:]:
        with contextlib.suppress(OSError):
            os.unlink(os.path.join(_saved_dir(), old["name"]))


def saved():
    """What was here before each backup put back, the last made first -> [{"n", "name", "at", "size"}]."""
    out = []
    try:
        names = os.listdir(_saved_dir())
    except OSError:
        return out
    for n in names:
        m = _SAVED.fullmatch(n)
        if m:
            with contextlib.suppress(OSError, ValueError):
                out.append({"n": int(m.group(1)), "name": n, "at": datetime.strptime(m.group(2), "%Y%m%d-%H%M%S").isoformat(),
                            "size": os.path.getsize(os.path.join(_saved_dir(), n))})
    return sorted(out, key=lambda x: x["n"], reverse=True)


def saved_path(name):
    """The file of one of saved(), or BackupError."""
    p = os.path.join(_saved_dir(), str(name or ""))
    if not _SAVED.fullmatch(str(name or "")) or not os.path.isfile(p):
        raise BackupError("That copy is not here any more: the last %d are kept." % SAVED_KEEP)
    return p


# ------------------------------------------------------------------ the backup of everything's own part
def restore(path, replace=False):
    """lib/wholebackup.py's door: each pair is one thing, kept and named when it is here and nothing was added to it."""
    got = read(path)
    if replace:
        out = put_back(got, whole=False)
        warn = ["what was here before is saved as words/%s/%s" % (SAVED_DIR, out["saved"])] if out["saved"] else []
        warn += ["words/%s could not be read here: it is in no backup, and is left on this computer" % x for x in out["unread"]]
        return {"restored": sorted(got.pairs), "kept": [], "warnings": warn}
    counts = add(got)["pairs"]
    new = [p for p, n in counts.items() if any(v for k, v in n.items() if not k.endswith("_kept"))]
    return {"restored": sorted(new), "kept": sorted(p for p in counts if p not in new), "warnings": []}


def recover():
    """At the server's start: a backup being put back when Parseh was stopped is undone whole -> storeswap.Undone.  One
    that another Parseh is putting back now is waited for."""
    with _locks(pairs_here()):
        return storeswap.recover(wordstore.WORDS_DIR)
