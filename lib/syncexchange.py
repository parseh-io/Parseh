# SPDX-License-Identifier: GPL-3.0-or-later
"""The exchange of sync (a0.7.0, lane B; docs/sync.md, "The exchange").

Two paired installs bring each other up to date.  Every exchange is a PULL:
this install asks a partner what it has, per unit (its hash, its version
vector, whether it is a tombstone), compares each with its own change log
(lib/synclog.py) and takes what it lacks.  "Both directions" is a pull here
followed by a NUDGE, which makes the partner pull from this install in turn.
Only the receiving side ever writes, so a write is always under that side's
own locks (lib/synclock.py) and journal.

Per unit (synclog.compare of the two vectors, and the hashes):

  * equal hashes                -> agreement; the vectors are merged (adopt), nothing moves;
  * this side ahead, or same    -> nothing to do here (the partner takes it when it pulls);
  * this side behind, live      -> TAKEN, with no question: the plain case;
  * anything else               -> a SITUATION handed to RULES[situation] (lane C):
        "both"       a choice unit changed on both sides
        "setting"    a personal setting changed on both sides
        "progress"   an exercise's progress changed on both sides
        "additions"  an additions unit (a clip, a card, a Review-later flag) changed on both sides
        "latest"     a reading place set on both sides
        "deletion"   a tombstone on either side against a live version
    The default handler, hold(), leaves the unit as it is on both computers and
    the exchange lists it in pending().

Files travel by CONTENT: a unit's description names each file by its sha256.
A file whose sha this computer already has anywhere on its shelf is copied
locally, never sent; the others come in chunks (CHUNK bytes, each chunk's own
sha256 checked) into config/sync/incoming/<sha>.part, which a later sync
continues from where it stopped.  Only when every file of a unit is here and
checked is the unit written: inside synclock.sync_write(uid), the version it
replaces kept for a day (synckeep.keep(uid, "incoming", partner)), a journal
(config/sync/applying.json) written first so a write cut off by a crash is
finished by recover() before anything else looks at the shelf, then
synclog.adopt().  A sync cut off at any point therefore leaves each unit
either as it was or as the partner's, and the next sync goes on.

Holding: this device holds everything unless its own setting
(config/sync/holding.json, never synced) leaves out a language folder or a
whole book, video, deck, document or Anki deck.  What is left out is not
taken; a partner's live version of it is listed by elsewhere() as "on
<partner>", and fetch(uid, partner) brings it on demand (and holds it from
then on).

When it runs (start()/stop()): at start, when a partner becomes reachable,
CHANGE_DEBOUNCE seconds after the change log recorded a change made here
(synclog's own flush already waits for the writes to settle), and on
sync_now().  Never two syncs with the same partner at once.

THE SEND DIRECTION (a0.7.1, lane 1D; docs/sync.md "A partner that only
calls").  A device that only calls (syncid.device()["calls_only"]) is never
pulled from or nudged.  After its pull it SENDS, in its own call (push()):
sync.offer (its rows) -> the units this computer would take or weigh;
sync.need (their descriptions) -> the files it lacks; sync.put (each file in
pieces, every piece and the whole checked by sha256, continued after a cut
from where it stopped: config/sync/uploads/<partner>/); sync.apply -> the
receiving computer runs an ordinary Pull whose TRANSPORT is the caller's
upload (_Upload): the same decide(), RULES, takes, keeping for a day,
editors' locks, journal and pending list as a pull, under the same
per-partner lock.  Nothing here ever calls a partner that only calls.

The transport is lane A's: lib/syncpeer.py `call(partner_id, op, payload,
body=, timeout=)` and `partners()`, lib/syncroutes.py `register(op, handler)`.
This module only uses those names.
"""
import collections
import contextlib
import hashlib
import json
import os
import secrets
import shutil
import sqlite3
import sys
import threading
import time
import weakref

LIB = os.path.dirname(os.path.abspath(__file__))
if LIB not in sys.path:
    sys.path.insert(0, LIB)
import workstate
import background                                              # noqa: E402
import storeguard                                              # noqa: E402
import synckeep                                                # noqa: E402
import synclock                                                # noqa: E402
import synclog                                                 # noqa: E402
import syncunits                                               # noqa: E402

CHUNK = 1 << 20              # bytes per chunk of a file in transit
CHUNK_MAX = 8 << 20          # the most one sync.blob answers with
TIMEOUT = 30.0               # seconds for one call (lane A's deadline per call)
APPLY_TIMEOUT = 300.0        # seconds the caller of sync.apply waits for the units to be written there
CHANGE_DEBOUNCE = 5.0        # seconds after a change made here before partners are synced
TICK = 2.0                   # how often the scheduler looks at partners and the log
PART_DAYS = 7                # a partial file not continued for this long is dropped

SITUATIONS = ("both", "setting", "progress", "additions", "latest", "deletion")
HELD = "held"

_LOCK = threading.RLock()
_CONN = {"path": None, "conn": None}
# The content cache is shared so an interrupted blob can resume from any
# partner. Its paths stay valid until every pull using that cache is done.
_STAGING_GUARD = threading.Lock()
_STAGING_USERS = weakref.WeakKeyDictionary()
_BLOB_LOCKS = weakref.WeakValueDictionary()
_APPLY_LOCK = threading.Lock()             # one durable applying.json per install


# ------------------------------------------------------------------ the seam for lane C
class Case:
    """One unit the exchange does not settle by itself, as given to a rule.

    unit, situation, partner, mine (this computer's log row or None),
    theirs (the partner's row: {"unit", "kind", "hash", "vv", "deleted"})."""

    def __init__(self, pull, uid, situation, mine, theirs):
        self._pull = pull
        self.unit, self.situation, self.partner = uid, situation, pull.partner
        self.mine, self.theirs = mine, theirs

    def info(self):
        """The partner's version now: {"unit", "hash", "vv", "deleted", "files"
        {inner: sha256} | "value", "lang_files"?}."""
        return self._pull.info(self.unit)

    def staged(self):
        """The partner's files, fetched and checked -> {inner: local path}
        (in config/sync/incoming; read them, never move them)."""
        info = self.info()
        files = _all_files(info)
        got = self._pull.stage(files)
        return {inner: got[sha] for inner, sha in files.items()}

    def take(self, why="incoming"):
        """Write the partner's version here (its deletion, if it is a
        tombstone): kept for a day, written, adopted.  -> True, or False when
        an editor holds the unit or it changed here meanwhile."""
        return self._pull.take(self.unit, why=why, force=True) == "taken"

    def hold(self):
        return HELD


def hold(case):
    """The default rule: leave the unit as it is on both computers; it is
    listed in pending() until a rule or the person settles it."""
    return HELD


# situation -> handler(case) -> HELD (listed in pending()) or anything else (settled)
RULES = {s: hold for s in SITUATIONS}
# callbacks(uid, partner) after a partner's version was written here (lane C: "out of date")
ON_TAKEN = []
# callbacks(old id, new id, partner) after a partner's move was carried out here by renaming (a0.7.3)
ON_MOVED = []
# callbacks(owner) after remove_here took a thing off this device (a0.8.5: the Books page is written again)
ON_REMOVED = []
# --- lane C: callbacks(partner) before a pull asks for the partner's rows (the
# rules' outbox), and (partner, {uid: their row}, summary) after a complete one
BEFORE_PULL = []
AFTER_PULL = []
# --- end lane C
# --- a0.7.1, 1D: callbacks(partner, summary) after this device SENT to a partner (push()):
# the rules collect what the partner could not tell a device that only calls
AFTER_PUSH = []


# ------------------------------------------------------------------ this device's own state
def _home():
    return synclog.home()


def _db():
    path = os.path.join(_home(), "exchange.sqlite")
    if _CONN["path"] != path:
        if _CONN["conn"] is not None:
            try:
                _CONN["conn"].close()
            except sqlite3.Error:
                pass
        os.makedirs(os.path.dirname(path), exist_ok=True)
        conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None, timeout=30)
        # as synclog's log.sqlite: a commit is written to the WAL and returns without waiting for the disk.  In the
        # default journal every commit waited for it (see _one_write), and under _LOCK -- so a page's request that
        # reads this file (status, agreed, new_on_partners, elsewhere) waited behind a pull's commits, over a
        # second on a busy spinning disk (tests/app_latency.mjs).  The file stays whole; a power cut (not a crash of
        # Parseh) may lose the last moments' writes, as in log.sqlite, and most of them the next sync writes again
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.executescript("""
CREATE TABLE IF NOT EXISTS pending (unit TEXT, partner TEXT, situation TEXT, mine TEXT,
  theirs TEXT, at REAL, PRIMARY KEY (unit, partner));
CREATE TABLE IF NOT EXISTS elsewhere (unit TEXT, partner TEXT, hash TEXT, at REAL,
  PRIMARY KEY (unit, partner));
CREATE TABLE IF NOT EXISTS fetched (unit TEXT PRIMARY KEY, at REAL);
CREATE TABLE IF NOT EXISTS runs (partner TEXT PRIMARY KEY, doc TEXT);
CREATE TABLE IF NOT EXISTS agreed (unit TEXT, partner TEXT, hash TEXT, at REAL, PRIMARY KEY (unit, partner));
CREATE TABLE IF NOT EXISTS elsewhere_info (unit TEXT, partner TEXT, doc TEXT, PRIMARY KEY (unit, partner));
CREATE TABLE IF NOT EXISTS first_seen (unit TEXT PRIMARY KEY, at REAL);
CREATE TABLE IF NOT EXISTS wishes (partner TEXT, owner TEXT, at REAL, PRIMARY KEY (partner, owner));
CREATE TABLE IF NOT EXISTS device_holds (partner TEXT PRIMARY KEY, doc TEXT);
CREATE TABLE IF NOT EXISTS elsewhere_vv (unit TEXT, partner TEXT, vv TEXT, PRIMARY KEY (unit, partner));
""")
        _CONN.update(path=path, conn=conn)
    return _CONN["conn"]


def close():
    with _LOCK:
        if _CONN["conn"] is not None:
            _CONN["conn"].close()
        _CONN.update(path=None, conn=None)


def _incoming():
    d = os.path.join(_home(), "incoming")
    os.makedirs(d, exist_ok=True)
    return d


def _journal():
    return os.path.join(_home(), "applying.json")


def _parked_dir():
    """Journals set aside because an editor opened their unit before the cut
    write could be finished: one per unit, so the others are not held up."""
    return os.path.join(_home(), "applying-waiting")


def _parked(uid=None):
    """The set-aside journals -> [path], or the path one unit's would have."""
    d = _parked_dir()
    if uid is not None:
        return os.path.join(d, hashlib.sha1(uid.encode("utf-8")).hexdigest() + ".json")
    try:
        return sorted(os.path.join(d, n) for n in os.listdir(d) if n.endswith(".json"))
    except OSError:
        return []


def _any_journal():
    return os.path.isfile(_journal()) or bool(_parked())


def _me():
    import syncid
    return syncid.install_id()


# ------------------------------------------------------------------ pending (what waits)
def _record_pending(uid, partner, situation, mine, theirs):
    def small(r):
        return None if r is None else {k: r.get(k) for k in ("hash", "vv", "deleted")}
    with _LOCK:
        _db().execute("INSERT OR REPLACE INTO pending VALUES (?,?,?,?,?,?)",
                      (uid, partner, situation, json.dumps(small(mine)), json.dumps(small(theirs)),
                       time.time()))


def clear_pending(uid, partner=None):
    """A waiting unit settled (lane C, once answered) -> how many rows went."""
    with _LOCK:
        if partner is None:
            return _db().execute("DELETE FROM pending WHERE unit=?", (uid,)).rowcount
        return _db().execute("DELETE FROM pending WHERE unit=? AND partner=?", (uid, partner)).rowcount


def pending(partner=None, situation=None):
    """Every unit the exchange left as it is, waiting -> [{"unit", "kind",
    "rule", "situation", "partner", "mine", "theirs", "at"}], oldest first.
    situation is one of SITUATIONS, or "editing" (an editor held it here
    when the partner's version came: it is taken once the editor closes)."""
    q, args = "SELECT unit, partner, situation, mine, theirs, at FROM pending WHERE 1=1", []
    if partner:
        q += " AND partner=?"
        args.append(partner)
    if situation:
        q += " AND situation=?"
        args.append(situation)
    with _LOCK:
        got = _db().execute(q + " ORDER BY at, unit", args).fetchall()
    return [{"unit": r[0], "kind": syncunits.kind_of(r[0]), "rule": syncunits.rule_of(r[0]),
             "partner": r[1], "situation": r[2], "mine": json.loads(r[3]),
             "theirs": json.loads(r[4]), "at": r[5]} for r in got]


# ------------------------------------------------------------------ holding
_HOLD_KINDS = ("book", "video", "deck", "doc", "ankideck")


def _holding_path():
    return os.path.join(_home(), "holding.json")


_LIGHT_KINDS = ("book", "video", "doc")
# a0.8.1: what a person chooses, whole things of these kinds; everything else (the small things: places, Review
# later, clips, settings, Words) is never a choice and always held
CHOOSABLE = ("book", "video", "doc", "deck", "ankideck")
RULE_KINDS = ("book", "video", "doc", "deck")
MODES = ("all", "chosen", "ask")


def _holds_little():
    try:
        import syncid
        return bool(syncid.device().get("holds_little"))
    except Exception:                               # noqa: BLE001
        return False


def _read_holding():
    try:
        with open(_holding_path(), encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError):
        doc = {}
    return doc if isinstance(doc, dict) else {}


def holding():
    """This device's choice of what it holds (a0.8.1, format 2; docs/sync.md "Choosing what a device holds") ->
    {"format": 2, "mode": "all" | "chosen" | "ask", "rules": [{"lang", "kind"}], "units": {owner: "take"|"leave"},
     "languages": [folders left out, "all" only], "light": {"kinds", "units"}, "seen", "offered", "set",
     "leave_out": {"languages", "units"} (format 1's shape, derived, for the callers that read it)}.
    Format 1 ({"leave_out", "light"}) is read as mode "all" with its languages and its units left out; the
    `fetched` table's owners count as taken.  A file never written is mode "all": a computer, and a device paired
    before a0.8.1, hold everything as they did."""
    doc = _read_holding()
    two = doc.get("format") == 2
    lo = doc.get("leave_out") if isinstance(doc.get("leave_out"), dict) else {}
    li = doc.get("light") if isinstance(doc.get("light"), dict) else {}
    dflt = _holds_little()
    kinds = li.get("kinds") if isinstance(li.get("kinds"), dict) else {}
    lunits = li.get("units") if isinstance(li.get("units"), dict) else {}
    mode = doc.get("mode") if doc.get("mode") in MODES else "all"
    units = {}
    if two:
        for k, v in (doc.get("units") or {}).items():
            if v in ("take", "leave") and syncunits.kind_of(str(k)) in CHOOSABLE:
                units[str(k)] = v
        langs = sorted({str(x) for x in (doc.get("languages") or []) if x})
    else:
        for u in lo.get("units") or []:
            units[str(u)] = "leave"
        langs = sorted({str(x) for x in (lo.get("languages") or []) if x})
    rules = []
    for r in doc.get("rules") or []:
        if isinstance(r, dict) and r.get("kind") in RULE_KINDS + ("*",) and r.get("lang"):
            rr = {"lang": str(r["lang"]), "kind": r["kind"]}
            if rr not in rules:
                rules.append(rr)
    return {"format": 2, "mode": mode, "rules": rules, "units": dict(sorted(units.items())),
            "languages": langs if mode == "all" else [],
            "light": {"kinds": {k: bool(kinds.get(k, dflt)) for k in _LIGHT_KINDS},
                      "units": {str(k): bool(v) for k, v in sorted(lunits.items())}},
            "seen": doc.get("seen") if isinstance(doc.get("seen"), (int, float)) else 0,
            "offered": bool(doc.get("offered")) or two, "set": bool(doc.get("set")),
            "leave_out": {"languages": langs if mode == "all" else [],
                          "units": sorted(u for u, v in units.items() if v == "leave")}}


def _write_holding(h):
    storeguard.write_json(_holding_path(), {
        "format": 2, "mode": h["mode"], "rules": h["rules"], "units": h["units"], "languages": h["languages"],
        "light": h["light"], "seen": h.get("seen") or 0, "offered": bool(h.get("offered")), "set": bool(h.get("set"))})


def set_holding(languages=None, units=None, light=None, mode=None, rules=None, take=None, leave=None,
                forget=None, seen=None, offered=None):
    """Change this device's choice (None keeps what is set) -> holding().  Nothing here deletes or fetches:
    a thing already on this device stays held whatever the rules say (holds = present or chosen), and only
    remove_here takes one off.
    languages   the folders left out in mode "all" (format 1's leave_out.languages)
    units       format 1's leave_out.units: the whole set of things left out ("leave"); takes stay
    light       {"kinds": {kind: bool}, "units": {owner: bool or None}}, merged
    mode        "all" | "chosen" | "ask" (asked at pairing, unanswered: nothing of the library comes)
    rules       [{"lang": folder or "*", "kind": book|video|doc|deck or "*"}], the standing choices
    take/leave  owners chosen by themselves / left on the computer; forget: owners back to the rules"""
    h = holding()
    if languages is not None:
        h["languages"] = sorted({str(x) for x in languages if x})
    if units is not None:
        bad = [u for u in units if syncunits.kind_of(u) not in _HOLD_KINDS]
        if bad:
            raise ValueError("only a whole book, video, deck, document or Anki deck can be left out: %s"
                             % ", ".join(bad))
        h["units"] = {k: v for k, v in h["units"].items() if v == "take"}
        for u in units:
            h["units"][str(u)] = "leave"
    for group, word in ((take, "take"), (leave, "leave")):
        for u in group or []:
            if syncunits.kind_of(u) not in CHOOSABLE:
                raise ValueError("only a whole book, video, deck or document is chosen: %s" % u)
            h["units"][str(u)] = word
    for u in forget or []:
        h["units"].pop(str(u), None)
    if mode is not None:
        if mode not in MODES:
            raise ValueError("a device holds everything (all), only what is chosen (chosen), or is asked (ask)")
        h["mode"] = mode
        h["set"] = True
    if rules is not None:
        clean = []
        for r in rules:
            if not isinstance(r, dict) or r.get("kind") not in RULE_KINDS + ("*",) or not r.get("lang"):
                raise ValueError("a rule is a language (or *) and a kind (book, video, doc, deck or *)")
            rr = {"lang": str(r["lang"]), "kind": r["kind"]}
            if rr not in clean:
                clean.append(rr)
        h["rules"] = clean
    if light is not None:
        li = h["light"]
        for k, v in (light.get("kinds") or {}).items():
            if k not in _LIGHT_KINDS:
                raise ValueError("only books, videos and documents come without their recordings: %s" % k)
            li["kinds"][k] = bool(v)
        for k, v in (light.get("units") or {}).items():
            if syncunits.kind_of(k) not in _LIGHT_KINDS:
                raise ValueError("only a book, a video or a document keeps its recordings: %s" % k)
            if v is None:
                li["units"].pop(k, None)
            else:
                li["units"][k] = bool(v)
    if seen is not None:
        h["seen"] = float(seen)
    if offered is not None:
        h["offered"] = bool(offered)
    if h["mode"] != "all":
        h["languages"] = []
    _write_holding(h)
    return holding()


def _rule_match(rules, owner):
    lang, kind = language_of(owner), syncunits.kind_of(owner)
    return any((r["lang"] == "*" or r["lang"] == lang) and (r["kind"] == "*" or r["kind"] == kind) for r in rules)


def chosen(uid, h=None):
    """Is this unit's whole thing chosen for this device (a0.8.1)?  The small things always are; a thing taken or
    left by itself is as it was set; otherwise mode "all" takes what its language does not leave out, mode
    "chosen" what a rule covers, and mode "ask" (the pairing's question unanswered) nothing."""
    h = h or holding()
    owner = owner_of(uid)
    kind = syncunits.kind_of(owner)
    if kind not in CHOOSABLE:
        return True
    v = h["units"].get(owner)
    if v:
        return v == "take"
    if h["mode"] == "all":
        return language_of(uid) not in set(h["languages"])
    if h["mode"] == "chosen":
        return kind in RULE_KINDS and _rule_match(h["rules"], owner)
    return False


def present_owners():
    """The whole things this install has now: the owners of its live rows."""
    return {owner_of(r["unit"]) for r in synclog.rows(deleted=False)}


def holder():
    """holds() as a function over one reading of the setting (for a whole run).  a0.8.1: what is HERE stays held
    -- kept up to date and its deletions taken -- whatever the rules say, unless it was left on a computer by hand
    (then it is not here any more); what is not here comes when it is chosen.  Before a0.8.1 a language left out
    after its things had arrived froze them: neither the computer's edits nor its new things came."""
    h = holding()
    with _LOCK:
        fetched = {r[0] for r in _db().execute("SELECT unit FROM fetched")}
    if h["mode"] == "all" and not h["languages"] and not h["units"] and not fetched:
        return lambda uid: True                         # a computer, or a device holding everything: as in a0.8.0
    present = present_owners()

    def holds_(uid):
        owner = owner_of(uid)
        if syncunits.kind_of(owner) not in CHOOSABLE:
            return True
        v = h["units"].get(owner)
        if v == "take" or owner in fetched:
            return True
        if v == "leave":
            return False
        if owner in present:
            return True
        return chosen(uid, h)
    return holds_


def holds(uid):
    """True when this device takes this unit from its partners."""
    return holder()(uid)


def holding_summary():
    """What this device holds, said to a computer with its offer (a0.8.1): {"mode", "n", "bytes", "owners"}; the
    bytes are those of every file of every unit of those things here (a deck's exercises and progress too)."""
    h = holding()
    owners, size = set(), 0
    for r in synclog.rows(deleted=False):
        o = owner_of(r["unit"])
        if syncunits.kind_of(o) not in RULE_KINDS:
            continue
        owners.add(o)
        try:
            for f in syncunits.files_of(syncunits.locate(r["unit"])).values():
                with contextlib.suppress(OSError):
                    size += os.path.getsize(f)
        except (KeyError, ValueError):
            continue
    return {"mode": h["mode"], "n": len(owners), "bytes": size, "owners": sorted(owners)}


def new_on_partners():
    """The things a computer holds that this device does not, first seen after the person last looked (a0.8.1)
    -> [{"unit", "kind", "partners", "about", "first_seen"}] (owners only, newest first)."""
    seen = holding()["seen"]
    with _LOCK:
        first = dict(_db().execute("SELECT unit, at FROM first_seen").fetchall())
    out = [dict(e, first_seen=first.get(e["unit"], 0)) for e in elsewhere()
           if e["unit"] == e["owner"] and e["kind"] in RULE_KINDS and first.get(e["unit"], 0) > seen]
    return sorted(out, key=lambda e: -e["first_seen"])


def mark_seen(at=None):
    return set_holding(seen=at if at is not None else time.time())


def wish(partner, owners):
    """The computer's "Also on <device>": these things are taken by that device at its next sync (a0.8.1)."""
    now = time.time()
    with _one_write() as conn:
        for o in owners:
            if syncunits.kind_of(o) not in RULE_KINDS:
                raise ValueError("only a whole book, video, document or deck goes to a device: %s" % o)
            conn.execute("INSERT OR REPLACE INTO wishes VALUES (?,?,?)", (partner, o, now))
    return wishes(partner)


def wishes(partner):
    with _LOCK:
        return [r[0] for r in _db().execute("SELECT owner FROM wishes WHERE partner=? ORDER BY owner", (partner,))]


def device_holds(partner):
    """What a device said it holds at its last offer (a0.8.1) -> holding_summary()'s shape with "at", or None."""
    with _LOCK:
        r = _db().execute("SELECT doc FROM device_holds WHERE partner=?", (partner,)).fetchone()
    try:
        return json.loads(r[0]) if r else None
    except ValueError:
        return None


def _note_device_holds(partner, doc):
    if not isinstance(doc, dict) or not isinstance(doc.get("owners"), list):
        return
    doc = {"mode": str(doc.get("mode") or ""), "n": int(doc.get("n") or 0), "bytes": int(doc.get("bytes") or 0),
           "owners": [str(o) for o in doc["owners"]][:100000], "at": time.time()}
    with _one_write() as conn:
        conn.execute("INSERT OR REPLACE INTO device_holds VALUES (?,?)", (partner, json.dumps(doc)))
        for o in doc["owners"]:                         # a wish the device now holds is spent
            conn.execute("DELETE FROM wishes WHERE partner=? AND owner=?", (partner, o))


def _take_wishes(owners):
    """A computer's wishes, at the start of this device's pull: each becomes a thing chosen by itself."""
    owners = [o for o in owners or [] if isinstance(o, str) and syncunits.kind_of(o) in RULE_KINDS]
    if owners:
        set_holding(take=owners)


def owner_of(uid):
    """The whole thing a unit belongs to: a note -> its book or video, an
    exercise / its progress / a deck's file -> the deck, a card -> its Anki deck."""
    kind, _, name = uid.partition(":")
    p = name.split("/")
    if kind == "note" and len(p) >= 3:
        return "%s:%s/%s" % (p[0], p[1], p[2])
    if kind in ("item", "progress", "deckfile") and len(p) >= 2:
        return "deck:%s/%s" % (p[0], p[1])
    if kind in ("card", "ankimedia") and len(p) >= 2:
        return "ankideck:%s/%s" % (p[0], p[1])
    if kind == "wordsetword" and len(p) >= 2:
        return "wordset:%s/%s" % (p[0], p[1])          # a word of a set of your own -> the set (a0.8.4)
    return uid


def language_of(uid):
    """The language folder a unit sits in, or None (settings, clips...)."""
    kind, _, name = uid.partition(":")
    p = name.split("/")
    if kind == "note" and len(p) >= 2:
        return p[1]
    if kind in ("book", "video", "deck", "item", "progress", "deckfile", "ankideck", "card", "ankimedia"):
        return p[0] if len(p) >= 2 else None
    if kind == "doc" and len(p) == 2:
        return p[0]
    return None


def elsewhere(partner=None):
    """What this device leaves out and a partner holds -> [{"unit", "kind",
    "owner", "partners": [ids], "about": {partner id: {"title", "latin",
    "light", "heavy", "heavy_n", "hash", "at"}}}]: shown as "on <partner>".
    `about` (a0.7.1, 4A) is what the partner said of the thing at the last
    sync, so a card can say both sizes; an older partner says nothing."""
    q, args = ("SELECT e.unit, e.partner, e.hash, e.at, i.doc FROM elsewhere e LEFT JOIN elsewhere_info i "
               "ON i.unit=e.unit AND i.partner=e.partner"), []
    if partner:
        q += " WHERE e.partner=?"
        args.append(partner)
    with _LOCK:
        got = _db().execute(q + " ORDER BY e.unit, e.at DESC", args).fetchall()
    out = collections.OrderedDict()
    live = {r["unit"] for r in synclog.rows(deleted=False)}
    for uid, p, h, at, doc in got:
        if uid in live:                 # held here now (a fetch raced a pull that still counted it left out)
            continue
        e = out.setdefault(uid, {"unit": uid, "kind": syncunits.kind_of(uid), "owner": owner_of(uid),
                                 "partners": [], "about": {}})
        e["partners"].append(p)
        try:
            about = json.loads(doc) if doc else {}
        except ValueError:
            about = {}
        e["about"][p] = dict(about if isinstance(about, dict) else {}, hash=h, at=at)
    return list(out.values())


def agreed(uid, hsh=None):
    """The partners whose last sync agreed with unit `uid` (at hash `hsh`, when given) -> [(partner, at)], newest
    first (a0.7.1, 4A: what Remove from this device and freeing a recording rely on)."""
    q, args = "SELECT partner, at FROM agreed WHERE unit=?", [uid]
    if hsh is not None:
        q += " AND hash=?"
        args.append(hsh)
    with _LOCK:
        return [(r[0], r[1]) for r in _db().execute(q + " ORDER BY at DESC", args).fetchall()]


@contextlib.contextmanager
def _one_write():
    """Several writes to exchange.sqlite as one transaction -> the connection.  It commits each statement by itself
    (isolation_level=None) and, before the WAL (see _db), every commit waited for the disk: ~0.3 s on a spinning
    one, so a pull that noted two dozen units agreed spent 5-7 s in commits, and Remove from this device, which syncs
    first, took 10-20 s.  One transaction is still fewer writes to the WAL."""
    with _LOCK:
        conn = _db()
        if conn.in_transaction:
            yield conn
            return
        conn.execute("BEGIN")
        try:
            yield conn
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        conn.execute("COMMIT")


def _agree(uid, partner, hsh):
    with _LOCK:
        if hsh:
            _db().execute("INSERT OR REPLACE INTO agreed VALUES (?,?,?,?)", (uid, partner, hsh, time.time()))
        else:
            _db().execute("DELETE FROM agreed WHERE unit=? AND partner=?", (uid, partner))


def forget_partner(partner):
    """A partner forgotten (syncpeer.remove, new_identity): what it agreed to and
    holds, its last run and the files it had begun to send are no longer known.
    A conflict waiting with it stays (pending): its two versions are here and the
    person can still choose one."""
    with _LOCK:
        for t in ("agreed", "elsewhere", "elsewhere_info", "elsewhere_vv", "runs"):
            _db().execute("DELETE FROM %s WHERE partner=?" % t, (partner,))
        _STATUS.pop((_home(), partner), None)
    if isinstance(partner, str) and partner.isalnum():
        shutil.rmtree(os.path.join(_home(), "uploads", partner), ignore_errors=True)


def fetch(uid, partner, whole=None):
    """Bring a left-out unit, or a whole book/video/deck/document and all its
    units, from a partner now; it is held from then on -> the summary of
    the pull (see sync_from).  whole: True keeps its heavy files on this
    device (holding's light.units), False takes it without them, None: the
    kind's choice."""
    owner = owner_of(uid)
    if syncunits.kind_of(owner) in CHOOSABLE:
        set_holding(take=[owner])                   # a0.8.1: chosen by itself from then on (Take)
    if whole is not None and syncunits.kind_of(owner) in _LIGHT_KINDS:
        set_holding(light={"units": {owner: not whole}})
    with _LOCK:
        _db().execute("INSERT OR REPLACE INTO fetched VALUES (?,?)", (owner, time.time()))
    return sync_from(partner, only=owner)


# ------------------------------------------------------------------ the partner's side: the ops
def _row_out(r):
    out = {"unit": r["unit"], "kind": r["kind"], "hash": r["hash"], "vv": r["vv"],
           "deleted": r["deleted"]}
    if isinstance(r.get("at"), (int, float)):      # a0.8.0: when, for "the newest change wins" (an older partner ignores it)
        out["at"] = r["at"]
    if r["deleted"] and r.get("moved_to"):          # a0.7.3: a tombstone a move left (an older partner ignores it)
        out["moved_to"] = r["moved_to"]
    return out


def op_have(partner, payload, body):
    """What this install has: every row of its change log (tombstones too).  While the start's recovery
    finishes a write a crash cut off, the answer waits for it, at most RECOVERY_WAIT s, then says busy: the
    caller asks again (Pull.run), its session waiting meanwhile."""
    seen = _Heard(partner, payload, "sending")
    seen.update(phase="asking")
    if not wait_recovered(RECOVERY_WAIT):
        return _BUSY, None
    recover(seen)
    seen.update(phase="asking")
    synclog.flush()
    synclog.scan()
    rows = synclog.rows()
    by_owner = collections.defaultdict(list)
    for r in rows:
        if not r["deleted"]:
            by_owner[owner_of(r["unit"])].append(r)
    out = {"ok": True, "install": _me(), "progress": True, "rows": [_with_about(_row_out(r), r, by_owner) for r in rows]}
    if partner:
        w = wishes(partner)                    # a0.8.1: "Also on <device>", taken at that device's pull
        if w:
            out["wishes"] = w
    try:                                       # lane G: the builds and drawings here, by their source
        import syncbuilds
        out.update(syncbuilds.rows())
    except Exception as e:                     # noqa: BLE001 -- the rows travel anyway
        print("!! sync: the builds could not be listed: %s" % e, flush=True)
    try:                                       # a0.8.0: the practice packs a device may take (lib/syncpacks.py)
        import syncpacks
        out.update(syncpacks.rows())
    except Exception as e:                     # noqa: BLE001 -- the rows travel anyway
        print("!! sync: the practice packs could not be listed: %s" % e, flush=True)
    return out, None


_ABOUT = {}


def _with_about(out, r, by_owner=None):
    """a0.7.1, 4A: a whole thing's row says its title and its sizes, so a device that leaves it out can show it as
    an "on <partner>" card with both sizes.  Optional: an older partner neither sends nor reads it."""
    if r["deleted"] or r["kind"] not in ("book", "video", "doc", "deck"):
        return out
    key = (r["unit"], r["hash"])
    if len(_ABOUT) > 20000:
        _ABOUT.clear()
    if key not in _ABOUT:
        try:
            _ABOUT[key] = about(r["unit"], r, (by_owner or {}).get(r["unit"]))
        except Exception:                       # noqa: BLE001 -- a card without its words, never a failed sync
            _ABOUT[key] = None
    if _ABOUT[key]:
        out["about"] = _ABOUT[key]
    return out


def about(uid, row=None, rows=None):
    """{"title", "latin", "light", "heavy", "heavy_n"} of a whole thing here: its name and the bytes of its light
    and heavy files (its notes' included).  `rows`: the owner's log rows, when the caller has them grouped."""
    import syncheavy
    u = syncunits.locate(uid)
    title, latin, channel = "", "", ""
    meta_name = {"book": "book.json", "video": "video.json", "doc": "meta.json", "deck": "deck.json"}.get(u.kind)
    try:
        with open(os.path.join(u.where, meta_name), encoding="utf-8") as fh:
            meta = json.load(fh)
        title = str(meta.get("title") or meta.get("name") or "")
        latin = str(meta.get("title_latin") or meta.get("channel") or "")
        if u.kind == "video":           # a channel's page shows only its own (a0.7.1, fix A)
            channel = str(meta.get("channel") or "Unknown channel")
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    light = heavy = n = 0
    for r in rows if rows is not None else synclog.rows(deleted=False):
        if r["deleted"] or owner_of(r["unit"]) != uid or not r["files"]:
            continue
        try:
            ru = syncunits.locate(r["unit"])
        except KeyError:
            continue
        absent = syncunits.absent_of(ru)
        for inner in r["files"]:
            try:
                size = os.path.getsize(syncunits.path_of(ru, inner))
            except (OSError, KeyError, ValueError):
                size = (absent.get(inner) or {}).get("size") or 0
            if syncheavy.heavy(r["unit"], inner):
                heavy += size
                n += 1
            else:
                light += size
    out = {"title": title or uid.split("/")[-1], "latin": latin, "light": light, "heavy": heavy, "heavy_n": n}
    if channel:
        out["channel"] = channel
    return out


def _title(uid, rows):
    owner = owner_of(uid)
    about_row = (rows.get(owner) or {}).get("about") or {}
    if about_row.get("title"):
        return about_row["title"]
    # On a send we own the source. Read just the small shelf metadata file.
    kind, _, tail = owner.partition(":")
    meta = {"book": "book.json", "video": "video.json", "doc": "meta.json", "deck": "deck.json"}.get(kind)
    if meta:
        try:
            with open(os.path.join(syncunits.locate(owner).where, meta), encoding="utf-8") as fh:
                record = json.load(fh)
            return record.get("title") or record.get("name") or tail.rsplit("/", 1)[-1]
        except (OSError, ValueError, AttributeError, KeyError):
            pass
    return tail.rsplit("/", 1)[-1] or kind


def _item(work, phase, owner, index, count, rows, resumed=False):
    """The item now under way.  "Resuming where it stopped" belongs to one
    item (a file continued from its part, or the first item of a cut first
    sync), never to every later one."""
    work.update(phase=phase, kind=syncunits.kind_of(owner), title=_title(owner, rows), done=index,
                total=count, bytes_done=0, bytes_total=0, resumed=resumed)


def _filehashes(files):
    out = {}
    for inner, p in files.items():
        try:
            out[inner] = synclog.filehash(p)
        except OSError:
            continue
    return out


def describe(uid):
    """This install's version of one unit, as the partner receives it."""
    try:
        u = syncunits.locate(uid)
    except KeyError:
        return {"ok": False, "error": "unknown unit"}
    if not synclock.writing(uid):
        synclog.refresh(uid)
    row = synclog.get(uid)
    if row is None:
        return {"ok": False, "error": "not here"}
    out = {"ok": True, "unit": uid, "hash": row["hash"], "vv": row["vv"], "deleted": row["deleted"],
           "at": row["at"]}                         # a0.8.8: when it was made, kept by whoever takes it
    if row["deleted"]:
        return out
    if u.key is not None:
        snap = syncunits.snapshot(u, synclog.filehash)
        if snap is None or snap["hash"] != row["hash"]:
            return {"ok": False, "error": "changing"}
        out["value"] = snap["value"]
        if u.kind == "language":
            out["lang_files"] = _filehashes(syncunits.files_of(u))
    else:
        out["files"] = row["files"] or {}
        sizes = _heavy_sizes(u, out["files"])       # a0.7.1, 4A: optional; an older partner ignores it
        if sizes:
            out["sizes"] = sizes
    return out


def _heavy_sizes(u, files):
    import syncheavy
    absent = syncunits.absent_of(u)
    out = {}
    for inner in files:
        if not syncheavy.heavy(u.id, inner):
            continue
        try:
            out[inner] = os.path.getsize(syncunits.path_of(u, inner))
        except (OSError, KeyError, ValueError):
            if (absent.get(inner) or {}).get("size") is not None:
                out[inner] = absent[inner]["size"]
    return out


def op_unit(partner, payload, body):
    _heard(partner, payload, "sending", "sending", item=payload.get("item"), have=0, size=0)
    return describe(str(payload.get("unit") or "")), None


_INDEX = {"key": None, "map": None}


def _index():
    """sha256 -> [(unit, inner)] over every live unit here (and a personal
    language's own files)."""
    with _LOCK:
        key = (_home(), synclog.last_seq())
        if _INDEX["key"] == key:
            return _INDEX["map"]
        m = {}
        for r in synclog.rows(deleted=False):
            files = r["files"] or {}
            if r["kind"] == "language":
                try:
                    files = _filehashes(syncunits.files_of(syncunits.locate(r["unit"])))
                except KeyError:
                    files = {}
            for inner, sha in files.items():
                m.setdefault(sha, []).append((r["unit"], inner))
        _INDEX.update(key=key, map=m)
        return m


def local_file(sha):
    """A file on this shelf whose content has this sha256 now, or None."""
    for uid, inner in _index().get(sha, ()):
        try:
            u = syncunits.locate(uid)
            p = syncunits.path_of(u, inner)
            if os.path.isfile(p) and synclog.filehash(p) == sha:
                return p
        except (KeyError, OSError):
            continue
    return None


def _local_any(sha):
    """A file this side serves by its sha256: a synced unit's, a build's or a drawing's (lane G), or a practice
    pack's (a0.8.0, lib/syncpacks.py: a computer's, for a device)."""
    p = local_file(sha)
    for mod in ("syncbuilds", "syncpacks"):
        if p is not None:
            break
        try:
            p = __import__(mod).local_file(sha)
        except Exception:                      # noqa: BLE001
            p = None
    return p


def op_blob(partner, payload, body):
    """One chunk of a file, named by its sha256 -> ({"ok", "size", "chunk":
    sha256 of the bytes}, bytes).  Only a file of a synced unit is served."""
    sha = str(payload.get("sha") or "")
    try:
        offset = max(0, int(payload.get("offset") or 0))
        length = min(CHUNK_MAX, max(1, int(payload.get("length") or CHUNK)))
    except (TypeError, ValueError):
        return {"ok": False, "error": "bad request"}, None
    p = _local_any(sha)
    if p is None:
        return {"ok": False, "error": "no such file"}, None
    with open(p, "rb") as fh:
        size = os.fstat(fh.fileno()).st_size
        fh.seek(offset)
        data = fh.read(length)
    _heard(partner, payload, "sending", "sending", item=payload.get("item"), have=offset + len(data), size=size)
    return {"ok": True, "size": size, "chunk": hashlib.sha256(data).hexdigest()}, data


# ------------------------------------------------------------------ many at once (a0.8.0)
# A big deck (hundreds of exercises, each a small JSON and perhaps a picture) or a book with many notes made one
# round trip per unit (sync.unit) and one more per file (sync.blob).  These ask for many in one call; an older
# partner does not know them, and the caller then goes on one at a time as before.
UNITS_BATCH = 200            # descriptions in one sync.units
BLOB_SMALL = CHUNK           # a file at most this big travels whole inside a batch; a bigger one in chunks, alone
BATCH_BYTES = 8 << 20        # the bytes of files in one sync.blobs or sync.puts (within CHUNK_MAX)
BLOBS_BATCH = 400            # files named in one sync.blobs


def op_units(partner, payload, body):
    """{units: [uid]} -> {"ok", "units": {uid: what sync.unit answers for it}}."""
    uids = payload.get("units") if isinstance(payload.get("units"), list) else []
    _heard(partner, payload, "sending", "sending", item=payload.get("item"), have=0, size=0)
    return {"ok": True, "units": {str(u): describe(str(u)) for u in uids[:UNITS_BATCH]}}, None


def op_blobs(partner, payload, body):
    """{shas: [sha], max: bytes} -> ({"ok", "files": [{"sha", "size", "chunk"}], "big": [sha], "missing": [sha],
    "later": [sha]}, the files' bytes one after another in the order of "files").  A file bigger than BLOB_SMALL is
    named in "big" (fetched in chunks with sync.blob); what does not fit in `max` bytes is "later"."""
    shas = payload.get("shas") if isinstance(payload.get("shas"), list) else []
    try:
        budget = min(BATCH_BYTES, max(1, int(payload.get("max") or BATCH_BYTES)))
    except (TypeError, ValueError):
        budget = BATCH_BYTES
    files, big, missing, later, parts, used = [], [], [], [], [], 0
    for sha in shas[:BLOBS_BATCH]:
        if not _is_sha(sha):
            continue
        p = _local_any(sha)
        try:
            size = os.path.getsize(p) if p else None
        except OSError:
            size = None
        if size is None:
            missing.append(sha)
            continue
        if size > min(BLOB_SMALL, CHUNK):
            big.append(sha)
            continue
        if files and used + size > budget:
            later.append(sha)
            continue
        with open(p, "rb") as fh:
            data = fh.read(size + 1)
        files.append({"sha": sha, "size": len(data), "chunk": hashlib.sha256(data).hexdigest()})
        parts.append(data)
        used += len(data)
    _heard(partner, payload, "sending", "sending", item=payload.get("item"), have=used, size=used)
    return {"ok": True, "files": files, "big": big, "missing": missing, "later": later}, b"".join(parts)


def op_puts(partner, payload, body):
    """Many small files a partner that only calls sends in one call: {files: [{"sha", "size"}]} and their bytes
    one after another -> {"ok", "done": [sha], "failed": {sha: why}}.  Each is checked by its sha256 and kept
    with the others it sent (config/sync/uploads/<partner>/), as sync.put keeps a whole file."""
    rows = payload.get("files") if isinstance(payload.get("files"), list) else []
    d = _uploads(partner)
    data = body or b""
    off, done, failed = 0, [], {}
    for r in rows:
        sha = r.get("sha") if isinstance(r, dict) else None
        try:
            size = int(r.get("size"))
        except (TypeError, ValueError, AttributeError):
            return {"ok": False, "error": "bad request"}, None
        piece = data[off:off + size]
        off += size
        if not _is_sha(sha) or len(piece) != size:
            failed[str(sha)] = "it did not arrive whole"
            continue
        if hashlib.sha256(piece).hexdigest() != sha:
            failed[sha] = "its content does not match its name"
            continue
        final = os.path.join(d, sha)
        with _UPLOCK:
            if not os.path.isfile(final):
                tmp = final + ".%s.tmp" % secrets.token_hex(4)
                with open(tmp, "wb") as fh:
                    fh.write(piece)
                    fh.flush()
                    os.fsync(fh.fileno())
                os.replace(tmp, final)
        done.append(sha)
    _heard(partner, payload, "receiving", "receiving", item=payload.get("item"), have=off, size=off)
    return {"ok": True, "done": done, "failed": failed}, None


def _unknown_op(e):
    """A refusal that says the partner does not know the op: an older Parseh."""
    m = str(e)
    return "does not know the sync step" in m or "no such operation" in m


def _ask_no(n):
    """The number of an ask for a pull back (sync.nudge "ask", sync.end "answered"), or None (an older partner)."""
    return n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else None


def op_nudge(partner, payload, body):
    """The partner has just pulled from here: pull from it in turn (never
    from a partner that only calls: it sends in its own call instead).  A
    nudge that names the partner's session (a0.7.5) makes this pull part of
    it: the same record on both sides, and no nudge back (the partner has
    just pulled from here; nudging it again would start the two pulling
    from each other for ever)."""
    if calls_only(partner):
        return {"ok": True, "queued": False, "calls_only": True}, None
    sid = _sid_of(payload)
    mine = _session_of(partner, sid) if sid else None
    if mine is not None and mine.pulled and payload.get("new") is not True:
        # this side has pulled in this very session already (the partner's pull back came first: a session a
        # restart opened again on the partner): nothing more to do in it
        return {"ok": True, "queued": False, "complete": True}, None
    if _SCHED["thread"] is not None and _SCHED["thread"].is_alive():
        request(partner, "nudge", session=sid, ask=_ask_no(payload.get("ask")))
        return {"ok": True, "queued": True}, None
    got = sync_from(partner, sid=sid)
    return {"ok": True, "queued": False, "complete": got.get("complete")}, None


ALIVE_PHASES = ("starting", "recovering", "scanning", "applying", "building")   # what a keep-alive may say


def op_alive(partner, payload, body):
    """The partner's session goes on in a step that calls nothing here (it writes what it received, it builds):
    its record here does not lapse.  Nothing is made by it.  An older install does not know this op; the
    caller ignores its refusal."""
    phase = payload.get("phase")
    _heard(partner, payload, phase if phase in ALIVE_PHASES else None, None, keep=True)
    return {"ok": True}, None


# ------------------------------------------------------------------ the send direction: the receiving side
def _is_sha(sha):
    return isinstance(sha, str) and len(sha) == 64 and all(c in "0123456789abcdef" for c in sha)


def _uploads(partner):
    """config/sync/uploads/<partner>/: the files a partner that only calls sent, by sha256."""
    if not isinstance(partner, str) or not partner.isalnum():
        raise Failed("not a partner's id")
    d = os.path.join(_home(), "uploads", partner)
    os.makedirs(d, exist_ok=True)
    return d


def _rows_in(payload):
    rows = payload.get("rows") if isinstance(payload.get("rows"), list) else []
    out = {}
    for r in rows:
        if not (isinstance(r, dict) and isinstance(r.get("unit"), str)):
            continue
        out[r["unit"]] = {"unit": r["unit"], "kind": r.get("kind"), "hash": r.get("hash"),
                          "vv": r.get("vv") if isinstance(r.get("vv"), dict) else {},
                          "deleted": bool(r.get("deleted"))}
        if out[r["unit"]]["deleted"] and isinstance(r.get("moved_to"), str):
            out[r["unit"]]["moved_to"] = r["moved_to"]
        if isinstance(r.get("at"), (int, float)) and not isinstance(r.get("at"), bool):
            out[r["unit"]]["at"] = float(r["at"])
    return out


def op_offer(partner, payload, body):
    """A partner that only calls offers its rows -> {"units"}: those this
    computer would take or weigh (decide() as a pull decides), whose
    descriptions and files it then needs."""
    theirs = _rows_in(payload)
    only = payload.get("only") or None
    if payload.get("holding") is not None:
        _note_device_holds(partner, payload.get("holding"))
    seen = _Heard(partner, payload, "receiving")
    seen.update(phase="asking")
    if not wait_recovered(RECOVERY_WAIT):
        return _BUSY, None
    recover(seen)
    seen.update(phase="asking")
    synclog.flush()
    synclog.scan()
    mine = {r["unit"]: r for r in synclog.rows()}
    holds = holder()
    want = []
    back = {u for e in comeback(mine, theirs, holds, only).values() for u in e["units"]}
    for uid, t in theirs.items():
        if only and owner_of(uid) != only:
            continue
        try:
            syncunits.locate(uid)
        except KeyError:
            continue
        if holds(uid) and (decide(mine.get(uid), t) not in (None, "adopt")
                           or (uid in back and _live(t) and not _live(mine.get(uid)))):
            want.append(uid)
    return {"ok": True, "units": sorted(want)}, None


def op_need(partner, payload, body):
    """The descriptions of the units offered -> {"blobs": [{"sha", "have"}]}:
    the files this computer has nowhere (have = the bytes of it already here,
    from a send cut off earlier)."""
    infos = payload.get("infos") if isinstance(payload.get("infos"), dict) else {}
    _heard(partner, payload, "asking", "receiving")
    d = _uploads(partner)
    seen, out = set(), []
    for info in infos.values():
        if not isinstance(info, dict) or not info.get("ok"):
            continue
        for sha in _all_files(info).values():
            if not _is_sha(sha) or sha in seen:
                continue
            seen.add(sha)
            uploaded = os.path.join(d, sha)
            if os.path.isfile(uploaded) or local_file(sha) is not None:
                continue
            # A checked staged file may be swept before the sender applies.
            # Keep our own link to it before telling the sender to skip it.
            cached = os.path.join(_incoming(), sha)
            if os.path.isfile(cached):
                try:
                    os.link(cached, uploaded)
                    continue
                except FileExistsError:
                    continue
                except FileNotFoundError:
                    pass                       # swept before we could keep it
                except OSError:                # no hard links on this filesystem
                    try:
                        _place(cached, uploaded)
                        continue
                    except OSError:
                        pass                   # ask the sender if we could not keep a copy
            part = os.path.join(d, sha + ".part")
            out.append({"sha": sha, "have": os.path.getsize(part) if os.path.isfile(part) else 0})
    return {"ok": True, "blobs": out}, None


_UPLOCK = threading.Lock()


def op_put(partner, payload, body):
    """One piece of a file a partner that only calls sends -> {"ok", "have",
    "done"}.  A piece at another offset than what is here is not written: the
    answer's "have" says where to go on from."""
    sha = payload.get("sha")
    if not _is_sha(sha):
        return {"ok": False, "error": "a file name that is not a sha256"}, None
    try:
        offset, size = int(payload.get("offset") or 0), int(payload.get("size") or 0)
    except (TypeError, ValueError):
        return {"ok": False, "error": "bad request"}, None
    d = _uploads(partner)
    final = os.path.join(d, sha)
    part = final + ".part"
    data = body or b""
    with _UPLOCK:
        if os.path.isfile(final):
            return {"ok": True, "have": size, "done": True}, None
        have = os.path.getsize(part) if os.path.isfile(part) else 0
        if offset != have:
            return {"ok": True, "have": have, "done": False}, None
        if hashlib.sha256(data).hexdigest() != payload.get("chunk"):
            return {"ok": False, "error": "a piece of %s… arrived damaged" % sha[:12]}, None
        if have + len(data) > size:
            return {"ok": False, "error": "more of %s… than its size" % sha[:12]}, None
        with open(part, "ab") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        have += len(data)
        _heard(partner, payload, "receiving", "receiving", item=payload.get("item"), have=have, size=size)
        if have < size:
            return {"ok": True, "have": have, "done": False}, None
        if syncunits.sha256_file(part) != sha:
            os.unlink(part)                            # begun again next time
            return {"ok": False, "error": "file %s…: its content does not match its name" % sha[:12]}, None
        os.replace(part, final)
    return {"ok": True, "have": have, "done": True}, None


class _Upload:
    """The transport of a pull whose partner only calls: what the partner
    sent in its own call (its rows, the descriptions of the units asked, the
    files it put) answers the Pull's own questions."""

    def __init__(self, partner, rows, infos):
        self.partner, self.rows, self.infos = partner, rows, infos

    def __call__(self, op, payload, timeout=None, body=None):
        if op == "sync.have":
            return {"ok": True, "install": self.partner, "rows": list(self.rows.values())}, None
        if op == "sync.unit":
            info = self.infos.get(str(payload.get("unit") or ""))
            if not isinstance(info, dict) or not info.get("ok"):
                return {"ok": False, "error": "it was not sent in this call; next time"}, None
            return info, None
        if op == "sync.blob":
            return {"ok": False, "error": "that file was not sent in this call; next time"}, None
        raise Failed("%s is not asked of a partner that only calls" % op)

    def uploaded(self, sha):
        p = os.path.join(_uploads(self.partner), sha)
        return p if os.path.isfile(p) else None


def op_apply(partner, payload, body):
    """The units sent: written here by a Pull whose transport is the upload
    -> {"ok", "summary"} (a pull's summary).  The apply is this computer's own
    work, under the caller's session id when it names one: the partner's
    record of that session here becomes this one, the same id."""
    sid = _sid_of(payload)
    if sid is None:
        workstate.remote_end(partner, "receiving")
    infos = payload.get("infos") if isinstance(payload.get("infos"), dict) else {}
    out = sync_upload(partner, _rows_in(payload), infos, only=payload.get("only") or None, sid=sid)
    return {"ok": True, "summary": out}, None


def op_end(partner, payload, body):
    """The caller finished reading our shelf. A caller lost mid-transfer expires on its own.  With a session
    (a0.7.5): `last` ends the caller's session here (this side's own one too, when the caller's pull was part
    of it), unless it still waits for a pull back `answered` does not count; without `last` its record waits for the caller's next step (a device's send after its pull)."""
    received = payload.get("received")
    if isinstance(received, int) and received >= 0:
        workstate.result(partner, "%d sent" % received)
    sid = _sid_of(payload)
    if sid is None:
        workstate.remote_end(partner, "sending")
    elif payload.get("last") is True:
        s = _session_of(partner, sid)
        if s is not None:
            with _LOCK:
                running = bool(s.steps)            # a step of its own still finishing ends it when it ends
                done = _ask_no(payload.get("answered"))
                s.waits = {n for n in s.waits if done is not None and n > done}
            if not running:
                _settle(s)                         # it ends, unless asked again meanwhile (then: its next step)
        workstate.remote_end(partner, None, session=sid)
    else:
        _heard(partner, payload, _waiting(partner), None, have=0, size=0)
    return {"ok": True}, None


OPS = {"sync.end": op_end, "sync.have": op_have, "sync.unit": op_unit, "sync.blob": op_blob, "sync.nudge": op_nudge,
       "sync.offer": op_offer, "sync.need": op_need, "sync.put": op_put, "sync.apply": op_apply,
       "sync.alive": op_alive, "sync.units": op_units, "sync.blobs": op_blobs, "sync.puts": op_puts,
       "sync.packs": lambda partner, payload, body: __import__("syncpacks").op_packs(partner, payload, body)}


def register():
    """Give lane A's router this module's ops."""
    import syncroutes
    for op, h in OPS.items():
        syncroutes.register(op, h)


# ------------------------------------------------------------------ this side: the pull
class Failed(Exception):
    """The partner could not be reached, refused, or sent something wrong.
    `transport` is True when the link itself failed: the run stops there."""

    def __init__(self, msg, transport=False):
        super().__init__(msg)
        self.transport = transport


def calls_only(partner):
    """Partner `partner` only calls (a device, a0.7.1): never pulled from, nudged or asked."""
    try:
        import syncpeer
        for p in syncpeer.partners():
            if isinstance(p, dict) and p.get("id") == partner:
                return ((p.get("device") or {}).get("calls_only")) is True
    except Exception:                                 # noqa: BLE001 -- no transport yet
        return False
    return False


def calls_only_here():
    """This device only calls: it sends in its own call (push), after its pull."""
    try:
        import syncid
        return bool(syncid.device().get("calls_only"))
    except Exception:                                 # noqa: BLE001
        return False


def _name(partner):
    try:
        import syncpeer
        for p in syncpeer.partners():
            if isinstance(p, dict) and p.get("id") == partner:
                return p.get("name") or partner[:8]
    except Exception:                                 # noqa: BLE001
        pass
    return partner[:8]


def _call(partner, op, payload, timeout=None, body=None):
    import syncpeer
    if calls_only(partner):
        raise Failed("%s only calls: it syncs when it calls this computer" % _name(partner), transport=True)
    s = getattr(_CUR, "s", None)
    if s is not None and s.partner != partner:
        s = None
    if s is not None:
        if "session" not in payload:
            payload = dict(payload, session=s.sid)     # a0.7.5: the partner shows this session by its id
        s.last_call = time.monotonic()
    try:
        got, body = syncpeer.call(partner, op, payload, body=body, timeout=timeout or TIMEOUT)
    except (syncpeer.Unreachable, syncpeer.Refused) as e:
        raise Failed("%s: %s" % (type(e).__name__, e), transport=True) from e
    if not isinstance(got, dict):
        raise Failed("an answer that is not an object")
    if s is not None:
        s.called = True
        s.last_call = time.monotonic()
    return got, body


def _all_files(info):
    if info.get("deleted"):
        return {}
    files = dict(info.get("files") or {})
    for inner, sha in (info.get("lang_files") or {}).items():
        files["lang:" + inner] = sha
    return files


def _safe_inner(inner):
    parts = inner.split("/")
    return not any(p in ("", ".", "..") or p.startswith(".") or "\\" in p for p in parts)


class _Moved(Exception):
    """The unit changed here since the exchange looked at it."""


def _flush_files(paths):
    """Every file of `paths` on the disk, and nothing else: a flush of the whole filesystem (syncfs, until a0.8.8)
    waited for whatever a build, a download or a backup had not yet put there, and the sync stood still meanwhile.
    Their data goes out together where the system can (Linux: wordstore._write_out), then each file has its own fsync,
    eight at a time.  Its own, not one for all: on a filesystem without one journal for every file (btrfs) the fsync
    of one says nothing of the others; and it costs no more (256 files here: 0.2 to 0.4 s either way)."""
    if not paths:
        return
    from concurrent.futures import ThreadPoolExecutor
    import wordstore
    wordstore._write_out(paths)
    with ThreadPoolExecutor(min(8, len(paths))) as pool:
        list(pool.map(wordstore._fsync, paths))


class Pull:
    def __init__(self, partner, transport=None):
        """transport: None (call the partner), or a callable (op, payload) ->
        (answer, bytes) standing for it -- _Upload, the send direction."""
        self.partner = partner
        self.transport = transport
        self.work = None
        self.peer_progress = False
        self.sent_progress = False
        self.rows = {}
        self.infos = {}
        self.staged = {}
        self.batch = transport is None             # a0.8.0: many at once, until the partner says it cannot
        self.calls = collections.Counter()         # the calls this pull made, by op (the tests count them)
        self.heard = 0.0                           # when the partner last answered (time.monotonic)
        self.texts, self.readers = set(), set()    # the books whose text, whose built reader, it is bringing (bringing())
        self.out = {"partner": partner, "taken": [], "adopted": [], "held": [], "waiting": [], "moved": [], "back": [],
                    "elsewhere": [], "failed": {}, "complete": False, "error": None,
                    "blobs": {"chunks": 0, "bytes": 0, "local": 0}}

    def _call(self, op, payload):
        self.calls[op] += 1
        if self.transport is not None:
            got = self.transport(op, payload)
            self.heard = time.monotonic()
            return got
        if self.work and self.peer_progress and op in ("sync.unit", "sync.blob", "sync.units", "sync.blobs") \
                and self.work.fields["title"]:
            payload["item"] = {k: self.work.fields[k] for k in ("kind", "title", "done", "total")}
            self.sent_progress = True
        got = _call(self.partner, op, payload)
        self.heard = time.monotonic()
        return got

    # -- the partner's version of a unit
    def info(self, uid):
        if uid not in self.infos:
            got, _ = self._call("sync.unit", {"unit": uid})
            if not got.get("ok"):
                raise Failed("%s: %s" % (uid, got.get("error") or "refused"))
            self.infos[uid] = got
        return self.infos[uid]

    def made(self, uid, info):
        """When the partner's version was made; an older partner says it in its rows alone (a0.8.0), or not at all."""
        at = info.get("at", (self.rows.get(uid) or {}).get("at"))
        return float(at) if isinstance(at, (int, float)) and not isinstance(at, bool) else None

    # -- many at once (a0.8.0)
    def _batched(self, op, payload):
        """One batched call -> its answer, or None when the partner cannot answer it (an older Parseh: from then
        on this pull goes one at a time)."""
        if not self.batch:
            return None
        try:
            got = self._call(op, payload)
        except Failed as e:
            if not _unknown_op(e):
                raise
            self.batch = False
            return None
        if not got[0].get("ok"):
            self.batch = False
            return None
        return got

    def prefetch(self, uids):
        """The descriptions of many units in one call (sync.units), then their small files in a few
        (sync.blobs), so that take() finds them here: a deck of five hundred exercises no longer makes a
        thousand round trips.  The writes are take()'s, one unit at a time, as before."""
        need = [u for u in uids if u not in self.infos]
        for i in range(0, len(need), UNITS_BATCH):
            got = self._batched("sync.units", {"units": need[i:i + UNITS_BATCH]})
            if got is None:
                return
            for uid, info in (got[0].get("units") or {}).items():
                if isinstance(info, dict) and info.get("ok"):
                    self.infos[uid] = info
        want, d = [], _incoming()
        for uid in uids:
            info = self.infos.get(uid)
            if not info or info.get("deleted"):
                continue
            try:
                u = syncunits.locate(uid)
                absent = _absent_for(u, info)
            except (KeyError, ValueError):
                continue
            for k, sha in _all_files(info).items():
                if k in absent or sha in self.staged or not _is_sha(sha) or _in_place(u, k, sha):
                    continue
                final = os.path.join(d, sha)
                if os.path.isfile(final) or os.path.isfile(final + ".part") or local_file(sha) is not None:
                    continue                           # stage() finds it here, or goes on from where it stopped
                want.append(sha)
        self.prefetch_blobs(list(dict.fromkeys(want)))

    def prefetch_blobs(self, shas):
        d = _incoming()
        with _STAGING_GUARD:
            _STAGING_USERS[self] = d
        while shas:
            got = self._batched("sync.blobs", {"shas": shas[:BLOBS_BATCH], "max": BATCH_BYTES})
            if got is None:
                return
            meta, data = got
            data, off, written = data or b"", 0, []
            for f in meta.get("files") or []:
                sha, size = f.get("sha"), int(f.get("size") or 0)
                piece = data[off:off + size]
                off += size
                if not _is_sha(sha) or len(piece) != size or hashlib.sha256(piece).hexdigest() != sha:
                    continue                           # stage() fetches it again, alone
                final = os.path.join(d, sha)
                if not os.path.isfile(final):
                    tmp = final + ".%s.tmp" % secrets.token_hex(4)
                    with open(tmp, "wb") as fh:
                        fh.write(piece)
                    written.append((tmp, final))
                self.staged[sha] = final
                self.out["blobs"]["chunks"] += 1
                self.out["blobs"]["bytes"] += size
            # ON DISK TOGETHER (one after another, a file's own fsync costs a tenth of a second on a slow disk, and a
            # deck brings a thousand), and only then put in place: what is in incoming/ under its name is whole, as a
            # file fetched alone is.  Then the folder, which holds the names
            _flush_files([t for t, _ in written])
            for tmp, final in written:
                with _STAGING_GUARD:
                    lock = _BLOB_LOCKS.get(final)
                    if lock is None:
                        lock = _BLOB_LOCKS[final] = threading.Lock()
                with lock:
                    if os.path.isfile(final):
                        os.unlink(tmp)                 # another pull placed the same file meanwhile
                    else:
                        os.replace(tmp, final)
            if written:
                storeguard._sync_dir(d)
            later = [x for x in meta.get("later") or [] if _is_sha(x)]
            if not meta.get("files") and later:
                return                                 # nothing fitted: those go alone
            shas = later + shas[BLOBS_BATCH:]

    # -- files, by content
    def stage(self, files):
        """{inner: sha} -> {sha: a checked local path}, fetching what is missing."""
        got = {}
        for sha in sorted(set(files.values())):
            got[sha] = self._blob(sha)
        return got

    def _blob(self, sha):
        if sha in self.staged:
            return self.staged[sha]
        if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
            raise Failed("a file name that is not a sha256")
        d = _incoming()
        final = os.path.join(d, sha)
        with _STAGING_GUARD:
            _STAGING_USERS[self] = d
            lock = _BLOB_LOCKS.get(final)
            if lock is None:
                lock = _BLOB_LOCKS[final] = threading.Lock()
        # Same hash, one resumable .part writer. A second request reuses the
        # checked result. Unrelated blobs can still arrive at the same time.
        with lock:
            return self._stage_file(sha, final)

    def _stage_file(self, sha, final):
        if os.path.isfile(final) and syncunits.sha256_file(final) == sha:
            self.staged[sha] = final
            return final
        here = local_file(sha)
        if here is not None:                       # a file both have: never sent
            tmp = final + ".%s.tmp" % secrets.token_hex(4)
            shutil.copyfile(here, tmp)
            if syncunits.sha256_file(tmp) == sha:
                os.replace(tmp, final)
                self.out["blobs"]["local"] += 1
                self.staged[sha] = final
                return final
            os.unlink(tmp)
        up = self.transport.uploaded(sha) if hasattr(self.transport, "uploaded") else None
        if up is not None:                         # sent by a partner that only calls: checked, moved in
            if syncunits.sha256_file(up) == sha:
                os.replace(up, final)
                self.staged[sha] = final
                return final
            os.unlink(up)
        part = final + ".part"
        offset = os.path.getsize(part) if os.path.isfile(part) else 0
        size = None
        if offset and self.work:
            self.work.update(resumed=True, bytes_done=offset)
        with open(part, "ab") as fh:
            while size is None or offset < size:
                payload = {"sha": sha, "offset": offset, "length": CHUNK}
                meta, data = self._call("sync.blob", payload)
                if not meta.get("ok"):
                    raise Failed("file %s…: %s" % (sha[:12], meta.get("error") or "refused"))
                size = int(meta.get("size") or 0)
                data = data or b""
                if hashlib.sha256(data).hexdigest() != meta.get("chunk"):
                    raise Failed("file %s…: a chunk arrived damaged" % sha[:12])
                if not data and offset < size:
                    raise Failed("file %s…: the partner sent nothing" % sha[:12])
                fh.write(data)
                fh.flush()
                offset += len(data)
                if self.work and size >= CHUNK:
                    self.work.update(bytes_done=offset, bytes_total=size)
                self.out["blobs"]["chunks"] += 1
                self.out["blobs"]["bytes"] += len(data)
            os.fsync(fh.fileno())
        if syncunits.sha256_file(part) != sha:
            os.unlink(part)                        # begun again next time
            raise Failed("file %s…: its content does not match its name" % sha[:12])
        os.replace(part, final)
        self.staged[sha] = final
        return final

    # -- one unit
    def take(self, uid, why="incoming", force=False):
        """Write the partner's version of uid here -> "taken", "waiting"
        (an editor holds it), "moved" (it changed here meanwhile) or "same"."""
        info = self.info(uid)
        info = dict(info, at=self.made(uid, info))
        u = syncunits.locate(uid)
        mine = synclog.get(uid)
        if not force and mine is not None and synclog.compare(mine["vv"], info["vv"]) != "behind":
            return "same"                          # it moved on the partner meanwhile: next time
        files = _all_files(info)
        for inner in files:
            if not _safe_inner(inner[5:] if inner.startswith("lang:") else inner):
                raise Failed("%s: a file name that climbs out: %s" % (uid, inner))
        # a0.7.1, 4A: on a device that holds this unit light, its heavy files absent here are not staged; they
        # become the record's entries (docs/sync.md "Taking a partner's version without its heavy files")
        absent = _absent_for(u, info) if not info.get("deleted") else {}
        # a0.7.3: a file already in its place with this content is not staged (_write_files leaves it as it is,
        # and the write below first checks that nothing here changed): a unit moved here by renaming (a video
        # whose language changed) takes only the files that differ, never a second copy of its film
        staged = self.stage({k: v for k, v in files.items() if k not in absent and not _in_place(u, k, v)})
        was = self.work.fields.get("phase") if self.work else None
        if self.work:
            self.work.update(phase="applying")     # a0.7.5: the write itself, which calls nothing
        try:
            with _writing_unit(uid):
                snap = syncunits.snapshot(u, synclog.filehash)
                was = None if mine is None or mine["deleted"] else mine["hash"]
                if (snap["hash"] if snap else None) != was:
                    raise _Moved(uid)
                if snap is not None:
                    synckeep.keep(uid, "deletion" if info["deleted"] else why, self.partner)
                job = {"unit": uid, "partner": self.partner, "info": info,
                       "staged": {s: p for s, p in staged.items()}, "absent": absent, "at": time.time()}
                storeguard.write_json(_journal(), job)
                try:
                    _apply(u, info, staged, self.partner, absent)
                except Failed:
                    # a write that ended in a known refusal is not one to finish later: this unit
                    # fails, and the next unit's write is not held up by its journal
                    os.unlink(_journal())
                    raise
                os.unlink(_journal())
        except synclock.Busy:
            return "waiting"
        except _Moved:
            return "moved"
        finally:
            if self.work and was:
                self.work.update(phase=was)
        synclog.touch(u.where)
        for cb in list(ON_TAKEN):
            try:
                cb(uid, self.partner)
            except Exception as e:                  # noqa: BLE001 -- a listener never stops sync
                print("!! sync: a listener failed on %s: %s" % (uid, e), flush=True)
        return "taken"

    def _will_bring(self, todo, mine, theirs, builds, holds, only):
        """Said as soon as it is known (a0.8.11): the books whose text this pull takes, and those whose reader the
        partner has built from the very text this install will then have (syncbuilds.take)."""
        self.texts = {u for u in todo if u.startswith("book:") and not theirs[u].get("deleted")}
        for uid, parts in (builds if isinstance(builds, dict) else {}).items():
            b = parts.get("reader") if isinstance(parts, dict) and uid.startswith("book:") else None
            text = theirs.get(uid) if uid in self.texts else mine.get(uid)
            if isinstance(b, dict) and b.get("files") and text and b.get("source") == text.get("hash") and holds(uid) \
                    and (not only or owner_of(uid) == only):
                self.readers.add(uid)

    # -- the whole exchange
    def run(self, only=None):
        recover(self.work)
        if self.work:
            self.work.update(phase="scanning")
        synclog.flush()
        synclog.scan()
        if self.work:
            self.work.update(phase="asking")
        _hooks(BEFORE_PULL, self.partner)          # lane C
        got, _ = self._call("sync.have", {})
        for _ in range(BUSY_TRIES):
            # a0.7.5: the partner is finishing a write a crash cut off (its start's recovery): asked again
            if got.get("ok") or not got.get("busy") or self.transport is not None:
                break
            if self.work:
                self.work.update(phase=_waiting(self.partner))
            time.sleep(BUSY_PAUSE)
            if self.work:
                self.work.update(phase="asking")
            got, _ = self._call("sync.have", {})
        if not got.get("ok"):
            raise Failed(got.get("error") or "refused")
        theirs = {r["unit"]: r for r in got.get("rows") or [] if isinstance(r, dict) and r.get("unit")}
        mine = {r["unit"]: r for r in synclog.rows()}
        self.rows = theirs
        self.peer_progress = got.get("progress") is True
        if self.transport is None and only is None:
            _take_wishes(got.get("wishes"))         # a0.8.1: the computer's "Also on <device>"
        holds = holder()
        # a0.7.3: the partner's MOVES first (a video whose language changed there), carried out here by renaming
        # the folder, so that what follows sees the new id as the next version of what is here and the old id's
        # tombstone as agreed -- no deletion asked, no file sent again
        self.out["moved"] = _carry_moves(self, theirs, mine, holds, only)
        if self.out["moved"]:
            mine = {r["unit"]: r for r in synclog.rows()}
            holds = holder()
        seen_pending, there = set(), {}
        todo = []
        # a0.8.0: where an edit meets a deletion, the edit wins and the whole thing comes back (above, comeback())
        forced, kept_back = set(), set()
        for g, e in sorted(comeback(mine, theirs, holds, only).items()):
            for uid in e["units"]:
                m, t = mine.get(uid), theirs.get(uid)
                if _live(m) and _tomb(t):
                    with contextlib.suppress(KeyError):
                        synclog.chosen(uid, t.get("vv") or {})     # ahead of the tombstone: it travels back there
                        kept_back.add(uid)
                elif not _live(m) and _live(t):
                    forced.add(uid)                                 # taken back from the partner
            self.out["back"].append(g)
            _settled(self.partner, {"what": "back", "unit": g, "units": e["units"], "deleted_here": e["deleted_here"]})
        for uid in sorted(theirs):
            if only and owner_of(uid) != only:
                continue
            t = theirs[uid]
            try:
                syncunits.locate(uid)
            except KeyError:
                self.out["failed"][uid] = "a unit this Parseh does not know"
                continue
            m = mine.get(uid)
            if not holds(uid):
                # a0.8.5: one this device deleted from afar (delete_elsewhere) is not "on <partner>" any more, even
                # before the partner has taken the deletion
                if not t.get("deleted") and not (_tomb(m) and synclog.compare(m.get("vv"), t.get("vv")) == "ahead"):
                    there[uid] = t.get("hash")
                continue
            if uid in kept_back:
                clear_pending(uid, self.partner)
                continue
            if uid in forced:
                todo.append(uid)
                continue
            what = decide(m, t)
            if what is None:
                clear_pending(uid, self.partner)
            elif what == "adopt":
                with contextlib.suppress(synclock.Busy), synclock.sync_write(uid):
                    synclog.adopt(uid, t["hash"], t["vv"], deleted=t["deleted"], by=self.partner,
                                  place=(m or {}).get("place"), files=(m or {}).get("files"),
                                  made=max((m or {}).get("at") or 0, t.get("at") or 0) or None)
                    self.out["adopted"].append(uid)
                clear_pending(uid, self.partner)
            elif what == "take":
                todo.append(uid)
            else:
                verdict = RULES.get(what, hold)(Case(self, uid, what, m, t))
                if verdict == HELD:
                    _record_pending(uid, self.partner, what, m, t)
                    seen_pending.add(uid)
                    self.out["held"].append(uid)
                else:
                    clear_pending(uid, self.partner)
        # a0.8.3 (the owner, 2026-12-11): what the partner holds when this install first pulls from it was there at
        # the pairing, never "new": heard at time 0, before any "seen" the pairing's answer sets
        heard = 0.0 if self.work is not None and self.work.fields.get("first") else time.time()
        with _one_write() as conn:
            if only is None:
                conn.execute("DELETE FROM elsewhere WHERE partner=?", (self.partner,))
                conn.execute("DELETE FROM elsewhere_info WHERE partner=?", (self.partner,))
                conn.execute("DELETE FROM elsewhere_vv WHERE partner=?", (self.partner,))
            for uid, h in there.items():
                conn.execute("INSERT OR REPLACE INTO elsewhere VALUES (?,?,?,?)",
                             (uid, self.partner, h, time.time()))
                # a0.8.5: its version, so that "Delete on every device" here can delete it there (delete_elsewhere)
                conn.execute("INSERT OR REPLACE INTO elsewhere_vv VALUES (?,?,?)",
                             (uid, self.partner, json.dumps(theirs[uid].get("vv") or {}, sort_keys=True)))
                # a0.8.1: when this device first heard of it, for "N new on <computer>"
                conn.execute("INSERT OR IGNORE INTO first_seen VALUES (?,?)", (uid, heard))
                if isinstance(theirs[uid].get("about"), dict):
                    conn.execute("INSERT OR REPLACE INTO elsewhere_info VALUES (?,?,?)",
                                 (uid, self.partner, json.dumps(theirs[uid]["about"], ensure_ascii=False)))
            for uid in theirs:
                if holds(uid) and uid in mine:
                    conn.execute("DELETE FROM elsewhere WHERE unit=?", (uid,))
        self.out["elsewhere"] = sorted(there)
        owners = sorted(set(map(owner_of, todo)))
        positions = {owner: i for i, owner in enumerate(owners, 1)}
        self._will_bring(todo, mine, theirs, got.get("builds"), holds, only)
        if self.work and self.work.fields.get("first"):
            counts = collections.Counter(r["kind"] for uid, r in theirs.items() if holds(uid) and
                                         not r.get("deleted") and r["kind"] in ("book", "video", "doc", "deck"))
            resumed = any(self.partner in row["vv"] for row in mine.values())
            self.work.update(counts=dict(counts), resumed=resumed, chosen=holding()["mode"] != "all")
        else:
            resumed = False
        current = None
        order = sorted(todo, key=owner_of)
        for n, uid in enumerate(order):
            if n % UNITS_BATCH == 0 and self.batch:
                self.prefetch(order[n:n + UNITS_BATCH])
            owner = owner_of(uid)
            if self.work and current != owner:
                _item(self.work, "receiving", owner, positions[owner], len(owners), theirs, resumed)
                resumed = False
            current = owner
            try:
                r = self.take(uid, force=uid in forced)
            except Failed as e:
                if e.transport:
                    raise
                self.out["failed"][uid] = str(e)
                continue
            finally:
                self.texts.discard(uid)
            if r == "taken":
                if uid in forced and _tomb(mine.get(uid)):
                    # taken BACK over this install's own deletion: the version it had would carry no more than the
                    # tombstone's vector (both of this install), and a partner holding that tombstone -- one that
                    # read this side half-way through the comeback -- would see the two as the same version.  So
                    # the version taken back is put ahead of the tombstone, as the side that kept it does above
                    with contextlib.suppress(KeyError):
                        synclog.chosen(uid, mine[uid].get("vv") or {})
                self.out["taken"].append(uid)
                clear_pending(uid, self.partner)
                with _LOCK:
                    _db().execute("DELETE FROM elsewhere WHERE unit=?", (uid,))
            elif r == "waiting":
                _record_pending(uid, self.partner, "editing", mine.get(uid), theirs[uid])
                seen_pending.add(uid)
                self.out["waiting"].append(uid)
            elif r == "moved":
                self.out["failed"][uid] = "it changed here while it came; next time"
        # lane G: the partner's builds that match the sources now here, and the
        # drawings this computer cannot make itself (lib/syncbuilds.py)
        try:
            import syncbuilds
            if self.work:
                self.work.update(phase="building", title="", done=0, total=0, bytes_done=0, bytes_total=0)
            self.out["builds"] = syncbuilds.after_pull(self, got, holds, only)
        except Failed as e:
            if e.transport:
                raise
            self.out["failed"]["builds"] = str(e)
        except Exception as e:                      # noqa: BLE001 -- builds never stop sync
            self.out["failed"]["builds"] = "%s" % e
        self.readers = set()                        # come, or not coming any more
        # a0.8.0: on a device, the computer's newer practice packs of the pairs it came from (lib/syncpacks.py)
        if only is None and self.transport is None:
            try:
                import syncpacks
                self.out["packs"] = syncpacks.after_pull(self, got)
            except Failed as e:
                if e.transport:
                    raise
                self.out["failed"]["packs"] = str(e)
            except Exception as e:                  # noqa: BLE001 -- a pack never stops sync
                self.out["failed"]["packs"] = "%s" % e
        # a0.7.1, 4A: which units the partner holds at the very hash held here (Remove from this device, freeing)
        self._agreed(theirs, only)
        if only is None:
            with _LOCK:
                conn = _db()
                for (uid,) in conn.execute("SELECT unit FROM pending WHERE partner=?",
                                           (self.partner,)).fetchall():
                    if uid not in seen_pending:
                        conn.execute("DELETE FROM pending WHERE unit=? AND partner=?", (uid, self.partner))
            if not self.out["failed"]:
                _sweep_incoming(self)
        self.out["complete"] = True
        _hooks(AFTER_PULL, self.partner, theirs, self.out)   # lane C
        return self.out


_PULLS = weakref.WeakSet()          # those running (_run)


def bringing():
    """The books a sync is bringing now, their text or their built reader -> {uid} (a0.8.11, lib/readerpass.py): of a
    partner that has answered, and was heard no longer ago than one call may take.  One that is only asked, or has gone
    silent in the middle, brings nothing."""
    now, out = time.monotonic(), set()
    with _LOCK:
        pulls = list(_PULLS)
    for p in pulls:
        if p.heard and now - p.heard <= TIMEOUT + 2:
            out |= set(p.texts) | set(p.readers)
    return out


def _pull_agreed(self, theirs, only):
    marks = []
    for uid, t in theirs.items():
        if only and owner_of(uid) != only:
            continue
        m = synclog.get(uid)
        same = (m is not None and not m["deleted"] and not t.get("deleted") and m["hash"] == t.get("hash"))
        marks.append((uid, m["hash"] if same else None))
    with _one_write():                              # one commit, not one per unit
        for uid, h in marks:
            _agree(uid, self.partner, h)


Pull._agreed = _pull_agreed


def _hooks(lst, *args):
    """lane C's callbacks around a pull; one that fails never stops sync."""
    for cb in list(lst):
        try:
            cb(*args)
        except Exception as e:                      # noqa: BLE001
            print("!! sync: a rule's hook failed: %s" % e, flush=True)


def decide(mine, theirs):
    """What the exchange does with one unit -> None (nothing here), "adopt"
    (the same content: merge the vectors), "take" (the plain case), or one
    of SITUATIONS (lane C's)."""
    if theirs is None:
        return None
    if mine is None:
        return None if theirs.get("deleted") else "take"
    md, td = bool(mine.get("deleted")), bool(theirs.get("deleted"))
    c = synclog.compare(mine.get("vv"), theirs.get("vv"))
    if md == td and (md or mine.get("hash") == theirs.get("hash")):
        return "adopt" if synclog.merge(mine.get("vv"), theirs.get("vv")) != mine.get("vv") else None
    if c in ("same", "ahead"):
        return None
    if c == "behind":
        # a0.8.0 (the owner's decision 2): a deletion made on the partner, of a unit untouched here since, is TAKEN
        # like any change -- kept here for a day, never asked.  Words' blocked list alone keeps its entries
        # against a deletion (the rules' "additions": the union of a list and nothing is the list)
        if td and syncunits.kind_of(theirs["unit"]) == "wordblock":
            return "deletion"
        return "take"
    if md or td:
        return "deletion"
    rule = syncunits.rule_of(theirs["unit"])
    if rule == syncunits.PROGRESS:
        return "progress"
    if rule == syncunits.ADDITIONS:
        return "additions"
    if rule == syncunits.LATEST:
        return "latest"
    if syncunits.kind_of(theirs["unit"]) == "setting":
        return "setting"
    return "both"


# ------------------------------------------------------------------ an edit meets a deletion (a0.8.0)
# THE EDIT WINS, AND THE WHOLE THING COMES BACK (the owner's decision 3, 2026-12-04).  A thing deleted on one side
# and changed on the other since they last agreed comes back everywhere -- never in pieces: a deck deleted on one
# computer while an exercise of it was studied on the other comes back whole, its options, every exercise and their
# progress, not as a lone schedule file in a folder with no deck (found 2026-12-04 with two real installs: the first
# answer of an exercise is a NEW progress unit, which the computer that deleted the deck simply took).
#
# The group of units that come back together:
#   * a whole thing (a book and its notes, a video and its notes, a deck and its exercises, a document, an Anki deck)
#     when its own unit is a tombstone on one side and live on the other;
#   * else an exercise with its progress (item:<deck>/<id> and progress:<deck>/<id>);
#   * else the unit alone.
# A group is in conflict when one side has a tombstone in it and the other side a live unit of it with a change the
# tombstone's side lacks (a later or concurrent version, or one it never had).  Both computers judge it from the
# same two lists of rows, so whichever pulls first, they agree: the side that kept it puts its versions ahead of the
# tombstones (synclog.chosen), the side that deleted it takes the other's versions back.
COME_BACK_ROOTS = ("book", "video", "doc", "deck", "ankideck", "wordset")   # wordset: a set of your own (a0.8.4)
# callbacks(partner, entry) for what sync settled by itself, for the line on Settings -> Devices (lane C keeps them):
# {"what": "back", "unit" (the group), "units", "deleted_here"} from here; {"what": "newer", ...} from the rules
ON_SETTLED = []


def _live(r):
    return r is not None and not r.get("deleted")


def _tomb(r):
    return r is not None and bool(r.get("deleted"))


def _group_of(uid, mine, theirs):
    owner = owner_of(uid)
    if syncunits.kind_of(owner) in COME_BACK_ROOTS:
        m, t = mine.get(owner), theirs.get(owner)
        if (_tomb(m) and _live(t)) or (_live(m) and _tomb(t)):
            return owner
    kind, _, name = uid.partition(":")
    if kind in ("item", "progress"):
        return "item:" + name
    return uid


def comeback(mine, theirs, holds=None, only=None):
    """{group: {"units": [uid], "deleted_here": bool}}: the groups where an edit meets a deletion, between this
    install's rows `mine` and the partner's `theirs` ({uid: row}).  Pure: nothing is written."""
    groups = collections.defaultdict(set)
    for uid in set(mine) | set(theirs):
        if (only and owner_of(uid) != only) or (holds is not None and not holds(uid)):
            continue
        groups[_group_of(uid, mine, theirs)].add(uid)

    def lacks(live, other, other_deleted_some):
        if other is None:
            return other_deleted_some              # a unit the deleting side never had: made since, or never sent
        return _tomb(other) and synclog.compare(live.get("vv"), other.get("vv")) in ("ahead", "both")
    out = {}
    for g, uids in groups.items():
        tomb_here = any(_tomb(mine.get(u)) for u in uids)
        tomb_there = any(_tomb(theirs.get(u)) for u in uids)
        if not (tomb_here or tomb_there):
            continue
        hit_here = any(_live(mine.get(u)) and not _live(theirs.get(u)) and lacks(mine[u], theirs.get(u), tomb_there)
                       for u in uids)
        hit_there = any(_live(theirs.get(u)) and not _live(mine.get(u)) and lacks(theirs[u], mine.get(u), tomb_here)
                        for u in uids)
        if hit_here or hit_there:
            out[g] = {"units": sorted(uids), "deleted_here": bool(tomb_here and hit_there)}
    return out


def _settled(partner, entry):
    for cb in list(ON_SETTLED):
        try:
            cb(partner, entry)
        except Exception as e:                      # noqa: BLE001 -- a line on a page never stops sync
            print("!! sync: a settled line failed: %s" % e, flush=True)


def _prune(folder, stop):
    """Remove empty folders from `folder` up to (not including) `stop`."""
    folder, stop = os.path.abspath(folder), os.path.abspath(stop)
    while folder != stop and folder.startswith(stop + os.sep):
        try:
            os.rmdir(folder)
        except OSError:
            return
        folder = os.path.dirname(folder)


def _del_key(path, key):
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError):
        return
    cur, keys = doc, list(key)
    while len(keys) > 1:
        k = keys.pop(0)
        if k.startswith("#"):
            field, want = k[1:], keys.pop(0)
            if isinstance(cur, list):
                cur[:] = [r for r in cur if not (isinstance(r, dict) and r.get(field) == want)]
            break
        cur = cur.get(k) if isinstance(cur, dict) else None
        if cur is None:
            return
    else:
        if isinstance(cur, dict):
            cur.pop(keys[0], None)
    storeguard.write_json(path, doc)


def _place(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = "%s.%s.tmp" % (dst, secrets.token_hex(4))
    shutil.copyfile(src, tmp)
    os.replace(tmp, dst)


def _write_files(u, want, staged, top):
    """The unit's files become `want` {inner: sha}: missing or different ones
    placed from `staged` {sha: path}, the others removed."""
    now = syncunits.files_of(u)
    for inner, sha in sorted(want.items()):
        dst = syncunits.path_of(u, inner)
        if os.path.isfile(dst) and synclog.filehash(dst) == sha:
            continue
        _place(staged[sha], dst)
    for inner, p in now.items():
        if inner not in want:
            with contextlib.suppress(OSError):
                os.unlink(p)
            if top:
                _prune(os.path.dirname(p), top)


def _absent_for(u, info):
    """{inner: {"sha", "size"}} of the partner's heavy files this device does not take now: the unit is held light
    here and the file is not present (one present was fetched by the person, so its new version comes too)."""
    import syncheavy
    if u.key is not None or not syncheavy.light(u.id):
        return {}
    sizes = info.get("sizes") if isinstance(info.get("sizes"), dict) else {}
    out = {}
    for inner, sha in (info.get("files") or {}).items():
        if not syncheavy.heavy(u.id, inner):
            continue
        try:
            here = os.path.isfile(syncunits.path_of(u, inner))
        except (KeyError, ValueError):
            here = False
        if not here:
            size = sizes.get(inner)
            out[inner] = {"sha": sha, "size": size if isinstance(size, int) else None}
    return out


def _apply(u, info, staged, partner, absent=None):
    """Make unit u here what `info` says, from the staged files, and record
    it as the partner's version.  Idempotent: recover() runs it again after
    a crash.  Inside synclock.sync_write(u.id).  `absent` (a0.7.1, 4A): the
    heavy files not taken, written as the unit's record after the files and
    before the hash check."""
    gone = bool(info.get("deleted"))
    files = None
    if u.key is not None:
        if gone:
            _del_key(u.where, u.key)
        else:
            synckeep._set_key(u.where, u.key, info["value"])
        if u.kind == "language":
            _write_files(u, {} if gone else (info.get("lang_files") or {}), staged, None)
    else:
        files = {} if gone else (info.get("files") or {})
        absent = absent or {}
        _write_files(u, {k: v for k, v in files.items() if k not in absent}, staged, _shelf_of(u))
        if not gone and u.kind in syncunits._FOLDER_KINDS:
            import syncheavy
            syncheavy.write_record(u, absent)
    snap = syncunits.snapshot(u, synclog.filehash)
    if (snap["hash"] if snap else None) != (None if gone else info["hash"]):
        raise Failed("%s: written, but it does not match the partner's version" % u.id)
    synclog.adopt(u.id, info["hash"], info["vv"], files=None if gone else files,
                  deleted=gone, by=partner, place=u.where, made=info.get("at"))


def _shelf_of(u):
    for top in syncunits.SHELVES.values():
        if u.where == top or u.where.startswith(top.rstrip(os.sep) + os.sep):
            return top
    return None


def _sweep_incoming(pull):
    """A complete pull may clean the cache after its last active reader.
    Keep resumable parts and files an interrupted placement still needs."""
    d = _incoming()
    now = time.time()
    with _STAGING_GUARD:
        _STAGING_USERS.pop(pull, None)
        if d in _STAGING_USERS.values() or _any_journal():
            return
        for n in os.listdir(d):
            p = os.path.join(d, n)
            try:
                if not n.endswith(".part") or now - os.path.getmtime(p) > PART_DAYS * 86400:
                    os.unlink(p)
            except OSError:
                continue


@contextlib.contextmanager
def _writing_unit(uid):
    # Downloads proceed independently. Only final placement shares one
    # journal, acquired before the editor's unit lock, just as in recovery.
    with _APPLY_LOCK:
        _recover_all()
        if os.path.isfile(_journal()):
            raise Failed("the previous interrupted sync write is waiting to finish")
        if os.path.isfile(_parked(uid)):
            # its cut write waits for the editor that holds it; the other units go on
            raise synclock.Busy(uid, ["an editor"])
        with synclock.sync_write(uid):
            yield


def _in_place(u, inner, sha):
    """Is the file `inner` of unit u here already, with this content?"""
    if u.key is not None or inner.startswith("lang:"):
        return False
    try:
        p = syncunits.path_of(u, inner)
        return os.path.isfile(p) and synclog.filehash(p) == sha
    except (KeyError, ValueError, OSError):
        return False


# ------------------------------------------------------------------ moves (a0.7.3)
MOVABLE = ("video",)        # the whole things whose id may change: a video's language folder (youtube/lib/vidlang.py)


def note_prefix(owner):
    """The id prefix of the notes kept inside a book or a video: video:english/x -> note:video/english/x/."""
    kind, _, name = owner.partition(":")
    return "note:%s/%s/" % (kind, name)


def rename_owner(old, new):
    """A whole thing's id changed here (a move): what this device chose for it follows it -- left out, held
    without its heavy files, fetched -- and what a partner was known to hold of it is forgotten."""
    h = holding()
    changed = False
    if old in h["units"]:
        h["units"][new] = h["units"].pop(old)
        changed = True
    if old in h["light"]["units"]:
        h["light"]["units"][new] = h["light"]["units"].pop(old)
        changed = True
    if changed:
        _write_holding(h)
    with _one_write() as conn:
        if conn.execute("DELETE FROM fetched WHERE unit=?", (old,)).rowcount:
            conn.execute("INSERT OR REPLACE INTO fetched VALUES (?,?)", (new, time.time()))
        for t in ("elsewhere", "elsewhere_info", "elsewhere_vv", "agreed"):
            conn.execute("DELETE FROM %s WHERE unit=? OR unit LIKE ?" % t, (old, note_prefix(old) + "%"))


def _carry_moves(pull, theirs, mine, holds, only=None):
    """The partner's moves, carried out here -> [[old id, new id]].  A whole thing whose tombstone says where it
    went (`moved_to`), held here at its old id and NOT changed here since the partner last had it (this side is
    behind the tombstone), with nothing yet at the new id: its folder is renamed to the new place and the change
    log told (synclog.moved_in), its notes with it.  What the partner changed besides then comes as the next
    version of the new id (only the files that differ, _in_place); the old id's tombstone is agreed.  Anything
    else -- changed here too, held at one id and not the other, an editor holding it -- is left to the plain
    rules: the new id is taken whole (its files found on this shelf, never sent) and the old one's deletion is
    asked, so nothing is lost without a word."""
    done = []
    for uid in sorted(theirs):
        t = theirs[uid]
        new = t.get("moved_to")
        if not (t.get("deleted") and isinstance(new, str) and syncunits.kind_of(uid) in MOVABLE):
            continue
        if syncunits.kind_of(new) != syncunits.kind_of(uid) or new == uid:
            continue
        if only and only not in (uid, new):
            continue
        tn, m = theirs.get(new), mine.get(uid)
        if not tn or tn.get("deleted") or not m or m["deleted"]:
            continue
        if (mine.get(new) and not mine[new]["deleted"]) or not holds(uid) or not holds(new):
            continue
        if synclog.compare(m["vv"], t.get("vv")) != "behind":
            continue
        try:
            old_u, new_u = syncunits.locate(uid), syncunits.locate(new)
        except KeyError:
            continue
        if os.path.exists(new_u.where) or not os.path.isdir(old_u.where):
            continue
        olds, news = note_prefix(uid), note_prefix(new)
        notes = sorted(r for r in mine if r.startswith(olds) and not mine[r]["deleted"])
        try:
            with _APPLY_LOCK, contextlib.ExitStack() as held:
                _recover_all()
                if os.path.isfile(_journal()):
                    break                          # a cut write waits to be finished first: next time
                for one in [uid, new] + notes + [news + n[len(olds):] for n in notes]:
                    held.enter_context(synclock.sync_write(one))
                snap = syncunits.snapshot(old_u, synclog.filehash)
                if snap is None or snap["hash"] != m["hash"]:
                    continue                       # it changed here meanwhile: the plain rules, next time
                os.makedirs(os.path.dirname(new_u.where), exist_ok=True)
                os.rename(old_u.where, new_u.where)
                synclog.moved_in(uid, new_u, t.get("vv"), by=pull.partner)
                for n in notes:
                    nn = news + n[len(olds):]
                    try:
                        nu = syncunits.locate(nn)
                    except KeyError:
                        continue
                    tnote = theirs.get(n) or {}
                    synclog.moved_in(n, nu, tnote.get("vv") if tnote.get("deleted") else None, by=pull.partner)
                rename_owner(uid, new)
        except synclock.Busy:
            continue                               # an editor holds it: the plain rules, once it closes
        except OSError as e:
            pull.out["failed"][uid] = "it could not be moved to its new place here: %s" % e
            continue
        done.append([uid, new])
        for cb in list(ON_MOVED):
            try:
                cb(uid, new, pull.partner)
            except Exception as e:                 # noqa: BLE001 -- a listener never stops sync
                print("!! sync: a listener failed on the move of %s: %s" % (uid, e), flush=True)
    return done


def recover(work=None):
    """Finish a unit whose write a crash cut off (config/sync/applying.json,
    or one set aside in applying-waiting/ for an editor), before anything
    records the half-written state as this computer's own change.  -> the
    (first) unit finished, or None.  With no journal it returns at once: the
    lock is held through a whole film's copy, and the ops that call this
    (sync.have, sync.offer) must not wait for it past their deadline.
    While it finishes one, it is work in /__work (a0.7.5): `work` (the record
    of the sync it is part of: a session, the partner's record of its call)
    says "recovering", or a record of its own does."""
    if not _any_journal():
        return None
    own = None
    if work is not None:
        work.update(phase="recovering")
    else:
        own = workstate.Work("sync", "", phase="recovering", partner_name="")
    try:
        with _APPLY_LOCK:
            done = _recover_all()
    finally:
        if own is not None:
            own.close()
    return done[0] if done else None


# THE START'S RECOVERY (a0.7.5, P1): serve.py calls prepare() before it binds -- cheap: the ops registered, the
# sessions a restart cut (and one per partner for the start's sync) open again, each saying "recovering" while a
# journal waits -- and recover_at_start() after, in a thread of its own (serve.py AFTER_BIND).  Until it is done,
# sync.have and sync.offer wait for it at most RECOVERY_WAIT s and then answer busy (the caller asks again a moment
# later: Pull.run, push); a pull or a send from here waits for it on _APPLY_LOCK; the pages answer meanwhile.
RECOVERY_WAIT = 20.0
BUSY_PAUSE = 3.0             # seconds before a pull or a send asks again a partner that answered busy
BUSY_TRIES = 40
_READY = threading.Event()
_READY.set()
_START = {"sessions": [], "work": None}
_BUSY = {"ok": False, "busy": True, "error": "busy: finishing a sync cut off earlier"}


def wait_recovered(timeout=None):
    """-> True once no recovery of the start's is pending (at once when none is)."""
    return _READY.is_set() or _READY.wait(timeout)


def prepare():
    """Before the server answers: the ops registered (a partner's call is answered, or told busy, from the first
    moment), and the start's sync asked for -- its sessions open, saying "recovering" when a write a crash cut
    off waits to be finished.  Cheap: a look for the journal and the partners' list."""
    with contextlib.suppress(Exception):
        register()
    pending = _any_journal()
    if pending:
        _READY.clear()
    sessions = []
    for p in _partners():
        s = _open(p["id"], "start", phase="recovering" if pending else "starting", started=True)
        if pending:
            with _LOCK:
                s.steps += 1                        # the recovery is a step of the start's session
        sessions.append(s)
    _START.update(sessions=sessions if pending else [], work=None)
    if pending and not sessions:
        _START["work"] = workstate.Work("sync", "", phase="recovering", partner_name="")
    return pending


def recover_at_start():
    """After the bind (serve.py AFTER_BIND): finish what a crash cut off, then let the sync go on."""
    try:
        if not _READY.is_set():
            with _APPLY_LOCK:
                _recover_all()
    except Exception as e:                            # noqa: BLE001 -- never stops Parseh
        print("!! sync: could not finish a write cut off earlier: %s" % e, flush=True)
    finally:
        _READY.set()
        for s in _START["sessions"]:
            with _LOCK:
                s.steps -= 1
                if not s.steps:
                    s.until = time.monotonic() + START_WAIT
            s.work.update(phase="starting")
        if _START["work"] is not None:
            _START["work"].close()
        _START.update(sessions=[], work=None)


def _recover_all():
    done = []
    for j in [_journal()] + _parked():
        uid = _recover_journal(j)
        if uid:
            done.append(uid)
    return done


def _recover_journal(j):
    """One journal: finished -> its unit; dropped when it cannot ever be
    finished (a refusal, an unknown unit, a damaged journal, its files gone);
    kept when it may be later (a disk error), set aside per unit when an
    editor holds its unit."""
    if not os.path.isfile(j):
        return None
    uid = None
    try:
        with open(j, encoding="utf-8") as fh:
            job = json.load(fh)
        uid, info, staged = job["unit"], job["info"], job["staged"]
        u = syncunits.locate(uid)
        if all(os.path.isfile(p) for p in staged.values()):
            with synclock.sync_write(uid):
                _apply(u, info, staged, job.get("partner"), job.get("absent") or {})
            os.unlink(j)
            return uid
    except synclock.Busy as e:
        if j == _journal() and isinstance(uid, str):
            dest = _parked(uid)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            os.replace(j, dest)
        print("!! sync: a write cut off earlier waits for an editor: %s" % e, flush=True)
        return None
    except OSError as e:
        print("!! sync: could not finish a write cut off earlier: %s" % e, flush=True)
        return None
    except (ValueError, KeyError, TypeError, Failed) as e:
        print("!! sync: a write cut off earlier cannot be finished, dropped: %s" % e, flush=True)
    with contextlib.suppress(OSError):
        os.unlink(j)                               # nothing to finish it with: the scan sees what is there
    return None


# ------------------------------------------------------------------ the session: one sync, one record (a0.7.5, P1)
# A SESSION is one sync with one partner from the moment it is asked for -- a pairing, the start (the app's
# periodic wake starts the engine), a change here, "Sync now", a nudge -- to the end of its last step: the pull,
# the nudge and the partner's pull back, or a device's pull and its send, and the apply and the builds inside
# them.  It is ONE record in /__work (its Work, `id` = the session's id) that never closes between steps: queued
# it says "starting", between its own steps "waiting for the other computer" (or "device"), and "recovering",
# "asking", "receiving", "applying", "building", "sending" as it goes.  A session's id travels in every call to the
# partner ("session" in the payload), so the partner shows the same id (lib/workstate.py remote()); a nudge that
# carries it makes the partner's pull back part of it (op_nudge), and that pull's calls here update this
# session's own record ("sending") instead of making a second one.  The session ends when its last step ended:
# at once, or -- after a nudge the partner queued -- when the partner's pull says it ended (sync.end with
# `last`), or SESSION_WAIT s after the partner's last call.  While the session calls nothing for ALIVE_EVERY s (an
# apply, a build, waiting for the partner's apply, a recovery), the partner is told it goes on (sync.alive, with
# its phase), so its record does not lapse.  The id is kept on disk (config/sync/sessions.json) while the session is open: an
# engine killed in the middle opens the same one again at its start, and the record keeps its id across it.
START_WAIT = 60.0          # seconds a session asked for waits for its first step (no scheduler: it ends)
SESSION_WAIT = workstate.REMOTE_LAPSE   # seconds a session waits for the partner's next call
ALIVE_EVERY = 10.0         # seconds a session may call nothing before the partner is told it goes on (0: never)
_SESSIONS = {}
# sessions.json is written (fsync'd, storeguard) under this lock of its own, never under _LOCK: a request that reads
# the exchange's state (status() for the hub's sync line) must not wait for the disk behind a session's start or end
_SESSIONS_FILE = threading.Lock()
_CUR = threading.local()


def _is_sid(v):
    return isinstance(v, str) and 8 <= len(v) <= 64 and v.isalnum()


def _sid_of(payload):
    sid = payload.get("session") if isinstance(payload, dict) else None
    return sid if _is_sid(sid) else None


def _waiting(partner):
    return "waiting for the other device" if calls_only(partner) else "waiting for the other computer"


def _sessions_file(home):
    return os.path.join(home, "sessions.json")


def _saved_sessions(home):
    try:
        with open(_sessions_file(home), encoding="utf-8") as fh:
            doc = json.load(fh)
        return {k: v for k, v in doc.items() if isinstance(k, str) and _is_sid(v)}
    except (OSError, ValueError, AttributeError):
        return {}


def _save_session(s, ended=False):
    """Session `s`'s id kept in sessions.json while it is open, dropped once it `ended` (a later session's id for the
    same partner is left).  Called without _LOCK: by the session's own clock as it starts, by _close as it ends; a
    session that ended before its clock kept its id is not kept (_close sets `closed` before it drops it)."""
    home, partner, sid = s.home, s.partner, s.sid
    with _SESSIONS_FILE:
        doc = _saved_sessions(home)
        if not ended:
            if s.closed or doc.get(partner) == sid:
                return
            doc[partner] = sid
        elif doc.get(partner) == sid:
            del doc[partner]
        else:
            return
        try:
            os.makedirs(home, exist_ok=True)
            storeguard.write_json(_sessions_file(home), doc)
        except OSError as e:
            print("!! sync: could not keep the session's id: %s" % e, flush=True)


class Session:
    def __init__(self, partner, sid, phase, borrowed, why=""):
        self.home = _home()
        self.partner = partner
        self.borrowed = borrowed               # its id is the partner's (a nudge): no nudge back
        self.also_end = set()                  # the partner's sessions a nudge folded into this one
        self.called = False                    # the partner answered a call of this session
        self.steps = 0                         # steps running now
        self.until = time.monotonic() + START_WAIT   # while no step runs: when it ends, unheard
        self.last_call = time.monotonic()
        self.closed = False
        self.asks = 0                          # the pulls back it asked the partner for (its nudges), numbered
        self.waits = set()                     # ... those the partner queued and has not said done (sync.end)
        self.owed = {}                         # {the partner's session: the last such number it asked for here}
        self.told = {}                         # ... and the last one it was told is done
        self.pulled = False                    # this side has pulled in it: a nudge in it asks nothing more
        self.tell = False                      # asked for something new here: its next step nudges, borrowed or not
        self.received = 0                      # what its steps received and sent, all of them: its line says the
        self.sent = 0                          # whole sync, not only its last step (a0.8.0, UX review 12)
        self.stop = threading.Event()
        self.work = workstate.Work("sync", partner, id=sid, phase=phase, direction="receiving",
                                   partner_name=_name(partner), why=why or "")
        self.sid = self.work.id


def _session_of(partner, sid=None):
    with _LOCK:
        s = _SESSIONS.get((_home(), partner))
    if s is None or s.closed or (sid is not None and s.sid != sid):
        return None
    return s


def _open(partner, why="", sid=None, phase="starting", borrowed=False, started=None):
    """The session with `partner`: the one open, or a new one (with the id a restart cut, else `sid`, else
    new).  Only while the scheduler runs (or `started`): nothing else would ever end it."""
    with _LOCK:
        key = (_home(), partner)
        s = _SESSIONS.get(key)
        if s is not None and not s.closed:
            if sid and sid != s.sid:
                if not s.steps:
                    s.borrowed = True              # the partner has just pulled: this pull is the answer
                s.also_end.add(sid)
            return s
        if not (started or (_SCHED["thread"] is not None and _SCHED["thread"].is_alive())):
            return None
        saved = None if sid else _saved_sessions(_home()).get(partner)
        s = Session(partner, sid or saved, phase, bool(sid) and borrowed, why)
        if saved:
            # a session a kill cut, open again: the partner knows it, and hears at once that it goes on
            s.called, s.last_call = True, 0.0
        _SESSIONS[key] = s
    workstate.forget_remote(s.sid)              # the partner's record of it: this side's own shows now
    threading.Thread(target=_watch, args=(s,), name="sync-session-%s" % partner[:8], daemon=True).start()
    return s


def _watch(s):
    """A session's clock: it ends when no step runs past its deadline; it tells the partner it goes on.  It first
    keeps the session's id on disk, out of _LOCK (request() and _open hold it)."""
    _save_session(s)
    while not s.stop.wait(1.0):
        now = time.monotonic()
        with _LOCK:
            lapsed = not s.steps and s.until is not None and now > s.until
            alive = bool(ALIVE_EVERY) and s.called and now - s.last_call >= ALIVE_EVERY
        if lapsed:
            _close(s, tell=False)
            return
        if alive:
            s.last_call = now
            try:
                _call(s.partner, "sync.alive", {"session": s.sid, "phase": s.work.fields.get("phase")}, timeout=10)
            except Exception:                      # noqa: BLE001 -- an older partner, or one away: it lapses
                pass


@contextlib.contextmanager
def _step(s):
    """One step of a session in this thread: no deadline while it runs; calls to the partner carry its id."""
    if s is None:
        yield None
        return
    with _LOCK:
        s.steps += 1
        s.until = None
    was = getattr(_CUR, "s", None)
    _CUR.s = s
    try:
        yield s
    finally:
        _CUR.s = was
        with _LOCK:
            s.steps -= 1


def _settle(s):
    """After a step: the session goes on with its next step (asked again meanwhile), waits for a pull back it asked
    the partner for (s.waits: whichever of its steps asked), or ends."""
    if s is None:
        return
    with _LOCK:
        if s.closed or s.steps:
            return
        if s.partner in _SCHED["wanted"] and _SCHED["thread"] is not None and _SCHED["thread"].is_alive():
            s.until = time.monotonic() + START_WAIT           # asked again meanwhile: its next step, same record
            phase = "starting"
        elif s.waits:
            s.until = time.monotonic() + SESSION_WAIT
            phase = _waiting(s.partner)
        else:
            phase = None
    if phase:
        s.work.update(phase=phase, **_FRESH)
    else:
        _close(s)


def _end_of(s, sid):
    """sync.end's payload for the partner's (or the shared) session `sid`: how far its asks are answered."""
    n = s.owed.get(sid)
    return dict({"session": sid, "last": True}, **({"answered": n} if n else {}))


def _answer(s, owed):
    """A step has ended: the pulls back the partner had asked for before it began (`owed`) are done, and it is told so
    NOW, not when this session ends.  So a session waits for a pull, never for the other's session: both waiting for
    the other's end, neither would (a0.8.7).  Asked again meanwhile, the next step says it; a session about to end says
    it itself (_close)."""
    with _LOCK:
        if s.closed or s.partner in _SCHED["wanted"]:
            return
        say = [sid for sid, n in sorted(owed.items())
               if s.owed.get(sid) == n and s.told.get(sid) != n and (sid != s.sid or s.waits)]
    for sid in say:
        try:
            _call(s.partner, "sync.end", _end_of(s, sid), timeout=3)
        except Exception:                          # noqa: BLE001 -- away: _close says it, or it lapses there
            return
        with _LOCK:
            s.told[sid] = owed[sid]


def _close(s, tell=True):
    """The session's end: the partner told (its record there ends now, not at its lapse), the record gone."""
    with _LOCK:
        if s.closed:
            return
        s.closed = True
        if _SESSIONS.get((s.home, s.partner)) is s:
            del _SESSIONS[(s.home, s.partner)]
    s.stop.set()
    if tell and s.called and not calls_only(s.partner):
        for sid in [s.sid] + sorted(s.also_end):
            try:
                _call(s.partner, "sync.end", _end_of(s, sid), timeout=3)
            except Exception:                      # noqa: BLE001 -- away, or older: its record lapses there
                break
    s.work.close()
    workstate.forget_remote(s.sid)
    _save_session(s, ended=True)


def close_sessions():
    """Every session ends (stop(); a test that moves the stores)."""
    with _LOCK:
        left = list(_SESSIONS.values())
    for s in left:
        _close(s, tell=False)


def _heard(partner, payload, phase, direction, item=None, have=None, size=None, keep=False):
    """A call from `partner`: its record here moves on (a0.7.5).  A call in a session of this side's own (the
    partner's pull back after a nudge) moves that session's record; any other names the partner's record of its
    session here (workstate.remote), or -- from an older partner, which names none -- the chunk markers as before."""
    sid = _sid_of(payload)
    s = _session_of(partner, sid) if sid else None
    if s is not None:
        if not keep:
            fields = {"phase": phase}
            if direction:
                fields["direction"] = direction
            if isinstance(item, dict):
                fields.update({k: item.get(k) for k in ("kind", "title", "done", "total")},
                              bytes_done=have or 0, bytes_total=size or 0)
            elif have is not None:
                fields.update(kind="", title="", done=0, total=0, bytes_done=have or 0, bytes_total=size or 0)
            s.work.update(**fields)
        elif phase and not s.steps:
            s.work.update(phase=phase)             # waiting for the partner, which says what it does meanwhile
        with _LOCK:
            # a keep-alive that names no work (the partner waits too) renews nothing: two that wait both lapse
            if not s.steps and (phase or not keep):
                s.until = time.monotonic() + SESSION_WAIT
        return
    if sid is None:
        if phase and not keep and isinstance(item, dict):
            workstate.remote_chunk(partner, phase, item, have, size)
        return
    workstate.remote(partner, sid, phase, direction, item=item, have=have, size=size, keep=keep)


class _Heard:
    """A partner's call as a record that says its phases (recover(), the ops)."""

    def __init__(self, partner, payload, direction):
        self.partner, self.payload, self.direction = partner, payload, direction

    def update(self, phase=None, **_):
        _heard(self.partner, self.payload, phase, self.direction)


# ------------------------------------------------------------------ one sync with one partner
_PLOCKS = {}
_STATUS = {}


def _plock(partner):
    with _LOCK:
        return _PLOCKS.setdefault((_home(), partner), threading.Lock())


def _note(partner, **kw):
    with _LOCK:
        st = _STATUS.setdefault((_home(), partner), {"partner": partner, "state": "idle", "last_ok": None,
                                                     "last_error": None, "last_error_at": None, "last": None,
                                                     "why": None})
        if kw.get("state") == "running":
            st["ok_before"] = st.get("last_ok")
        st.update(kw)


def _ended(partner, at, error=None, sending=False, **kw):
    """How a sync with `partner` ended, for the pages (a0.8.3): a good one clears the error of an earlier one;
    a failed one keeps the time of the last good one ("the one before succeeded at ...").  `sending`: the send
    that follows a device's good pull failed, so the whole sync did: the good one is the one before that pull."""
    _note(partner, **kw)
    with _LOCK:
        st = _STATUS[(_home(), partner)]
        if error:
            st["last_error"], st["last_error_at"] = error, at
            if sending:
                st["last_ok"] = st.get("ok_before")
        else:
            st["last_ok"], st["last_error"], st["last_error_at"] = at, None, None
        return st.get("last_ok")


def sync_from(partner, only=None, why="", wait=True, work=None, sid=None):
    """Pull from one partner -> {"partner", "taken", "adopted", "held",
    "waiting", "elsewhere", "failed" {uid: reason}, "complete", "error",
    "blobs" {"chunks", "bytes", "local"}}.  {"busy": True} when a
    sync with that partner is already running (and wait is False).  `work`:
    the live indication to report in (sync_with's, kept open past the pull);
    without it the pull opens and closes its own, under `sid` when given
    (a nudge's: the partner's session, a0.7.5)."""
    if _removed_us(partner):
        # lane H: that partner removed this computer -- no call until paired again
        return {"partner": partner, "complete": False, "removed_you": True,
                "error": "this partner removed this computer"}
    if calls_only(partner):
        # a0.7.1: a partner that only calls is never pulled from -- it sends in its own call
        return {"partner": partner, "complete": False, "calls_only": True,
                "error": "%s only calls: it syncs when it calls this computer" % _name(partner)}
    lock = _plock(partner)
    if not lock.acquire(blocking=wait):
        return {"partner": partner, "busy": True, "complete": False}
    return _run(partner, Pull(partner), only, why, lock, work, sid=sid)


def sync_upload(partner, rows, infos, only=None, why="it sent its changes", sid=None):
    """The send direction's last step, on the receiving computer: a pull whose
    transport is what `partner` sent (its rows, descriptions and files) ->
    a pull's summary.  The same rules, keeping and locks as sync_from."""
    lock = _plock(partner)
    if not lock.acquire(timeout=APPLY_TIMEOUT / 2):
        return {"partner": partner, "busy": True, "complete": False}
    out = _run(partner, Pull(partner, transport=_Upload(partner, rows, infos)), only, why, lock, sid=sid)
    if out.get("complete") and not out.get("failed"):
        _sweep_uploads(partner)
    return out


def _sweep_uploads(partner):
    """After a complete apply: what is left of the partner's files is no longer
    needed; a partial one is kept PART_DAYS for its next send to continue."""
    d = _uploads(partner)
    now = time.time()
    for n in os.listdir(d):
        p = os.path.join(d, n)
        try:
            if not n.endswith(".part") or now - os.path.getmtime(p) > PART_DAYS * 86400:
                os.unlink(p)
        except OSError:
            continue


_FRESH = dict(kind="", title="", done=0, total=0, bytes_done=0, bytes_total=0, counts={}, resumed=False)


def _run(partner, p, only, why, lock, work=None, sid=None):
    """One Pull run under the partner's lock (taken by the caller), noted for the pages.  Its own record (no
    `work`) takes the id `sid` when given: the partner's session, whose record here it continues."""
    try:
        with _LOCK:
            row = _db().execute("SELECT doc FROM runs WHERE partner=?", (partner,)).fetchone()
            last = json.loads(row[0]) if row else {}
        first = _first(partner, p, last)
        if work is not None:
            work.update(phase="scanning", direction="receiving", first=first, partner_name=_name(partner), **_FRESH)
            p.work = work
        else:
            p.work = workstate.Work("sync", partner, phase="scanning", direction="receiving", first=first,
                                    partner_name=_name(partner), id=sid)
            if sid:
                workstate.forget_remote(sid)
        _note(partner, state="running", why=why or None, started=time.time())
        with _LOCK:
            _PULLS.add(p)
        try:
            # synclog's writes from this thread are this install's; the sqlite
            # connection is shared, so the lock keeps them in one order
            p.run(only=only)
            if p.sent_progress:
                with contextlib.suppress(Failed):
                    _call(partner, "sync.end", {"received": _received(p.out)}, timeout=3)
        except Failed as e:
            p.out["error"] = str(e)
    finally:
        with _LOCK:
            _PULLS.discard(p)
        try:
            p.out["at"] = time.time()
            if p.work:
                p.out["first_complete"] = not p.work.fields["first"] or (p.out["complete"] and only is None)
                line = (p.out["error"] or "%d received · %d waiting · %d failed" % (
                    _in_session(_received(p.out)), len(p.out["held"]) + len(p.out["waiting"]), len(p.out["failed"])))
                workstate.result(partner, line)
                if work is None:
                    if sid:
                        # the caller's session goes on after this step (a device's next sync, its end): its record
                        # here waits for its next call or its end, the same id, never idle in between
                        workstate.remote(partner, sid, _waiting(partner), None, have=0, size=0)
                    p.work.close()
            ok = _ended(partner, p.out["at"], None if p.out["complete"] else (p.out["error"] or "it stopped"),
                        state="idle", last=p.out)
            doc = dict(p.out, ok_before=ok) if not p.out["complete"] else p.out
            with _LOCK:
                _db().execute("INSERT OR REPLACE INTO runs VALUES (?,?)",
                              (partner, json.dumps(doc, ensure_ascii=False)))
        finally:
            with _STAGING_GUARD:
                _STAGING_USERS.pop(p, None)
            lock.release()
    return p.out


def _first(partner, p, last):
    """Whether this pull is the first from `partner` (its words on the pages).
    Only the side that pulls says so: the computer that receives a device's
    send is not bringing everything the device keeps.  An install from before
    a0.7.2 has no "first_complete" in its last run: one that went through or
    took anything, or the partner's version in any unit here, says it is not
    the first."""
    if isinstance(p.transport, _Upload):
        return False
    if not last:
        return True                                # never synced with: the first
    if "first_complete" in last:
        return not last["first_complete"]
    if last.get("complete") or last.get("taken") or last.get("adopted"):
        return False
    return not any(partner in (r.get("vv") or {}) for r in synclog.rows())


def sync_with(partner, why="", session=None):
    """Both directions: pull from the partner, then nudge it to pull from here
    -- or, on a device that only calls, send to it in this device's own call.
    One live indication covers it all (a0.7.5: the session's, `session` when
    the scheduler opened it, else one of its own): the pages, and the app's
    shell, never see it idle between the pull and the send, nor between the
    pull and the partner's pull back that the nudge asks for."""
    s = session
    own = s is None
    if own:
        s = _open(partner, why, started=True)
    with _LOCK:
        owed = dict(s.owed)                        # what the partner asked for before this step's pull
    try:
        with _step(s):
            work = s.work
            with _LOCK:
                tell, s.tell = s.tell, False
            if calls_only_here() and not calls_only(partner) and not _removed_us(partner):
                got = sync_from(partner, why=why, work=work)
                if got.get("complete") and not got.get("removed_you"):
                    got["sent"] = push(partner, why=why, work=work)
                    workstate.result(partner, _both_ways(got))
                return got
            got = sync_from(partner, why=why, work=work)
            s.pulled = s.pulled or bool(got.get("complete"))
            if got.get("complete") and not got.get("removed_you") and calls_only_here():
                got["sent"] = push(partner, why=why, work=work)
            elif got.get("complete") and not got.get("removed_you") and (tell or not s.borrowed):
                work.update(phase="asking", **_FRESH)
                # the partner pulls back in this session: it is not over until that pull is (its end can be heard
                # before this answer, so the wait is written first)
                with _LOCK:
                    s.asks += 1
                    ask = s.asks
                    s.waits.add(ask)
                queued = False
                try:
                    ans, _ = _call(partner, "sync.nudge", dict({"ask": ask}, **({"new": True} if tell else {})))
                    got["nudged"] = ans
                    queued = bool(ans.get("ok") and ans.get("queued"))
                except Failed as e:
                    got["nudged"] = {"ok": False, "error": str(e)}
                finally:
                    if not queued:
                        with _LOCK:
                            s.waits.discard(ask)
            return got
    finally:
        _answer(s, owed)
        if own:
            _settle(s)


def _both_ways(got):
    """The line a device that only calls leaves when its sync is over: what it received and what it sent -- in
    the whole session (its pull already counted what it received, _in_session)."""
    sent = got.get("sent") or {}
    s = _cur_session()
    received = s.received if s is not None else _received(got)
    n = len(sent.get("sent") or [])
    if s is not None:
        s.sent += n
        n = s.sent
    line = "%d received · %d sent · %d waiting · %d failed" % (
        received, n, len(got["held"]) + len(got["waiting"]), len(got["failed"]))
    if sent.get("error"):
        line = "%d received · not sent: %s" % (received, sent["error"])
    return line


def _in_session(received):
    """What a pull received, added to its session's count -> the session's count (a0.8.0, UX review 12: a sync
    asked while another runs is that session's next step, ONE record on the pages; its line said only the last
    step, "0 received" after a first step that brought a practice pack).  Outside a session: the pull's own."""
    s = _cur_session()
    if s is None:
        return received
    s.received += received
    return s.received


def _cur_session():
    """The session this thread's step runs in, if it is this install's (a partner's pull run in the same thread,
    as the tests' transport does, is the partner's own and counts nothing here)."""
    s = getattr(_CUR, "s", None)
    return s if s is not None and s.home == _home() else None


def _received(out):
    """What a pull brought: the units it took, and the practice packs it brought in their newer version (a0.8.0:
    a pack is no unit of the change log, but it came all the same, and "0 received" after it would be untrue)."""
    packs = out.get("packs") if isinstance(out.get("packs"), list) else []
    return len(out["taken"]) + sum(1 for x in packs if isinstance(x, dict) and x.get("what") == "replaced")


# ------------------------------------------------------------------ the send direction: the caller's side
def _sends(partner):
    """A partner that knows the send direction -> None, else the words why not."""
    try:
        import syncid
        import syncpeer
        for p in syncpeer.partners():
            if isinstance(p, dict) and p.get("id") == partner:
                theirs = p.get("protocol")
                if theirs is not None and int(theirs) < syncid.SENDS:
                    return syncpeer.older_said(p.get("name") or partner[:8], theirs)
    except (Exception,):                              # noqa: BLE001 -- a test's transport says nothing
        return None
    return None


def push(partner, only=None, why="", work=None):
    """Send this device's changes to `partner` in this device's own call (a
    device that only calls, a0.7.1) -> {"partner", "offered", "sent" [uids],
    "blobs" {"chunks", "bytes", "files"}, "theirs" (the partner's pull
    summary), "complete", "error"}.  The partner decides, by its own rules,
    what it takes; a cut send is continued by the next from where it stopped."""
    out = {"partner": partner, "offered": 0, "sent": [], "complete": False, "error": None,
           "theirs": None, "blobs": {"chunks": 0, "bytes": 0, "files": 0}}
    if _removed_us(partner):
        out["error"] = "this partner removed this computer"
        return out
    lock = _plock(partner)
    lock.acquire()
    own = work is None
    try:
        if own:
            work = workstate.Work("sync", partner, phase="scanning", direction="sending", partner_name=_name(partner))
        else:
            work.update(phase="scanning", direction="sending", first=False, **_FRESH)
        why_not = _sends(partner)
        if why_not:
            raise Failed(why_not)
        recover(work)
        work.update(phase="scanning")
        synclog.flush()
        synclog.scan()
        rows = [_row_out(r) for r in synclog.rows() if not only or owner_of(r["unit"]) == only]
        work.update(phase="asking")
        out["offered"] = len(rows)
        offer = {"rows": rows, "only": only}
        if only is None:
            with contextlib.suppress(Exception):     # a0.8.1: what this device holds, for the computer's page
                offer["holding"] = holding_summary()
        got, _ = _call(partner, "sync.offer", offer)
        for _ in range(BUSY_TRIES):
            # a0.7.5: the computer is finishing a write a crash cut off (its start's recovery): asked again
            if got.get("ok") or not got.get("busy"):
                break
            work.update(phase=_waiting(partner))
            time.sleep(BUSY_PAUSE)
            work.update(phase="asking")
            got, _ = _call(partner, "sync.offer", offer)
        if not got.get("ok"):
            raise Failed(got.get("error") or "refused")
        infos = {}
        for uid in got.get("units") or []:
            info = describe(str(uid))
            if info.get("ok"):
                infos[uid] = info
        need, _ = _call(partner, "sync.need", {"infos": infos})
        # a0.7.1, 4A: a file the computer lacks and this device lacks too (held without it): that unit waits,
        # said in words, instead of failing on the computer at every sync; the others go
        lacking = {b.get("sha") for b in need.get("blobs") or [] if _is_sha(b.get("sha")) and local_file(b["sha"]) is None}
        out["withheld"] = {}
        for uid in sorted(infos):
            if lacking & set(_all_files(infos[uid]).values()):
                out["withheld"][uid] = ("%s does not have its film or recording, and this device does not either: "
                                        "fetch it here first" % _name(partner))
        for uid in out["withheld"]:
            infos.pop(uid)
        rows = [r for r in rows if r["unit"] not in out["withheld"]]
        blobs = {b["sha"]: b for b in need.get("blobs") or [] if _is_sha(b.get("sha"))}
        owners = sorted(set(map(owner_of, infos)))
        positions = {owner: i for i, owner in enumerate(owners, 1)}
        current, batch = None, {"on": True}
        for uid in sorted(infos, key=owner_of):
            owner = owner_of(uid)
            if owner != current:
                _send_small(partner, batch, out, work)  # what this thing's small files left, before the next
                _item(work, "sending", owner, positions[owner], len(owners), {})
                current = owner
            for sha in _all_files(infos[uid]).values():
                b = blobs.pop(sha, None)
                if b:
                    _queue_blob(partner, b, batch, out, work)
        _send_small(partner, batch, out, work)
        work.update(phase="building", title="", total=0, done=0, bytes_total=0, bytes_done=0)
        done, _ = _call(partner, "sync.apply", {"rows": rows, "infos": infos, "only": only},
                        timeout=APPLY_TIMEOUT)
        theirs = done.get("summary") or {}
        out.update(sent=sorted(infos), theirs=theirs, complete=bool(theirs.get("complete")),
                   error=theirs.get("error"))
        with _one_write():
            for uid in list(theirs.get("taken") or []) + list(theirs.get("adopted") or []):
                info = infos.get(uid) or {}
                if info.get("hash") and not info.get("deleted"):
                    _agree(uid, partner, info["hash"])
    except Failed as e:
        out["error"] = str(e)
    finally:
        out["at"] = time.time()
        if out["error"] or out["sent"]:
            workstate.result(partner, out["error"] or "%d sent" % len(out["sent"]))
        if work and own:
            work.close()
        lock.release()
    _hooks(AFTER_PUSH, partner, out)
    if out["error"]:
        _ended(partner, out["at"], "not sent: %s" % out["error"], sending=True, sent=out)
    else:
        _note(partner, sent=out)
    return out


SEND_CUT = None    # a test's seam: fn(sha, offset) may raise Failed, as a link cut mid-send does
SEND_CALLS = collections.Counter()   # the calls push() made, by op (the tests count them)


def _queue_blob(partner, b, batch, out, work):
    """A file to send: a small one waits to go with others in one sync.puts (a0.8.0); a big one, or any once the
    partner refused sync.puts (an older Parseh), goes alone in pieces."""
    p = local_file(b.get("sha")) if _is_sha(b.get("sha")) else None
    try:
        size = os.path.getsize(p) if p else None
    except OSError:
        size = None
    if not batch["on"] or size is None or size > min(BLOB_SMALL, CHUNK) or int(b.get("have") or 0):
        _send_blob(partner, b, out, work)
        return
    q = batch.setdefault("q", [])
    if q and batch.get("bytes", 0) + size > BATCH_BYTES:
        _send_small(partner, batch, out, work)
        q = batch.setdefault("q", [])
    q.append((b, p, size))
    batch["bytes"] = batch.get("bytes", 0) + size


def _send_small(partner, batch, out, work):
    """The small files waiting, in one sync.puts; one that did not arrive goes again alone."""
    q = batch.pop("q", [])
    batch["bytes"] = 0
    if not q:
        return
    rows, parts = [], []
    for b, p, size in q:
        try:
            with open(p, "rb") as fh:
                data = fh.read(size + 1)
        except OSError:
            continue                               # changed here meanwhile: that unit waits for next time
        if len(data) != size or hashlib.sha256(data).hexdigest() != b["sha"]:
            continue
        rows.append({"sha": b["sha"], "size": size})
        parts.append(data)
    if not rows:
        return
    if SEND_CUT is not None:
        SEND_CUT(rows[0]["sha"], 0)
    SEND_CALLS["sync.puts"] += 1
    try:
        ans, _ = _call(partner, "sync.puts", {"files": rows,
                                              "item": {k: work.fields[k] for k in ("title", "kind", "done", "total")}},
                       body=b"".join(parts))
    except Failed as e:
        if not _unknown_op(e):
            raise
        batch["on"] = False
        ans = {"done": []}
    done = set(ans.get("done") or [])
    for r in rows:
        if r["sha"] in done:
            out["blobs"]["chunks"] += 1
            out["blobs"]["bytes"] += r["size"]
            out["blobs"]["files"] += 1
    for b, p, size in q:
        if b["sha"] not in done:
            _send_blob(partner, b, out, work)


def _send_blob(partner, b, out, work):
    """One file put to the partner in pieces, from where its copy there stopped."""
    sha = b.get("sha")
    if not _is_sha(sha):
        return
    p = local_file(sha)
    if p is None:                                  # changed here meanwhile: that unit waits for next time
        return
    with open(p, "rb") as fh:
        size = os.fstat(fh.fileno()).st_size
        off = max(0, int(b.get("have") or 0))
        if off:
            work.update(resumed=True)
        while True:
            if size >= CHUNK:
                work.update(bytes_done=off, bytes_total=size)
            if SEND_CUT is not None:
                SEND_CUT(sha, off)
            fh.seek(off)
            data = fh.read(CHUNK)
            SEND_CALLS["sync.put"] += 1
            ans, _ = _call(partner, "sync.put", {"sha": sha, "offset": off, "size": size,
                                                 "item": {k: work.fields[k] for k in ("title", "kind", "done", "total")},
                                                 "chunk": hashlib.sha256(data).hexdigest()}, body=data)
            if not ans.get("ok"):
                raise Failed("file %s…: %s" % (sha[:12], ans.get("error") or "refused"))
            sent = int(ans.get("have") or 0) - off
            if sent > 0:
                out["blobs"]["chunks"] += 1
                out["blobs"]["bytes"] += sent
            if ans.get("done"):
                out["blobs"]["files"] += 1
                return
            if int(ans.get("have") or 0) == off and data:
                raise Failed("file %s…: the partner took none of it" % sha[:12])
            off = int(ans.get("have") or 0)


def status():
    """For the pages: {"running" (the scheduler), "partners": {id: {"state"
    idle|running, "last_ok" (the last sync that went through), "last_error" and "last_error_at" (the
    last one's failure, None once a later one went through), "last" (the last pull's summary), "why",
    "progress" {"receiving"?, "sending"?} (the live work, by direction)}},
    "pending": count, "elsewhere": count}."""
    home = _home()
    with _LOCK:
        parts = {k[1]: dict(v) for k, v in _STATUS.items() if k[0] == home}
        for partner, doc in _db().execute("SELECT partner, doc FROM runs").fetchall():
            if partner not in parts:
                last = json.loads(doc)
                bad = not last.get("complete")
                parts[partner] = {"partner": partner, "state": "idle", "last": last,
                                  "last_ok": last.get("ok_before") if bad else last.get("at"),
                                  "last_error": (last.get("error") or "it stopped") if bad else None,
                                  "last_error_at": last.get("at") if bad else None, "why": None}
    for progress in workstate.snapshot()["work"]:
        if progress["what"] == "sync" and progress.get("partner"):   # a0.7.5: a recovery of no partner's is no row
            # both directions at once (this computer pulling from B while B pulls from it): one entry each
            pid = progress["partner"]
            entry = parts.setdefault(pid, {"partner": pid})
            entry["state"] = "running"
            entry.setdefault("progress", {}).setdefault(workstate.direction(progress), progress)
    return {"running": bool(_SCHED["thread"] and _SCHED["thread"].is_alive()), "partners": parts,
            "pending": len(pending()), "elsewhere": len(elsewhere())}


# ------------------------------------------------------------------ when it runs
_SCHED = {"thread": None, "stop": None, "wake": threading.Event(), "wanted": {}, "workers": {}, "reach": {}}


def _partners():
    """The partners to sync with: never one that removed this computer (lane
    H's "removed you"), until it is paired again."""
    try:
        import syncpeer
        # nor one that only calls (a0.7.1): it is never pulled from nor nudged
        return [p for p in syncpeer.partners() if isinstance(p, dict) and p.get("id")
                and not p.get("removed_you") and (p.get("device") or {}).get("calls_only") is not True]
    except Exception:                                 # noqa: BLE001 -- no transport yet: no partner
        return []


def _removed_us(partner):
    try:
        import syncpeer
        return any(p.get("id") == partner and p.get("removed_you") for p in syncpeer.partners()
                   if isinstance(p, dict))
    except Exception:                                 # noqa: BLE001
        return False


# What a pull by either side answers.  Any other reason is something new HERE (a build, a change, an answer), which the
# partner must hear of though it has already pulled in the session that is open (a0.8.7: Session.tell).
_EITHER_SIDE = ("nudge", "paired", "start", "reachable", "sync now")


def request(partner=None, why="", session=None, ask=None):
    """Ask for a sync with one partner (or every partner) soon.  Its session
    opens now (a0.7.5), not when the scheduler next wakes: /__work says it
    from this moment.  `session`: the partner's, from its nudge, and `ask`
    the number of the pull back it asks for in it."""
    with _LOCK:
        ids = [partner] if partner else [p["id"] for p in _partners()]
        for pid in ids:
            if partner and calls_only(pid):
                continue                               # never called: it syncs when it calls
            _SCHED["wanted"].setdefault(pid, why)
            s = _open(pid, why, sid=session if partner else None, borrowed=bool(session))
            if s is not None and why not in _EITHER_SIDE:
                s.tell = True
            if s is not None and session:
                s.owed[session] = max(ask or 0, s.owed.get(session, 0))
                if not ask:                            # an older partner numbers none: each ask is answered
                    s.told.pop(session, None)
    _SCHED["wake"].set()


def _untold(since):
    """The partners to ask because of the changes made here after `since` in the log: not one that has agreed with each
    of them since it was made (a0.8.7).  A sync asked for something else (a pairing, Sync now, the partner's own
    nudge) can bring a change over before its CHANGE_DEBOUNCE is out, and the sync asked for it then had nothing in
    it: the pages said the sync over, and two seconds later running again (tests/smart/two/one_record.py).  Whatever
    is not known to be agreed -- a deletion, a unit the partner leaves out, a log too long to read -- is asked for.
    The shelves are looked at first, as that sync did: an edit made in another program logged nothing."""
    ids = [p["id"] for p in _partners()]
    if not ids:
        return ids
    synclog.flush()
    synclog.scan()
    changes = synclog.changes_since(since, limit=10000)
    if len(changes) >= 10000:
        return ids
    made = {c["unit"]: c for c in changes if c["op"] not in ("adopt", "drop")}     # the last one of each unit
    told = None
    for uid, c in made.items():
        row = synclog.get(uid)
        if row is None or row.get("deleted") or not row.get("hash"):
            return ids
        have = {p for p, at in agreed(uid, row["hash"]) if at >= c["at"]}
        told = have if told is None else told & have
        if not told:
            return ids
    return [p for p in ids if p not in (told or ())]


def _heard_lately(pid, within=None):
    """A sync with `pid` went through a moment ago: the partner turned "reachable" because of it (after a start,
    nothing has been heard of it until the start's own sync calls it), not by coming back (a0.7.5: a second sync,
    and a second record, right after the first).  One still running takes the request as its next step."""
    with _LOCK:
        ok = (_STATUS.get((_home(), pid)) or {}).get("last_ok")
    return bool(ok) and time.time() - ok < (within if within is not None else 3 * TICK + 5)


def ask_at_pairing(pid):
    """A device that holds little, paired for the first time and never told what to hold, is ASKED (a0.8.1): until
    the person answers on the pairing sheet, its mode is "ask" and the first sync brings the small things and what
    the computer holds as "on <computer>" with its sizes -- nothing of the library.  -> True when it is asked."""
    try:
        import syncpeer
        h = holding()
        if not _holds_little() or h["set"] or calls_only(pid):
            return False
        if any(p["id"] != pid for p in syncpeer.partners()):
            return False                           # paired before: it keeps what it has (offered the choice once)
        set_holding(mode="ask")
        return True
    except Exception as e:                         # noqa: BLE001 -- never a failed pairing
        print("!! sync: the pairing's question: %s" % e, flush=True)
        return False


def _paired(rec):
    """A partner just paired (lib/syncpeer.py ON_PAIRED): its first sync is asked for at once, not at the
    scheduler's next look (a0.7.5)."""
    pid = (rec or {}).get("id")
    if pid:
        ask_at_pairing(pid)
    if not pid or not (_SCHED["thread"] is not None and _SCHED["thread"].is_alive()):
        return
    if calls_only(pid) or _removed_us(pid):
        return
    _SCHED["reach"][pid] = True
    request(pid, "paired")


def sync_now(partner=None, wait=False):
    """"Sync now": every partner (or one).  wait=True runs it here and returns
    {partner: summary}; otherwise it is queued and status() is returned."""
    if wait:
        ids = [partner] if partner else [p["id"] for p in _partners()]
        return {pid: sync_with(pid, why="sync now") for pid in ids}
    request(partner, "sync now")
    if not (_SCHED["thread"] and _SCHED["thread"].is_alive()) and _READY.is_set():
        return sync_now(partner, wait=True)
    # a0.7.5: while the start's recovery runs, the scheduler is not started yet: it takes the request when it is
    # (the page answers at once; the start's sessions already say "recovering")
    return status()


def _on_close(uid):
    for p in pending(situation="editing"):
        if p["unit"] == uid:
            request(p["partner"], "an editor closed")


def start(tick=None, change_debounce=None):
    """The scheduler, on a thread: a sync with every partner at start, with a
    partner as it becomes reachable, a moment after a change made here, and on
    request.  -> the thread."""
    if _SCHED["thread"] is not None and _SCHED["thread"].is_alive():
        return _SCHED["thread"]
    tick = TICK if tick is None else tick
    debounce = CHANGE_DEBOUNCE if change_debounce is None else change_debounce
    with contextlib.suppress(Exception):
        register()
    with contextlib.suppress(Exception):
        import syncpeer
        if _paired not in getattr(syncpeer, "ON_PAIRED", [_paired]):
            syncpeer.ON_PAIRED.append(_paired)
    synclock.on_close(_on_close)
    stop_ev = threading.Event()
    home = _home()

    def worker(pid, why):
        background.lower_this_thread()          # a sync's building gives way to the pages (a0.7.5 P2)
        s = _open(pid, why)
        try:
            sync_with(pid, why=why, session=s)
        except Exception as e:                         # noqa: BLE001 -- never stops Parseh
            _ended(pid, time.time(), "%s" % e, state="idle")
            print("!! sync with %s: %s" % (pid, e), flush=True)
        finally:
            _settle(s)

    def run():
        reach = _SCHED["reach"]
        reach.clear()
        reach.update({p["id"]: bool(p.get("reachable")) for p in _partners()})
        seen = synclog.last_seq()
        changed_at, before = None, seen         # `before`: the log's place before the first change not told yet
        request(None, "start")
        while not stop_ev.is_set():
            if _home() != home:                       # a test moved the stores away
                break
            for p in _partners():
                r = bool(p.get("reachable"))
                if p["id"] not in reach:
                    request(p["id"], "paired")
                elif r and reach.get(p["id"]) is False and not _heard_lately(p["id"]):
                    request(p["id"], "reachable")
                reach[p["id"]] = r
            last = synclog.last_seq()
            if last > seen:
                if any(c["op"] not in ("adopt", "drop") for c in synclog.changes_since(seen, limit=10000)):
                    if changed_at is None:
                        before = seen
                    changed_at = time.time()
                seen = last
            if changed_at is not None and time.time() - changed_at >= debounce:
                changed_at = None
                for pid in _untold(before):
                    request(pid, "a change here")
            with _LOCK:
                # in one hold of the lock: a worker that ends meanwhile (_settle) sees it still wanted
                wanted, _SCHED["wanted"] = _SCHED["wanted"], {}
                starts = []
                for pid, why in wanted.items():
                    w = _SCHED["workers"].get(pid)
                    if w is not None and w.is_alive():     # never two at once: ask again after it
                        _SCHED["wanted"].setdefault(pid, why)
                        continue
                    starts.append((pid, why))
            for pid, why in starts:
                t = threading.Thread(target=worker, args=(pid, why), name="sync-%s" % pid, daemon=True)
                _SCHED["workers"][pid] = t
                t.start()
            _SCHED["wake"].wait(timeout=tick)
            _SCHED["wake"].clear()

    t = threading.Thread(target=run, name="syncexchange", daemon=True)
    _SCHED.update(thread=t, stop=stop_ev)
    t.start()
    return t


def stop(timeout=10):
    if _SCHED["stop"] is not None:
        _SCHED["stop"].set()
        _SCHED["wake"].set()
        if _SCHED["thread"] is not None:
            _SCHED["thread"].join(timeout=timeout)
        for w in list(_SCHED["workers"].values()):
            w.join(timeout=timeout)
    with _LOCK:
        _SCHED.update(thread=None, stop=None, workers={}, wanted={}, reach={})
    close_sessions()
    with contextlib.suppress(ValueError):
        synclock._CLOSED.remove(_on_close)


# ------------------------------------------------------------------ on this device only, for a word (a0.8.4)
def quiet_ok(uids):
    """May these units (a Words pair's schedules) be forgotten or reset ON THIS DEVICE ONLY, the partners keeping
    theirs?  Only where every partner that holds a unit agreed with it as it is here: a change made here and not
    sent yet would otherwise be lost to them, or travel.  -> {"ok": True} or {"ok": False, "why": words, "reason":
    "pending" | "unsent", "partners": names}.  Nothing is written."""
    uids = sorted(set(uids or ()))
    for uid in uids:
        if not synclock.writing(uid):
            synclog.refresh(uid)
    pend = {p["unit"] for p in pending()}
    unsent = set()
    for uid in uids:
        r = synclog.get(uid)
        if r is None or r.get("deleted"):
            continue
        if uid in pend:
            return {"ok": False, "reason": "pending", "partners": [],
                    "why": "sync has not finished with it yet: sync first, then try again"}
        if agreed(uid, r["hash"]):
            continue
        for p, _at in agreed(uid):
            unsent.add(p)
    if unsent:
        names = sorted({_name(p) for p in unsent})
        return {"ok": False, "reason": "unsent", "partners": names,
                "why": "a change made here has not reached %s yet: sync first" % " or ".join(names)}
    return {"ok": True}


def sync_reachable(uids, why="before a change on this device only"):
    """Sync with every reachable partner that holds one of these units (remove_here's first step)."""
    for p in sorted({p for uid in uids for p, _ in agreed(uid)}):
        if _reachable(p) and not calls_only(p):
            try:
                sync_with(p, why=why)
            except Exception as e:                  # noqa: BLE001 -- the last sync's word is enough
                print("!! sync: %s: %s" % (why, e), flush=True)


def change_quietly(uids, do):
    """Run `do()`, which deletes or rewrites the files of `uids`, and record each unit as it is then with the vector it
    had (synclog.settle_quietly): the partners keep their versions and are told nothing; a unit no partner ever had
    is recorded as an ordinary change.  Under each unit's sync lock and the log's, so no flush or pull sees the
    files half-way."""
    uids = sorted(set(uids))
    shared = {uid for uid in uids if agreed(uid)}
    with contextlib.ExitStack() as stack:
        for uid in uids:
            stack.enter_context(synclock.sync_write(uid))
        with synclog._LOCK:
            do()
            for uid in uids:
                if uid in shared:
                    synclog.settle_quietly(uid)
                else:
                    synclog.refresh(uid)


# ------------------------------------------------------------------ remove from this device (a0.7.1, 4A)
def _owner_rows(owner):
    return [r for r in synclog.rows(deleted=False) if owner_of(r["unit"]) == owner]


def _reachable(partner):
    try:
        import syncpeer
        for p in syncpeer.partners():
            if p.get("id") == partner:
                return bool(p.get("reachable", True)) and not p.get("away")
    except Exception:                               # noqa: BLE001
        pass
    return False


def can_remove(owner):
    """May this device drop its copy of `owner` (a book and its notes, a video and its notes, a deck and its
    exercises, a document) while it stays on a partner?  Nothing is done -> {"ok": True, "partners": [{"id",
    "name", "at", "reachable"}], "bytes"} or {"ok": False, "why": words, "would_delete": bool, "reason": one of
    "not-here", "only-copy", "unsent", "pending", "editor"}."""
    for r in _owner_rows(owner):                    # what was edited here a moment ago counts
        if not synclock.writing(r["unit"]):
            synclog.refresh(r["unit"])
    if not _owner_rows(owner):                      # made here a moment ago, before any scan (fix A)
        try:
            syncunits.locate(owner)
            if not synclock.writing(owner):
                synclog.refresh(owner)
        except (KeyError, ValueError):
            pass
    rows = _owner_rows(owner)
    if not rows:
        return {"ok": False, "why": "it is not on this device", "would_delete": False, "reason": "not-here"}
    for r in rows:
        if any(p["unit"] == r["unit"] for p in pending()):
            return {"ok": False, "why": "sync has not finished with it yet: sync first, then try again",
                    "would_delete": False, "reason": "pending"}
        if synclock.editing(r["unit"]):
            return {"ok": False, "why": "it is open in an editor: close it first", "would_delete": False,
                    "reason": "editor"}
    holders, any_agreed = None, False
    for r in rows:
        got = {p: at for p, at in agreed(r["unit"], r["hash"])}
        any_agreed = any_agreed or bool(agreed(r["unit"]))
        holders = got if holders is None else {p: min(got[p], holders[p]) for p in holders if p in got}
    if holders:
        size = 0
        for r in rows:
            try:
                u = syncunits.locate(r["unit"])
                for p in syncunits.files_of(u).values():
                    size += os.path.getsize(p)
            except (KeyError, OSError):
                continue
        return {"ok": True, "bytes": size,
                "partners": [{"id": p, "name": _name(p), "at": at, "reachable": _reachable(p)}
                             for p, at in sorted(holders.items(), key=lambda kv: -kv[1])]}
    if any_agreed:
        names = sorted({_name(p) for r in rows for p, _ in agreed(r["unit"])})
        return {"ok": False, "would_delete": False, "reason": "unsent", "partners": names,
                "why": "a change made here has not reached %s yet: sync first" % " or ".join(names)}
    return {"ok": False, "would_delete": True, "reason": "only-copy",
            "why": "this is the only copy: removing it here would delete it"}


def remove_here(owner, sync_first=True):
    """Drop this device's copy of `owner`; it stays on the partners that agreed with it.  No tombstone, no change,
    no call, no question: the owner is left out (holding's units: "leave"), its folder goes, its log rows are
    dropped (synclog.drop), and it is shown "on <partner>" at once.  A reachable partner is synced with first.
    -> {"ok": True, "partners": [...]} or can_remove's refusal."""
    if sync_first:
        for p in {x["id"] for x in (can_remove(owner).get("partners") or []) if isinstance(x, dict)} | \
                {p for r in _owner_rows(owner) for p, _ in agreed(r["unit"])}:
            if _reachable(p):
                try:
                    sync_with(p, why="before removing a thing from this device")
                except Exception as e:              # noqa: BLE001 -- the last sync's word is enough (decision 4)
                    print("!! sync: before removing %s: %s" % (owner, e), flush=True)
    ok = can_remove(owner)
    if not ok.get("ok"):
        return ok
    rows = sorted(_owner_rows(owner), key=lambda r: r["unit"])
    infos = {}
    for r in rows:
        if r["kind"] in ("book", "video", "doc", "deck"):
            try:
                infos[r["unit"]] = about(r["unit"], r)
            except Exception:                       # noqa: BLE001
                infos[r["unit"]] = None
    with contextlib.ExitStack() as stack:
        try:
            for r in rows:
                stack.enter_context(synclock.sync_write(r["unit"]))
        except synclock.Busy:
            return {"ok": False, "why": "it is open in an editor: close it first", "would_delete": False,
                    "reason": "editor"}
        set_holding(leave=[owner])                  # a0.8.1: left on the computer, whatever the rules say
        with _LOCK:
            _db().execute("DELETE FROM fetched WHERE unit=?", (owner,))
        u = syncunits.locate(owner)
        if u.kind == "deck":
            folder = u.where
        else:
            folder = u.where
        shutil.rmtree(folder, ignore_errors=True)
        top = _shelf_of(u)
        if top:
            _prune(os.path.dirname(folder), top)
        now = time.time()
        with _LOCK:
            conn = _db()
            for r in rows:
                synclog.drop(r["unit"])
                for p in ok["partners"]:
                    conn.execute("INSERT OR REPLACE INTO elsewhere VALUES (?,?,?,?)", (r["unit"], p["id"], r["hash"], now))
                    conn.execute("INSERT OR REPLACE INTO elsewhere_vv VALUES (?,?,?)",
                                 (r["unit"], p["id"], json.dumps(r.get("vv") or {}, sort_keys=True)))
                    if infos.get(r["unit"]):
                        conn.execute("INSERT OR REPLACE INTO elsewhere_info VALUES (?,?,?)",
                                     (r["unit"], p["id"], json.dumps(infos[r["unit"]], ensure_ascii=False)))
        _INDEX.update(key=None, map=None)
    for cb in list(ON_REMOVED):
        try:
            cb(owner)
        except Exception as e:                      # noqa: BLE001 -- a listener never stops the removal
            print("!! sync: a listener failed on the removal of %s: %s" % (owner, e), flush=True)
    return {"ok": True, "partners": ok["partners"], "bytes": ok.get("bytes", 0)}


# ------------------------------------------------------------------ a thing that is not on this device (a0.8.5)
def gone(owner):
    """Why `owner` (a book, a video, a document, a deck) is not on this device -> {"state": "elsewhere", "partners":
    [names]} (kept on a partner only: removed from here, or never fetched), {"state": "deleted", "by": name or "",
    "here": bool, "at": time} (a tombstone: deleted here, or a partner's deletion taken), or {"state": "unknown"}."""
    there = sorted((e for e in elsewhere() if e["owner"] == owner), key=lambda e: (e["unit"] != owner, e["unit"]))
    if there:
        ps = there[0]["partners"]
        return {"state": "elsewhere", "partners": [_name(p) for p in ps], "ids": ps}
    row = synclog.get(owner)
    if row is not None and row.get("deleted"):
        with synclog._LOCK:
            last = synclog._db().execute("SELECT install, at FROM changes WHERE unit=? AND hash IS NULL "
                                         "ORDER BY seq DESC LIMIT 1", (owner,)).fetchone()
        by, at = (last or (None, row.get("at")))
        here = not by or by == _me()
        return {"state": "deleted", "here": here, "by": "" if here else _name(by), "at": at or row.get("at")}
    return {"state": "unknown"}


def delete_elsewhere(owner):
    """"Delete on every device" for a thing this device does not hold but a partner does (a0.8.5): a tombstone is
    written here for each of its units, ahead of the version the partner was last seen with (elsewhere_vv), so the
    partner takes the deletion at the next sync as any other -- kept there for a day -- and nothing comes back here.
    A version changed there since this device last heard of it is ahead of nothing here: that edit wins, as always.
    -> {"ok": True, "units": [...], "partners": [names]} or {"ok": False, "why"}."""
    with _LOCK:
        got = _db().execute("SELECT v.unit, v.partner, v.vv FROM elsewhere_vv v JOIN elsewhere e "
                            "ON e.unit=v.unit AND e.partner=v.partner").fetchall()
    vvs = collections.defaultdict(dict)
    partners = set()
    for uid, p, vv in got:
        if owner_of(uid) != owner:
            continue
        try:
            vvs[uid] = synclog.merge(vvs[uid], json.loads(vv) if vv else {})
        except ValueError:
            continue
        partners.add(p)
    if not vvs:
        return {"ok": False, "why": "no paired device is known to hold it"}
    live = {r["unit"] for r in synclog.rows(deleted=False)}
    if live & set(vvs):
        return {"ok": False, "why": "it is on this device: delete it here"}
    me = _me()
    with contextlib.ExitStack() as stack:
        try:
            for uid in sorted(vvs):
                stack.enter_context(synclock.sync_write(uid))
        except synclock.Busy:
            return {"ok": False, "why": "sync is writing it just now: try again in a moment"}
        for uid in sorted(vvs):
            row = synclog.get(uid)
            vv = synclog.bump(synclog.merge((row or {}).get("vv") or {}, vvs[uid]), me)
            try:
                u = syncunits.locate(uid)
                place, key = u.where, u.key
            except KeyError:
                place, key = (row or {}).get("place"), None
            with synclog._LOCK:
                synclog._write(synclog._db(), uid, syncunits.kind_of(uid), place, "delete", None, None, vv, True, me,
                               key=key)
        with _one_write() as conn:
            for uid in vvs:
                for t in ("elsewhere", "elsewhere_info", "elsewhere_vv"):
                    conn.execute("DELETE FROM %s WHERE unit=?" % t, (uid,))
    try:
        request(why="a thing deleted on every device")
    except Exception as e:                          # noqa: BLE001 -- the next sync carries it anyway
        print("!! sync: after deleting %s on every device: %s" % (owner, e), flush=True)
    return {"ok": True, "units": sorted(vvs), "partners": sorted(_name(p) for p in partners)}
