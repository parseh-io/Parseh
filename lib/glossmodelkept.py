# SPDX-License-Identifier: GPL-3.0-or-later
"""The written glosses KEPT between runs (a0.8.7): a page glossed again does not ask the writing model again.

    get(code, gloss, key, stamp)            {"text", "ok", "why"} or None
    put(code, gloss, key, text, ok, why, stamp)   kept; the least used go once the file holds more than MOST
    rows(code, gloss)                       every row (for the tests and a look)
    remove(code, gloss)                     the file gone (the door that empties the pair's other caches)
    close_all()

One file a pair, `lexicon/<key>-<gloss>.write.db`, beside the translations' .mt.db (lib/glosstranslate.py) and the
scores' .score.db (lib/glossscore.py).  The key is glossmodel's (glossmodel._kept_key): the model file's identity,
the record's question for the pair, the question's whole text as the model is sent it, and the check's version.
What the model wrote is kept with the check's verdict; glossmodel judges it again on the way out, so a refused
gloss is never served.  No empty or failed answer is kept.  The file is STAMPED (glossmodel._kept_stamp: the model,
the record, the question's parts, the check's version): read or written under another stamp, it is emptied first, so
what an older question wrote does not linger.  Never synced: a cache, rebuilt by asking again.
"""
import os
import sqlite3
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

FORMAT = "1"
MOST = 50000                # rows a pair keeps (about 10 MB); past it the least used tenth goes
_CONNS = {}
_LOCK = threading.RLock()


def path_for(code, gloss):
    import glosslexicon
    return glosslexicon.path_for(code, gloss)[:-3] + ".write.db"


def _conn(code, gloss):
    path = path_for(code, gloss)
    with _LOCK:
        c = _CONNS.get(path)
        if c is not None and os.path.isfile(path):
            return c
        if c is not None:
            try:
                c.close()
            except sqlite3.Error:
                pass
        os.makedirs(os.path.dirname(path), exist_ok=True)
        c = sqlite3.connect(path, check_same_thread=False)
        c.execute("PRAGMA synchronous = OFF")       # a cache: a file lost is asked again
        c.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        got = c.execute("SELECT value FROM meta WHERE key = 'format'").fetchone()
        if got is not None and got[0] != FORMAT:
            c.execute("DROP TABLE IF EXISTS written")
        c.execute("INSERT OR REPLACE INTO meta VALUES ('format', ?)", (FORMAT,))
        c.execute("CREATE TABLE IF NOT EXISTS written (key TEXT PRIMARY KEY, text TEXT, ok INTEGER NOT NULL, "
                  "why TEXT NOT NULL, used INTEGER NOT NULL)")
        c.commit()
        _CONNS[path] = c
        return c


def _stamped(c, stamp):
    if stamp is None:
        return
    got = c.execute("SELECT value FROM meta WHERE key = 'stamp'").fetchone()
    if got is None or got[0] != stamp:
        c.execute("DELETE FROM written")
        c.execute("INSERT OR REPLACE INTO meta VALUES ('stamp', ?)", (stamp,))
        c.commit()


def get(code, gloss, key, stamp=None):
    try:
        with _LOCK:
            c = _conn(code, gloss)
            _stamped(c, stamp)
            row = c.execute("SELECT text, ok, why FROM written WHERE key = ?", (key,)).fetchone()
            if row is None:
                return None
            c.execute("UPDATE written SET used = ? WHERE key = ?", (time.time_ns(), key))
            c.commit()
    except (sqlite3.Error, OSError):
        return None
    return {"text": row[0], "ok": bool(row[1]), "why": row[2]}


def put(code, gloss, key, text, ok, why, stamp=None):
    if not str(text or "").strip():
        return                          # nothing written is no answer to keep: asked again
    try:
        with _LOCK:
            c = _conn(code, gloss)
            _stamped(c, stamp)
            c.execute("INSERT OR REPLACE INTO written (key, text, ok, why, used) VALUES (?, ?, ?, ?, ?)",
                      (key, text, int(bool(ok)), str(why or ""), time.time_ns()))
            n = c.execute("SELECT COUNT(*) FROM written").fetchone()[0]
            if n > MOST:
                c.execute("DELETE FROM written WHERE key IN (SELECT key FROM written ORDER BY used LIMIT ?)",
                          (n - MOST + MOST // 10,))
            c.commit()
    except (sqlite3.Error, OSError):
        pass


def rows(code, gloss):
    if not os.path.isfile(path_for(code, gloss)):
        return []
    with _LOCK:
        got = _conn(code, gloss).execute("SELECT key, text, ok, why FROM written ORDER BY used").fetchall()
    return [{"key": k, "text": t, "ok": bool(o), "why": w} for k, t, o, w in got]


def remove(code, gloss):
    """The pair's kept writings gone; True where there was a file."""
    path = path_for(code, gloss)
    with _LOCK:
        c = _CONNS.pop(path, None)
        if c is not None:
            try:
                c.close()
            except sqlite3.Error:
                pass
        try:
            os.unlink(path)
            return True
        except OSError:
            return False


def close_all():
    with _LOCK:
        for c in _CONNS.values():
            try:
                c.close()
            except sqlite3.Error:
                pass
        _CONNS.clear()
