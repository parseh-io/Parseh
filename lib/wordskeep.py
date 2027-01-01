# SPDX-License-Identifier: GPL-3.0-or-later
"""THE WORDS DOOR'S FILES ON ITS PAGES (a0.8.11; docs/words-files.md): the card "Backup and export" and the page where
an export is chosen.  The files themselves: lib/wordsbackup.py (for oneself) and lib/wordsexport.py (for others).

ONE CARD, FOUR PLACES: an element <... data-wk> with TAGS in the page is all a page needs; lib/wordskeep.js fills it.
It stands on /words/, on a pair's page (data-wk-pair: its export is that pair's), in Settings -> Backups and in the
app's Settings -> Backups.

THE DOORS, under /words/api/ (serve.py hands them here before lib/wordspage.py):

    GET  backup                 the whole door in one zip (its day is kept: lib/backupdays.py)
    GET  file-state             what the card says: the size, the last backup, what was saved before one was put back,
                                the pairs with something to export
    GET  file-partners          the paired computers, and how many words each has newer than here: asked as the sheet of a
                                backup opens, before "Put back" can be pressed
    GET  file-saved?name        one of those saved copies
    POST file-look              the chosen file as the body: what it is and what each button would do; nothing is
                                changed.  Either kind of file is known for what it is, whichever button chose it
    POST file-look-saved        {name}: the same, of a saved copy
    POST file-do                {token, do: "add" | "put-back" | "take-in"}
    GET  export-list?code&gloss what one pair has for others
    POST export-make            {code, gloss, sentences, sets, words, meanings, said} -> {token, name}
    GET  export-file?token      the export made, as a download (the app saves it by its address: saveUrl)

    /words/<pair>/export        the page with the ticks

Any device let in may use them: they carry a person's own words as data, never anything Parseh runs."""
import contextlib
import os
import re
import secrets
import shutil
import threading
import time

import languages
import scratch
import storeswap
import wordsbackup
import wordsexport
import wordstore

HERE = os.path.dirname(os.path.realpath(__file__))
STATIC = {"/words/lib/wordskeep.js": ("wordskeep.js", "text/javascript; charset=utf-8"),
          "/words/lib/wordskeep.css": ("wordskeep.css", "text/css; charset=utf-8")}
GETS = ("backup", "file-state", "file-partners", "file-saved", "export-list", "export-file")
POSTS = ("file-look", "file-look-saved", "file-do", "export-make")
PAGE = re.compile(r"/words/([a-z0-9.-]+)/export/?")
TAGS = ('<link rel="stylesheet" href="/words/lib/wordskeep.css">\n'
        '<script src="/words/lib/wordskeep.js" defer></script>')
KEEP = 3600                     # a file looked at or made, and not used, is thrown away after an hour
HELD_MOST = 8
_HELD, _LOCK = {}, threading.Lock()
_LEFT_OUT = []                  # what the last backup made here could not hold, for the card: a download says nothing


def handles(path):
    return path in STATIC or bool(PAGE.fullmatch(path)) or \
        (path.startswith("/words/api/") and path[len("/words/api/"):] in GETS + POSTS)


def card(code="", gloss=""):
    """The card's place on a page; lib/wordskeep.js draws it."""
    return '<section class="wk-card" data-wk%s aria-label="Backup and export"></section>' % (
        ' data-wk-pair="%s"' % wordstore.pair_name(code, gloss) if code else "")


# ------------------------------------------------------------------ files waiting for the next press
def _hold(path, **more):
    token = secrets.token_hex(16)
    with _LOCK:
        now = time.time()
        old = sorted(_HELD, key=lambda t: _HELD[t]["at"])
        for t in [t for t in old if now - _HELD[t]["at"] > KEEP] + old[:max(0, len(old) - HELD_MOST + 1)]:
            x = _HELD.pop(t, None)
            if x:
                with contextlib.suppress(OSError):
                    os.unlink(x["path"])
        _HELD[token] = dict(more, path=path, at=now)
    return token


def _held(token, kinds):
    with _LOCK:
        x = _HELD.get(str(token or ""))
    if x is None or x["kind"] not in kinds or not os.path.isfile(x["path"]):
        raise wordsbackup.BackupError("That file is no longer held here (an hour has passed, or Parseh started again): "
                                      "choose it again.")
    return x


def _drop(token):
    with _LOCK:
        x = _HELD.pop(str(token or ""), None)
    if x:
        with contextlib.suppress(OSError):
            os.unlink(x["path"])


# ------------------------------------------------------------------ what is said
def _pair_said(pair):
    """{"pair", "code", "gloss", "name", "gloss_name"}; a language this Parseh has not is said by its code."""
    code, _s, gloss = pair.rpartition("-")
    if wordstore.pair_ok(pair):
        return {"pair": pair, "code": code, "gloss": gloss, "name": languages.get(code).name,
                "gloss_name": languages.get(gloss).name}
    return {"pair": pair, "code": code, "gloss": gloss, "name": code, "gloss_name": gloss}


def _partners():
    import wordlist
    return [str(p.get("name") or "another device") for p in wordlist._partners() or ()]


def newer():
    """Each paired computer, and how many words were learned there and have not come here (asked now, nothing exchanged)."""
    import syncrules
    return {"ok": True, "partners": [{"name": str(p["name"]), "asked": p["asked"],
                                      "words": len({u.partition("/")[0] + "/" + wordsbackup._base("schedule/%s.json" % u.partition("/")[2])
                                                    for u in p["newer"]})} for p in syncrules.newer_there("wordprog:")]}


def state():
    import backupdays
    pairs = [dict(_pair_said(p)) for p in wordsbackup.pairs_here() if wordstore.pair_ok(p) and _has_own(p)]
    return {"ok": True, "size": wordsbackup.size(), "present": wordsbackup.present(),
            "day": backupdays.view().get("words"), "saved": wordsbackup.saved(), "pairs": pairs,
            "left_out": list(_LEFT_OUT), "stuck": storeswap.left(wordstore.WORDS_DIR)}


def _has_own(pair):
    """Could this pair have something for others?  Its files' names say it; a correction and a word added by hand are read."""
    d = os.path.join(wordstore.WORDS_DIR, pair)
    have, _other = wordsbackup._files(pair)
    if any(wordsbackup.store_of(r) in ("sentences", "sets") for r in have):
        return True
    if any(wordsbackup.corrected(x) for x in wordsexport._fixes(d).values()):
        return True
    with wordstore._lock(d):
        return any(isinstance(s.get("added"), dict) for s in wordstore._schedules(d).values())


def _look(path, name):
    """What a file is and what may be done with it; the file is held under the answer's token."""
    with wordsbackup.open_zip(path) as zf:
        names = set(zf.namelist())
    if wordsexport.MANIFEST in names and wordsbackup.MANIFEST not in names:
        kind, plan = "export", wordsexport.plan(wordsexport.read(path))
    elif wordsbackup.MANIFEST not in names and "parseh-everything.json" in names:
        raise wordsbackup.BackupError("That is a backup of everything. Load it in Settings → Backups: your Words are "
                                      "a part of it.")
    else:
        kind, plan = "backup", wordsbackup.plan(wordsbackup.read(path))
        for row in plan["pairs"]:
            row.update(_pair_said(row["pair"]))
        plan["only_here"] = [dict(_pair_said(p), studied=len(wordsbackup._learned(wordsbackup._here(p)))) for p in plan["only_here"]]
    return {"ok": True, "kind": kind, "name": os.path.basename(str(name or "")) or "the file", "plan": plan,
            "size": os.path.getsize(path), "partners": _partners(), "token": _hold(path, kind=kind)}


# ------------------------------------------------------------------ answering
def route(h, method, path):
    import wordspage as W
    try:
        return _route(h, method, path, W)
    except W.PageError as e:
        if path.startswith("/words/api/"):
            return h.send_json({"ok": False, "error": str(e)}, e.status)
        return h._not_found(str(e)) if e.status == 404 else h.send_json({"ok": False, "error": str(e)}, e.status)
    except (wordsbackup.BackupError, wordstore.WordsError) as e:
        return h.send_json({"ok": False, "error": str(e)}, 400)
    except storeswap.Stuck as e:
        return h.send_json({"ok": False, "stuck": e.left, "error": str(e)}, 500)
    except OSError as e:
        what = e.filename2 or e.filename
        return h.send_json({"ok": False, "error": "%s could not be written (%s): nothing was changed."
                                                  % (os.path.basename(str(what)) if what else "The file", e.strerror or e)}, 500)


def _send(h, made):
    path, name = made[:2]
    try:
        return h.send_file(path, download_name=name)
    finally:
        with contextlib.suppress(OSError):
            os.unlink(path)


def _route(h, method, path, W):
    if path in STATIC:
        if method != "GET":
            return h._method_not_allowed()
        name, ctype = STATIC[path]
        with open(os.path.join(HERE, name), "rb") as fh:
            return h.send_bytes(fh.read(), ctype)
    m = PAGE.fullmatch(path)
    if m:
        if method != "GET":
            return h._method_not_allowed()
        return h.send_html(page(*W.parse_pair(m.group(1)), W))
    what = path[len("/words/api/"):]
    if method != ("GET" if what in GETS else "POST"):
        return h._method_not_allowed()
    if what in GETS:
        q = W._q(h)
        if what == "backup":
            made = wordsbackup.pack()
            if made is None:
                return h.send_json({"ok": False, "error": "There is nothing to back up yet: no word studied, no set and "
                                                          "no sentence of yours."}, 404)
            _LEFT_OUT[:] = made[2]
            return _send(h, made)
        if what == "file-partners":
            return h.send_json(newer())
        if what == "file-state":
            return h.send_json(state())
        if what == "file-saved":
            return h.send_file(wordsbackup.saved_path(q.get("name")), download_name=q.get("name"))
        if what == "export-list":
            return h.send_json(dict(wordsexport.survey(*W.pair_of(q)), ok=True))
        x = _held(q.get("token"), ("made",))
        return h.send_file(x["path"], download_name=x["name"])        # kept: a save stopped half way is asked again
    if what == "file-look":
        fd, tmp = scratch.mkstemp(prefix="parseh-words-look-", suffix=".zip")
        os.close(fd)
        try:
            if h._spool:
                shutil.copyfile(h._spool, tmp)
            elif h._raw:
                with open(tmp, "wb") as fh:
                    fh.write(h._raw)
            else:
                raise wordsbackup.BackupError("Nothing came: choose a file.")
            return h.send_json(_look(tmp, W._q(h).get("name")))
        except BaseException:
            _forget(tmp)
            raise
    try:
        body = h._json_body()
    except ValueError as e:
        raise W.PageError("the request is not JSON: %s" % e)
    if what == "file-look-saved":
        src = wordsbackup.saved_path(body.get("name"))
        fd, tmp = scratch.mkstemp(prefix="parseh-words-look-", suffix=".zip")
        os.close(fd)
        try:
            shutil.copyfile(src, tmp)
            return h.send_json(_look(tmp, body.get("name")))
        except BaseException:
            _forget(tmp)
            raise
    if what == "export-make":
        code, gloss = W.pair_of(body)
        made, name, notes = wordsexport.pack(code, gloss, body)
        return h.send_json({"ok": True, "token": _hold(made, kind="made", name=name), "name": name, "notes": notes,
                            "size": os.path.getsize(made)})
    do = body.get("do")
    if do == "take-in":
        x = _held(body.get("token"), ("export",))
        out = {"ok": True, "add": wordsexport.take_in(wordsexport.read(x["path"]))}
    elif do in ("add", "put-back"):
        x = _held(body.get("token"), ("backup",))
        got = wordsbackup.read(x["path"])
        out = dict(wordsbackup.add(got) if do == "add" else wordsbackup.put_back(got), ok=True)
    else:
        raise W.PageError("do is one of add, put-back, take-in")
    _drop(body.get("token"))
    return h.send_json(out)


def _forget(path):
    """A file that came and was refused; one that is held stays."""
    with _LOCK:
        if any(x["path"] == path for x in _HELD.values()):
            return
    with contextlib.suppress(OSError):
        os.unlink(path)


def page(code, gloss, W):
    """/words/<pair>/export: what goes in the file, each thing with its tick; lib/wordskeep.js draws them."""
    L, G = languages.get(code), languages.get(gloss)
    title = "Export for others"
    body = """<p class="wd-back-line"><a class="wd-back" href="%(back)s">&larr; %(name)s</a></p>
<h1 class="idx">%(name)s &middot; %(title)s</h1>
<p class="wd-line">A file for another person who uses Parseh, of %(name)s glossed in %(gname)s. It never holds how far you
have learned a word, a date of study, or the name of a book or a video of yours.</p>
<div class="wk-export" data-wk-export data-code="%(key)s" data-gloss="%(gloss)s" data-lang="%(lcode)s" data-dir="%(dir)s"
 data-gloss-lang="%(gcode)s" data-gloss-dir="%(gdir)s"><p class="wk-said" role="status">Loading&hellip;</p></div>
<noscript><p class="sub">This page is drawn by a script, and this browser is not running it.</p></noscript>""" % {
        "back": W.esc(W.pair_url(code, gloss)), "name": W.esc(L.name), "title": title, "gname": W.esc(G.name),
        "key": W.esc(L.key), "gloss": W.esc(G.code), "lcode": W.esc(L.code), "dir": W.esc(L.dir),
        "gcode": W.esc(G.code), "gdir": W.esc(G.dir)}
    return W._shell("%s · %s" % (title, L.name), "words", body, script=False, attrs=' data-page="words-export"',
                    extra=TAGS)
