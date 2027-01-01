# SPDX-License-Identifier: GPL-3.0-or-later
"""LISTS OF SOUNDS (a0.8.5): a source that says how a language's words are said and nothing else, a kind of reading
download of its own (lib/download.py's interface: plan, build, remove), fetched on Settings > Reading help.

WHY.  Persian's sounds came from the English Wiktionary alone (about 17,000 entries), so an ordinary word it does not
hold (اتومبیل, دهکده), a name (ادوارد), a broken plural (مناطق) had no sound anywhere in Parseh: a "…" in the Words
door's line, a word the dictionary panel of a book or a video could not say.  A list of 116,629 words (KaamelDict)
says most of them.

A KIND, NOT A PERSIAN SPECIAL CASE.  A language declares its lists in lib/languages.json (`sound_lists`: the pinned
address, its digest and size, how its symbols become the language's transliteration, the credit); only Persian has one
today.  The file fetched is turned into dict/<key>.sounds.<list>.db, one row per (word, sound), the source's order and
likelihood kept.

WHERE IT IS ASKED.  `listed` is the one place: the look-up (lib/lookup.py) puts its answer on a word no hit gives its
own sound, so the reader's and the player's panels, the studio's sidebars, the Vocabulary list and the Words door's
cloud all show the same; the Words door's line (lib/wordgen.py word_choice) asks it after the dictionary, the rules and
the hand list, and before the name guess, and the pack keeps what it said (lib/wordpack.py `listed`).  Never over a
sound the dictionary gives.  A list has no meanings: every page that shows its sound says so, and says whose it is.
"""
import ast
import contextlib
import csv
import io
import os
import re
import sqlite3
import sys
import threading
import time
import urllib.error

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import download                                                # noqa: E402
import languages                                               # noqa: E402

# a0.8.5: the bump of the stored file's own form; a file of a lower one is rebuilt by Get.  2 (a0.8.7, the sound
# lane): a sound the source writes as two of the word's own sounds run together (چشم: CeSmCaSm, češmčašm) is left out
LIST_RULES = 2
# the reason the line gives when a spelling has more than one sound in the list (wordgen.mark_guess)
GUESS_SEVERAL = "this spelling has more than one sound"
_ZW = "\u200c"
_CONNS = threading.local()
_NOT_ASKED = threading.local()


@contextlib.contextmanager
def not_asked():
    """Inside it no list of sounds is asked, whatever is installed (this thread only): a pack that will be published is
    built so (lib/packpublish.py), since a list's sounds travel in a file of their own, under the list's own licence."""
    before = getattr(_NOT_ASKED, "on", False)
    _NOT_ASKED.on = True
    try:
        yield
    finally:
        _NOT_ASKED.on = before


# ---------------------------------------------------------------- what a language declares

def lists(code):
    """The lists of sounds `code` can have, as declared ([] for most languages)."""
    L = languages.get_or_default(code)
    return list(getattr(L, "sound_lists", None) or [])


def declared(key):
    """(the language's code, its list) for a page key "fa.kaamel" -- or "fa", its first list -- or (code, None)."""
    code, _, name = (key or "").partition(".")
    for x in lists(code):
        if not name or x["key"] == name:
            return code, x
    return code, None


def languages_with():
    return sorted(c for c in languages.LANGS if lists(c))


def _dict_dir():
    import lookup                                              # asked each time: a test points DICT_DIR elsewhere
    return lookup.DICT_DIR


def path_for(key):
    code, x = declared(key)
    return os.path.join(_dict_dir(), "%s.sounds.%s.db" % (languages.get_or_default(code).code, (x or {}).get("key", "")))


def _download(key):
    return path_for(key)[:-3] + ".download"


def installed(key):
    return os.path.isfile(path_for(key))


def installed_lists(code):
    """The lists of `code` that are here and may be asked (not_asked)."""
    if getattr(_NOT_ASKED, "on", False):
        return []
    return [x for x in lists(code) if installed("%s.%s" % (code, x["key"]))]


# ---------------------------------------------------------------- the notation

def notation(symbols, x):
    """One pronunciation of the source (a sequence of its symbols) in the language's transliteration: `map`, then the
    source's habits (`habits`, regular expressions in order)."""
    m = x.get("map") or {}
    s = "".join(m.get(p, p) for p in symbols)
    for a, b in x.get("habits") or ():
        s = re.sub(a, b, s)
    return s


def rows_of(text, x):
    """[(word, n, sound, pos, prob)] of a source file's text, its order kept; a row of a part of speech the language
    skips ("N,EZ": a noun WITH its ezafe, never its plain sound) left out, and a sound twice for one word once."""
    if x.get("format") != "kaamel-csv":
        raise SystemExit("Parseh cannot read a list of the form %r" % x.get("format"))
    skip = set(x.get("skip_pos") or ())
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        word = re.sub(_ZW + "+", _ZW, (r.get("grapheme") or "").strip())
        try:
            phs = ast.literal_eval(r.get("phoneme") or "[]")
            pos = ast.literal_eval(r.get("POS") or "[]") or []
            prob = ast.literal_eval(r.get("prob") or "[]") or []
        except (ValueError, SyntaxError):
            continue
        if not word or not phs:
            continue
        same = (r.get("nodiff") or "").strip() == "True"
        seen = set()
        for i, ph in enumerate(phs):
            p = pos[i] if i < len(pos) and isinstance(pos[i], str) else ""
            if p in skip:
                continue
            s = notation(ph, x)
            if not s or s in seen:
                continue
            seen.add(s)
            try:
                pr = float(prob[i]) if i < len(prob) and prob[i] is not None else None
            except (TypeError, ValueError):
                pr = None
            out.append((word, i, s, p, pr, 1 if same else 0))
    return _not_joined(out)


def _not_joined(rows):
    """`rows` without a sound that is two DIFFERENT other sounds of the same word written one after the other
    (češmčašm; fojfoj, one sound said twice, stays)."""
    by = {}
    for r in rows:
        by.setdefault(r[0], set()).add(r[2])
    return [r for r in rows if not any(r[2] == a + b for a in by[r[0]] for b in by[r[0]] if a != b and r[2] not in (a, b))]


# ---------------------------------------------------------------- reading it

def _conn(path):
    have = getattr(_CONNS, "map", None)
    if have is None:
        have = _CONNS.map = {}
    try:
        st = os.stat(path)
        stamp = (st.st_mtime_ns, st.st_size)
    except OSError:
        have.pop(path, None)
        return None
    got = have.get(path)
    if got and got[0] == stamp:
        return got[1]
    try:
        c = sqlite3.connect("file:%s?mode=ro" % path, uri=True, check_same_thread=False)
        c.execute("SELECT 1 FROM sound LIMIT 1")
    except sqlite3.Error:
        return None
    have[path] = (stamp, c)
    return c


def _fold(word, L):
    w = (word or "").replace(_ZW, "").replace(" ", "")
    for a, b in (("ي", "ی"), ("ى", "ی"), ("ك", "ک"), ("ە", "ه"), ("ۀ", "ه")):
        w = w.replace(a, b)
    if L._strip_re is not None:
        w = L._strip_re.sub("", w)
    return w.casefold()


def _sounds(c, word, L):
    """[(sound, pos, prob, same)] the list gives the spelling `word`: the spelling as written first, else any the list
    writes the same once joiners, spaces and the language's marks are left out (هیچ‌وقت, هیچوقت)."""
    rows = c.execute("SELECT sound, pos, prob, same FROM sound WHERE word = ? ORDER BY n", (word,)).fetchall()
    if not rows:
        rows = c.execute("SELECT sound, pos, prob, same FROM sound WHERE folded = ? ORDER BY word, n",
                         (_fold(word, L),)).fetchall()
    return rows


def _ordered(rows):
    """The source's order, each sound once.  NOT its likelihood (`prob`): measured on KaamelDict on 2026-12-21, of
    the 228 words whose likelihoods differ, about half give the rarer sound the larger one (در dorr 90 / dar 10, طرف
    tarf 90 / taraf 10, گرد gard 8, افسر afsor 90 / afsar 10), while its first sound is more often the usual one (dar,
    afsar, qest, gard; not طرف, whose first is tarf).  Either way the line marks such a word a guess; the column is
    kept in the file, unread."""
    out, seen = [], set()
    for r in rows:
        if r[0] not in seen:
            seen.add(r[0])
            out.append(r)
    return out


def listed(code, word, upos="", stems=True):
    """WHAT THE LANGUAGE'S LISTS OF SOUNDS SAY OF `word`, as written, or None: {"sound": the likeliest (or the one
    whose part of speech is `upos`, a parse's), "alts": [{"sound", "pos", "meaning"}] the others, "several": whether
    the spelling has more than one sound that is not the same word said two ways (the line then marks it a guess,
    GUESS_SEVERAL), "pos", "source": {"key", "name"}, "stem": the stem the list held where the word is that stem with
    an ending the table of affix sounds knows ("" for the word itself)}.  A run of two words is never read."""
    L = languages.get_or_default(code)
    w = (word or "").strip()
    if not w or " " in w or not L.code or not lists(L.code) or getattr(_NOT_ASKED, "on", False):
        return None
    import lookup                                              # noqa: E402
    w = lookup._bare(w, L)
    if not w or " " in w:
        return None
    for x in lists(L.code):
        c = _conn(path_for("%s.%s" % (L.code, x["key"])))
        if c is None:
            continue
        rows = _ordered(_sounds(c, w, L))
        stem = ""
        if not rows and stems:
            ways = _stem_ways(L, w, c)
            if ways:                                           # the stem's sounds in the source's order: a stem
                rows = [(s, "", None, same) for s, (_st, same) in ways.items()]   # of several makes a guess
                stem = next(iter(ways.values()))[0]
        if not rows:
            continue
        pick = 0
        if upos:
            for i, r in enumerate(rows):
                if r[1] and r[1].split(",")[0] == upos:
                    pick = i
                    break
        first = rows[pick]
        others = [r for i, r in enumerate(rows) if i != pick]
        several = bool(others) and not all(r[3] for r in rows)
        return {"sound": first[0], "pos": first[1] or "",
                "alts": [{"sound": r[0], "pos": r[1] or "", "meaning": ""} for r in others],
                "several": several, "source": {"key": x["key"], "name": x.get("name") or x["key"]}, "stem": stem}
    return None


def _stem_ways(L, word, c):
    """{sound: (the stem, whether the stem's sounds are one word said two ways)} of `word` through the closed table of affix sounds (lib/wordsound.py affix_ways) with the
    stem's sound taken from the list, where no rule taken asks for a part of speech the list cannot say, and no ending
    taken is a single letter."""
    try:
        import wordsound                                       # noqa: E402
    except Exception:                                          # noqa: BLE001
        return {}

    same = {}

    def own_by(stem, pos, not_pos):
        if pos:
            return {}
        rows = _ordered(_sounds(c, stem, L))
        same[stem] = all(r[3] for r in rows)
        return {r[0]: ["list:" + stem] for r in rows}      # EVERY sound of the stem: silandr is the second of سیلندر
    try:
        ways = wordsound.affix_ways(L.code, word, own_by=own_by)
    except Exception:                                          # a reading is a help, never a fault
        return {}
    # NOT THROUGH AN ENDING OF ONE LETTER (ی, م, ت, ش): a name the list lacks ends in one as often as a word does, and
    # the stem it leaves is then another word's (اشلی "Ashley" read as اشل ešel + -i)
    # NOR THROUGH ات: the table's ات is the possessive -at (خانه‌ات xāne-at), but written onto a stem the list holds it
    # is nearly always the Arabic plural -āt the table does not have (تشعشعات taša'šo'āt, read taša'šo'at)
    out = {}
    for s, way in ways.items():
        ends = [(r.get("suffix") or "").replace(_ZW, "") for r in way.get("path") or ()]
        if any(len(e) == 1 or e == "\u0627\u062a" for e in ends):
            continue
        st = way["entries"][0][5:] if way.get("entries") else ""
        out[s] = (st, same.get(st, False))
    return out


# ---------------------------------------------------------------- the download (lib/download.py's interface)

def about(key):
    """{"have", "available", "size", "words", "built", "name", "what", "older"} -- what the page says of the list."""
    code, x = declared(key)
    if not x:
        return {"have": False, "available": False}
    out = {"have": False, "available": True, "name": x.get("name") or x["key"], "what": x.get("what") or "",
           "key": "%s.%s" % (code, x["key"]), "download": x.get("size") or 0, "words_declared": x.get("words") or 0}
    p = path_for(key)
    c = _conn(p)
    if c is None:
        return out
    meta = dict(c.execute("SELECT key, value FROM meta").fetchall())
    try:
        size = os.path.getsize(p)
    except OSError:
        size = 0
    out.update({"have": True, "size": size, "words": int(meta.get("words") or 0), "built": meta.get("built", ""),
                "revision": meta.get("revision", ""),
                "older": int(meta.get("rules") or 0) < LIST_RULES or meta.get("sha256") != x.get("sha256")})
    return out


def plan(key, *, probe=True):
    """What build(key) costs: the declared size of the pinned file, less what of it is here."""
    _code, x = declared(key)
    if not x:
        return download.plan(None)
    dest = _download(key)
    size = int(x.get("size") or 0)
    have = size if os.path.isfile(dest) else download.leftover(dest)
    kept = int(x.get("kept") or 0) or None
    # the download stays until the end, and the VACUUM writes the new file a second time beside it
    return download.plan(size, measured=True, kept=kept, have=have, peak=kept and max(size - have, 0) + 2 * kept)


def _agent():
    try:
        import project
        import version
        return project.agent(version.VERSION)
    except Exception:                                          # noqa: BLE001 -- a courtesy header, never a fault
        return "Parseh"


def build(key, say=print, progress=None, cancel=None, *, timeout=120):
    """Fetch the pinned file, check its digest, keep its rows in dict/<code>.sounds.<list>.db -- whole or not at all.
    A file that is not the one declared is refused and nothing is installed."""
    code, x = declared(key)
    if not x:
        raise SystemExit("Parseh knows no list of sounds called %r" % key)
    os.makedirs(_dict_dir(), exist_ok=True)
    dest = _download(key)
    size = int(x.get("size") or 0)
    say("  %s" % x.get("name"))
    if not os.path.isfile(dest):
        try:
            download.fetch(x["url"], dest, say=say, progress=progress, cancel=cancel, sha256=x["sha256"],
                           headers={"User-Agent": _agent()}, size=size or None, timeout=timeout)
        except urllib.error.HTTPError as e:
            raise SystemExit("could not download %s (%s)" % (x.get("name"), e))
        except download.Mismatch:
            raise SystemExit("%s is not the file Parseh knows (it has changed at its source): nothing was "
                             "installed" % x.get("name"))
        except (download.Cancelled, SystemExit):
            raise
        except OSError as e:
            raise SystemExit("could not download %s (%s). What came is kept: the next try carries on from there."
                             % (x.get("name"), e))
    meter = download.Meter(progress, cancel, total=size or 1)
    with io.open(dest, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    meter.at((size or 1) // 3)
    L = languages.get_or_default(code)
    rows = rows_of(text, x)
    if not rows:
        raise SystemExit("%s holds no words Parseh can read" % x.get("name"))
    out = path_for(key)
    part = out + ".part"
    if os.path.exists(part):
        os.unlink(part)
    c = sqlite3.connect(part)
    c.executescript("""
        CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE sound (word TEXT NOT NULL, folded TEXT NOT NULL, n INTEGER NOT NULL, sound TEXT NOT NULL,
                            pos TEXT NOT NULL DEFAULT '', prob REAL, same INTEGER NOT NULL DEFAULT 0);
    """)
    c.executemany("INSERT INTO sound VALUES (?,?,?,?,?,?,?)",
                  [(w, _fold(w, L), n, s, p, pr, same) for w, n, s, p, pr, same in rows])
    c.execute("CREATE INDEX sound_word ON sound (word)")
    c.execute("CREATE INDEX sound_folded ON sound (folded)")
    words = c.execute("SELECT COUNT(DISTINCT word) FROM sound").fetchone()[0]
    for k, v in (("name", x.get("name") or ""), ("url", x["url"]), ("revision", x.get("revision") or ""),
                 ("sha256", x["sha256"]), ("words", str(words)), ("built", time.strftime("%Y-%m-%d")),
                 ("rules", str(LIST_RULES)), ("licence", (x.get("credit") or {}).get("licence", ""))):
        c.execute("INSERT INTO meta VALUES (?, ?)", (k, v))
    c.commit()
    c.execute("VACUUM")
    c.close()
    meter.at(size or 1)
    os.replace(part, out)
    try:
        os.unlink(dest)
    except FileNotFoundError:
        pass
    meter.end()
    say("  %d words, %.1f MB" % (words, os.path.getsize(out) / 1e6))
    return out


def remove(key):
    """Take the list off disk (and what a Stop left of its download).  -> whether there was one."""
    gone = False
    for p in (path_for(key), _download(key), path_for(key) + ".part"):
        if os.path.isfile(p):
            os.unlink(p)
            gone = True
    download.discard(_download(key))
    return gone
