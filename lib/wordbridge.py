# SPDX-License-Identifier: GPL-3.0-or-later
"""English's material for a pair without English (a0.8.4, the owner's rule of 2026-12-13; docs/words.md "A pair
without English: English's material", the pages' side).

A practice pack whose two languages are neither of them English (fa-it, it-fa, ja-it, de-fa, ar.egy-it) is built
with three more pieces, ALWAYS: no tick box, no threshold.

- the sentences of xx-en and of en-yy, each built as "Get the sentences" builds them for that pair
  (lib/getcorpus.py build: Tatoeba, its pivots, and the outside collections that pair has ticked; a choice the
  person made on that pair's page is kept);
- the English dictionary (lib/getdict.py), for its translation tables.  The owner, 2026-12-13: "Keep it always": it
  is part of the material, never a tick of its own, and the card says its size before the press.

The packs of xx-en and en-yy are not built.  These are ordinary files (corpus/fa-en.db, corpus/en-it.db, dict/en.db):
Settings -> Reading help lists them like any other, and they serve those pairs' reading help too.

What this module does, for lib/wordspage.py (the build's task, the pair's state) and the reading help:
- plan(code, gloss): what the build gets first, each piece with its source, licence and its download, kept and peak
  sizes from the getters' measured tables.  It sends no request: a page that is only being looked at asks nobody.
- fetch(...): gets the missing pieces in order (the sentences first, the dictionary last), with the build's bar and
  Stop.  A piece that cannot be had (no network, too little disk for its peak) does not fail the build: it goes in
  `missing`, {piece id: why}, which wordpack.build records in meta `bridge`.
- behind(code, gloss): the pieces a pack was built without that are here now (wordpack.bridge_behind).
- uses(): for Settings -> Reading help's Remove: which practice packs here are built with each corpus or dictionary.
- check_line(meta): the pack card's one line when the pack's own check is over a limit (the brief's F2).
- corpus_note(code, gloss): what "Get the sentences" says under its button for such a pair.

A device builds nothing, so it never fetches any of this: the caller asks wordspage.device() first.
"""
import glob
import json
import os
import shutil
import sqlite3
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import languages                                               # noqa: E402

# WHERE EACH PIECE COMES FROM, said on the card before the press (each outside collection a pair has ticked adds its
# own name and licence, from lib/outside/collect.py)
TATOEBA = ("Tatoeba", "CC BY 2.0 FR")
WIKTIONARY = ("Wiktionary via kaikki.org", "CC BY-SA 4.0")

# AFTER A PIECE FAILED FOR WANT OF A NETWORK the next ones are not tried: an unreachable network answers nothing
# (offline is silence), and each try would wait out its own timeout.  They are missing for the same reason.
NO_NETWORK = "no network"


def size_text(n):
    """3431211190 -> "3.43 GB", 254841451 -> "255 MB": the brief's way of saying the English dictionary."""
    if n is None:
        return "size not known"
    if n >= 1e9:
        return "%.2f GB" % (n / 1e9)
    if n >= 1e6:
        return "%.0f MB" % (n / 1e6)
    return "%.0f kB" % max(n / 1e3, 1 if n else 0)


def _n(n):
    return "{:,}".format(int(n))


def needs(code, gloss):
    """Whether the pair is built with English's material: neither side is English."""
    try:
        L, G = languages.get_or_default(code), languages.get_or_default(gloss)
    except Exception:                                          # noqa: BLE001
        return False
    return L.code != "en" and G.code != "en" and L.key != G.key


def _pieces(code, gloss):
    import wordpack
    return wordpack.bridge_pieces(code, gloss)


def _name(p):
    if p["piece"] == "dictionary":
        return "the English dictionary"
    a, b = (languages.get_or_default(x) for x in p["pair"])
    return "%s–%s sentences" % (_lname(a), _lname(b))


def _lname(L):
    return getattr(L, "variety_name", "") or L.name


def _skip(p):
    """Why a half is not offered at all (a variety with too few English sentences: getcorpus.offered), or ""."""
    if p["piece"] != "sentences":
        return ""
    import getcorpus
    for key in p["pair"]:
        L = languages.get_or_default(key)
        if getattr(L, "variety", None):
            ok, n = getcorpus.offered(L.key, "en" if key == p["pair"][0] else p["pair"][0])
            if not ok:
                return ("Tatoeba has %s %s sentences translated into English, too few to fetch"
                        % (("only %d" % n) if n else "no", _lname(L)))
    return ""


def _plan_of(p):
    """The getter's own plan, probe=False: the measured tables only."""
    try:
        if p["piece"] == "dictionary":
            import getdict
            return getdict.plan("en", probe=False)
        import getcorpus
        return getcorpus.plan(p["pair"][0], p["pair"][1], probe=False)
    except BaseException:                                      # noqa: BLE001 -- a size is a courtesy, not a page
        return {}


def _credits(p, pl):
    if p["piece"] == "dictionary":
        return [{"name": WIKTIONARY[0], "licence": WIKTIONARY[1]}]
    out = [{"name": TATOEBA[0], "licence": TATOEBA[1]}]
    for c in (pl or {}).get("collections") or []:
        if c.get("ticked"):
            out.append({"name": c.get("name") or c.get("key"), "licence": c.get("licence") or ""})
    return out


def plan(code, gloss):
    """What a build of the pair gets first -> None for a pair with English on a side; else
    {"pieces": [{"id", "piece", "name", "path", "have", "skip", "credits": [{name, licence}], "download", "kept",
    "peak", "measured"}], "get": [the ids a build here fetches, in order], "skipped": {id: why},
    "download", "kept", "peak": the pieces to get together (None where one of them is not measured)}.
    `get` empty: everything is here, and the card says nothing extra."""
    if not needs(code, gloss):
        return None
    out = {"pieces": [], "get": [], "skipped": {}, "download": 0, "kept": 0, "peak": 0}
    room = 0                                                   # what the pieces fetched before it keep
    for p in _pieces(code, gloss):
        have = os.path.isfile(p["path"])
        skip = "" if have else _skip(p)
        row = {"id": p["id"], "piece": p["piece"], "name": _name(p), "path": p["path"], "have": have, "skip": skip,
               "credits": [], "download": None, "kept": None, "peak": None, "measured": False}
        if p["piece"] == "sentences":
            row["pair"] = list(p["pair"])
        if not have and not skip:
            pl = _plan_of(p)
            row.update(credits=_credits(p, pl), download=pl.get("download"), kept=pl.get("kept"),
                       peak=pl.get("disk_peak"), measured=bool(pl.get("measured")))
            out["get"].append(p["id"])
            for k in ("download", "kept"):
                out[k] = None if out[k] is None or row[k] is None else out[k] + row[k]
            out["peak"] = (None if out["peak"] is None or row["peak"] is None
                           else max(out["peak"], room + row["peak"]))
            room += row["kept"] or 0
        elif skip:
            out["skipped"][p["id"]] = skip
        out["pieces"].append(row)
    if not out["get"]:
        out["download"] = out["kept"] = out["peak"] = 0
    return out


def said(pl):
    """The card's words for a plan, before the press -> {"lines": [...], "button": "· 3.89 GB" or ""}; nothing at all
    when everything is here (and no half was skipped)."""
    if not pl or (not pl["get"] and not pl["skipped"]):
        return {"lines": [], "button": ""}
    lines = []
    if pl["get"]:
        lines.append("Neither language is English, so the build first gets English's material, which helps it find "
                     "each word's meaning:")
        for r in pl["pieces"]:
            if r["id"] not in pl["get"]:
                continue
            cr = "; ".join("%s, %s" % (c["name"], c["licence"]) if c["licence"] else c["name"]
                           for c in r["credits"])
            sz = ("%s to download, %s kept" % (size_text(r["download"]), size_text(r["kept"]))
                  if r["download"] is not None else "its size is not measured yet")
            lines.append("%s (%s): %s" % (r["name"][0].upper() + r["name"][1:], cr, sz))
    for r in pl["pieces"]:
        if r["id"] in pl["skipped"]:
            lines.append("Without %s: %s." % (r["name"], pl["skipped"][r["id"]]))
    button = ("· " + size_text(pl["download"])) if pl["get"] and pl["download"] else ""
    return {"lines": lines, "button": button}


def corpus_note(code, gloss):
    """Under "Get the sentences" for a pair without English: the build will also get English's material."""
    pl = plan(code, gloss)
    if not pl or not pl["get"]:
        return ""
    names = [r["name"] for r in pl["pieces"] if r["id"] in pl["get"]]
    names = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    return ("Building the practice pack will also get English's material: %s%s."
            % (names, (", %s to download" % size_text(pl["download"])) if pl["download"] else ""))


def _free(path):
    d = os.path.dirname(path)
    while d and not os.path.isdir(d):
        d = os.path.dirname(d)
    try:
        return shutil.disk_usage(d or "/").free
    except OSError:
        return None


def _why(e):
    """A getter's failure in the learner's words, for `missing`."""
    s = str(e or "")
    if "could not download" in s or "timed out" in s or "Name or service" in s or "refused" in s:
        return NO_NETWORK
    return "it could not be fetched"


def fetch(code, gloss, say=print, progress=None, cancel=None, hold=None, free=None, getters=None):
    """Before the build (lib/wordspage.py `_build_work`, first of all): get each missing piece of English's material,
    the sentences first, the dictionary last.  -> {"fetched": [ids], "missing": {id: why}} (`missing` goes to
    wordpack.build).  A Stop (download.Cancelled) is the build's Stop and goes up.  `hold(left)` is the build's wait
    for Wi-Fi (a resumed build), `free(path)` the room left (tests), `getters` {"sentences": f(a, b, ...),
    "dictionary": f(...)} in place of getcorpus.build and getdict.build (tests)."""
    import download
    out = {"fetched": [], "missing": {}}
    pl = plan(code, gloss)
    if not pl:
        return out
    out["missing"].update(pl["skipped"])
    free = free or _free
    getters = getters or {}
    todo = [r for r in pl["pieces"] if r["id"] in pl["get"]]
    offline = False
    for i, r in enumerate(todo, 1):
        if offline:
            out["missing"][r["id"]] = NO_NETWORK
            continue
        room = free(r["path"])
        if r["peak"] and room is not None and room < r["peak"]:
            out["missing"][r["id"]] = "too little disk: %s needed" % size_text(r["peak"])
            say("Without %s: too little disk (%s needed, %s free)"
                % (r["name"], size_text(r["peak"]), size_text(room)))
            continue
        if hold:
            hold(r["download"] or 0)
        say("Getting English's material, %d of %d: %s (%s)" % (i, len(todo), r["name"], size_text(r["download"])))
        try:
            if r["piece"] == "dictionary":
                get = getters.get("dictionary")
                if get is None:
                    import getdict
                    get = getdict.build
                get("en", say=lambda *_a: None, progress=progress, cancel=cancel)
            else:
                get = getters.get("sentences")
                if get is None:
                    import getcorpus
                    get = getcorpus.build
                # collections=None: the ones that pair has ticked, as "Get the sentences" takes them
                get(r["pair"][0], r["pair"][1], say=lambda *_a: None, progress=progress, cancel=cancel)
        except download.Cancelled:
            raise
        except (SystemExit, Exception) as e:                   # noqa: BLE001 -- the pack is built without it
            why = _why(e)
            out["missing"][r["id"]] = why
            offline = why == NO_NETWORK
            say("Without %s: %s" % (r["name"], why))
            continue
        if os.path.isfile(r["path"]):
            out["fetched"].append(r["id"])
        else:
            out["missing"][r["id"]] = "it could not be fetched"
    return out


def _meta(path):
    try:
        c = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    except sqlite3.Error:
        return {}
    try:
        return dict(c.execute("SELECT key, value FROM meta").fetchall())
    except sqlite3.Error:
        return {}
    finally:
        c.close()


def pack_meta(code, gloss):
    import wordpack
    path = wordpack.path_for(code, gloss)
    return _meta(path) if os.path.isfile(path) else {}


def behind(code, gloss, meta=None):
    """The pieces the pack was built without that are here now: the pack is behind, and "Build it again" brings
    them in.  A piece fetched again does not count (wordpack.bridge_behind)."""
    import wordpack
    meta = pack_meta(code, gloss) if meta is None else meta
    return wordpack.bridge_behind(meta) if meta else []


def bridge_of(meta):
    try:
        got = json.loads((meta or {}).get("bridge") or "{}")
    except (TypeError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def _packs_here():
    """(code, gloss) of every practice pack on this computer."""
    import wordpack
    out = []
    for path in sorted(glob.glob(os.path.join(wordpack.CORPUS_DIR, "*.words.db"))):
        name = os.path.basename(path)[:-len(".words.db")]
        code, _, gloss = name.rpartition("-")
        if code and gloss and languages.get(code) and languages.get(gloss):
            out.append((code, gloss))
    return out


def pair_said(code, gloss):
    L, G = languages.get_or_default(code), languages.get_or_default(gloss)
    return "%s glossed in %s" % (_lname(L), G.name)


def uses():
    """For Settings -> Reading help's Remove: {"corpus:fa-en" | "dict:en": [the practice packs here built with it,
    "Persian glossed in Italian", ...]}.  Every pack without English is counted, whether or not its last build had the
    piece: its next build fetches it again."""
    out = {}
    for code, gloss in _packs_here():
        for p in _pieces(code, gloss):
            row = ("dict:en" if p["piece"] == "dictionary" else "corpus:%s-%s" % tuple(p["pair"]))
            out.setdefault(row, []).append(pair_said(code, gloss))
    return out


def remove_note(kind, key, used=None):
    """The sentence a Remove adds: which practice packs use it, and that their next build gets it again."""
    used = (uses() if used is None else used).get("%s:%s" % (kind, key)) or []
    if not used:
        return ""
    return ("The practice pack%s of %s %s built with it; %s next build gets it again."
            % ("s" if len(used) > 1 else "", " and ".join(used) if len(used) < 3
               else ", ".join(used[:-1]) + " and " + used[-1],
               "are" if len(used) > 1 else "is", "their" if len(used) > 1 else "its"))


# ------------------------------------------------------------ F2: the pack card's line from the pack's own check

def check_of(meta):
    try:
        got = json.loads((meta or {}).get("check") or "{}")
    except (TypeError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def check_line(meta):
    """The pack card's one line when the pack's check (meta `check`) is over a limit -> {"line", "action"} or None.
    The numbers in plain words ("509 of 875 meanings are words like "non" or "il""), and an action only where there
    is one: a piece of English's material the pack was built without ("Build it again once online", "...once there
    is room", or "Build it again" when the piece is here now).  With nothing to do, the numbers alone."""
    ck = check_of(meta)
    over = ck.get("over") or []
    if not over:
        return None
    parts = []
    if "meanings" in over:
        m = ck.get("meanings") or {}
        ex = [x for x in (m.get("examples") or []) if x][:2]
        parts.append("%s of %s meanings are %s" % (
            _n(m.get("function") or 0), _n(m.get("words") or 0),
            ("words like " + " or ".join('"%s"' % x for x in ex)) if ex else "function words"))
    if "helps" in over:
        h = ck.get("helps") or {}
        parts.append("%s of %s helps show a meaning their sentence does not give" % (
            _n(h.get("unsaid") or 0), _n(h.get("helps") or 0)))
    if not parts:
        return None
    line, action = "; ".join(parts), None
    bridge = bridge_of(meta)
    # a half never offered (a variety Tatoeba has too few English sentences of) has no action: building again would
    # not bring it
    gone = [(k, str(v.get("missing"))) for k, v in sorted(bridge.items())
            if isinstance(v, dict) and v.get("missing") and not str(v.get("missing")).startswith("Tatoeba has")]
    if gone:
        here = set(behind(meta.get("lang") or "", meta.get("gloss") or "", meta)) if meta.get("lang") else set()
        sent = [k for k, _w in gone if k.startswith("sentences:")]
        what = ("English's sentences" if len(sent) == len(gone)
                else "the English dictionary" if not sent else "English's sentences and dictionary")
        whys = {w for _k, w in gone}
        when = ("" if all(k in here for k, _w in gone)
                else " once online" if whys == {NO_NETWORK}
                else " once there is room" if all(w.startswith("too little disk") for w in whys) else "")
        line += "; it was built without %s: Build it again%s" % (what, when)
        action = "rebuild"
    return {"line": line, "action": action}
