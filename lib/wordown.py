# SPDX-License-Identifier: GPL-3.0-or-later
"""YOUR BOOKS AND VIDEOS BESIDE A PRACTICE PACK (a0.8.11; docs/words.md "Your books and videos, in a file of their own").

A deck is a base, the pack (corpus/<pair>.words.db: a dictionary and the sentence collections, lib/wordpack.py), and beside
it one part for each glossed book and video of this install:

    corpus/<pair>.chunks.db     made here, by itself, from the shelf and the pack; never synced, exported or backed up

A book glossed, changed, added, removed or brought by a sync is read again ALONE, in the background, and the deck asks its
sentences shortly after: the pack is not built again, whoever built it, and nobody presses anything.

    onto(c, code, gloss)          a pack just opened, with the books' sentences in it (wordstore._open_pack): THE ONE PLACE
                                  where the two files meet.  Every reader goes on asking `sent`, `topic`, `word` ...
    refresh(code, gloss)          what changed on the shelf, read; what the background does
    shelf_changed()               something on the shelf may have changed: looked at shortly, at no cost to who says it
    state, missing, wanted, choose   what the pair's page shows and asks

HOW A CHUNK IS READ, with no dictionary needed.  Its words are found in the pack's own forms (`form`), then in the
dictionary's other forms where the pack carries them (`dform`), then in this computer's dictionary where there is one; its
meaning among the pack's translations of the word (`trans`, `variant`; wordsense.assign).  A word the pack does not have
gets no row: it is listed (`missing`).  A chunk whose meaning is none of the word's stays unsorted: it reviews the word and
never introduces it.

Standard library only."""
import bisect
import builtins
import collections
import contextlib
import hashlib
import json
import math
import os
import re
import secrets
import shutil
import sqlite3
import sys
import threading
import time
import urllib.parse

LIB = os.path.dirname(os.path.abspath(__file__))
if LIB not in sys.path:
    sys.path.insert(0, LIB)

import languages                                              # noqa: E402
import onewriter                                              # noqa: E402
import wordpack                                               # noqa: E402
import words                                                  # noqa: E402

FORMAT = 2
# YOUR OWN BOOKS FIRST (a0.8.5): a word's chunks have places of their own, beside its collections' sentences: up to this
OWN_KEEP = 5
# TOO LITTLE BEHIND A MEANING: one that no line of the word's dictionary names, that so few of the pack's own sentences give,
# and that fewer than half of the word's sentences hold (a right meaning comes back in most of them: "carrots" in 3 of 3; a
# word that only stands beside it in some: "meal" as 吃飯 in 5 of 10).  A chunk whose gloss holds it is asked without a
# meaning (Deck.given).  0: never.  (The measure: docs/words.md, "Which word, which meaning")
WEAK_MEANING = 5
# how a chunk is read: raised when the reading changes, and every file is then made again by itself
RULES = 4
FIRST_ID = 1 << 40              # the ids of these sentences, far from any pack's
_KINDS = ("book", "video")
_LETTER = re.compile(r"[^\W\d_]")

SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
-- a book or a video read: `print` what its glossed chunks say (wordpack.shelf_print), `stamp` its files' times, `why`
-- why it could not be read ('' when it was), `used` 1 where the pair's choice has it in
CREATE TABLE title (topic TEXT PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL, title TEXT NOT NULL,
                    chunks INTEGER NOT NULL DEFAULT 0, print TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '',
                    why TEXT NOT NULL DEFAULT '', used INTEGER NOT NULL DEFAULT 1);
-- every chunk that may be asked, and each word of the pack it holds (`form` as it stands there, folded; `sure` 0 where
-- the form is another word's too)
CREATE TABLE chunk (id INTEGER PRIMARY KEY, topic TEXT NOT NULL, place TEXT NOT NULL, src TEXT NOT NULL,
                    dst TEXT NOT NULL, whole INTEGER NOT NULL, n INTEGER NOT NULL, words TEXT NOT NULL);
CREATE TABLE has (chunk INTEGER NOT NULL, key TEXT NOT NULL, form TEXT NOT NULL, sure INTEGER NOT NULL DEFAULT 1);
CREATE TABLE lacks (topic TEXT NOT NULL, form TEXT NOT NULL, word TEXT NOT NULL, times INTEGER NOT NULL,
                    heads TEXT NOT NULL DEFAULT '[]', src TEXT NOT NULL, dst TEXT NOT NULL, ref TEXT NOT NULL,
                    at INTEGER NOT NULL, len INTEGER NOT NULL);
-- what a pack's readers see (onto): the rows of the pack's own tables of the same names
CREATE TABLE sent (id INTEGER PRIMARY KEY, key TEXT NOT NULL, trans TEXT NOT NULL DEFAULT '', source INTEGER NOT NULL,
                   src TEXT NOT NULL, dst TEXT NOT NULL, form TEXT NOT NULL, at INTEGER NOT NULL, len INTEGER NOT NULL,
                   hit TEXT NOT NULL DEFAULT '', level INTEGER NOT NULL, words INTEGER NOT NULL,
                   whole INTEGER NOT NULL DEFAULT 1, ref TEXT NOT NULL, origin TEXT NOT NULL DEFAULT '{}',
                   others TEXT NOT NULL DEFAULT '[]', help TEXT NOT NULL DEFAULT '');
CREATE TABLE topic (key TEXT NOT NULL, topic TEXT NOT NULL, source TEXT NOT NULL);
CREATE TABLE compound (sent INTEGER NOT NULL, key TEXT NOT NULL, nth INTEGER NOT NULL DEFAULT 0,
                       at INTEGER NOT NULL, len INTEGER NOT NULL);
-- what to add to a word's `nsent`: its sentences here, less the chunks an older pack carries inside
CREATE TABLE more (key TEXT PRIMARY KEY, n INTEGER NOT NULL);
-- how many glossed chunks of the titles in use give a word this meaning of the pack's: what the glosser hears (said_of)
CREATE TABLE vote (key TEXT NOT NULL, trans TEXT NOT NULL, n INTEGER NOT NULL, PRIMARY KEY (key, trans));
-- a text in a language written without spaces, cut into words once: side 'src' (corpus.words_of) or 'dst' (GlossIndex)
CREATE TABLE cut (side TEXT NOT NULL, text TEXT NOT NULL, got TEXT NOT NULL, PRIMARY KEY (side, text)) WITHOUT ROWID;
-- the words whose sentences are still to be chosen among the titles read (meta `choosing` 1 while there are any)
CREATE TABLE tochoose (key TEXT PRIMARY KEY) WITHOUT ROWID;
CREATE INDEX chunk_ix ON chunk(topic);
CREATE INDEX has_ix ON has(key);
CREATE INDEX has_chunk_ix ON has(chunk);
CREATE INDEX lacks_ix ON lacks(topic);
CREATE INDEX sent_ix ON sent(key);
CREATE INDEX sent_ref_ix ON sent(ref);
CREATE INDEX topic_ix ON topic(key);
CREATE INDEX topic_name_ix ON topic(topic);
CREATE INDEX compound_ix ON compound(sent);
"""


def path_for(code, gloss):
    """corpus/<pair>.chunks.db, beside the pack it goes with."""
    return wordpack.path_for(code, gloss)[:-len(".words.db")] + ".chunks.db"


def _next_for(path):
    """Where the file is made again while the one at `path` is still good to study with: a dictionary that came, or this
    version's rules, and not another pack.  It takes its place when it holds as many titles (_refresh)."""
    return os.path.join(os.path.dirname(path), "." + os.path.basename(path) + ".next")


def _ro(path):
    return sqlite3.connect("file:%s?mode=ro" % urllib.parse.quote(os.path.abspath(path)), uri=True,
                           check_same_thread=False)


def _meta(c, schema="main"):
    return dict(c.execute("SELECT key, value FROM %s.meta" % schema))


# ------------------------------------------------------------------ which pack a file was made for
_PRINTS = {}                    # a pack's path -> (its time and size and its meta, its print)
# what is written into a pack after it is made, and changes no word of it
_CARRIED = ("assembled_at", "fetched_from", "fetched_from_id", "fetched_at", "made_at", "source_sha")


def _stat(path):
    try:
        st = os.stat(path)
        return st.st_mtime_ns, st.st_size
    except OSError:
        return None


def pack_print(c, path):
    """WHICH PACK THIS IS, whatever its file's time: machine readings written into it (lib/wordmachine.py) or the name of
    the computer it came from change the file and no word, and its books stay as they are."""
    meta = sorted(_meta(c).items())
    # (the pack at `path` may have been replaced since `c` was opened: what `c` says of itself is in the mark too)
    mark = _stat(path), hashlib.sha1(repr(meta).encode("utf-8", "replace")).hexdigest()
    got = _PRINTS.get(path)
    if got and got[0] == mark:
        return got[1]
    h = hashlib.sha1()
    for k, v in meta:
        if k not in _CARRIED and not k.startswith("machine"):
            h.update(("%s\t%s\n" % (k, v)).encode("utf-8"))
    for q in ("SELECT COUNT(*), TOTAL(rank * length(key)), TOTAL(level) FROM main.word",
              "SELECT COUNT(*), TOTAL(length(form)) FROM main.form",
              "SELECT COUNT(*), TOTAL(length(shown)), TOTAL(n * length(key)) FROM main.trans",
              "SELECT COUNT(*) FROM main.sent"):
        h.update(repr(tuple(c.execute(q).fetchone())).encode("ascii"))
    out = h.hexdigest()[:20]
    _PRINTS[path] = (mark, out)
    return out


def _at(path):
    """A pack's time and size in words: kept in the file made for it (meta `pack_at`), so that a start knows the pack without
    reading through it (pack_print)."""
    return "%d %d" % _stat(path) if _stat(path) else ""


def _made_for(m, c, path):
    """Was a file with the meta `m` made for the pack at `path`, open as `c`?"""
    return bool(m.get("pack")) and (m.get("pack_at") == _at(path) or m.get("pack") == pack_print(c, path))


def _with(code, gloss):
    """What else a chunk is read with: this version's rules, this computer's dictionary of the language, and that of the
    gloss language where it is written without spaces (it cuts the glosses into words)."""
    import lookup
    G = languages.get_or_default(gloss)
    return "%d.%d|%s|%s" % (FORMAT, RULES, _stat(lookup.path_for(languages.get_or_default(code).code)),
                            "" if G.spaced else _stat(lookup.path_for(G.code)))


# ------------------------------------------------------------------ the two files read as one
_OWN_META = ("shelf", "shelf_off", "shelf_read", "shelf_kept")


def onto(c, code, gloss):
    """A PACK JUST OPENED FOR READING, given its books' and videos' sentences -> the same connection.  The file beside it is
    attached and temporary views take the place of the pack's tables of the same names, so that every reader of `sent`,
    `topic`, `word`, `compound` and `meta` sees both files as one; `main.sent` is still the pack alone.  The chunks a pack of
    a0.8.10 or older carries inside are out of sight once the file is there: nothing is asked twice.  `c.own` says which
    file it was (for whoever keeps what it read).  A file made for another pack is not read: the pack is as it is until the
    background has made it again, which is asked here."""
    path = path_for(code, gloss)
    mark = _stat(path)
    if mark is None:
        _look(code, gloss)                      # (whether the pair has a book at all is the background's to find out)
        return c
    try:
        c.execute("ATTACH DATABASE ? AS own", ("file:%s?mode=ro" % urllib.parse.quote(os.path.abspath(path)),))
        m = _meta(c, "own")
    except sqlite3.Error:
        with contextlib.suppress(sqlite3.Error):
            c.execute("DETACH DATABASE own")
        wanted(code, gloss)
        return c
    _look(code, gloss)
    if m.get("format") != str(FORMAT) or not _made_for(m, c, wordpack.path_for(code, gloss)):
        c.execute("DETACH DATABASE own")
        wanted(code, gloss)
        return c
    have = {r[1] for r in c.execute("PRAGMA main.table_info(sent)")}
    cols = [r[1] for r in c.execute("PRAGMA own.table_info(sent)")]
    tables = {r[0] for r in c.execute("SELECT name FROM main.sqlite_master WHERE type = 'table'")}
    sql = ["CREATE TEMP VIEW sent AS SELECT %s FROM main.sent WHERE source != 3 UNION ALL SELECT %s FROM own.sent" % (
               ", ".join(x if x in have else "'' AS %s" % x for x in cols), ", ".join(cols)),
           "CREATE TEMP VIEW topic AS SELECT key, topic, source FROM main.topic WHERE topic NOT GLOB 'book:*' "
           "AND topic NOT GLOB 'video:*' UNION ALL SELECT key, topic, source FROM own.topic "
           "WHERE topic IN (SELECT topic FROM own.title WHERE used = 1)",
           "CREATE TEMP VIEW word AS SELECT w.key AS key, w.head AS head, w.pos AS pos, w.rank AS rank, w.level AS level, "
           "w.multi AS multi, w.gloss AS gloss, w.nsent + COALESCE(m.n, 0) AS nsent "
           "FROM main.word w LEFT JOIN own.more m ON m.key = w.key",
           "CREATE TEMP VIEW meta AS SELECT key, value FROM main.meta WHERE key NOT IN (%s) "
           "UNION ALL SELECT key, value FROM own.meta WHERE key IN (%s)" % ((", ".join("'%s'" % k for k in _OWN_META),) * 2)]
    if "compound" in tables:
        sql.append("CREATE TEMP VIEW compound AS SELECT sent, key, nth, at, len FROM main.compound "
                   "UNION ALL SELECT sent, key, nth, at, len FROM own.compound")
    for q in sql:
        c.execute(q)
    c.own = mark
    return c


# ------------------------------------------------------------------ a finished pack, read as the builder reads a corpus
class _Of(dict):
    """A dictionary filled as it is asked."""

    def __init__(self, ask):
        super().__init__()
        self._ask = ask

    def __missing__(self, k):
        got = self[k] = self._ask(k)
        return got

    def get(self, k, default=None):
        got = self[k]
        return default if got is None else got

    def __contains__(self, k):
        return self[k] is not None


class _Names:
    def __init__(self, deck):
        self.deck = deck

    def __contains__(self, f):
        return self.deck.left_out(f) == "name"


class _Word:
    __slots__ = ("key", "head", "pos", "rank", "level", "multi", "gloss", "forms")


class Deck(wordpack._Placing):
    """The tables of a pack, asked as the builder asks its corpus (wordpack._Placing): where a word stands in a chunk, how
    hard the chunk is, and which chunks a word takes."""

    def __init__(self, c, code, gloss):
        import lookup
        import wordsense
        self.c, self.L, self.G = c, languages.get_or_default(code), languages.get_or_default(gloss)
        self.code, self.lookup, self.ws = self.L.key, lookup, wordsense
        self.gx = wordsense.GlossIndex(self.G.code)
        m = _meta(c)
        try:
            self.lens = json.loads(m.get("lengths") or "null") or wordpack.lengths_from({})
        except ValueError:
            self.lens = wordpack.lengths_from({})
        self.cut = int(m.get("corpus_cut") or 1)
        self.tables = {r[0] for r in c.execute("SELECT name FROM main.sqlite_master WHERE type = 'table'")}
        self._char_cache, self._fold_cache, self.apart, self.why = {}, {}, {}, None
        self.dict_here = lookup.available(self.L.code)
        self.gloss_cut = self.G.spaced or lookup.available(self.G.code)
        self.cuts = {}                          # a text of a language without spaces -> its words (kept in the file: _cuts)
        self.words = _Of(self._word)
        self.keys = _Of(self._keys)             # a folded form -> (the pack's words it is, whether it is surely theirs)
        self.form_key = _Of(lambda f: (self.keys[f][0] or (None,))[0])
        self.flevel = _Of(lambda f: 0 if self.left_out(f) == "name" else
                          self.words[self.form_key[f]].level if self.form_key[f] is not None else None)
        self.frank = _Of(lambda f: 1 if self.left_out(f) == "name" else
                         self.words[self.form_key[f]].rank if self.form_key[f] is not None else None)
        self.names = _Names(self)
        self._left, self._looked, self._trs, self._said, self._phr, self._apart = {}, {}, {}, {}, {}, {}
        self._written, self._weak, self._long, self._letters = {}, {}, {}, None
        # does the pack's dictionary speak of what its words mean in the gloss language?  (where it does not, a meaning it
        # does not name has nothing against it)
        self.dict_names = bool((c.execute("SELECT AVG(dict_sense >= 0) FROM main.trans").fetchone()[0] or 0) >= 0.5)
        self.go_on = lambda: None               # raises _Stopped where the reading must end (_refresh)
        # can a word the pack does not have be told here?  (a text without spaces, with nothing to cut it by, cannot be)
        self.tells = bool(self.L.spaced or self.dict_here or "phrase" in self.tables and c.execute(
            "SELECT 1 FROM main.phrase LIMIT 1").fetchone())
        self.multi_first = {}                   # the first word of each expression's forms -> its longest form's words
        for (f,) in c.execute("SELECT f.form FROM main.form f JOIN main.word w ON w.key = f.key "
                              "WHERE w.multi = 1 AND f.form LIKE '% %'"):
            first, n = f.split(" ", 1)[0], f.count(" ") + 1
            self.multi_first[first] = max(n, self.multi_first.get(first, 0))
        # the second words of its verbs of two ("out", "apart"): what stands away from its verb in a sentence (parted)
        self.multi_second = {f.split(" ")[1] for (f,) in c.execute(
            "SELECT f.form FROM main.form f JOIN main.word w ON w.key = f.key WHERE w.multi = 1 AND w.pos = 'verb' "
            "AND f.form LIKE '% %' AND f.form NOT LIKE '% % %'")}

    # -- the words
    def _word(self, key):
        r = self.c.execute("SELECT key, head, pos, rank, level, multi, gloss FROM main.word WHERE key = ?",
                           (key,)).fetchone()
        if r is None:
            return None
        w = _Word()
        w.key, w.head, w.pos, w.rank, w.level, w.multi, w.gloss = tuple(r)
        w.forms = {f for (f,) in self.c.execute("SELECT form FROM main.form WHERE key = ?", (key,))} | {key}
        return w

    def left_out(self, f):
        """Why the builder left this form out on purpose (the pack's `leftout`), or ""."""
        if f not in self._left:
            r = self.c.execute("SELECT why FROM main.leftout WHERE form = ?", (f,)).fetchone() \
                if "leftout" in self.tables else None
            self._left[f] = r[0] if r else ""
        return self._left[f]

    def _single(self, keys):
        got = [k for k in dict.fromkeys(keys) if self.words[k] is not None]
        one = [k for k in got if not self.words[k].multi]
        return one or got

    def _keys(self, f):
        """([the pack's words this form is], sure): by the pack's forms, then the dictionary's other forms it carries,
        then this computer's dictionary.  Not `sure`: the form is more than one of them."""
        got = self._single(k for (k,) in self.c.execute("SELECT key FROM main.form WHERE form = ?", (f,)))
        if got:
            return got[:1], not self._others(f, got[0])
        if self.left_out(f):
            return [], True
        if "dform" in self.tables:
            got = self._single(k for (k,) in self.c.execute("SELECT key FROM main.dform WHERE form = ? ORDER BY rowid", (f,)))
        if not got and self.words[f] is not None:
            got = [f]
        if not got:
            got = self._single(h for h, _name in self.heads(f))
        return got[:3], len(got) < 2

    def _others(self, f, key):
        """Is a form of the pack's word `key` also another word's (by what the pack or this computer knows)?"""
        if "also" in self.tables:
            return self.c.execute("SELECT 1 FROM main.also WHERE form = ? AND word != ? LIMIT 1", (f, key)).fetchone() is not None
        if "dform" in self.tables and self.c.execute("SELECT 1 FROM main.dform WHERE form = ? AND key != ? LIMIT 1",
                                                     (f, key)).fetchone():
            return True
        return any(h != key and not name and " " not in h for h, name in self.heads(f))

    def heads(self, f):
        """[(a headword the dictionary here gives for a word, folded, whether it is only a name's)]; [] with none."""
        if not self.dict_here or not f:
            return []
        if f not in self._looked:
            out = {}
            with contextlib.suppress(Exception):    # a lookup's fault is a word not found
                rows = (self.lookup.look_up(self.L.code, f) or {}).get("words") or []
                for h in (rows[0].get("hits") or ()) if len(rows) == 1 else ():
                    k = self.fold_head(h.get("headword") or "")
                    if k:
                        out[k] = out.get(k, True) and h.get("pos") == "name"
                        if h.get("pos") != "name":
                            self._written.setdefault(f, []).append((h.get("headword") or "").strip())
            self._looked[f] = list(out.items())
        return self._looked[f]

    def written(self, f):
        """The headwords of `heads` as the dictionary writes them, a name's left out."""
        self.heads(f)
        return self._written.get(f, ())

    def _known_piece(self, piece):
        f = self.fold(piece)
        return bool(f) and any(self.c.execute("SELECT 1 FROM main.%s WHERE form = ? LIMIT 1" % t, (f,)).fetchone() is not None
                               for t in ("form", "leftout", "phrase", "dform") if t in self.tables)

    def words_of(self, text):
        """The folded words of a text as the pair's corpus was cut, each once, in order; in a language written without
        spaces and with no dictionary here, by the pack's own forms."""
        import corpus
        if self.L.spaced:
            return corpus.words_of(self.L.code, text, cut=self.cut)
        got = self.cuts.get(text)
        if got is None:
            if self.dict_here:
                ws = corpus.words_of(self.L.code, text, cut=self.cut)
            else:
                import wordgen
                ws = (self.fold(p) for p in wordgen.build_pieces(self.c, self.L.code, text, known=self._known_piece))
                ws = list(dict.fromkeys(f for f in ws if f))
            got = self.cuts[text] = "\x1f".join(ws)
        return got.split("\x1f") if got else []

    def tokens(self, src):
        """A sentence's words, folded, in order and as often as they stand there (a language with spaces)."""
        return [self.fold(t) for t in self.L.split_words(src)] if self.L.spaced else []

    def joined(self, src, ws):
        """A word the text writes in two (Persian می کنم, کتاب ها) read as one, where the two together are a word of the
        pack; its pieces are then none (wordpack.joined_words, asked of the pack).  Where they are not, the small piece is
        still the other's: an ending after its word («گربه ای») and a prefix before its verb («می ترسونه») are never asked
        as the words of the same spelling (ای "oh", می "wine").  A prefix stands free where the dictionary here says so."""
        nxt, suf = self._join_rules()
        firsts = set(nxt[0]) if nxt and nxt[0] else set()
        if not (firsts or suf) or not any(x in firsts or x in suf for x in ws):
            return ws
        lk = self.lookup
        toks = self.L.split_words(src)
        fs, used, add, i = [self.fold(t) for t in toks], set(), [], 0
        while i + 1 < len(fs):
            a, b = fs[i], fs[i + 1]
            near = a and b and lk._keeps(toks[i][-1]) and lk._keeps(toks[i + 1][0])      # (nothing but a space between)
            first, last = near and a in firsts, near and b in suf and a not in suf and a not in firsts
            if (first or last) and self.keys[a + b][0]:
                add.append(a + b)
                used |= {i, i + 1}
                self.apart.setdefault(a + b, set()).add(a + " " + b)
                i += 2
                continue
            if last:
                used.add(i + 1)
            elif first and not (self.dict_here and lk._joined(lk._conn(self.L.key), toks[i], toks[i + 1], self.L, nxt) is None):
                used.add(i)
            i += 1
        if not used:
            return ws
        rest = {fs[k] for k in range(len(fs)) if k not in used}
        drop = {fs[k] for k in used if fs[k] not in rest}
        return [x for x in ws if x not in drop] + [x for x in dict.fromkeys(add) if x not in ws]

    def expressions(self, src):
        """[(an expression of the pack, [the places (at, len) of its words])] standing whole in a sentence, the longest
        first, no word in two."""
        fs, out, i = self.tokens(src), [], 0
        if not self.multi_first:
            return out
        while i < len(fs):
            n = min(self.multi_first.get(fs[i], 0), len(fs) - i)
            while n > 1:
                r = self.c.execute("SELECT f.key FROM main.form f JOIN main.word w ON w.key = f.key WHERE f.form = ? "
                                   "AND w.multi = 1", (" ".join(fs[i:i + n]),)).fetchone()
                if r:
                    out.append((r[0], i, n))
                    break
                n -= 1
            i += max(1, n)
        if not out:
            return []
        at, start = [], 0
        for f in fs:
            got = self.locate(src, f, None, start=start) if f else None
            at.append(got)
            start = got[0] + got[1] if got else start
        return [(k, at[i:i + n]) for k, i, n in out if None not in at[i:i + n]]

    def parted(self, src, form):
        """The verbs of two words of the pack standing apart in a sentence, this form one of the two ("call me up")."""
        got = self._apart.get(src)
        if got is None:
            got, fs = [], self.tokens(src) if self.multi_first else []
            apart = "phrase" in self.tables and self.L.spaced
            for i, a in enumerate(fs):
                # (a verb the pack does not teach, "took the radio apart": a phrase whose second word is one its verbs have)
                for b in fs[i + 2:i + 5] if a and apart else ():
                    if b in self.multi_second and self._phrase_kept(a + " " + b) is not None:
                        got.append(("", (a, b)))
                if a in self.multi_first:
                    for b in fs[i + 2:i + 5]:
                        r = self.c.execute("SELECT f.key FROM main.form f JOIN main.word w ON w.key = f.key WHERE f.form = ? "
                                           "AND w.multi = 1 AND w.pos = 'verb'", (a + " " + b,)).fetchone() if b else None
                        if r:
                            got.append((r[0], (a, b)))
            self._apart[src] = got
        return [ek for ek, pieces in got if form in pieces]

    def phrases(self, src):
        """[(the gloss keys of its meanings, the words in it)]: the set phrases of the dictionary (the pack's `phrase`, else
        this computer's) standing whole in a sentence, the pack's word or not ("at once", "black sheep"): their words are
        not asked there as themselves."""
        got = self._phr.get(src)
        if got is None:
            got = self._phr[src] = []
            kept = "phrase" in self.tables and self.L.spaced
            fs, i = self.tokens(src) if kept or self.dict_here else [], 0
            while i < len(fs):
                for n in range(min(4, len(fs) - i), 1, -1):
                    if "" in fs[i:i + n]:
                        continue
                    keys = (self._phrase_kept if kept else self._phrase_asked)(" ".join(fs[i:i + n]))
                    if keys is not None:
                        got.append((keys, frozenset(fs[i:i + n])))
                        i += n - 1
                        break
                i += 1
        return got

    def _phrase_kept(self, f):
        r = self.c.execute("SELECT keys FROM main.phrase WHERE form = ?", (f,)).fetchone()
        return None if r is None else set(r[0].split("\n")) - {""}

    def _phrase_asked(self, f):
        rows = [s for h, p, s in self.lookup._conn(self.L.code).execute(
            "SELECT e.headword, e.pos, e.sense FROM form f JOIN entry e ON e.id = f.entry_id WHERE f.form = ?", (f,))
            if wordpack.phrase_row(f, h, p)]
        return set().union(*(wordpack.phrase_keys(s, self.gx) for s in rows)) if rows else None

    def said(self, key):
        """The gloss keys of everything the pack's dictionary lines say of a word, and its gloss."""
        got = self._said.get(key)
        if got is None:
            got = self._said[key] = self.gx.keys(" ; ".join([self.words[key].gloss or ""] + self.lines(key))) - self.gx.noise()
        return got

    def lines(self, key):
        """The pack's dictionary lines of a word, without what stands in brackets."""
        out = []
        if "dentry" in self.tables:
            for (ls,) in self.c.execute("SELECT lines FROM main.dentry WHERE key = ?", (key,)):
                with contextlib.suppress(ValueError, TypeError, AttributeError):
                    out += [wordpack._PAREN_RE.sub(" ", x.get("t") or "") for x in json.loads(ls or "[]")]
        return out

    # -- the meanings
    def translations(self, key):
        """The pack's translations of a word as the builder's sorter takes them, in their order."""
        got = self._trs.get(key)
        if got is None:
            by = {}
            if "variant" in self.tables:
                for t, v in self.c.execute("SELECT trans, word FROM main.variant WHERE key = ?", (key,)):
                    by.setdefault(t, []).append(v)
            got = []
            for trans, shown, n, sense in self.c.execute(
                    "SELECT trans, shown, n, dict_sense FROM main.trans WHERE key = ? ORDER BY rowid", (key,)):
                t = self.ws.Translation(trans, sense, by.get(trans, ()))
                t.shown, t.n = shown, n
                got.append(t)
            self._trs[key] = got
        return got

    def meaning(self, key, dst):
        """(the translation of the word this chunk's gloss holds, the gloss's own word for it), or ('', '')."""
        trs = self.translations(key)
        if not trs:
            return "", ""
        if not self.gloss_cut:
            return self._meaning_uncut(trs, dst)
        w = self.words[key]
        negative = self.gx.english and w.pos != "verb" and (any(t.trans == "do not" for t in trs)
                                                            or bool(self.ws._EN_DO_NOT.search(w.gloss or "")))
        t, hit = self.ws.assign(dst, trs, self.gx, None, negative=negative)
        # (the sorter's rule A: the word marked in the gloss is the meaning's own)
        return (t, hit) if t and self.ws.own_hit(t, hit, self.gx) else ("", "")

    def given(self, key, dst, among=()):
        """What `meaning` finds, where there is enough behind it to say so to who studies; else ('', ''): a wrong meaning
        teaches, none does not.  `among`: the folded words of the chunk, this one with them (claimed, longer).  A dictionary's line is enough, and so is an entry written for the word; a meaning only the
        sentences gave needs more than WEAK_MEANING of them, or half of the word's.  (Not rule B of the builder's sorter, wordsense
        RULE_SORT_DICTIONARY_ONLY, which the owner has off: the pack keeps the meaning and its own sentences.)"""
        trans, hit = self.meaning(key, dst)
        if trans and (self.dict_names and trans in self.weak(key) or self.claimed(key, trans, hit, dst, among)
                      or self.longer(key, trans, dst)):
            return "", ""
        return trans, hit

    # THE GLOSS'S WORD MAY BE ANOTHER'S.  The builder has the aligner say which word of a sentence each word of its translation
    # belongs to; nothing says it here, and a small word of the gloss language ("to", "no") was found for any word that can
    # mean it (Hindi को for the "to" of "to lose Tom").  Two signs of it can be read without one.
    def claimed(self, key, trans, hit, dst, among):
        """Does the dictionary give this meaning to another word of the chunk too, and the gloss hold it once?"""
        for f in among:
            for k in self.keys[f][0]:
                if k != key and any(t.trans == trans and t.dict_sense >= 0 for t in self.translations(k)):
                    if self.gloss_cut:
                        return [x for _s, x in self.gx.tokens(dst)].count(trans) < 2
                    return dst.count(hit) < 2
        return False

    def longer(self, key, trans, dst):
        """For a grammar word: does the gloss hold a longer phrase of the word's own dictionary lines, of which this meaning
        is a part (Hindi कितना, "how much, how many", taken as "how")?"""
        if not self.gloss_cut or (self.words[key].pos or "") not in wordpack._PICT_FUNCTION:
            return False
        got = self._long.get(key)
        if got is None:
            noise, got = self.gx.noise(), set()
            for line in self.lines(key):
                for part in re.split(r"[,;:/]", line):
                    ks = [k for _s, k in self.gx.tokens(part)]
                    while ks and ks[0] in noise:            # ("to", "the", before the phrase)
                        ks = ks[1:]
                    if 2 <= len(ks) <= 4:
                        got.add(tuple(ks))
            self._long[key] = got
        if not any(trans in ks for ks in got):
            return False
        at = [k for _s, k in self.gx.tokens(dst)]
        return any(trans in ks and trans != " ".join(ks) and any(tuple(at[i:i + len(ks)]) == ks for i in range(len(at))) for ks in got)

    def weak(self, key):
        """The word's meanings with too little behind them."""
        got = self._weak.get(key)
        if got is None:
            got = {t.trans for t in self.translations(key) if t.dict_sense < 0 and t.n <= WEAK_MEANING}
            if got:
                of = dict(self.c.execute("SELECT trans, COUNT(*) FROM main.sent WHERE key = ? AND source != 3 GROUP BY trans",
                                         (key,)))
                got = {t for t in got if of.get(t, 0) * 2 < sum(of.values())}
            if got and "meaning" in self.tables:
                got -= {t for (t,) in self.c.execute(
                    "SELECT trans FROM main.meaning WHERE key = ? AND kind IN ('written', 'name')", (key,))}
            self._weak[key] = got
        return got

    def _meaning_uncut(self, trs, dst):
        """A GLOSS WRITTEN WITHOUT SPACES AND NO DICTIONARY TO CUT IT (Japanese, Chinese): the word's own translations
        looked for in it, the longest first, in the traditional and the simplified characters alike.  Another word the pack
        counts with a translation is not enough here (生活 beside 生命 "life"): nothing says which of the two it is, and the
        chunk is asked without a meaning.  One character alone is found inside other words, and names a meaning only where
        it is the whole gloss."""
        twin = words.zh_twin if self.G.key.split(".")[0] == "zh" else str
        text, best = twin(dst), ("", "")
        for t in trs:
            for v in {t.trans, t.shown or t.trans}:
                v = twin((v or "").strip())
                at = text.find(v) if v else -1
                if at >= 0 and (len(v) > 1 or text.strip("。、，．.!?！？ ") == v) and len(v) > len(best[1]):
                    best = (t.trans, dst[at:at + len(v)] if len(text) == len(dst) else v)
        return best

    def no_sentence(self, key, form, sure, src, dst, trans, inside):
        """WHY A CHUNK IS NO SENTENCE OF THIS WORD although it holds it, or "" (the builder's rules, wordpack
        keep_to_meaning, as far as a finished pack tells them): a piece of an expression, which the gloss does not give a
        meaning of its own; a helper of another verb; a form that is another word's too, with a gloss that names neither."""
        for ek in inside.get(form, ()):
            if not trans or trans in {t.trans for t in self.translations(ek)}:
                return "inside an expression"
        if self.L.code == "en" and self.en_helper_here({"form_f": form, "src": src}):
            return "a helper of another verb"
        w = self.words[key]
        if not w.multi:
            small = (w.pos or "") in wordpack._PICT_FUNCTION
            for keys, words in self.phrases(src):
                # (a dictionary in another language than the glosses cannot say what the phrase means: a small word in one
                # -- "at once" -- is then the phrase's, and a word of its own keeps the meaning the gloss gives it)
                if form in words and (not trans or (trans in keys if keys else small)):
                    return "inside an expression"
            for ek in self.parted(src, form):
                if not trans or trans in {t.trans for t in self.translations(ek)}:
                    return "inside an expression"
        if trans:
            # (the dictionary gives this meaning to the other word the form is, and not to this one: Hindi खेल रहा है, "is
            # playing", is the verb खेलना, though the noun's own sentences say "play" too)
            return "another word's form" if not sure and self.named_for_another(key, form, trans) else ""
        helpers = self.ws.helper_keys(dst, self.gx)
        if ({t.trans for t in self.translations(key)} | self.said(key)) & helpers:
            return "a helper of another verb"
        if not sure and not self.said(key) & (self.gx.keys(dst) - helpers):
            return "another word's form"
        return ""

    def named_for_another(self, key, form, trans):
        """Is this meaning a line of the dictionary's for another word of the pack this form is, and only the sentences' here?"""
        def named(k):
            return any(t.trans == trans and t.dict_sense >= 0 for t in self.translations(k))
        if "also" not in self.tables or named(key):
            return False
        return any(k != key and self.words[k] is not None and named(k)
                   for (k,) in self.c.execute("SELECT word FROM main.also WHERE form = ?", (form,)))

    def torn(self, src, at, n):
        """ONE CHARACTER BESIDE ONE THE PACK DOES NOT KNOW, in a language written without spaces and with no dictionary here
        to cut it: nothing tells that the word ends there (兜風 is no 風 "wind", 彗星 no 星 "star").  Within one script: where it
        changes a word ends (Japanese 猫が), as the cutting has it (wordgen.build_pieces)."""
        if n != 1 or self.L.spaced or self.dict_here:
            return False
        import wordgen
        if self._letters is None:
            self._letters = set("".join(f for t in ("form", "leftout", "phrase", "dform") if t in self.tables
                                        for (f,) in self.c.execute("SELECT form FROM main.%s" % t)))
        return any(x.isalpha() and wordgen._script(x) == wordgen._script(src[at]) and not self._letters.issuperset(self.fold(x))
                   for x in (src[max(0, at - 1):at], src[at + 1:at + 2]))

    # -- a word's chunks
    def place(self, s, w):
        """_Placing.place, and the chunk's meaning: False too where the chunk is no sentence of the word's."""
        ex = self.expressions(s["src"])
        inside = {}
        if ex:
            for ek, places in ex:
                for at, n in places:
                    inside.setdefault(self.fold(s["src"][at:at + n]), []).append(ek)
        if self.no_sentence(w.key, s["form_f"], s["sure"], s["src"], s["dst"], s["trans"], inside):
            return False
        if not super().place(s, w) or self.torn(s["src"], s["at"], s["len"]):
            return False
        s["compounds"] = ex
        helps = []
        for h in s["help"]:             # a harder word is glossed with what this chunk says it is, or not at all
            t, _hit = self.given(h["key"], s["dst"], s["words"])
            shown = next((x.shown or x.trans for x in self.translations(h["key"]) if x.trans == t), "") if t else ""
            if shown:
                helps.append(dict(h, gloss=shown))
        s["help"] = helps
        return True

    def chosen(self, key, chunks):
        """The chunks a word takes of these, [(form, sure, topic, place, src, dst, whole, n, words)]: the builder's choice
        (choose_own: up to OWN_KEEP, the best of each title before a second of any), beside the pack's own sentences."""
        w = self.words[key]
        w.forms |= {x[0] for x in chunks}
        cands = []
        for form, sure, topic, place, src, dst, whole, n, words in chunks:
            lv, ranks, _keys = self.level_of_words(words, w)
            cands.append({"src": src, "dst": dst, "form_f": form, "sure": sure, "n": n, "level": lv,
                          "score": self.score(ranks, n) + (1.0 if lv > w.level else 0.0), "dup": hash(frozenset(words)),
                          "source": wordpack.SOURCE_CHUNK, "whole": whole, "words": words, "hard": self.harder(words, w),
                          "hard_optional": True, "ref": "chunk:%s:%s" % (topic.partition(":")[2], place), "topic": topic,
                          "place": place})
        kept = [{"src": src, "words": ws, "dup": hash(frozenset(ws))} for src, ws in (
            (src, self.words_of(src)) for (src,) in self.c.execute(
                "SELECT src FROM main.sent WHERE key = ? AND source != 3", (key,)))]
        return self.choose_own(cands, w, kept)

    def choose_own(self, chunks, w, kept):
        """A word's chunks, beside the sentences `kept` (own books first, A2): up to OWN_KEEP; the best of each book or
        video before a second of any (one whose gloss names a meaning of the word first, then a whole sentence, a long one,
        the score); never one a kept sentence or another chunk already says (the same sentence, NEAR_DUP), nor one that is
        no sentence of the word's (place) or holds it as a name."""
        mn = self.lens["min"]
        dups, srcs = {k["dup"] for k in kept}, {k["src"] for k in kept}
        bags = [b for b in (frozenset(k["words"]) for k in kept) if b]
        # (the votes are of what the glosses say, however little is behind it: who hears them weighs them)
        self.votes = collections.Counter(t for t in (self.meaning(w.key, s["dst"])[0] for s in chunks) if t)
        for s in chunks:
            s["trans"], s["hit"] = self.given(w.key, s["dst"], s["words"])

        def order(s):
            return not s["trans"], not s["whole"], s["n"] < mn, s["score"], s["ref"]
        by = {}
        for s in sorted(chunks, key=order):
            by.setdefault(s["topic"], []).append(s)
        out, rnd, titles = [], 0, sorted(by.values(), key=lambda xs: order(xs[0]))
        while len(out) < OWN_KEEP and any(len(xs) > rnd for xs in titles):
            for s in [xs[rnd] for xs in titles if len(xs) > rnd]:
                bag = frozenset(s["words"])
                if len(out) >= OWN_KEEP or s["dup"] in dups or s["src"] in srcs or not self.place(s, w) \
                        or self.name_here(s, w) \
                        or any(len(bag & b) >= wordpack.NEAR_DUP * len(bag | b) for b in bags):
                    continue
                bags.append(bag)
                dups.add(s["dup"])
                srcs.add(s["src"])
                out.append(s)
            rnd += 1
        return out


# ------------------------------------------------------------------ the shelf
def _files_stamp(folder):
    h = hashlib.sha1()
    for d, dirs, files in os.walk(folder):
        dirs.sort()
        for f in sorted(files):
            if f.endswith((".tex", ".json")):
                with contextlib.suppress(OSError):
                    st = os.stat(os.path.join(d, f))
                    h.update(("%s %d %d\n" % (f, st.st_mtime_ns, st.st_size)).encode("utf-8", "replace"))
    return h.hexdigest()[:16]


def choice_of(cfg):
    """THE ONE CHOICE of a pair's books and videos, from the two an older Parseh kept (`shelf_build`, `shelf_study`): what
    either leaves out is left out."""
    a, b = (cfg or {}).get("shelf_study") or wordpack.SHELF_ALL, (cfg or {}).get("shelf_build") or wordpack.SHELF_ALL
    return {"off": sorted(set(a.get("off") or ()) | set(b.get("off") or ())),
            "videos": a.get("videos") is not False and b.get("videos") is not False}


def _choice(code, gloss):
    import wordstore
    return choice_of(wordstore.settings(code, gloss))


_ANY = {}                       # (code, gloss) -> (when it was looked at, whether there is one)


def any_title(code, gloss):
    """Is there a book or a video of this pair here?  (Names and languages only: nothing is read.  The whole shelf is walked
    for it: remembered LOOK_EVERY seconds, or until something on the shelf changes.)"""
    pair = _pair(code, gloss)
    got = _ANY.get(pair)
    if got is None or time.monotonic() - got[0] > LOOK_EVERY:
        L, G = languages.get_or_default(code), languages.get_or_default(gloss)
        got = _ANY[pair] = (time.monotonic(), next(iter(wordpack.shelf_titles(L.code, G.code)), None) is not None)
    return got[1]


def _out(c, code, gloss, topic=""):
    """Are the pair's books (`topic`: this one) out of the deck `c` only because they are not read into it yet?"""
    if getattr(c, "own", None) is None:
        return any_title(code, gloss)
    m = dict(c.execute("SELECT key, value FROM own.meta WHERE key IN ('left', 'choosing')"))
    if m.get("left", "0") != "0":
        return True
    return bool(topic) and (m.get("choosing", "0") != "0" or not c.execute(
        "SELECT 1 FROM own.title WHERE topic = ?", (topic,)).fetchone() and on_shelf(code, gloss, topic))


def being_read(c, code, gloss, topic=""):
    """ARE THE PAIR'S BOOKS OUT OF THE DECK `c` ONLY BECAUSE THEY ARE BEING READ (a new pack, a first start)?  Not while one
    title that changed is read and the rest is there, and not where the reading stopped.  `topic`: the one asked for."""
    return bool(_STATE["on"]) and _pair(code, gloss) not in _FAILED and _out(c, code, gloss, topic)


def why_out(c, code, gloss, topic=""):
    """Why the pair's books (`topic`: this one) are not in the deck `c`, where reading them stopped or failed; else ""."""
    if topic and getattr(c, "own", None) is not None:
        r = c.execute("SELECT why FROM own.title WHERE topic = ? AND chunks = 0", (topic,)).fetchone()
        if r and r[0]:
            return r[0]
    why = _FAILED.get(_pair(code, gloss), "")
    return why if why and _out(c, code, gloss, topic) else ""


def on_shelf(code, gloss, topic):
    """Is this book or video (`book:<slug>`, `video:<id>`) on the shelf, in this pair?"""
    L, G = languages.get_or_default(code), languages.get_or_default(gloss)
    return any("%s:%s" % (t["kind"], t["name"]) == topic for t in wordpack.shelf_titles(L.code, G.code))


# ------------------------------------------------------------------ one title read
def _ref(topic, place):
    return "chunk:%s:%s" % (topic.partition(":")[2], place)


# what opens a quotation, a line of dialogue or a bracket: the word after it begins a sentence of its own
_OPENING = re.compile(r"(?:(?:^|\s)[\"'“”„«»‚‘’(\[{¿¡–—-]+|[¿¡:«“„(\[])\s*$")


def _inside_a_sentence(before, opens):
    """Does a word stand inside a sentence, `before` it in its chunk?  `opens`: the chunk itself begins one."""
    before = before.strip()
    if not before:
        return not opens
    return not wordpack._SENT_END.search(before) and not _OPENING.search(before)


def _read_title(deck, o, topic, items):
    """A book's or a video's glossed chunks written into the file `o` as they are now, its older rows gone first
    -> the words of the pack whose sentences may change by it."""
    were = _chunks_of(o, topic)
    _forget(o, topic)
    lacks, seen, prev_end = {}, set(), True
    lens, L = deck.lens, deck.L
    cased = not L.noun_capitals
    # (a text without spaces with nothing here to cut it by: what stands between two words of the pack is no word)
    cuts = deck.tells
    for i, (place, src, dst, first) in enumerate(items):
        if i % 20 == 0:
            deck.go_on()
        src = (src or "").strip()
        raw = deck.words_of(src) if src else []
        ws = deck.joined(src, raw) if raw else []
        ends = bool(wordpack._SENT_END.search(src))
        # (`first` None: text with no gloss stands before it and ends in the middle of a sentence: wordpack.shelf_read)
        opens = first is not None and bool(prev_end or first)
        whole = opens and ends
        prev_end = ends
        dst = wordpack._TEX_MACRO.sub("", dst or "").replace("{", "").replace("}", "").strip()
        here = []
        for f in ws:
            keys, sure = deck.keys[f]
            if keys:
                here += [(k, f, sure) for k in keys]
            elif cuts and dst and _LETTER.search(f) and not deck.left_out(f):
                r = lacks.get(f)
                if r is None:
                    r = lacks[f] = [0, None, 0, False]
                r[0] += 1
                at = deck.locate(src, f, ws)
                if at is None:
                    continue
                word = src[at[0]:at[0] + at[1]]
                inner = _inside_a_sentence(src[:at[0]], opens)
                # (a name, in a script with capitals: written with one in the middle of a sentence, and never small)
                if cased and word[:1] != word[:1].lower():
                    r[2] |= inner
                else:
                    r[2] |= 2
                # written as it is met away from the start of a sentence, where it is: there its capital is its own
                if r[1] is None or (inner and not r[3]):
                    r[1], r[3] = (word, src, dst, _ref(topic, place)) + tuple(at), inner
        here += [(k, "", True) for k, _places in deck.expressions(src)]
        for k, _f, _s in here:
            seen.add(k)
        if not dst or not (min(3, lens["short"]) <= len(raw) <= lens["max"]):
            continue
        cid = o.execute("INSERT INTO chunk (topic, place, src, dst, whole, n, words) VALUES (?,?,?,?,?,?,?)",
                        (topic, str(place), src, dst, 1 if whole and len(raw) >= lens["short"] else 0, len(ws),
                         json.dumps(ws, ensure_ascii=False, separators=(",", ":")))).lastrowid
        for k, f, sure in here:
            if f:
                o.execute("INSERT INTO has VALUES (?,?,?,?)", (cid, k, f, 1 if sure else 0))
    for f, (times, where, name, inner) in lacks.items():
        if where is None or name == 1:
            continue
        heads = deck.heads(f)
        if heads and all(only_name for _h, only_name in heads):
            continue
        word = where[0]
        if not inner and word[:1] != word[:1].lower():      # only ever at a start: as the dictionary here writes it
            word = next((h for h in deck.written(f) if h[:1] != word[:1] and h.lower() == word.lower()), word)
        o.execute("INSERT INTO lacks VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (topic, f, word, times, json.dumps([h for h, n in heads if not n], ensure_ascii=False)) + where[1:])
    o.executemany("INSERT INTO topic VALUES (?,?,?)", ((k, topic, topic) for k in sorted(seen)))
    now = _chunks_of(o, topic)
    return set().union(*(ks for x, ks in were.items() if x not in now), *(ks for x, ks in now.items() if x not in were))


def _cuts(deck, old, o, pack):
    """What was cut before, given back: cutting a text without spaces is most of the work of reading it, and a title is read
    whole again for one meaning changed.  Good while what cut it is the same: the dictionary, else the pack (`pack`, its
    print).  -> a function that writes into `o` what was cut since."""
    import lookup
    marks = {"cut_src": "" if deck.L.spaced else "%s %s" % (
                 deck.cut, _stat(lookup.path_for(deck.L.code)) if deck.dict_here else "pack " + pack),
             "cut_dst": str(_stat(lookup.path_for(deck.G.code))) if not deck.G.spaced and deck.gloss_cut else ""}
    memo = {"cut_src": deck.cuts, "cut_dst": deck.gx.__dict__.setdefault("_cut", {})}
    was = {}
    if old is not None and any(marks.values()):
        with contextlib.suppress(sqlite3.Error):
            with contextlib.closing(_ro(old)) as c:
                m = _meta(c)
                for k, mark in marks.items():
                    if mark and m.get(k) == mark:
                        memo[k].update(c.execute("SELECT text, got FROM cut WHERE side = ?", (k[4:],)))
                        was[k] = len(memo[k])
    with contextlib.suppress(sqlite3.Error):            # (a whole file starts empty: what it was given goes in with the rest)
        there = {k: {t for (t,) in o.execute("SELECT text FROM cut WHERE side = ?", (k[4:],))} for k in marks}

    def put():
        for k, mark in marks.items():
            if not mark:
                continue
            if not was.get(k):
                o.execute("DELETE FROM cut WHERE side = ?", (k[4:],))
                there[k] = set()
            new = [(k[4:], t, g) for t, g in memo[k].items() if t not in there[k]]
            o.executemany("INSERT INTO cut VALUES (?,?,?)", new)
            there[k].update(t for _k, t, _g in new)
            was[k] = len(memo[k])
            o.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (k, mark))
    return put


def _chunks_of(o, topic):
    """{everything a chunk says and the words it holds: those words}."""
    out, rows = {}, collections.defaultdict(list)
    for i, k, f, s in o.execute("SELECT h.chunk, h.key, h.form, h.sure FROM has h JOIN chunk c ON c.id = h.chunk "
                                "WHERE c.topic = ?", (topic,)):
        rows[i].append((k, f, s))
    for r in o.execute("SELECT id, place, src, dst, whole, n, words FROM chunk WHERE topic = ?", (topic,)):
        held = tuple(sorted(rows[r[0]]))
        out[(tuple(r[1:]), held)] = {k for k, _f, _s in held}
    return out


def _forget(o, topic):
    touched = {k for (k,) in o.execute("SELECT DISTINCT h.key FROM has h JOIN chunk c ON c.id = h.chunk "
                                       "WHERE c.topic = ?", (topic,))}
    o.execute("DELETE FROM has WHERE chunk IN (SELECT id FROM chunk WHERE topic = ?)", (topic,))
    for t in ("chunk", "lacks", "topic"):
        o.execute("DELETE FROM %s WHERE topic = ?" % t, (topic,))
    return touched


def _choose_again(deck, o, keys, titles, until=None):
    """The sentences of these words chosen again among every title in use -> the words not come to by `until`."""
    old = {k: n for k, n in o.execute("SELECT key, n FROM main.more")}
    keys = sorted(keys)
    for n, key in enumerate(keys):
        if n % 50 == 0:
            deck.go_on()
            if until is not None and n and time.monotonic() > until:
                return set(keys[n:])
            time.sleep(0.001)               # (a server answers meanwhile)
        ids = [i for (i,) in o.execute("SELECT id FROM sent WHERE key = ?", (key,))]
        for i in ids:
            o.execute("DELETE FROM compound WHERE sent = ?", (i,))
        o.execute("DELETE FROM sent WHERE key = ?", (key,))
        o.execute("DELETE FROM vote WHERE key = ?", (key,))
        deck.votes = {}
        w = deck.words[key]
        chunks = [(form, bool(sure), topic, place, src, dst, whole, n_, tuple(json.loads(words)))
                  for form, sure, topic, place, src, dst, whole, n_, words in o.execute(
                      "SELECT h.form, h.sure, c.topic, c.place, c.src, c.dst, c.whole, c.n, c.words FROM has h "
                      "JOIN chunk c ON c.id = h.chunk JOIN title t ON t.topic = c.topic WHERE h.key = ? AND t.used = 1 "
                      "ORDER BY c.id", (key,))] if w is not None else []
        kept = deck.chosen(key, chunks) if chunks else []
        o.executemany("INSERT INTO vote VALUES (?,?,?)", ((key, t, v) for t, v in sorted(deck.votes.items())))
        for s in kept:
            others, comp = deck.others_of(s, w), []
            for ek, places in s["compounds"]:
                comp += [(ek, sum(1 for e in s["compounds"][:s["compounds"].index((ek, places))] if e[0] == ek), a, m)
                         for a, m in places]
                if ek not in others and ek != key:
                    others.append(ek)
            sid = o.execute("SELECT COALESCE(MAX(id), ?) + 1 FROM sent", (FIRST_ID,)).fetchone()[0]
            o.execute("INSERT INTO sent VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                sid, key, s["trans"], wordpack.SOURCE_CHUNK, s["src"], s["dst"], s["form"], s["at"], s["len"], s["hit"],
                s["level"], s["n"], s["whole"], s["ref"],
                json.dumps({"source": "chunk", "kind": s["topic"].partition(":")[0], "book": titles[s["topic"]],
                            "slug": s["topic"].partition(":")[2], "place": str(s["place"])},
                           ensure_ascii=False, separators=(",", ":")),
                json.dumps(others, ensure_ascii=False, separators=(",", ":")),
                json.dumps(s["help"], ensure_ascii=False, separators=(",", ":")) if s["help"] else ""))
            o.executemany("INSERT INTO compound VALUES (?,?,?,?,?)", ((sid,) + x for x in comp))
        inside = deck.inside.get(key, 0)
        if len(kept) - inside != old.get(key, 0):
            o.execute("DELETE FROM more WHERE key = ?", (key,))
            if len(kept) != inside:
                o.execute("INSERT INTO more VALUES (?,?)", (key, len(kept) - inside))
    return set()


# ------------------------------------------------------------------ the file brought to what the shelf holds
_NOW = {}                       # (code, gloss) -> the topic being read


def _lock_of(path):
    return onewriter.of(os.path.join(os.path.dirname(path), ".%s.lock" % os.path.basename(path)))


class _Stopped(Exception):
    """The reading was asked to end (still)."""


def _flag(path):
    return os.path.join(os.path.dirname(path), ".%s.stop" % os.path.basename(path))


def _asked_to_stop(path):
    try:
        return time.time() - os.stat(_flag(path)).st_mtime < 60     # (one left by a program that was killed holds nobody)
    except OSError:
        return False


@contextlib.contextmanager
def still(code, gloss):
    """THE PAIR'S PACK ABOUT TO BE REPLACED OR DELETED: whoever reads books for it, in this process or another, stops within a
    moment and lets go of it, and none begins again until this is over.  Nobody waits for a shelf to be read, and on
    Windows, where an open file is neither replaced nor deleted, the pack is closed.  What was read and put in place stays,
    and the background then goes on."""
    path = path_for(code, gloss)
    with contextlib.suppress(OSError):
        builtins.open(_flag(path), "w").close()
    try:
        with _lock_of(path):
            with contextlib.suppress(OSError):
                os.remove(_flag(path))
            yield
    finally:
        with contextlib.suppress(OSError):
            os.remove(_flag(path))
        if _STATE["on"]:
            wanted(code, gloss)


def _remove(*paths):
    for p in paths:
        with contextlib.suppress(OSError):
            os.remove(p)


def _is_damaged(path):
    """Is this database torn (a page overwritten, a copy cut)?  Asked only once reading it has failed: it goes through the
    whole file.  Not where it is only busy, or cannot be opened."""
    if not os.path.isfile(path):
        return False
    try:
        with contextlib.closing(_ro(path)) as c:
            return c.execute("PRAGMA quick_check(1)").fetchone()[0] != "ok"
    except sqlite3.OperationalError:
        return False
    except sqlite3.DatabaseError:
        return True


def heal(code, gloss):
    """A DAMAGED BOOKS' FILE IS MADE AGAIN: everything in it is read from the books.  Asked where reading the deck raised ->
    whether it was that file, now taken away (the deck is then the pack alone until the background has made it)."""
    path = path_for(code, gloss)
    bad = [p for p in (path, _next_for(path)) if _is_damaged(p)]
    _remove(*bad)
    if bad:
        print("words: %s was damaged, and is made again" % ", ".join(map(os.path.basename, bad)), flush=True)
        wanted(code, gloss)
    return bool(bad) and not any(os.path.exists(p) for p in bad)


def forget(code, gloss):
    """The file taken away with its pack (wordjobs.delete, inside `still`)."""
    path = path_for(code, gloss)
    with _lock_of(path):
        _remove(path, _next_for(path))


def _pair(code, gloss):
    return languages.get_or_default(code).key, languages.get_or_default(gloss).code


STEP = 10.0                     # seconds of work after which what was read is put in place, and the rest goes on
STEP_APP = 2.0                  # and in the app, where the system ends the process when it likes, this much of the cutting of
                                # a long title and of the choosing (the first times less, `pause`: a start may be a short one)
_A_WORD = [0.001]               # seconds one word's sentences take to choose, as this computer last did it


def _every_title():
    """In the app, where the system ends the process when it likes, each title is put in place as soon as it is read, its
    words still to be chosen.  (The app's second process is started without its mode: _read_apart says it.)"""
    import appmode
    return _EACH[0] or appmode.on()


_EACH = [False]


def refresh(code, gloss, again=(), say=None, titles=None):
    """The file made to say what the shelf holds: each title whose text is not the one last read, read again alone, one that
    is gone taken out, the pair's choice followed; the whole file where the pack is another.  Written beside the old one and
    put in place at once, and after every STEP seconds of it (in the app, after every title too), so that a stop loses the
    title being read, or a step of the choosing, and no more: each says in the same file what it was read from, and the
    next look goes on from there.  `again`: titles read whatever their files say.  `titles`: shelf_titles' of the pair, where they are at hand.  ->
    the topics that changed.  One writer at a time, of every Parseh on this folder (lib/onewriter.py)."""
    code, gloss = _pair(code, gloss)
    say = say or (lambda *_a: None)
    path, pack = path_for(code, gloss), wordpack.path_for(code, gloss)
    again, changed, more, healed = set(again), [], True, False
    if behind(code, gloss, again, titles):
        import wordstore
        try:
            wordstore.settle_reports(code, gloss)   # (sentences put away are known by their text before their places move)
        except sqlite3.DatabaseError:
            healed = heal(code, gloss)
            if not healed:
                raise
    while more:
        with _lock_of(path):
            try:
                got, more = _refresh(code, gloss, path, pack, again, say, titles)
            except _Stopped:
                break
            except sqlite3.DatabaseError:
                if healed or not heal(code, gloss):
                    raise
                healed, got = True, []
            finally:
                _NOW.pop((code, gloss), None)
        again -= set(got)
        changed += [t for t in got if t not in changed]
    return changed


def _compare(c, code, gloss, path, pack, again, titles=None):
    """WHAT IS BEHIND, by the files' times alone: no book is read, and no pack gone through -> None where there is nothing to
    do, else {"want", "have", "whole", "left", "choice", "titles", "todo", "gone"}."""
    want, have, whole, choice_was = {"format": str(FORMAT), "with": _with(code, gloss)}, {}, True, None
    known, folders, left, choosing = {}, {}, False, False     # every title the file had, whatever pack it was made for
    work, served = path, ()
    for at in (path, _next_for(path)):
        if not os.path.isfile(at):
            continue
        with contextlib.suppress(sqlite3.Error, ValueError):
            with contextlib.closing(_ro(at)) as r:
                m = _meta(r)
                rows = {t[0]: t for t in r.execute("SELECT topic, print, stamp, why, used, title FROM title")}
                known.update(rows)
                folders.update(json.loads(m.get("folders") or "{}"))
                if m.get("format") != want["format"] or not _made_for(m, c, pack):
                    continue
                if m.get("with") == want["with"]:
                    have, whole, left, work = rows, False, m.get("left", "0") != "0", at
                    choosing = m.get("choosing", "0") != "0"
                    choice_was = json.loads(m.get("choice") or "null")
                    break
                if at == path:
                    # GOOD FOR THIS PACK, only read by another dictionary or other rules: it stays until the new one is made
                    work, served = _next_for(path), tuple(rows)
    choice = _choice(code, gloss)
    if titles is None:
        titles = wordpack.shelf_titles(languages.get_or_default(code).code, gloss, errors=True)
    titles, todo = _of_pair(titles, code, gloss, known, folders), []
    for topic, t in titles.items():
        t["title"] = _said(t["title"] or t["name"])
        t["stamp"] = _files_stamp(t["folder"])
        was = have.get(topic)
        if was is None or topic in again or was[2] != t["stamp"] or was[5] != t["title"]:
            todo.append(topic)
    gone = [t for t in have if t not in titles]
    if (whole and not titles and not os.path.isfile(path)) or (
            not whole and work == path and not todo and not gone and choice == choice_was and not left and not choosing):
        return None
    return {"want": want, "have": have, "whole": whole, "left": left, "choice": choice, "titles": titles, "todo": todo,
            "gone": gone, "work": work, "served": served, "folders": folders}


def _where(folder):
    """A book's or a video's folder, as the file remembers it: a slug need not be its folder's name."""
    return "/".join(os.path.normpath(folder).replace("\\", "/").split("/")[-2:])


def _of_pair(titles, code, gloss, known, folders):
    """{topic: title} of a pair, those included whose book.json or video.json cannot be read and says no language: one that
    was of the pair (`known`, found by its folder in `folders`) still is; one never read is said in every pair of the
    language whose folder it is in, unless another pair's file knows it."""
    out, others = {}, None
    titles = [dict(t) for t in titles]
    for t in titles:
        if not t.get("error"):
            out["%s:%s" % (t["kind"], t["name"])] = t
    for t in titles:
        if not t.get("error"):
            continue
        at = _where(t["folder"])
        topic = next((k for k, f in folders.items() if f == at and k in known), "%s:%s" % (t["kind"], t["name"]))
        if topic in out:
            continue
        if topic in known:
            t["title"], t["name"] = known[topic][-1], topic.partition(":")[2]
        else:
            L = languages.by_folder(t["shelf"]) if t.get("shelf") else None
            if t.get("shelf") and (L is None or L.code != languages.get_or_default(code).code):
                continue
            if others is None:
                others = _folders_elsewhere(code, gloss)
            if at in others:
                continue
        out[topic] = t
    return out


def _folders_elsewhere(code, gloss):
    """The folders of the titles the other pairs' files know."""
    out = set()
    for pair in packs():
        if pair != _pair(code, gloss):
            with contextlib.suppress(sqlite3.Error, ValueError):
                with contextlib.closing(_ro(path_for(*pair))) as c:
                    fs = json.loads(_meta(c).get("folders") or "{}")
                    out |= {fs[t] for (t,) in c.execute("SELECT topic FROM title WHERE print != ''") if t in fs}
    return out


def _said(text):
    """A text that can be written down, whatever is in it."""
    return str(text).encode("utf-8", "replace").decode("utf-8")


def behind(code, gloss, again=(), titles=None):
    """How many titles of the pair a `refresh` would read or take out now; 0 when everything here is as the shelf is."""
    code, gloss = _pair(code, gloss)
    path, pack = path_for(code, gloss), wordpack.path_for(code, gloss)
    if not os.path.isfile(pack):
        return 1 if os.path.isfile(path) else 0
    with contextlib.closing(_ro(pack)) as c:
        if _meta(c).get("format") != str(wordpack.PACK_FORMAT):
            return 0
        d = _compare(c, code, gloss, path, pack, set(again), titles)
    return max(1, len(d["todo"]) + len(d["gone"])) if d else 0


def _refresh(code, gloss, path, pack, again, say, titles):
    """One step of `refresh` -> (the topics that changed, whether something is left)."""
    tmp = os.path.join(os.path.dirname(path), "." + os.path.basename(path) + ".part")
    for n in (tmp, tmp + "-journal", tmp + ".now"):       # what a stop in the middle of a reading left
        with contextlib.suppress(OSError):
            os.remove(n)
    if not os.path.isfile(pack):
        _remove(path, _next_for(path))
        return [], False
    at = _at(pack)                                          # (before it is opened: another may take its place)
    c = _ro(pack)
    o = None
    try:
        if _meta(c).get("format") != str(wordpack.PACK_FORMAT):
            return [], False
        d = _compare(c, code, gloss, path, pack, again, titles)
        if d is None:
            return [], False
        want, have, whole, choice, titles, todo, gone = (
            d[k] for k in ("want", "have", "whole", "choice", "titles", "todo", "gone"))
        work = d["work"]
        if work == path:
            _remove(_next_for(path))
        if whole and not titles:
            _remove(path, _next_for(path))
            return [], False
        want.update(pack=pack_print(c, pack))
        want.update(pack_at=at if at == _at(pack) else "")
        if not whole:
            shutil.copyfile(work, tmp)
        o = sqlite3.connect(tmp)
        # (an unfinished file is nobody's, and a stop leaves it to be thrown away: it is flushed once, when it is put in place)
        o.execute("PRAGMA synchronous = OFF")
        o.execute("PRAGMA journal_mode = MEMORY")
        if whole:
            o.executescript(SCHEMA)
            o.executemany("INSERT INTO meta VALUES (?,?)", sorted(want.items()))
        else:
            o.executemany("INSERT OR REPLACE INTO meta VALUES (?,?)", sorted(want.items()))
        deck = Deck(c, code, gloss)

        def go_on():
            if _asked_to_stop(path) or not os.path.isfile(pack):
                raise _Stopped
        deck.go_on = go_on
        keep_cuts = _cuts(deck, next((p for p in (work, path) if os.path.isfile(p)), None), o, want["pack"])
        deck.inside = dict(c.execute("SELECT key, COUNT(*) FROM main.sent WHERE source = 3 GROUP BY key"))
        touched = set(deck.inside) if whole else {k for (k,) in o.execute("SELECT key FROM tochoose")}
        # WHAT WAS READ BEFORE A STOP CAN BE ASKED BEFORE ANYTHING ELSE IS READ: a long title that no start comes to the end
        # of would keep the others out of the deck for ever
        later = len(todo) if touched and not whole else 0
        if later:
            todo = []
        changed = list(gone)
        for topic in gone:
            touched |= _forget(o, topic)
            o.execute("DELETE FROM title WHERE topic = ?", (topic,))
        began, left, waits = time.monotonic(), bool(later), [STEP_APP / 4]

        def so_far(more):
            """What the next look needs to know of a reading that is not at its end."""
            o.execute("DELETE FROM tochoose")
            o.executemany("INSERT INTO tochoose VALUES (?)", ((k,) for k in sorted(touched)))
            # `left`: of this file's first reading something is still to come (being_read); `tells`: Deck
            o.executemany("INSERT OR REPLACE INTO meta VALUES (?,?)", (
                ("left", "1" if (more or touched) and (whole or d["left"]) else "0"),
                ("choosing", "1" if touched else "0"), ("tells", "1" if deck.tells else "0"),
                ("folders", json.dumps(dict({k: f for k, f in d["folders"].items() if k in titles},
                                            **{k: _where(t["folder"]) for k, t in titles.items()}), ensure_ascii=False))))
            _say_shelf(o, choice)
            keep_cuts()
            o.execute("INSERT OR REPLACE INTO meta VALUES ('votes', (SELECT TOTAL(n) FROM vote))")
            o.commit()

        def as_it_is(more):
            """What is done put in place, and the work goes on."""
            so_far(more)
            shutil.copyfile(tmp, tmp + ".now")
            _put(tmp + ".now", work)
        each = _every_title()

        def pause():
            waits.append(min(STEP_APP, waits[-1] * 2))
            return time.monotonic() + waits[-2]

        def cut_ahead(items):
            """The texts of a title cut, and put in place as they are: a stop in a long one loses what was cut last."""
            until = pause()
            for i, x in enumerate(items):
                if i % 20 == 0:
                    go_on()
                    if time.monotonic() > until:
                        as_it_is(True)
                        until = pause()
                deck.words_of((x[1] or "").strip())
        if whole:
            o.execute("INSERT OR REPLACE INTO meta VALUES ('inside', ?)", (str(sum(deck.inside.values())),))
        for topic, used in o.execute("SELECT topic, used FROM title").fetchall():
            now = 0 if wordpack.shelf_left_out(choice, topic) else 1
            if now != used:
                o.execute("UPDATE title SET used = ? WHERE topic = ?", (now, topic))
                touched |= {k for (k,) in o.execute("SELECT DISTINCT h.key FROM has h JOIN chunk c ON c.id = h.chunk "
                                                    "WHERE c.topic = ?", (topic,))}
                if topic not in changed:
                    changed.append(topic)
        for topic in todo:
            # (what choosing the sentences of the words touched so far will take is counted in: it is most of the work)
            if topic != todo[0] and time.monotonic() - began + len(touched) * _A_WORD[0] > STEP:
                left = True
                break
            t, was = titles[topic], have.get(topic)
            _NOW[(code, gloss)] = topic
            go_on()
            name = t["title"]
            used = 0 if wordpack.shelf_left_out(choice, topic) else 1
            bad = items = None
            why = cause = ""
            try:
                if t.get("error"):
                    why, cause = t["error"], t.get("cause") or ""
                    raise ValueError(t["error"])
                items = list(wordpack.shelf_read(t))
                n, fp = wordpack.shelf_print(items)
                anew = was is None or topic in again or was[1] != fp or was[3]
                if each and anew and not deck.L.spaced:
                    cut_ahead(items)
            except (_Stopped, sqlite3.DatabaseError, MemoryError):          # (not the title's: a full disk, a stop)
                raise
            except Exception as e:                            # noqa: BLE001
                bad = e
            o.execute("SAVEPOINT a_title")
            try:
                # ONE TITLE THAT CANNOT BE READ, whatever is wrong in it, is that title's: it says why, what was read of it
                # before stays, and the others are read
                if bad is not None:
                    raise bad
                if anew:
                    say("    %s (%d chunks)" % (name, n))
                    touched |= _read_title(deck, o, topic, items)
                    changed.append(topic)
                elif was[5] != name:
                    touched |= {k for (k,) in o.execute("SELECT DISTINCT h.key FROM has h JOIN chunk c ON c.id = h.chunk "
                                                        "WHERE c.topic = ?", (topic,))}
                    changed.append(topic)
            except (_Stopped, sqlite3.DatabaseError, MemoryError):
                raise
            except Exception as e:                            # noqa: BLE001
                o.execute("ROLLBACK TO a_title")
                # the page says it in a person's words, the log in Python's
                why = _said(why or _why_title(e, t, items is None))
                cause = _said(cause or "%s: %s" % (type(e).__name__, e))
                say("    (%s not read: %s)" % (name, cause))
                print("%s %s was not read: %s" % (_LOG, _said(topic), cause), flush=True)
                o.execute("INSERT OR REPLACE INTO title VALUES (?,?,?,?,COALESCE((SELECT chunks FROM title WHERE topic = ?), "
                          "0),?,?,?,?)", (topic, t["kind"], t["name"], name, topic, was[1] if was else "", t["stamp"],
                                          why, used))
                changed.append(topic)
            else:
                o.execute("INSERT OR REPLACE INTO title VALUES (?,?,?,?,?,?,?,'',?)",
                          (topic, t["kind"], t["name"], name, n, fp, t["stamp"], used))
            o.execute("RELEASE a_title")
            if each:
                as_it_is(topic != todo[-1])
        began = time.monotonic()
        names, asked, end = {t: r for t, r in o.execute("SELECT topic, title FROM title")}, len(touched), began + STEP
        while True:
            touched = _choose_again(deck, o, touched, names, min(end, pause()) if each else end)
            if not each or not touched or time.monotonic() > end:
                break
            as_it_is(left)
        if asked - len(touched) >= 200:
            _A_WORD[0] = (time.monotonic() - began) / (asked - len(touched))
        left = left or bool(touched)
        so_far(left)
        here = {t for (t,) in o.execute("SELECT topic FROM title")}
        o.close()
        o = None
        # THE FILE THAT SERVES GOES ONLY FOR ONE THAT HOLDS AS MUCH: every title it has and the shelf still has, all chosen
        ready = not left or not touched and {t for t in d["served"] if t in titles} <= here
        _put(tmp, path if ready else work)
        if ready and work != path:
            _remove(work)
        return changed, left
    finally:
        if o is not None:
            o.close()
        c.close()
        for n in (tmp, tmp + ".now"):
            with contextlib.suppress(OSError):
                os.remove(n)


def _say_shelf(o, choice):
    """The pack's own records of its books and videos (meta shelf, shelf_read, shelf_kept, shelf_off), as its readers
    know them."""
    rows = o.execute("SELECT topic, title, chunks, print, used FROM title ORDER BY topic").fetchall()
    kept = dict(o.execute("SELECT c.topic, COUNT(DISTINCT s.ref) FROM sent s JOIN chunk c ON s.ref = "
                          "'chunk:' || substr(c.topic, instr(c.topic, ':') + 1) || ':' || c.place GROUP BY c.topic"))
    for k, v in (("choice", choice), ("shelf", {t: n for t, n, _c, _p, u in rows if u}),
                 ("shelf_off", {t: n for t, n, _c, _p, u in rows if not u}),
                 ("shelf_read", {t: [c, p] for t, _n, c, p, u in rows if u and c}),
                 ("shelf_kept", {t: kept.get(t, 0) for t, _n, _c, _p, u in rows if u}),
                 ("made", time.strftime("%Y-%m-%d %H:%M:%S"))):
        o.execute("INSERT OR REPLACE INTO meta VALUES (?,?)",
                  (k, v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, sort_keys=True)))


def _put(tmp, path):
    """The new file in the old one's place, its bytes on the disk before its name is (the power may go).  On Windows a
    reader's open file holds its name for the moment it reads."""
    with open(tmp, "rb+") as fh:
        os.fsync(fh.fileno())
    for n in range(40):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if os.name != "nt" or n == 39:
                raise
            time.sleep(0.05 * (1 + n // 10))


# ------------------------------------------------------------------ what the person's own glosses tell the glosser
VOTES_FROM = 30                 # fewer chunks that name a meaning than this tell it nothing
_VOTES = {}                     # the file's path -> (its time and size, how many votes)


def _votes(path):
    mark = _stat(path)
    if _VOTES.get(path, (0,))[0] != mark:
        n = 0
        if mark is not None:
            with contextlib.suppress(sqlite3.Error, ValueError):
                with contextlib.closing(_ro(path)) as c:
                    m = _meta(c)
                # (a pack of a0.8.10 or older counted its books' chunks itself)
                n = 0 if int(m.get("inside") or 0) else int(float(m.get("votes") or 0))
        _VOTES[path] = (mark, n)
    return _VOTES[path][1]


def votes_step(code, gloss):
    """HOW MUCH THE PERSON'S OWN GLOSSES SAY of a pair's meanings, as a number that moves only when they have grown or
    shrunk by about a half: what lib/glosslexicon.py compiles a word again for (a saved meaning must not compile the
    whole dictionary again)."""
    n = _votes(path_for(code, gloss))
    return int(math.log(n / VOTES_FROM, 1.5)) + 1 if n >= VOTES_FROM else 0


def said_of(code, gloss, key):
    """(how many glossed chunks of the person's books and videos give this word each of the pack's meanings,
    [(src, at, len, meaning)] of those kept): beside the pack's own counts, as when the chunks were inside it."""
    path = path_for(code, gloss)
    if _votes(path) < VOTES_FROM:
        return {}, []
    try:
        with contextlib.closing(_ro(path)) as c:
            return (dict(c.execute("SELECT trans, n FROM vote WHERE key = ?", (key,))),
                    c.execute("SELECT src, at, len, trans FROM sent WHERE key = ? AND trans != ''", (key,)).fetchall())
    except sqlite3.Error:
        return {}, []


# ------------------------------------------------------------------ a word studied outlives the pack it was in
NOT_KEPT = ("The words you study could not be copied from the pack you have into the new one (%s: %s), so the new one was not "
            "put in its place. The pack you have stays as it was.")
PACK_DAMAGED = ("The practice pack you have is damaged, and the words you study could not be read from it, so the new one was not "
                "put in its place. Delete the pack you have, then build it or fetch it again: what you have learned is kept "
                "apart from it, and stays.")


class PackDamaged(RuntimeError):
    """Nothing could be read of the words studied in a damaged pack (PACK_DAMAGED)."""

    def __init__(self):
        super().__init__(PACK_DAMAGED)


_BY_LINE = ("reading", "ezafe", "listed", "choice", "role")


def keep_words(new, code, gloss, say=None):
    """NOTHING LEARNED GOES WITH A PACK.  `new` is a pack about to take the place of the pair's (built here, come from another
    computer, or a ready-made one): a word that is being studied or is in a set of the learner's own, and a word a book gave
    a sentence of, that it does not have, or has with no sentence to ask it by, are copied into it from the pack it
    replaces, with their meanings, entries and sentences, and so is a meaning studied as a unit of its own.  Either pack
    may be an older Parseh's and lack tables.  What cannot be copied raises: the one who asked leaves the old pack there.
    A word is not copied for a book alone where the new pack has its form under another word.  -> how many words and meanings (meta `kept`).
    A DAMAGED BOOKS' FILE is made again and the pack alone is read; of A DAMAGED PACK what can be read is copied and `say` is
    told how many words could not, and where that is every one of them, PackDamaged."""
    try:
        return _keep_words(new, code, gloss)
    except sqlite3.DatabaseError:
        if heal(code, gloss):
            with contextlib.suppress(sqlite3.DatabaseError):
                return _keep_words(new, code, gloss)
        if not _is_damaged(wordpack.path_for(code, gloss)):
            raise
        return _keep_words(new, code, gloss, say or print)


def _keep_words(new, code, gloss, torn=None):
    """keep_words' work.  `torn`: the pack is damaged, and this is told what could not be read."""
    path = wordpack.path_for(code, gloss)
    if not os.path.isfile(path):
        return 0
    with contextlib.suppress(OSError):
        if os.path.samefile(path, new):
            return 0
    import wordgen
    import wordstore
    c = _ro(path) if torn else wordstore._open_pack(code, gloss)
    if c is None:
        if _is_damaged(path):
            raise sqlite3.DatabaseError("the pack is damaged")
        return 0

    def ask(q, args=()):
        rows = []
        try:
            for x in c.execute(q, args):
                rows.append(x)
        except sqlite3.DatabaseError:
            if not torn:
                raise
        return rows
    o = sqlite3.connect(new)
    try:
        d = wordstore.pair_dir(code, gloss)
        with wordstore._lock(d):
            units = [k for k, s in wordstore._active(wordstore._schedules(d)).items() if not wordstore._choice_only(s)]
            # a set of the learner's own is theirs, its words answered or not
            in_sets = {m["key"] for sid in wordstore._set_ids(d) for m in wordstore._set_members(d, sid)}
        studied = {wordstore._base(k) for k in units} | in_sets
        have = {k for (k,) in o.execute("SELECT key FROM word")}
        forms = {f for (f,) in o.execute("SELECT form FROM form")}
        held = {k for (k,) in ask("SELECT DISTINCT key FROM sent WHERE source = 3")}
        if getattr(c, "own", None) is None or c.execute("SELECT 1 FROM own.meta WHERE key = 'left' AND value != '0'").fetchone():
            # the books are not read for that pack yet: the words they hold are those of the file as it was, and those the
            # pack itself was given for them
            own = _open(code, gloss)
            if own is not None:
                with contextlib.closing(own):
                    held |= {k for (k,) in own.execute("SELECT DISTINCT key FROM sent")}
            held |= set(json.loads((ask("SELECT value FROM main.meta WHERE key = 'kept'") or [["[]"]])[0][0]))
        held -= forms
        old = {k for k in studied | held if ask("SELECT 1 FROM main.word WHERE key = ?", (k,))} if torn else {
            k for (k,) in c.execute("SELECT key FROM main.word")}
        # one the new pack names and has no sentence of could not be asked either: it is taken whole from the old one
        bare = ((studied | held) & old & have) - {k for (k,) in o.execute("SELECT DISTINCT key FROM sent")}
        bare &= {k for (k,) in ask("SELECT DISTINCT key FROM main.sent WHERE source != 3")}
        words = sorted((studied | held) & old - have | bare)
        cols = {}
        for t in ("word", "form", "trans", "variant", "meaning", "dentry", "dsound", "wentry", "wmeaning", "register", "pict",
                  "syn", "topic", "sent", "reading", "ezafe", "listed", "choice", "role"):
            a, b = ([r[1] for r in x("PRAGMA main.table_info(%s)" % t)] for x in (ask, o.execute))
            cols[t] = [x for x in b if x in a and not (t == "sent" and x == "id")]

        def marks(n):
            return ",".join("?" * n)

        def copy(t, where, args):
            if not cols[t]:
                return []
            return ask("SELECT %s FROM main.%s WHERE %s ORDER BY rowid" % (", ".join(cols[t]), t, where), args)

        def put(t, rows):
            if not rows or not cols[t]:         # (a pack of an older Parseh has not every table)
                return
            o.executemany("INSERT OR IGNORE INTO %s (%s) VALUES (%s)" % (t, ", ".join(cols[t]), marks(len(cols[t]))), rows)
        lists_left_out = o.execute("SELECT 1 FROM sqlite_master WHERE name = 'leftout'").fetchone()
        sid, lines = o.execute("SELECT COALESCE(MAX(id), 0) FROM sent").fetchone()[0], set()
        at_src = 1 + cols["sent"].index("src") if cols["sent"] else 0
        by_key = ("word", "trans", "variant", "meaning", "dentry", "dsound", "wentry", "wmeaning", "register", "pict", "syn")
        lost = {k for k in studied - have if k not in old}
        for key in words if cols["sent"] and cols["word"] else ():
            sents = ask("SELECT id, %s FROM main.sent WHERE key = ? AND source != 3 ORDER BY id" % ", ".join(cols["sent"]), (key,))
            if torn and (not copy("word", "key = ?", (key,)) or key in bare and not sents):
                lost.add(key)
                continue
            for t in by_key + ("topic",) if key in bare else ():
                if cols[t]:
                    o.execute("DELETE FROM %s WHERE key = ?" % t, (key,))
            for t in by_key:
                put(t, copy(t, "key = ?", (key,)))
            put("topic", copy("topic", "key = ? AND topic NOT GLOB 'book:*' AND topic NOT GLOB 'video:*'", (key,)))
            o.executemany("INSERT INTO form (form, key) VALUES (?,?)", (
                (f, key) for (f,) in ask("SELECT form FROM main.form WHERE key = ?", (key,)) if f not in forms))
            n = 0
            for r in sents:
                sid, n = sid + 1, n + 1
                o.execute("INSERT INTO sent (id, %s) VALUES (%s)" % (", ".join(cols["sent"]), marks(1 + len(cols["sent"]))),
                          (sid,) + tuple(r[1:]))
                for t, more in (("span", "at, len"), ("compound", "key, nth, at, len")):
                    with contextlib.suppress(sqlite3.Error):        # (a pack built before the table)
                        for x in ask("SELECT %s FROM main.%s WHERE sent = ?" % (more, t), (r[0],)):
                            o.execute("INSERT INTO %s (sent, %s) VALUES (%s)" % (t, more, ",".join("?" * (1 + len(x)))),
                                      (sid,) + tuple(x))
                lines.add(wordgen.sentence_hash(r[at_src]))
            o.execute("UPDATE word SET nsent = ? WHERE key = ?", (n, key))
            if lists_left_out:
                o.execute("DELETE FROM leftout WHERE form IN (SELECT form FROM form WHERE key = ?)", (key,))
        # how a sentence is read aloud, and what its words are in it, are kept by the sentence and not by the word: a line the
        # new pack has nothing about is given what the old one had
        for h in sorted(lines):
            if any(o.execute("SELECT 1 FROM %s WHERE src_h = ? LIMIT 1" % t, (h,)).fetchone() for t in _BY_LINE if cols[t]):
                continue
            for t in _BY_LINE:
                put(t, copy(t, "src_h = ?", (h,)))
        # a meaning studied as its own unit, of a word the new pack has without it
        meanings = []
        for k in units:
            key, _sep, trans = k.partition("|")
            if trans and key in have - bare and not o.execute("SELECT 1 FROM trans WHERE key = ? AND trans = ?",
                                                       (key, trans)).fetchone():
                rows = copy("trans", "key = ? AND trans = ?", (key, trans))
                if rows:
                    put("trans", rows)
                    for t in ("variant", "meaning"):
                        put(t, copy(t, "key = ? AND trans = ?", (key, trans)))
                    meanings.append(k)
        if torn and lost & studied:
            if not (set(words) - lost) & studied and not meanings:
                raise PackDamaged
            torn("  the pack you had is damaged: %d of the words you study could not be read from it" % len(lost & studied))
        words = [k for k in words if k not in lost]
        if words or meanings:
            o.execute("INSERT OR REPLACE INTO meta VALUES ('kept', ?)",
                      (json.dumps(words + sorted(meanings), ensure_ascii=False),))
        o.commit()
        return len(words) + len(meanings)
    finally:
        o.close()
        c.close()


# ------------------------------------------------------------------ the background
_CV = threading.Condition()
_ASKED = {}                     # (code, gloss) -> the titles to read whatever their files say
_LOOK = [0.0, False]            # when to look at the whole shelf; whether that is asked
_STATE = {"on": False, "busy": None}
_FAILED = {}                    # (code, gloss) -> why its last reading stopped, in words, until one comes to its end
SETTLE = 1.0                    # seconds of quiet before the shelf is looked at: a save writes several files


def start():
    """The background of a server: looks at the shelf once now, and whenever it is asked.  A program that only reads packs
    starts none."""
    with _CV:
        if _STATE["on"]:
            return
        _STATE["on"] = True
        _LOOK[:] = [time.monotonic(), True]
    threading.Thread(target=_work, name="words-own", daemon=True).start()


def shelf_changed():
    """SOMETHING ON THE SHELF MAY HAVE CHANGED: every pair with a pack is compared with it shortly, and what moved is read
    again.  Costs the caller nothing."""
    _ANY.clear()
    with _CV:
        _LOOK[:] = [time.monotonic() + SETTLE, True]
        _CV.notify_all()


def wanted(code, gloss, topic=None):
    """A title, or every title of a pair, read again in the background; returns at once."""
    with _CV:
        _ASKED.setdefault(_pair(code, gloss), set()).update([topic] if topic else ())
        _CV.notify_all()


LOOK_EVERY = 20.0               # a pair in use is compared with the shelf again after this many seconds
_LOOKED = {}


def _look(code, gloss):
    """THE NET UNDER THE EVENTS: whatever wrote into a book, a pair being studied is soon right."""
    if not _STATE["on"]:
        return
    pair, now = _pair(code, gloss), time.monotonic()
    if now - _LOOKED.get(pair, -LOOK_EVERY) >= LOOK_EVERY:
        _LOOKED[pair] = now
        wanted(*pair)


def packs():
    """[(code, gloss)] of every pack here."""
    out = []
    with contextlib.suppress(OSError):
        for n in sorted(os.listdir(wordpack.CORPUS_DIR)):
            if n.endswith(".words.db") and not n.startswith("."):
                key, _s, gloss = n[:-len(".words.db")].rpartition("-")
                with contextlib.suppress(KeyError):
                    out.append((languages.get(key).key, languages.get(gloss).code))
    return out


def _read_or_say(pair, again=(), titles=None):
    """One pair read; what stopped it is kept for its page (state's `why`) and asked again by the next event or page."""
    try:
        _read_shown(pair, again, titles)
        _FAILED.pop(pair, None)
    except Exception as e:                                    # noqa: BLE001
        _FAILED[pair] = _why(e)
        print("words: the books of %s-%s were not read: %s: %s" % (pair + (type(e).__name__, _said(e))), flush=True)


_LOG = "words: the title"         # how a line of the log begins that says why one was not read


def _why_title(e, t, reading):
    """Why one title is not in the deck, as a person reads it.  `reading`: its files were being read, not yet its text taken
    into the deck."""
    if reading:
        return wordpack.unread_why(e, t["kind"], t["folder"], "annotations.json" if t["kind"] == "video" else None)
    if isinstance(e, UnicodeEncodeError) and t["kind"] == "video":          # (half a character: only JSON can hold one)
        return wordpack.unread_why(e, "video", t["folder"], "annotations.json")
    return "something in it is not as Parseh expects it"


def _why(e):
    """What stopped a pair's reading, as a person reads it."""
    import errno
    said = _said(e)
    if getattr(e, "errno", None) in (errno.ENOSPC, getattr(errno, "EDQUOT", -1)) or "disk is full" in said:
        return "there is no room left on the disk"
    if isinstance(e, PermissionError) or "readonly database" in said:
        return "Parseh may not write into its folder corpus/"
    if "malformed" in said or "not a database" in said:           # (the books' own file was made again: heal)
        return "the practice pack is damaged: delete it, then build it or fetch it again"
    if isinstance(e, MemoryError):
        return "there was not enough memory free"
    return "something went wrong in Parseh that it did not expect"          # (what, the log says: _read_or_say)


def _by_pair():
    """{(code, gloss): its titles}: the whole shelf listed once, however many packs there are."""
    out = {}
    for t in wordpack.shelf_titles(errors=True):
        if t.get("error"):
            out.setdefault(None, []).append(t)          # (of which pair, its file says: _compare)
            continue
        with contextlib.suppress(KeyError, TypeError):
            out.setdefault((languages.get(t["lang"]).key, languages.get(t["gloss"]).code), []).append(t)
    return out


def _read_shown(pair, again, titles):
    """WHAT IS BEHIND, READ AS WORK THE SERVER SHOWS: a record of lib/workstate.py while it lasts (GET /__work: the Android
    shell keeps the app alive for it, and its notification says it), and none where nothing is behind.  In the app it is
    read in the app's second process where there is one (lib/inproc.py), so that no tap waits for it."""
    if not behind(pair[0], pair[1], again, titles):
        return
    import workstate
    with workstate.working("job", "", phase="here", partner_name=workstate.HERE, kind="start", stage="",
                           title="Reading your books and videos for the %s deck" % languages.get(pair[0]).name):
        if not _read_apart(pair, again):
            refresh(pair[0], pair[1], again, titles=titles)


_APART = set()                  # the pairs a second process is reading now


def _read_apart(pair, again):
    """The same in the app's second process -> whether it was done there."""
    import appmode
    import inproc
    if not appmode.on() or inproc.way() == "here":
        return False
    import books
    import lookup
    import wordstore
    import ytpages
    where = {"corpus": wordpack.CORPUS_DIR, "dict": lookup.DICT_DIR, "books": books.BOOKS_DIR, "videos": ytpages.VIDEOS,
             "words": wordstore.WORDS_DIR, "each": _every_title()}
    _APART.add(pair)
    try:
        r = inproc.run_python(os.path.join(LIB, "wordown.py"),
                              [pair[0], pair[1], json.dumps(where), json.dumps(sorted(again))], cwd=LIB, text=True)
    finally:
        _APART.discard(pair)
    for line in (r.stdout or "").splitlines():                # (what it said of a title goes into this process's log)
        if line.startswith(_LOG):
            print(line, flush=True)
    if r.returncode:
        print("words: read in this process instead: %s" % (r.stderr or "").strip()[-400:], flush=True)
    return not r.returncode


def _main(argv):
    """python3 lib/wordown.py <code> <gloss> <folders, JSON> <titles to read anyway, JSON>: _read_apart's other end."""
    import background
    import books
    import corpus
    import lookup
    import wordstore
    background.lower_this_thread()
    ylib = os.path.join(wordpack.ROOT, "youtube", "lib")
    if ylib not in sys.path:
        sys.path.insert(0, ylib)
    import ytpages
    where = json.loads(argv[2])
    _EACH[0] = bool(where.get("each"))
    wordpack.CORPUS_DIR = corpus.CORPUS_DIR = where["corpus"]
    lookup.DICT_DIR, books.BOOKS_DIR, ytpages.VIDEOS, wordstore.WORDS_DIR = (where[k] for k in ("dict", "books", "videos", "words"))
    print(json.dumps(refresh(argv[0], argv[1], json.loads(argv[3]))))


def _work():
    import background
    background.lower_this_thread()
    while True:
        with _CV:
            while not _ASKED and not (_LOOK[1] and _LOOK[0] <= time.monotonic()):
                _CV.wait(max(0.01, _LOOK[0] - time.monotonic()) if _LOOK[1] else None)
            if _ASKED:
                pair = next(iter(_ASKED))
                todo = [(pair, _ASKED.pop(pair))]
            else:
                _LOOK[1] = False
                todo = [(p, set()) for p in packs()]
            _STATE["busy"] = {p for p, _t in todo}
        # NOTHING ENDS THIS THREAD, whatever stands on the shelf: the books would not be read until the next start
        shelf = None
        try:
            shelf = _by_pair() if len(todo) > 1 else None
        except Exception as e:                                # noqa: BLE001
            print("words: the shelf was not listed at once: %s: %s" % (type(e).__name__, _said(e)), flush=True)
        for pair, again in todo:
            _read_or_say(pair, again, None if shelf is None else shelf.get(pair, []) + shelf.get(None, []))
        with _CV:
            _STATE["busy"] = None
            _CV.notify_all()


def settle(timeout=60):
    """Waits until the background has nothing left to do -> whether it has (the tests', and a stop's)."""
    end = time.monotonic() + timeout
    with _CV:
        while _ASKED or _LOOK[1] or _STATE["busy"]:
            left = end - time.monotonic()
            if left <= 0 or not _STATE["on"]:
                return False
            _CV.wait(left)
    return True


# ------------------------------------------------------------------ what the pair's page shows
def _added(code, gloss):
    """The words of the pair the learner studies or has added, folded as the pack folds them."""
    import wordstore
    d = wordstore.pair_dir(code, gloss)
    with wordstore._lock(d):
        scheds = wordstore._active(wordstore._schedules(d))
    import wordgen
    out = set()
    for k, s in scheds.items():
        for x in (wordstore._base(k), s.get("head") or ""):
            out |= {x, wordgen.fold(x, code)}
    return out - {""}


def _lacking(c, code, gloss, topic=None):
    """{topic: [the words the pack has not, as `missing` gives them]}, the ones the learner has added left out."""
    mine = _added(code, gloss)
    by = {}
    for t, form, word, times, heads, src, dst, ref, at, n in c.execute(
            "SELECT topic, form, word, times, heads, src, dst, ref, at, len FROM lacks%s ORDER BY rowid" % (
                " WHERE topic = ?" if topic else ""), (topic,) if topic else ()):
        heads = json.loads(heads)
        if form in mine or any(h in mine for h in heads):
            continue
        # the forms of one word are one line: the dictionary's headword where there is one
        r = by.setdefault(t, {}).setdefault(heads[0] if heads else form, {
            "word": word, "times": 0, "most": 0, "chunk": None})
        r["times"] += times
        if times > r["most"]:
            r.update(word=word, most=times, chunk={"src": src, "dst": dst, "ref": ref, "start": at, "end": at + n})
    out = {}
    for t, rows in by.items():
        out[t] = sorted(({k: v for k, v in r.items() if k != "most"} for r in rows.values()),
                        key=lambda r: (-r["times"], r["word"]))
    return out


def _open(code, gloss):
    """The file as it is, read-only, or None."""
    path = path_for(code, gloss)
    if not os.path.isfile(path):
        return None
    c = None
    try:
        c = _ro(path)
        if _meta(c).get("format") == str(FORMAT):
            return c
    except sqlite3.Error:
        pass
    if c is not None:
        c.close()
    return None


def state(code, gloss):
    """{"titles": [{"topic", "kind", "title", "chunks", "asked", "missing", "on", "state", "why"}], "busy", "why",
    "cannot_tell"}: every glossed book and video of the pair, books first.  `asked`: its sentences the deck can ask,
    those put away not counted; `missing`: how many words the deck has not; `state`: "ready", "waiting" (its text is newer
    than what was read, or the pair has no pack), "reading", or "failed" with `why`.  The pair's own `why`: what stopped its last reading where it was no one title's fault (a full
    disk), else "".  `cannot_tell`: the words the deck has not cannot be told here (Deck.tells)."""
    code, gloss = _pair(code, gloss)
    try:
        return _state(code, gloss)
    except sqlite3.DatabaseError:
        if not heal(code, gloss):
            raise
        return _state(code, gloss)


def _state(code, gloss):
    import wordstore
    choice = _choice(code, gloss)
    read, asked, lacking, tells, folders, unchosen = {}, {}, {}, True, {}, set()
    c = _open(code, gloss) if os.path.isfile(wordpack.path_for(code, gloss)) else None
    if c is not None:
        try:
            read = {r[0]: r[1:] for r in c.execute("SELECT topic, chunks, stamp, why, title FROM title")}
            m = _meta(c)
            tells, folders = m.get("tells") != "0", json.loads(m.get("folders") or "{}")
            if m.get("choosing", "0") != "0":
                unchosen = {t for (t,) in c.execute("SELECT DISTINCT topic FROM topic WHERE key IN (SELECT key FROM tochoose)")}
            away = wordstore._blocked_now(c, wordstore.pair_dir(code, gloss))
            for ref in {r for (r,) in c.execute("SELECT DISTINCT ref FROM sent")} - away:
                n = ref[6:].rpartition(":")[0]
                asked[n] = asked.get(n, 0) + 1
            lacking = {t: len(x) for t, x in _lacking(c, code, gloss).items()}
        finally:
            c.close()
    now, apart = _NOW.get((code, gloss)), (code, gloss) in _APART
    with _CV:
        busy = now is not None or (code, gloss) in _ASKED or (code, gloss) in (_STATE["busy"] or ())
    rows = []
    shelf = wordpack.shelf_titles(languages.get_or_default(code).code, gloss, errors=True)
    for topic, t in _of_pair(shelf, code, gloss, read, folders).items():
        chunks, stamp, why, was = read.get(topic, (0, None, "", ""))
        here = _files_stamp(t["folder"])
        if apart and now is None and stamp != here:
            now = topic                             # (they are read in this order)
        if t.get("error") and topic not in read:
            stamp, why = here, _said(t["error"])           # (of no file yet, and nothing more will be known of it)
        st = "reading" if topic == now else "waiting" if stamp != here else "failed" if why else "ready"
        if st == "ready" and topic in unchosen:
            st = "reading" if busy else "waiting"   # (its text is read, its sentences are still being chosen)
        on = not wordpack.shelf_left_out(choice, topic)
        name = _said((was if t.get("error") else t["title"]) or t["title"] or t["name"])
        rows.append({"topic": topic, "kind": t["kind"], "title": name, "chunks": chunks,
                     "asked": asked.get(str(t["name"]), 0) if on else 0, "missing": lacking.get(topic, 0), "on": on,
                     "state": st, "why": why if st == "failed" else ""})
    rows = [r for r in rows if r["chunks"] or r["state"] != "ready"]         # (nothing glossed yet: not a title to study)
    rows.sort(key=lambda r: (r["kind"] != "book", r["title"].casefold()))
    return {"titles": rows, "busy": busy, "why": "" if busy else _FAILED.get((code, gloss), ""), "cannot_tell": not tells}


def missing(code, gloss, topic):
    """[{"word", "times", "chunk": {"src", "dst", "ref", "start", "end"}}]: the words of a title the deck has not, most
    frequent first, each where it stands."""
    code, gloss = _pair(code, gloss)
    c = _open(code, gloss)
    if c is None:
        return []
    try:
        return _lacking(c, code, gloss, topic).get(topic, [])
    finally:
        c.close()


def choose(code, gloss, choice):
    """The one choice of the pair's books and videos, kept where an older Parseh reads its two (`shelf_study`,
    `shelf_build`), and followed by the deck -> the choice as it is stored."""
    import wordstore
    choice = wordpack.shelf_choice(choice)
    wordstore.set_settings(code, gloss, {"shelf_study": choice})      # (into both: set_settings)
    wanted(code, gloss)
    return choice


if __name__ == "__main__":
    _main(sys.argv[1:])
