# SPDX-License-Identifier: GPL-3.0-or-later
"""THE PERSON'S SMALLER STORES, parts of the backup of everything (a0.8.11; docs/words-files.md "In the backup of
everything").  No page has a backup of its own for them, and each holds work that exists nowhere else:

    dictionary    dictionary/<code>/        the translations and glosses kept with the entries (lib/dictdoor.py)
    reviews       review/<name>/            what an AI assistant was asked, answered and changed (lib/glossreview.py)
    transcripts   youtube/videos/.pending-transcriptions/   a transcript not made a video yet (lib/asrpending.py)
    drafts        config/drafts.json        what was being typed in the app (lib/drafts.py)

    PACK[part]()                    -> (path to a temporary file, name, notes), or None for an empty store
    RESTORE[part](path, replace)    -> {"restored": [...], "kept": [...], "warnings": [...]}

Each is a zip with a list of its files and their checksums, as the Words' is, checked before anything is written.  What is
here already is kept and named, unless `replace`.

NOT IN THEM, AND SAID: anything of an online dictionary (its pages, its answers, and what was translated or reviewed of
them: that text stays on the computer that fetched it), anything made of a dictionary whose licence allows no altered
version, and a transcript or a review that could not be taken up again anywhere (its film or its book is gone).

A REVIEW OF A BOOK OR A VIDEO is filed by its folder's whole path, which another computer has not: it is carried by its
place on the shelf, and filed again where that book is there; the folder's request says the new place."""
import contextlib
import hashlib
import json
import os
import re
import shutil
import sys
import time
import uuid
import zipfile

import scratch
import storeguard
import storeswap
import wordsbackup
from wordsbackup import BackupError

FORMAT = "parseh-personal-backup/1"
MANIFEST = "parseh-personal-backup.json"
SAID = {"dictionary": "the translations and glosses of dictionary entries", "reviews": "the reviews by an AI assistant",
        "transcripts": "the transcripts waiting for a review", "drafts": "the drafts"}
CHUNK = 1 << 20


# ------------------------------------------------------------------ the zip
def _pack(part, files, notes, media=None, **about):
    """{name: bytes} and {name: path} in one zip."""
    import version
    wordsbackup.fits((len(b) for b in files.values()), "A backup of " + SAID[part])
    fd, path = scratch.mkstemp(prefix="parseh-%s-" % part, suffix=".zip")
    os.close(fd)
    try:
        listed = {}
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
            for name, src in sorted((media or {}).items()):
                h, n = hashlib.sha256(), 0
                with open(src, "rb") as f, zf.open(zipfile.ZipInfo(name), "w", force_zip64=True) as out:
                    for b in iter(lambda: f.read(CHUNK), b""):
                        h.update(b)
                        n += len(b)
                        out.write(b)
                listed[name] = {"sha256": h.hexdigest(), "size": n}
            for name, raw in sorted(files.items()):
                zf.writestr(name, raw)
            zf.writestr(MANIFEST, json.dumps(dict(
                about, format=FORMAT, part=part, software="Parseh", version=version.VERSION,
                exported=time.strftime("%Y-%m-%dT%H:%M:%S"), media=listed, notes=notes,
                files={n: {"sha256": wordsbackup._sha(b), "size": len(b)} for n, b in files.items()}),
                ensure_ascii=False, indent=1).encode("utf-8"))
    except BaseException:
        os.unlink(path)
        raise
    return path, "parseh-%s-backup-%s.zip" % (part, time.strftime("%Y%m%d-%H%M")), notes


@contextlib.contextmanager
def _open(source, part):
    """-> (the zip, its list, {name: bytes} of its small files, each held against its checksum)."""
    with wordsbackup.open_zip(source) as zf:
        man, listed, infos = wordsbackup.manifest_of(zf, MANIFEST, FORMAT, "a backup of " + SAID[part])
        if man.get("part") != part:
            raise BackupError("That zip is not a backup of %s." % SAID[part])
        yield zf, man, {n: wordsbackup.member(zf, infos, n, said) for n, said in sorted(listed.items())}


def _doc(raw):
    try:
        d = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        d = None
    if not isinstance(d, dict):
        raise BackupError("A file in that backup is not what such a file is: nothing was changed here.")
    return d


def _dump(d):
    return json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True).encode("utf-8")


def stays_here(entry):
    """Is this entry ("<dictionary>:<which>") one whose text, and what was made of it, never leaves this computer in a
    file: an online dictionary's, or one of a dictionary that allows no altered version?"""
    import owndict
    return entry.startswith("online.") or owndict.whole_only(entry.rpartition(":")[0])


def _n(k, one, many):
    return "%d %s" % (k, one if k == 1 else many)


# ------------------------------------------------------------------ what is kept with the dictionaries' entries
_ENTRY = re.compile(r"([a-z]{2,3}(?:-[a-z0-9]+)?)/([A-Za-z0-9._-]{1,120})\.json")
_KINDS = ("translation", "gloss")


def _dictionary():
    import dictdoor
    return os.path.dirname(dictdoor._kept_dir("x"))


def pack_dictionary():
    root, files, left = _dictionary(), {}, 0
    for code in sorted(os.listdir(root)) if os.path.isdir(root) else ():
        d = os.path.join(root, code)
        for n in sorted(os.listdir(d)) if os.path.isdir(d) and code != "online" else ():
            if not _ENTRY.fullmatch("%s/%s" % (code, n)) or not storeswap.safe("%s/%s" % (code, n)):
                continue
            with contextlib.suppress(OSError, ValueError, BackupError):
                with open(os.path.join(d, n), "rb") as fh:
                    raw = fh.read()
                doc = _doc(raw)
                if stays_here(str(doc.get("id") or "")):
                    left += 1
                elif any(doc.get(k) for k in _KINDS):
                    files["%s/%s" % (code, n)] = raw
    if not files:
        return None
    return _pack("dictionary", files, [
        "what was translated or glossed of %s stays on this computer: %s of an online dictionary, or of one whose licence "
        "allows no altered version" % (_n(left, "entry", "entries"), "it is" if left == 1 else "they are")] if left else [])


def restore_dictionary(path, replace=False):
    """An entry's texts are put together one by one: a text translated here keeps its translation, unless `replace`."""
    import dictdoor
    root, restored, kept, warnings, writes, seen = _dictionary(), [], [], [], {}, {}
    with _open(path, "dictionary") as (_zf, _man, files), dictdoor._LOCK:
        storeswap.ready(root)
        for name, raw in files.items():
            theirs = _doc(raw)
            if not _ENTRY.fullmatch(name) or not storeswap.safe(name) or stays_here(str(theirs.get("id") or "")):
                raise BackupError("“%s” is not something a backup of %s holds: nothing was changed here." % (name, SAID["dictionary"]))
            at = os.path.join(root, *name.split("/"))
            seen[name], mine = storeswap._read(at), dictdoor._load_kept(at)
            if mine is None and seen[name] is not None:         # here, and cannot be read: its bytes stay beside the backup's
                writes[name + storeguard.SUFFIX + time.strftime(storeguard.STAMP)] = seen[name]
                warnings.append("dictionary/%s could not be read here: what it was is kept beside it" % name)
            mine = mine or {}
            out, word = dict(theirs, **mine), str(theirs.get("headword") or name)
            for k in _KINDS:
                box = {}
                for side in (mine, theirs) if replace else (theirs, mine):       # the later one wins
                    for to, texts in (side.get(k) or {}).items() if isinstance(side.get(k), dict) else ():
                        if isinstance(texts, dict):
                            box.setdefault(to, {}).update(texts)
                if box:
                    out[k] = box
            if out != mine:
                writes[name] = _dump(out)
                restored.append(word)
            else:
                kept.append(word)
        storeswap.apply(root, writes, seen=seen)
    return {"restored": restored, "kept": kept, "warnings": warnings}


# ------------------------------------------------------------------ the reviews
_REVIEW = re.compile(r"[a-z]+-[A-Za-z0-9_-]{1,80}")


def _shelf(surface):
    """Where the things of a surface that is filed by a path are; None for one filed by a name that is the same everywhere."""
    if surface == "book":
        import books
        return books.BOOKS_DIR
    if surface == "video":
        import ytpages
        return str(ytpages.VIDEOS)
    return None


def _place(surface, where):
    """A book's or a video's folder as its place on the shelf, with /; None where it is not there."""
    root, real = os.path.realpath(_shelf(surface)), os.path.realpath(where)
    if not os.path.isdir(real) or not real.startswith(root + os.sep):
        return None
    return os.path.relpath(real, root).replace(os.sep, "/")


def _all_of(folder):
    """{name with /: bytes} of a review's folder."""
    out = {}
    for here, dirs, names in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for n in sorted(names):
            p = os.path.join(here, n)
            rel = os.path.relpath(p, folder).replace(os.sep, "/")
            if n.endswith(".tmp") or os.path.islink(p) or not storeswap.safe(rel):
                continue
            with open(p, "rb") as fh:
                out[rel] = fh.read()
    return out


def pack_reviews():
    import glossreview as R
    files, about, online, gone = {}, {}, 0, 0
    for name in sorted(os.listdir(R.STORE)) if os.path.isdir(R.STORE) else ():
        st = R._load(os.path.join(R.STORE, name, "state.json")) if _REVIEW.fullmatch(name) else None
        if not st or not (st.get("asked") or st.get("applied")) or not isinstance(st.get("where"), str):
            continue
        surface, where = st.get("surface"), st["where"]
        if surface == "entry" and (stays_here(R._entry_where(where)[2]) or stays_here("%s:" % (st.get("source") or ""))):
            online += 1
            continue
        if _shelf(surface):
            where = _place(surface, where)
            if where is None:
                gone += 1
                continue
        with contextlib.suppress(OSError):
            got = _all_of(os.path.join(R.STORE, name))
            files.update(("%s/%s" % (name, rel), b) for rel, b in got.items())
            about[name] = {"surface": surface, "where": where, "folder": os.path.join(R.STORE, name, "folder")}
    notes = []
    if online:
        notes.append("%s of an online dictionary’s entries stay%s on this computer" % (_n(online, "review", "reviews"), "s" if online == 1 else ""))
    if gone:
        notes.append("%s left out: the book or the video is not on the shelf any more" % _n(gone, "review was", "reviews were"))
    return _pack("reviews", files, notes, reviews=about) if files else None


def restore_reviews(path, replace=False):
    import glossreview as R
    restored, kept, warnings, writes, deletes, seen = [], [], [], {}, [], {}
    with _open(path, "reviews") as (_zf, man, files):
        storeswap.ready(R.STORE)
        if not all(storeswap.safe(n) for n in files):
            raise BackupError("A file of that backup of the reviews has a name that is no place in a folder: nothing was changed here.")
        about = man.get("reviews") if isinstance(man.get("reviews"), dict) else {}
        for name, x in sorted(about.items()):
            mine = {n[len(name) + 1:]: b for n, b in files.items() if n.startswith(name + "/")}
            if not _REVIEW.fullmatch(name) or not isinstance(x, dict) or not isinstance(x.get("where"), str) or "state.json" not in mine:
                raise BackupError("That backup’s list of reviews is not what Parseh writes: nothing was changed here.")
            surface, where, st = x.get("surface"), x["where"], _doc(mine["state.json"])
            if surface not in R.SURFACES or st.get("v") != R.STATE_V:
                warnings.append("a review of a kind this Parseh does not know was left out: a newer one made it")
                continue
            to, shelf = name, _shelf(surface)
            if shelf:
                parts = storeswap.safe(where)
                if parts is None:
                    raise BackupError("That backup’s list of reviews is not what Parseh writes: nothing was changed here.")
                folder = os.path.join(shelf, *parts)
                if not os.path.isdir(folder):
                    warnings.append("the review of “%s” was left out: the %s is not here" % (where, surface))
                    continue
                where = folder
            if surface != "entry":                       # (an entry's is named by its content, everywhere alike)
                to = R.name_of(surface, where)
            said = "%s (%s)" % (os.path.basename(x["where"]), surface) if surface != "entry" else str(st.get("word") or "an entry")
            home = os.path.join(R.STORE, to)
            here = _all_of(home)                         # (an empty folder is no review)
            if here and not replace:
                kept.append(said)
                continue
            deletes += ["%s/%s" % (to, rel) for rel in here if rel not in mine]
            seen.update(("%s/%s" % (to, rel), b) for rel, b in here.items())
            mine["state.json"] = json.dumps(dict(st, where=where), ensure_ascii=False, indent=1).encode("utf-8")
            old = x.get("folder")
            if isinstance(old, str) and old and "folder/REVIEW.md" in mine:
                mine["folder/REVIEW.md"] = mine["folder/REVIEW.md"].replace(old.encode("utf-8"), os.path.join(home, "folder").encode("utf-8"))
            writes.update(("%s/%s" % (to, rel), b) for rel, b in mine.items())
            restored.append(said)
        storeswap.apply(R.STORE, writes, deletes, seen)
    return {"restored": restored, "kept": kept, "warnings": warnings}


# ------------------------------------------------------------------ the transcripts that wait
def pack_transcripts():
    """Each with what it is heard from, as a video is packed with its film (lib/shelf.py): the film, or the sound recorded."""
    import asrpending
    import sttjobs
    files, media, lent, gone = {}, {}, 0, 0
    for p in sorted(asrpending.folder().glob("*.json")) if asrpending.folder().is_dir() else ():
        with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
            raw = p.read_bytes()
            record = asrpending.load(p.stem)
            job = record["job"]
            if record.get("for_job"):
                lent += 1
                continue
            if not sttjobs._review_source_current(job):
                gone += 1
                continue
            files[p.name] = raw
            if job["kind"] == "film":
                media["films/%s/%s" % (p.stem, os.path.basename(job["source"]["path"]))] = job["source"]["path"]
            elif asrpending.audio_path(p.stem).is_file():
                media["sound/%s.pcm" % p.stem] = str(asrpending.audio_path(p.stem))
    notes = []
    if lent:
        notes.append("%s made for another device %s with that device" % (_n(lent, "transcript", "transcripts"), "stays" if lent == 1 else "stay"))
    if gone:
        notes.append("%s left out: the film was moved or changed since, and its review cannot go on here either" % _n(gone, "transcript was", "transcripts were"))
    return _pack("transcripts", files, notes, media) if files else None


def _take_out(zf, man, name, dest):
    """One big member to the file `dest`, a piece at a time, held against its checksum."""
    said, h = (man.get("media") or {}).get(name) or {}, hashlib.sha256()
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = "%s.%s.tmp" % (dest, uuid.uuid4().hex[:8])
    try:
        with zf.open(name) as src, open(tmp, "wb") as out:
            os.chmod(tmp, 0o600)
            for b in iter(lambda: src.read(CHUNK), b""):
                h.update(b)
                out.write(b)
        if h.hexdigest() != said.get("sha256"):
            raise BackupError("“%s” in that backup is not what was put in it: the file is damaged." % name)
        os.replace(tmp, dest)
    finally:
        with contextlib.suppress(OSError):
            os.unlink(tmp)


def _hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(CHUNK), b""):
            h.update(b)
    return h.hexdigest()


def _film(zf, man, name, path):
    """Where the film of a transcript is on this computer: where it was, if that very film is there; else it is taken out of
    the backup into the place a film that was sent waits in, kept there while its transcript waits (filmkind._pinned)."""
    import filmkind
    said = man["media"][name]
    with contextlib.suppress(OSError):
        if os.path.isfile(path) and os.path.getsize(path) == said.get("size") and _hash(path) == said.get("sha256"):
            return path
    import ytpages
    folder = os.path.join(filmkind.staging(str(ytpages.VIDEOS)), uuid.uuid4().hex[:16])
    # (a film may be called "Act 1: the forest.mp4" where it comes from; on Windows a ":" would put it elsewhere)
    dest = os.path.join(folder, re.sub(r'[<>:"|?*\x00-\x1f]', "_", name.rpartition("/")[2]))
    try:
        _take_out(zf, man, name, dest)
        with open(os.path.join(folder, filmkind.WAITS), "w", encoding="utf-8") as fh:
            json.dump({"transcript": name.split("/")[1]}, fh)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return dest


def restore_transcripts(path, replace=False):
    import asrpending
    import bundle
    restored, kept, warnings = [], [], []
    with _open(path, "transcripts") as (zf, man, files):
        media = man.get("media") if isinstance(man.get("media"), dict) else {}
        docs = {}
        for name, raw in files.items():
            token, doc = name[:-len(".json")], _doc(raw)
            job = doc.get("job")
            try:
                ok = name.endswith(".json") and asrpending.TOKEN.fullmatch(token) and doc.get("format_version") == asrpending.FORMAT \
                    and job["id"] == token and job["kind"] in ("film", "youtube") and \
                    hashlib.sha256(job["text"].encode()).hexdigest() == job["review_evidence"]["source_sha256"]
                title = os.path.basename(job["source"]["path"]) if job["kind"] == "film" else job["source"]["id"]
                film = "films/%s/%s" % (token, title) if job["kind"] == "film" else ""
                ok = ok and (not film or (film in media and os.path.splitext(title)[1].lower() in bundle.MEDIA_EXTS and
                                          not title.startswith(".") and "\\" not in title))
            except (KeyError, TypeError, AttributeError):
                ok = False
            if not ok:
                raise BackupError("“%s” in that backup is not what such a file is: nothing was changed here." % name)
            docs[token] = (doc, str(title), film)
        home = asrpending.folder()
        home.mkdir(parents=True, exist_ok=True)
        os.chmod(home, 0o700)
        for token, (doc, title, film) in docs.items():
            at, sound, job = asrpending.path(token), "sound/%s.pcm" % token, doc["job"]
            live = getattr(sys.modules.get("sttjobs"), "JOBS", {})
            if at.is_file() and (not replace or token in live):
                kept.append(title)
                continue
            if not at.is_file() and len(list(home.glob("*.json"))) >= asrpending.RECORD_LIMIT:
                warnings.append("“%s” was left out: %d transcripts wait here already" % (title, asrpending.RECORD_LIMIT))
                continue
            try:
                if film:
                    job["source"]["path"] = _film(zf, man, film, job["source"]["path"])
                    st = os.stat(job["source"]["path"])
                    job["film"] = [st.st_size, st.st_mtime_ns, st.st_ino]
                elif sound in media:
                    held = sum(p.stat().st_size for p in home.glob("*.pcm") if p != asrpending.audio_path(token))
                    if held + int(media[sound].get("size") or 0) > asrpending.TOTAL_AUDIO_LIMIT:
                        raise BackupError("there is no room for its sound beside those that wait here")
                    _take_out(zf, man, sound, str(asrpending.audio_path(token)))
                # the transcript last: without it nothing of it is shown
                with asrpending.LOCK:
                    tmp = at.with_suffix(".json.tmp")
                    with tmp.open("w", encoding="utf-8") as fh:
                        os.chmod(tmp, 0o600)
                        json.dump(doc, fh, ensure_ascii=False)
                    os.replace(tmp, at)
                restored.append(title)
            except (OSError, KeyError, zipfile.BadZipFile, BackupError) as e:
                warnings.append("“%s” could not be put back (%s)" % (title, e))
    return {"restored": restored, "kept": kept, "warnings": warnings}


# ------------------------------------------------------------------ the drafts
def pack_drafts():
    import drafts
    rows = [dict(got, key=x["key"]) for x in drafts.keys() for got in [drafts.get(x["key"])] if got]
    return _pack("drafts", {"drafts.json": _dump({"drafts": rows})}, []) if rows else None


def restore_drafts(path, replace=False):
    """Put back as if just typed: one untouched for two months goes, and a backup may be older than that.  None of this
    device's is pushed out by them (drafts.MAX_DRAFTS)."""
    import drafts
    restored, kept, warnings = [], [], []
    with _open(path, "drafts") as (_zf, _man, files):
        rows = _doc(files.get("drafts.json") or b"").get("drafts")
        try:
            rows = sorted(((drafts.check_key(r["key"]), float(r.get("at") or 0), r["value"]) for r in rows), key=lambda r: r[1])
        except (KeyError, TypeError, ValueError):
            raise BackupError("The drafts in that backup are not what Parseh writes: nothing was changed here.")
    here = {x["key"] for x in drafts.keys()}
    room, over = drafts.MAX_DRAFTS - len(here), 0
    fresh = [r[0] for r in rows if r[0] not in here]
    drop = set(fresh[:max(0, len(fresh) - room)])           # the oldest, where there is no room for all
    for key, _at, value in rows:
        if key in here and not replace:
            kept.append(key)
        elif key in drop:
            over += 1
        else:
            try:
                drafts.put(key, value)
                restored.append(key)
            except ValueError as e:
                warnings.append("%s: %s" % (key, e))
    if over:
        warnings.append("%s left out: this device keeps %d at most" % (_n(over, "draft was", "drafts were"), drafts.MAX_DRAFTS))
    return {"restored": restored, "kept": kept, "warnings": warnings}


def recover(part, root):
    """At the server's start, of the two whose files go in together -> storeswap.Undone."""
    import dictdoor
    with dictdoor._LOCK if part == "dictionary" else contextlib.nullcontext():
        return storeswap.recover(root)


PARTS = ("dictionary", "reviews", "transcripts", "drafts")      # in the order they go back: after the texts and the shelves
PACK = {"dictionary": pack_dictionary, "reviews": pack_reviews, "transcripts": pack_transcripts, "drafts": pack_drafts}
RESTORE = {"dictionary": restore_dictionary, "reviews": restore_reviews, "transcripts": restore_transcripts, "drafts": restore_drafts}

