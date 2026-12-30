# SPDX-License-Identifier: GPL-3.0-or-later
"""ADDING, ON THE DEVICE: the add flows' server side (a0.7.1, lane 3B; docs/app-ui.md, "Every add flow (3B)").

App mode only (lib/appmode.py): with it off, none of the pages and none of the doors below exists, and Parseh is
a0.7.0 exactly.  The pages are lib/addflow/<kind>.html on lib/addflow.js and the device kit (lib/devkit.js).

* A FILE FROM THE DEVICE IS COPIED IN, then looked at, then installed by its token.  `receive` streams the body of
  POST /__add/file?name=<file> into <where()>/<token>.part and renames it only when the last byte is in (a file half
  copied in is thrown away: the page says "choose it again").  `look(token, want)` says what it is -- a book or a
  video bundle, a shelf backup, a deck, a backup of decks, of the studio's library, of the settings or of
  everything, a zip of documents -- with what the person needs to choose (the title, the language, the recording,
  what is already here), WITHOUT unpacking or writing anything.  `install(token, how, choice)` then starts the work
  in a thread and answers a task id at once.

  WHY WHERE() IS BESIDE THE DRAFTS: a waiting copy belongs with the flow's draft that holds its token, and every
  harness that serves already points lib/drafts.py's STORE into its own tree -- so no new store reaches the
  owner's config/.  Nothing here syncs (config/adding/ is no unit of lib/syncunits.py) and nothing is served
  (config/ never is).  A waiting copy nobody came back to goes after KEEP_DAYS.

* LONG WORK SURVIVES A KILL.  Every task is registered in /__activity (lib/activity.py, a stage per step) and
  written as a small record by lib/tasks.py (config/tasks/; a0.7.4 wrote them under where()/tasks/).  The work
  installs into a staging folder and moves into place at its end (lib/bundle.py, lib/shelf.py, the decks and the
  studio already do), so a task the server was stopped in has either put its thing on the shelf or nothing:
  `task()` of a task no thread is running any more says which, by whether what it was to make is there (and newer
  than the task) -- "It did not finish; nothing was added".  A book stopped while its reader was made is on the shelf and
  its reader is made at the next start (lib/readerpass.py, owed): until then its task is still running (a0.8.8).

* KEEP BOTH (the owner's decision 3, 2026-11-25): a book already on the shelf may be added beside it as a book of
  its own -- a new id (<slug>-2, -3 ...), its title marked "(2)" until renamed, its own reading position and its
  own sync unit (a unit is its path, lib/syncunits.py), never merged.

What the server must do around the work (the reader made in process, the library page written, the notes brought
up to names) is serve.py's: it hands those in as HOOKS.
"""

import contextlib
import json
import os
import re
import secrets
import shutil
import time
import zipfile

import activity
import appmode
import background
import drafts
import readerpass
import tasks

KEEP_DAYS = 7
PIECE = 1 << 20
TOKEN = re.compile(r"^[0-9a-f]{20}$")
TASK = re.compile(r"^[0-9a-f]{16}$")

# the five pages: address -> the fragment under lib/addflow/ (docs/app-ui.md, the table of addresses)
PAGES = {
    "/m/books/add/": ("book", "Add a book"),
    "/m/books/add/recording/": ("recording", "Attach the recording"),
    "/m/videos/add/": ("video", "Add a video"),
    "/m/docs/add/": ("doc", "Add a document"),
    "/m/decks/add/": ("deck", "Add exercises"),
}

# serve.py's own work, handed in at import: reader(abs_dir) -> {ok, error}; library() -> {ok}; notes(abs_dir);
# studio: the studio's module (its store and its decks)
HOOKS = {}

def where():
    return os.path.join(os.path.dirname(os.path.abspath(drafts.STORE)), "adding")


def _root():
    # the toolbox's root as the server has it (serve.ROOT, which a harness points into its tree), never
    # bundle.ROOT: bundle's defaults are bound when it is imported
    r = HOOKS.get("root")
    if r:
        return r()
    import bundle
    return bundle.ROOT


def _safe_name(raw):
    name = re.sub(r"[\x00-\x1f/\\]", "", os.path.basename(raw or "")).strip()
    return name[:120] or "file"


def _paths(token):
    if not TOKEN.match(token or ""):
        raise ValueError("no such file")
    d = where()
    return os.path.join(d, token + ".bin"), os.path.join(d, token + ".json")


def sweep(now=None):
    """Waiting copies, half copies and task records older than KEEP_DAYS go."""
    now = now or time.time()
    d = where()
    for sub in (d, os.path.join(d, "tasks")):
        try:
            names = os.listdir(sub)
        except OSError:
            continue
        for n in names:
            p = os.path.join(sub, n)
            try:
                if os.path.isfile(p) and now - os.path.getmtime(p) > KEEP_DAYS * 86400:
                    os.unlink(p)
            except OSError:
                pass
    tasks.sweep(now)


# ------------------------------------------------------------------------------------------------ copied in
def receive(h, n):
    """POST /__add/file?name=<file>: the body, n bytes, into a waiting copy -> (status, answer)."""
    name = _safe_name((h.query.get("name") or [""])[0])
    if n <= 0:
        return 400, {"ok": False, "error": "that file is empty: nothing was copied in"}
    d = where()
    os.makedirs(d, exist_ok=True)
    sweep()
    free = shutil.disk_usage(d).free
    if n > free - (64 << 20):
        return 507, {"ok": False, "error": "this device has %d MB free and %s needs %d MB"
                     % (free >> 20, name, (n >> 20) + 1)}
    token = secrets.token_hex(10)
    final, meta = _paths(token)
    part = os.path.join(d, token + ".part")
    got = 0
    try:
        with open(part, "wb") as f:
            while got < n:
                chunk = h.rfile.read(min(PIECE, n - got))
                if not chunk:
                    break
                f.write(chunk)
                got += len(chunk)
                activity.progress(getattr(h, "_act", None), done=got)
        if got != n:
            raise IOError("%s did not finish copying in (%d of %d bytes); choose it again" % (name, got, n))
        os.replace(part, final)
        with open(meta, "w", encoding="utf-8") as f:
            json.dump({"name": name, "bytes": n, "at": time.time()}, f)
    except Exception:
        for p in (part, final, meta):
            try:
                os.unlink(p)
            except OSError:
                pass
        raise
    return 200, {"ok": True, "token": token, "name": name, "bytes": n}


def held(token):
    """What is waiting under a token -> {state: in|gone, name, bytes}."""
    try:
        final, meta = _paths(token)
        with open(meta, encoding="utf-8") as f:
            m = json.load(f)
        if os.path.isfile(final):
            return dict(m, state="in", token=token)
    except (ValueError, OSError):
        pass
    return {"state": "gone", "token": token}


def drop(token):
    try:
        for p in _paths(token):
            try:
                os.unlink(p)
            except OSError:
                pass
        return True
    except ValueError:
        return False


# ------------------------------------------------------------------------------------------------ looked at
def _mb(n):
    return "%.1f MB" % (n / 1048576.0) if n >= 104858 else "%d KB" % max(1, n // 1024)


def _json_in(z, name):
    try:
        return json.loads(z.read(name).decode("utf-8-sig"))
    except Exception:                                            # noqa: BLE001 -- a fact we cannot read
        return None


def _shortest(names, base):
    hits = [n for n in names if n == base or n.endswith("/" + base)]
    return min(hits, key=len) if hits else None


AT_PAR = re.compile(r"^%\s*@par\s+\S+\s+([0-9.]+)\s+([0-9.]+)")


def _last_time(texts):
    last = 0.0
    for t in texts:
        for line in t.split("\n"):
            m = AT_PAR.match(line.strip())
            if m:
                try:
                    last = max(last, float(m.group(2)))
                except ValueError:
                    pass
    return last


def _book_facts(z, names, prefix):
    meta = _json_in(z, prefix + "book.json") or {}
    texs = [n for n in names if n.startswith(prefix) and n.endswith(".tex") and "/" not in n[len(prefix):]
            and os.path.basename(n) not in ("main.tex", "frankdraft.tex")]
    texts = []
    for n in texs:
        try:
            texts.append(z.read(n).decode("utf-8", "replace"))
        except Exception:                                        # noqa: BLE001
            pass
    audio = meta.get("audio") if isinstance(meta.get("audio"), str) else ""
    return {"title": meta.get("title_latin") or meta.get("title") or "", "title_native": meta.get("title") or "",
            "chapters": len(texs), "audio_file": os.path.basename(audio) if audio else "",
            "last_time": round(_last_time(texts), 2)}


def _title_here(kind, rel):
    p = os.path.join(_root(), rel, "book.json" if kind == "book" else "video.json")
    try:
        with open(p, encoding="utf-8") as f:
            m = json.load(f)
        return m.get("title_latin") or m.get("title") or os.path.basename(rel)
    except (OSError, ValueError):
        return os.path.basename(rel)


def _lang_name(code):
    try:
        import languages
        L = languages.LANGS.get(code)
        if L:
            return L.name
        return languages.gloss(code).name
    except Exception:                                            # noqa: BLE001
        return code or ""


def look(token, want=""):
    """What a waiting copy is -> a description (never writes).  `want` is the flow asking (book|video|doc|deck):
    `fits` says whether it is that flow's, `goes` where it goes otherwise."""
    h = held(token)
    if h["state"] != "in":
        return {"ok": False, "kind": "gone", "error": "that file is not here any more: choose it again"}
    path = _paths(token)[0]
    out = {"ok": True, "token": token, "name": h["name"], "bytes": h["bytes"], "size": _mb(h["bytes"])}
    if not zipfile.is_zipfile(path):
        if h["name"].lower().endswith((".md", ".markdown", ".txt")):
            out.update(kind="md")
        else:
            out.update(ok=False, kind="unknown", error="%s is not a zip; a book, a video, a deck or a backup "
                       "comes as a .zip" % h["name"])
        return _fit(out, want)
    import bundle
    import shelf
    try:
        with zipfile.ZipFile(path) as z:
            names = [i.filename for i in z.infolist() if not i.is_dir()]
            S = set(names)
            if bundle.MANIFEST in S:
                try:
                    what = bundle.inspect(path, root=_root())
                except bundle.BundleError as e:
                    out.update(ok=False, kind="bundle", error=str(e))
                    return _fit(out, want)
                kind = what["kind"]
                prefix = ""
                marker = "book.json" if kind == "book" else "video.json"
                hit = _shortest(names, marker)
                if hit:
                    prefix = hit[:-len(marker)]
                out.update(kind=kind, slug=what["name"], language=what["language"],
                           language_name=_lang_name(what["language"]), gloss=what["gloss"],
                           gloss_name=_lang_name(what["gloss"]), audio=what["audio"],
                           problems=what["problems"], at=what["at"], dir=what["dir"])
                if kind == "book":
                    out.update(_book_facts(z, names, prefix))
                else:
                    vm = _json_in(z, hit) if hit else {}
                    vm = vm or {}
                    out.update(title=vm.get("title") or what["name"], title_native=vm.get("title_native") or "",
                               channel=vm.get("channel") or "", duration=vm.get("duration") or "",
                               film=what["audio"] == "full")
                if what["at"]:
                    out["title_here"] = _title_here(kind, what["at"])
                    out["elsewhere"] = what["at"] != what["dir"]
                if what["problems"]:
                    out["ok"] = False
                    out["error"] = what["problems"][0]
            elif shelf.MANIFEST in S:
                doc = _json_in(z, shelf.MANIFEST) or {}
                kind = doc.get("kind") if doc.get("kind") in ("book", "video") else "book"
                inner = [n for n in names if n != shelf.MANIFEST]
                here = 0
                titles = []
                for n in inner:
                    try:
                        with z.open(n) as raw, zipfile.ZipFile(raw) as iz:
                            man = _json_in(iz, bundle.MANIFEST) or {}
                    except Exception:                            # noqa: BLE001
                        continue
                    nm = man.get("slug") or man.get("id") or man.get("name") or ""
                    titles.append(nm)
                    if isinstance(nm, str) and nm and bundle._already(kind, nm, _root()):
                        here += 1
                out.update(kind="shelf", of=kind, count=len(inner), here=here, items=titles[:50])
            else:
                st = HOOKS.get("studio")
                decks = st.deckroutes.decks if st else None
                if decks and decks.MANIFEST in S:
                    man = _json_in(z, decks.MANIFEST) or {}
                    deck = man.get("deck") if isinstance(man.get("deck"), dict) else {}
                    lang = str(deck.get("lang") or "")
                    exs = [n for n in names if n.startswith("items/") and n.endswith(".json")]
                    media = [n for n in names if re.search(r"\.(png|jpe?g|gif|webp|svg|mp3|m4a|ogg|opus|wav|webm)$",
                                                           n, re.I)]
                    found = None
                    try:
                        import languages
                        L = languages.LANGS.get(lang)
                        if L and isinstance(deck.get("id"), str):
                            found = decks._find_deck(decks.DIR / L.folder, deck["id"])
                    except Exception:                            # noqa: BLE001
                        found = None
                    out.update(kind="deck", title=deck.get("name") or "", language=lang,
                               language_name=_lang_name(lang), exercises=len(exs) or man.get("count") or 0,
                               media=len(media), scheduling=man.get("scheduling") is True,
                               title_here=found[1].get("name") if found else "", at=bool(found))
                elif decks and decks.SHELF_MANIFEST in S:
                    doc = _json_in(z, decks.SHELF_MANIFEST) or {}
                    inner = [n for n in names if n != decks.SHELF_MANIFEST]
                    out.update(kind="decks-backup", count=len(inner))
                elif "parseh-everything.json" in S:
                    out.update(kind="everything")
                elif "parseh-config.json" in S:
                    out.update(kind="settings")
                else:
                    lib = _library_facts(names)
                    if lib:
                        out.update(kind="library", **lib)
                    elif [n for n in names if n.lower().endswith(".md")]:
                        out.update(kind="docs-zip", count=len([n for n in names if n.lower().endswith(".md")]))
                    else:
                        out.update(ok=False, kind="unknown", error="Parseh does not know this zip: it is no "
                                   "book, video, deck or backup Parseh made")
    except zipfile.BadZipFile:
        out.update(ok=False, kind="unknown", error="that zip is damaged and cannot be read")
    return _fit(out, want)


def _library_facts(names):
    try:
        import languages
    except ImportError:
        return None
    ids = set()
    for n in names:
        parts = n.split("/")
        if len(parts) >= 3 and parts[-1] == "meta.json" and languages.by_folder(parts[-3]) is not None:
            ids.add(parts[-2])
    if not ids:
        return None
    here = 0
    st = HOOKS.get("studio")
    try:
        have = {e["id"] for e in st.store._named_docs()} if st else set()
        here = len(ids & have)
    except Exception:                                            # noqa: BLE001
        pass
    return {"count": len(ids), "here": here}


# which flow each kind is added in, and what it is called to a person
GOES = {
    "book": ("book", "/m/books/add/", "a book"),
    "shelf": ("book", "/m/books/add/", "a backup of a shelf"),
    "video": ("video", "/m/videos/add/", "a video"),
    "deck": ("deck", "/m/decks/add/", "a deck of exercises"),
    "decks-backup": ("deck", "/m/decks/add/", "a backup of the exercises"),
    "library": ("doc", "/m/docs/add/", "a backup of the studio's documents"),
    "docs-zip": ("doc", "/m/docs/add/", "documents"),
    "md": ("doc", "/m/docs/add/", "a document"),
    "everything": ("settings", "/m/settings/", "a backup of everything"),
    "settings": ("settings", "/m/settings/", "a backup of the settings"),
}


def _fit(out, want):
    g = GOES.get(out.get("kind"))
    if out.get("kind") == "shelf" and out.get("of") == "video":
        g = ("video", "/m/videos/add/", "a backup of the videos")
    out["called"] = g[2] if g else "a file"
    out["fits"] = bool(g) and (not want or g[0] == want)
    if g and not out["fits"]:
        out["goes"] = g[1]
    return out


# ------------------------------------------------------------------------------------------------ the work
# The tasks are lib/tasks.py's (a0.7.5, P0): records in config/tasks/, beside the drafts as this folder is.  A
# record a0.7.4 left in where()/tasks/ is still read (_old), and goes with the sweep.
STOPPED = "It did not finish; nothing was added."
UNKNOWN = "It is not known whether it was added: look on your shelf before you start it again."


def _old():
    return os.path.join(where(), "tasks")


def _token_sha(token):
    import hashlib
    return hashlib.sha256(("parseh-add:" + (token or "")).encode()).hexdigest()[:32]


def _start(kind, label, work, expect=None, token=None, **more):
    # the token itself stays in memory (`_token`); its hash is written with the record, so a finished add asked
    # again by its token after a restart is still answered with that work (a0.7.5 P4.7)
    return tasks.start(kind, label, work, expect=expect, label=label, _token=token,
                       token_sha=_token_sha(token) if token else None, **more)


def task(tid):
    """A task's state -> {state: running|done|failed, done, total, line, result|error}, or None."""
    if not TASK.match(tid or ""):
        return None
    t = tasks.get(tid, root=_root(), also=(_old(),))
    if t and t.get("state") == "stopped":
        # the server was stopped while it ran, and its thing is not on the shelf: said as the pages know it.  A record
        # that does not name the thing (an older Parseh's) cannot say so; nor can one of a deck to be replaced, where one
        # is there in either case and doing it again does no harm (a0.8.8)
        unsure = t.get("kind") in ("book", "deck") and not t.get("expect") and not t.get("replaces")
        line = UNKNOWN if unsure else "It did not finish." if t.get("replaces") else STOPPED
        t.update(state="failed", line=line, error=line, stopped=True, unsure=unsure)
    r = t.get("result") if t else None
    if isinstance(r, dict) and r.get("recovered") and t.get("kind") in ("book", "video", "deck"):
        full = os.path.join(_root(), t["expect"])
        t["result"] = dict(_landed(t["kind"], full, t.get("copy")), recovered=True)
        if t["kind"] == "book" and readerpass.owed(full):
            t.update(state="running", line="Making the reader", done=0, total=0)
            del t["result"]
    return t


def _landed(kind, full, copy=None):
    """What a finished add says of the thing it made, read from the shelf: a server stopped after the thing had landed
    has no answer of the work to give (a0.8.8).  `copy` = [n, slug] of a "Keep both": stopped before the copy was
    given its name, it is given it here."""
    name = os.path.basename(full)
    if kind == "deck":
        from pathlib import Path
        decks = HOOKS["studio"].deckroutes.decks
        meta = decks._read_deck(Path(full))
        deck = decks._installed_summary(Path(full), meta, 0) if meta else {}
        return {"kind": kind, "deck": deck, "imported": (deck.get("counts") or {}).get("total")}
    rel = os.path.relpath(full, _root()).replace(os.sep, "/")
    if kind == "video":
        with open(os.path.join(full, "video.json"), encoding="utf-8") as f:
            return {"kind": kind, "dir": rel, "name": name, "href": "/youtube/v/%s/" % name, "title": json.load(f).get("title") or name}
    with open(os.path.join(full, "book.json"), encoding="utf-8") as f:
        meta = json.load(f)
    if copy and meta.get("slug") != copy[1]:
        _mark_title(full, *copy)
        return _landed(kind, full)
    made = os.path.isfile(os.path.join(full, "reader", "index.html"))
    audio = meta["audio"] if isinstance(meta.get("audio"), str) else ""
    here = bool(audio) and os.path.isfile(os.path.join(full, audio))
    return {"kind": kind, "dir": rel, "name": name, "book": rel.split("/", 1)[1], "href": "/" + rel + "/reader/",
            "title": meta.get("title_latin") or meta.get("title") or name,
            "reader": {"ok": True} if made else {"ok": False, "error": readerpass.why_none(full)},
            "audio": "linked" if audio and not here else "", "audio_file": os.path.basename(audio), "audio_here": here}


def _free_slug(kind, name):
    import bundle
    for n in range(2, 1000):
        cand = "%s-%d" % (name, n)
        if not bundle._already(kind, cand, _root()):
            return cand, n
    raise ValueError("no free name for a second copy of %s" % name)


def _deck_place(decks, d, mode):
    """Where decks.import_zip will put a deck that has no place yet; None for one that is replaced, whose folder is there
    whether the work ended or not."""
    if mode == "replace":
        return None
    import languages
    try:
        name = decks._clean_name(d.get("title"))
        if d.get("at"):
            name = name[:decks.MAX_NAME - 7] + " (copy)"
        parent = decks.DIR / languages.LANGS[d["language"]].folder
        return str(parent / decks._free_slug(parent, decks.slugify(name)))
    except (KeyError, decks.DeckError):
        return None                                      # (the import refuses it, in its own words)


def _mark_title(book_dir, n, slug):
    p = os.path.join(book_dir, "book.json")
    with open(p, encoding="utf-8") as f:
        meta = json.load(f)
    for k in ("title", "title_latin", "title_en"):
        if isinstance(meta.get(k), str) and meta[k].strip():
            meta[k] = "%s (%d)" % (meta[k].strip(), n)
    meta["slug"] = slug
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    os.replace(tmp, p)


def _hook(name, *a):
    fn = HOOKS.get(name)
    return fn(*a) if fn else None


def install(token, choice="", scheduling=True):
    """Start adding what a waiting copy holds -> {"task": id} or {"skipped": True}.  `choice` answers a thing
    already here: replace | both | skip (a book: all three; a video and a deck the two of today, a deck's "both"
    being its import's "copy"; a backup: replace | keep)."""
    # a0.7.3's fault, mended in a0.7.4: the add page opened again while its file was still being added asked
    # again, and each ask unpacked it once more.  One file is added once: an ask for a file whose work is still
    # running is answered with that work.
    # a0.7.5 (point 6): nor is one whose work has FINISHED -- its file is gone with it, and the page opened again with
    # an older draft asked once more and was refused ("that file is not here any more"); it is answered with that
    # finished work, "finished": true, and the page shows the add as over
    going = [t for t in tasks.each() if t.get("_token") == token and t.get("state") in ("running", "done")]
    if token and not going and TOKEN.match(token):
        # after a restart the memory is empty: the record on disk keeps the token's hash
        going = [t for t in tasks.find(token_sha=_token_sha(token)) if t.get("state") in ("running", "done")]
    if token and going:
        t = sorted(going, key=lambda t: t.get("state") != "running")[0]
        return {"task": t["id"], "finished": True} if t["state"] == "done" else {"task": t["id"]}
    d = look(token)
    if not d.get("ok"):
        raise ValueError(d.get("error") or "that file cannot be added")
    if choice == "skip":
        drop(token)
        return {"skipped": True}
    path = _paths(token)[0]
    kind = d["kind"]
    import bundle
    if kind in ("book", "video"):
        title = d.get("title") or d["slug"]
        # the copy's own place is chosen before the work starts, so that its record names it: a server stopped after the
        # copy had landed finds it there (a0.8.8; until then "nothing was added", and a third copy when asked again)
        copy = None
        if d.get("at") and choice == "both" and kind == "book":
            slug, n = _free_slug(kind, d["slug"])
            copy = [n, slug]

        def work(say):
            say("Unpacking")
            if d.get("at") and choice == "both":
                if kind != "book":
                    raise ValueError("a video already here is replaced or not added")
                r = bundle.install(path, root=_root(), as_name=copy[1], mark=readerpass.owe)
                _mark_title(os.path.join(_root(), r["dir"]), *copy)
            else:
                r = bundle.install(path, replace=bool(d.get("at")) and choice == "replace", root=_root(), mark=readerpass.owe)
            full = os.path.join(_root(), r["dir"])
            _hook("notes", full)
            out = {"kind": kind, "dir": r["dir"], "name": r["name"], "audio": r["audio"], "notes": r["notes"]}
            if kind == "book":
                say("Making the reader")
                rd = _hook("reader", full) or {"ok": False, "error": "no reader maker"}
                readerpass.paid(full, None if rd.get("ok") else rd.get("error") or "it could not be made")
                out["reader"] = rd
                out["href"] = "/" + r["dir"].replace(os.sep, "/") + "/reader/"
                try:
                    with open(os.path.join(full, "book.json"), encoding="utf-8") as f:
                        bm = json.load(f)
                    out["title"] = bm.get("title_latin") or bm.get("title") or r["name"]
                    out["audio_file"] = os.path.basename(bm["audio"]) if isinstance(bm.get("audio"), str) else ""
                    out["audio_here"] = bool(out["audio_file"]) and os.path.isfile(os.path.join(full, bm["audio"]))
                except (OSError, ValueError, KeyError):
                    out["title"] = r["name"]
                out["book"] = r["dir"].replace(os.sep, "/").split("/", 1)[1]
            else:
                out["href"] = "/youtube/v/%s/" % r["name"]
                out["title"] = title
            drop(token)
            return out
        expect = d.get("dir")
        if copy and expect:
            expect = os.path.join(os.path.dirname(expect), copy[1])
        return {"task": _start(kind, "Adding " + title, work, expect=expect, token=token, copy=copy)}
    if kind == "shelf":
        import shelf

        def work(say):
            say("Putting the %ss back" % d["of"])
            r = shelf.restore(d["of"], path, replace=choice == "replace", root=_root(), mark=readerpass.owe)
            dirs = r.pop("dirs", [])
            for n, x in enumerate(dirs, 1):
                background.breathe()
                full = os.path.join(_root(), x)
                _hook("notes", full)
                if d["of"] == "book":
                    # a backup carries no reader either: each book's is made here, in process (1C)
                    say("Making the readers: %d of %d" % (n, len(dirs)), n, len(dirs))
                    rd = _hook("reader", full) or {}
                    readerpass.paid(full, None if rd.get("ok") else rd.get("error") or "it could not be made")
            drop(token)
            return dict(r, kind="shelf", of=d["of"])
        return {"task": _start("shelf", "Restoring %d %ss" % (d["count"], d["of"]), work, token=token)}
    st = HOOKS.get("studio")
    if kind == "deck":
        decks = st.deckroutes.decks
        mode = "new" if not d.get("at") else {"replace": "replace", "both": "copy"}.get(choice, "new")

        def work(say):
            say("Adding the exercises")
            r = decks.import_zip(path, scheduling=bool(scheduling), mode=mode)
            drop(token)
            return dict(r, kind="deck")
        return {"task": _start("deck", "Adding the deck " + (d.get("title") or ""), work, expect=_deck_place(decks, d, mode), token=token,
                               replaces=mode == "replace")}
    if kind == "decks-backup":
        decks = st.deckroutes.decks

        def work(say):
            say("Putting the decks back")
            r = decks.restore_zip(path, replace=choice == "replace")
            drop(token)
            return dict(r, kind="decks-backup")
        return {"task": _start("decks-backup", "Restoring the exercises", work, token=token)}
    if kind == "library":
        store = st.store

        def work(say):
            say("Putting the documents back")
            r = store.import_library(path, replace=choice == "replace")
            drop(token)
            return dict(r, kind="library")
        return {"task": _start("library", "Restoring the studio's documents", work, token=token)}
    raise ValueError("%s is added another way" % d.get("called", "this"))


# ------------------------------------------------------------------------------------------------ a linked book
def book_facts(book):
    """/__add/book?book=<folder>/<slug>: what the recording page needs -> the file the book expects, how far its
    times go, whether a recording is already there."""
    import books as booklib
    if not re.match(r"^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)?$", book or "") or ".." in book:
        raise ValueError("no such book")
    d = os.path.join(_root(), "books", book)
    if not os.path.isfile(os.path.join(d, "book.json")):
        raise ValueError("no such book")
    b = booklib.Book(d)
    meta = b.meta
    audio = meta.get("audio") if isinstance(meta.get("audio"), str) else ""
    texts = []
    for fn in sorted(os.listdir(d)):
        if fn.endswith(".tex") and fn not in ("main.tex", "frankdraft.tex"):
            try:
                with open(os.path.join(d, fn), encoding="utf-8") as f:
                    texts.append(f.read())
            except OSError:
                pass
    return {"ok": True, "book": book, "title": meta.get("title_latin") or meta.get("title") or book,
            "audio_file": os.path.basename(audio) if audio else "",
            "audio_here": bool(audio) and os.path.isfile(os.path.join(d, audio)),
            "last_time": round(_last_time(texts), 2),
            "reader": "/books/%s/reader/" % book,
            "door": "/books/%s/__narration/audio" % book}


def video_here(vid):
    """/__add/video?video=<id>: whether a video is on the shelf, and since when its files are these (seconds) -- what the
    add page opened again after a kill asks (a0.8.8): a video there before the add began is not what the add made."""
    if not re.match(r"^[A-Za-z0-9_-]{1,80}$", vid or ""):
        raise ValueError("no such video")
    import bundle
    d = bundle._already("video", vid, _root())
    return {"ok": True, "here": bool(d), "at": os.path.getmtime(os.path.join(d, "video.json")) if d else 0}


# ------------------------------------------------------------------------------------------------ small facts
def languages_list():
    """/__add/languages: what a page's language choices are drawn from (the registry, config's additions too)."""
    import languages
    out = []
    for code in languages.CODES:
        L = languages.LANGS[code]
        out.append({"code": code, "name": L.name,
                    "varieties": [{"key": v["key"], "name": v.get("name") or v["key"]}
                                  for v in (getattr(L, "varieties", None) or [])]})
    gl = []
    for code in languages.GLOSS_CODES:
        try:
            gl.append({"code": code, "name": languages.gloss(code).name})
        except KeyError:
            pass
    here, gloss_here = _languages_here()
    # a0.7.3 (P2.2): the language of the video added last, the add page's default after the person's preference
    last = ""
    with contextlib.suppress(Exception):
        import vidlang
        last = vidlang.last_language()
    return {"ok": True, "languages": out, "gloss": gl, "here": here, "gloss_here": gloss_here, "last_video": last}


def _languages_here():
    """review lane G (E3): the languages on this device's shelves, so a page lists them first -- what its books,
    videos and documents are in (`here`), and what its videos and documents are glossed or written in
    (`gloss_here`).  Read from the folders and each thing's small json; nothing is written."""
    import languages
    here, gloss = set(), set()

    def walk(top, meta):
        with contextlib.suppress(OSError):
            for folder in os.listdir(top):
                L = languages.by_folder(folder)
                if L is None or not os.path.isdir(os.path.join(top, folder)):
                    continue
                for slug in os.listdir(os.path.join(top, folder)):
                    m = os.path.join(top, folder, slug, meta)
                    if not os.path.isfile(m):
                        continue
                    here.add(L.code)
                    with contextlib.suppress(Exception):
                        with open(m, encoding="utf-8") as fh:
                            g = json.load(fh).get("gloss")
                        if isinstance(g, str) and g:
                            gloss.add(g)
    walk(os.path.join(_root(), "books"), "book.json")
    vids = os.path.join(_root(), "youtube", "videos")
    with contextlib.suppress(Exception):
        import ytpages
        vids = ytpages.VIDEOS
    walk(vids, "video.json")
    st = HOOKS.get("studio")
    with contextlib.suppress(Exception):
        for d in st.store.list_docs():
            if d.get("target"):
                here.add(d["target"])
            if d.get("lang"):
                gloss.add(d["lang"])
    return sorted(here), sorted(gloss)


def exercises_of(doc_id):
    """/__add/exercises?doc=<id>: a document's exercises in render order, as the deck flow lists them: each one's
    ordinal (what the deck's copy door takes), its type, a line of its text, and why it cannot be copied."""
    st = HOOKS.get("studio")
    if not st or not re.match(r"^[a-z0-9\-]+$", doc_id or ""):
        raise ValueError("no such document")
    try:
        meta, markdown = st.store.get(doc_id)
    except (KeyError, FileNotFoundError):
        raise ValueError("no such document")
    decks = st.deckroutes.decks
    fm, blocks = decks.exercise_blocks(markdown)
    out = []
    for n, b in enumerate(blocks, 1):
        src = re.sub(r"^:::.*$|^[\w-]+:\s*", "", b.get("source") or "", flags=re.M)
        line = re.sub(r"\s+", " ", re.sub(r"\{tl\}|[\[\]{}*_`]", "", src)).strip()
        out.append({"ordinal": n, "subtype": b.get("subtype") or "",
                    "text": line[:140], "errors": list(b.get("errors") or [])})
    return {"ok": True, "doc": doc_id, "title": meta.get("title") or "", "updated": meta.get("updated"),
            "target": fm.get("target") or meta.get("target") or "", "exercises": out}


# ------------------------------------------------------------------------------------------------ the pages
HERE = os.path.dirname(os.path.realpath(__file__))


def page(path):
    """The add page at `path` (one of PAGES), or None."""
    if not appmode.on() or path not in PAGES:
        return None
    kind, title = PAGES[path]
    return page_of(kind, title)


def page_of(kind, title):
    import html as _h
    import mobile
    with open(os.path.join(HERE, "addflow", kind + ".html"), encoding="utf-8") as f:
        body = f.read()
    return """<!doctype html>
<html lang="en" data-mode="mobile"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>%(title)s &mdash; %(app)s</title>
%(head)s
<link rel="stylesheet" href="/lib/parseh.css">
<link rel="stylesheet" href="/lib/langs.css">
<link rel="stylesheet" href="/lib/mobile.css">
<link rel="stylesheet" href="/lib/addflow.css">
<script src="/lib/parseh.js"></script>
<script src="/lib/roundtrip.js"></script>
<script src="/lib/addflow.js"></script>
</head><body class="m-page af-page" data-mobile-page data-add="%(kind)s">
<script>AddFlow.bar(%(jtitle)s)</script>
%(body)s
</body></html>
""" % {"title": _h.escape(title), "app": mobile.APP_NAME, "head": mobile.app_head(), "kind": kind, "body": body,
       # the top bar is the kit's app bar (the review's lane C): drawn by the first script, before the page's own
       "jtitle": json.dumps(title).replace("<", "\\u003c")}
