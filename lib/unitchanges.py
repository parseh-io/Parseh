# SPDX-License-Identifier: GPL-3.0-or-later
"""Which version of a unit a page shows, and the newest one sync brought from a partner (a0.7.1, fix D;
docs/app-ui.md, the "changed on <partner>" notice of 3C, 3D and 3E).

    of(uid, names) -> {"seq": int, "from": {"seq", "partner", "name", "at"} | None}

`seq` is the change log's newest change of the unit (lib/synclog.py, the `changes` table): a page notes it when it
loads, as the version it drew.  `from` is the newest change a partner's sync wrote here (an `adopt`, whose install is
that partner): newer than what a page noted, the unit was changed on <partner> since.  A deck counts its exercises
(`item:<deck>/…`) as its own: its page shows them.  Read only; lib/devicespage.py's `unit` route says it, and
lib/syncpage.js draws the notice from it.
"""
import os
import sys

LIB = os.path.dirname(os.path.realpath(__file__))
if LIB not in sys.path:
    sys.path.insert(0, LIB)


def _units(uid):
    """The ids whose changes are this unit's: itself, and a deck's exercises."""
    if uid.startswith("deck:"):
        name = uid[len("deck:"):]
        return [uid], "item:%s/" % name
    return [uid], None


def of(uid, names=None):
    out = {"seq": 0, "from": None}
    if not uid:
        return out
    try:
        import synclog
    except Exception:                       # noqa: BLE001 -- no sync here: nothing ever came from a partner
        return out
    ids, prefix = _units(str(uid))
    where = "unit IN (%s)" % ",".join("?" * len(ids))
    args = list(ids)
    if prefix:
        where = "(%s OR (unit >= ? AND unit < ?))" % where
        args += [prefix, prefix + "￿"]
    with synclog._LOCK:                     # noqa: SLF001 -- the log's own lock and connection, read only
        conn = synclog._db()                # noqa: SLF001
        r = conn.execute("SELECT MAX(seq) FROM changes WHERE " + where, args).fetchone()
        a = conn.execute("SELECT seq, install, at FROM changes WHERE op='adopt' AND " + where +
                         " ORDER BY seq DESC LIMIT 1", args).fetchone()
    out["seq"] = (r[0] if r else 0) or 0
    if a:
        who = a[1] or ""
        out["from"] = {"seq": a[0], "partner": who, "name": (names or {}).get(who) or "", "at": a[2]}
    return out
