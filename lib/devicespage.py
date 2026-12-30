# SPDX-License-Identifier: GPL-3.0-or-later
"""Settings -> Devices (a0.7.0, lane E): several computers, one shelf.

    /settings/devices/                 the door: this install's name, the partners, pairing both ways,
                                       "sync now", "make this computer identical to <partner>", the two
                                       job switches, what this device holds, what sync settled by itself
                                       (a0.8.0: what came back, what a newer version replaced), the
                                       versions kept for a day, the diff files, the jobs
    /settings/devices/question/<id>    until a0.8.0 one question; now a page that says sync asks none
    /settings/devices/diff/<id>        a diff file, to read (text/plain) or ?download=1

WHO MAY.  Everything that changes sync -- pairing, a partner removed, the job
switches, what is held, "make identical", a version put back -- belongs to the
computer alone (lib/settingspage.py "sync.devices"): a partner paired here
brings its changes in.  Open to every device let in, because they are not
settings: what a unit's page asks ("unit": is its build out of date), the
editors' LEASES (synclock: an editor open on another device holds its unit
against sync exactly as one open here), and (a0.8.0) another version offered as
an editor opens ("other-version", "take-version") and the delete box's two
buttons ("delete-choice", "remove-here").

THE OTHER LANES' MODULES ARE IMPORTED LAZILY and by name: lib/syncrules.py
(lane C: what sync settled, diffs, "make identical", kept, out of date, another version) and
lib/syncjobs.py (lane D: the switches, capabilities, the jobs).  Until they
exist the page says which part is not there yet; the tests put fakes in
sys.modules (tests/syncrules_fake.py, tests/syncjobs_fake.py).
"""
import html
import json
import os
import re
import sys
import threading
import time

LIB = os.path.dirname(os.path.realpath(__file__))
if LIB not in sys.path:
    sys.path.insert(0, LIB)
import settingspage                                          # noqa: E402

PAGE = "/settings/devices/"
QUESTION = "/settings/devices/question/"
DIFF = "/settings/devices/diff/"
GUIDE = "/guide/site/getting-started/several-computers.html"
API = "/settings/api/devices/"
SETTING = "sync.devices"

# the routes this module answers are named in serve.py (DEVICES_MORE), as every /settings/api/ route is;
# these four are open to every device let in (lib/settingspage.py ROUTES: READ)
OPEN = ("unit", "lease-open", "lease-keep", "lease-close", "other-version", "other-diff", "take-version",
        "delete-choice", "remove-here")

# the editors' tickets: a page names its lease before it knows the token, so that leaving at once still lets go
_TLOCK = threading.Lock()
_TICKETS = {}                     # ticket -> token
_CLOSED = set()                   # tickets closed before their open was answered

DIFF_ID = re.compile(r"^[A-Za-z0-9._-]{1,160}$")


def esc(s):
    return html.escape(str(s), quote=True)


def _module(name):
    """Lane C's or lane D's module, or None while it is not there."""
    try:
        return __import__(name)
    except ImportError:
        return None


def rules():
    return _module("syncrules")


def jobs():
    return _module("syncjobs")


def exchange():
    return _module("syncexchange")


# ---------------------------------------------------------------- what a page is about

def resolve(body):
    """The unit a page or an editor names -> uid or None.  A page that knows
    its unit says it (`unit`, the studio's pages: lib/syncpage.js reads
    data-sync-unit); the others are known by their address (`path`)."""
    import syncunits
    uid = str(body.get("unit") or "")
    if uid:
        try:
            syncunits.locate(uid)
            return uid
        except KeyError:
            return None
    path = str(body.get("path") or "")
    m = re.match(r"^/books/([^/]+)/([^/]+)/", path)
    if m:
        return _known("book:%s/%s" % m.groups())
    m = re.match(r"^/youtube/v/([A-Za-z0-9_-]+)/", path)
    if m:
        vid = m.group(1)
        root = syncunits.SHELVES.get("videos")
        try:
            for folder in sorted(os.listdir(root)):
                if os.path.isdir(os.path.join(root, folder, vid)):
                    return "video:%s/%s" % (folder, vid)
        except (OSError, TypeError):
            return None
        return video_unit_known(vid)
    m = re.search(r"/deck/([^/]+)/([^/]+)(?:/|$)", path)
    if m:
        return _known("deck:%s/%s" % m.groups())
    return None


def video_unit_known(vid):
    """A video that is NOT on this shelf, by its id, from what sync knows of it (a0.8.5): its tombstone, or a
    partner that holds it -> its unit, or None.  Its language folder is no longer here to say it."""
    return unit_known("video", vid)


def unit_known(kind, ident):
    """A whole thing (a video, a studio document) that is NOT on this shelf, by the id its pages use, from what sync
    knows of it (a0.8.5): its tombstone, or a partner that holds it -> its unit "<kind>:<folder>/<id>", or None."""
    try:
        import synclog
        X = exchange()
        if X is None or not any(not p.get("removed_you") for p in _partners()):
            return None
        for uid in [r["unit"] for r in synclog.rows(kind + ":")] + [e["unit"] for e in X.elsewhere()]:
            k, _, rest = uid.partition(":")
            if k == kind and rest.count("/") == 1 and rest.rsplit("/", 1)[1] == ident:
                return uid
    except Exception:                                   # noqa: BLE001
        return None
    return None


def _known(uid):
    import syncunits
    try:
        syncunits.locate(uid)
        return uid
    except KeyError:
        return None


def unit_at(folder):
    """The unit a folder IS (a studio document, a note) -> uid or "" -- for a
    page the server writes its unit into (data-sync-unit)."""
    try:
        import syncunits
        folder = os.path.abspath(str(folder))
        for u in syncunits.units_for(folder):
            if os.path.abspath(u.where) == folder and u.kind in ("doc", "note", "book", "video", "deck"):
                return u.id
    except Exception:                       # noqa: BLE001 -- a page never fails over its unit
        return ""
    return ""


def title_of(uid):
    """A unit's id in words, when nobody gave a title."""
    kind, _, name = str(uid).partition(":")
    words = {"book": "book", "video": "video", "doc": "document", "note": "note", "deck": "deck",
             "item": "exercise", "setting": "setting", "prompt": "prompt", "latextheme": "LaTeX theme",
             "language": "language", "ankideck": "Anki deck"}.get(kind, kind)
    return "%s %s" % (words, name.rsplit("/", 1)[-1] if name else "")


# ---------------------------------------------------------------- the routes

def _partners():
    try:
        import syncpeer
        return syncpeer.partners()
    except Exception:                       # noqa: BLE001
        return []


def _names():
    return {p["id"]: p["name"] for p in _partners()}


def _languages():
    try:
        import languages
        return [{"folder": L.folder, "name": getattr(L, "name", L.folder)}
                for L in sorted(languages.LANGS.values(), key=lambda L: L.folder)]
    except Exception:                       # noqa: BLE001
        return []


def _holds_nothing():
    """A computer that holds no book, video, document or deck yet: "make
    identical" is its first sync."""
    try:
        import syncunits
        return not any(u.kind in ("book", "video", "doc", "deck", "item", "note") for u in syncunits.walk())
    except Exception:                       # noqa: BLE001
        return False


def _here():
    """"this device" in the app mode, else "this computer": what the lines call the install they are read on."""
    try:
        import appmode
        return "this device" if appmode.on() else "this computer"
    except Exception:                       # noqa: BLE001
        return "this computer"


def _size(n):
    n = float(n or 0)
    if n >= 1e9:
        return "%.1f GB" % (n / 1e9)
    if n >= 1e6:
        return ("%.1f MB" % (n / 1e6)).replace(".0 ", " ")
    return "%d KB" % max(1, round(n / 1e3))


def settled_said(e, here=None):
    """ONE LINE OF "SETTLED BY SYNC", worded once for the computer's Settings -> Devices and the device's Settings ->
    Your computers (a0.8.0 UX review 12: the same event said alike), the install it is read on named as `here`
    ("this computer" | "this device").  A sentence never begins with a partner's name (a lower-case name would
    start it); a device has no diff files to read, so only a computer's line names one."""
    here = here or _here()
    t = e.get("title") or e.get("unit") or "A thing"
    who = e.get("partner_name") or e.get("partner") or "a paired computer"
    what = e.get("what")
    if what == "pack":
        return "%s came from %s in its newer version%s." % (t, who, " (%s)" % _size(e["size"]) if e.get("size") else "")
    if what == "pack-held":
        why = str(e.get("why") or "").strip().rstrip(".")
        why = (why[:1].upper() + why[1:] + ". ") if why else ""
        return "%s has a newer version on %s, which did not come. %sThe next sync tries again." % (t, who, why)
    if what == "back":
        return "%s came back: it was %s, so the change won and it is on every device again." % (
            t, ("deleted here and changed on %s" if e.get("deleted_here") else "deleted on %s and changed here") % who)
    if e.get("here_won"):
        return "%s was changed here and on %s. The change on %s is newer, so it won; %s keeps its older version " \
               "for a day." % (t, who, here, who)
    return "%s was changed here and on %s. The change on %s is newer, so it replaced %s’s, which is kept for a " \
           "day%s." % (t, who, who, here, " and as a diff file" if e.get("diff") and here == "this computer" else "")


def overview():
    C, D, B = rules(), jobs(), exchange()
    names = _names()
    out = {"ok": True, "missing": [n for n, m in (("syncrules", C), ("syncjobs", D), ("syncexchange", B))
                                   if m is None],
           "languages": _languages(), "holds_nothing": _holds_nothing()}
    if D:
        out["switches"] = D.switches()
        out["capabilities"] = D.capabilities()
        out["jobs"] = D.jobs()
    if B:
        out["holding"] = B.holding()
        out["status"] = B.status()
        # a0.8.1: what each device said it holds (its offer), and what this computer asked it to take
        out["device_holds"] = {pid: dict(B.device_holds(pid) or {}, wishes=B.wishes(pid)) for pid in names}
        try:
            import synclog
            out["whole_n"] = len({B.owner_of(r["unit"]) for r in synclog.rows(deleted=False) if r["kind"] in B.RULE_KINDS})
        except Exception:                   # noqa: BLE001
            pass
        out["elsewhere"] = [dict(e, title=title_of(e["unit"]),
                                 partners=[{"id": p, "name": names.get(p, p[:8])} for p in e.get("partners", [])])
                            for e in B.elsewhere()]
    if C:
        here = _here()
        # a pack fetched on a tap was never settled by sync (a line an older a0.8.0 build wrote is not shown)
        out["settled"] = [dict(e, said=settled_said(e, here)) for e in C.settled() if e.get("what") != "pack-first"]
        out["kept"] = C.kept()
        out["diffs"] = C.diffs()
        out["out_of_date"] = C.out_of_date()
    else:
        try:
            import synckeep
            out["kept"] = [{"id": e.get("id"), "unit": e.get("unit"), "title": title_of(e.get("unit")),
                            "why": e.get("why"), "partner": e.get("partner"), "at": e.get("at"),
                            "until": e.get("until")} for e in synckeep.entries()]
        except Exception:                   # noqa: BLE001
            pass
    return out


class Refused(Exception):
    def __init__(self, code, error):
        self.code, self.error = code, error
        super().__init__(error)


def _need(mod, lane):
    if mod is None:
        raise Refused(503, "This part of sync (%s) is not in this version yet." % lane)
    return mod


def api(what, body, where=""):
    """One route of ROUTES -> (status, answer).  The gate (settingspage.may_post) was asked before."""
    try:
        return 200, dict(_api(what, body or {}, where), ok=True)
    except Refused as e:
        return e.code, {"ok": False, "error": e.error}
    except (ValueError, KeyError) as e:
        return 400, {"ok": False, "error": str(e).strip("'\"") or "That could not be done."}


def _api(what, body, where):
    if what == "overview":
        return overview()
    if what == "sync-now":
        B = _need(exchange(), "the exchange")
        B.sync_now(body.get("partner") or None)
        return {"status": B.status()}
    if what == "identical-summary":
        C = _need(rules(), "the rules")
        return {"summary": C.identical_summary(_partner(body))}
    if what == "make-identical":
        C = _need(rules(), "the rules")
        return C.make_identical(_partner(body))
    if what == "wish-list":
        # a0.8.1, "Also on <device>": every whole thing this computer holds, and whether that device has it
        B = _need(exchange(), "the exchange")
        pid = _partner(body)
        has = set((B.device_holds(pid) or {}).get("owners") or [])
        asked = set(B.wishes(pid))
        seen, things = set(), []
        import synclog
        for r in synclog.rows(deleted=False):
            o = B.owner_of(r["unit"])
            if o in seen or o != r["unit"] or r["kind"] not in B.RULE_KINDS:
                continue
            seen.add(o)
            things.append({"owner": o, "kind": r["kind"], "title": title_of(o), "lang": B.language_of(o) or "",
                           "there": o in has, "asked": o in asked})
        things.sort(key=lambda t: (t["kind"], t["lang"], t["title"].lower()))
        return {"things": things}
    if what == "wish":
        B = _need(exchange(), "the exchange")
        try:
            return {"wishes": B.wish(_partner(body), [str(o) for o in body.get("owners") or []])}
        except ValueError as e:
            raise Refused(400, str(e)) from e
    if what == "switches":
        D = _need(jobs(), "the jobs")
        kw = {k: bool(body[k]) for k in ("send", "accept") if k in body}
        D.set_switches(**kw)
        return {"switches": D.switches()}
    if what == "holding":
        B = _need(exchange(), "the exchange")
        langs = body.get("languages")
        units = body.get("units")
        B.set_holding(languages=langs if isinstance(langs, list) else None,
                      units=units if isinstance(units, list) else None)
        return {"holding": B.holding()}
    if what == "fetch":
        B = _need(exchange(), "the exchange")
        return {"summary": B.fetch(str(body["unit"]), _partner(body))}
    if what == "settled-drop":
        C = _need(rules(), "the rules")
        return C.settled_drop(str(body.get("id") or ""))
    if what == "put-back":
        C = _need(rules(), "the rules")
        return {"result": C.put_back(str(body["id"]))}
    if what == "diff-delete":
        C = _need(rules(), "the rules")
        did = str(body["id"])
        if not DIFF_ID.match(did):
            raise ValueError("No such diff file.")
        C.delete_diff(did)
        return {"deleted": did}
    if what == "job-cancel":
        D = _need(jobs(), "the jobs")
        return {"result": D.cancel(str(body["id"]))}
    if what == "unit":
        uid = resolve(body)
        # a0.7.1 fix D: the version the page shows and the newest one a partner's sync brought (lib/unitchanges.py),
        # for the "changed on <partner>" notice; {"only": "version"} is the page's light ask, every 20 s
        version = None
        if uid:
            try:
                import unitchanges
                version = unitchanges.of(uid, _names())
            except Exception:               # noqa: BLE001 -- a page never fails over its notice
                version = None
        if body.get("only") == "version":
            return {"unit": uid, "version": version}
        out = {"unit": uid, "out_of_date": False, "what": "", "version": version}
        C = rules()
        if uid and C:
            if C.is_out_of_date(uid):
                out["out_of_date"] = True
                out["what"] = next((o.get("what", "") for o in C.out_of_date() if o.get("unit") == uid), "")
        out["may_answer"] = settingspage.may(SETTING, where)
        if uid:
            import synclock
            out["editing"] = len(synclock.editing(uid))     # how many editors hold it now (not who)
        return out
    if what == "lease-open":
        import synclock
        uid = resolve(body)
        if not uid:
            return {"token": None, "unit": None}
        ticket = str(body.get("ticket") or "")[:64]
        try:
            tok = synclock.open_editor(uid, str(body.get("holder") or "editor"))
        except synclock.Busy as e:
            raise Refused(409, "Sync is writing this just now; it opens in a moment.") from e
        with _TLOCK:
            if ticket and ticket in _CLOSED:
                # the page was left before this answer could reach it: its close came first
                _CLOSED.discard(ticket)
                synclock.close_editor(tok)
                return {"token": None, "unit": uid}
            if ticket:
                _TICKETS[ticket] = tok
                while len(_TICKETS) > 500:
                    _TICKETS.pop(next(iter(_TICKETS)))
        return {"token": tok, "unit": uid, "lease": synclock.LEASE}
    if what == "lease-keep":
        import synclock
        return {"kept": bool(body.get("token")) and synclock.keep(str(body["token"]))}
    if what == "lease-close":
        import synclock
        # A PAGE LEFT WHILE ITS LEASE WAS ON ITS WAY knows only the ticket it sent, not the token: the ticket closes
        # it, and a close that comes before its own open is remembered, so the open lets go at once
        tok, ticket = str(body.get("token") or ""), str(body.get("ticket") or "")[:64]
        with _TLOCK:
            if ticket:
                tok = _TICKETS.pop(ticket, None) or tok
                if not tok:
                    _CLOSED.add(ticket)
                    while len(_CLOSED) > 500:
                        _CLOSED.pop()
        return {"closed": bool(tok) and synclock.close_editor(tok) is not None}
    if what == "other-version":
        # AS AN EDITOR OPENS (a0.8.0): another version on a reachable partner, asked for a moment and no longer
        uid = resolve(body)
        C = rules()
        if not uid or not C:
            return {"unit": uid, "others": []}
        return {"unit": uid, "others": C.other_versions(uid)}
    if what == "take-version":
        C = _need(rules(), "the rules")
        uid = resolve(body)
        if not uid:
            raise ValueError("This page names nothing that syncs.")
        got = C.take_version(uid, str(body.get("partner") or ""))
        if not got.get("ok"):
            raise Refused(409, got.get("error") or "It could not be taken.")
        return got
    if what == "other-diff":
        # THE EDITOR'S BOX, "Look at the difference": what taking the partner's version would replace here, as the
        # diff files say it (lib/syncrules.py diff_of); nothing is written
        C = _need(rules(), "the rules")
        uid = resolve(body)
        if not uid:
            raise ValueError("This page names nothing that syncs.")
        got = C.other_diff(uid, str(body.get("partner") or ""))
        if not got.get("ok"):
            raise Refused(409, got.get("error") or "The difference could not be read.")
        return got
    if what == "delete-choice":
        return delete_choice(body)
    if what == "remove-here":
        B = _need(exchange(), "the exchange")
        owner = _owner(body)
        if not owner:
            raise ValueError("That is not a book, a video, a document or a deck of this device.")
        got = B.remove_here(owner)
        if not got.get("ok"):
            raise Refused(409, _why(got))
        return {"removed": owner, "partners": got.get("partners") or []}
    raise Refused(404, "No such route.")


def _owner(body):
    """The whole thing a delete box is about: {"unit"} (book:, video:, doc:, deck:) or {"kind", "id"} as the pages
    name it (a book's folder/slug, a video's id, a document's id, a deck's folder/slug) -> its unit, or None."""
    import syncunits
    uid = str(body.get("unit") or "")
    kind, ident = str(body.get("kind") or ""), str(body.get("id") or "").strip("/")
    if not uid and kind and ident:
        if kind == "video":
            uid = resolve({"path": "/youtube/v/%s/" % ident}) or ""
        elif kind in ("book", "deck"):
            uid = "%s:%s" % (kind, ident)
        elif kind == "doc":
            uid = _doc_unit(ident) or ""
    if not re.match(r"^(book|video|doc|deck):[^\s]{1,300}$", uid):
        return None
    try:
        syncunits.locate(uid)
    except KeyError:
        return None
    X = exchange()
    return X.owner_of(uid) if X else uid


def _doc_unit(doc_id):
    """A studio document's unit by the id its pages use (the library's folder names, or one flat name)."""
    import syncunits
    root = syncunits.SHELVES.get("library")
    if not root or not re.match(r"^[\w.-]{1,200}(/[\w.-]{1,200})?$", doc_id):
        return None
    if "/" in doc_id:
        return _known("doc:" + doc_id)
    try:
        for a in sorted(os.listdir(root)):
            if os.path.isdir(os.path.join(root, a, doc_id)):
                return _known("doc:%s/%s" % (a, doc_id))
    except OSError:
        return None
    return unit_known("doc", doc_id) or _known("doc:" + doc_id)


REFUSED_SAID = {"not-here": "it is not on this device", "only-copy": "this is the only copy, so removing it here "
                "would delete it", "editor": "it is open in an editor: close it first"}


def _why(got):
    w = str(got.get("why") or REFUSED_SAID.get(got.get("reason")) or "it cannot be removed from this device now")
    return w[:1].upper() + w[1:] + ("" if w.endswith(".") else ".")


def _day(at):
    """A deletion's day, for its sentence: "on 3 December" (this year), "on 3 December 2025"."""
    try:
        t = time.localtime(float(at))
    except (TypeError, ValueError, OverflowError):
        return ""
    return "on %d %s%s" % (t.tm_mday, time.strftime("%B", t),
                           "" if t.tm_year == time.localtime().tm_year else " %d" % t.tm_year)


def gone_words(B, owner):
    """A THING THAT IS NOT ON THIS DEVICE (a0.8.5), as the delete box and the thing's own delete door say it ->
    {"state": "deleted" | "elsewhere" | "unknown", "said": a sentence, "partners": [names], "by", "at"}."""
    got = {"state": "unknown"}
    if B is not None and owner:
        try:
            got = B.gone(owner)
        except Exception:                               # noqa: BLE001 -- said plainly, never a failure
            got = {"state": "unknown"}
    st = got.get("state")
    if st == "deleted":
        where = ("on " + got["by"]) if got.get("by") else "here"
        day = _day(got.get("at"))
        got["said"] = "It was already deleted %s%s." % (where, (", " + day) if day else "")
    elif st == "elsewhere":
        got["said"] = "It is not on this %s. It is on %s." % (_this(), " and ".join(got.get("partners") or [])
                                                             or "another device")
    else:
        got["said"] = "It was already gone from this %s." % _this()
    return got


def _this():
    try:
        import syncid
        return "device" if syncid.device().get("holds_little") else "computer"
    except Exception:                                   # noqa: BLE001
        return "computer"


def delete_gone(owner):
    """THE THING'S OWN DELETE DOOR, PRESSED FOR A THING THAT IS NOT HERE (a0.8.5): kept on a partner only, it is
    deleted there through sync (syncexchange.delete_elsewhere); deleted already, or unknown, nothing is done.  ->
    {"state", "said", "deleted_everywhere": bool}; never raises."""
    try:
        paired = any(not p.get("removed_you") for p in _partners())
    except Exception:                                   # noqa: BLE001
        paired = False
    B = exchange() if paired else None                  # never a sync store opened where nothing is paired
    got = gone_words(B, owner)
    got["deleted_everywhere"] = False
    if got.get("state") == "elsewhere" and B is not None:
        try:
            done = B.delete_elsewhere(owner)
        except Exception as e:                          # noqa: BLE001
            done = {"ok": False, "why": str(e)}
        if done.get("ok"):
            names = " and ".join(done.get("partners") or got.get("partners") or []) or "the other devices"
            got.update(deleted_everywhere=True,
                       said="Deleted on every device: on %s at the next sync, kept there for a day." % names)
        else:
            got["said"] += " It could not be deleted there: %s." % str(done.get("why") or "no reason given").rstrip(".")
    return got


def delete_choice(body):
    """THE DELETE BOX (a0.8.0, the owner's decision 2): what it offers.  With no partner the box stays as it was
    -> {"partners": []}.  With one -> {"owner", "partners": [names], "here": {"ok"} | {"ok": False, "why"}}: "Remove
    from this device only" is offered, or said in words why not (syncexchange.can_remove).  A thing that is not on
    this device (a0.8.5) also says which case it is: "gone": {"state": "deleted" | "elsewhere" | "unknown", "said",
    "partners", "by", "at"} -- the box then says so rather than offer what cannot be done."""
    names = [p.get("name") or p.get("id", "")[:8] for p in _partners() if not p.get("removed_you")]
    if not names:
        return {"partners": []}
    owner = _owner(body)
    B = exchange()
    out = {"owner": owner, "partners": names}
    if owner and B is not None:
        try:
            own = synclog_get(owner)
            if (own is None or own.get("deleted")) and not _here_now(owner):
                out["gone"] = {k: v for k, v in gone_words(B, owner).items() if k != "ids"}
        except Exception:                               # noqa: BLE001 -- the box as before
            pass
    # a0.8.1 (decision 13): ON A DEVICE the box is a deletion only.  Taking a thing off this device is "Leave on
    # <computer>" in its *Where it is* sheet, never one choice inside the deletion's box
    try:
        import syncid
        if syncid.device().get("holds_little"):
            out.update(here={"ok": False, "why": "", "reason": "device"}, device=True)
            return out
    except Exception:                               # noqa: BLE001
        pass
    if not owner or not B:
        out["here"] = {"ok": False, "why": "This cannot be removed from this device alone."}
        return out
    got = B.can_remove(owner)
    if not got.get("ok") and got.get("reason") in ("only-copy", "unsent"):
        # WHAT A PARTNER HOLDS IS KNOWN FROM ITS LAST ROWS: a thing it took since this device last pulled from it
        # looks like the only copy here.  A reachable partner is asked about this one thing (a short pull of it
        # alone), and the box says what is true now
        for pid in [p.get("id") for p in _partners() if not p.get("removed_you")]:
            try:
                if pid and B._reachable(pid) and not B.calls_only(pid):
                    B.sync_from(pid, only=owner, why="before the delete box")
            except Exception:                   # noqa: BLE001
                continue
        got = B.can_remove(owner)
    out["here"] = {"ok": True} if got.get("ok") else {"ok": False, "why": _why(got), "reason": got.get("reason")}
    return out


def synclog_get(uid):
    import synclog
    return synclog.get(uid)


def _here_now(owner):
    """Is the thing on the shelf this moment (made a moment ago, before any scan)?"""
    import syncunits
    try:
        u = syncunits.locate(owner)
        return u.key is None and bool(syncunits.files_of(u))
    except Exception:                                   # noqa: BLE001
        return False


def _partner(body):
    pid = str(body.get("partner") or "")
    if pid not in _names():
        raise ValueError("No partner with that id is paired here.")
    return pid


def diff_file(did):
    """(path, name) of a diff file, or None."""
    C = rules()
    if not C or not DIFF_ID.match(did or ""):
        return None
    path = C.diff_path(did)
    if not path or not os.path.isfile(path):
        return None
    return path, os.path.basename(path)


# ---------------------------------------------------------------- the pages

def _door_shut_with_partners():
    """Settings -> Network's Paired computers door shut while there are partners: sync from them is paused."""
    try:
        import network
        return not network.paired_open() and bool(_partners())
    except Exception:                                   # noqa: BLE001 -- a note never breaks the page
        return False


def page(where=""):
    may = settingspage.may(SETTING, where)
    lock = settingspage.lockline(SETTING, where, "Sync is set up on the computer only.")
    main = """<main class="settings dv-page" data-may="%(may)s">
%(doors)s
<h1 class="idx">devices</h1>
<p class="whomay">%(gate)s <span>Paired computers and devices keep one shelf between them. Pairing, the jobs and
what this computer holds are set on the computer %(name)s runs on.</span></p>
%(lock)s
<div class="dv-say" data-say role="status"></div>
<div data-first hidden></div>

<section id="this"><h2>This computer</h2>
<p class="why">The name partners see. <span data-this-fp class="addr"></span></p>
<div class="actions"><input type="text" data-name maxlength="60" aria-label="this computer's name">
<button type="button" class="plain" data-rename>Rename</button></div>
<div data-copied class="dv-sum" role="alert" hidden></div>
<div class="actions"><button type="button" class="plain" data-new-identity>This is a copy of another computer: give it
its own identity</button></div>
<div data-new-identity-confirm class="dv-sum" hidden>
<p><b>Give this computer its own identity?</b></p>
<p>A Parseh folder copied from another computer carries that computer&rsquo;s identity, so partners cannot tell the
two apart. This makes a new identity here: a new install id and a new key. The name stays.</p>
<p>The list of partners is emptied: those partners were paired with the computer this was copied from. They know its
key, not the new one, and would refuse this computer. They are not told anything, because the original computer
still syncs with them. Pair this computer with each of them again.</p>
<p>The history of changes stays. The computer this was copied from is not changed.</p>
<div class="actions"><button type="button" class="danger" data-new-identity-go>Give it its own identity</button>
<button type="button" class="plain" data-new-identity-cancel>Cancel</button></div>
</div>
</section>

<section id="partners"><h2>Paired devices</h2>
<p class="why">Each computer or device paired with this one, whether it answers now, when you last synced with it and
what it holds that this one leaves out. Sync runs by itself when both are on; &ldquo;Sync now&rdquo; asks for it at
once.</p>
<div class="dv-sum" data-door-shut role="status"%(door_hidden)s><p><b>Sync from your partners is paused.</b> The
<a href="/settings/network/">Paired computers door on Network</a> is shut, so no partner can reach this computer;
what they change waits until it is open again.</p></div>
<div data-partners></div>
<div data-identical hidden></div>
<div class="actions"><button type="button" class="plain" data-sync-all>Sync now with every partner</button></div>
</section>

<section id="pair"><h2>Pair a computer or a device</h2>
<p class="why">Show a code here. On another computer, type it with the address shown beside it; on a device, scan
it in Settings &rarr; Your computers. The code lasts fifteen minutes and is used once. Showing a code, or pairing, opens the Paired computers door on
<a href="/settings/network/">Network</a>.</p>
<div class="actions"><button type="button" class="go" data-pair-start>Show a code</button>
<button type="button" class="plain" data-pair-stop hidden>Throw the code away</button></div>
<div data-offer hidden></div>
<h3>Type a code shown on another computer</h3>
<div class="dv-enter">
<label class="fld"><span>The code</span><input type="text" data-enter-code autocomplete="off" placeholder="KP4-R7M"></label>
<label class="fld"><span>Its address</span><input type="text" data-enter-address autocomplete="off" placeholder="192.168.1.20:7654"></label>
<label class="fld"><span>Its fingerprint (optional)</span><input type="text" data-enter-fp autocomplete="off"></label>
<button type="button" class="go" data-pair-enter>Pair</button></div>
</section>

<section id="settled"><h2>Settled by sync</h2>
<p class="why">Sync asks no questions. When a thing was deleted on one device and changed on another, the change
wins and the thing comes back everywhere. When it was changed on two devices, the newer change wins; the other
version is kept here for a day and as a diff file.</p>
<div data-settled></div>
</section>

<section id="jobs"><h2>Jobs</h2>
<p class="why">Heavy work &mdash; transcribing, building a book, estimating times &mdash; one computer can lend
another. Both switches are off until you turn them on; a computer with both off still syncs.</p>
<label class="door"><input type="checkbox" data-switch="send"> <b>Send heavy jobs to paired computers</b>
<span class="said">Each heavy action then lets you choose where it runs: here, or a paired computer that accepts jobs and can do it. Nothing is sent unless you choose it.</span></label>
<label class="door"><input type="checkbox" data-switch="accept"> <b>Accept jobs from paired devices</b>
<span class="said">A partner's job runs here; the result goes back through sync.</span></label>
<p class="dv-cap" data-cap></p>
<div data-jobs></div>
</section>

<section id="holding"><h2>What this computer holds</h2>
<p class="why">Everything, unless you leave something out. Leaving a language out deletes nothing here: it stops
this computer from taking it. A thing left out shows as &ldquo;on &lt;partner&gt;&rdquo;, with a button to fetch it.</p>
<div data-langs class="dv-langs"></div>
<div data-leftout></div>
<div data-elsewhere></div>
</section>

<section id="kept"><h2>Kept for a day</h2>
<p class="why">Every version a sync replaced or deleted here stays for one day. Put one back and it becomes this
computer's change, which then syncs like any other.</p>
<div data-kept></div>
</section>

<section id="diffs"><h2>Diff files</h2>
<p class="why">The lines a newer version replaced. They stay until you delete them.</p>
<div data-diffs></div>
</section>

<section id="outofdate" data-ood-section hidden><h2>Out of date</h2>
<p class="why">Builds whose source changed through sync. Nothing rebuilds on its own: rebuild from the thing's page.</p>
<div data-ood></div>
</section>

<p class="foot">Kept in <code>config/sync/</code> on this computer. <a href="%(guide)s">Several computers, one
shelf</a>, in the guide &mdash; and sync is not a backup.</p>
</main>""" % {"doors": settingspage.settings_doors(PAGE), "gate": settingspage.gate(settingspage.door_keys(PAGE)),
              "name": settingspage.NAME, "lock": lock, "guide": esc(GUIDE), "may": "1" if may else "0",
              "door_hidden": "" if _door_shut_with_partners() else " hidden"}
    return settingspage.frame("Devices &mdash; %s settings" % settingspage.NAME,
                              '<a href="/settings/">settings</a> &middot; devices', "Devices", GUIDE, main,
                              style=STYLE, script='<script defer src="/lib/syncprogress.js"></script><script>%s</script>' % SCRIPT.replace(
                                  "__API__", json.dumps(API)).replace("__QUESTION__", json.dumps(QUESTION))
                              .replace("__DIFF__", json.dumps(DIFF)))


def question_page(qid, where=""):
    """Until a0.8.0, one question.  Sync asks none now (the owner's decision 1): an old link says so."""
    main = """<main class="settings dv-page dv-q">
<p><a href="%(page)s">&larr; Settings &rarr; Devices</a></p>
<h1 class="idx">no more questions</h1>
<p class="why" data-gone>Sync no longer asks questions. A deletion is chosen when you delete: on every device, or
on this device only. When a thing was deleted on one device and changed on another, the change wins and the thing
comes back everywhere. When it was changed on both, the newer change wins and the other is kept for a day and as a
diff file. <a href="%(page)s#settled">Settings &rarr; Devices</a> lists what sync settled this way.</p>
<p class="foot"><a href="%(guide)s">Several computers, one shelf</a>, in the guide.</p>
</main>""" % {"page": PAGE, "guide": esc(GUIDE)}
    return settingspage.frame("Devices &mdash; %s" % settingspage.NAME,
                              '<a href="/settings/">settings</a> &middot; <a href="%s">devices</a>' % PAGE,
                              "Devices", GUIDE, main, style=STYLE)


STYLE = r"""
.dv-page .whomay{display:flex;gap:8px 10px;align-items:baseline;flex-wrap:wrap;margin:.2rem 0 1rem;font-size:13.5px;color:var(--dim)}
.dv-page .whomay .gate{flex:none}
.dv-page h3{font-size:15px;margin:1rem 0 .3rem}
.dv-page .dv-say:empty{display:none}
.dv-page .dv-say{border-inline-start:3px solid var(--accent);background:var(--card);padding:8px 12px;margin:0 0 12px;font-size:13.5px;border-radius:0 8px 8px 0}
.dv-page .dv-say.bad{border-color:var(--danger,#c33)}
.dv-page .dv-list{list-style:none;margin:.3rem 0;padding:0}
.dv-page .dv-list>li{display:flex;flex-wrap:wrap;gap:.4rem .8rem;align-items:center;justify-content:space-between;padding:.5rem 0;border-bottom:1px solid var(--rule,#8883)}
.dv-page .dv-list>li .what{flex:1 1 14rem;min-width:0;overflow-wrap:anywhere}
.dv-page .dv-list>li .what small{display:block;color:var(--dim);font-size:12.5px}
.dv-page .dv-list>li .acts{display:flex;gap:.4rem;flex-wrap:wrap}
.dv-page .n{color:var(--dim);font-size:13.5px}
.dv-page .dv-enter{display:flex;flex-wrap:wrap;gap:.3rem .8rem;align-items:flex-end}
.dv-page .dv-enter .fld{flex:1 1 10rem;margin:.3rem 0}
.dv-page .dv-enter input{width:100%;box-sizing:border-box}
.dv-page .dv-offer{display:flex;flex-wrap:wrap;gap:1rem;align-items:center;margin:.8rem 0}
.dv-page .dv-offer .qr svg{width:180px;height:180px;display:block;border-radius:6px}
.dv-page .dv-langs label{display:inline-flex;gap:.3rem;align-items:center;margin:.2rem .9rem .2rem 0;font-size:14px}
.dv-page .dv-cap{font-size:13.5px;color:var(--dim)}
.dv-page .dv-sum{border:1px solid var(--accent);border-radius:8px;padding:.7rem .9rem;margin:.8rem 0;background:var(--card)}
.dv-page .dv-also{list-style:none;padding:0;margin:.4rem 0}.dv-page .dv-also li{padding:.25rem 0}
.dv-page .addr{overflow-wrap:anywhere}
.dv-page .dv-sum ul{margin:.3rem 0;padding-inline-start:1.2rem}
.dv-page pre.diff{max-height:22rem;overflow:auto;font:12.5px/1.45 ui-monospace,monospace;background:var(--boxbg,#8881);border:1px solid var(--rule);border-radius:6px;padding:.5rem .6rem;white-space:pre-wrap;overflow-wrap:anywhere;margin:.4rem 0}
.dv-page pre.diff .add{color:var(--ok,#287a3e)}
.dv-page pre.diff .del{color:var(--danger,#b3261e)}
.dv-page pre.diff .hunk{color:var(--dim)}
.dv-q .sides{display:grid;grid-template-columns:1fr 1fr;gap:1rem}
.dv-q .side{border:1px solid var(--rule);border-radius:10px;padding:.8rem .9rem;background:var(--card);min-width:0}
.dv-q .side h2{font-size:16px;margin:.1rem 0 .3rem}
.dv-q .side .when{color:var(--dim);font-size:13px;margin:0 0 .5rem}
.dv-q .side .go{width:100%;margin:.4rem 0}
.dv-q .units{margin:.3rem 0 .8rem;padding-inline-start:1.2rem}
.dv-q .done{border:1px solid var(--accent);border-radius:10px;padding:.8rem .9rem;margin:1rem 0}
.dv-page .foot a,.dv-page p a,.dv-page .why a{color:var(--link,var(--accent,#be3455));text-decoration:underline}
/* a long button wraps inside its card at 390 (a0.8.3 phase 2, review-settings 23): stronger than settingspage's
   ".settings :is(button, a).plain {white-space: nowrap}", which this rule lost to */
main.dv-page button[data-new-identity]{white-space:normal;text-align:start;max-width:100%}
.dv-page .dv-list>li[data-removed-you] .what{color:var(--danger,#b3261e)}
@media (max-width:40rem){.dv-q .sides{grid-template-columns:1fr}.dv-page .dv-list>li .acts{width:100%}
.dv-page .dv-list>li .acts>*{flex:1 1 auto}.dv-page .dv-offer .qr svg{width:160px;height:160px}}
"""

SCRIPT = r"""
(function () {
  'use strict';
  var API = __API__, DIFF = __DIFF__;
  var main = document.querySelector('main.dv-page');
  var may = main.getAttribute('data-may') === '1';
  function $(s, r) { return (r || document).querySelector(s); }
  function el(t, cls, text) { var e = document.createElement(t); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function btn(label, cls, run, attr) {
    var b = el('button', cls || 'plain', label); b.type = 'button'; b.disabled = !may;
    if (attr) b.setAttribute(attr[0], attr[1] == null ? '' : attr[1]);
    b.addEventListener('click', function () { run(b); }); return b;
  }
  function say(text, bad) { var s = $('[data-say]'); s.textContent = text || ''; s.classList.toggle('bad', !!bad); }
  function post(route, body) {
    return fetch(API + route, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                               body: JSON.stringify(body || {})})
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) {
        if (!r.ok || j.ok === false) throw new Error(j.error || ('HTTP ' + r.status)); return j; }); });
  }
  function size(n) { return n >= 1e9 ? (n / 1e9).toFixed(1) + ' GB' : n >= 1e6 ? Math.max(1, Math.round(n / 1e6)) + ' MB' : Math.max(1, Math.round(n / 1e3)) + ' KB'; }
  function when(t) {
    if (!t) return 'never';
    var d = new Date(typeof t === 'number' ? t * 1000 : t);
    if (isNaN(d)) return String(t);
    return d.toLocaleString([], {dateStyle: 'medium', timeStyle: 'short'});
  }
  // a line's time, short (a0.8.0 UX review 12): "today 04:45", "yesterday 21:10", "3 Dec, 09:02" (the year when
  // another); the same on the device's Settings -> Your computers (lib/appsettings.js)
  function short(t) {
    if (!t) return '';
    var d = new Date(t * 1000), now = new Date();
    var hm = d.toLocaleTimeString('en-GB', {hour: '2-digit', minute: '2-digit'});
    var day = function (x) { return new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime(); };
    var n = Math.round((day(now) - day(d)) / 864e5);
    if (n === 0) return 'today ' + hm;
    if (n === 1) return 'yesterday ' + hm;
    return d.toLocaleDateString('en-GB', d.getFullYear() === now.getFullYear() ? {day: 'numeric', month: 'short'}
      : {day: 'numeric', month: 'short', year: 'numeric'}) + ', ' + hm;
  }
  function diffPre(text) {
    var pre = el('pre', 'diff');
    String(text || '').split('\n').forEach(function (line, i) {
      var s = el('span', /^\+(?!\+\+)/.test(line) ? 'add' : /^-(?!--)/.test(line) ? 'del' : /^@@/.test(line) ? 'hunk' : '', line + '\n');
      pre.appendChild(s);
    });
    if (!text) pre.textContent = '(nothing)';
    return pre;
  }
  /* ---------------------------------------------------------------- Settings -> Devices */
  var names = {};
  function list(box, rows, empty, draw) {
    box.innerHTML = '';
    if (!rows || !rows.length) { box.appendChild(el('p', 'n', empty)); return; }
    var ul = el('ul', 'dv-list');
    rows.forEach(function (r) { var li = el('li'); draw(r, li); ul.appendChild(li); });
    box.appendChild(ul);
  }
  function what(li, title, small) {
    var w = el('span', 'what', title); if (small) w.appendChild(el('small', '', small)); li.appendChild(w); return w;
  }
  function acts(li) { var a = el('span', 'acts'); li.appendChild(a); return a; }

  function drawState(st) {
    var me = st.this || {};
    var n = $('[data-name]'); if (document.activeElement !== n) n.value = me.name || '';
    n.disabled = !may; $('[data-rename]').disabled = !may;
    $('[data-this-fp]').textContent = me.fingerprint ? 'Its fingerprint: ' + me.fingerprint : '';
    $('[data-new-identity]').disabled = !may;
    var cp = $('[data-copied]'); cp.innerHTML = ''; cp.hidden = !me.copied;
    if (me.copied) {
      cp.appendChild(el('p', '', 'This computer’s identity was made on ' + me.copied.made_on + ', and it now runs on ' +
        me.copied.here + ': it looks like a copy of another computer’s Parseh. Two copies with one identity cannot both ' +
        'sync. If it is a copy, give it its own identity; if it is the same computer (its system moved to a new disk, ' +
        'say), keep it.'));
      var row = el('div', 'actions');
      row.appendChild(btn('Give it its own identity…', 'go', askNewIdentity, ['data-copied-new', '']));
      row.appendChild(btn('It is the same computer', 'plain', function (b) {
        b.disabled = true;
        post('same-computer').then(function () { say('Kept: this is the same computer.'); load(); })
          .catch(function (e) { say(e.message, true); b.disabled = !may; });
      }, ['data-same-computer', '']));
      cp.appendChild(row);
    }
    names = {};
    (st.partners || []).forEach(function (p) { names[p.id] = p.name; });
    $('[data-pair-stop]').hidden = !st.pairing;
    $('[data-door-shut]').hidden = st.door !== false || !(st.partners || []).length;
    return st;
  }
  function alsoOn(p, li) {
    var old = li.querySelector('[data-also-box]');
    if (old) { old.remove(); return; }
    var box = el('div', 'dv-sum');
    box.setAttribute('data-also-box', p.id);
    box.appendChild(el('p', '', 'Tick what ' + p.name + ' takes at its next call. What it holds already is ticked and greyed.'));
    li.appendChild(box);
    post('wish-list', {partner: p.id}).then(function (j) {
      var ul = el('ul', 'dv-also');
      (j.things || []).forEach(function (t) {
        var lab = el('label');
        var i = el('input'); i.type = 'checkbox'; i.value = t.owner; i.checked = t.there || t.asked; i.disabled = t.there;
        i.setAttribute('data-also', t.owner);
        lab.appendChild(i);
        lab.appendChild(document.createTextNode(' ' + t.title + ' · ' + t.kind + (t.lang ? ' · ' + t.lang : '') + (t.there ? ' · on ' + p.name : t.asked ? ' · at its next call' : '')));
        var row = el('li'); row.appendChild(lab); ul.appendChild(row);
      });
      if (!(j.things || []).length) ul.appendChild(el('li', '', 'This computer holds no book, video, document or deck yet.'));
      box.appendChild(ul);
      var row = el('div', 'actions');
      row.appendChild(btn('Put them on ' + p.name, 'go', function () {
        var owners = Array.prototype.map.call(box.querySelectorAll('input[data-also]:checked:not(:disabled)'), function (i) { return i.value; });
        post('wish', {partner: p.id, owners: owners}).then(function (r) {
          say(owners.length + ' go to ' + p.name + ' at its next call.'); box.remove(); load();
        }).catch(function (e) { say(e.message, true); });
      }, ['data-also-go', p.id]));
      box.appendChild(row);
    }).catch(function (e) { say(e.message, true); });
  }
  // how the last sync with a partner ended, in words (a0.8.3): a good one says what came, a failed one says why and
  // when the one before went through; a good sync clears an earlier failure (syncexchange.status: "last_ok" is the
  // last that went through, "last_error"/"last_error_at" the newest failure, gone once a later one went through)
  function ended(s) {
    var ok = typeof s.last_ok === 'number' ? s.last_ok : null;
    var badAt = typeof s.last_error_at === 'number' ? s.last_error_at : null;
    if (s.last_error && (!ok || !badAt || badAt >= ok)) {
      // the reason in words, without its kind ("Unreachable: ") nor the list of every address tried
      // (a0.8.3 phase 2, review-settings 20)
      return ['the last sync failed' + (badAt ? ' ' + short(badAt) : '') + ': ' +
              String(s.last_error).replace(/^(Unreachable|Refused|Away): /, '').replace(/ \(.*\)$/, '').replace(/\.$/, ''),
              ok ? 'the one before succeeded ' + short(ok) : 'none has succeeded yet'];
    }
    if (!ok) return ['not synced yet'];
    var l = s.last || {}, left = [];
    var waiting = (l.held || []).length + (l.waiting || []).length, failed = Object.keys(l.failed || {}).length;
    if (waiting) left.push(waiting + ' waiting');
    if (failed) left.push(failed + ' not taken');
    return ['synced ' + short(ok) + ' · ' + (left.length ? left.join(', ') : 'all received')];
  }
  function drawPartners(st, ov) {
    var status = (ov.status || {}).partners || {};
    var held = {};
    (ov.elsewhere || []).forEach(function (e) { (e.partners || []).forEach(function (p) { held[p.id] = (held[p.id] || 0) + 1; }); });
    list($('[data-partners]'), st.partners, 'Nothing is paired yet: pair a computer or a device below.', function (p, li) {
      li.setAttribute('data-partner', p.id);
      var s = status[p.id] || {};
      var dv = p.device || {};
      // each row says what it is (UX review 13): a device (the app) only calls; a computer answers too
      li.setAttribute('data-kind', dv.calls_only ? 'device' : 'computer');
      var reach = p.reachable === true ? 'answers now' : p.reachable === false ? 'does not answer now' : 'not tried yet';
      if (dv.calls_only) {
        // a partner that only calls is never called: its silence is "away", never "does not answer"
        li.setAttribute('data-calls-only', '');
        if (p.away) li.setAttribute('data-away', '');
        // one style of time on a line (review-settings 25): "today 15:44", as the sync's own
        reach = (p.away ? 'away: it last called ' : 'it called ') + (typeof p.last_seen === 'number' ? short(p.last_seen) : when(p.last_seen)) +
                ' · it only calls: it syncs when it calls this computer';
      }
      var bits = [reach].concat(ended(s));
      if (s.state === 'running') bits.push('syncing now');
      if (held[p.id]) bits.push('holds ' + held[p.id] + ' thing' + (held[p.id] === 1 ? '' : 's') + ' this computer leaves out');
      if (dv.send_only) bits.push('send only: it never takes jobs');
      if (dv.holds_little) bits.push('holds little: it leaves things out unless asked');
      // a0.8.1: what the device said it holds at its last call, and what waits for its next one
      var dh = (ov.device_holds || {})[p.id] || {};
      // said as a sentence a person reads (review-settings 25): never "holds 0 of 0 · 1 KB"
      if (dh.n != null) {
        var whole = ov.whole_n || dh.n;
        bits.push(!whole ? 'it holds nothing of this computer’s yet'
                  : 'it holds ' + dh.n + ' of the ' + whole + ' thing' + (whole === 1 ? '' : 's') + ' here' +
                    (dh.bytes ? ', ' + size(dh.bytes) : ''));
      }
      if ((dh.wishes || []).length) bits.push(dh.wishes.length + ' to take at its next call');
      if (p.removed_you) {
        li.setAttribute('data-removed-you', '');
        bits.unshift((p.removed_you.by || p.name) + ' removed this computer on ' + when(p.removed_you.at) +
                     ': it no longer syncs with it');
      }
      bits.unshift(dv.calls_only ? 'a device' : 'a computer');
      what(li, p.name, bits.join(' · '));
      var a = acts(li);
      if (p.removed_you) {
        a.appendChild(btn('Remove it here too', 'danger', function (b) {
          b.disabled = true;
          post('remove', {id: p.id}).then(function () { say(p.name + ' was removed here too.'); load(); })
            .catch(function (e) { say(e.message, true); b.disabled = !may; });
        }, ['data-remove-too', p.id]));
        return;
      }
      if (dv.calls_only) {
        // a0.8.1: "Also on <device>…" -- what this computer puts on it, taken at its next call
        a.appendChild(btn('Also on ' + p.name + '…', 'plain', function () { alsoOn(p, li); }, ['data-also-on', p.id]));
        // nothing here calls it: no "Sync now", no "make identical" (both ask it first)
        a.appendChild(btn('Remove…', 'danger', function () {
          if (!confirm('Remove ' + p.name + '? It can no longer sync with this computer until you pair them again. ' +
                       'It only calls, so it learns it at its next call.')) return;
          post('remove', {id: p.id}).then(function () { say(p.name + ' was removed; it learns it at its next call.'); load(); })
            .catch(function (e) { say(e.message, true); });
        }, ['data-remove', p.id]));
        return;
      }
      a.appendChild(btn('Sync now', 'plain', function (b) {
        b.disabled = true; post('sync-now', {partner: p.id}).then(function () { say('Syncing with ' + p.name + '…'); setTimeout(load, 1500); })
          .catch(function (e) { say(e.message, true); }).then(function () { b.disabled = !may; });
      }, ['data-sync', p.id]));
      a.appendChild(btn('Make this computer identical to ' + p.name + '…', 'plain', function () { identical(p); }, ['data-identical-ask', p.id]));
      // "Remove…": it asks first, and the device's Your computers says the same word (review-settings 24)
      a.appendChild(btn('Remove…', 'danger', function () {
        if (!confirm('Remove ' + p.name + '? It can no longer sync with this computer until you pair them again. ' +
                     p.name + ' is told, if it answers.')) return;
        say('Removing ' + p.name + '…');
        post('remove', {id: p.id}).then(function (j) {
          say(j.told === false ? p.name + ' was removed here, but it could not be told (' + (j.why || 'no answer') +
                                 '): it is refused from now on, and it can be removed there too.'
              : j.told ? p.name + ' was removed, and told so.' : p.name + ' was removed.', j.told === false);
          load();
        }).catch(function (e) { say(e.message, true); });
      }, ['data-remove', p.id]));
    });
    var first = $('[data-first]');
    first.innerHTML = '';
    // the first sync's offer goes once a sync with a computer went through (review-settings 22): a page that says
    // "synced today · all received" never also says the first sync is still to come
    var status_ = (ov.status || {}).partners || {};
    var computers = (st.partners || []).filter(function (p) { return !(p.device || {}).calls_only && !p.removed_you; });
    var synced = computers.some(function (p) { return typeof (status_[p.id] || {}).last_ok === 'number'; });
    first.hidden = !(ov.holds_nothing && computers.length && !synced);
    if (!first.hidden) {
      var box = el('div', 'dv-sum');
      box.appendChild(el('p', '', 'This computer holds nothing yet. Its first sync can make it identical to a partner:'));
      var row = el('div', 'actions');
      computers.forEach(function (p) {
        row.appendChild(btn('Make it identical to ' + p.name + '…', 'go', function () { identical(p); }, ['data-first-identical', p.id]));
      });
      box.appendChild(row); first.appendChild(box);
    }
  }
  function identical(p) {
    var box = $('[data-identical]');
    box.hidden = false; box.innerHTML = ''; box.className = 'dv-sum';
    box.scrollIntoView({block: 'nearest'});
    box.appendChild(el('p', 'n', 'Working out what would change…'));
    post('identical-summary', {partner: p.id}).then(function (j) {
      var s = j.summary || {};
      box.innerHTML = '';
      box.setAttribute('data-summary', p.id);
      box.appendChild(el('h3', '', 'Make this computer identical to ' + p.name));
      box.appendChild(el('p', '', 'This computer takes ' + p.name + '’s state; ' + p.name + ' is not changed. ' +
        'Your settings here, what this computer holds and its partners stay.'));
      var ul = el('ul');
      ul.appendChild(el('li', '', (s.replace || 0) + ' replaced, ' + (s.add || 0) + ' added, ' + (s.delete || 0) + ' deleted here.'));
      if ((s.jobs || []).length) ul.appendChild(el('li', '', 'Jobs cancelled: ' + s.jobs.map(function (x) { return x.title || x.id || x; }).join(', ') + '.'));
      box.appendChild(ul);
      if ((s.lost || []).length) {
        box.appendChild(el('p', '', 'This computer’s own changes that will be lost (written as one diff file, and kept for a day):'));
        var lost = el('ul'); lost.setAttribute('data-lost', '');
        s.lost.forEach(function (u) { lost.appendChild(el('li', '', u.title || u.unit)); }); box.appendChild(lost);
      } else box.appendChild(el('p', 'n', 'No change made here will be lost.'));
      var row = el('div', 'actions');
      row.appendChild(btn('Make it identical', 'go', function (b) {
        b.disabled = true; say('Making this computer identical to ' + p.name + '…');
        post('make-identical', {partner: p.id}).then(function (r) {
          box.innerHTML = '';
          box.appendChild(el('p', '', 'This computer is now identical to ' + p.name + '. What it replaced is kept for a day.'));
          if (r.diff_id) {
            var a = el('a', 'plain', 'Download the lost changes as a diff'); a.href = DIFF + encodeURIComponent(r.diff_id) + '?download=1';
            a.setAttribute('download', ''); box.appendChild(a);
          }
          say(''); load();
        }).catch(function (e) { b.disabled = false; say(e.message, true); });
      }, ['data-identical-go', p.id]));
      row.appendChild(btn('Cancel', 'plain', function () { box.hidden = true; box.innerHTML = ''; }));
      box.appendChild(row);
    }).catch(function (e) { box.hidden = true; say(e.message, true); });
  }
  function drawSettled(ov) {
    var rows = ov.settled;
    list($('[data-settled]'), rows, rows ? 'Nothing so far.' : 'The rules of sync are not in this version yet.', function (e, li) {
      li.setAttribute('data-settled', e.id);
      li.setAttribute('data-settled-what', e.what);
      // the words are the server's (devicespage.settled_said), the same as on a device's Settings -> Your computers
      var line = e.said || (e.title || e.unit), small = short(e.at);
      if (e.what === 'back' && e.units > 1) small += ' · ' + e.units + ' parts';
      what(li, line, small);
      var a = acts(li);
      var kept = e.kept && (ov.kept || []).some(function (k) { return k.id === e.kept; });
      if (kept) a.appendChild(btn('Put this computer’s back', 'plain', function (b) {
        b.disabled = true;
        post('put-back', {id: e.kept}).then(function () { say((e.title || e.unit) + ' is back, as this computer’s change.'); load(); })
          .catch(function (x) { b.disabled = false; say(x.message, true); });
      }, ['data-settled-put-back', e.kept]));
      if (e.diff) { var v = el('a', 'plain', 'Read the diff'); v.href = DIFF + encodeURIComponent(e.diff); v.target = '_blank';
                    v.setAttribute('data-settled-diff', e.diff); a.appendChild(v); }
      a.appendChild(btn('Dismiss', 'plain', function () {
        post('settled-drop', {id: e.id}).then(load).catch(function (x) { say(x.message, true); });
      }, ['data-settled-drop', e.id]));
    });
  }
  var CAP = {whisper: 'Whisper', latex: 'LaTeX', aligners: 'aligners', analyzers: 'analyzers', gpu: 'a graphics card'};
  var STATE = {waiting: 'waiting', taken: 'taken', running: 'running', done: 'done', failed: 'failed', cancelled: 'cancelled', abandoned: 'abandoned'};
  function drawJobs(ov) {
    var sw = ov.switches;
    Array.prototype.forEach.call(document.querySelectorAll('[data-switch]'), function (c) {
      c.disabled = !may || !sw; if (sw) c.checked = !!sw[c.getAttribute('data-switch')];
    });
    var cap = ov.capabilities || null;
    $('[data-cap]').textContent = cap ? 'This computer can run: ' + (Object.keys(CAP).filter(function (k) { return cap[k]; })
      .map(function (k) { return CAP[k]; }).join(', ') || 'none of the heavy tools') + '.' : '';
    list($('[data-jobs]'), ov.jobs, sw ? 'No job, sent or taken.' : 'Jobs are not in this version yet.', function (j, li) {
      li.setAttribute('data-job', j.id);
      var bits = [STATE[j.state] || j.state, 'asked by ' + (j.asked_by_name || j.asked_by || 'this computer')];
      if (j.taken_by) bits.push('taken by ' + (j.taken_by_name || j.taken_by));
      if (j.reason) bits.push(j.reason);
      if (j.at) bits.push(when(j.at));
      what(li, j.title || j.kind, bits.join(' · '));
      if (['waiting', 'taken', 'running'].indexOf(j.state) >= 0)
        acts(li).appendChild(btn('Cancel', 'plain', function () {
          post('job-cancel', {id: j.id}).then(load).catch(function (e) { say(e.message, true); });
        }, ['data-cancel', j.id]));
    });
  }
  function drawHolding(ov) {
    var h = (ov.holding || {}).leave_out || {languages: [], units: []};
    var box = $('[data-langs]'); box.innerHTML = '';
    if (!ov.holding) { box.appendChild(el('p', 'n', 'What this computer holds is set once the exchange is here.')); }
    else (ov.languages || []).forEach(function (L) {
      var lab = el('label'); var c = el('input'); c.type = 'checkbox'; c.checked = h.languages.indexOf(L.folder) < 0;
      c.disabled = !may; c.setAttribute('data-hold-lang', L.folder);
      c.addEventListener('change', function () {
        var out = Array.prototype.filter.call(document.querySelectorAll('[data-hold-lang]'), function (x) { return !x.checked; })
          .map(function (x) { return x.getAttribute('data-hold-lang'); });
        post('holding', {languages: out}).then(function () { say('Kept: what this computer holds.'); load(); }).catch(function (e) { say(e.message, true); });
      });
      lab.appendChild(c); lab.appendChild(document.createTextNode(L.name)); box.appendChild(lab);
    });
    list($('[data-leftout]'), (h.units || []).map(function (u) { return {unit: u}; }), '', function (r, li) {
      what(li, 'Left out: ' + r.unit);
      acts(li).appendChild(btn('Hold it again', 'plain', function () {
        post('holding', {units: h.units.filter(function (x) { return x !== r.unit; })}).then(load).catch(function (e) { say(e.message, true); });
      }));
    });
    if (!(h.units || []).length) $('[data-leftout]').innerHTML = '';
    list($('[data-elsewhere]'), ov.elsewhere, '', function (e, li) {
      li.setAttribute('data-elsewhere', e.unit);
      what(li, e.title || e.unit, 'on ' + (e.partners || []).map(function (p) { return p.name; }).join(', '));
      var a = acts(li);
      (e.partners || []).forEach(function (p) {
        a.appendChild(btn('Fetch from ' + p.name, 'plain', function (b) {
          b.disabled = true; say('Fetching ' + (e.title || e.unit) + ' from ' + p.name + '…');
          post('fetch', {unit: e.unit, partner: p.id}).then(function () { say('Fetched; it is held here from now on.'); load(); })
            .catch(function (x) { b.disabled = false; say(x.message, true); });
        }, ['data-fetch', e.unit]));
      });
    });
    if (!(ov.elsewhere || []).length) $('[data-elsewhere]').innerHTML = '';
  }
  var WHY = {incoming: 'replaced by a change from', choice: 'not kept in a choice with', deletion: 'deleted, as was done on', identical: 'replaced making this identical to', newer: 'replaced by a newer version from'};
  function drawKept(ov) {
    list($('[data-kept]'), ov.kept, 'Nothing was replaced in the last day.', function (k, li) {
      li.setAttribute('data-kept', k.id);
      what(li, k.title || k.unit, (WHY[k.why] || k.why || '') + (k.partner ? ' ' + (names[k.partner] || k.partner) : '') +
           ' · ' + when(k.at) + (k.until ? ' · kept until ' + when(k.until) : ''));
      acts(li).appendChild(btn('Put back', 'plain', function (b) {
        b.disabled = true;
        post('put-back', {id: k.id}).then(function () { say((k.title || k.unit) + ' is back, as this computer’s change.'); load(); })
          .catch(function (e) { b.disabled = false; say(e.message, true); });
      }, ['data-put-back', k.id]));
    });
  }
  function drawDiffs(ov) {
    list($('[data-diffs]'), ov.diffs, 'No diff file.', function (d, li) {
      li.setAttribute('data-diff', d.id);
      what(li, d.title || d.unit || d.id, when(d.at) + (d.size != null ? ' · ' + d.size + ' bytes' : ''));
      var a = acts(li);
      var v = el('a', 'plain', 'Read'); v.href = DIFF + encodeURIComponent(d.id); v.target = '_blank'; a.appendChild(v);
      var dl = el('a', 'plain', 'Download'); dl.href = DIFF + encodeURIComponent(d.id) + '?download=1'; dl.setAttribute('download', ''); a.appendChild(dl);
      a.appendChild(btn('Delete', 'danger', function () {
        post('diff-delete', {id: d.id}).then(load).catch(function (e) { say(e.message, true); });
      }, ['data-diff-delete', d.id]));
    });
  }
  function drawOod(ov) {
    var rows = ov.out_of_date || [];
    $('[data-ood-section]').hidden = !rows.length;
    list($('[data-ood]'), rows, '', function (o, li) { what(li, o.title || o.unit, o.what || 'built from an older source'); });
  }
  function load() {
    if (!may) { say('Sync is set up on the computer itself.'); return Promise.resolve(); }
    return Promise.all([post('state'), post('overview')]).then(function (r) {
      var st = drawState(r[0]), ov = r[1];
      drawPartners(st, ov); drawSettled(ov); drawJobs(ov); drawHolding(ov); drawKept(ov); drawDiffs(ov); drawOod(ov);
      main.setAttribute('data-loaded', String(Date.now()));
    }).catch(function (e) { say(e.message, true); });
  }
  window.PARSEH_DEVICES_RELOAD = load;
  function askNewIdentity() {
    var c = $('[data-new-identity-confirm]'); c.hidden = false;
    c.scrollIntoView({block: 'nearest'});
    $('[data-new-identity-go]').disabled = !may;
  }
  $('[data-new-identity]').disabled = !may;
  $('[data-new-identity]').addEventListener('click', askNewIdentity);
  $('[data-new-identity-cancel]').addEventListener('click', function () { $('[data-new-identity-confirm]').hidden = true; });
  $('[data-new-identity-go]').addEventListener('click', function () {
    var b = $('[data-new-identity-go]'); b.disabled = true;
    post('new-identity').then(function (j) {
      $('[data-new-identity-confirm]').hidden = true;
      say('This computer has its own identity now' + (j.forgot ? '; the ' + j.forgot + ' partner' +
          (j.forgot === 1 ? ' was' : 's were') + ' taken off the list: pair them again.' : '.'));
      load();
    }).catch(function (e) { say(e.message, true); }).then(function () { b.disabled = !may; });
  });
  $('[data-rename]').addEventListener('click', function () {
    post('rename', {name: $('[data-name]').value}).then(function (j) { say('This computer is called ' + j.name + '.'); load(); })
      .catch(function (e) { say(e.message, true); });
  });
  $('[data-sync-all]').disabled = !may;
  $('[data-sync-all]').addEventListener('click', function () {
    post('sync-now', {}).then(function () { say('Syncing with every partner…'); setTimeout(load, 1500); }).catch(function (e) { say(e.message, true); });
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-switch]'), function (c) {
    c.addEventListener('change', function () {
      var b = {}; b[c.getAttribute('data-switch')] = c.checked;
      post('switches', b).then(function () { say('Kept.'); }).catch(function (e) { c.checked = !c.checked; say(e.message, true); });
    });
  });
  var tick = null;
  function drawOffer(o) {
    var box = $('[data-offer]'); box.hidden = false; box.innerHTML = '';
    var wrap = el('div', 'dv-offer');
    if (o.qr_svg) { var q = el('div', 'qr'); q.innerHTML = o.qr_svg; wrap.appendChild(q); }
    var t = el('div');
    t.appendChild(el('div', 'code', o.said || o.code)).setAttribute('data-code', '');
    var left = el('p', 'left'); t.appendChild(left);
    t.appendChild(el('p', '', 'Type it on the other computer, with one of these addresses:'));
    var ul = el('ul'); (o.addresses || []).forEach(function (a) { ul.appendChild(el('li', 'addr', a)); }); t.appendChild(ul);
    if (o.fingerprint) t.appendChild(el('p', 'n', 'This computer’s fingerprint: ' + o.fingerprint));
    wrap.appendChild(t); box.appendChild(wrap);
    var ends = Date.now() + (o.left || 0) * 1000;
    clearInterval(tick);
    function show() {
      var s = Math.max(0, Math.round((ends - Date.now()) / 1000));
      left.textContent = s ? 'Lasts ' + Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2) + ' more.' : 'The code ran out.';
      if (!s) { clearInterval(tick); load(); }
    }
    show(); tick = setInterval(show, 1000);
    $('[data-pair-stop]').hidden = false;
  }
  $('[data-pair-start]').disabled = !may;
  $('[data-pair-start]').addEventListener('click', function () {
    post('pair-start').then(drawOffer).catch(function (e) { say(e.message, true); });
  });
  $('[data-pair-stop]').addEventListener('click', function () {
    post('pair-stop').then(function () { clearInterval(tick); $('[data-offer]').hidden = true; $('[data-pair-stop]').hidden = true; say('The code was thrown away.'); })
      .catch(function (e) { say(e.message, true); });
  });
  $('[data-pair-enter]').disabled = !may;
  $('[data-pair-enter]').addEventListener('click', function () {
    var b = $('[data-pair-enter]'); b.disabled = true; say('Pairing…');
    post('pair-enter', {code: $('[data-enter-code]').value.trim(), address: $('[data-enter-address]').value.trim(),
                        fingerprint: $('[data-enter-fp]').value.trim()})
      .then(function (j) {
        say('Paired with ' + ((j.partner || {}).name || 'the other computer') + '.'); $('[data-enter-code]').value = ''; load();
        if (window.ParsehBridge && ParsehBridge.wantsNotifications) ParsehBridge.wantsNotifications('pairing');
      })
      .catch(function (e) { say(e.message, true); }).then(function () { b.disabled = !may; });
  });
  load();
  setInterval(function () { if (!document.hidden) load(); }, 30000);
})();
"""
