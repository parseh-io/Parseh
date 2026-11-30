# SPDX-License-Identifier: GPL-3.0-or-later
"""A video's language, changed afterwards (a0.7.3, P2.4; the owner's point 9).

A Persian video was filed under English and no page could move it.  This is
the one door that does, from the computer (the video info sheet) and from a
device (the player's gear): choose the language, see what will happen
(plan), confirm (change).

WHAT A CHANGE DOES.  A video's language is two things that must agree: the
folder it is filed under, youtube/videos/<language folder>/<id>/, and
video.json's "language".  The folder is renamed to the new language's (its
notes, its film and everything else inside go with it: one rename on one
disk), video.json says the new language, and what was COMPUTED for the old
language is taken away:
  * the variety (a dialect of the old language, video.json "variety");
  * the word lines (each chunk's "words": the old language's word division,
    lib/words.py's proposals or the model's), proposed again for the new
    language where it divides its text into words and the analyzers are here;
  * the shelves' counts and the language lists are read from the folders
    (ytpages' cache is keyed by the path), so nothing is left to refresh; the
    flags to review later (lib/later.py) say the new language.
The transcript, the timings, the glosses, the notes, the film and the word
times are kept as they are.  A video's address is its id alone
(/youtube/v/<id>/), so every link to it still works.

AND SYNC.  The video's unit is `video:<folder>/<id>` (docs/sync.md): its id
changes with the folder.  Recorded as two unrelated changes -- one thing
deleted, another made -- every partner would be asked whether to delete the
old one and would take the new one whole.  So the change is recorded as a
MOVE (synclog.moved): the old id's tombstone says where it went, and a
partner that held it unchanged renames its own folder when it syncs
(syncexchange._carry_moves), takes only the files that differ (video.json,
annotations.json) and shows the video under its new heading, with nothing
sent twice and no question asked.

Refused, in words: the same language; a video of that id already filed under
the new language; the video open in an editor (the transcript's), which sync
would not write either (lib/synclock.py).
"""
import contextlib
import json
import os
import sys
import time

LIB = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(os.path.dirname(LIB))
TOOLBOX_LIB = os.path.join(ROOT, "lib")
for _p in (LIB, TOOLBOX_LIB):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import annwrite                 # noqa: E402
import check_annotations as CA  # noqa: E402
import languages                # noqa: E402
import pathlock                 # noqa: E402
import scriptguess              # noqa: E402
import synclock                 # noqa: E402
import synclog                  # noqa: E402
import syncunits                # noqa: E402


class Refused(Exception):
    """A change that cannot be made, in words a person reads."""


def _meta(vdir):
    with open(os.path.join(vdir, "video.json"), encoding="utf-8") as fh:
        meta = json.load(fh)
    if not isinstance(meta, dict):
        raise Refused("its video.json is not a video's")
    return meta


def _ann(vdir):
    try:
        return annwrite.read(vdir)
    except (OSError, ValueError):
        return None


def text_of(vdir, ann=None):
    """The video's own text: its captions as the annotations hold them, else transcript.txt."""
    ann = ann if ann is not None else _ann(vdir)
    if ann:
        out = []
        for sg in ann.get("segments") or []:
            if not isinstance(sg, dict):
                continue
            t = sg.get("text")
            if not isinstance(t, str) or not t:
                t = " ".join(c.get("fa") or "" for c in sg.get("chunks") or [] if isinstance(c, dict))
            out.append(t)
        if out:
            return "\n".join(out)
    try:
        with open(os.path.join(vdir, "transcript.txt"), encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def _ids(vdir, to):
    folder = os.path.basename(os.path.dirname(os.path.normpath(vdir)))
    vid = os.path.basename(os.path.normpath(vdir))
    shelf = os.path.dirname(os.path.dirname(os.path.normpath(vdir)))
    return (folder, vid, "video:%s/%s" % (folder, vid),
            ("video:%s/%s" % (to.folder, vid)) if to else None,
            os.path.join(shelf, to.folder, vid) if to else None)


def _notes(vdir, folder, vid):
    """[(old note id, the inner path under the video's folder)] of the notes kept inside the video."""
    out = []
    for u in syncunits._notes(vdir, "video/%s/%s" % (folder, vid)):
        out.append((u.id, os.path.relpath(u.where, vdir)))
    return out


def _words(ann):
    return sum(1 for sg in (ann or {}).get("segments") or [] if isinstance(sg, dict)
               for c in sg.get("chunks") or [] if isinstance(c, dict) and "words" in c)


def plan(vdir, code=""):
    """What changing the video's language to `code` would do -> {"ok", "video", "title", "from": {code, name,
    folder}, "languages": [{code, name}], and with a code: "to", "lines" [sentences], "warn" (its text does not
    look like that language), "refused" (why it cannot be done)}."""
    meta = _meta(vdir)
    cur = languages.get_or_default(CA.lang_code(meta.get("language")))
    folder, vid, old_uid, _n, _d = _ids(vdir, None)
    out = {"ok": True, "video": vid,
           "title": meta.get("title_native") or meta.get("title_fa") or meta.get("title") or vid,
           "from": {"code": cur.code, "name": cur.name, "folder": folder},
           "languages": [{"code": c, "name": languages.LANGS[c].name} for c in languages.CODES]}
    if not code:
        return out
    try:
        to = languages.get(code)
    except KeyError:
        out["refused"] = "%r is not a language Parseh teaches." % code
        return out
    folder, vid, old_uid, new_uid, dest = _ids(vdir, to)
    out["to"] = {"code": to.code, "name": to.name, "folder": to.folder}
    if to.code == cur.code and folder == to.folder:
        out["refused"] = "It is in %s already." % to.name
        return out
    if os.path.exists(dest):
        out["refused"] = ("Another copy of this video is already filed under %s (videos/%s/%s/): "
                          "it cannot be moved over it." % (to.name, to.folder, vid))
        return out
    open_in = synclock.editing(old_uid)
    if open_in:
        out["refused"] = ("It is open in %s: close it there first." % ", ".join(sorted(set(
            h or "an editor" for h in open_in))))
        return out
    ann = _ann(vdir)
    lines = ["It moves from the %s videos to the %s videos." % (cur.name, to.name),
             "Its transcript, timings, glosses%s are kept as they are." % (
                 ", notes and film" if _film(meta, vdir) else " and notes")]
    if meta.get("variety"):
        name = cur.variety_name_of(meta.get("variety")) or meta.get("variety")
        lines.append("Its variety (%s) is a variety of %s, and is taken away." % (name, cur.name))
    n = _words(ann)
    if n:
        lines.append("The word divisions of %d chunk%s were made for %s and are taken away%s." % (
            n, "" if n == 1 else "s", cur.name,
            "; new ones are proposed for %s where they can be" % to.name if to.words else ""))
    lines.append("Other devices that sync with this one move it too at their next sync.")
    out["lines"] = lines
    guess = scriptguess.check(text_of(vdir, ann), to.code)
    if guess:
        out["warn"] = "Its text looks like %s, not %s." % (guess["looks_name"], to.name)
        out["looks"] = guess["looks"]
    return out


def _film(meta, vdir):
    try:
        return any(n.startswith("media.") for n in os.listdir(vdir))
    except OSError:
        return False


def _rewrite(dest, cur, to):
    """video.json and annotations.json at the new place: the new language, and nothing computed for the old one
    -> (word lines taken away, word lines proposed)."""
    p = os.path.join(dest, "video.json")
    meta = _meta(dest)
    meta["language"] = to.code
    meta.pop("variety", None)
    tmp = pathlock.tmp(p)
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(tmp, p)
    ann = _ann(dest)
    if not ann:
        return 0, 0
    cleared = 0
    for sg in ann.get("segments") or []:
        for c in (sg.get("chunks") or []) if isinstance(sg, dict) else []:
            if isinstance(c, dict) and "words" in c:
                del c["words"]
                cleared += 1
    proposed = 0
    if to.words:
        try:
            import ytpages
            parts = [sg for sg in ann.get("segments") or [] if isinstance(sg, dict) and sg.get("chunks")]
            _problems, proposed = ytpages._answer_words(parts, to)
        except Exception as e:              # noqa: BLE001 -- words are a help, never what stops the change
            print("!! the word lines of %s could not be proposed: %s" % (dest, e), flush=True)
    if cleared or proposed:
        annwrite.write(dest, ann)
    return cleared, proposed


def change(vdir, code):
    """Change the video's language to `code` -> {"ok", "id", "from", "to", "dir", "cleared", "proposed"};
    Refused in words when it cannot be done (plan's "refused")."""
    p = plan(vdir, code)
    if p.get("refused"):
        raise Refused(p["refused"])
    cur, to = languages.get(p["from"]["code"]), languages.get(code)
    folder, vid, old_uid, new_uid, dest = _ids(vdir, to)
    notes = _notes(vdir, folder, vid)
    olds, news = "note:video/%s/%s/" % (folder, vid), "note:video/%s/%s/" % (to.folder, vid)
    try:
        with contextlib.ExitStack() as held:
            for one in [old_uid, new_uid] + [n for n, _i in notes] + [news + n[len(olds):] for n, _i in notes]:
                held.enter_context(synclock.sync_write(one))
            if os.path.exists(dest):
                raise Refused("Another copy of this video is already filed under %s." % to.name)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            os.rename(vdir, dest)
            try:
                cleared, proposed = _rewrite(dest, cur, to)
            except BaseException:
                os.rename(dest, vdir)          # as it was: a half change is no change
                raise
            pairs = [(old_uid, syncunits.unit(new_uid, dest))]
            pairs += [(n, syncunits.unit(news + n[len(olds):], os.path.join(dest, inner))) for n, inner in notes]
            try:
                synclog.moved(pairs)
                import syncexchange
                syncexchange.rename_owner(old_uid, new_uid)
            except Exception as e:             # noqa: BLE001 -- the shelf is right; the scan records it anyway
                print("!! sync: the move of %s could not be recorded as one: %s" % (old_uid, e), flush=True)
    except synclock.Busy as e:
        raise Refused("It is open in %s, or being synced: try again in a moment." % (
            e.by if isinstance(e.by, str) else ", ".join(e.by)))
    _later(vid, to.code)
    return {"ok": True, "id": vid, "from": cur.code, "to": to.code, "to_name": to.name,
            "dir": "%s/%s" % (to.folder, vid), "cleared": cleared, "proposed": proposed}


def _later(vid, code):
    """The flags to review later of this video say its new language (they are grouped by it on /later/)."""
    try:
        import later
        ops = [{"op": "add", "record": dict(e, lang=code, at=time.time())}
               for e in later.all_of(vid) if e.get("kind") == "video" and e.get("lang") != code]
        if ops:
            later.apply_ops(ops)
    except Exception as e:                     # noqa: BLE001 -- a flag's word is not worth a refusal
        print("!! the flags of %s could not be told its language: %s" % (vid, e), flush=True)


def last_language(videos=None):
    """The language of the video added last (by video.json's "added"), or "" -- the device's add page's second
    choice of default, after the person's language preference."""
    try:
        import ytpages
        vs = ytpages.list_videos()
    except Exception:                          # noqa: BLE001
        return ""

    def when(m):                               # "added" is a day: the file's time orders one day's videos
        try:
            t = os.path.getmtime(os.path.join(ytpages.VIDEOS, *m["_dir"].split("/"), "video.json"))
        except (OSError, KeyError):
            t = 0
        return (m.get("added") or "", t)
    return max(vs, key=when).get("_lang", "") if vs else ""
