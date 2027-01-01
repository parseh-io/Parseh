# SPDX-License-Identifier: GPL-3.0-or-later
"""The rules of sync (a0.7.0, lane C; docs/sync.md "The rules: lib/syncrules.py").

The exchange (lib/syncexchange.py) settles by itself what changed on one side
only.  Everything else is a situation handed to `syncexchange.RULES`, and this
module answers each one:

  setting, latest      the most recent wins, by the values' own times; never asked
  progress             the exercise state whose latest answer is newest wins; never asked
  additions            seen.json: the union; any other entry: the most recent wins
  both                 never asked (a0.8.0): the NEWEST change wins, by when each was made
                       (ties by hash, so both computers decide the same); the version that loses is
                       kept for a day and as a diff file, with one line on Settings -> Devices
  deletion             a deletion of a unit untouched since is taken like any change (the exchange);
                       a deletion against an edit: the EDIT wins and the whole thing comes back
                       everywhere (syncexchange.comeback), with one line on Settings -> Devices

Until a0.8.0 the last two were QUESTIONS, asked on both computers and answered
on one.  The owner found them chaotic (2026-12-04): a deck deleted on one
computer asked once per exercise, and both computers said "deleted on the
other, edited here" (the question was sent to the partner with its sides
swapped but its kind kept, and the kind was judged the same whichever side
had deleted).  Now a deletion is chosen where it is made (the delete box:
"Delete on every device" or "Remove from this device only"), another version
is offered as an editor opens (other_versions, take_version), and what sync
settles by itself is listed (settled()).  The questions' ops still answer an
older partner, harmlessly.

"Make this computer identical to <partner>", out of date, the kept versions
and the diff files are here too, as the Python API lane E's pages call.
Standard library only; this device's state in config/sync/rules.sqlite.
"""
import hashlib
import json
import os
import sqlite3
import sys
import threading
import time

LIB = os.path.dirname(os.path.abspath(__file__))
if LIB not in sys.path:
    sys.path.insert(0, LIB)

import synckeep                                                # noqa: E402
import synclock                                                # noqa: E402
import synclog                                                 # noqa: E402
import syncunits                                               # noqa: E402
import syncexchange                                            # noqa: E402
import syncbuilds                                              # noqa: E402

CALL_TIMEOUT = 8.0          # seconds for a rules call
PLOCK_WAIT = 20.0           # seconds taking another version waits for a running sync with the partner
TEXT_MAX = 4 << 20         # a file bigger than this is shown as a file kept aside, not as text

# lane D fills these: jobs this computer has waiting for a partner, and how to cancel them
JOBS = []                   # fn(partner_id) -> [job dict]
CANCEL_JOBS = []            # fn(partner_id, [job dict])

_LOCK = threading.RLock()
_CONN = {"path": None, "conn": None}


# ------------------------------------------------------------------ this device's state
def _db():
    path = os.path.join(synclog.home(), "rules.sqlite")
    if _CONN["path"] != path:
        if _CONN["conn"] is not None:
            try:
                _CONN["conn"].close()
            except sqlite3.Error:
                pass
        os.makedirs(os.path.dirname(path), exist_ok=True)
        conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None, timeout=30)
        conn.executescript("""
CREATE TABLE IF NOT EXISTS outbox (n INTEGER PRIMARY KEY AUTOINCREMENT, partner TEXT, op TEXT,
  payload TEXT, at REAL);
CREATE TABLE IF NOT EXISTS diffs (name TEXT PRIMARY KEY, unit TEXT, title TEXT, at REAL);
CREATE TABLE IF NOT EXISTS outdated (unit TEXT PRIMARY KEY, what TEXT, hash TEXT, at REAL);
CREATE TABLE IF NOT EXISTS settled (id TEXT PRIMARY KEY, unit TEXT, partner TEXT, what TEXT, doc TEXT, at REAL);
-- a0.8.0: sync asks no more questions (the owner's decision 1, 2026-12-04).  The questions an older Parseh
-- stored go, with their decisions and the messages about them still waiting to be sent; the next sync
-- settles each of those units by the rules as they are now.
DROP TABLE IF EXISTS questions;
DROP TABLE IF EXISTS decisions;
DELETE FROM outbox WHERE op IN ('rules.ask', 'rules.answer', 'rules.drop');
""")
        _CONN.update(path=path, conn=conn)
    return _CONN["conn"]


def close():
    with _LOCK:
        if _CONN["conn"] is not None:
            _CONN["conn"].close()
        _CONN.update(path=None, conn=None)


def _me():
    import syncid
    return syncid.install_id()


def partner_name(pid):
    try:
        import syncpeer
        if hasattr(syncpeer, "partner"):
            p = syncpeer.partner(pid)
            if p:
                return p.get("name") or pid
        for p in syncpeer.partners():
            if p.get("id") == pid:
                return p.get("name") or pid
    except Exception:                                  # noqa: BLE001
        pass
    return pid


def _my_name():
    try:
        import syncid
        return syncid.name()
    except Exception:                                  # noqa: BLE001
        return "this computer"


def _call(partner, op, payload, timeout=CALL_TIMEOUT):
    """-> the answer dict, or None when the partner was not heard / said no
    (never called at all when it only calls: what it must hear waits in the
    outbox, which it collects when it calls, rules.outbox)."""
    if syncexchange.calls_only(partner):
        return None
    try:
        import syncpeer
        got, _ = syncpeer.call(partner, op, payload, timeout=timeout)
        return got if isinstance(got, dict) and got.get("ok", True) else None
    except Exception:                                  # noqa: BLE001 -- silence, refusal, an older Parseh
        return None


# ------------------------------------------------------------------ titles and versions
def title(uid):
    """A unit in words, for the pages."""
    try:
        u = syncunits.locate(uid)
    except KeyError:
        return uid
    if u.key is None and os.path.isdir(u.where):
        for name in ("meta.json", "book.json", "video.json", "deck.json"):
            try:
                with open(os.path.join(u.where, name), encoding="utf-8") as fh:
                    doc = json.load(fh)
                t = doc.get("title") or doc.get("name")
                if isinstance(t, str) and t.strip():
                    return t.strip()
            except (OSError, ValueError, AttributeError):
                continue
    if u.kind in ("wordprog", "wordpair", "wordblock", "wordset", "wordsetword", "wordsent", "wordmean"):
        return _words_title(u.kind, uid.split(":", 1)[1], u)
    if u.kind in ("text", "textsent"):
        return _texts_title(u.kind, uid.split(":", 1)[1], u)
    words = syncunits.KINDS.get(u.kind, ("", u.kind, ""))[1]
    return "%s: %s" % (words[:1].upper() + words[1:], uid.split(":", 1)[1] or u.kind)


def _texts_title(kind, name, u):
    """A text of the Texts shelf by its title, a sentence glossed by its words (a0.8.7, docs/texts.md)."""
    stem = name.split("/", 1)[1]
    said = ""
    try:
        with open(os.path.join(u.where, stem + ".json"), encoding="utf-8") as fh:
            doc = json.load(fh)
        said = str(doc.get("title") if kind == "text" else doc.get("s") or "")
    except (OSError, ValueError, AttributeError):
        pass
    if len(said) > 60:
        said = said[:59].rstrip() + "…"
    if kind == "text":
        return "Texts: «%s»" % said if said else "A text on the Texts shelf"
    pair = name.split("/", 1)[0]
    code, _, gloss = pair.rpartition("-")
    try:
        import languages
        base, _, var = code.partition(".")
        L = languages.get_or_default(base)
        pair = "%s–%s" % ((var and L.variety_name_of(var)) or L.name, languages.get_or_default(gloss).name)
    except Exception:                               # noqa: BLE001 -- a title is never worth a failure
        pass
    return "Texts, %s: %s" % (pair, "the sentence «%s»" % said if said else "a sentence glossed")


def _words_title(kind, name, u=None):
    """A unit of the Words door as the learner knows it: "Words, Italian–English:
    cane (dog)", never a file's percent-encoded name."""
    pair, _, stem = name.partition("/")
    code, _, gloss = pair.rpartition("-")
    try:
        import languages
        base, _, var = code.partition(".")
        L = languages.get_or_default(base)
        lang = (var and L.variety_name_of(var)) or L.name
        pair_words = "%s–%s" % (lang, languages.get_or_default(gloss).name)
    except Exception:                               # noqa: BLE001 -- a title is never worth a failure
        pair_words = pair
    if kind == "wordpair":
        return "Words, %s: the settings" % pair_words
    if kind == "wordblock":
        return "Words, %s: the sentences flagged as bad" % pair_words
    if kind == "wordsent":
        # a sentence of the learner's own (a0.8.5): by its text where this side has it
        said = ""
        try:
            with open(os.path.join(u.where, "sentences", stem + ".json"), encoding="utf-8") as fh:
                said = str(json.load(fh).get("src") or "")
        except (OSError, ValueError, AttributeError):
            pass
        if len(said) > 60:
            said = said[:59].rstrip() + "…"
        return "Words, %s: %s" % (pair_words, "your sentence «%s»" % said if said else "a sentence of your own")
    if kind == "wordmean":
        # a meaning corrected (a0.8.11): by its word and what it says now, where this side has it
        try:
            with open(os.path.join(u.where, "meanings", stem + ".json"), encoding="utf-8") as fh:
                doc = json.load(fh)
            back = doc.get("outcome") == "back"
            said = "%s (%s)" % (doc.get("head") or doc["key"], doc.get("was" if back else "now") or doc.get("was") or doc["trans"])
        except (OSError, ValueError, AttributeError, KeyError):
            return "Words, %s: a corrected meaning" % pair_words
        return "Words, %s: the meaning of %s" % (pair_words, said)
    if kind in ("wordset", "wordsetword"):
        # a set of the learner's own (a0.8.4): by its name where this side has it
        sid, _, stem = stem.partition("/")
        set_name = ""
        try:
            with open(os.path.join(u.where, "sets", sid + ".json"), encoding="utf-8") as fh:
                set_name = json.load(fh).get("name") or ""
        except (OSError, ValueError, AttributeError):
            pass
        label = "the set %s" % set_name if set_name else "a set of your own"
        if kind == "wordset":
            return "Words, %s: %s" % (pair_words, label)
        pair_words = "%s, %s" % (pair_words, label)
    import re
    raw = re.sub(r"%([0-9A-Fa-f]{2})", lambda m: chr(int(m.group(1), 16)), stem)
    try:
        key = raw.encode("latin-1").decode("utf-8")
    except UnicodeError:
        key = stem
    word, _, trans = key.partition("|")
    return "Words, %s: %s" % (pair_words, "%s (%s)" % (word, trans) if trans else word)


def _mine_version(uid):
    """This computer's version -> None (not here) | {"value"} | {"files": {inner: path}}."""
    try:
        u = syncunits.locate(uid)
    except KeyError:
        return None
    if u.key is not None:
        v = syncunits.value_of(u)
        return None if v is None or syncunits.deleted_value(u, v) else {"value": v}
    files = syncunits.files_of(u)
    return {"files": files} if files else None


def _theirs_version(case_or_pull, uid=None):
    """The partner's version, fetched and checked -> None (a tombstone) | {"value"} | {"files"}."""
    if isinstance(case_or_pull, syncexchange.Case):
        info, staged = case_or_pull.info(), None
        if info.get("deleted"):
            return None
        if "value" in info and not info.get("files"):
            return {"value": info["value"]}
        return {"files": case_or_pull.staged()}
    pull = case_or_pull
    info = pull.info(uid)
    if info.get("deleted"):
        return None
    if "value" in info and not info.get("files"):
        return {"value": info["value"]}
    files = syncexchange._all_files(info)
    got = pull.stage(files)
    return {"files": {inner: got[sha] for inner, sha in files.items()}}


def _read(path):
    try:
        if os.path.getsize(path) > TEXT_MAX:
            return None
        with open(path, "rb") as fh:
            return fh.read()
    except OSError:
        return b""


def _as_text(data):
    if data is None or b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def diff_of(uid, kept, discarded, kept_label, discarded_label):
    """What keeping `kept` throws away of `discarded`, as git would show it:
    a unified diff for text, the changed fields for a structured file or a
    setting, a line naming a media file kept aside."""
    head = "# %s (%s)\n# kept: %s · discarded: %s\n" % (title(uid), uid, kept_label, discarded_label)
    if kept is None and discarded is None:
        return ""
    if (kept or {}).get("value") is not None or (discarded or {}).get("value") is not None:
        a = (kept or {}).get("value")
        b = (discarded or {}).get("value")
        lines = synckeep.fields_diff(a if a is not None else {}, b if b is not None else {})
        if discarded is None:
            lines = ["(the discarded side is a deletion)"] + lines
        return head + "".join(line + "\n" for line in lines) if lines else ""
    ka, da = (kept or {}).get("files") or {}, (discarded or {}).get("files") or {}
    out = []
    if discarded is None:
        out.append("# the discarded side is a deletion: nothing of it to put back\n")
    for inner in sorted(set(ka) | set(da)):
        a = _read(ka[inner]) if inner in ka else b""
        b = _read(da[inner]) if inner in da else b""
        if a == b and a is not None:
            continue
        ta, tb = _as_text(a), _as_text(b)
        if inner.endswith(".json") and ta is not None and tb is not None:
            try:
                ja = json.loads(ta) if ta.strip() else {}
                jb = json.loads(tb) if tb.strip() else {}
                lines = synckeep.fields_diff(ja, jb)
                if lines:
                    out.append("## %s\n%s" % (inner, "".join("%s\n" % x for x in lines)))
                continue
            except ValueError:
                pass
        if ta is not None and tb is not None:
            out.append(synckeep.text_diff(ta, tb, "%s/%s" % (kept_label, inner),
                                          "%s/%s" % (discarded_label, inner)))
        elif inner in da:
            out.append("## %s: a media file; the discarded version is kept aside for a day "
                       "(Settings → Devices, put back)\n" % inner)
    body = "".join(out)
    return head + body if body.strip() else ""


def _when(row, partner=None, uid=None):
    """When a version was made: its log row's time (asked of the partner for its own)."""
    if partner is not None:
        got = _call(partner, "rules.when", {"units": [uid]})
        if got:
            return ((got.get("rows") or {}).get(uid) or {}).get("at")
        return None
    r = synclog.get(row) if isinstance(row, str) else row
    return (r or {}).get("at")


# ------------------------------------------------------------------ settled by sync (a0.8.0)
SETTLED_DAYS = 14           # a line of "settled by sync" is shown this long
SETTLED_MAX = 40            # and at most this many


def _settle_id(unit, partner, what):
    return hashlib.sha256(json.dumps([unit, partner, what]).encode()).hexdigest()[:16]


def note_settled(partner, entry):
    """One line of "settled by sync" on Settings -> Devices: a thing that came back (an edit met a deletion), or a
    version replaced by a newer one.  One line per thing (a deck, a book), never one per exercise: a later line
    about the same thing and partner replaces the earlier."""
    what, unit = str(entry.get("what") or ""), str(entry.get("unit") or "")
    if not what or not unit:
        return
    doc = {k: entry.get(k) for k in ("units", "deleted_here", "kept", "diff", "here_won", "title", "size", "why")
           if entry.get(k) is not None}           # title, size, why: a practice pack's line (lib/syncpacks.py)
    if isinstance(doc.get("units"), list):
        doc["units"] = len(doc["units"])
    now = time.time()
    with _LOCK:
        _db().execute("INSERT OR REPLACE INTO settled VALUES (?,?,?,?,?,?)",
                      (_settle_id(unit, partner, what), unit, partner, what, json.dumps(doc), now))
        _db().execute("DELETE FROM settled WHERE at<?", (now - SETTLED_DAYS * 86400,))
        _db().execute("DELETE FROM settled WHERE id NOT IN (SELECT id FROM settled ORDER BY at DESC LIMIT ?)",
                      (SETTLED_MAX,))


def settled():
    """What sync settled by itself, newest first -> [{"id", "what": "back" | "newer" | "pack" |
    "pack-held" (a practice pack replaced, or held back: lib/syncpacks.py), "unit", "title", "partner",
    "partner_name", "at", "units"?, "deleted_here"?, "here_won"?, "kept"? (a kept-for-a-day id), "diff"? (a diff
    file's id)}]."""
    with _LOCK:
        rows = _db().execute("SELECT id, unit, partner, what, doc, at FROM settled WHERE at>=? ORDER BY at DESC",
                             (time.time() - SETTLED_DAYS * 86400,)).fetchall()
    out = []
    for sid, unit, partner, what, doc, at in rows:
        d = json.loads(doc or "{}")
        e = dict(d, id=sid, unit=unit, partner=partner, what=what, at=at,
                 title=d.get("title") or title(unit), partner_name=partner_name(partner))
        out.append(e)
    return out


def settled_drop(sid):
    with _LOCK:
        return {"ok": _db().execute("DELETE FROM settled WHERE id=?", (str(sid),)).rowcount > 0}



def _time_of_value(v):
    if isinstance(v, dict):
        try:
            return float(v.get("at"))
        except (TypeError, ValueError):
            return None
    return None


def _most_recent(case, mine_at, theirs_at):
    """The newer side wins; equal times: the larger hash (both computers agree)."""
    mine_at = mine_at or 0.0
    theirs_at = theirs_at or 0.0
    theirs_wins = (theirs_at, case.theirs.get("hash") or "") > (mine_at, (case.mine or {}).get("hash") or "")
    if theirs_wins:
        return "taken" if case.take(why="incoming") else syncexchange.HELD
    synclog.chosen(case.unit, case.theirs.get("vv") or {})
    return "kept"


def on_setting(case):
    """A personal setting, or a reading place, changed on both: the most recent wins."""
    if case.mine is None:
        return "taken" if case.take() else syncexchange.HELD
    mine = _mine_version(case.unit)
    info = case.info()
    ma = _time_of_value((mine or {}).get("value"))
    ta = _time_of_value(info.get("value"))
    if ma is None or ta is None:
        ma, ta = _when(case.unit), _when(None, case.partner, case.unit)
    return _most_recent(case, ma, ta)


def _latest_answer(doc):
    best = ""
    if isinstance(doc, dict):
        for h in doc.get("history") or []:
            if isinstance(h, dict) and isinstance(h.get("at"), str):
                best = max(best, _iso(h["at"]))
        st = doc.get("state")
        if isinstance(st, dict) and isinstance(st.get("last_review"), str):
            best = max(best, _iso(st["last_review"]))
    return best


def _iso(s):
    """An ISO time as a sortable UTC string."""
    import datetime
    try:
        d = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=datetime.timezone.utc)
        return d.astimezone(datetime.timezone.utc).isoformat()
    except ValueError:
        return s


def _json_of(version):
    for p in ((version or {}).get("files") or {}).values():
        try:
            with open(p, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return None
    return None


def _latest_change(doc):
    """A Words schedule's newest change that is not an answer: a split, a merge,
    a word rested or brought forward, a word kept on the bank cloze or let go of it
    (`form1.at`, wordstore.keep_on_form1), a word added (lib/wordstore.py)."""
    best = ""
    if isinstance(doc, dict):
        for k in ("retired_at", "split_at", "brought"):
            if isinstance(doc.get(k), str):
                best = max(best, _iso(doc[k]))
        for k in ("added", "form1"):
            v = doc.get(k)
            if isinstance(v, dict) and isinstance(v.get("at"), str):
                best = max(best, _iso(v["at"]))
    return best


def _progress_mark(uid, doc):
    """What decides between two versions of one progress unit, newest first.

    A deck's exercise: its latest answer.  A word of the Words door
    (docs/words.md "Sync"): its latest answer too -- a word answered on another
    device after this one split it, merged it or rested it still wins, and the
    store hands that answer on to the parts when it rests the word again
    (wordstore._reconcile) -- and only between two versions with the same
    latest answer, the newer split, merge or bring-forward."""
    a = _latest_answer(doc)
    if syncunits.kind_of(uid) != "wordprog":
        return (a,)
    return (a, max(a, _latest_change(doc)))


def on_progress(case):
    """The same exercise, or the same word, studied on both: the state whose latest answer is newest."""
    if case.mine is None:
        return "taken" if case.take() else syncexchange.HELD
    mine = _progress_mark(case.unit, _json_of(_mine_version(case.unit)))
    theirs = _progress_mark(case.unit, _json_of(_theirs_version(case)))
    theirs_wins = (theirs, case.theirs.get("hash") or "") > (mine, case.mine.get("hash") or "")
    if theirs_wins:
        return "taken" if case.take(why="incoming") else syncexchange.HELD
    synclog.chosen(case.unit, case.theirs.get("vv") or {})
    return "kept"


def _union_seen(a, b):
    union = dict(b)
    for k, v in a.items():
        union[k] = min(v, union[k]) if k in union and isinstance(v, str) and isinstance(union[k], str) else v
    return union


def _union_blocked(a, b):
    """Words' blocked.json from two devices: every sentence flagged on either
    stays flagged (a flag set on the phone and another on the computer both
    hold); a sentence flagged on both keeps its first flagging."""
    refs = {}
    for doc in (b, a):
        got = doc.get("refs") if isinstance(doc, dict) and isinstance(doc.get("refs"), dict) else {}
        for ref, e in got.items():
            if not isinstance(ref, str):
                continue
            old = refs.get(ref)
            if old is None or (isinstance(e, dict) and isinstance(old, dict)
                               and _iso(str(e.get("at") or "")) < _iso(str(old.get("at") or ""))):
                refs[ref] = e
    return {"refs": refs}


def on_additions(case):
    """An entry of a list changed on both.  seen.json: the union, written here and
    put ahead of both; any other entry: the most recent wins."""
    if case.mine is None:
        return "taken" if case.take() else syncexchange.HELD
    if syncunits.kind_of(case.unit) not in ("ankiseen", "wordblock"):
        mine = _mine_version(case.unit)
        ma = _time_of_value((mine or {}).get("value"))
        ta = _time_of_value(case.info().get("value"))
        if ma is None or ta is None:
            ma, ta = _when(case.unit), _when(None, case.partner, case.unit)
        return _most_recent(case, ma, ta)
    a = _json_of(_mine_version(case.unit)) or {}
    b = _json_of(_theirs_version(case)) or {}
    union = _union_blocked(a, b) if syncunits.kind_of(case.unit) == "wordblock" else _union_seen(a, b)
    u = syncunits.locate(case.unit)
    files = syncunits.files_of(u)
    try:
        with synclock.sync_write(case.unit):
            synckeep.keep(case.unit, "incoming", case.partner)
            for p in files.values():
                tmp = p + ".tmp"
                with open(tmp, "w", encoding="utf-8") as fh:
                    json.dump(union, fh, ensure_ascii=False, indent=0, sort_keys=True)
                    fh.write("\n")
                os.replace(tmp, p)
    except synclock.Busy:
        return syncexchange.HELD
    synclog.refresh(case.unit)
    synclog.chosen(case.unit, case.theirs.get("vv") or {})
    return "combined"


def _wordblock(case):
    """Words' blocked list is combined by union and never lost to a deletion: the union of a list and nothing
    is the list."""
    if case.theirs.get("deleted"):
        synclog.chosen(case.unit, case.theirs.get("vv") or {})
        return "kept"
    return "taken" if case.take(why="incoming") else syncexchange.HELD


def _kept_id(uid, partner):
    """The id of the version a take kept a moment ago, or None."""
    for e in synckeep.entries():
        if e.get("unit") == uid and e.get("partner") == partner and time.time() - (e.get("at") or 0) < 600:
            return e.get("id")
    return None


def _at(row):
    try:
        return float((row or {}).get("at") or 0.0)
    except (TypeError, ValueError):
        return 0.0


def on_both(case):
    """CHANGED ON BOTH SIDES since they last agreed (a0.8.0, the owner's decision 4b): never asked.  The NEWEST
    change wins, by when each was made (synclog's rows, `at`, and the partner's; asked with rules.when of an
    older partner), equal times decided by the larger hash, so both computers decide the same, whichever pulls
    first.  Only the side whose version loses writes anything: it takes the newer one, keeps its own for a day
    and as a diff file, and says so in one line on Settings -> Devices.  The side whose version wins changes
    nothing; the partner takes it when it pulls (or, for a device that only calls, when it sends)."""
    uid = case.unit
    if syncunits.kind_of(uid) == "wordblock":
        return _wordblock(case)
    if case.mine is None or case.mine.get("deleted") or case.theirs.get("deleted"):
        return on_deletion(case)
    theirs_at = case.theirs.get("at")
    if theirs_at is None:
        theirs_at = _when(None, case.partner, uid)
    mine_at = case.mine.get("at")
    if mine_at is None:
        mine_at = _when(uid)
    theirs_wins = (_at({"at": theirs_at}), case.theirs.get("hash") or "") > \
        (_at({"at": mine_at}), case.mine.get("hash") or "")
    if not theirs_wins:
        note_settled(case.partner, {"what": "newer", "unit": uid, "here_won": True})
        return "kept"
    mine_v = _mine_version(uid)
    try:
        theirs_v = _theirs_version(case)
    except syncexchange.Failed as e:
        if e.transport:
            raise
        theirs_v = None
    text = diff_of(uid, theirs_v, mine_v, partner_name(case.partner), _my_name()) if mine_v else ""
    if not case.take(why="newer"):
        return syncexchange.HELD
    diff_id = _write_diff(uid, text, title(uid)) if text.strip() else None
    note_settled(case.partner, {"what": "newer", "unit": uid, "here_won": False,
                                "kept": _kept_id(uid, case.partner), "diff": diff_id})
    return "taken"


def on_deletion(case):
    """A deletion against an edit made since (the owner's decision 3): the EDIT wins and the unit comes back
    everywhere.  The exchange brings back the whole thing first (syncexchange.comeback), so this only meets a
    unit outside any whole thing it could judge -- settled the same way: this side's live version is put ahead
    of the tombstone, or the partner's live version is taken."""
    uid = case.unit
    if syncunits.kind_of(uid) == "wordblock":
        return _wordblock(case)
    mine_live = case.mine is not None and not case.mine.get("deleted")
    if mine_live and case.theirs.get("deleted"):
        synclog.chosen(uid, case.theirs.get("vv") or {})
        note_settled(case.partner, {"what": "back", "unit": syncexchange.owner_of(uid), "deleted_here": False})
        return "kept"
    if not case.theirs.get("deleted"):
        if not case.take(why="incoming"):
            return syncexchange.HELD
        note_settled(case.partner, {"what": "back", "unit": syncexchange.owner_of(uid), "deleted_here": True})
        return "taken"
    return "taken" if case.take(why="deletion") else syncexchange.HELD



# ------------------------------------------------------------------ the ops (what the partner calls)
PREFIX_MOST = 50000


def op_when(partner, payload, body):
    """{units} -> {rows: {uid: {at, hash, deleted, vv}}}: when each version was made here, and (a0.8.0) its vector,
    which an editor opening on the partner compares with its own (other_versions).  {prefix} (a0.8.11): every unit here
    whose name begins so, too, and the answer says `prefix`: what the partner does not know it could not name
    (newer_there).  An older Parseh answers for `units` alone."""
    rows, prefix = {}, payload.get("prefix")
    if isinstance(prefix, str) and prefix:
        synclog.flush()
        rows = {r["unit"]: {"at": r.get("at"), "hash": r.get("hash"), "deleted": False, "vv": r.get("vv")}
                for r in synclog.rows(prefix, deleted=False)[:PREFIX_MOST]}
    for uid in (payload.get("units") or [])[:1000]:
        uid = str(uid)
        r = synclog.get(uid)
        if r is not None and not r.get("deleted") and not synclock.writing(uid):
            synclog.refresh(uid)                    # what was saved here a moment ago counts
            r = synclog.get(uid)
        if r:
            rows[uid] = {"at": r.get("at"), "hash": r.get("hash"), "deleted": r.get("deleted"), "vv": r.get("vv")}
    return dict({"ok": True, "rows": rows}, **({"prefix": prefix} if prefix else {})), None


# THE QUESTIONS' OPS, for an older partner (a0.8.0: sync asks no questions).  An older Parseh still asks, answers
# and drops questions; this one hears them, says yes and does nothing, and settles the units by its own rules at
# the next sync.
def op_decided(partner, payload, body):
    return {"ok": True, "winner": None}, None


def op_ask(partner, payload, body):
    return {"ok": True, "ignored": True}, None


def op_answer(partner, payload, body):
    syncexchange.request(partner, "a question answered there")
    return {"ok": True}, None


def op_drop(partner, payload, body):
    for uid in [str(u) for u in payload.get("units") or []]:
        syncexchange.clear_pending(uid, partner)
    return {"ok": True}, None


OUTBOX_MAX = 200


def op_outbox(partner, payload, body):
    """A partner that only calls collects what this computer had to tell it
    (a0.7.1): the messages up to `upto` were applied there and go; the rest
    come back, oldest first -> {"ok", "rows": [{"n", "op", "payload"}]}."""
    try:
        upto = int(payload.get("upto") or 0)
    except (TypeError, ValueError):
        upto = 0
    with _LOCK:
        if upto:
            _db().execute("DELETE FROM outbox WHERE partner=? AND n<=?", (partner, upto))
        rows = _db().execute("SELECT n, op, payload FROM outbox WHERE partner=? ORDER BY n LIMIT ?",
                             (partner, OUTBOX_MAX)).fetchall()
    return {"ok": True, "rows": [{"n": n, "op": op, "payload": json.loads(p)} for n, op, p in rows]}, None


def collect_outbox(partner):
    """A device that only calls: what `partner` could not tell it, applied
    here as if it had been told (each message by this computer's own op),
    then acknowledged -> how many."""
    got, last, done = _call(partner, "rules.outbox", {"upto": 0}), 0, 0
    while got and got.get("rows"):
        for row in got["rows"]:
            fn = OPS.get(row.get("op"))
            if fn is not None and row.get("op") != "rules.outbox":
                try:
                    fn(partner, row.get("payload") or {}, None)
                    done += 1
                except Exception as e:                # noqa: BLE001 -- one message never stops the others
                    print("!! sync: a message from %s failed: %s" % (partner, e), flush=True)
            last = max(last, int(row.get("n") or 0))
        got = _call(partner, "rules.outbox", {"upto": last})
    return done


OPS = {"rules.when": op_when, "rules.decided": op_decided, "rules.ask": op_ask,
       "rules.answer": op_answer, "rules.drop": op_drop, "rules.outbox": op_outbox}


def _send(partner, op, payload):
    """Tell the partner now, or when it is next heard."""
    if _call(partner, op, payload) is None:
        with _LOCK:
            _db().execute("INSERT INTO outbox (partner, op, payload, at) VALUES (?,?,?,?)",
                          (partner, op, json.dumps(payload), time.time()))
        return False
    return True


def flush_outbox(partner):
    with _LOCK:
        rows = _db().execute("SELECT n, op, payload FROM outbox WHERE partner=? ORDER BY n",
                             (partner,)).fetchall()
    for n, op, payload in rows:
        if _call(partner, op, json.loads(payload)) is None:
            return False
        with _LOCK:
            _db().execute("DELETE FROM outbox WHERE n=?", (n,))
    return True


# ------------------------------------------------------------------ hooks into the exchange
def _before_pull(partner):
    flush_outbox(partner)
    if syncexchange.calls_only_here():
        collect_outbox(partner)


def _after_push(partner, out):
    """A device that only calls has sent: what the computer had to tell it is collected at once."""
    if out.get("complete"):
        collect_outbox(partner)


def _on_taken(uid, partner):
    """A partner's version written here: a build made from the old source is out of date."""
    syncbuilds.note_taken(uid)


def install():
    """Register the rules with the exchange and the ops with lane A's router (serve.py, tests)."""
    syncexchange.RULES.update({"both": on_both, "deletion": on_deletion, "setting": on_setting,
                               "latest": on_setting, "progress": on_progress, "additions": on_additions})
    for lst, fn in ((syncexchange.ON_TAKEN, _on_taken), (syncexchange.BEFORE_PULL, _before_pull),
                    (syncexchange.AFTER_PUSH, _after_push), (syncexchange.ON_SETTLED, note_settled)):
        if fn not in lst:
            lst.append(fn)
    import syncroutes
    for op, h in OPS.items():
        syncroutes.register(op, h)


# ------------------------------------------------------------------ another version, asked as an editor opens
OTHER_TIMEOUT = 2.5          # seconds an editor waits for its partners' answers, at most; silence asks nothing


def _askable():
    """The partners an editor's question may go to now: paired, reachable, not removed, not one that only calls."""
    try:
        import syncpeer
        out = []
        for p in syncpeer.partners():
            pid = p.get("id")
            if not pid or p.get("removed_you") or p.get("away") or p.get("reachable") is False:
                continue
            if syncexchange.calls_only(pid):
                continue
            out.append(pid)
        return out
    except Exception:                                  # noqa: BLE001
        return []


def other_versions(uid, timeout=OTHER_TIMEOUT):
    """AS AN EDITOR OPENS (the owner's decision 4a): does a partner have another version of this unit than this
    computer's -> [{"partner", "name", "state": "newer" | "both", "at"}].  "newer": the partner's version has
    every change this one has and more; "both": each has a change the other lacks.  Every reachable partner is
    asked at once, with `rules.when` (its rows carry the vector since a0.8.0); one that does not answer within
    `timeout` seconds, or an older one whose rows carry no vector, is left out: no wait, no question."""
    try:
        syncunits.locate(uid)
    except KeyError:
        return []
    if not synclock.writing(uid):
        synclog.refresh(uid)
    mine = synclog.get(uid)
    if mine is None or mine.get("deleted"):
        return []
    partners = _askable()
    got = {}

    def ask(pid):
        a = _call(pid, "rules.when", {"units": [uid]}, timeout=timeout)
        got[pid] = ((a or {}).get("rows") or {}).get(uid)
    if len(partners) == 1:
        ask(partners[0])                            # the usual case: one partner, its call's own deadline
    else:
        threads = [threading.Thread(target=ask, args=(pid,), daemon=True) for pid in partners]
        for t in threads:
            t.start()
        end = time.monotonic() + timeout + 0.5
        for t in threads:
            t.join(max(0.0, end - time.monotonic()))
    out = []
    for pid in partners:
        r = got.get(pid)
        if not isinstance(r, dict) or r.get("deleted") or not isinstance(r.get("vv"), dict):
            continue
        if r.get("hash") == mine.get("hash"):
            continue
        c = synclog.compare(mine.get("vv"), r["vv"])
        if c in ("behind", "both"):
            out.append({"partner": pid, "name": partner_name(pid), "state": "newer" if c == "behind" else "both",
                        "at": r.get("at")})
    out.sort(key=lambda o: -(o.get("at") or 0))
    return out


def newer_there(prefix, timeout=8.0):
    """WHAT A PAIRED COMPUTER HAS NEWER THAN THIS ONE, of the units whose names begin with `prefix` -> [{"name",
    "asked": did it answer, "newer": [unit ids]}], a row a partner (a0.8.11: said before
    a backup of the Words is put back, lib/wordskeep.py).  Nothing is exchanged.  All are asked at once and none is
    waited for longer than `timeout`; an older Parseh is asked of what is known here, and cannot say what is not."""
    import syncpeer
    synclog.flush()
    mine = {r["unit"]: r for r in synclog.rows(prefix)}
    partners = [p for p in syncpeer.partners() if p.get("id") and not p.get("removed_you")]
    can, got = set(_askable()), {}

    def ask(pid):
        rows, names = {}, [u for u, r in mine.items() if not r["deleted"]]
        for k in range(0, max(1, len(names)), 1000):
            a = _call(pid, "rules.when", dict({"units": names[k:k + 1000]}, **({} if k else {"prefix": prefix})), timeout=timeout)
            if a is None:
                return
            rows.update(a.get("rows") or {})
            if a.get("prefix") == prefix:
                break
        got[pid] = rows
    threads = [threading.Thread(target=ask, args=(p["id"],), daemon=True) for p in partners if p["id"] in can]
    for th in threads:
        th.start()
    end = time.monotonic() + timeout + 0.5
    for th in threads:
        th.join(max(0.0, end - time.monotonic()))
    out = []
    for p in partners:
        rows, newer = got.get(p["id"]), []
        for uid, r in (rows or {}).items():
            if not uid.startswith(prefix) or not isinstance(r, dict) or r.get("deleted") or not isinstance(r.get("vv"), dict):
                continue
            m = mine.get(uid)
            if m is None or (m.get("hash") != r.get("hash") and synclog.compare(m.get("vv"), r["vv"]) in ("behind", "both")):
                newer.append(uid)
        out.append({"name": p.get("name") or p["id"][:8], "asked": rows is not None, "newer": sorted(newer)})
    return out


def take_version(uid, partner):
    """The person chose the partner's version as the editor opened: it is written here at once (this computer's
    kept for a day) -> {"ok", "taken"} or {"ok": False, "error"}."""
    if partner not in _askable():
        return {"ok": False, "error": "%s cannot be reached now" % partner_name(partner)}
    lock = syncexchange._plock(partner)
    if not lock.acquire(timeout=PLOCK_WAIT):
        return {"ok": False, "error": "a sync with %s is running; try again in a moment" % partner_name(partner)}
    try:
        synclog.flush()
        try:
            r = syncexchange.Pull(partner).take(uid, why="newer", force=True)
        except syncexchange.Failed as e:
            return {"ok": False, "error": str(e)}
    finally:
        lock.release()
    if r != "taken":
        return {"ok": False, "error": {"waiting": "it is open in another editor: close it there first",
                                        "moved": "it changed here a moment ago; try again"}.get(r, str(r))}
    return {"ok": True, "taken": uid, "kept": _kept_id(uid, partner)}


def other_diff(uid, partner):
    """THE EDITOR'S BOX, "Look at the difference" (a0.8.0 UX review 16): what taking the partner's version would
    replace here, as a diff file says it (diff_of, from this version to the partner's) ->
    {"ok", "text"} ("" when nothing tells them apart) or {"ok": False, "error"}.  Nothing is written: the partner's
    files are only fetched into the incoming folder, as a pull stages them."""
    if partner not in _askable():
        return {"ok": False, "error": "%s cannot be reached now" % partner_name(partner)}
    lock = syncexchange._plock(partner)
    if not lock.acquire(timeout=PLOCK_WAIT):
        return {"ok": False, "error": "a sync with %s is running; try again in a moment" % partner_name(partner)}
    try:
        theirs = _theirs_version(syncexchange.Pull(partner), uid)
        me, them = _my_name(), partner_name(partner)
        # from this version to theirs: "-" the lines a take would replace here, "+" the lines it would bring
        text = diff_of(uid, _mine_version(uid), theirs, me, them).replace(
            "# kept: %s · discarded: %s\n" % (me, them), "# - here (%s) · + on %s\n" % (me, them), 1)
    except (syncexchange.Failed, KeyError) as e:
        return {"ok": False, "error": str(e)}
    finally:
        lock.release()
    return {"ok": True, "text": text}



# ------------------------------------------------------------------ make this computer identical
def _plan(partner):
    got = _call(partner, "sync.have", {}, timeout=syncexchange.TIMEOUT)
    if not got:
        raise RuntimeError("%s cannot be reached now" % partner_name(partner))
    synclog.flush()
    synclog.scan()
    theirs = {r["unit"]: r for r in got.get("rows") or [] if isinstance(r, dict) and r.get("unit")}
    mine = {r["unit"]: r for r in synclog.rows()}
    holds = syncexchange.holder()
    plan = {"replace": [], "add": [], "delete": [], "lost": []}
    for uid in sorted(set(theirs) | set(mine)):
        try:
            syncunits.locate(uid)
        except KeyError:
            continue
        if not holds(uid):
            continue
        m, t = mine.get(uid), theirs.get(uid)
        m_live = m is not None and not m.get("deleted")
        t_live = t is not None and not t.get("deleted")
        if t_live and not m_live:
            plan["add"].append(uid)
        elif t_live and m_live and m.get("hash") != t.get("hash"):
            plan["replace"].append(uid)
        elif m_live and not t_live:
            plan["delete"].append(uid)
        else:
            continue
        if m_live and (t is None or synclog.compare(m.get("vv"), t.get("vv")) in ("ahead", "both")):
            plan["lost"].append(uid)
    return plan, theirs


def _jobs(partner):
    out = []
    for fn in list(JOBS):
        try:
            out.extend(fn(partner) or [])
        except Exception as e:                         # noqa: BLE001
            print("!! sync: a job list failed: %s" % e, flush=True)
    return out


def identical_summary(partner_id):
    """What "make this computer identical to <partner>" would change here."""
    plan, _ = _plan(partner_id)
    return {"replace": len(plan["replace"]), "add": len(plan["add"]), "delete": len(plan["delete"]),
            "lost": [{"unit": u, "title": title(u)} for u in plan["lost"]],
            "jobs": _jobs(partner_id)}


def make_identical(partner_id):
    """This computer takes the partner's state, with no question; the partner is
    not changed.  -> {"ok", "diff_id", "replaced", "added", "deleted", "failed"}."""
    partner = partner_id
    with syncexchange._plock(partner):
        plan, theirs = _plan(partner)
        pull = syncexchange.Pull(partner)
        texts, failed = [], {}
        lost = set(plan["lost"])
        for uid in plan["replace"] + plan["add"] + plan["delete"]:
            mine_v = _mine_version(uid)
            t = theirs.get(uid)
            try:
                if uid in lost:
                    theirs_v = _theirs_version(pull, uid) if t is not None else None
                    texts.append(diff_of(uid, theirs_v, mine_v, partner_name(partner), _my_name()))
                if t is not None:
                    r = pull.take(uid, why="identical", force=True)
                else:                                   # the partner never had it: gone here
                    r = _delete_here(uid, partner)
                if r != "taken":
                    failed[uid] = r
            except Exception as e:                      # noqa: BLE001
                failed[uid] = str(e)
        for p in syncexchange.pending(partner):
            syncexchange.clear_pending(p["unit"], partner)
        jobs = _jobs(partner)
        for fn in list(CANCEL_JOBS):
            try:
                fn(partner, jobs)
            except Exception as e:                      # noqa: BLE001
                print("!! sync: cancelling jobs failed: %s" % e, flush=True)
    text = "".join(t for t in texts if t)
    diff_id = None
    if text.strip():
        diff_id = _write_diff("identical-to-%s" % partner_name(partner), text,
                              "made identical to %s" % partner_name(partner))
    return {"ok": not failed, "diff_id": diff_id, "replaced": len(plan["replace"]),
            "added": len(plan["add"]), "deleted": len(plan["delete"]), "failed": failed}


def _delete_here(uid, partner):
    u = syncunits.locate(uid)
    row = synclog.get(uid) or {}
    try:
        with synclock.sync_write(uid):
            synckeep.keep(uid, "identical", partner)
            syncexchange._apply(u, {"unit": uid, "deleted": True, "hash": None,
                                    "vv": row.get("vv") or {}}, {}, partner)
    except synclock.Busy:
        return "waiting"
    synclog.touch(u.where)
    return "taken"


# ------------------------------------------------------------------ kept for a day, diff files
def kept():
    out = []
    for e in synckeep.entries():
        out.append({"id": e["id"], "unit": e["unit"], "title": title(e["unit"]), "why": e.get("why"),
                    "partner": e.get("partner"), "partner_name": partner_name(e["partner"]) if e.get("partner")
                    else None, "at": e.get("at"), "until": e.get("until")})
    return out


def put_back(kept_id):
    try:
        uid = synckeep.put_back(kept_id)
    except synclock.Busy:
        return {"ok": False, "error": "it is open in an editor; close it and try again"}
    except (KeyError, OSError) as e:
        return {"ok": False, "error": "nothing kept by that name (%s)" % e}
    u = syncunits.locate(uid)
    if u.kind == "book":                                    # on a device: a reader of this text (lib/readerpass.py)
        import readerpass
        readerpass.behind(u.where)
        readerpass.soon()
    syncexchange.request(None, "a version put back")
    return {"ok": True, "unit": uid}


def _write_diff(uid, text, words):
    got = synckeep.write_diff(uid, text)
    with _LOCK:
        _db().execute("INSERT OR REPLACE INTO diffs VALUES (?,?,?,?)", (got["name"], uid, words, time.time()))
    return got["name"]


def diffs():
    with _LOCK:
        meta = {r[0]: r for r in _db().execute("SELECT name, unit, title, at FROM diffs").fetchall()}
    out = []
    for d in synckeep.diffs():
        m = meta.get(d["name"])
        out.append({"id": d["name"], "unit": m[1] if m else None, "title": m[2] if m else d["name"],
                    "at": m[3] if m else d["at"], "size": d["size"]})
    return out


def diff_path(diff_id):
    for d in synckeep.diffs():
        if d["name"] == diff_id:
            return d["path"]
    raise KeyError(diff_id)


def delete_diff(diff_id):
    gone = synckeep.delete_diff(diff_id)
    with _LOCK:
        _db().execute("DELETE FROM diffs WHERE name=?", (diff_id,))
    return {"ok": gone}


# ------------------------------------------------------------------ out of date


def is_out_of_date(uid):
    """OUT OF DATE BY THE RECORDED HASH (lane G, lib/syncbuilds.py): this
    computer's build of the unit was made from a source other than the one it
    has now, and no partner holds a build of the current source (one that does
    sends it at the next sync, and its arrival clears the mark by itself)."""
    return syncbuilds.is_out_of_date(uid)


def out_of_date():
    return syncbuilds.out_of_date(title)


# ------------------------------------------------------------------ one JSON door for the pages and tests
def json_api(body):
    """POST /settings/api/devices/rules {"do": …} -> the API above as JSON."""
    do = str(body.get("do") or "")
    if do == "settled":
        return {"ok": True, "settled": settled()}
    if do == "settled_drop":
        return settled_drop(str(body.get("id") or ""))
    if do == "other_versions":
        return {"ok": True, "others": other_versions(str(body.get("unit") or ""))}
    if do == "take_version":
        return take_version(str(body.get("unit") or ""), str(body.get("partner") or ""))
    if do == "identical_summary":
        return dict(identical_summary(str(body.get("partner") or "")), ok=True)
    if do == "make_identical":
        return make_identical(str(body.get("partner") or ""))
    if do == "kept":
        return {"ok": True, "kept": kept()}
    if do == "put_back":
        return put_back(str(body.get("id") or ""))
    if do == "diffs":
        return {"ok": True, "diffs": diffs()}
    if do == "diff":
        p = diff_path(str(body.get("id") or ""))
        with open(p, encoding="utf-8") as fh:
            return {"ok": True, "id": body.get("id"), "text": fh.read()}
    if do == "delete_diff":
        return delete_diff(str(body.get("id") or ""))
    if do == "out_of_date":
        return {"ok": True, "out_of_date": out_of_date()}
    raise ValueError("no such step: %s" % do)
