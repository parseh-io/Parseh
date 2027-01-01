# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TEXTS SHELF, a part of the backup of everything (a0.8.11; docs/words-files.md "Texts"): every text kept, and
every sentence glossed for it, in one zip.

    textsbackup.pack()                      -> (path to a temporary file, name, notes), or None for an empty shelf
    textsbackup.restore(path, replace)      -> {"restored": [titles], "kept": [titles], "warnings": [...]}

A TEXT HERE IS KEPT, and named, unless `replace`.  A sentence here is kept too, unless it has no gloss and the
backup's has (docs/texts.md: a sentence may hold a translation and no chunks yet); a person's own gloss is never
written over by Parseh's, `replace` or not.  Checked whole before anything is written, and written all or none
(lib/storeswap.py), each file an ordinary change for the sync.

A SENTENCE OF AN ONLINE DICTIONARY'S ENTRY is that dictionary's text, which stays on the computer that fetched it
(docs/dictionary.md): it is left out too, unless a text here holds the same sentence.

A SENTENCE OF A DICTIONARY WHOSE LICENCE FORBIDS ALTERED VERSIONS ("derive": false, owndict.whole_only) never goes
into a file: a gloss or a translation made of it is one.  None is made today; this keeps it so here."""
import json
import os
import re
import time
import zipfile

import languages
import otherstores
import scratch
import storeguard
import storeswap
import texts
import wordsbackup
from wordsbackup import BackupError

FORMAT = "parseh-texts-backup/1"
MANIFEST = "parseh-texts-backup.json"
_TEXT = re.compile(r"([a-z]+(?:-[a-z0-9]+)?)/([0-9a-f]{12})\.json")
_SENT = re.compile(r"sentences/([a-z]{2,3}(?:\.[a-z0-9]+)?-[a-z]{2,3})/([0-9a-f]{20})\.json")
_NAMES = re.compile(r"sentences/([a-z]{2,3}(?:\.[a-z0-9]+)?-[a-z]{2,3})/sources\.json")


def _kind(rel):
    m = _TEXT.fullmatch(rel)
    if m and m.group(1) != "sentences":
        return "text"
    return "sentence" if _SENT.fullmatch(rel) else "names" if _NAMES.fullmatch(rel) else None


def _text_v(man):
    v = man.get("text_v") or 1
    return v if isinstance(v, int) else 1


def _shape_ok(kind, d):
    if not isinstance(d, dict):
        return False
    if kind == "text":
        return isinstance(d.get("text"), str) and isinstance(d.get("code"), str) and isinstance(d.get("gloss"), str)
    if kind == "sentence":
        return isinstance(d.get("s"), str) and isinstance(d.get("chunks") or [], list)
    return isinstance(d.get("sources") or {}, dict)


def _stays(source):
    """Is this name of a sentence's (`dictionary:zh.moe:123`, `dictionary:online.tdk:ev#0`) an entry whose text stays here?"""
    return source.startswith("dictionary:") and otherstores.stays_here(source[len("dictionary:"):])


def _read_all():
    """{rel: (bytes, doc)} of the shelf, and what could not be read."""
    out, notes = {}, []
    for here, dirs, files in os.walk(texts.STORE):
        dirs[:] = sorted(x for x in dirs if not x.startswith("."))
        rel = os.path.relpath(here, texts.STORE).replace(os.sep, "/")
        for n in sorted(files):
            r = rel + "/" + n
            kind = _kind(r)
            if kind is None:
                continue
            try:
                with open(os.path.join(here, n), "rb") as fh:
                    data = fh.read()
                doc = json.loads(data.decode("utf-8"))
                if not _shape_ok(kind, doc):
                    raise ValueError("not what such a file is")
            except (OSError, ValueError, RecursionError) as e:
                notes.append("texts/%s could not be read (%s), and is not in this backup" % (r, e))
                continue
            out[r] = (data, doc)
    return out, notes


def _leave_out(files):
    """The sentences named only by entries whose text stays on this computer -> {rel}; and those entries' own names are
    taken out of the lists of who names what."""
    used = texts._text_refs()
    out = set()
    for rel, (_raw, doc) in list(files.items()):
        m = _NAMES.fullmatch(rel)
        if not m:
            continue
        barred, free = set(), set(used.get(m.group(1)) or ())
        for source, hashes in (doc.get("sources") or {}).items():
            (barred if _stays(source) else free).update(hashes if isinstance(hashes, list) else ())
        out.update("sentences/%s/%s.json" % (m.group(1), h) for h in barred - free)
        said = {k: v for k, v in (doc.get("sources") or {}).items() if not _stays(k)}
        if len(said) != len(doc.get("sources") or {}):
            new = dict(doc, sources=said)
            files[rel] = (json.dumps(new, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8"), new)
    return out & set(files)


def pack():
    import version
    with texts._LOCK:
        files, notes = _read_all()
        gone = _leave_out(files)
    for rel in gone:
        files.pop(rel)
    if gone:
        notes.append("%s of an online dictionary, or of one whose licence allows no altered version, left out"
                     % ("1 sentence was" if len(gone) == 1 else "%d sentences were" % len(gone)))
    if not any(_kind(r) != "names" for r in files):
        return None
    man = {"format": FORMAT, "software": "Parseh", "version": version.VERSION, "text_v": texts.TEXT_V,
           "sentence_v": texts.SENTENCE_V, "exported": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "texts": sum(_kind(r) == "text" for r in files), "sentences": sum(_kind(r) == "sentence" for r in files),
           "files": {"texts/" + r: {"sha256": wordsbackup._sha(b), "size": len(b)} for r, (b, _d) in files.items()},
           "notes": notes}
    wordsbackup.fits((len(b) for b, _d in files.values()), "A backup of your Texts")
    fd, path = scratch.mkstemp(prefix="parseh-texts-", suffix=".zip")
    os.close(fd)
    try:
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
            zf.writestr(MANIFEST, json.dumps(man, ensure_ascii=False, indent=1).encode("utf-8"))
            for r, (b, _d) in sorted(files.items()):
                zf.writestr("texts/" + r, b)
    except BaseException:
        os.unlink(path)
        raise
    return path, "parseh-texts-backup-%s.zip" % time.strftime("%Y%m%d-%H%M"), notes


def read(source):
    """{rel: (bytes, doc)}, checked whole; BackupError in words."""
    with wordsbackup.open_zip(source) as zf:
        man, listed, infos = wordsbackup.manifest_of(zf, MANIFEST, FORMAT, "a backup of your Texts")
        if _text_v(man) > texts.TEXT_V or (man.get("sentence_v") or 1) > texts.SENTENCE_V:
            raise BackupError("That backup was made by a newer Parseh, which keeps texts in a way this one does not "
                              "read. Update Parseh, then choose it again.")
        out = {}
        for name, said in sorted(listed.items()):
            rel = name[len("texts/"):] if name.startswith("texts/") else ""
            kind = _kind(rel)
            if kind is None:
                raise BackupError("“%s” is not something a backup of Texts holds: nothing was changed here." % name)
            data = wordsbackup.member(zf, infos, name, said)
            try:
                doc = json.loads(data.decode("utf-8"))
            except (ValueError, RecursionError):
                doc = None
            if not _shape_ok(kind, doc):
                raise BackupError("“%s” in that backup is not what such a file is: nothing was changed here." % name)
            out[rel] = (data, doc)
    return out


def restore(path, replace=False):
    got = read(path)
    restored, kept, warnings, writes, seen = [], [], [], {}, {}
    with texts._LOCK:
        storeswap.ready(texts.STORE)
        here, _notes = _read_all()
        for rel in got:
            seen[rel] = here[rel][0] if rel in here else storeswap._read(os.path.join(texts.STORE, *rel.split("/")))
            if rel not in here and seen[rel] is not None:       # here, and cannot be read: its bytes stay beside the backup's
                writes[rel + storeguard.SUFFIX + time.strftime(storeguard.STAMP)] = seen[rel]
                warnings.append("texts/%s could not be read here: what it was is kept beside it" % rel)
        where = {rel.rpartition("/")[2]: rel for rel in here if _kind(rel) == "text"}      # an id, and its folder now
        deletes = []
        for rel, (raw, doc) in got.items():
            kind = _kind(rel)
            mine = here.get(rel)
            if kind == "text":
                title = str(doc.get("title") or rel)
                at = where.get(rel.rpartition("/")[2])         # its language may have been changed since
                if at and not replace:
                    kept.append(title)
                    continue
                if at and at != rel:
                    deletes.append(at)
                    seen[at] = here[at][0]
                if mine is None or mine[0] != raw:
                    writes[rel] = raw
                restored.append(title)
                if doc["code"] not in languages.LANGS:
                    warnings.append("“%s” is in a language this Parseh does not have yet: add it in Settings → "
                                    "Languages" % title)
            elif kind == "sentence":
                if mine is not None:
                    a, b = mine[1], doc
                    if mine[0] == raw or (a.get("by") == "person" and a.get("chunks") and b.get("by") != "person"):
                        continue
                    if not replace and (a.get("chunks") or not b.get("chunks")):
                        continue
                    if a.get("translation") and not (b.get("translation") and replace):      # one made here stays
                        raw = json.dumps(dict(b, translation=a["translation"]), ensure_ascii=False,
                                         separators=(",", ":"), sort_keys=True).encode("utf-8")
                writes[rel] = raw
            else:
                # who names each sentence on this copy: the two lists together (an entry here and an entry there)
                cur = (mine[1] if mine else None) or {}
                names = {k: list(v) for k, v in (cur.get("sources") or {}).items() if isinstance(v, list)}
                for k, v in (doc.get("sources") or {}).items():
                    if isinstance(v, list):
                        names[k] = sorted(set(names.get(k) or ()) | {str(x) for x in v})
                new = {"sources": names, "unnamed": dict(cur.get("unnamed") or {})}
                if new != cur:
                    writes[rel] = json.dumps(new, ensure_ascii=False, separators=(",", ":"),
                                             sort_keys=True).encode("utf-8")
        storeswap.apply(texts.STORE, writes, deletes, seen)
    return {"restored": restored, "kept": kept, "warnings": warnings}


def recover():
    with texts._LOCK:
        return storeswap.recover(texts.STORE)
