# SPDX-License-Identifier: GPL-3.0-or-later
"""The practice pack comes with the sync (a0.8.0, the brief's workstream 6.2; docs/sync.md "Practice packs
ride the pull", docs/words.md "The pack on a device").

A pack is assembled on a computer only (lib/wordpack.py's build).  A device -- an install in the app mode
(lib/appmode.py) -- never builds one: it gets the pack of a computer it is paired with.  A computer may get one too
(a0.8.2, the owner: "a computer connected to another who built [a pack] should be able to acquire it the same way an
android device would"): on the same tap, and from then on that pack follows the computer it came from exactly as
a device's does.  A pack a computer built itself never follows anybody: it is replaced only by a tap of the owner's
(Take <computer>'s pack instead) or by building it again.

    COMPUTER SIDE    offered()       {pair: {"sha", "size", "made_at", "format", "lang", "gloss"}} of every pack
                                     here this Parseh reads; rides sync.have's answer as "word_packs" and answers
                                     the small op sync.packs.  {} on a device: never a device's pack to anyone.
                     local_file(sha) the pack here whose content has that sha256, for sync.blob / sync.blobs.
    RECEIVING SIDE   after_pull(pull, have)   (a device, or a computer since a0.8.2) at the end of every pull from a computer (lib/syncexchange.py
                                     Pull.run, after the builds): what that computer offers is written down, and
                                     every pack here that CAME FROM IT is replaced when its pack is newer (made_at),
                                     of this format and of this very pair -- fetched by sync.blob in chunks, then
                                     wordjobs.install's checks and one os.replace.  No question; one line under
                                     "Settled by sync" on Devices, with the size (a pack fetched on the page's
                                     tap has none there: nothing was settled); a refusal (room, mobile data, a
                                     language this device leaves out) is one line too, and tried at the next sync.
                     offers(code, gloss)      the paired computers that offered this pair at their last sync,
                                     with the size, for the device's Words page.
                     start_get(code, gloss, partner)  the page's tap: a task that asks that computer (sync.packs),
                                     fetches its pack and installs it.  From then on the sync keeps it up to date.
                     newer(code, gloss, meta) why the pack here is behind its computer's, or "" (wordjobs.pack_state).

Never: a device's pack to anybody (a device offers nothing), a pack a computer built replaced by a sync (only a
pack that came from a computer follows it: meta `fetched_from_id`), a build started by a sync (the computer's pack
is sent as it is -- even one it calls behind -- and none is made for the asking).  A pair removed on the device
is a pair it does not have: nothing replaces it by itself.  A word's schedule is keyed by the word, so a
replaced pack leaves progress as it was.

Standard library only; wordjobs, wordpack, syncexchange and the rest are imported where they are used.
"""
import contextlib
import hashlib
import json
import os
import sqlite3
import threading
import time

HEARD = "word-packs.json"      # config/sync/word-packs.json: what each computer offered at its last sync
PARTS = "packs"                # config/sync/packs/<sha>.part: a pack on its way, continued from its size
ROOM_FACTOR = 2                # a pack arrives beside the old one: twice its size must be free
_LOCK = threading.Lock()
_SHAS = {}                     # path -> ((mtime_ns, size), sha): a 30 MB pack is hashed once per version
_GETTING = {}                  # pair -> task id of a tap's fetch running now
_FETCHING = set()              # the shas whose part is being written now: never swept under the fetch (a0.8.3)
RESUME_KIND = "words-pack-get" # a tap's fetch a restart cut goes on by itself, from its part (lib/tasks.py)
SILENT_SAY = 6                 # s with no piece arriving before a tap's fetch says its computer is silent (B 5)


# ------------------------------------------------------------------ which side
def is_device():
    """True in the app mode: this install is a device (a phone's browser on a computer's Parseh is the computer)."""
    try:
        import appmode
        return appmode.on()
    except Exception:                                   # noqa: BLE001 -- no app mode here: a computer
        return False


def _home():
    import synclog
    return synclog.home()


def _pair_name(code, gloss):
    return "%s-%s" % (code, gloss)


# ------------------------------------------------------------------ the computer's side
def _sha(path):
    st = os.stat(path)
    key = (st.st_mtime_ns, st.st_size)
    with _LOCK:
        got = _SHAS.get(path)
        if got and got[0] == key:
            return got[1]
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    sha = h.hexdigest()
    with _LOCK:
        _SHAS[path] = (key, sha)
    return sha


def _meta(path):
    try:
        c = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    except sqlite3.Error:
        return None
    try:
        return {r[0]: r[1] for r in c.execute("SELECT key, value FROM meta")}
    except sqlite3.Error:
        return None
    finally:
        c.close()


def offered():
    """Every pack on this computer that a device of this version reads -> {pair: {"sha", "size", "made_at",
    "format", "lang", "gloss"}}.  `made_at` is the file's time (when this computer wrote it); a device compares
    it with the one it keeps in its copy's meta.  A device offers nothing."""
    if is_device():
        return {}
    import wordjobs
    import wordpack
    out = {}
    for name, path in wordjobs._packs():
        with contextlib.suppress(OSError, sqlite3.Error):
            meta = _meta(path)
            if not meta or meta.get("format") != str(wordpack.PACK_FORMAT):
                continue
            code, _, gloss = name.rpartition("-")
            # A PACK THIS COMPUTER FETCHED is offered at the time the computer that MADE it wrote it (its meta
            # made_at), not at the time it arrived here: else its copy would look newer than the maker's own
            # pack to every partner, and a device or computer would be told to take it in its place
            made = _made(meta) if meta.get("fetched_from_id") else 0.0
            sha = _sha(path)
            # `origin_sha`: the sha of the pack as its maker built it (a copy's own bytes differ: its meta says where
            # it came from), by which every install knows a copy for the same pack (offers)
            out[name] = {"sha": sha, "origin_sha": (meta.get("source_sha") if made else "") or sha,
                         "size": os.path.getsize(path),
                         "made_at": made or os.path.getmtime(path),
                         "format": meta.get("format"), "lang": code, "gloss": gloss}
    return out


def rows():
    """What sync.have's answer carries ({"word_packs": offered()}), {} when there is nothing to say."""
    got = offered()
    return {"word_packs": got} if got else {}


def local_file(sha):
    """The pack on this computer whose content has this sha256 now, or None (and always None on a device)."""
    if is_device() or not isinstance(sha, str) or len(sha) != 64:
        return None
    import wordjobs
    for _name, path in wordjobs._packs():
        with contextlib.suppress(OSError):
            if _sha(path) == sha:
                return path
    return None


def op_packs(partner, payload, body):
    """sync.packs: what this computer offers, alone (a device's tap asks it before it fetches)."""
    return {"ok": True, "word_packs": offered()}, None


# ------------------------------------------------------------------ the device's notes
def _heard_path():
    return os.path.join(_home(), HEARD)


def _read():
    try:
        with open(_heard_path(), encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError):
        doc = {}
    if not isinstance(doc, dict):
        doc = {}
    doc.setdefault("heard", {})
    doc.setdefault("held", {})
    return doc


def _write(doc):
    import storeguard
    os.makedirs(os.path.dirname(_heard_path()), exist_ok=True)
    storeguard.write_json(_heard_path(), doc)


def heard():
    """{partner id: {"at", "packs": {pair: row}}}: what each computer offered at its last sync with this device."""
    return _read()["heard"]


def held(code, gloss):
    """Why the last sync did not bring a newer pack of this pair ({"why", "partner", "size", "at"}), or None."""
    return _read()["held"].get(_pair_name(code, gloss))


def _note(partner, entry):
    """One line on Settings -> Devices, "Settled by sync" (lib/syncrules.py note_settled)."""
    try:
        import syncexchange
        syncexchange._settled(partner, entry)
    except Exception as e:                              # noqa: BLE001 -- a line never stops sync
        print("!! sync: the pack's line failed: %s" % e, flush=True)


def _drop_line(partner, unit, what):
    with contextlib.suppress(Exception):
        import syncrules
        syncrules.settled_drop(syncrules._settle_id(unit, partner, what))


def _unit(code, gloss):
    """The name a pack's line on Devices goes by (no unit of the change log: a pack is never one)."""
    return "wordpack:%s" % _pair_name(code, gloss)


def _title(code, gloss):
    import wordjobs
    return "The %s practice pack" % wordjobs.pair_words(code, gloss)


# ------------------------------------------------------------------ the rules for large things
def free_bytes():
    """Bytes free where packs go."""
    import lookuppage
    import wordpack
    return lookuppage.disk_free(wordpack.CORPUS_DIR)


def _size_words(n):
    n = float(n or 0)
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1000 or unit == "GB":
            return ("%d %s" % (n, unit)) if unit == "bytes" else ("%.1f %s" % (n, unit)).replace(".0 ", " ")
        n /= 1000.0
    return "%d bytes" % n


def _here():
    return "this device" if is_device() else "this computer"


def refusal(code, gloss, size, pressed=False):
    """Why a pack of `size` bytes may not come now, in words, or "".  The rules sync already has for large things:
    what this device holds (a language it leaves out), mobile data (lib/metered.py: never by itself over a metered
    network unless the setting says it may; a tap is never held back), and the room (it arrives beside the old
    pack: twice its size free)."""
    import languages
    try:
        import syncexchange
        L = languages.get_or_default(code.partition(".")[0])
        if L.folder in syncexchange.holding()["leave_out"]["languages"]:
            return "%s leaves %s out (Settings → %s)" % (
                _here(), L.name, "What this device holds" if is_device() else "Devices, What this computer holds")
    except Exception:                                   # noqa: BLE001 -- unreadable: nothing is left out
        pass
    if not pressed:
        try:
            import metered
            if metered.is_metered() and not metered.allowed():
                return _here() + " is on mobile data, and large downloads wait for Wi-Fi " \
                       "(Settings → Network, resume large downloads on mobile data)"
        except Exception:                               # noqa: BLE001
            pass
    try:
        free = free_bytes()
    except OSError:
        free = None
    if free is not None and free < ROOM_FACTOR * int(size or 0):
        return "there is too little room on %s (the pack needs about %s free while it arrives, and %s " \
               "are free)" % (_here(), _size_words(ROOM_FACTOR * int(size or 0)), _size_words(free))
    return ""


# ------------------------------------------------------------------ fetching one pack
def _fetch(call, row, progress=None, cancel=None):
    """The pack named by `row` ({"sha", "size"}) fetched through sync.blob in chunks -> a checked local path.
    A cut fetch goes on from its part at the next try."""
    import syncexchange as X
    sha = str(row.get("sha") or "")
    if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
        raise X.Failed("a pack named by something that is not a sha256")
    d = os.path.join(_home(), PARTS)
    os.makedirs(d, exist_ok=True)
    final = os.path.join(d, sha + ".pack")
    if os.path.isfile(final):
        return final
    part = os.path.join(d, sha + ".part")
    with _LOCK:
        _FETCHING.add(sha)
    try:
        return _fetch_part(call, sha, part, final, progress, cancel)
    finally:
        with _LOCK:
            _FETCHING.discard(sha)


def _part_size(row):
    """The bytes of the pack named by `row` already here (its part, from a fetch that was stopped or cut), or 0."""
    sha = str((row or {}).get("sha") or "")
    if len(sha) != 64:
        return 0
    try:
        return os.path.getsize(os.path.join(_home(), PARTS, sha + ".part"))
    except OSError:
        return 0


def _fetch_part(call, sha, part, final, progress, cancel):
    import syncexchange as X
    offset = os.path.getsize(part) if os.path.isfile(part) else 0
    size = None
    with open(part, "ab") as fh:
        while size is None or offset < size:
            if cancel and cancel():
                raise X.Failed("stopped")
            meta, data = call("sync.blob", {"sha": sha, "offset": offset, "length": X.CHUNK})
            if not meta.get("ok"):
                raise X.Failed("the pack: %s" % (meta.get("error") or "refused"))
            size = int(meta.get("size") or 0)
            data = data or b""
            if hashlib.sha256(data).hexdigest() != meta.get("chunk"):
                raise X.Failed("the pack: a piece arrived damaged")
            if not data and offset < size:
                raise X.Failed("the pack: the computer sent nothing")
            fh.write(data)
            fh.flush()
            offset += len(data)
            if progress:
                progress(offset, size)
        os.fsync(fh.fileno())
    if _sha(part) != sha:
        os.unlink(part)
        raise X.Failed("the pack: what arrived does not match its name")
    os.replace(part, final)
    return final


def _install(path, code, gloss, partner, row):
    import wordjobs
    import syncrules
    try:
        return wordjobs.install(path, code, gloss, built_on=syncrules.partner_name(partner), built_by=partner,
                                made_at=row.get("made_at") or 0,
                                source_sha=row.get("origin_sha") or row.get("sha") or "")
    finally:
        with contextlib.suppress(OSError):
            os.unlink(path)


def _sweep_parts(keep=()):
    """The parts no computer offers any more go.  A part being written now, and one of a pack a computer still
    offers (a tap's fetch cut by a restart or a Stop goes on from it), stay: a0.8.3 item 7 -- a pull in the middle
    of a tap's fetch (the app syncs when a page is left) swept the part under it, so the fetch failed and the next
    tap began from zero."""
    d = os.path.join(_home(), PARTS)
    try:
        names = os.listdir(d)
    except OSError:
        return
    keep = set(keep)
    with _LOCK:
        keep |= _FETCHING
        for rec in _read()["heard"].values():
            for row in ((rec or {}).get("packs") or {}).values():
                if isinstance(row, dict) and row.get("sha"):
                    keep.add(str(row["sha"]))
    for n in names:
        if n.split(".")[0] not in keep:
            with contextlib.suppress(OSError):
                os.unlink(os.path.join(d, n))


def _fits(row, code, gloss):
    """A computer's pack this device reads, of this very pair."""
    import wordpack
    return isinstance(row, dict) and str(row.get("format")) == str(wordpack.PACK_FORMAT) \
        and row.get("lang") == code and row.get("gloss") == gloss


def _made(meta):
    try:
        return float((meta or {}).get("made_at") or 0)
    except (TypeError, ValueError):
        return 0.0


def newer(code, gloss, meta):
    """Why the pack here (its meta) is behind the pack of the computer it came from, as that computer said at its
    last sync, or "" -- with why the last sync did not bring it, when it did not."""
    pid = (meta or {}).get("fetched_from_id")
    if not pid:
        return ""
    row = ((heard().get(pid) or {}).get("packs") or {}).get(_pair_name(code, gloss))
    if not _fits(row, code, gloss) or float(row.get("made_at") or 0) <= _made(meta):
        return ""
    who = (meta or {}).get("fetched_from") or "the computer it came from"
    h = held(code, gloss)
    if h and h.get("why"):
        return "%s has a newer one, which did not come with the last sync: %s" % (who, h["why"])
    return "%s has a newer one: it comes with the next sync" % who


def after_pull(pull, have):
    """The step at the end of a pull from a computer, on a device and (a0.8.2) on a computer alike -> [{"pair",
    "what": "replaced" | "held", ...}].  Only a pack that came from that computer is replaced; one built here never is."""
    import syncexchange as X
    import wordjobs
    partner = pull.partner
    theirs = have.get("word_packs") if isinstance(have.get("word_packs"), dict) else {}
    with _LOCK:
        doc = _read()
        doc["heard"][partner] = {"at": time.time(), "packs": theirs}
        _write(doc)
    out, keep = [], set()
    for name, path in wordjobs._packs():
        meta = _meta(path) or {}
        if meta.get("fetched_from_id") != partner:
            continue                                    # a pack follows the computer it came from (brief, chosen 1)
        code, _, gloss = name.rpartition("-")
        row = theirs.get(name)
        if not _fits(row, code, gloss) or float(row.get("made_at") or 0) <= _made(meta):
            continue
        why = refusal(code, gloss, row.get("size"))
        if why:
            keep.add(str(row.get("sha")))
            _hold(partner, code, gloss, row, why)
            out.append({"pair": name, "what": "held", "why": why})
            continue
        if pull.work:
            pull.work.update(phase="receiving", title=_title(code, gloss), done=0, total=0, bytes_done=0,
                             bytes_total=int(row.get("size") or 0))

        def progress(done, total):
            if pull.work:
                pull.work.update(bytes_done=done, bytes_total=total)
        try:
            got = _fetch(pull._call, row, progress)
            _install(got, code, gloss, partner, row)
        except X.Failed as e:
            if e.transport:
                raise
            keep.add(str(row.get("sha")))
            _hold(partner, code, gloss, row, str(e))
            out.append({"pair": name, "what": "held", "why": str(e)})
            continue
        except wordjobs.WordsJobError as e:
            _hold(partner, code, gloss, row, str(e))
            out.append({"pair": name, "what": "held", "why": str(e)})
            continue
        _arrived(partner, code, gloss, row)
        out.append({"pair": name, "what": "replaced", "size": int(row.get("size") or 0)})
    _sweep_parts(keep)
    return out


def _hold(partner, code, gloss, row, why):
    with _LOCK:
        doc = _read()
        doc["held"][_pair_name(code, gloss)] = {"why": why, "partner": partner, "size": int(row.get("size") or 0),
                                                "at": time.time()}
        _write(doc)
    _note(partner, {"what": "pack-held", "unit": _unit(code, gloss), "title": _title(code, gloss),
                    "size": int(row.get("size") or 0), "why": why})


def forget_held(code, gloss):
    """A pack deleted here (wordjobs.delete): no line says any more that its newer version did not come."""
    with _LOCK:
        doc = _read()
        gone = doc["held"].pop(_pair_name(code, gloss), None)
        if gone is not None:
            _write(doc)
    if gone and gone.get("partner"):
        _drop_line(gone["partner"], _unit(code, gloss), "pack-held")


def _arrived(partner, code, gloss, row, first=False):
    with _LOCK:
        doc = _read()
        doc["held"].pop(_pair_name(code, gloss), None)
        _write(doc)
    unit = _unit(code, gloss)
    _drop_line(partner, unit, "pack-held")
    if first:
        return      # fetched on a tap: nothing was settled by sync (the pair's page says it came, a0.8.0 UX review 12)
    _note(partner, {"what": "pack", "unit": unit, "title": _title(code, gloss), "size": int(row.get("size") or 0)})


# ------------------------------------------------------------------ the device's Words page
def offers(code, gloss):
    """The paired computers that offered this pair's pack at their last sync with this install, newest pack first
    -> [{"id", "name", "size", "made_at", "heard_at"}] -- on a device and (a0.8.2) on a computer.  A computer that
    offers the very pack here (the same content: the one this computer built and another fetched from it, say) is
    left out: there is nothing to take."""
    import syncrules
    import wordpack
    mine = set()
    with contextlib.suppress(OSError, sqlite3.Error):
        path = wordpack.path_for(code, gloss)
        if os.path.isfile(path):
            mine = {_sha(path), (_meta(path) or {}).get("source_sha") or ""} - {""}
    try:
        import syncpeer
        paired = {p.get("id") for p in syncpeer.partners() if isinstance(p, dict)}
    except Exception:                                   # noqa: BLE001
        paired = None
    out = []
    for pid, rec in heard().items():
        if paired is not None and pid not in paired:
            continue                                    # a computer forgotten since
        row = (rec.get("packs") or {}).get(_pair_name(code, gloss))
        if _fits(row, code, gloss) and not ({row.get("sha"), row.get("origin_sha")} & mine):
            out.append({"id": pid, "name": syncrules.partner_name(pid), "size": int(row.get("size") or 0),
                        "made_at": row.get("made_at"), "heard_at": rec.get("at")})
    out.sort(key=lambda r: -float(r.get("made_at") or 0))
    return out


def getting(code, gloss):
    with _LOCK:
        return _GETTING.get(_pair_name(code, gloss))


def start_get(code, gloss, partner):
    """The page's tap: fetch this pair's pack from that computer, as a task (the pair's page shows its progress,
    lib/wordspage.py build_task) -> the task's id.  ValueError in words when it cannot be asked."""
    import tasks
    import wordjobs
    import wordstore
    code, gloss = wordjobs.check_pair(code, gloss)
    if not any(o["id"] == partner for o in offers(code, gloss)):
        raise ValueError("that computer has not offered this pack: sync with it first")
    name = _pair_name(code, gloss)
    import wordpack
    with _LOCK:
        tid = _GETTING.get(name)
        if tid and (tasks.get(tid) or {}).get("state") in ("running", "waiting"):
            return tid
        # one record per fetch: a stopped or failed one of this pair and computer goes on, under its id, from its part
        old = [r for r in tasks.find(kind="words", pair=wordstore.pair_name(code, gloss), get_from=partner)
               if r.get("state") in ("stopped", "failed") and not r.get("dismissed")
               and (r.get("resume") or {}).get("kind") == RESUME_KIND]
    if old:
        again = tasks.again(max(old, key=lambda r: r.get("at") or 0)["id"])
        if again:
            return again["id"]
    import syncrules
    who = syncrules.partner_name(partner)
    label = "Getting the practice pack from %s: %s" % (who, wordjobs.pair_words(code, gloss))
    rel = os.path.relpath(wordpack.path_for(code, gloss), os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    # its recipe (a0.8.3 item 7): a restart that cut it goes on by itself, Stop and Start again go on from the part
    tid = tasks.start("words", "Asking %s" % who, resume_get, expect=rel, label=label,
                      resume={"kind": RESUME_KIND, "code": code, "gloss": gloss, "partner": partner},
                      pair=wordstore.pair_name(code, gloss), get_from=partner, unit="bytes")
    with _LOCK:
        _GETTING[name] = tid
    return tid


def resume_get(t):
    """The work of a tap's fetch, at its start, after a restart and on Start again (lib/tasks.py resumer)."""
    import syncrules
    a = t.args
    code, gloss, partner = a.get("code"), a.get("gloss"), a.get("partner")
    name = _pair_name(code, gloss)
    with _LOCK:
        _GETTING[name] = t.id
    try:
        return _get(t, code, gloss, partner, syncrules.partner_name(partner))
    finally:
        with _LOCK:
            if _GETTING.get(name) == t.id:
                _GETTING.pop(name, None)


def _get(t, code, gloss, partner, who):
    import syncexchange as X
    import wordjobs
    got, _ = X._call(partner, "sync.packs", {})
    if not got.get("ok"):
        raise RuntimeError("%s did not answer: %s" % (who, got.get("error") or "refused"))
    packs = got.get("word_packs") if isinstance(got.get("word_packs"), dict) else {}
    with _LOCK:
        doc = _read()
        doc["heard"][partner] = {"at": time.time(), "packs": packs}
        _write(doc)
    row = packs.get(_pair_name(code, gloss))
    if not _fits(row, code, gloss):
        raise RuntimeError("%s no longer has a practice pack of %s" % (who, wordjobs.pair_words(code, gloss)))
    why = refusal(code, gloss, row.get("size"), pressed=True)
    if why:
        raise RuntimeError(why[:1].upper() + why[1:])
    # WHAT ARRIVED IS COUNTED FROM THE START (the phase-2 review's B 1): Start again, or a restart that cut the fetch,
    # goes on from its part -- the line says what is kept, never "1 KB of 12 MB" until the next piece arrives
    # (the line under its heading, "Getting the practice pack from …", says only what is new: B 8)
    t("Arriving", done=_part_size(row), total=int(row.get("size") or 0))

    # A COMPUTER THAT FALLS SILENT IS SAID (the phase-2 review's B 5): an unreachable computer answers nothing (it
    # does not refuse), so with no piece for SILENT_SAY seconds the line says so, and what arrived stays; the next
    # piece puts the ordinary line back
    last, quiet = [time.time()], threading.Event()

    def progress(done, total):
        last[0] = time.time()
        t("Arriving", done=done, total=total)
        t.check()                                       # Cancel on the page: the part stays for the next tap

    def watch():
        while not quiet.wait(1):
            waited = time.time() - last[0]
            if waited >= SILENT_SAY and t.record.get("state") == "running":
                t("%s has not answered for %d s: waiting for it, and what arrived is kept" % (who, waited))
    threading.Thread(target=watch, name="pack-get-silent", daemon=True).start()
    try:
        path = _fetch(lambda op, payload: X._call(partner, op, payload), row, progress)
    finally:
        quiet.set()
    try:
        _install(path, code, gloss, partner, row)
    except wordjobs.WordsJobError as e:
        raise RuntimeError(str(e))
    _arrived(partner, code, gloss, row, first=True)
    return {"line": "The practice pack is here, from %s" % who}
