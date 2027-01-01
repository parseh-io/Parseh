#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""SENTENCES ALREADY HERE, CUT INTO WORDS AGAIN where they are: no download (docs/words.md "How an unspaced language's
sentences are cut").

A Chinese or Japanese corpus is found by its words, and an older Parseh cut them another way (corpus.cut_older).  Getting
the sentences again would cut them anew, and fetch everything first.  This reads each sentence of the file, cuts it as this
Parseh does, and puts the new index in place of the old: the sentences, their numbers and their credits stay.

- The corpus is read and never written while it goes on, so a page or a build reads the old index until the new one is
  whole; the two change place in one step, as a download's do.
- RESUMABLE: the words go to a file beside it (corpus/<pair>.db.cut), kept a thousand sentences at a time; stopped, or cut
  short with the computer, the next press goes on from the last ones kept.  Sentences got again meanwhile begin it anew.

lib/download.py's interface: build(code, gloss, say=, progress=, cancel=), plan(code, gloss)."""
import contextlib
import os
import shutil
import sqlite3

import corpus
import download
import languages

# a table of sentences -> its words' table, and the column that names the sentence there
TABLES = (("pair", "tok", "pair_id"), ("pivot", "ptok", "pivot_id"), ("solo", "stok", "solo_id"),
          ("xpair", "xtok", "xpair_id"))
STEP = 1000
# what one sentence's words take beside it, and the whole file's copy: the room asked for before it starts
SPARE = 1.6


def side_of(code, gloss):
    return corpus.path_for(code, gloss) + ".cut"


def plan(code, gloss="en", probe=True):
    """What it costs: nothing to download, and the room for the new index beside the old one."""
    path = corpus.path_for(code, gloss)
    size = os.path.getsize(path) if os.path.isfile(path) else 0
    return {"download": 0, "measured": True, "disk_peak": int(size * SPARE), "kept": size, "have": 0}


def _stamp(path):
    st = os.stat(path)
    return "%d:%d" % (st.st_mtime_ns, st.st_size)


def _side(path, stamp, cut):
    """The file beside the corpus that the new words are kept in, begun anew where it is another corpus's or cut's."""
    for again in (False, True):
        c = sqlite3.connect(path)
        try:
            c.execute("PRAGMA synchronous = OFF")
            c.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
            was = dict(c.execute("SELECT key, value FROM meta"))
            if was == {"stamp": stamp, "cut": str(cut)}:
                return c
            if not was:
                for _s, t, _col in TABLES:
                    c.execute("CREATE TABLE %s (word TEXT NOT NULL, id INTEGER NOT NULL)" % t)
                c.execute("CREATE TABLE at (tok TEXT PRIMARY KEY, last INTEGER NOT NULL)")
                c.executemany("INSERT INTO meta VALUES (?,?)", (("stamp", stamp), ("cut", str(cut))))
                c.commit()
                return c
        except sqlite3.DatabaseError:                   # cut short while it was made
            if again:
                raise
        c.close()
        os.unlink(path)
    raise RuntimeError("the file beside the sentences could not be made")


def build(code, gloss="en", say=print, progress=None, cancel=None):
    """Cut the pair's sentences into words as this Parseh does, in place; -> how many were cut, 0 where the index is so
    already."""
    L = languages.get_or_default(code)
    path = corpus.path_for(code, gloss)
    if not os.path.isfile(path):
        raise SystemExit("there are no sentences of this pair here to cut")
    cut = corpus._cut_here(L.code)
    if corpus.cut_rules(code, gloss) >= cut:
        say("the sentences are cut as this Parseh cuts them already")
        return 0
    meter = download.Meter(progress, cancel)
    stamp, side = _stamp(path), side_of(code, gloss)
    src = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    new = None
    try:
        here = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        tables = [t for t in TABLES if t[0] in here and t[1] in here]
        total = sum(src.execute("SELECT COUNT(*) FROM %s" % s).fetchone()[0] for s, _t, _c in tables)
        new = _side(side, stamp, cut)
        last = dict(new.execute("SELECT tok, last FROM at"))
        done = sum(src.execute("SELECT COUNT(*) FROM %s WHERE id <= ?" % s, (last.get(t, -1),)).fetchone()[0]
                   for s, t, _c in tables)
        said = "cutting the sentences into words"
        say("%s%s" % (said, ", going on from where it stopped" if done else ""))
        # (the last tenth is the putting in place, which takes its own minute on a large corpus)
        share = meter.share(0.0, 0.9)
        for s, t, _c in tables:
            at = last.get(t, -1)
            while True:
                download.check(cancel)
                rows = src.execute("SELECT id, src FROM %s WHERE id > ? ORDER BY id LIMIT ?" % s, (at, STEP)).fetchall()
                if not rows:
                    break
                new.executemany("INSERT INTO %s VALUES (?,?)" % t, [
                    (w, i) for i, text in rows for w in corpus.words_of(L.code, text, cut=cut)])
                at = rows[-1][0]
                new.execute("INSERT OR REPLACE INTO at VALUES (?,?)", (t, at))
                new.commit()
                done += len(rows)
                share(done / float(total or 1))
        new.close()
        new = None
        say("putting the new words in place")
        _in_place(path, side, tables, cut, stamp, cancel)
        meter.end()
    finally:
        src.close()
        if new is not None:
            new.close()
    with contextlib.suppress(OSError):
        os.unlink(side)
    say("  %s: %d sentences cut into words again" % (corpus.path_for(code, gloss).rsplit(os.sep, 1)[-1], total))
    return total


def _in_place(path, side, tables, cut, stamp, cancel):
    """The corpus copied, its words' tables filled from `side`, and the copy moved over it: whole or not at all."""
    part = path + ".cutting"
    try:
        shutil.copyfile(path, part)
        c = sqlite3.connect(part)
        try:
            c.execute("PRAGMA synchronous = OFF")
            c.execute("ATTACH ? AS side", (side,))
            for _s, t, col in tables:
                download.check(cancel)
                c.execute("DROP INDEX IF EXISTS %s_ix" % t)
                c.execute("DELETE FROM main.%s" % t)
                c.execute("INSERT INTO main.%s (word, %s) SELECT word, id FROM side.%s ORDER BY rowid" % (t, col, t))
                c.execute("CREATE INDEX %s_ix ON %s(word)" % (t, t))
            # how many pairs hold each word, as getcorpus counts them: a sentence's words are each kept once
            c.execute("DELETE FROM df")
            c.execute("INSERT INTO df (word, n) SELECT word, COUNT(*) FROM main.tok GROUP BY word")
            c.executemany("INSERT OR REPLACE INTO meta (key, value) VALUES (?,?)", (
                ("cut_rules", str(cut)),
                ("words", str(c.execute("SELECT COUNT(*) FROM df").fetchone()[0]))))
            c.commit()
            c.execute("DETACH side")
        finally:
            c.close()
        download.check(cancel)
        if _stamp(path) != stamp:
            raise SystemExit("the sentences were got again meanwhile: press it again to cut those")
        os.replace(part, path)
    finally:
        with contextlib.suppress(OSError):
            os.unlink(part)
