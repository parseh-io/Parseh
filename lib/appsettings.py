# SPDX-License-Identifier: GPL-3.0-or-later
"""SETTINGS IN THE APP (a0.7.1, lane 3A; docs/app-ui.md "Settings (3A)", agreed with the owner 2026-11-25).

`/m/settings/` and `/m/settings/<section>/`: one mobile page, a section per subject, in the app mode ONLY (with it
off the page and its API answer 404, and the hub draws no door to it).  The page is drawn here; its script is
lib/appsettings.js and its look lib/appsettings.css, both on the device kit (lib/devkit.js).

WHAT IT DOES ITSELF, AND WHAT IT ASKS THE COMPUTER'S DOORS FOR.  Every section works through the routes the
computer's Settings pages already use (the devices', the backups', the reading help's, the pictograms', the prompts',
/__prefs), so there is one way to pair, to back up, to get a dictionary.  What this module adds is what a device
needs and a computer never asked for:

  * the state of the whole device in one answer (`summary`): the list's lines, and the hub door's two tags;
  * the backup reminder of decision 5 (`reminder`): amber once something MADE ON THIS DEVICE is newer than the last
    backup of its shelf and that backup is over 14 days old (or there is none);
  * the size of each backup BEFORE it is packed (`backup_sizes`): the sum of the files' sizes, quick;
  * the room left on the device's disk (`free`), the bridge's fallback for ParsehApp.freeSpace() -- and ONLY that:
    the page asks the bridge (lib/appbridge.js freeSpace), so a device shows one "free" number (review H1);
  * a backup brought IN as a file: `look` (what it is, its size, what it holds, kept under a token) and then `load`
    (a task on the server, so its progress is found again after the background or a kill of the page);
  * the levels' names per language, with their defaults (`levels`), and the fault report as text (`fault`).

The room each kind takes (`holds`) is the place 4A fills with the choices of what comes from a partner.
"""
import contextlib
import html
import json
import os
import shutil
import sqlite3
import sys
import threading
import time
import uuid
import zipfile
from pathlib import Path

LIB = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(LIB)
if LIB not in sys.path:
    sys.path.insert(0, LIB)

import appmode                                              # noqa: E402

NO_BACKUP = "No backup yet of what you made here"

PAGE = "/m/settings/"
API = "/m/settings/api/"
# the sections, in the order the list shows them (docs/app-ui.md "The page"): what syncs and what could be lost
# first, what is set once last.  The id is the section's address: /m/settings/<id>/
# review lane I (the owner's decision 9, 2026-11-27): Devices is "Your computers", Jobs is "Work sent to a computer";
# the ids (the addresses) stay
SECTIONS = (("devices", "Your computers"), ("jobs", "Work sent to a computer"), ("holds", "What this device holds"),
            ("backups", "Backups"),
            ("reading", "Reading help"), ("languages", "Languages and look"), ("prompts", "Your prompts"),
            ("about", "About"))
SECTION_IDS = tuple(s for s, _ in SECTIONS)
REMIND_AFTER = 14 * 86400          # decision 5
# the backups a device takes, each: its key in lib/backupdays.py, its name, the address it downloads from, and the
# shelf folders (lib/syncunits.py SHELVES) its size is the sum of
BACKUPS = (("everything", "Everything", "/settings/api/backups/everything",
            ("books", "videos", "library", "exercises", "anki", "clips", "words", "texts")),
           ("settings", "Your settings", "/settings/api/backups/settings", ()),
           ("book", "Books", "/books/__backup", ("books",)),
           ("video", "Videos", "/youtube/api/backup", ("videos",)),
           ("studio", "Studio documents", "/studio/api/export", ("library",)),
           ("decks", "Exercise decks", "/exercises/api/backup", ("exercises",)))
# THE WORDS HAVE THEIR OWN CARD there (a0.8.11, lib/wordskeep.js: putting a backup of them back is two buttons, not a
# Load with a switch); their sets and sentences are in the reminder below like what the other shelves hold.  A text has
# no backup but the one of everything.
# which backup holds a unit of each kind made here (lib/syncunits.py KINDS -> lib/backupdays.py SHELVES); what is
# not here (a reading place, the progress of an exercise, a flag) is not "made" in the reminder's sense
MADE = {"book": "book", "video": "video", "doc": "studio", "deck": "decks", "item": "decks", "deckfile": "decks",
        "prompt": "settings", "language": "settings", "latextheme": "settings", "wordset": "words", "wordsent": "words",
        "text": "everything"}
KEEP_LOOKED = 3600                 # a backup looked at and not loaded is thrown away after an hour


def esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


# ------------------------------------------------------------------------------------------------ sizes
def _tree_size(folder):
    total = 0
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        for n in filenames:
            try:
                total += os.path.getsize(os.path.join(dirpath, n))
            except OSError:
                pass
    return total


def _shelves():
    try:
        import syncunits
        return dict(syncunits.SHELVES)
    except Exception:                                   # noqa: BLE001
        return {}


def _config_size():
    try:
        import syncunits
        files = syncunits.config_files()
    except Exception:                                   # noqa: BLE001
        files = {}
    total = 0
    for p in files.values():
        try:
            total += os.path.getsize(p)
        except OSError:
            pass
    return total


def backup_sizes():
    """{backup key: bytes} -- the size of each backup before it is packed: the sum of its files' sizes.  A zip is
    a little smaller than this (most of a shelf is recordings and films, stored as they are), so it is said
    "about"."""
    shelves = _shelves()
    sizes = {k: _tree_size(v) for k, v in shelves.items() if v and os.path.isdir(v) and k != "words"}
    import wordsbackup
    sizes["words"] = wordsbackup.size()          # the person's files; not the copies kept of what was there before
    cfg = _config_size()
    out = {}
    for key, _name, _url, parts in BACKUPS:
        out[key] = sum(sizes.get(p, 0) for p in parts) + (cfg if key in ("everything", "settings") else 0)
    return out


def free():
    """Bytes free on the disk Parseh's folder is on; None when it cannot be asked."""
    try:
        return int(shutil.disk_usage(ROOT).free)
    except OSError:
        return None


def holds():
    """What Parseh takes on this device, per kind and in all, and what is free (4A adds the choices)."""
    shelves = _shelves()
    kinds = (("books", "Books"), ("videos", "Videos"), ("library", "Studio documents"), ("exercises", "Exercise decks"))
    rows = [{"kind": k, "name": n, "bytes": _tree_size(shelves[k]) if k in shelves and os.path.isdir(shelves[k]) else 0}
            for k, n in kinds]
    try:
        import lookuppage
        reading = int(lookuppage.view().get("kept") or 0)
    except Exception:                                   # noqa: BLE001
        reading = 0
    rows.append({"kind": "reading", "name": "Reading help", "bytes": reading})
    return {"rows": rows, "total": sum(r["bytes"] for r in rows), "free": free()}


# ------------------------------------------------------------------------------------------------ the reminder
def _made_since():
    """{backup key: seconds} -- when something of each was last made or changed ON THIS DEVICE (sync's log: a
    change written by this install, not one adopted from a partner)."""
    try:
        import synclog
        import syncid
        # The hub reads committed history while the initial inventory and TLS
        # key may still be starting. Never create an empty log for a reminder.
        path = Path(synclog.home(), synclog.DB_NAME)
        if not path.is_file():
            return {}
        initial = synclog.initial_inventory()
        # A newly created database can already exist on disk while SQLite
        # still holds its schema lock. The pending reminder refreshes later.
        wait = 0 if initial is not None and not initial.done() else 5
        db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=wait)
        with contextlib.closing(db):
            if db.execute("SELECT 1 FROM changes LIMIT 1").fetchone() is None:
                return {}
            me = syncid.install_id()
            got = db.execute(
                "SELECT unit, MAX(at) FROM changes WHERE install=? AND op != 'delete' GROUP BY unit",
                (me,)).fetchall()
    except Exception:                                   # noqa: BLE001 -- no log: nothing to remind of
        return {}
    out = {}
    for unit, at in got:
        shelf = MADE.get(str(unit).split(":", 1)[0])
        if shelf and at:
            out[shelf] = max(out.get(shelf, 0), float(at))
    return out


def reminder(now=None, made=None, days=None):
    """Decision 5: {"warn": bool, "said": words, "shelves": [keys], "last": seconds or None}.  Amber once something
    made here is newer than the last backup of its shelf (the backup of everything counts for every shelf) and that
    backup is over 14 days old, or was never taken."""
    import backupdays
    now = time.time() if now is None else now
    made = _made_since() if made is None else made
    days = backupdays.days() if days is None else days
    late, lasts = [], []
    for shelf, at in sorted(made.items()):
        last = days.get(shelf)
        if last and at <= last:
            continue
        if last and now - last <= REMIND_AFTER:
            continue
        late.append(shelf)
        lasts.append(last)
    if not late:
        every = days.get("everything")
        return {"warn": False, "shelves": [], "last": every,
                "said": ("Last backup of everything %s" % backupdays.said(every, now)) if every else ""}
    oldest = None if any(v is None for v in lasts) else min(lasts)
    said = (NO_BACKUP if oldest is None
            else "Last backup %s" % backupdays.said(oldest, now))
    return {"warn": True, "shelves": late, "last": oldest, "said": said}


# ------------------------------------------------------------------------------------------------ the summary
def _partners():
    try:
        import syncpeer
        return [p for p in syncpeer.partners() if not p.get("removed_you")]
    except Exception:                                   # noqa: BLE001
        return []


def _ago(at, now):
    if not at:
        return ""
    s = max(0, now - float(at))
    if s < 90:
        return "just now"
    if s < 3600:
        return "%d min ago" % round(s / 60)
    if s < 86400 * 2:
        return "%d h ago" % round(s / 3600)
    return "%d days ago" % round(s / 86400)


def sync_line(now=None):
    """One line of the sync's state: "Desk computer · synced 4 min ago", "Desk computer cannot be reached",
    "" with no partner."""
    now = time.time() if now is None else now
    ps = _partners()
    if not ps:
        return ""
    try:
        import syncexchange
        st = syncexchange.status().get("partners", {})
    except Exception:                                   # noqa: BLE001
        st = {}
    p = ps[0]
    name = p.get("name") if len(ps) == 1 else "%d computers" % len(ps)
    def num(v):
        return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0
    # the exchange's last whole sync (syncpeer's own last_ok is the ADDRESS that last answered, not a time)
    last = max([num((st.get(q["id"]) or {}).get("last_ok")) for q in ps] or [0])
    if any(q.get("reachable") is False for q in ps) and not last:
        return "%s cannot be reached" % name
    if (st.get(p["id"]) or {}).get("state") == "running":
        return "%s · syncing now" % name
    return "%s · synced %s" % (name, _ago(last, now)) if last else "%s · not synced yet" % name


# how long the summary waits for the start's walk of the shelves before it answers with what the log already holds
# (a0.7.3: it waited for the whole walk, 1.8 s on an emulator with an empty shelf and 2.1 s for 500 things on a
# slower processor, and the hub's backup tag and every line of Settings waited with it)
WALK_WAIT = 0.25


def summary(now=None, wait=None):
    """The device in one answer: the list's line for each section, and the hub door's tags.  Never held by the
    start's walk of the shelves: while it runs, the backup line is what the log knew before it and the answer says
    `pending: true` -- the page asks again, and the walk's result comes in that later answer."""
    now = time.time() if now is None else now
    import concurrent.futures
    import settingspage
    import synclog
    initial = synclog.initial_inventory()
    pending = False
    if initial is not None and not initial.done():
        try:
            initial.result(timeout=WALK_WAIT if wait is None else wait)
        except (TimeoutError, concurrent.futures.TimeoutError):     # one and the same from Python 3.11
            pending = True
        except Exception:                           # use the changes the log already knows
            pass
    rem = reminder(now)
    ps = _partners()
    send = False
    try:
        import syncjobs
        send = bool(syncjobs.switches().get("send"))
    except Exception:                                   # noqa: BLE001
        pass
    # the last whole sync with each computer (a time, true whenever it is read) and this device's name: what a page
    # drawn from the last launch's summary (lib/lastknown.py) says before this launch's sync has said anything.
    # With no partner there is nothing to read, and the exchange's database is not opened for it (as sync_line):
    # opening it the first time took 1-4 s on a spinning disk, and the summary answers at once (a0.7.3)
    st = {}
    if ps:
        try:
            import syncexchange
            st = syncexchange.status().get("partners", {})
        except Exception:                               # noqa: BLE001
            st = {}
    try:
        import syncid
        me = syncid.identity().get("name") or ""
    except Exception:                                   # noqa: BLE001
        me = ""

    # (a sync running now has no time of its own yet: the last one known stands until it ends)
    import lastknown
    before = {p.get("id"): p.get("last_ok") for p in ((lastknown.recall("settings-summary") or {}).get("answer") or {})
              .get("partners") or [] if isinstance(p, dict)}

    def last_ok(pid):
        for v in ((st.get(pid) or {}).get("last_ok"), before.get(pid)):
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                return float(v)
        return None
    return {"ok": True, "version": settingspage.parseh_version(), "sync": sync_line(now),
            "partners": [{"id": p["id"], "name": p.get("name") or "", "last_ok": last_ok(p["id"])} for p in ps],
            "me": me, "backup": rem, "send": send, "pending": pending}


# ------------------------------------------------------------------------------------------------ the levels
def _own_sources(code):
    try:
        import owndict
        return owndict.fetched(code)              # as Reading help's rows: a source a person can get (not en's own)
    except Exception:                                   # noqa: BLE001
        return []


def _new_lookup(code):
    try:
        import resolve
        return resolve.new_lookup(code)
    except Exception:                                   # noqa: BLE001
        return False


def _lookup_choice(code):
    try:
        import prefs
        return prefs.lookup_choice(code)
    except Exception:                                   # noqa: BLE001
        return ""


def _lookup_panel(code):
    try:
        import resolve
        return resolve.panel_default(code)
    except Exception:                                   # noqa: BLE001
        return "established"


def _lookup_rule(code):
    try:
        import resolve
        return {"rule": resolve.default_rule(code), "default": resolve.default_lookup(code)}
    except Exception:                                   # noqa: BLE001
        return {"rule": "off", "default": "established"}


def levels():
    """Every language, its levels (pass keys) with the default name and the person's, and how much of it is here."""
    import languages
    import prefs
    have = {}
    try:
        settings = prefs.all_of().get("settings") or {}
    except Exception:                                   # noqa: BLE001
        settings = {}
    for k, v in settings.items():
        have[k] = v.get("v") if isinstance(v, dict) else v
    counts = _shelf_counts()
    out = []
    for L in languages.LANGS.values():
        rows = []
        for p in L.passes:
            key = "bk_lvl:%s:%s" % (L.code, p["key"])
            rows.append({"key": key, "pass": p["key"], "default": p.get("name") or p["key"],
                         "name": str(have.get(key) or "").strip(), "title": p.get("title") or ""})
        out.append({"code": L.code, "name": L.name, "native": L.native, "dir": L.dir,
                    "levels": rows, "here": counts.get(L.code, {}),
                    # a0.8.7: the dictionary lookup chosen for the language, where it has dictionaries of its own
                    "own": bool(_own_sources(L.code)),
                    "lookup": "new" if _new_lookup(L.code) else "established",
                    # the choice kept ("established", "new", "both"; "" none: the row's default), as Reading help's
                    "lookup_choice": _lookup_choice(L.code),
                    # the default of a word's meaning in a book's or a video's panel (resolve.panel_default)
                    "lookup_panel": _lookup_panel(L.code),
                    # the language's default by its row: "on", "off", or "with analyzer" (on only where its
                    # analyzer is installed), and what that default is here, now
                    "lookup_rule": _lookup_rule(L.code)})
    return {"ok": True, "languages": out, "max": languages.LEVEL_NAME_MAX}


def _shelf_counts():
    """{code: {"books": n, "videos": n}} of what is on this device."""
    out = {}
    try:
        import booklib
        for b in booklib.all_books():
            out.setdefault(b.language, {}).setdefault("books", 0)
            out[b.language]["books"] += 1
    except Exception:                                   # noqa: BLE001
        pass
    try:
        import ytpages
        for c in ytpages.list_channels():
            out.setdefault(c["lang"], {}).setdefault("videos", 0)
            out[c["lang"]]["videos"] += len(c.get("videos") or [])
    except Exception:                                   # noqa: BLE001
        pass
    return out


def fault():
    """The fault report, as text (lib/faultlog.py: redacted before it leaves)."""
    import faultlog
    import settingspage
    try:
        return faultlog.report(ROOT, settingspage.parseh_version())
    except Exception as e:                              # noqa: BLE001
        return "The fault report could not be made: %s" % e


# ------------------------------------------------------------------------------------------------ a backup in
_LOOKED = {}          # token -> {"path", "name", "size", "kind", "at"}
_TASKS = {}           # id -> {"state", "done", "total", "line", "result", "error", "at"}
_LOCK = threading.Lock()
KINDS_SAID = {"everything": "a backup of everything", "settings": "a backup of your settings",
              "book": "a backup of the books", "video": "a backup of the videos",
              "studio": "a backup of the studio's documents", "decks": "a backup of the exercise decks"}


def _plural(n, one, many=None):
    return "%d %s" % (n, one if n == 1 else (many or one + "s"))


def _shelf_manifest(zf):
    try:
        return json.loads(zf.read("parseh-shelf.json").decode("utf-8"))
    except (KeyError, ValueError, UnicodeDecodeError, zipfile.BadZipFile, OSError):
        return None


def _count_shelf(man):
    items = man.get("items") if isinstance(man, dict) else None
    return len(items) if isinstance(items, (list, dict)) else 0


def _studio_count(zf):
    return sum(1 for n in zf.namelist() if n.endswith("meta.json"))


def _decks_count(zf):
    return sum(1 for n in zf.namelist() if n.endswith("deck.json"))


def identify(path):
    """What a zip is -> {"kind", "said", "holds": words, "parts": {..}}; ValueError in words when it is none of the
    backups Parseh makes."""
    try:
        zf = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError, ValueError, EOFError):
        raise ValueError("that is not a zip file")
    with zf:
        names = set(zf.namelist())
        if "parseh-everything.json" in names:
            try:
                man = json.loads(zf.read("parseh-everything.json").decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                raise ValueError("that backup's list cannot be read: the zip is damaged")
            files = man.get("files") or {}
            holds, parts = [], {}
            for part, one, many in (("books", "book", None), ("videos", "video", None)):
                if part + ".zip" in files:
                    try:
                        with zf.open(part + ".zip") as f, zipfile.ZipFile(f) as inner:
                            parts[part] = _count_shelf(_shelf_manifest(inner))
                    except (zipfile.BadZipFile, OSError, ValueError):
                        parts[part] = 0
                    holds.append(_plural(parts[part], one, many))
            for part, one, count in (("studio", "document", _studio_count), ("decks", "deck", _decks_count)):
                if part + ".zip" in files:
                    try:
                        with zf.open(part + ".zip") as f, zipfile.ZipFile(f) as inner:
                            parts[part] = count(inner)
                    except (zipfile.BadZipFile, OSError, ValueError):
                        parts[part] = 0
                    holds.append(_plural(parts[part], one))
            more = man.get("more") if isinstance(man.get("more"), dict) else {}
            if "words.zip" in more:
                holds.append("your Words")
            holds += [LABELS[p] for p in ("texts", "dictionary", "reviews", "transcripts", "drafts") if p + ".zip" in more]
            if "settings.zip" in files:
                holds.append("your settings")
            left = []
            if any(n.startswith("cards/") for n in files):
                left.append("the Anki card store")
            if any(n.startswith("clips/") for n in files):
                left.append("the clip tray")
            return {"kind": "everything", "said": KINDS_SAID["everything"], "holds": _join(holds) or "nothing",
                    "parts": parts, "made": man.get("exported", ""), "left_out": left}
        if "parseh-config.json" in names:
            return {"kind": "settings", "said": KINDS_SAID["settings"], "holds": "your settings", "parts": {},
                    "made": "", "left_out": []}
        if "parseh-words-backup.json" in names:
            raise ValueError("that is a backup of your Words: choose it with Put a backup back…, under Backup and export "
                             "on this page")
        if "parseh-words-export.json" in names:
            raise ValueError("that is somebody's export of their Words: choose it with Take in someone’s export…, under "
                             "Backup and export on this page")
        man = _shelf_manifest(zf) if "parseh-shelf.json" in names else None
        if man is not None:
            kind = "book" if man.get("kind") == "book" else "video" if man.get("kind") == "video" else None
            if kind is None:
                raise ValueError("that shelf backup is of a kind this Parseh does not know")
            n = _count_shelf(man)
            return {"kind": kind, "said": KINDS_SAID[kind], "holds": _plural(n, kind), "parts": {kind: n},
                    "made": man.get("exported", ""), "left_out": []}
        if any(n.endswith("deck.json") for n in names):
            n = _decks_count(zf)
            return {"kind": "decks", "said": KINDS_SAID["decks"], "holds": _plural(n, "deck"), "parts": {"decks": n},
                    "made": "", "left_out": []}
        if any(n.endswith("meta.json") for n in names):
            n = _studio_count(zf)
            return {"kind": "studio", "said": KINDS_SAID["studio"], "holds": _plural(n, "document"),
                    "parts": {"studio": n}, "made": "", "left_out": []}
    raise ValueError("that zip is not a backup Parseh makes")


def _join(words):
    if len(words) <= 1:
        return "".join(words)
    return ", ".join(words[:-1]) + " and " + words[-1]


def _sweep(now=None):
    now = time.time() if now is None else now
    for t, v in list(_LOOKED.items()):
        if now - v["at"] > KEEP_LOOKED:
            _LOOKED.pop(t, None)
            try:
                os.unlink(v["path"])
            except OSError:
                pass


def look(source, name=""):
    """A backup that came in (`source`: a spooled file's path, which is TAKEN -- moved under Parseh's .tmp/ -- or
    bytes) -> {"token", "name", "size", "kind", "said", "holds", ...}; ValueError in words."""
    import scratch
    fd, path = scratch.mkstemp(prefix="parseh-app-backup-", suffix=".zip")
    os.close(fd)
    try:
        if isinstance(source, (bytes, bytearray)):
            with open(path, "wb") as f:
                f.write(source)
        else:
            shutil.move(source, path)
        what = identify(path)
    except BaseException:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise
    token = uuid.uuid4().hex
    with _LOCK:
        _sweep()
        _LOOKED[token] = {"path": path, "name": os.path.basename(str(name or "")) or "backup.zip",
                          "size": os.path.getsize(path), "kind": what["kind"], "at": time.time()}
    return dict(what, token=token, name=_LOOKED[token]["name"], size=_LOOKED[token]["size"])


def task(tid):
    """A load's state, as the page's progress line reads it: {state, done, total, line, result, error}."""
    import tasks
    t = tasks.get(str(tid or ""))
    if t is None or (t.get("resume") or {}).get("kind") != "backup-load":
        return None
    if t.get("state") == "waiting":
        t["state"] = "running"
    return t


def running_tasks():
    """Every backup being loaded now: a task of lib/tasks.py since a0.7.5, which /__work lists by itself."""
    return []


# A LOAD THAT OUTLIVES THE SERVER (a0.7.5, P4.4).  The load is a task of lib/tasks.py (recipe "backup-load"): its
# zip is moved out of .tmp/ (swept after a day) into kept/ beside the task records, and stays there until the load
# ends; its record keeps a JOURNAL of the parts put back ("loaded").  A start after a kill goes on from the journal
# while the zip is there; when it is gone, the load stops and says which parts were loaded, and the page offers
# **Choose the backup again**, which puts back only the missing ones (load(..., again=<that task>)).
LABELS = {"settings": "your settings", "books": "the books", "videos": "the videos", "studio": "the studio's documents",
          "decks": "the exercise decks", "words": "your Words", "texts": "your Texts", "dictionary": "what you kept of dictionary entries",
          "reviews": "the reviews by an AI assistant", "transcripts": "the transcripts waiting for a review", "drafts": "the drafts", "cards": "the cards", "clips": "the clips"}
SHELF_PART = {"book": "books", "video": "videos", "studio": "studio", "decks": "decks", "settings": "settings"}


def _kept_dir():
    import tasks
    return os.path.join(tasks.where(), "kept")


def _parts(kind, path):
    if kind == "everything":
        import wholebackup
        return wholebackup.parts_of(path)
    return [SHELF_PART[kind]]


def _gone_line(loaded, missing):
    def say(ps):
        return _join([LABELS.get(p, p) for p in ps])
    if loaded:
        return "Loaded %s; %s %s not loaded: the backup file is not here any more." % (
            say(loaded), say(missing), "was" if len(missing) == 1 else "were")
    return "Nothing was loaded: the backup file is not here any more."


def _run(t, env, after):
    """The load's work, first run and resumed alike: what the journal says is loaded is not loaded again."""
    import tasks
    import wholebackup
    import configbackup
    a = t.args
    path, kind, replace = a.get("path"), a.get("what"), bool(a.get("replace"))
    loaded = list(t.record.get("loaded") or [])
    if not path or not os.path.isfile(path):
        want = t.record.get("parts") or []
        if want and all(p in loaded for p in want):      # ended in its last moment: all is in, and there is nothing to ask for
            if after:
                after(kind)
            return {"line": "Loaded.", "said": {"said": "loaded before Parseh restarted"}}
        raise tasks.Stopped(_gone_line(loaded, [p for p in want if p not in loaded]), offer="choose",
                            loaded=loaded, missing=[p for p in want if p not in loaded])
    parts = _parts(kind, path)
    t.update(parts=parts, total=len(parts), done=len([p for p in parts if p in loaded]))
    if t.record.get("resumed") and not a.get("fresh_file"):
        t("Going on after Parseh restarted: %d of %d parts were loaded" % (len(loaded), len(parts)))

    def on_part(part, entry):
        loaded.append(part)
        t.update(loaded=list(loaded), done=len(loaded))
        t("Loaded %s" % LABELS.get(part, part))
    try:
        if kind == "everything":
            out = wholebackup.load(path, env, replace=replace, skip=loaded, on_part=on_part)
        elif SHELF_PART[kind] in loaded:
            out = {"said": "loaded before Parseh restarted"}
        elif kind == "settings":
            with open(path, "rb") as f:
                read = configbackup.read(f.read())
            out = configbackup.apply(read, {})
            on_part("settings", out)
        else:
            out = env.restore[SHELF_PART[kind]](path, replace)
            on_part(SHELF_PART[kind], out)
    except Exception as e:                              # noqa: BLE001 -- said on the page, in words
        _drop_file(path)
        raise RuntimeError("Not loaded: %s" % e)
    try:
        if after:
            after(kind)
    finally:
        _drop_file(path)                                # last: a start before this goes on from the file, with nothing left to load
    return {"line": "Loaded.", "said": _slim(out)}


def _drop_file(path):
    try:
        os.unlink(path)
    except OSError:
        pass


def _cancelled(rec):
    """The load's **Cancel** (lib/tasks.py canceller): its kept zip goes."""
    _drop_file((rec.get("resume") or {}).get("path"))


def resumer(env_and_after):
    """serve.py's resumer for "backup-load": env_and_after() -> (wholebackup Env, after(kind))."""
    def go(t):
        env, after = env_and_after()
        return _run(t, env, after)
    return go


def load(token, replace, env, after=None, again=None):
    """Load a backup looked at, as a task -> its id.  `env` is lib/wholebackup.py's Env (serve.py's _whole_env): the
    backup of everything goes through wholebackup.load, a shelf's through its own restore, the settings through
    lib/configbackup.py (merged, as a computer's Load does with no choice made).  `again`: the task of a load a
    restart cut whose file was gone -- this file goes on with it, loading only the parts it had not."""
    import tasks
    with _LOCK:
        got = _LOOKED.pop(str(token or ""), None)
    if got is None:
        raise KeyError("that backup is no longer held here (an hour has passed, or Parseh started again): "
                       "choose it again")
    os.makedirs(_kept_dir(), exist_ok=True)
    kept = os.path.join(_kept_dir(), uuid.uuid4().hex + ".zip")
    shutil.move(got["path"], kept)
    if again:
        old = tasks.get(str(again))
        if old is None or (old.get("resume") or {}).get("kind") != "backup-load" or old.get("state") in tasks.LIVE:
            _drop_file(kept)
            raise KeyError("that load is not waiting for its backup any more")
        if old["resume"].get("what") != got["kind"]:
            _drop_file(kept)
            raise KeyError("that is another kind of backup than the one being loaded: choose the same one again")
        r = dict(old["resume"], path=kept, name=got["name"], fresh_file=True)
        with tasks._LOCK:
            rec = tasks._TASKS.get(old["id"])
            if rec is None:
                tasks._TASKS[old["id"]] = old
                rec = old
            rec["resume"] = r
            rec.pop("offer", None)
        tasks._write(rec)
        tasks.again(old["id"])
        return old["id"]
    return tasks.start("restore", "Loading %s…" % got["name"], lambda t: _run(t, env, after), act=None,
                       label="Loading %s" % got["name"], total=1,
                       resume={"kind": "backup-load", "path": kept, "name": got["name"], "what": got["kind"],
                               "replace": bool(replace)}, loaded=[])


def _slim(out):
    try:
        json.dumps(out)
        return out
    except (TypeError, ValueError):
        return {"said": str(out)[:400]}


# ------------------------------------------------------------------------------------------------ the routes
def api(method, path, query, body):
    """GET/POST /m/settings/api/<what> -> (status, answer).  The upload (backup-look) is handled in serve.py, which
    has the spooled body; everything else is here."""
    what = path[len(API):]
    if what == "summary" and method == "GET":
        out = summary()
        import lastknown
        # the next launch's Settings and Devices draw this at once (app mode); never a summary the walk still holds
        if not out.get("pending"):
            lastknown.remember("settings-summary", out)
        return 200, out
    if what == "free" and method == "GET":
        return 200, {"ok": True, "free": free()}
    if what == "sizes" and method == "GET":
        return 200, {"ok": True, "sizes": backup_sizes(), "free": free()}
    if what == "holds" and method == "GET":
        out = dict(holds(), ok=True)
        import lastknown
        lastknown.remember("settings-holds", {"total": out.get("total")})
        return 200, out
    if what == "levels" and method == "GET":
        return 200, levels()
    if what == "fault" and method == "GET":
        return 200, {"ok": True, "text": fault()}
    if what == "task" and method == "GET":
        t = task((query.get("id") or [""])[0])
        if t is None:
            return 404, {"ok": False, "error": "no such task"}
        return 200, dict(t, ok=True)
    return 404, {"ok": False, "error": "no such request"}


# ------------------------------------------------------------------------------------------------ the hub's door
def hub_door():
    """The Settings door on the mobile hub, first of the lower doors; "" with the app mode off."""
    if not appmode.on():
        return ""
    tags = []
    try:
        line = sync_line()
    except Exception:                                   # noqa: BLE001
        line = ""
    if line:
        ok = "synced" in line or "syncing" in line
        tags.append('<span class="tag%s" data-settings-sync>%s</span>'
                    % (" on" if ok else "", esc(line.split(" · ", 1)[-1] if ok else line)))
    import synclog
    initial = synclog.initial_inventory()
    pending = initial is not None and not initial.done()
    try:
        rem = reminder()
    except Exception:                                   # noqa: BLE001
        rem = {"warn": False}
    if pending or rem.get("warn"):
        refresh = ' data-settings-backup-pending' if pending else ''
        # Keep any known warning. A newly installed shelf can only know it
        # needs one once the inventory has recorded what was made here.
        text = rem.get("said", "") if rem.get("warn") else ""
        slot = '' if text else ' data-count-placeholder="%s" aria-hidden="true"' % esc(NO_BACKUP)
        tags.append('<span class="tag%s" data-settings-backup%s%s>%s</span>'
                    % (' app-warn' if text else '', refresh, slot, esc(text)))
    return ('<a class="m-door app-settings-door" href="/m/settings/">\n'
            '      <div class="m-dtext">\n'
            '        <div class="m-dname">Settings</div>\n'
            '        <div class="m-dwhat">Computers to sync with, backups, reading help</div>\n'
            '        <div class="m-tags">%s</div>\n'
            '      </div>\n'
            '      <div class="m-dfa" lang="fa" data-lang="fa">&#x62A;&#x646;&#x638;&#x6CC;&#x645;&#x627;&#x62A;</div>\n'
            '    </a>\n    ' % "".join(tags))


# ------------------------------------------------------------------------------------------------ the page
def page(section=""):
    """/m/settings/ (the list; on a tablet the list beside Devices) or /m/settings/<section>/."""
    import mobile
    rows = []
    for sid, name in SECTIONS:
        rows.append('<li><a class="as-row" href="/m/settings/%s/" data-go="%s"><span class="as-rname">%s</span>'
                    '<span class="as-rsaid" data-said="%s"></span></a></li>' % (sid, sid, esc(name), sid))
    import lastknown
    return TEMPLATE % {"head": mobile.app_head(), "rows": "\n    ".join(rows), "open": esc(section or ""),
                       "bar": mobile.bar("Settings"),
                       # the lines and the computers the last launch knew, drawn before the fresh ones come
                       "lastknown": lastknown.tag("settings-summary", "settings-holds")}


TEMPLATE = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Settings &mdash; Parseh</title>
%(head)s
<link rel="stylesheet" href="/lib/parseh.css">
<link rel="stylesheet" href="/lib/langs.css">
<link rel="stylesheet" href="/lib/mobile.css">
<script src="/lib/parseh.js"></script>
<link rel="stylesheet" href="/lib/appsettings.css">
</head><body class="m-page as-page" data-mobile-page data-open="%(open)s">
%(bar)s
<main class="as-main">
<div id="as-panes">
<div data-pane="a">
  <h1 class="as-title">Settings</h1>
  <ul class="as-nav" aria-label="the sections of Settings">
    %(rows)s
  </ul>
</div>
<div data-pane="b"><div class="as-inner" id="as-sections" aria-live="polite"></div></div>
</div>
</main>
%(lastknown)s
<script src="/lib/mt.js"></script>
<script src="/lib/glossladder.js"></script>
<link rel="stylesheet" href="/words/lib/wordskeep.css">
<script src="/words/lib/wordskeep.js"></script>
<script src="/lib/appsettings.js"></script>
<script src="/lib/owncopy.js" defer></script>
</body></html>
"""
