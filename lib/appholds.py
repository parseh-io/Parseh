# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A DEVICE HOLDS, its doors (a0.7.1, lane 4A; docs/app-ui.md "What a device holds (4A)").

The app mode's only: `/m/holds/api/<what>` for lib/appholds.js (the shelves' "on <partner>" cards, the gear's group
*On this device*, the recordings sheet, Remove from this device, Settings -> What this device holds) and
`/m/holds/stream/<unit>/<inner>`, the device's own server passing each range of a film on to the partner (decision
7: nothing of it is written here).  The mechanics are lib/syncexchange.py's and lib/syncheavy.py's.
"""
import json
import contextlib
import os
import re
import threading
import time
import urllib.parse
import uuid

API = "/m/holds/api/"
STREAM = "/m/holds/stream/"
_TASKS = {}
_TLOCK = threading.Lock()
OWNER_KINDS = ("book", "video", "doc", "deck")
TYPES = {".mp4": "video/mp4", ".webm": "video/webm", ".mkv": "video/x-matroska", ".mov": "video/quicktime",
         ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".ogg": "audio/ogg", ".opus": "audio/ogg", ".wav": "audio/wav",
         ".flac": "audio/flac"}


def _X():
    import syncexchange
    return syncexchange


def _H():
    import syncheavy
    return syncheavy


def _partners():
    try:
        import syncpeer
        return [p for p in syncpeer.partners() if not p.get("removed_you")]
    except Exception:                                   # noqa: BLE001
        return []


def _names():
    return {p["id"]: p.get("name") or p["id"][:8] for p in _partners()}


def _reach_known():
    return {p["id"]: bool(p.get("reachable", True)) and not p.get("away") for p in _partners()}


def href_of(owner):
    """Where a whole thing here opens, as the shelves link it."""
    kind, _, name = owner.partition(":")
    if kind == "book":
        return "/books/%s/reader/" % name
    if kind == "doc":
        return "/studio/doc/%s" % name.split("/")[-1]
    if kind == "video":
        try:
            import syncunits
            with open(os.path.join(syncunits.locate(owner).where, "video.json"), encoding="utf-8") as fh:
                vid = json.load(fh).get("id")
            return "/youtube/v/%s/" % vid if vid else ""
        except (OSError, ValueError, KeyError, AttributeError):
            return ""
    return ""


# ------------------------------------------------------------------ a list shown once it is in order
WAIT = 2000                      # ms: after this the list is shown as it stands, whatever became of the scripts
_LISTS = re.compile(r"/(?:m/books/|m/videos/(?:(?!add/)[^/]+/)?|studio/|exercises/|words/)")
_HIDES = ".m-shelf,.tb-shelf,.tb-bar,#cards,#deck-cards,.wd-langs"


def waiting(path):
    """What the head of a page with a list carries on a device that has a paired computer; "" elsewhere (a0.8.11).

    The list was in sight from the first paint, and was put in groups with the computer's things 200 to 400 ms later:
    a finger that came down in between pressed something else.  So it is sent out of sight, its room kept, with a quiet
    word in its place if that lasts, and lib/appholds.js shows it in the step that groups it.  The page carries the
    whole of it: its own script hides the list and shows it again after WAIT by its own timer, so a page whose
    other scripts never come, or whose questions are never answered, has the device's own list all the same.

    The decks and the Words as the last launch knew them (lib/lastknown.py) are in sight at once all the same, faded:
    they cannot be pressed, so nothing goes from under a finger.  After WAIT the Words' can.

    A finger that is down when the list appears presses nothing of it (`early`): it came down on an empty page."""
    if not _LISTS.fullmatch(path):
        return ""
    names = [p.get("name") or "your computer" for p in _partners()]
    if not names:
        return ""
    say = "".join(c if c.isalnum() or c == " " else "\\%06x" % ord(c)
                  for c in "Putting together what is here and what is on %s\u2026" % names[0])
    # (the two sheets that lib/appbridge.js asks for by itself, here where nothing is painted before they are in: they give
    # the cards their height)
    return ("""%(sheets)s
<style>html[data-ah-wait] :is(%(hides)s){visibility:hidden!important;position:relative}
html[data-ah-wait] :is(#deck-cards[data-last-known],[data-was-known] .wd-langs){visibility:visible!important;pointer-events:none}
html[data-ah-wait] :is(#deck-cards[data-last-known],[data-was-known] .wd-langs)::before{content:none!important}
html[data-ah-wait] :is(main .parseh-langs,.shelf-find,.m-empty,main .empty){visibility:hidden!important}
html[data-ah-wait] :is(.m-shelf,#cards,#deck-cards,.wd-langs)::before{content:"%(say)s";visibility:visible;position:absolute;top:12px;left:4px;right:4px;
font-size:15px;line-height:1.4;opacity:0;animation:ah-wait .2s .5s forwards}
@keyframes ah-wait{to{opacity:.75}}</style>
<script>(function(h){h.setAttribute('data-ah-wait','');var W=window.ParsehShelfWait={on:true,end:function(){if(W.on){W.on=false;
early=down;h.removeAttribute('data-ah-wait')}}},down=0,early=0;setTimeout(W.end,%(ms)d);
addEventListener('pointerdown',function(){down=1;early=0},true);
['pointerup','pointercancel'].forEach(function(e){addEventListener(e,function(){down=0;setTimeout(function(){early=0},400)},true)});
['click','contextmenu'].forEach(function(e){addEventListener(e,function(v){if(early&&v.target.closest&&v.target.closest('%(hides)s')){
v.preventDefault();v.stopImmediatePropagation()}},true)})})(document.documentElement)</script>
""" % {"sheets": "" if path == "/words/" else '<link rel="stylesheet" href="/lib/appshelf.css"><link rel="stylesheet" href="/lib/appholds.css">',
       "hides": _HIDES, "say": say, "ms": WAIT})


# ------------------------------------------------------------------ the shelves
def _channel_slug(name):
    """The slug of a video's channel, as /m/videos/<slug>/ spells it (ytpages.channel_slug); "" when the partner
    did not say (an a0.7.0 computer): such a card is shown on /m/videos/ only."""
    if not isinstance(name, str) or not name:
        return ""
    try:
        import ytpages
        return ytpages.channel_slug(name)
    except Exception:                                   # noqa: BLE001
        return ""


def elsewhere():
    """The "on <partner>" cards -> {"partners": [{"id", "name", "reachable"}], "cards": [...]} (owner kinds only,
    one card per thing, the partner that agreed last first)."""
    X = _X()
    names, reach = _names(), _reach_known()
    cards = []
    for e in X.elsewhere():
        if e["kind"] not in OWNER_KINDS:
            continue
        ps = sorted(e["partners"], key=lambda p: -(e["about"].get(p, {}).get("at") or 0))
        about = next((e["about"][p] for p in ps if e["about"].get(p, {}).get("title")), {})
        folder = X.language_of(e["unit"]) or ""
        # the title's own language and direction, as the shelf's own cards have them (an Arabic title laid out right
        # to left), from the folder the thing sits in
        L = _language(folder)
        cards.append({"owner": e["unit"], "kind": e["kind"], "lang": folder,
                      "code": L.code if L else "", "dir": L.dir if L else "",
                      "title": about.get("title") or e["unit"].split("/")[-1], "latin": about.get("latin") or "",
                      "light": about.get("light"), "heavy": about.get("heavy"), "heavy_n": about.get("heavy_n"),
                      "channel": _channel_slug(about.get("channel")) if e["kind"] == "video" else "",
                      "channel_name": (about.get("channel") or "") if e["kind"] == "video" else "",
                      "partners": [{"id": p, "name": names.get(p, p[:8]), "reachable": reach.get(p, False)}
                                   for p in ps],
                      "as_of": max((e["about"].get(p, {}).get("at") or 0) for p in ps) if ps else None})
    return {"partners": [{"id": p, "name": n, "reachable": reach.get(p, False)} for p, n in names.items()],
            "cards": cards, "languages": registry()}


def here():
    """The whole things held here -> [{"owner", "kind", "href", "title"}] (the shelves' select mode)."""
    import synclog
    X = _X()
    out = []
    for r in synclog.rows(deleted=False):
        if r["kind"] in OWNER_KINDS:
            # held: a paired computer's last sync agreed with it -- the select bar's *Remove from this device* is
            # offered for it (review lane F1, decision 2); can_remove still decides
            try:
                held = bool(X.agreed(r["unit"]))
            except Exception:                           # noqa: BLE001
                held = False
            # a0.8.1 (decision 10): its state in the words every page uses, for the line on its shelf card
            try:
                heavy = _H().listing(r["unit"])
                code, words = state_words(r["kind"], sum(1 for f in heavy if f["here"]), len(heavy))
                made = bool(_H().made_here(r["unit"]))
            except Exception:                           # noqa: BLE001
                code, words, made = "whole", "On this device", False
            out.append({"owner": r["unit"], "kind": r["kind"], "href": href_of(r["unit"]), "held": held,
                        "state": code, "words": words, "made_here": made})
    # a document made here a moment ago, before the log has seen it (fix A): the studio's library selects it too,
    # and Remove then says it is the only copy
    try:
        import syncunits
        known = {t["owner"] for t in out}
        out += [{"owner": u.id, "kind": "doc", "href": href_of(u.id), "held": False}
                for u in syncunits._library() if u.id not in known]
    except Exception:                                   # noqa: BLE001
        pass
    return out


# ------------------------------------------------------------------ the bins of books and documents
# review lane F1 (the owner's decision 2 of the review): Delete… on every shelf sends a thing to its bin; decks' and
# videos' bins have their doors (3C, 3E); a book's (books/.trash/, lib/books.py) and a document's (library/.trash/,
# markdown/app/store.py, the app mode's) are put back from here.
def bins():
    import books as booklib
    out = {"books": [], "docs": [], "days": booklib.TRASH_DAYS}
    try:
        out["books"] = booklib.list_trash()
    except Exception:                                   # noqa: BLE001
        pass
    try:
        import store
        out["docs"] = store.list_trash()
    except Exception:                                   # noqa: BLE001
        pass
    return out


def bin_restore(kind, name):
    if kind == "book":
        import books as booklib
        got = booklib.restore_trash(name)
        import readerpass
        readerpass.soon()                               # one that never had its reader
        _rebuild_library()
        return got
    if kind == "doc":
        import store
        return store.restore_trash(name)
    raise ValueError("not a kind of the bin: %r" % kind)


def _rebuild_library():
    """books/index.html again, as a deletion does (serve.py _book_delete): the shelf reads the books, the library page
    is a file."""
    try:
        import inproc
        here = os.path.dirname(os.path.realpath(__file__))
        inproc.run_python(os.path.join(here, "make_index.py"), cwd=os.path.dirname(here), text=True)
    except Exception:                                   # noqa: BLE001
        pass


# ------------------------------------------------------------------ a thing's own page: the gear's group
def _owner_of_page(owner):
    X = _X()
    if not re.match(r"^(book|video|doc|deck):[^\s]{1,300}$", owner or ""):
        raise ValueError("not a thing of this device: %r" % owner)
    return X.owner_of(owner)


def unit(owner):
    """For the gear's *On this device* -> {"owner", "kind", "made_here", "keep_all", "files" (the owner's heavy
    files, syncheavy.listing), "notes" ({"n", "here", "bytes", "away_bytes", "units"}), "partner", "remove"}."""
    import synclog
    X, H = _X(), _H()
    owner = _owner_of_page(owner)
    row = synclog.get(owner)
    if row is None or row["deleted"]:
        return {"owner": owner, "here": False}
    names, reach = _names(), _reach_known()
    files = H.listing(owner)
    notes = {"n": 0, "here": 0, "bytes": 0, "away_bytes": 0, "units": []}
    for r in synclog.rows(deleted=False):
        if r["kind"] == "note" and X.owner_of(r["unit"]) == owner:
            for f in H.listing(r["unit"]):
                notes["n"] += 1
                notes["here"] += 1 if f["here"] else 0
                notes["bytes" if f["here"] else "away_bytes"] += f["size"] or 0
                if r["unit"] not in notes["units"]:
                    notes["units"].append(r["unit"])
    ag = H.agreed_partners(owner)
    pid = ag[0][0] if ag else (next(iter(names)) if names else None)
    pol = X.holding()["light"]
    try:
        title = X.about(owner, row)["title"]
    except Exception:                                   # noqa: BLE001
        title = owner.split("/")[-1]
    return {"owner": owner, "here": True, "kind": row["kind"], "made_here": H.made_here(owner), "title": title,
            "keep_all": not pol["units"].get(owner, pol["kinds"].get(row["kind"], False)),
            "files": files, "notes": notes,
            "partner": {"id": pid, "name": names.get(pid, ""), "reachable": reach.get(pid, False),
                        "as_of": ag[0][1] if ag else None} if pid else None,
            "free_refused": H.can_free(owner), "remove": X.can_remove(owner)}


# ------------------------------------------------------------------ tasks: a whole thing fetched
def _task_set(tid, **kw):
    with _TLOCK:
        _TASKS[tid].update(kw)


def task(tid):
    with _TLOCK:
        t = _TASKS.get(tid)
        return dict(t) if t else None


def tasks():
    with _TLOCK:
        now = time.time()
        return [dict(t) for t in _TASKS.values()
                if t["state"] in ("running", "failed") or now - t["at"] < 600]


def _incoming_bytes():
    X = _X()
    total = 0
    for d in (X._incoming(),):
        for n in os.listdir(d):
            try:
                total += os.path.getsize(os.path.join(d, n))
            except OSError:
                continue
    return total


def fetch(owner, partner=None, whole=False):
    """Fetch a whole thing that is "on <partner>" -> the task's id (its progress: task(id))."""
    X = _X()
    owner = _owner_of_page(owner)
    card = next((c for c in elsewhere()["cards"] if c["owner"] == owner), None)
    if card is None and partner is None:
        raise ValueError("no paired computer is known to have it")
    pid = partner or card["partners"][0]["id"]
    total = (card or {}).get("light") or 0
    if whole:
        total += (card or {}).get("heavy") or 0
    for t in tasks():
        if t["owner"] == owner and t["state"] == "running":
            return t["id"]
    tid = uuid.uuid4().hex[:12]
    with _TLOCK:
        _TASKS[tid] = {"id": tid, "owner": owner, "partner": pid, "whole": bool(whole), "state": "running",
                       "done": 0, "total": total, "line": "", "error": None, "at": time.time(),
                       "title": (card or {}).get("title") or owner}
    base = _incoming_bytes()

    def run():
        stop = threading.Event()

        def watch():
            while not stop.wait(0.4):
                _task_set(tid, done=min(total or 1 << 62, max(0, _incoming_bytes() - base)))
        w = threading.Thread(target=watch, daemon=True)
        w.start()
        try:
            got = X.fetch(owner, pid, whole=bool(whole))
            _task_set(tid, summary={k: got.get(k) for k in ("taken", "failed", "error", "complete", "busy")})
            if got.get("error") or not got.get("complete"):
                err = got.get("error") or "it did not finish"
                if "Unreachable" in err or "nothing answered" in err or "cannot be reached" in err:
                    err = "%s could not be reached" % _names().get(pid, "the computer")
                _task_set(tid, state="failed", error=err)
            elif owner in (got.get("failed") or {}):
                _task_set(tid, state="failed", error=got["failed"][owner])
            else:
                _task_set(tid, state="done", done=total)
        except Exception as e:                          # noqa: BLE001
            _task_set(tid, state="failed", error=str(e))
        finally:
            stop.set()
    threading.Thread(target=run, name="parseh-holds-fetch", daemon=True).start()
    return tid


# ------------------------------------------------------------------ a0.8.3 item 5: Take all N shown (the studio)
TAKE_ALL = "take-all"


def take_all(owners):
    """The studio's *Take all N shown*: every one of `owners` still "On <computer>" taken onto this device, light, one
    after the other, as ONE task of lib/tasks.py (its bar, Stop and Start again: lib/tasklist.js) -> its id.  Each is
    chosen at once (syncexchange.set_holding take), as a Take chooses it: a cut fetch is brought by the next sync in
    any case, and the task's resumer goes on after a restart with what is not here yet."""
    import tasks
    cards = {c["owner"]: c for c in elsewhere()["cards"]}
    todo = [o for o in dict.fromkeys(_owner_of_page(str(o)) for o in owners or []) if o in cards]
    if not todo:
        raise ValueError("everything shown is on this device already")
    for t in tasks.each():
        if (t.get("resume") or {}).get("kind") == TAKE_ALL and t.get("state") in tasks.LIVE:
            raise ValueError("a Take all is running already: wait for it, or stop it")
    _X().set_holding(take=todo)
    P = cards[todo[0]]["partners"][0]["name"] if cards[todo[0]]["partners"] else "your computer"
    label = "Taking %d from %s" % (len(todo), P)
    # review 10: the line under the title says how far it is from the first moment (it said the title again until
    # the work's first word, and with the computer silent that never came)
    line = "Taken 0 of %d from %s" % (len(todo), P)
    return tasks.start("holds", line, take_all_work, label=label, act=None, unit="bytes",
                       resume={"kind": TAKE_ALL, "owners": todo},
                       total=sum(cards[o].get("light") or 0 for o in todo))


def take_all_work(t):
    """The work of take_all, at its start, after a restart and on Start again: what is still elsewhere, brought by ONE
    pull from the computer (each is chosen, so the pull takes them all at once: a document by document fetch is a
    whole exchange each, minutes for a few dozen); the bar follows them as they arrive."""
    X = _X()
    owners = list(t.args.get("owners") or [])
    cards = {c["owner"]: c for c in elsewhere()["cards"]}
    light = {o: (cards.get(o) or {}).get("light") or 0 for o in owners}
    total = sum(light.values()) or t.record.get("total") or 0
    todo = [o for o in owners if o in cards]
    if not todo:                                # all here already (a sync the choice asked for brought them)
        t("Taken: %d of %d" % (len(owners), len(owners)), done=total, total=total)
        return {"line": "Taken: %d of %d" % (len(owners), len(owners)), "owners": owners}
    X.set_holding(take=todo)                    # chosen again: a record from before a0.8.3 item 5 had not
    c0 = cards[todo[0]]
    pid = c0["partners"][0]["id"] if c0["partners"] else None
    P = c0["partners"][0]["name"] if c0["partners"] else "your computer"

    def said():
        left = {c["owner"] for c in elsewhere()["cards"]}
        here = [o for o in owners if o not in left]
        t("Taken %d of %d from %s" % (len(here), len(owners), P), done=min(total, sum(light[o] for o in here)) if total else None,
          total=total or None)
        return [o for o in owners if o in left]
    said()
    stop = threading.Event()

    def watch():
        while not stop.wait(1.0):
            try:
                said()
            except Exception:                           # noqa: BLE001
                pass
    threading.Thread(target=watch, daemon=True).start()
    try:
        for _try in range(30):                      # a sync running meanwhile: this one waits its turn
            t.check()
            got = X.sync_from(pid, why="Take all")
            if not got.get("busy"):
                break
            time.sleep(2)
    finally:
        stop.set()
    left = said()
    if left:
        err = got.get("error") or "%d did not come" % len(left)
        if "Unreachable" in err or "nothing answered" in err or "cannot be reached" in err:
            err = "%s could not be reached" % P
        raise RuntimeError("%d of %d taken: %s. What came stays; Start again goes on from there."
                           % (len(owners) - len(left), len(owners), err))
    return {"line": "Taken: %d of %d" % (len(owners), len(owners)), "owners": owners}

# ------------------------------------------------------------------ Settings: by kind, biggest first
def _tree(folder):
    n = 0
    for root, _d, fs in os.walk(folder):
        for f in fs:
            try:
                n += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return n


def kinds():
    """Settings -> What this device holds: per kind, its things biggest first, each with its state."""
    import synclog
    import syncunits
    X, H = _X(), _H()
    names = _names()
    by = {"book": [], "video": [], "doc": [], "deck": []}
    els = {}
    for c in elsewhere()["cards"]:
        els.setdefault(c["kind"], 0)
        els[c["kind"]] += 1
    rows = synclog.rows(deleted=False)
    grouped = {}
    for r in rows:
        grouped.setdefault(X.owner_of(r["unit"]), []).append(r)
    for r in rows:
        if r["kind"] not in by:
            continue
        try:
            u = syncunits.locate(r["unit"])
        except KeyError:
            continue
        size = _tree(u.where)
        title = ""
        try:
            title = X.about(r["unit"], r, grouped.get(r["unit"]))["title"]
        except Exception:                               # noqa: BLE001
            title = r["unit"].split("/")[-1]
        heavy = [f for f in H.listing(r["unit"])]
        here_n = sum(1 for f in heavy if f["here"])
        heavy_bytes = sum((f["size"] or 0) for f in heavy if f["here"])
        made = H.made_here(r["unit"])
        code, state = state_words(r["kind"], here_n, len(heavy))
        ag = H.agreed_partners(r["unit"])
        by[r["kind"]].append({"owner": r["unit"], "title": title, "bytes": size, "heavy_here": heavy_bytes,
                              "heavy_n": len(heavy), "heavy_here_n": here_n, "state": state, "code": code,
                              "made_here": made, "lang": X.language_of(r["unit"]) or "", "href": href_of(r["unit"]),
                              "can_free": (not made) and bool(ag) and heavy_bytes > 0,
                              "partner": names.get(ag[0][0], "") if ag else ""})
    out = []
    for k, label in (("book", "Books"), ("video", "Videos"), ("doc", "Documents"), ("deck", "Exercise decks")):
        things = sorted(by[k], key=lambda t: -t["bytes"])
        out.append({"kind": k, "label": label, "n": len(things), "elsewhere": els.get(k, 0),
                    "bytes": sum(t["bytes"] for t in things), "things": things})
    h = X.holding()
    wp = words()
    return {"kinds": out, "light": h["light"]["kinds"], "languages": h["leave_out"]["languages"], "words": wp,
            "mode": h["mode"], "offered": bool(h.get("offered")),
            "total": sum(k["bytes"] for k in out) + sum(w["bytes"] for w in wp if w["here"]),
            "on_partner": [dict(c, state="On " + (c["partners"][0]["name"] if c["partners"] else "your computer"))
                           for c in elsewhere()["cards"]],
            "partners": [{"id": p, "name": n} for p, n in names.items()], "registry": registry(),
            "fetching": [dict(j, title=_title(j["unit"])) for j in H.fetching() if j["state"] != "done"],
            "tasks": tasks()}


# ------------------------------------------------------------------ a0.8.1: choosing what this device holds
def state_words(kind, here_n, heavy_n):
    """ONE SET OF STATES, the same words on every page and for every kind (docs/sync.md "Choosing what a device
    holds", decision 10) -> (code, words): "whole" On this device | "light" On this device, without its recordings
    (a video: without its film).  A thing with some of its recordings here is "light": the words name what is not
    all here.  The third state, On <computer>, is a card's (elsewhere()); "Made on this device" is a mark."""
    if heavy_n and here_n < heavy_n:
        return "light", "On this device, without its film" if kind == "video" else "On this device, without its recordings"
    return "whole", "On this device"


def words():
    """Decision 15: the Words pairs in the one list -> [{"pair", "code", "gloss", "title", "here", "bytes", "state",
    "words", "behind", "partner", "partner_id", "href"}].  A pack here: "On this device" (and why it is behind its
    computer's, which the next sync mends by itself); a pair a paired computer offered at its last sync and this
    device has not: "On <computer>" with its size, taken on a tap (the Words page's own door, pack-get).  Pairs stay
    as they are: updated by the sync alone, never chosen by the rules."""
    out, here = [], set()
    try:
        import syncpacks
        import wordjobs
    except Exception:                                   # noqa: BLE001
        return out
    for name, path in wordjobs._packs():
        code, _, gloss = name.rpartition("-")
        try:
            size = os.path.getsize(path)
            title = wordjobs.pair_words(code, gloss)
        except Exception:                               # noqa: BLE001
            continue
        behind = ""
        with contextlib.suppress(Exception):
            behind = syncpacks.newer(code, gloss, syncpacks._meta(path) or {})
        here.add(name)
        out.append({"pair": name, "code": code, "gloss": gloss, "title": title, "here": True, "bytes": size,
                    "state": "whole", "words": "On this device", "behind": behind or "", "partner": "",
                    "partner_id": "", "href": "/words/%s/" % name})
    with contextlib.suppress(Exception):
        import syncrules
        offered = {}
        for pid, rec in syncpacks.heard().items():
            for name, row in (rec.get("packs") or {}).items():
                if name in here or not isinstance(row, dict):
                    continue
                code, gloss = str(row.get("lang") or ""), str(row.get("gloss") or "")
                if not syncpacks._fits(row, code, gloss):
                    continue
                if name not in offered or float(row.get("made_at") or 0) > float(offered[name][1].get("made_at") or 0):
                    offered[name] = (pid, row)
        for name, (pid, row) in sorted(offered.items()):
            code, gloss = str(row["lang"]), str(row["gloss"])
            P = syncrules.partner_name(pid)
            out.append({"pair": name, "code": code, "gloss": gloss, "title": wordjobs.pair_words(code, gloss),
                        "here": False, "bytes": int(row.get("size") or 0), "state": "elsewhere", "words": "On " + P,
                        "behind": "", "partner": P, "partner_id": pid, "href": "/words/%s/" % name})
    return out


def _language(folder):
    try:
        import languages
        return languages.by_folder(folder)
    except Exception:                                   # noqa: BLE001
        return None


def registry():
    """The languages in the registry's order, for the take bar's groups and its Language filter (lib/takebar.js):
    [{"folder", "code", "name", "native", "dir"}]."""
    try:
        import languages
        return [{"folder": L.folder, "code": L.code, "name": L.name, "native": L.native, "dir": L.dir}
                for L in languages.LANGS.values()]
    except Exception:                                   # noqa: BLE001
        return []


def _lang_names():
    try:
        import languages
        return {L.folder: L.name for L in languages.LANGS.values()}
    except Exception:                                   # noqa: BLE001
        return {}


def choices():
    """Settings -> What this device holds, *Choose what comes*: the mode, the rules, and per language what the
    computers hold and what is here, per kind, with sizes."""
    import synclog
    X = _X()
    h = X.holding()
    names = _lang_names()
    langs = {}

    def slot(lang, kind):
        L = langs.setdefault(lang, {"lang": lang, "name": names.get(lang, lang),
                                    "kinds": {k: {"n": 0, "here": 0, "bytes": 0} for k in X.RULE_KINDS}})
        return L["kinds"][kind]
    for c in elsewhere()["cards"]:
        k = slot(c["lang"] or "", c["kind"])
        k["n"] += 1
        k["bytes"] += (c.get("light") or 0)
    for r in synclog.rows(deleted=False):
        if r["kind"] in X.RULE_KINDS:
            k = slot(X.language_of(r["unit"]) or "", r["kind"])
            k["n"] += 1
            k["here"] += 1
    out = sorted(langs.values(), key=lambda L: (-sum(k["n"] for k in L["kinds"].values()), L["name"]))
    return {"mode": h["mode"], "rules": h["rules"], "languages": out,
            "partner": (next(iter(_names().values()), "") or "your computer")}


def offer():
    """The figures the pairing's question says (decision 1): what the paired computer holds, from its rows of the
    first sync (taken in the mode "ask": nothing of the library came) -> {"ready", "n", "light", "heavy",
    "partner", "mode"}.  `ready` is False until a sync with it has ended."""
    X = _X()
    st = X.status().get("partners") or {}
    ready = any((v or {}).get("last_ok") and (v or {}).get("state") != "running" for v in st.values())
    cards = elsewhere()["cards"]
    k = kinds()
    here_n = sum(x["n"] for x in k["kinds"])
    return {"ready": ready, "n": len(cards) + here_n, "light": sum((c.get("light") or 0) for c in cards) + k["total"],
            "heavy": sum((c.get("heavy") or 0) for c in cards), "partner": next(iter(_names().values()), ""),
            "mode": X.holding()["mode"]}


def new():
    """N new on <computer> (decision 9) -> {"n", "owners", "partner"}."""
    X = _X()
    got = X.new_on_partners()
    names = _names()
    pid = (got[0]["partners"] or [None])[0] if got else None
    return {"n": len(got), "owners": [e["unit"] for e in got],
            "by_kind": {k: sum(1 for e in got if e["kind"] == k) for k in X.RULE_KINDS},
            "partner": names.get(pid, next(iter(names.values()), "")) if names else ""}


def set_mode(mode):
    """The pairing's answer, or Settings' Change: nothing is taken away (decision 5); "chosen" for the first time
    ticks the rule *Every language · Exercise decks* (decision 8); what is on the computer now is not "new" (decision 9)."""
    X = _X()
    h = X.holding()
    kw = {"mode": mode, "seen": time.time(), "offered": True}
    if mode == "chosen" and h["mode"] != "chosen" and not h["rules"]:
        kw["rules"] = [{"lang": "*", "kind": "deck"}]
    if mode == "chosen" and h["mode"] == "all":
        # what is here stays, each thing marked as chosen by itself
        kw["take"] = [o for o in X.present_owners() if __import__("syncunits").kind_of(o) in X.RULE_KINDS]
    got = X.set_holding(**kw)
    with __import__("contextlib").suppress(Exception):
        X.request(why="what this device holds changed")
    return got


def _title(uid):
    X = _X()
    try:
        return X.about(X.owner_of(uid))["title"]
    except Exception:                                   # noqa: BLE001
        return uid.split("/")[-1]


# ------------------------------------------------------------------ the routes
def api(method, path, query, body):
    """GET/POST /m/holds/api/<what> -> (status, answer)."""
    X, H = _X(), _H()
    what = path[len(API):]
    q = lambda k: (query.get(k) or [""])[0]            # noqa: E731
    try:
        if method == "GET":
            if what == "elsewhere":
                return 200, dict(elsewhere(), ok=True)
            if what == "here":
                return 200, {"ok": True, "things": here()}
            if what == "unit":
                return 200, dict(unit(q("owner")), ok=True)
            if what == "kinds":
                return 200, dict(kinds(), ok=True)
            if what == "choices":
                return 200, dict(choices(), ok=True)
            if what == "offer":
                return 200, dict(offer(), ok=True)
            if what == "new":
                return 200, dict(new(), ok=True)
            if what == "fetching":
                return 200, {"ok": True, "fetching": H.fetching(), "tasks": tasks()}
            if what == "task":
                t = task(q("id"))
                return (200, dict(t, ok=True)) if t else (404, {"ok": False, "error": "no such task"})
            if what == "bin":
                return 200, dict(bins(), ok=True)
            if what == "reach":
                return 200, dict(H.reach(_owner_of_page(q("owner"))), ok=True)
            return 404, {"ok": False, "error": "no such request"}
        if method != "POST":
            return 405, {"ok": False, "error": "a POST"}
        if what == "fetch":
            return 202, {"ok": True, "task": fetch(str(body.get("owner") or ""), body.get("partner") or None,
                                                   bool(body.get("whole")))}
        if what == "fetch-files":
            uid = str(body.get("unit") or "")
            jobs = [H.fetch_file(uid, str(i)) for i in body.get("inners") or []]
            return 200, {"ok": True, "jobs": jobs}
        if what == "free-files":
            uid = str(body.get("unit") or "")
            freed, refused = 0, []
            for i in body.get("inners") or []:
                try:
                    freed += H.drop_file(uid, str(i))
                except H.Refused as e:
                    refused.append({"inner": i, "why": str(e)})
            return 200, {"ok": True, "freed": freed, "refused": refused}
        if what == "free-all":
            owner = _owner_of_page(str(body.get("owner") or ""))
            freed = 0
            for f in H.listing(owner):
                if f["here"]:
                    freed += H.drop_file(owner, f["inner"])
            return 200, {"ok": True, "freed": freed}
        if what == "fetch-notes":
            import synclog
            owner = _owner_of_page(str(body.get("owner") or ""))
            jobs = []
            for r in synclog.rows("note:", deleted=False):
                if X.owner_of(r["unit"]) == owner:
                    jobs += [H.fetch_file(r["unit"], f["inner"]) for f in H.listing(r["unit"]) if not f["here"]]
            return 200, {"ok": True, "jobs": jobs}
        if what == "stop":
            return 200, {"ok": H.stop(str(body.get("unit") or ""), str(body.get("inner") or ""))}
        if what == "can-remove":
            return 200, {"ok": True, "answers": {o: X.can_remove(_owner_of_page(o)) for o in body.get("owners") or []}}
        if what == "remove":
            out = {}
            for o in body.get("owners") or []:
                out[o] = X.remove_here(_owner_of_page(o), sync_first=body.get("sync", True) is not False)
            return 200, {"ok": True, "answers": out}
        if what == "bin-restore":
            return 200, {"ok": True, "restored": bin_restore(str(body.get("kind") or ""), str(body.get("name") or ""))}
        if what == "take-all":
            return 200, {"ok": True, "task": take_all(body.get("owners") or [])}
        if what == "keep-all":
            owner = _owner_of_page(str(body.get("owner") or ""))
            on = bool(body.get("on"))
            X.set_holding(light={"units": {owner: not on}})
            jobs = [H.fetch_file(owner, f["inner"]) for f in H.listing(owner) if on and not f["here"]]
            return 200, {"ok": True, "jobs": jobs}
        if what == "light":
            kinds_ = {k: bool(v) for k, v in (body.get("kinds") or {}).items()}
            return 200, {"ok": True, "holding": X.set_holding(light={"kinds": kinds_})}
        if what == "mode":
            return 200, {"ok": True, "holding": set_mode(str(body.get("mode") or ""))}
        if what == "rules":
            got = X.set_holding(rules=list(body.get("rules") or []))
            try:
                X.request(why="what this device holds changed")
            except Exception:                           # noqa: BLE001
                pass
            return 200, {"ok": True, "holding": got}
        if what == "forget":
            return 200, {"ok": True, "holding": X.set_holding(forget=[_owner_of_page(o) for o in body.get("owners") or []])}
        if what == "seen":
            return 200, {"ok": True, "holding": X.mark_seen()}
        if what == "offered":
            return 200, {"ok": True, "holding": X.set_holding(offered=True)}
        if what == "languages":
            langs = body.get("languages")
            return 200, {"ok": True, "holding": X.set_holding(languages=langs if isinstance(langs, list) else None)}
        return 404, {"ok": False, "error": "no such request"}
    except H.Refused as e:
        return 409, {"ok": False, "error": str(e)}
    except (ValueError, KeyError) as e:
        return 400, {"ok": False, "error": str(e).strip("'\"")}


# ------------------------------------------------------------------ the stream
def parse_stream(path):
    """/m/holds/stream/<unit, quoted>/<inner> -> (unit, inner) or None."""
    rest = path[len(STREAM):]
    unit_q, _, inner = rest.partition("/")
    uid = urllib.parse.unquote(unit_q)
    inner = urllib.parse.unquote(inner)
    if not re.match(r"^(video|book|note|doc):[^\s]{1,300}$", uid) or not inner or ".." in inner.split("/"):
        return None
    return uid, inner


def stream_url(uid, inner):
    return STREAM + urllib.parse.quote(uid, safe="") + "/" + urllib.parse.quote(inner)


def serve_stream(h, uid, inner):
    """Answer a GET of a film this device holds without: the asked range, passed on from a partner as it comes.
    Nothing is written to the device."""
    X, H = _X(), _H()
    src = H.stream_source(uid, inner)
    if src is None or not src.get("size"):
        return h.send_json({"ok": False, "error": "that film is not on a paired computer"}, 404)
    size = int(src["size"])
    start, end = 0, size - 1
    rng = h.headers.get("Range") or ""
    m = re.match(r"^bytes=(\d*)-(\d*)$", rng.strip())
    partial = bool(m)
    if m:
        a, b = m.group(1), m.group(2)
        if a:
            start = int(a)
            end = int(b) if b else size - 1
        elif b:
            start = max(0, size - int(b))
        end = min(end, size - 1)
        if start > end:
            h.send_response(416)
            h.send_header("Content-Range", "bytes */%d" % size)
            h.end_headers()
            return None
    sent = {"head": False}

    def write(data):
        if not sent["head"]:
            h.send_response(206 if partial else 200)
            h.send_header("Content-Type", TYPES.get(os.path.splitext(inner)[1].lower(), "application/octet-stream"))
            h.send_header("Accept-Ranges", "bytes")
            h.send_header("Content-Length", str(end - start + 1))
            if partial:
                h.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
            h.send_header("Cache-Control", "no-store")
            h.end_headers()
            sent["head"] = True
        h.wfile.write(data)
    try:
        H.stream(uid, inner, start, end, write)
    except (X.Failed, KeyError) as e:
        if not sent["head"]:
            return h.send_json({"ok": False, "error": str(e), "away": True}, 503)
        h.close_connection = True                       # cut mid-answer: the player stalls and says so
    except (BrokenPipeError, ConnectionResetError):
        h.close_connection = True
    return None
