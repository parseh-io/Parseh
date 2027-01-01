#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The Words door's pages and routes (a0.8.0, docs/words.md "The door's pages").

    /words/                         the door: which language, glossed in which, and what each pair has due
    /words/<pair>/                  one pair: its corpus and pack, levels, topics, placement, settings, + Add a word
    /words/<pair>/study             studying: today's reviews, then the words added by hand, then new words
    /words/<pair>/word/<file>       a word's page: its senses, its schedule, its sentences and their origin
    GET  /words/api/state|overview|pairs|word|decks|build      reads
    POST /words/api/next|another|judge|answer|add|add-confirm|bring-forward|form1|block|keep|settings|placement|
                    placement-done|build                 the door's own writes
    GET  /words/api/cram-plan|cram   POST /words/api/cram-next|cram-answer   Cram… (a0.8.5): reads only, no write path
    GET  /words/api/choices          what to study: every topic against every level, counted (a0.8.5, point 5)
    GET  /words/api/entries?key&card&asked   "In the dictionary" for a word (a0.8.5): asked by the page after the answer only

`<pair>` is wordstore.pair_name: `it-en`, `ar.egy-en`.  `<file>` is a schedule
file's name without `.json` (wordstore.file_of), so a key with a bar or a
Persian word stays one path segment.

WHAT LIVES WHERE.  Everything the door KNOWS is lib/wordstore.py (schedules,
counts, adding, blocking, placement) and lib/wordgen.py (an exercise and its
judging); nothing here decides anything they decide.  This module draws the
pages, turns a request into one of their calls and back, renders an exercise
with the studio's own renderer (decks.render_item), copies a kept exercise into
an ordinary deck, and runs the pack's build as a task of lib/tasks.py so that
it is shown, survives a restart and, in the app mode, gives way to the pages.

WHO MAY.  As the Exercises door: every device that has been let in studies and
writes its answers (serve.py's gate answers every other one before a route is
reached).  Getting a corpus is the reading help's own route and setting
(/lookup/api/getcorpus, "reading.get"); the pack is built from it on the same
terms, so the build asks the same setting.

TWO LAYOUTS.  The door, a pair and a word's page are the toolbox's own pages
(lib/parseh.js: the mode, the theme, the app bar), one column under the bar
that serves the computer and a finger alike (lib/words.css).  The study page is
the studio's, as a deck's study page is, because the exercise is the studio's
and so are its styles (app.css) and its binding (app.js bindExercises).
"""
import html
import json
import os
import re
import sys
import sqlite3
import threading
import time
import traceback
import unicodedata
import urllib.parse

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (HERE, os.path.join(ROOT, "markdown", "app"), os.path.join(ROOT, "markdown", "exlex")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import jobplace                                                     # noqa: E402
import languages                                              # noqa: E402
import wordgen                                                # noqa: E402
import wordpack                                               # noqa: E402
import wordstore                                              # noqa: E402

BASE = "/words"
APP = "Parseh"
TASK_KIND = "wordpack"              # the resume kind of a pack's build (lib/tasks.py, lib/tasklist.js)

# a pair as an address: a language's key (a variety has a dot) and a gloss code
PAIR_RE = re.compile(r"^([a-z]{2,3}(?:\.[a-z0-9]{2,8})?)-([a-z]{2,3})$")
PAGE_RE = re.compile(r"^/words/([a-z]{2,3}(?:\.[a-z0-9]{2,8})?-[a-z]{2,3})(/.*)?$")
FILE_RE = re.compile(r"^[A-Za-z0-9%._-]{1,600}$")
PICTURE_RE = re.compile(r"^images/arasaac-([0-9]{1,7})\.png$")

# What a gloss other than English loses: the dictionary is Wiktionary's English
# edition, so its senses and its example sentences name words in English.  Topics
# are not lost: WordNet's come through the dictionary's English meanings and
# Wiktionary's labels and ARASAAC's categories name no gloss at all.  Said on the
# pair's page rather than discovered.
NOT_ENGLISH = ("Glossed in %s, the door has no dictionary-led senses and no Wiktionary examples: the "
               "dictionary names its meanings in English. Sentences, levels, topics, pictograms and your "
               "own words work the same.")
# ... unless Wiktionary's translation tables gave the pack its meanings in that language (an English word
# glossed in Italian: the English entries' tables name Italian words, sense by sense; lane T, C10)
NOT_ENGLISH_TABLES = ("Glossed in %s, the door takes the meanings from Wiktionary's translation tables, sense by "
                      "sense, and has no Wiktionary examples: the dictionary's own examples are explained in "
                      "English. Sentences, levels, topics, pictograms and your own words work the same.")

TOPIC_SOURCES = (("wiktionary", "Wiktionary's labels"), ("wordnet", "WordNet"), ("arasaac", "ARASAAC"))


def helps(has, code="", lengths=None):
    """What the pack has, in words, for the pair's page: `has` is the pack's meta (wordpack).

    A pack built since the a0.8.0 review counts what it USED (`used`: sentences kept by source,
    `topics_by`: words with a topic of each source); an older one says only what was installed,
    and is read as before."""
    if not isinstance(has, dict):
        return []
    used = has.get("used") if isinstance(has.get("used"), dict) else None
    tb = has.get("topics_by") if isinstance(has.get("topics_by"), dict) else None
    out = []
    if has.get("numbers"):
        out.append("Tatoeba's sentence numbers and authors")
    if (used.get("examples") if used is not None else has.get("examples")):
        out.append("Wiktionary's example sentences")
    sb = has.get("senses_by")
    if sb == "dictionary+corpus":
        out.append("senses split by translation with the dictionary's help")
    elif sb == "tables+corpus":
        out.append("senses split by translation with Wiktionary's translation tables (%d words glossed "
                   "by them)" % (has.get("table_glosses") or 0))
    elif sb:
        out.append("senses split by translation from the sentences alone (%s)"
                   % ("no dictionary of the language is installed" if has.get("dictionary") is False
                      else "the dictionary names its meanings in another language"))
    # THE WORDS THE WRITTEN ENTRIES BROUGHT (a0.8.7; the owner: "this should also increase the number of words in the deck
    # no?"): how many, counted by the build (meta has.written.units, by kind)
    w = has.get("written")
    units = w.get("units") if isinstance(w, dict) else None
    n = sum(int(x or 0) for x in units.values()) if isinstance(units, dict) else 0
    if n:
        out.append("%s from the written entries (an AI model's, checked by another)"
                   % ("1 word or expression" if n == 1 else "{:,} words and expressions".format(n)))
    if tb is not None:
        named = [said for key, said in TOPIC_SOURCES if tb.get(key)]
        if named:
            out.append("topics from %s" % (" and ".join(named) if len(named) < 3
                                          else "%s and %s" % (", ".join(named[:-1]), named[-1])))
        if tb.get("shelf"):
            out.append("your books and videos as topics")
    elif has.get("topics"):
        out.append("topics")
    if has.get("translation_tables") == "confirm" and has.get("table_confirmed"):
        out.append("%d translations confirmed by the English dictionary's translation tables"
                   % has["table_confirmed"])
    if has.get("pictograms"):
        out.append("ARASAAC's pictograms%s" % (
            " (through the words' English meanings)" if has["pictograms"] == "en" and code != "en"
            else " (the language's own list, and the English one for %d more words through their English "
                 "meanings)" % has["pictograms_through_en"]
            if has.get("pictograms_through_en") else ""))
    if has.get("frequency_list"):
        # its content is CC BY-SA 4.0: the pack's ranks are made from it, so it is credited where the pack's
        # sources are named
        out.append("word ranks from Hermit Dave's FrequencyWords (OpenSubtitles 2018, CC BY-SA 4.0)")
    if (used.get("pivots") if used is not None else has.get("pivots")):
        out.append("sentences through a third language")
    if (used.get("chunks") if used is not None else has.get("chunks")):
        out.append("your own glossed chunks")
    if used is not None and used.get("solo"):
        # the improvements' 5.3: the source named, and how many words it helps
        n = has.get("solo_words") or 0
        out.append("sentences with no translation, shown with the dictionary's meaning%s"
                   % (" (%d word%s had too few translated ones)" % (n, "" if n == 1 else "s") if n else ""))
    # the sentence lengths the pack chose (wordpack.lengths_from), in the corpus's own words: a
    # Japanese or Chinese sentence is counted in the pieces it was cut into
    if isinstance(lengths, dict) and lengths.get("min"):
        unit = "words" if languages.get_or_default(code).spaced else "pieces"
        said = "sentences of %d to %d %s (%d%s when a word has few)" % (
            lengths["min"], lengths["max"], unit, lengths["short"],
            "" if lengths["short"] == lengths["min"] - 1 else " to %d" % (lengths["min"] - 1))
        out.append(said + (", the lengths this pair's sentences have" if lengths.get("by") == "corpus"
                           else ", Italian's: too few sentences to measure their own"))
    if has.get("helped"):
        out.append("a harder word in %d sentences, its meaning shown on a tap" % has["helped"])
    colls = has.get("collections")
    if isinstance(colls, dict) and colls:
        # THE COLLECTIONS FROM OUTSIDE TATOEBA (6.8): each named, with the sentences the pack keeps from it and
        # the words that reached three sentences because of it
        said = []
        for key, d in sorted(colls.items(), key=lambda kv: -int((kv[1] or {}).get("sentences") or 0)):
            d = d if isinstance(d, dict) else {}
            name = wordgen.COLLECTIONS.get(key) or key.replace("_", " ")
            said.append("%s %d%s" % (name, int(d.get("sentences") or 0),
                                    " (%d word%s reached three because of it)" % (
                                        d["reached"], "" if d["reached"] == 1 else "s") if d.get("reached") else ""))
        out.append("sentences from other collections: " + ", ".join(said))
    return out


class PageError(ValueError):
    """A request this module refuses, in plain words; `status` is the HTTP answer."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def esc(s):
    return html.escape("" if s is None else str(s), quote=True)


# ---------------------------------------------------------------- pairs

def lang_view(L):
    return {"code": L.code, "key": L.key, "name": L.name, "native": L.native, "dir": L.dir}


def parse_pair(name):
    """(code, gloss) of `it-en`, or PageError: a language that is not here, or a pair of one language.
    The message is said to the learner on the door's chooser (`refusal`), so it is in their words."""
    why = refusal(name)
    if why:
        raise PageError(why, 404)
    m = PAIR_RE.match(name)
    return m.group(1), m.group(2)


def pair_of(q):
    """(code, gloss) from a request's `code` and `gloss` (a body or a query)."""
    code = str(q.get("code") or "").strip()
    gloss = str(q.get("gloss") or "").strip()
    if not code or not gloss:
        raise PageError("which pair? code and gloss are needed")
    return parse_pair("%s-%s" % (code, gloss))


def pair_url(code, gloss, rest=""):
    return "%s/%s/%s" % (BASE, wordstore.pair_name(code, gloss), rest)


# ---------------------------------------------------------------- choosing the pair (a0.8.1, workstream 8)
#
# THE PAIR IS TWO LANGUAGES, NEVER ONE TWICE.  The owner entered the door as English glossed in English and could
# leave only by writing an address by hand: an English book glossed in English made the door's row for English
# point at /words/en-en/, that address answered a bare "not found" with nothing to choose, and /words/ sent the
# stored language straight back to it.  So a pair that cannot be is refused WHERE IT IS READ (an address, the
# door's own default, a folder on disk, a sync: syncunits.word_pair_ok) and the refusal is the door's chooser with
# a line saying why -- never a page with no way out.  Nothing is stored of a refused pair.

def refusal(name):
    """Why `name` (`it-en`, `ar.egy-en`) cannot be a pair, in the learner's words, or None when it can."""
    m = PAIR_RE.match(name or "")
    if not m:
        return "“%s” is not a pair of languages." % (name or "")
    code, gloss = m.group(1), m.group(2)
    for c in (code, gloss):
        try:
            languages.get(c)
        except KeyError:
            return ("This Parseh has no language with the code “%s” (it may have been removed): "
                    "choose the pair again." % c)
    L, G = languages.get(code), languages.get(gloss)
    if L.code == G.code:
        return ("%s cannot be learned with its meanings shown in %s: choose another language for the meanings."
                % (L.name, G.name))
    if wordstore.pair_name(code, gloss) != name:
        return "“%s” is not a pair of languages." % name
    return None


def first_gloss(code, books=None, studied=()):
    """The language the door shows `code`'s meanings in first: what its books and videos are glossed in, unless
    that is the language itself (a monolingual reader: an English book glossed in English); else the first pair of
    it already studied here; else English (Italian for English).  Never `code` itself."""
    L = languages.get(code)
    for g in [books] + [name.rpartition("-")[2] for name in studied]:
        if g and g != L.code and g in languages.LANGS:
            return g
    return "en" if L.code != "en" else "it"


# what each state is called on the chooser (words.js CHOOSE_SAID draws them)
PAIR_STATES = ("pack", "old", "build", "get", "offered", "computer", "none")


def gloss_state(code, gloss, on_device=None):
    """What the pair (code, gloss) is here, for the chooser -> {"state", "say"}: "pack" (a practice pack is here),
    "old" (one of an older version), "build" (the sentences are here: one can be built), "get" (the sentences can
    be fetched first), "offered" (a paired computer offers it), "computer" (a device: a pack is made on
    a computer), "none" (no sentences exist for it: a dialect glossed in anything but English)."""
    import corpus
    import wordjobs
    dev = device() if on_device is None else on_device
    try:
        ps = wordjobs.pack_state(code, gloss).get("state")
    except Exception:                                          # noqa: BLE001 -- a state is a courtesy
        ps = "missing"
    if ps == "behind":                                         # the phase-2 review's A 4: said wherever the pack is
        return {"state": "pack", "say": "a pack is here, out of date" + ("" if dev else ": build it again")}
    if ps in ("current", "behind"):
        return {"state": "pack", "say": "a pack is here"}
    if dev:
        try:
            import syncpacks
            offers = syncpacks.offers(code, gloss)
        except Exception:                                      # noqa: BLE001
            offers = []
        if offers:
            return {"state": "offered", "say": "a pack on %s" % offers[0]["name"]}
        return {"state": "computer", "say": "a pack comes from a computer"}
    if ps == "old format":
        return {"state": "old", "say": "an older pack: build it again"}
    # A COMPUTER, TOO, MAY TAKE A PAIRED COMPUTER'S PACK (a0.8.2): said before "build" or "get", being the quickest
    try:
        import syncpacks
        offers = syncpacks.offers(code, gloss)
    except Exception:                                          # noqa: BLE001
        offers = []
    if offers:
        return {"state": "offered", "say": "a pack on %s" % offers[0]["name"]}
    if corpus.available(code, gloss):
        return {"state": "build", "say": "sentences here, a pack to build"}
    if "." in code:
        import getcorpus
        if not getcorpus.offered(code, gloss)[0]:
            return {"state": "none", "say": "too few sentences exist"}
    return {"state": "get", "say": "sentences to fetch first"}


def pair_choices(code):
    """GET /words/api/pairs?code=fa: every language `code`'s meanings can be shown in -- never `code` itself --
    each with its state (gloss_state), in the registry's order."""
    try:
        L = languages.get(code)
    except KeyError:
        raise PageError(refusal("%s-en" % code) or "no such language", 404)
    dev = device()
    out = []
    for G in languages.LANGS.values():
        if G.code == L.code:
            continue
        out.append(dict(lang_view(G), **gloss_state(L.key, G.code, dev)))
    return {"ok": True, "lang": lang_view(L), "glosses": out}


def _corpus():
    import corpus
    return corpus


def corpus_state(code, gloss):
    c = _corpus()
    if not c.available(code, gloss):
        return {"installed": False}
    meta = c.about(code, gloss) or {}
    try:
        size = os.path.getsize(c.path_for(code, gloss))
    except OSError:
        size = 0
    # AN OLDER FORMAT (corpus.DB_FORMAT): it keeps working, and has no sentences with no translation; the
    # pair's page offers to get the sentences again, its size said first (the improvements' 7.4)
    fmt = c.format_of(code, gloss)
    # THE COLLECTIONS FROM OUTSIDE TATOEBA it holds, and those it could not have (6.8): named on the pair's page,
    # with the sentences each gives; one that failed is said with its reason, and the page offers to get the
    # sentences again
    try:
        state = json.loads(meta.get("outside") or "{}")
    except ValueError:
        state = {}
    held = {d["key"]: d for d in c.collections(code, gloss) if d.get("key") != "tatoeba"}
    state = state if isinstance(state, dict) else {}
    # ONE NO LONGER OFFERED (a collection Words dropped): its collections changed, the page offers to get the
    # sentences again, and names it nowhere
    import getcorpus
    gone = set(getcorpus.no_longer_offered(code, gloss, set(state) | set(held)))
    colls = []
    for key, st in sorted((k, v) for k, v in state.items() if k not in gone):
        st = st if isinstance(st, dict) else {}
        d = held.get(key, {})
        colls.append({"key": key, "name": st.get("name") or d.get("name") or key, "state": st.get("state", ""),
                      "why": st.get("why", ""), "sentences": d.get("sentences", st.get("sentences", 0)),
                      "licence": d.get("licence", ""), "kind": d.get("kind", "")})
    # A COLLECTION NEW SINCE THEY WERE FETCHED, OR ONE FETCHED BY AN OLDER PARSEH (a0.8.5, the new-collections
    # brief A and B): named in the collections note, which offers to get the sentences again with it ticked
    try:
        news = getcorpus.outside_news(code, gloss)
    except Exception:                                          # noqa: BLE001 -- a courtesy, never a fault
        news = {"new": [], "older": []}
    return {"installed": True, "pairs": meta.get("pairs", ""), "built": meta.get("built", ""), "size": size,
            "licence": meta.get("licence", ""), "source": meta.get("source", ""),
            "format": fmt, "old": bool(fmt and fmt < c.DB_FORMAT), "solo": meta.get("solo", ""),
            "collections": colls, "changed": bool(gone),
            "new": news.get("new") or [], "older": news.get("older") or [], "cut_older": c.cut_older(code, gloss)}


def pack_state(code, gloss, corpus_built=""):
    """The pack as the pair's page says it: wordjobs.pack_state ({"state": "missing" | "old format"
    | "current" | "behind", "why", "built", "size", "words", "fetched_from", "fetched_at",
    "corpus"}) and what it holds ("has": the helps in words, "bands").

    One judge of a pack's state for the page, the device's job and the store.  A pack built
    here is behind when the sentences or the dictionary were fetched again after it, or when
    it was built by older rules (wordpack.PACK_RULES); a pack fetched from another computer
    is behind when that computer offers a newer one (action "sync"), or, when it offers none
    and the pack was built by older rules, it is behind all the same (a0.8.3): on a computer
    it can be built again here (action "build"), on a device the computer that made it must
    assemble it again (action "maker", which the page says in a plain sentence, no button).
    `corpus_built` is kept for callers of the older signature and not read."""
    import sqlite3
    import wordjobs
    out = wordjobs.pack_state(code, gloss)
    out["has"], out["bands"] = [], []
    if out["state"] in ("current", "behind"):
        try:
            c = sqlite3.connect("file:%s?mode=ro" % wordpack.path_for(code, gloss), uri=True)
            try:
                meta = {k: v for k, v in c.execute("SELECT key, value FROM meta")}
            finally:
                c.close()
        except sqlite3.Error:
            meta = {}
        try:
            has = json.loads(meta.get("has") or "{}")
        except ValueError:
            has = {}
        try:
            lengths = json.loads(meta.get("lengths") or "null")
        except ValueError:
            lengths = None
        out["has"] = helps(has, code, lengths)
        out["pictograms"] = bool(isinstance(has, dict) and has.get("pictograms"))
        out["table_senses"] = bool(isinstance(has, dict) and has.get("translation_tables") == "senses")
        # whose ranks the levels are cut from: a frequency list's, or the sentences' own count (lane I)
        out["ranked_by_list"] = bool(isinstance(has, dict) and has.get("frequency_list"))
        # a list the build read and left unused, and the share of the sentences' commonest words it held
        out["list_cover"] = has.get("frequency_list_cover") if isinstance(has, dict) else None
        try:
            out["bands"] = json.loads(meta.get("bands") or "[]")
        except ValueError:
            out["bands"] = []
        out["core"] = core_summary(meta.get("core"))
        # A PAIR WITHOUT ENGLISH (a0.8.4, the Words alignment brief's A6): a piece of English's material the pack was
        # built without that is on this computer now makes it behind (lib/wordbridge.py; a piece fetched again does
        # not).  A pack that came from another computer, or one on a device, is that computer's to build.
        import wordbridge
        if out["state"] == "current" and not out.get("fetched_from") and not device():
            got = wordbridge.behind(code, gloss, meta)
            if got:
                what = wordbridge.what(got)
                one = len(got) == 1 and got[0].startswith("dictionary:")
                out.update(state="behind", action="build",
                           why="it was built without %s, which %s on this computer now" % (
                               what, "is" if one else "are"))
        # THE PACK'S OWN CHECK (a0.8.4, F2): its one line when a measure is over its limit; the action is a
        # computer's only (a device builds nothing)
        cl = wordbridge.check_line(meta)
        if cl:
            # its numbers apart: the card says the build's story once, in a missed piece's line or the behind line
            # when it draws one, and the check then gives its numbers alone
            cl["numbers"] = cl["line"].split("; it was built without")[0]
        if cl and device():
            cl = {"line": cl["numbers"], "numbers": cl["numbers"], "action": None}
        out["check"] = cl
    out["few_sentences"] = few_sentences(out["bands"])
    return out


# A PAIR WITH FEW SENTENCES (a0.8.0, after the second evaluation, workstream 4): the pair's page says so when fewer
# than FEW_SENTENCES_LINE of the words of levels 1 to 3 have three sentences or more -- the evaluation's own line.
# Not getfreq.thin, which is another thing (a pair whose sentences tie most ranks, so a dictionary is offered).
FEW_SENTENCES_LINE = 0.95
FEW_SENTENCES_LEVELS = (1, 2, 3)


def few_sentences(bands):
    """{"words", "usable", "levels"} when fewer than FEW_SENTENCES_LINE of the words of levels 1-3 have three
    sentences or more (the pack's meta `bands`: per level "words" and "usable"), else None; None for a pack
    whose meta has no bands, or no word in those levels."""
    words = usable = 0
    for b in bands or ():
        try:
            if int(b.get("level")) not in FEW_SENTENCES_LEVELS:
                continue
            words += int(b.get("words") or 0)
            usable += int(b.get("usable") or 0)
        except (AttributeError, TypeError, ValueError):
            continue
    if not words or usable >= FEW_SENTENCES_LINE * words:
        return None
    return {"words": words, "usable": usable, "levels": [FEW_SENTENCES_LEVELS[0], FEW_SENTENCES_LEVELS[-1]]}


CORE_SAID = {"deeper": "later", "another meaning": "with another meaning", "left out": "left out",
             "seeded": "taught as a word card", "no word": "no word"}


def core_summary(raw):
    """The basic-concept check of a pack (wordpack.core_check, C8) for the pair's page: None for a
    pack built without it, else {"list", "licence", "levels", "concepts", "covered", "seeded", "moved",
    "missing": [{"concept", "word", "level", "status", "said"}]}; "moved" counts the words moved up to
    level 2 for their concept (wordpack.core_moves, 7.2), None for a pack built before."""
    try:
        core = json.loads(raw) if raw else None
    except ValueError:
        return None
    if not isinstance(core, dict):
        return None
    out = {k: core.get(k) for k in ("list", "source", "licence", "levels", "concepts", "covered", "seeded",
                                    "moved")}
    out["missing"] = [dict({k: m.get(k) for k in ("concept", "word", "level", "status")},
                           said=CORE_SAID.get(m.get("status"), m.get("status") or ""))
                      for m in core.get("missing") or () if isinstance(m, dict)]
    return out


def studyable(ps):
    """Whether the store can study from the pack (an old format it will not open)."""
    return ps.get("state") in ("current", "behind")


def device():
    """True on a device (the app mode): it never builds a pack; its packs come from a paired computer
    (lib/syncpacks.py).  A phone's browser on a computer's Parseh is the computer."""
    import syncpacks
    return syncpacks.is_device()


def pack_offers(code, gloss):
    """What a pair's page offers (a device's since a0.8.0, a computer's too since a0.8.2) (the brief's 6.1 and 6.2): {"offers": the paired computers that have this
    pair's pack, with its size (syncpacks.offers), "free": the room left where packs go, "held": why the last sync
    did not bring a newer pack, or None, "getting": a tap's fetch of it, running}."""
    import lookuppage
    import syncpacks
    try:
        free = lookuppage.disk_free(wordpack.CORPUS_DIR)
    except OSError:
        free = None
    return {"offers": syncpacks.offers(code, gloss), "free": free, "held": syncpacks.held(code, gloss)}


def partners_here():
    """A device's paired computers, [{"id", "name"}] (none on a computer): with none, the pair's page offers to pair
    one; with one that offered no pack, it says what to do there (the UI review's decision 3)."""
    if not device():
        return []
    try:
        import syncpeer
        return [{"id": p["id"], "name": p.get("name") or p["id"][:8]} for p in syncpeer.partners()
                if isinstance(p, dict) and p.get("id") and not p.get("removed_you")]
    except Exception:                                          # noqa: BLE001 -- no transport: no partner
        return []


REACH_WAIT = 4.0          # seconds a paired computer has to answer the pair's page; a silent one answers nothing


def reach(code, gloss, wait=REACH_WAIT):
    """Which of a device's paired computers answer just now -> {"partners": [{"id", "name", "answers"}]}: asked by the
    pair's page AFTER it is drawn, every computer at once, each given `wait` seconds (offline is silence: a computer
    stopped or out of reach answers nothing, and the page must not wait on it to open)."""
    import concurrent.futures
    import syncpeer
    parts = partners_here()

    def ask(p):
        try:
            syncpeer.hello(p["id"], timeout=wait)
            return True
        except Exception:                                      # noqa: BLE001 -- no answer, a refusal, a fault
            return False
    if not parts:
        return {"partners": []}
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(parts))) as ex:
        said = list(ex.map(ask, parts))
    return {"partners": [dict(p, answers=a) for p, a in zip(parts, said)]}


def pictures_for_pack(ps):
    """What "Get the pictures for Words" fetches, for a pack that names pictograms whose pictures are not all here
    -> {"ids": every one the packs name, "missing": those not here, "plan": the download of the missing ones}, else
    None (the UI review's finding 5).  a0.8.5 (the new-collections brief D1): a pack built again with more sentences
    names pictures that a "Pictures for Words only" install lacks; they are offered, counted, as all of them are
    where none is here (the job fetches only what is missing: getarasaac.get_pictures)."""
    if not ps.get("pictograms"):
        return None
    try:
        import arasaacsearch
        import download
        import getarasaac
        import wordjobs
        ids = wordjobs.words_pictogram_ids()
        missing = [i for i in ids if i not in arasaacsearch.pictured()]
        if not missing:
            return None
        res = getarasaac.manifest().get("resolution") or getarasaac.DEFAULT_RESOLUTION
        mean = getarasaac.MEASURED["png"][res]
        plan = download.plan(download=len(missing) * mean, measured=True, kept=len(missing) * mean)
    except Exception:                                          # noqa: BLE001 -- a size is a courtesy
        return None
    return {"ids": len(ids), "missing": len(missing), "plan": plan}


def can_build():
    """A pack is assembled on a computer only: never on a device, whatever it holds."""
    return callable(getattr(wordpack, "build", None)) and not device()


def pictograms_here():
    try:
        import arasaacsearch
        return bool(arasaacsearch.pictured())
    except Exception:                                          # noqa: BLE001 -- a help, never a fault
        return False


def state(code, gloss, now=None, where=None):
    """Everything the pair's page draws, in one answer."""
    L, G = languages.get(code), languages.get(gloss)
    at = time.time()                    # before anything is read: a download that ended after it is news to the page
    cs = corpus_state(code, gloss)
    ps = pack_state(code, gloss)
    out = {"ok": True, "at": at, "pair": wordstore.pair_name(code, gloss), "code": L.key, "gloss": G.code,
           "lang": lang_view(L), "gloss_lang": lang_view(G), "corpus": cs, "pack": ps,
           "can_build": can_build(), "build": build_task(code, gloss), "device": device(),
           "not_english": "" if G.code == "en" else (
               NOT_ENGLISH_TABLES if ps.get("table_senses") else NOT_ENGLISH) % G.name,
           "pictograms": pictograms_here(),
           "settings": _public_settings(wordstore.settings(code, gloss)),
           "types": types_view(code, gloss),
           "recall_reach": wordstore.recall_reach(code, gloss),
           "counts": wordstore.hub_counts(code, gloss, now)}
    if studyable(ps):
        lv = wordstore.levels(code, gloss, now)
        tp = wordstore.topics(code, gloss, now)
        out["levels"] = lv.get("levels") or []
        out["topics"] = tp.get("topics") or []
        out["topics_hidden"] = tp.get("hidden") or 0
        out["topic_min"] = tp.get("min_words") or wordstore.TOPIC_MIN
        out["review"] = review_view(code, gloss)
    out["placement"] = wordstore.placement_rank(code, gloss) or None   # as this device counts it (a0.8.4)
    out.update(level_sources(code, gloss, studyable(ps)))
    # what only serves a build is not said on a device (its sentences serve the reading help alone)
    out["pack_plan"] = pack_plan(code, gloss) if cs.get("installed") and not out["device"] else None
    out["dict_plan"] = dict_plan(code, gloss) if cs.get("installed") and not out["device"] else None
    # A0.8.5: the language's lists of sounds (lib/soundlist.py), which the next build reads its gaps with and keeps in
    # the pack: the same row as Settings -> Reading help, offered here before a build, the same doors
    try:
        import lookuppage
        out["sound_lists"] = [] if out["device"] else lookuppage.sound_lists(languages.get_or_default(code).code)
    except Exception:                                          # noqa: BLE001 -- an offer, never the page
        out["sound_lists"] = []
    # ENGLISH'S MATERIAL FOR A PAIR WITHOUT ENGLISH (a0.8.4, A4): what the build gets first, each piece with its
    # source, licence and sizes from the measured tables (no request), and the card's words; None for a pair with
    # English, on a device, and before the sentences are here (the note under "Get the sentences" says it then)
    out["bridge_plan"] = bridge_plan(code, gloss) if cs.get("installed") and not out["device"] else None
    import wordpace
    out["build_time"] = wordpace.view(code, gloss) if cs.get("installed") and not out["device"] else None
    out["corpus_note"] = "" if cs.get("installed") or out["device"] else _corpus_note(code, gloss)
    out["sentmodel"] = None if out["device"] else sentmodel_view(code, gloss)
    out["analysis"] = None if out["device"] else analysis_view(code)
    # the paired computers that offer this pair's pack: on a device, and (a0.8.2) on a computer, which may take one
    # instead of building its own
    out.update(pack_offers(code, gloss))
    if out["device"]:
        out["partners"] = partners_here()
    # what "Get the sentences" costs, said on its button (finding 14): the reading help's measured table, no request
    if not cs.get("installed") and not out["device"]:
        try:
            import lookuppage
            out["corpus_plan"] = lookuppage.known_plan("corpus", "%s-%s" % (L.key, G.code))
        except Exception:                                      # noqa: BLE001
            out["corpus_plan"] = None
    out["pictures"] = pictures_for_pack(ps)
    out["machine"] = machine_state(code, gloss)
    import wordmachine
    out["pack_machine"] = wordmachine.state(code, gloss)
    out["needs"] = None if out["device"] else _needs(out)          # last: it reads what is above
    return out


def _needs(out):
    """lib/deckneeds.py's answer for the page: what this deck needs, each part here or not (a0.8.11)."""
    import deckneeds
    ahead = None if out["corpus"].get("installed") else bridge_plan(out["code"], out["gloss"])
    return dict(deckneeds.needs(dict(out, bridge_ahead=ahead)), english=(ahead or out.get("bridge_plan") or {}).get("said"))


# A MACHINE'S READING (the after-the-second-evaluation brief, 5.2): the pair's page offers the translation model a
# sentence nobody translated is read with, its size said first, and removes it -- the reading help's own doors
# (/lookup/api/plan, getmodel, dropmodel), on a computer and on a device.  Through the translators' seam
# (lib/translators.py): where no translator has the direction (neither language English today; a variety), None,
# and the page offers nothing and says nothing.
def machine_state(code, gloss):
    """{"have", "name", "source", "licence", "reliability", "reliability_card", "size", "plan"} of the translator
    for code -> gloss, or None.  `reliability*` are the translator's own words (translators.reliability): the page
    names no model."""
    import translators
    a, b = languages.get(code).key, languages.get(gloss).code
    p = translators.offering(a, b)
    if p is None:
        return None
    cr = translators.credit(p)
    have = translators.serving(a, b) is not None
    # WHICH TRANSLATOR (a0.8.3, more translators): the one in use, which "Remove" takes away -- that one alone,
    # the others installed for the pair staying (`others`, their names); a shared one (one download for every
    # pair) is said to go for every pair
    out = {"have": have, "name": cr["name"], "source": cr["source"], "licence": cr["licence"],
           "reliability": cr["reliability"], "reliability_card": cr["reliability_card"],
           "size": translators.size(a, b) if have else 0, "plan": None,
           "provider": translators.pid(p), "shared": bool(p.PROVIDER.get("shared")),
           "others": [x.PROVIDER["name"] for x in translators.installed_for(a, b) if x is not p]}
    if not have:
        try:
            out["plan"] = p.plan(a, b, probe=False)        # the shipped sizes only: a page looked at asks nobody
        except Exception:                                   # a size is a courtesy, not a page
            out["plan"] = None
        if not (out["plan"] or {}).get("download"):
            # A PAIR NOT MEASURED YET (German, French...): the button still says a size (the UI review's finding 6),
            # the range of the models measured; the sheet asks for this one's own before anything is fetched
            measured = getattr(p, "MEASURED", None)
            if isinstance(measured, dict) and measured:
                out["range"] = [min(measured.values()), max(measured.values())]
    return out


# THE LANGUAGE'S DICTIONARY, FROM THE PAIR'S PAGE (7.4 of the Words improvements brief, lane Q's two unbuilt
# proposals).  A thin pair (lib/getfreq.py thin: its sentences tie most ranks) leans on the dictionary more
# than any other: its words are grouped, glossed and given examples by it.  So a thin pair's build gets a
# missing dictionary first, as it gets the frequency list (the button says the size).  And a dictionary built
# before Parseh kept Wiktionary's examples (no `example` table: lib/getdict.py before a0.8.0) gives a pack
# none: the page says so and offers to fetch it again, its size said first, by the reading help's own door.
def dict_plan(code, gloss):
    """{"have": the language's dictionary is here, "examples": it keeps examples (None with none here),
    "fetch": a build here gets it first, "again": the page offers to fetch it again, "why", "plan": its
    lib/getdict.py plan, sizes from its measured table, never a request} -> None where it cannot be read."""
    try:
        import getdict
        import getfreq
        import lookup
        L = languages.get_or_default(code)
        path = lookup.path_for(L.key)
        out = {"have": os.path.isfile(path), "examples": None, "fetch": False, "again": False, "why": "",
               "plan": None}
        if out["have"]:
            out["examples"] = _has_examples(path)
            if out["examples"] is False:
                out.update(again=True, why="no examples")
        elif getfreq.thin(code, gloss):
            out.update(fetch=True, why="thin")
        else:
            out["why"] = "not thin"
        if out["fetch"] or out["again"]:
            out["plan"] = getdict.plan(L.key, probe=False)
        return out
    except Exception:                                          # noqa: BLE001 -- the page builds as before
        return None


def _has_examples(path):
    import sqlite3
    try:
        c = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
        try:
            return bool(c.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'example'").fetchone())
        finally:
            c.close()
    except sqlite3.Error:
        return None


def fetch_dict_for_pack(code, gloss, say=print, progress=None, cancel=None, hold=None):
    """Before a thin pair's build (`_build_work`): get the language's missing dictionary, as getfreq.fetch_for_pack
    gets its list.  -> "" when nothing was to be fetched, "fetched", or why it was not (the build goes on without
    it: the words are then grouped by their written forms and have no gloss of the dictionary's).  A Stop
    (download.Cancelled) is the build's Stop and goes up."""
    dp = dict_plan(code, gloss)
    if not dp or not dp.get("fetch"):
        return ""
    import download
    import getdict
    L = languages.get_or_default(code)
    size = (dp.get("plan") or {}).get("download") or 0
    if hold:
        hold(size)
    say("Getting the dictionary for %s (%s): the sentences cannot group and gloss the words alone "
        "(most words appear in one or two of them)"
        % (L.name, download.size_text(size) if size else "its size is not known"))
    try:
        getdict.build(L.key, say=lambda *_a: None, progress=progress, cancel=cancel)
    except download.Cancelled:
        raise
    except SystemExit as e:
        why = str(e)
        return ("the dictionary could not be fetched (no network answered)"
                if "could not download" in why else why or "the dictionary could not be fetched")
    except Exception:                                          # noqa: BLE001 -- the pack is built without it
        return "the dictionary could not be fetched"
    return "fetched"


def bridge_plan(code, gloss):
    """lib/wordbridge.py's plan with the card's words ("said"), or None (a pair with English; never a fault)."""
    try:
        import wordbridge
        pl = wordbridge.plan(code, gloss)
        if pl is None:
            return None
        pl["said"] = wordbridge.said(pl)
        return pl
    except Exception:                                          # noqa: BLE001 -- the page builds as before
        return None


def _corpus_note(code, gloss):
    try:
        import wordbridge
        return wordbridge.corpus_note(code, gloss)
    except Exception:                                          # noqa: BLE001
        return ""


def pack_plan(code, gloss):
    """What a build here fetches before it ranks (lib/getfreq.py pack_plan): the page says it, with its size,
    on the build button.  Never a fault: a page whose plan cannot be read builds as before."""
    try:
        import getfreq
        return getfreq.pack_plan(code, gloss)
    except Exception:                                          # noqa: BLE001
        return None


def level_sources(code, gloss, has_pack):
    """What the levels are ranked by and called by (lane I): {"freq": the language's frequency list as
    lib/getfreq.py says it, "cefr": the language's imported CEFR list (lib/wordlevels.py) with how many of its
    words this pair's pack holds, "level_names": {level: "A2"} for the bands the list names}."""
    import getfreq
    import wordlevels
    out = {"freq": getfreq.about(code), "cefr": wordlevels.about(code), "level_names": {}}
    out["freq"]["plan"] = getfreq.plan(code) if out["freq"].get("available") else None
    if out["cefr"]["have"] and has_pack:
        bn = wordlevels.band_names(code, gloss)
        out["cefr"]["matched"] = bn["matched"]
        out["cefr"]["name_min"] = wordlevels.NAME_MIN
        out["cefr"]["bands"] = {str(lv): {"cefr": b["cefr"], "listed": b["listed"]} for lv, b in bn["bands"].items()}
        out["level_names"] = {str(lv): b["cefr"] for lv, b in bn["bands"].items() if b["cefr"]}
    return out


def sentmodel_view(code, gloss):
    """THE SENTENCE MODEL ON THE PAIR'S PAGE (a0.8.5, the brief's E), a computer's only -> {"installed", "knows": both
    languages known to it, "unknown": the names of those it does not know, "page": its Settings door}.  Cheap:
    sentmodel.status reads files, starts nothing."""
    try:
        import sentmodel
        st = sentmodel.status()
        unknown = [languages.get_or_default(c).name for c in (code, gloss) if not sentmodel.knows(c)]
    except Exception:                                   # noqa: BLE001 -- said as not installed
        st, unknown = {"installed": False}, []
    return {"installed": bool(st.get("installed")), "knows": not unknown, "unknown": unknown,
            "page": "/settings/sentence-model/"}


def analysis_view(code):
    """THE WORD ANALYZER ON THE PAIR'S PAGE (a0.8.5, the function-words brief), a computer's only -> {"offered": an
    analyzer exists for the language (Settings → Linguistic analysis), "have": it is installed here, "page"}.  Reads
    files, starts nothing."""
    try:
        import getanalysis
        import analysispins as pins
        offered = code in pins.UDPIPE_MODELS or code in ("ar", "tr")
        have = bool(getanalysis.installed()) and (getanalysis.model_here(code) if code in pins.UDPIPE_MODELS
                                                  else getanalysis.package_here({"ar": "farahidi", "tr": "starlang"}
                                                                                .get(code, "")))
    except Exception:                                   # noqa: BLE001 -- said as not offered
        offered, have = False, False
    return {"offered": bool(offered), "have": bool(have), "page": "/settings/analysis/"}


def _public_settings(cfg):
    return {k: cfg[k] for k in wordstore.DEFAULTS}


def overview(glossed=None, now=None):
    """The door's page: every language, the gloss its books are glossed in, and each pair studied with its due count."""
    glossed = glossed or {}
    stats = wordstore.hub_stats(now)
    dev = device()
    rows = []
    # a folder that is no pair (one language twice, a language since removed: refusal) is never listed: its
    # link would be a page with nothing to study (workstream 8); it stays on disk, untouched
    studied = sorted(n for n in stats["by_pair"] if not refusal(n))
    for L in languages.LANGS.values():
        mine = [n for n in studied if languages.get(n.rpartition("-")[0]).code == L.code]
        g = first_gloss(L.code, glossed.get(L.code), mine)
        pairs = []
        for name in mine:
            row = stats["by_pair"][name]
            code, _, gl = name.rpartition("-")
            pairs.append({"pair": name, "code": code, "gloss": gl, "gloss_name": languages.get(gl).name,
                          "due": row["due"], "added": row["added"], "studied": row["studied"]})
        row = dict(lang_view(L), glossed=g, pairs=pairs, due=sum(p["due"] for p in pairs))
        if dev:
            row["here"] = _here(L.key, g)
        elif pairs:
            # a computer's row says a pack built by older rules (the phase-2 review's A 4), as its pair page does;
            # of a pack up to date it says nothing
            behind = _here(L.key, g, offers=False)
            if behind:
                row["here"] = behind
        rows.append(row)
    return {"ok": True, "languages": rows, "due": stats["due"],
            "glosses": [lang_view(G) for G in languages.LANGS.values()]}


def _here(code, gloss, offers=True):
    """On a device, what the hub's row of a language says (the UI review's finding 2): {"pack": its pack is here} or
    {"offered": the paired computer that offers one, "size"}, or None.  A pack that is behind says so, with what brings
    it up to date (the phase-2 review's A 4): {"pack": True, "behind": "build" | "sync" | "maker"}.  On a computer
    (`offers` False) only a pack that is behind is said."""
    try:
        import wordjobs
        ps = wordjobs.pack_state(code, gloss)
        if ps.get("state") == "behind":
            return {"pack": True, "behind": ps.get("action") or "build"}
        if not offers:
            return None
        if ps.get("state") == "current":
            return {"pack": True}
        import syncpacks
        offers = syncpacks.offers(code, gloss)
    except Exception:                                          # noqa: BLE001 -- a row says nothing then
        return None
    return {"offered": offers[0]["name"], "size": offers[0]["size"]} if offers else None


# ---------------------------------------------------------------- the build

_BUILD_LOCK = threading.Lock()


def _tasks():
    import tasks
    return tasks


def build_task(code, gloss):
    """The pair's newest build, live or ended (None when none was ever started)."""
    pair = wordstore.pair_name(code, gloss)
    try:
        found = [t for t in _tasks().find(kind="words", pair=pair) if not t.get("dismissed")]
    except Exception:                                          # noqa: BLE001
        return None
    if not found:
        return None
    t = max(found, key=lambda t: t.get("at") or 0)
    out = {k: t.get(k) for k in ("id", "state", "line", "done", "total", "error", "at", "get_from")}
    res = t.get("result") if isinstance(t.get("result"), dict) else {}
    out["note"] = res.get("note", "")
    out["missing"] = res.get("missing") or {}
    return out


def _build_work(t, code, gloss, resumed=False, everything=False):
    def say(line):
        t(str(line)[:300])

    def progress(done, total=None, _phase=None):
        # the builder reports as every getter does (lib/download.Meter): done, total and a phase
        t(t.record.get("line") or "Building", done=done, total=total)

    def cancel():
        return t.cancelled()

    def hold(left):
        # a build resumed after a restart was not pressed for: its download waits for Wi-Fi on mobile data, as
        # every resumed download does (lib/metered.py); one the person started goes at once
        import metered
        metered.hold(t, left)
    # "GET EVERYTHING" (a0.8.11, lib/deckneeds.py): what the build below does not get by itself comes first, on this bar
    every, pictures = {"fetched": [], "missing": {}}, False
    if everything:
        import deckneeds
        now = state(code, gloss)
        pictures = "pictures" in (now.get("needs") or {}).get("get", ())
        every = deckneeds.fetch(now, say, progress, cancel, hold if resumed else None)
    # A PAIR WITHOUT ENGLISH GETS ENGLISH'S MATERIAL BEFORE ANYTHING ELSE (a0.8.4, the owner's rule; lib/wordbridge.py):
    # the sentences of xx-en and en-yy, then the English dictionary, on this bar and with this Stop.  A piece that
    # cannot be had does not fail the build: the pack is built without it and records why (meta `bridge`)
    import wordbridge
    bridge = wordbridge.fetch(code, gloss, say=say, progress=progress, cancel=cancel,
                              hold=hold if resumed else None)
    # A THIN PAIR GETS A MISSING DICTIONARY FIRST (fetch_dict_for_pack), then its frequency list (lib/getfreq.py
    # fetch_for_pack): its sentences tie the ranks, and its words are grouped and glossed by the dictionary
    got_dict = fetch_dict_for_pack(code, gloss, say=say, progress=progress, cancel=cancel,
                                   hold=hold if resumed else None)
    import getfreq
    got = getfreq.fetch_for_pack(code, gloss, say=say, progress=progress, cancel=cancel,
                                 hold=hold if resumed else None)
    import wordmachine
    # THE READINGS OF THE PACK BEING REPLACED are kept beside it, under the translator that made them: the new
    # pack's are then read only for the sentences it adds (lib/wordmachine.py)
    wordmachine.keep_old(code, gloss)
    # `missing` only when a piece is missing: wordpack.build reads none and {} alike, and a builder without the
    # keyword (one stood in by a test) is called as before
    # THE SENTENCE MODEL (a0.8.5): used where it is installed and knows both languages, unless the pair's tick is off;
    # the keyword only when it is off, so that a builder stood in by a test is called as before
    kw = {"missing": bridge["missing"]} if bridge["missing"] else {}
    if not wordstore.settings(code, gloss).get("sentence_model", True):
        kw["sentence_model"] = False
    # HOW LONG IT TOOK is kept for the next time (a0.8.11, lib/wordpace.py): the build alone, without what was fetched
    import wordpace
    sig, pairs, began = wordpace.signature(code, gloss, *wordpace.parts_here(code, gloss)), \
        wordpace.pairs_here(code, gloss), time.monotonic()
    path = wordpack.build(code, gloss, say=say, progress=progress, cancel=cancel, **kw)
    wordpace.note(sig, time.monotonic() - began, pairs)
    # the pieces wordpack does not name itself (the gloss language's dictionary) get their line in meta `bridge`
    wordbridge.record(path, code, gloss, bridge["missing"])
    # MADE WHEN THE PACK IS ASSEMBLED (the owner, 2026-12-12): its machine readings next, as a task of their own --
    # the pack is usable at once, and whole without them where no translator on this computer can make them
    wordmachine.after_build(code, gloss)
    out = {"line": "The practice pack is ready", "path": os.path.relpath(path or wordpack.path_for(code, gloss),
                                                                        ROOT)}
    L = languages.get_or_default(code)
    notes = []
    if pictures:
        import wordjobs
        try:
            if pictures_for_pack(pack_state(code, gloss)):
                wordjobs.start_pictures()       # Settings' own job: it goes on by itself
        except Exception:                                      # noqa: BLE001 -- the pack is ready without them
            traceback.print_exc()
    # WHAT DID NOT COME is kept apart (`missing`), each with its reason: the pair's page says it ONCE, in the line
    # of the thing the next build gets first (the UI review's finding 14); the note says only what came
    missing = {}
    if got_dict == "fetched":
        notes.append("The dictionary for %s came with it: the words are grouped and glossed by it." % L.name)
    elif got_dict:
        out["line"] = "The practice pack is ready, without a dictionary"
        missing["dict"] = _why_not(got_dict, "the dictionary")
    if got == "fetched":
        notes.append("The frequency list for %s came with it: the words are ranked by it." % L.name)
    elif got:
        out["line"] = ("The practice pack is ready, ranked by its sentences" if not got_dict or got_dict == "fetched"
                       else out["line"] + " and ranked by its sentences")
        missing["freq"] = _why_not(got, "the frequency list")
    if bridge["fetched"]:
        notes.append("English's material came with it (%s): it helps find each word's meaning." % _names(
            [p["name"] for p in (wordbridge.plan(code, gloss) or {}).get("pieces") or []
             if p["id"] in bridge["fetched"]]))
    if bridge["missing"]:
        out["line"] = "The practice pack is ready, without some of English's material"
        missing.update(bridge["missing"])
    for k, why in every["missing"].items():
        missing.setdefault({"dictionary": "dict"}.get(k, k), why)
    if notes:
        out["note"] = " ".join(notes)
    if missing:
        out["missing"] = missing
    return out


def _names(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1] if xs else ""


def _why_not(said, what):
    """"the dictionary could not be fetched (no network answered)" -> "no network answered": the reason alone, as
    the page puts it after "The last build could not get the dictionary for Turkish"."""
    import re as _re
    m = _re.fullmatch(r"%s could not be fetched(?: \((.+)\))?" % _re.escape(what), said or "")
    if m:
        return m.group(1) or "it could not be fetched"
    return said


def build_start(code, gloss, everything=False):
    """Build (or build again) the pair's practice pack, as a task -> its id.  `everything`: get first what the deck needs
    and is not here (lib/deckneeds.py), the sentences too."""
    if device():
        raise PageError("A practice pack is made on a computer, and comes to this device from a paired one.", 409)
    if not can_build():
        raise PageError("This %s cannot build a practice pack yet." % APP, 501)
    if not everything and not _corpus().available(code, gloss):
        raise PageError("Get the sentences first: the pack is made from them.", 409)
    T = _tasks()
    pair = wordstore.pair_name(code, gloss)
    # "GET EVERYTHING" WHILE ONE OF ITS PARTS IS COMING from its own button: the two would write the same file
    doors = {tuple(r["door"]) for r in (state(code, gloss).get("needs") or {"rows": ()})["rows"] if r.get("door")} if everything else ()
    with _BUILD_LOCK:
        for t in T.live():
            if t.get("kind") == "words" and t.get("pair") == pair:
                return t["id"]
        for t in T.live() if doors else ():
            a = t.get("resume") or {}
            steps = [(a.get("what"), a.get("key"))] + [tuple(x[:2]) for x in t.get("queue") or () if isinstance(x, list)]
            if doors & set(steps):
                raise PageError("%s: wait for its end, or stop it, then press again." % (t.get("label") or "A part is being fetched"), 409)
        L, G = languages.get(code), languages.get(gloss)
        label = "Building the practice pack: %s glossed in %s%s" % (L.name, G.name, jobplace.here_said())
        rel = os.path.relpath(wordpack.path_for(code, gloss), ROOT)
        return T.start("words", "Starting", lambda t: _build_work(t, code, gloss, **({"everything": True} if everything else {})), expect=rel,
                       resume={"kind": TASK_KIND, "code": L.key, "gloss": G.code, **({"everything": True} if everything else {})}, label=label, pair=pair)


def rebuild_after_corpus(code, gloss):
    """A REBUILT CORPUS REBUILDS THE PACK (the owner's spec, "The practice pack"): called by the reading
    help when it has fetched a pair's sentences again (serve.py `_reading_work`) -> the build's task id, or
    None when the pair has no pack to bring up to date.  Only a pack that is here is built again -- a pair
    never studied gets none behind the learner's back -- and it is an ordinary build (a task with its
    progress and Cancel, on the activity list and the pair's page): the corpus's own job has already
    ended well, and a build stopped or failed leaves the old pack, which the page then calls behind with
    "Build it again".  Schedules are untouched: their keys are words.  A pack fetched from another
    computer is built here too, once this computer has sentences of its own.  A device builds nothing: its
    sentences serve the reading help alone, and its pack comes from a paired computer."""
    if not os.path.isfile(wordpack.path_for(code, gloss)) or not can_build() or not _corpus().available(code, gloss):
        return None
    return build_start(code, gloss)


def build_resume(t):
    """lib/tasks.py's resumer for a build a restart stopped: build it again from the start."""
    return _build_work(t, t.args["code"], t.args["gloss"], resumed=True, **({"everything": True} if t.args.get("everything") else {}))


# ---------------------------------------------------------------- an exercise, drawn

def asset_url(studio_base):
    """htmlgen's asset_base: a pictogram named as the studio names one it copies, served from the studio."""
    def url(path):
        m = PICTURE_RE.match(path or "")
        return "%s/arasaac/%s.png" % (studio_base, m.group(1)) if m else None
    return url


def render(code, ex, studio_base="/studio", solved=False, before=False):
    """The exercise drawn as a deck draws it.  `before` (a0.8.3, fixes.md 18 `source-note`): with the line under it
    that the generator made for before the answer (`footnotes_before`: no Wiktionary entry's name, no story's title,
    no links), where the exercise has one."""
    import decks
    notes = ex.get("footnotes_before") if before and ex.get("footnotes_before") is not None else ex.get("footnotes")
    return decks.render_item({"lang": languages.get_or_default(code).code},
                             {"markdown": ex["markdown"], "footnotes": notes or ""},
                             asset_url(studio_base), preview=solved)


_NOTES_RE = re.compile(r'<section class="footnotes">.*?</section>', re.S)


def notes_html(code, footnotes, studio_base="/studio"):
    """THE FULL LINE UNDER THE EXERCISE, FOR AFTER THE ANSWER (a0.8.3, fixes.md 18 `source-note` and 4
    `picture-meaning`): the exercise's `footnotes` drawn by the renderer that draws a deck's notes, every label of it
    -- the credit of a pictogram held back until the answer too, which the exercise's own markdown does not mark.
    The page puts it in place of the line it drew before the answer.  "" with no notes."""
    labels = re.findall(r"^\[\^([^\]\s]+)\]:", footnotes or "", re.M)
    if not labels:
        return ""
    md = ":::exercise single-choice\nprompt: .%s\n- [x] .\n:::\n" % "".join("[^%s]" % x for x in labels)
    m = _NOTES_RE.search(render(code, {"markdown": md, "footnotes": footnotes}, studio_base, solved=True))
    return m.group(0) if m else ""


# WHAT THE STUDY PAGE IS SENT OF AN EXERCISE (wordgen's `ex`), field by field.  a0.8.4's `compounds` was written by
# wordgen and never passed here, so the page never marked a compound (a0.8.5, the compound-gloss brief, A): every key
# an exercise carries is now either passed (PAGE_FIELDS) or named below with the reason it is kept back, and
# tests/test_words_cgloss.py fails on a key that is in neither list.
PAGE_FIELDS = ("form", "graded", "hint", "accept", "near", "judge_lang", "origin", "sentence", "trans", "word",
               "answer", "markdown", "footnotes", "direction", "help", "cue", "machine", "label", "sentence_view",
               "recall", "match", "footnotes_before", "self_rate", "compounds",
               # a0.8.5, the transliteration brief: the line word by word (words.js drawLines)
               "line",
               # a0.8.5, the seven points, point 7: how many other sentences "Another sentence" can still draw
               "sentences_left",
               # a0.8.5, more Persian sounds: whose the word's sound on a card is, where a list of sounds gave it
               "sound_from")
KEPT_BACK = {
    "unit": "the answer's own `unit` (wordstore.next's) is passed: the same key",
    "after": "passed as `after`, with the line under the exercise drawn (notes_html) and `picture` always named",
    "translation": "passed as `translation`, with its explanation block drawn (translation_html)",
}


def exercise_view(code, r, studio_base="/studio", gloss=None):
    """wordstore.next's answer, with the exercise drawn: what the study page needs and nothing it does not."""
    if r.get("state") != "ok":
        return dict(r, ok=True)
    ex = _dates_said(r["exercise"])
    out = {"ok": True, "state": "ok", "kind": r["kind"], "unit": r["unit"], "counts": r["counts"],
           "next_due": r.get("next_due"), "preview": r.get("preview") or {}, "post": r["post"],
           "html": render(code, ex, studio_base, before=True), "filter": r.get("filter")}
    for k in PAGE_FIELDS:
        out[k] = ex.get(k)
    out["compounds"], out["compounds_read"] = compounds_view(code, gloss, ex)
    out["pos_label"] = pos_label(code, gloss, r["unit"])
    # a0.8.3: WHAT THE PAGE SHOWS ONLY ONCE THE ANSWER IS GIVEN -- a pictogram held back from "Choose the meaning"
    # (`after.picture`, fixes.md 4) and the full line under the exercise (fixes.md 18), drawn as the deck draws it
    after = dict(ex.get("after") or {})
    after.setdefault("picture", None)
    if ex.get("footnotes_before") is not None and ex.get("footnotes_before") != ex.get("footnotes"):
        after["notes_html"] = notes_html(code, ex.get("footnotes"), studio_base)
    out["after"] = after
    # a0.8.1, workstream 4 (lane D): the sentence's translation, drawn in the decks' explanation block, which the page
    # puts in the exercise only once the answer is checked -- never in the page before it
    tr = ex.get("translation")
    out["translation"] = dict(tr, html=translation_html(code, tr, studio_base)) if tr else None
    out["form_name"] = wordgen.FORMS.get(ex.get("form"), "")
    out["form1"] = bool(r.get("form1"))
    word = (ex.get("word") or {}).get("key") or wordstore._base(r["unit"])
    out["word_url"] = word_href(r.get("pair") or "", word)
    if ex.get("graded") == "self":
        out["solution"] = render(code, ex, studio_base, solved=True)
    return out


def pos_label(code, gloss, unit):
    """The card's part of speech (a0.8.5, the seven points B: wordgen.unit_pos), in the dictionary's word: "noun",
    "verb", "adjective" ... where the word's units are of different parts of speech; "" otherwise."""
    if not gloss or not unit:
        return ""
    c = wordstore._open_pack(code, gloss)
    if c is None:
        return ""
    try:
        p = wordgen.unit_pos(c, unit)
    finally:
        c.close()
    import wordsound                                           # noqa: E402
    said = wordsound.pos_said(p)
    return said.split(" ", 1)[1] if said.startswith(("a ", "an ")) else (said or p)


_OPTION_RE = re.compile(r"^- \[[^\]]*\] (.*)$", re.M)
_MARKUP_RE = re.compile(r"\[([^\]]*)\]\{[^}]*\}")


def compounds_view(code, gloss, ex):
    """THE COMPOUNDS STANDING IN THE SENTENCE, for the page (a0.8.5, the compound-gloss brief, A and C):
    (compounds, read).  `read` says the pack looked at this sentence for compounds -- a sentence of the pack (not one
    of the learner's own, `own:`), in a pack that has the `compound` table -- so a compound the dictionary finds
    there and the pack has as a word, with no row, was refused by its translation (part E2).

    Each compound carries `before`: whether a tap opens it before the answer.  It does, unless the card's options
    could name it (C3): on the meaning choice (form 5) when one of the compound's meanings is an option, on the bank
    (form 1) when an option is the compound as written; then it opens after the answer only."""
    cs = ex.get("compounds")
    if not isinstance(cs, list):
        return None, False
    if gloss is None:
        return [dict(x, before=True) for x in cs], False
    c = wordstore._open_pack(code, gloss)
    if c is None:
        return [dict(x, before=True) for x in cs], False
    try:
        import wordpieces
        read = wordpieces.has_table(c) and not str(ex.get("sentence") or "").startswith("own:") \
            and bool(ex.get("sentence"))
        opts = set()
        if ex.get("form") in (1, 5):
            opts = {wordgen.fold(_MARKUP_RE.sub(r"\1", o).strip(), code if ex["form"] == 1 else gloss)
                    for o in _OPTION_RE.findall(ex.get("markdown") or "")}
        out = []
        for x in cs:
            named = set()
            if opts:
                w = wordgen._word(c, x["key"]) or {}
                if ex["form"] == 5:
                    named = {wordgen.fold(t["shown"], gloss) for t in wordgen._trans(c, x["key"])} | (
                        {wordgen.fold(w["gloss"], gloss)} if w.get("gloss") else set())
                else:
                    named = {wordgen.fold(w.get("head") or "", code),
                             wordgen.fold(" ".join(p["word"] for p in x["pieces"]), code)}
            out.append(dict(x, before=not (named & opts)))
        return out, read
    finally:
        c.close()


# ---------------------------------------------------------------- a0.8.1 lane D: the sentence's translation

_EXPLANATION_RE = re.compile(r'<div class="ex-explanation[^"]*"[^>]*>.*?</div>', re.S)


def translation_html(code, tr, studio_base="/studio"):
    """THE DECKS' EXPLANATION BLOCK, NOT A COPY OF IT (a0.8.1, workstream 4): the translation is written as an
    exercise's `explanation-correct` and drawn by the renderer that draws a deck's (htmlgen._ex_explanations), shown
    as it shows one after either result; the block is taken out of that drawing and given the translation's own
    language and direction.  The page holds it in memory and puts it in the exercise after the check."""
    G = languages.get_or_default(tr["lang"])
    text = wordgen._gl(tr["text"], G)
    md = ":::exercise single-choice\nprompt: .\nexplanation-correct: %s\n- [x] .\n:::\n" % text
    html = render(code, {"markdown": md}, studio_base, solved=True)
    m = _EXPLANATION_RE.search(html)
    if not m:
        return ""
    return m.group(0).replace("<div ", '<div lang="%s" dir="%s" data-wd-translation ' % (G.code, G.dir), 1)


# ---------------------------------------------------------------- a0.8.1 lane D: the types of exercise

def types_view(code, gloss, cfg=None):
    """The pair's "Types of exercise" menu (workstream 6): every type with its name and what it is, and which are
    off.  Build the sentence and the whole sentence are the settings `build_sentence` and `full_sentence` (their rows
    moved here from the settings); the rest are `types_off`."""
    cfg = cfg or wordstore.settings(code, gloss)
    off = wordgen.types_off(cfg)
    return {"list": [{"id": i, "name": n, "says": s, "on": i not in off, "extra": i in wordgen.MATCH_TYPES}
                     for i, n, s in wordgen.TYPES]}


# his own books' and videos' glossed chunks (wordgen.SOURCES 3): asked at every "lowest source" since a0.8.5 (the
# books-first brief B6), so counted at every one here too
OWN_SOURCE = next(k for k, v in wordgen.SOURCES.items() if v == "chunk")


def types_left_out(code, gloss, off):
    """HOW MANY WORDS A CHOICE LEAVES OUT, said before it is made: the words of the pack (within the pair's lowest
    source) that none of the types left ticked can ask -- a word with no sentence when only the sentence's types are
    ticked, a word with no pictogram when only the pictures' are.  -> {"left_out", "of"}."""
    cfg = wordstore.settings(code, gloss)
    off = set(off)
    on = set(wordgen.TYPE_IDS) - off
    typed = cfg.get("typed", True)
    lowest = int(cfg.get("lowest_source") or wordgen.ALONE)
    alone = lowest >= wordgen.ALONE
    c = wordstore._open_pack(code, gloss)
    if c is None:
        return {"left_out": 0, "of": 0}
    try:
        sent = {}
        for key, src, has_dst, whole in c.execute(
                "SELECT key, min(source), max(dst != '' AND source < ?), max(whole = 1 AND dst != '' AND source < ?) "
                "FROM sent WHERE source <= ? OR source = ? GROUP BY key", (wordgen.PIVOT, wordgen.PIVOT, lowest, OWN_SOURCE)):
            sent[key] = (has_dst, whole)
        meant = {k for (k,) in c.execute("SELECT DISTINCT key FROM trans")} | \
            {k for (k,) in c.execute("SELECT key FROM word WHERE gloss != ''")}
        pics = {}
        # only a picture a card may show (a0.8.5, pictures by meaning: wordgen.PICTURE_AGREE, or one not compared --
        # a pack built before, or a pictogram the build could not compare), so the count agrees with what is asked
        agreed = ""
        if "agree" in wordgen._pict_cols(c):
            agreed = " AND (agree IN (%s) OR agree IS NULL OR agree = -1)" % ", ".join(
                str(int(a)) for a in wordgen.PICTURE_AGREE)
        for key, names in c.execute("SELECT key, min(names) FROM pict WHERE (flags & ?) = 0%s GROUP BY key" % agreed,
                                    (wordgen.SENSITIVE,)):
            pics[key] = names
        total = left = 0
        for (key,) in c.execute("SELECT key FROM word"):
            total += 1
            s = sent.get(key)
            ok = False
            if s is not None:
                ok = bool(on & {"bank", "meaning"}) or ("typed" in on and typed) or \
                    ("build" in on and s[0]) or ("whole" in on and typed and s[1])
            if not ok and alone:
                ok = (bool(on & {"word", "word_meaning"}) and key in meant) or ("picture_word" in on and key in pics) \
                    or (bool(on & {"picture_choice", "picture_name"}) and pics.get(key) == 1)
            if not ok:
                left += 1
        return {"left_out": left, "of": total}
    finally:
        c.close()


# ---------------------------------------------------------------- a0.8.3, item 8: which books and videos a pack uses

def _by_title(rows):
    return sorted(rows, key=lambda r: (r["kind"] != "book", r["title"].casefold()))


def shelf_view(code, gloss):
    """What the pair's card "Your books and videos" draws (docs/words.md "Which books and videos a pack uses"):
    {"ok", "study": choice, "build": choice, "device",
     "held": [{"topic", "kind", "title", "sentences", "words", "on"}]   the books and videos the pack holds,
     "gone": words with no sentence left now, "build_gone": the same for the build's choice, on the pack as it is,
     "shelf": [{"topic", "kind", "title", "chunks", "in_pack", "on"}] | None (on a device),
     "rebuild": true when the pack and the build's choice disagree}."""
    cfg = wordstore.settings(code, gloss)
    out = {"ok": True, "study": cfg["shelf_study"], "build": cfg["shelf_build"], "device": device(),
           "held": [], "gone": 0, "build_gone": 0, "shelf": None, "rebuild": False, "pack": False}
    c = wordstore._open_pack(code, gloss)
    if c is not None:
        try:
            out["pack"] = True
            held = wordstore.shelf_held(c)
            sents, words = {}, {}
            for key, ref in c.execute("SELECT key, ref FROM sent WHERE ref LIKE 'chunk:%'"):
                n = wordstore._chunk_name(ref)
                sents[n] = sents.get(n, 0) + 1
                words.setdefault(n, set()).add(key)
            off = wordstore.shelf_off(c, cfg)
            out["held"] = _by_title([{"topic": t, "kind": t.partition(":")[0], "title": title,
                                      "sentences": sents.get(t.partition(":")[2], 0),
                                      "words": len(words.get(t.partition(":")[2], ())), "on": t not in off}
                                     for t, title in held.items()])
            out["gone"] = len(wordstore.shelf_gone(c, cfg, off))
            out["build_gone"] = len(wordstore.shelf_gone(c, cfg, wordstore.shelf_off(c, cfg, cfg["shelf_build"])))
            held_topics = set(held)
        finally:
            c.close()
    else:
        held_topics = set()
    if not out["device"]:
        rows = wordpack.shelf_list(code, gloss)
        for r in rows:
            r["in_pack"] = r["topic"] in held_topics
            r["on"] = not wordpack.shelf_left_out(cfg["shelf_build"], r["topic"])
        out["shelf"] = rows
        if out["pack"]:
            # BUILD AGAIN when the pack and the choice disagree: a book or video ticked that the pack does not hold, or
            # one unticked that it holds (a video glossed later under Books only is out either way: nothing to do)
            out["rebuild"] = any(r["on"] != (r["topic"] in held_topics) for r in rows)
    return out


# ---------------------------------------------------------------- a0.8.1 lane D: a word of the sentence, tapped

LOOK_ENTRIES = 4           # entries a cloud shows at most
LOOK_MEANINGS = 6          # meanings of one entry


PICS_SHOWN = 4            # a meaning's pictures drawn under it on the word's page, at most
DICT_SHOWN = 3            # entries drawn whole; the fourth and after behind "N more entries" (the meanings brief H)


def dictionary_view(code, gloss, key, card=None, c=None):
    """"IN THE DICTIONARY" (a0.8.5; docs/words.md "The dictionary's
    entries on the pages"): every dictionary entry of a word as the pack keeps it (`wordgen.entries`, the builder's
    `dentry` and `meaning`), each line marked by what the pack teaches with it.

    `card`: the folded translation of the card's meaning, when the word is the one an exercise asked -- its line is
    "this card's meaning" and its entry comes first; the other lines the pack teaches are "also taught", and "a unit
    of its own" where the meaning is reviewed apart.  '' is a card of the word's own unit (a gloss card asks the word
    whole): every meaning in it is the card's.  None: no card, and a taught line is "taught".  A meaning no line
    names: "Not in the dictionary: this meaning comes from N translated sentences."

    -> None where the pack keeps no entries and no meanings (a pack built before a0.8.5: the block is absent), else
    {"key", "entries": [{"head", "sound", "pos", "parts", "words", "lines": [{"t", "tags", "stale", "mark", "own",
    "n", "shown", "pics"}]}], "first": the entry the card's meaning comes from (its index after the reorder: 0), "notin":
    [{"shown", "n", "this", "pics"}], "pics_else": [{"shown", "pics"}], "source", "licence"}.  Read from the pack only:
    a device shows it with its computer away.

    EACH MEANING'S PICTURES (a0.8.5, the pictures-by-meaning brief, "For other lanes" 1): `pics`, the pictograms of
    that meaning on this computer (`wordgen.picture_meanings`: the taught ones and another translation's alike, each
    under the meaning it pictures, never a flagged one); `pics_else`, those of a translation no line or meaning names.
    [] for a pack built before (no `agree`)."""
    own_c = c is None
    if own_c:
        c = wordstore._open_pack(code, gloss)
    if c is None:
        return None
    try:
        got = wordgen.entries(c, key)
        try:
            row = c.execute("SELECT gloss FROM word WHERE key = ?", (key,)).fetchone()
        except sqlite3.Error:
            row = None
        gloss_line = (row[0] or "").strip() if row else ""
        pm = wordgen.picture_meanings(c, key)
    finally:
        if own_c:
            c.close()
    import getarasaac
    pdir = getarasaac.pictures_dir()
    pm = {t: [p for p in pids if os.path.isfile(os.path.join(pdir, "%d.png" % p))][:PICS_SHOWN]
          for t, pids in pm.items()}
    entries, meanings = got.get("entries") or [], got.get("meanings") or []
    written = got.get("written") or []
    if not entries and not meanings and not written:
        return None
    card = None if card is None else card.strip()

    # a unit is named by its leading translation; '' is the word's own unit (the pack writes the leader's trans,
    # or '' for a meaning that leads or stands alone: a leader is one other meanings point to)
    led = {m["unit"] for m in meanings if m.get("unit")}

    def unit_of(m):
        return m.get("unit") or (m["trans"] if m["trans"] in led else "")
    units = {unit_of(m) for m in meanings}
    mine = next((m for m in meanings if m["trans"] == card), None) if card else None
    if card and mine is None:
        # the card names its unit by the leading translation: the unit's leader is the card's meaning
        mine = next((m for m in meanings if unit_of(m) == card), None)
    if card == "" and meanings:
        # the word's own unit, else (every meaning split off) the first
        mine = next((m for m in meanings if unit_of(m) == ""), meanings[0])
    # the card's meanings: the one it names, or every meaning of its unit when it asks the unit whole
    these = [m for m in meanings if unit_of(m) == unit_of(mine)] if card == "" and mine is not None else \
        [mine] if mine is not None else []
    at = {}
    for m in meanings:
        if m.get("entry") is not None and m["entry"] >= 0 and m.get("line") is not None and m["line"] >= 0:
            at.setdefault((m["entry"], m["line"]), m)
    # A WORD TAUGHT BY ITS GLOSS ALONE (no `trans` row, so no `meaning` row: a gloss card asks the word whole): the
    # card's meaning is the word's gloss, which the dictionary gave; its line is the one that reads the same
    same = None
    if card == "" and not meanings and gloss_line:
        def norm(t):
            return re.sub(r"\s+", " ", t).strip().casefold()
        same = norm(gloss_line)
    out = []
    for e in entries:
        lines = []
        for i, ln in enumerate(e.get("lines") or []):
            m = at.get((e["entry"], i))
            mark, own = "", False
            if m is None and same is not None and re.sub(r"\s+", " ", ln.get("t") or "").strip().casefold() == same:
                mark = "this"
            if m is not None:
                if any(m is t for t in these):
                    mark = "this"
                else:
                    mark = "also" if mine is not None else "taught"
                    own = len(units) > 1 and (mine is None or unit_of(m) != unit_of(mine))
            lines.append({"t": ln.get("t") or "", "tags": ln.get("tags") or "", "stale": bool(ln.get("stale")),
                          "aux": bool(ln.get("aux")), "mark": mark, "own": own, "n": m["n"] if m else 0,
                          "shown": m["shown"] if m else "", "pics": pm.get(m["trans"], []) if m else []})
        out.append({"entry": e["entry"], "head": e.get("head") or key, "sound": e.get("sound") or "",
                    "sound_from": e.get("sound_from") or "",
                    "pos": e.get("pos") or "", "parts": e.get("parts") or "", "said": e.get("said") or "",
                    "words": [w for w in (e.get("words") or []) if isinstance(w, str)], "lines": lines})
    # the entry the card's meaning comes from stands first; else the first entry that teaches; else the dictionary's
    first = next((i for i, e in enumerate(out) if any(x["mark"] == "this" for x in e["lines"])), None)
    if first is None:
        first = next((i for i, e in enumerate(out) if any(x["mark"] for x in e["lines"])), 0)
    if out and first:
        out.insert(0, out.pop(first))
    notin = [{"shown": m["shown"], "n": m["n"], "this": any(m is t for t in these), "pics": pm.get(m["trans"], []),
              "written": bool(m.get("written")), "fixed": m.get("fixed") or None, "trans": m["trans"]}
             for m in meanings if m.get("entry") is None or m["entry"] < 0 or m.get("line") is None or m["line"] < 0]
    # THE WRITTEN ENTRIES (a0.8.7, lane written-use): an AI model's, checked, drawn apart from the dictionary's and
    # credited as what they are; each marked by the meaning the pack teaches with it, as a dictionary line is
    wout = []
    for x in written:
        ms = [m for m in meanings if m.get("written") == x["wid"]]
        mark = ("this" if any(m is t for t in these for m in ms) else
                ("also" if mine is not None else "taught") if ms else "")
        wout.append({"head": x.get("head") or key, "pos": x.get("pos") or "", "meaning": x.get("meaning") or "",
                     "note": x.get("note") or "", "labels": [str(t) for t in x.get("labels") or []],
                     "example": x.get("example") if isinstance(x.get("example"), dict) else None, "mark": mark,
                     "n": sum(m["n"] for m in ms)})
    named = {m["trans"] for m in meanings}
    pics_else = [{"shown": t, "pics": pids} for t, pids in pm.items() if t not in named and pids]
    if mine is not None:
        notin.sort(key=lambda x: not x["this"])
    import getdict
    v = {"key": key, "entries": out, "notin": notin, "pics_else": pics_else, "source": getdict.SOURCE,
         "licence": getdict.LICENCE, "written": wout,
         # A WORD THE WRITTEN ENTRIES BROUGHT (a0.8.7, lane written-words, wordpack.RULE_WRITTEN_UNITS): no entry of
         # the dictionary's, its own written ones: the word itself is said to come from them, not only its meaning
         "word_written": not out and bool(wout)}
    if wout:
        import writtensource
        v["written_credit"] = writtensource.credit()
    return v


def dict_says_all(v, meanings):
    """Every meaning of the pack's short entry is a line the pack teaches of the dictionary's entry drawn first (the
    one a cloud shows whole), and the pack has no meaning the dictionary lacks: the short entry would say it twice
    (a0.8.5's look-and-use review).  False where there is nothing to compare."""
    if not v or not v.get("entries") or v.get("notin") or not meanings:
        return False
    fold = lambda t: re.sub(r"\s+", " ", t or "").strip().casefold()
    lines = v["entries"][0]["lines"]
    said = {fold(x["shown"]) for x in lines if x["mark"] and x["shown"]} | \
        {fold(x["t"]) for x in lines if x["mark"]}
    return all(fold(m) in said for m in meanings)


def dictionary_html(v, code, gloss, page=False, shown=DICT_SHOWN, studio_base="/studio"):
    """The block of `dictionary_view`, drawn the same wherever it stands (after the answer, a tapped word's cloud,
    the word's page): the short meaning stays where it is; this adds to it.  `page`: the word's page, whose taught
    lines say their sentences too, and each meaning its pictures, small, under it (the ARASAAC credit once, at the
    foot).  `shown`: the entries drawn whole before "N more entries" (a cloud: one, so it stays the size of a cloud).
    '' for None."""
    if not v:
        return ""
    drew = []

    def pics(ids, meaning):
        if not page or not ids:
            return ""
        drew.append(1)
        return '<span class="wd-dl-pics" data-wd-dl-pics="%s">%s</span>' % (esc(meaning), "".join(
            '<img class="wd-dl-pic" src="%s/arasaac/%d.png" alt="a pictogram of &ldquo;%s&rdquo;" width="48" height="48" '
            'loading="lazy" data-pid="%d">' % (esc(studio_base), p, esc(meaning), p) for p in ids))
    L, G = languages.get(code), languages.get_or_default(gloss)
    tl = 'lang="%s" dir="%s"' % (esc(L.code), esc(L.dir))
    parts = ['<section class="wd-dicts%s" data-wd-dicts data-key="%s">' % (" wd-dicts-page" if page else "", esc(v["key"])),
             '<h2 class="wd-h2 wd-dicts-head">In the dictionary</h2>' if page else
             '<h3 class="wd-dicts-head">In the dictionary</h3>']
    if v.get("word_written"):
        parts.append('<p class="wd-dicts-notin" data-wd-dicts-word-written>Not in the dictionary: this word comes from '
                     'the written entries (an AI model&rsquo;s, checked by another).</p>')
    # (a word they brought is said to be in no dictionary once, above: its meanings then say only where they come from)
    said_not = "" if v.get("word_written") else "Not in the dictionary: "
    for x in v["notin"]:
        if x.get("fixed"):          # a meaning corrected (a0.8.11, lib/wordfixes.py): what it was, and the way back
            parts.append(fixed_html(x, v["key"], code, gloss))
            parts.append(pics(x.get("pics"), x["shown"]))
            continue
        whose = ("this card&rsquo;s meaning, &ldquo;%s&rdquo;," if x["this"] else
                 "its meaning, &ldquo;%s&rdquo;," if not said_not else "&ldquo;%s&rdquo;, also taught,") % esc(x["shown"])
        parts.append('<p class="wd-dicts-notin%s" data-wd-dicts-notin>%s%s comes from %s.</p>'
                     % (" wd-dl-this" if x["this"] else "", said_not, whose if said_not else whose[0].upper() + whose[1:],
                        ("%d translated sentence%s" % (x["n"], "" if x["n"] == 1 else "s") if x["n"] else
                         "the translated sentences") + (", and a written entry (AI model) names it" if x.get("written")
                                                        else "")))
        parts.append(pics(x.get("pics"), x["shown"]))

    def entry(e, k):
        h = ['<div class="wd-dent%s" data-wd-dent="%d">' % (" wd-dent-first" if k == 0 else "", e["entry"]),
             '<p class="wd-dent-head"><b class="wd-dent-word" %s>%s</b>' % (tl, esc(e["head"]))]
        if e["sound"]:
            h.append(' <span class="wd-dent-sound">%s</span>' % esc(e["sound"]))
            if e.get("sound_from"):                   # a list of sounds' (a0.8.5): the one source mark
                h.append('<span class="p-src">sound from %s</span>' % esc(e["sound_from"]))
        if e["pos"]:
            h.append(' <span class="wd-dent-pos">%s</span>' % esc(e["pos"]))
        h.append("</p>")
        if e["parts"]:
            # a verb's parts are labels and forms mixed ("pres. کن kon · past کرد kard"): by their own first letters
            h.append('<p class="wd-dent-parts" dir="auto">%s</p>' % esc(e["parts"]))
        said = e["said"] and e["said"] != G.code
        h.append('<ol class="wd-dent-lines"%s>' % (' lang="%s"' % esc(e["said"]) if said else ""))
        for x in e["lines"]:
            cls = "wd-dl" + (" wd-dl-%s" % x["mark"] if x["mark"] else "") + (" wd-dl-stale" if x["stale"] else "")
            tags = '<span class="wd-dl-tags">(%s)</span> ' % esc(", ".join(t.strip() for t in x["tags"].split(",") if t.strip())) if x["tags"] else ""
            mark = ""
            if x["mark"]:
                said_m = {"this": "this card&rsquo;s meaning", "also": "also taught", "taught": "taught"}[x["mark"]]
                if x["own"]:
                    said_m += " &middot; a unit of its own"
                if page and x["n"]:
                    said_m += " &middot; %d sentence%s" % (x["n"], "" if x["n"] == 1 else "s")
                mark = ' <span class="wd-dl-mark" data-wd-dl-mark="%s">%s</span>' % (x["mark"], said_m)
            h.append('<li class="%s"%s>%s<span class="wd-dl-t">%s</span>%s%s</li>'
                     % (cls, ' data-wd-dl="%s"' % x["mark"] if x["mark"] else "", tags, esc(x["t"]), mark,
                        pics(x.get("pics"), x.get("shown") or x["t"])))
        h.append("</ol>")
        if e["words"]:
            h.append('<p class="wd-dent-words">In %s: <span lang="%s">%s</span></p>'
                     % (esc(G.name), esc(G.code), esc(", ".join(e["words"]))))
        h.append("</div>")
        return "".join(h)
    es = v["entries"]
    for k, e in enumerate(es[:shown]):
        parts.append(entry(e, k))
    if len(es) > shown:
        more = len(es) - shown
        parts.append('<details class="wd-dicts-more" data-wd-dicts-more><summary>%d more entr%s</summary>%s</details>'
                     % (more, "y" if more == 1 else "ies",
                        "".join(entry(e, k) for k, e in enumerate(es[shown:], shown))))
    if v.get("written"):
        parts.append(written_html(v, tl, page))
    for x in (v.get("pics_else") or []) if page else []:
        parts.append('<p class="wd-dicts-pics-else">Pictures of &ldquo;%s&rdquo;: %s</p>' % (esc(x["shown"]),
                                                                                         pics(x["pics"], x["shown"])))
    # (a word only the written entries have: their credit alone, no dictionary's under it)
    if v["entries"] or not v.get("written"):
        parts.append('<p class="wd-dim wd-dict-src" data-wd-dicts-src>%s &middot; <span class="wd-nowrap">%s</span></p>'
                     % (esc(v["source"]), esc(v["licence"])))
    if drew:
        parts.append('<p class="wd-dim wd-dict-src" data-wd-dicts-pics-credit>%s</p>' % esc(wordgen.CREDIT_SHORT))
    parts.append("</section>")
    return "".join(parts)


def fixed_html(x, key, code, gloss):
    """A meaning an AI assistant's review corrected (a0.8.11): said so wherever the word's meanings stand, with what the
    pack says and its own Take back (words.js, [data-wd-fix-back])."""
    f = x["fixed"]
    if f["outcome"] == "dropped":
        return ('<p class="wd-dicts-notin wd-fixed" data-wd-fixed>The pack also says &ldquo;%s&rdquo;: an AI assistant found it '
                'wrong, and it is not taught.%s <button type="button" class="wd-btn wd-small" data-wd-fix-back data-code="%s" '
                'data-gloss="%s" data-key="%s" data-trans="%s">Take back</button></p>'
                % (esc(f.get("was") or x["trans"]), ' <span class="wd-dim">%s</span>' % esc(f["why"]) if f.get("why") else "",
                   esc(code), esc(gloss), esc(key), esc(x["trans"])))
    return ('<p class="wd-dicts-notin wd-fixed%s" data-wd-fixed>%s &ldquo;%s&rdquo; was corrected by an AI assistant: the '
            'pack says &ldquo;%s&rdquo;.%s <button type="button" class="wd-btn wd-small" data-wd-fix-back data-code="%s" '
            'data-gloss="%s" data-key="%s" data-trans="%s">Take back</button></p>'
            % (" wd-dl-this" if x["this"] else "", "This card&rsquo;s meaning," if x["this"] else "The meaning",
               esc(x["shown"]), esc(f.get("was") or x["trans"]),
               ' <span class="wd-dim">%s</span>' % esc(f["why"]) if f.get("why") else "",
               esc(code), esc(gloss), esc(key), esc(x["trans"])))


def review_view(code, gloss):
    """The line under the pack (a0.8.11, lib/wordreview.py): how many meanings Parseh is least sure of, and how many are
    corrected; None with no pack, or nothing to say."""
    import wordreview
    got = wordreview.summary(wordstore.pair_name(code, gloss))
    return got if got and any(got.values()) else None


def written_html(v, tl, page=False):
    """The written entries of `dictionary_view` (a0.8.7, lane written-use): under their own heading, never among the
    dictionary's entries, each with the mark of the meaning the pack teaches with it, and the source's credit --
    whole on the word's page (`page`), one line after an answer and in a tapped word's cloud, the Licences beside it: an
    AI model's entry is never shown as if a dictionary had it."""
    cr = v.get("written_credit") or {}
    h = ['<div class="wd-written" data-wd-written>',
         '<p class="wd-dicts-head wd-written-head" data-wd-written-head>%s &mdash; not a published dictionary</p>'
         % esc(cr.get("name") or "Written entries (AI model)")]
    before = None                   # the entry above: a word's second entry stands under it, the word not said again
    for x in v["written"]:
        same = before is not None and before["head"] == x["head"]
        pos = "" if same and before["pos"] == x["pos"] else x["pos"]
        before = x
        cls = "wd-dl" + (" wd-dl-%s" % x["mark"] if x["mark"] else "")
        mark = ""
        if x["mark"]:
            said_m = {"this": "this card&rsquo;s meaning", "also": "also taught", "taught": "taught"}[x["mark"]]
            if page and x["n"]:
                said_m += " &middot; %d sentence%s" % (x["n"], "" if x["n"] == 1 else "s")
            mark = ' <span class="wd-dl-mark" data-wd-dl-mark="%s">%s</span>' % (x["mark"], said_m)
        h.append('<div class="wd-dent wd-went" data-wd-went>')
        said = [] if same else ['<b class="wd-dent-word" %s>%s</b>' % (tl, esc(x["head"]))]
        if pos:
            said.append('<span class="wd-dent-pos">%s</span>' % esc(pos))
        if said:
            h.append('<p class="wd-dent-head">%s</p>' % " ".join(said))
        h.append('<ol class="wd-dent-lines" lang="en" dir="ltr"><li class="%s"%s>%s<span class="wd-dl-t">%s</span>%s%s</li></ol>'
                 % (cls, ' data-wd-dl="%s"' % x["mark"] if x["mark"] else "",
                    '<span class="wd-dl-tags">(%s)</span> ' % esc(", ".join(x["labels"])) if x["labels"] else "",
                    esc(x["meaning"]),
                    ' <span class="wd-dim wd-went-note">(%s)</span>' % esc(x["note"]) if x["note"] else "", mark))
        ex = x.get("example")
        if page and ex and ex.get("text"):
            h.append('<p class="wd-went-ex"><span %s>%s</span>%s</p>'
                     % (tl, esc(ex["text"]), (' <span class="wd-dim" lang="en" dir="ltr" title="%s">&ldquo;%s&rdquo;</span>'
                                              % (esc(ex.get("ref") or ""), esc(ex["trans"]))) if ex.get("trans") else ""))
        h.append("</div>")
    # off the word's page, the readers' one line and no other (lib/written.js creditEl): who wrote, who checked, Licences
    short = "" if page else cr.get("short") or ""
    said = [esc(short)] if short else [esc(cr.get("by") or ""),
                                       '<span class="wd-nowrap">%s</span>' % esc(cr.get("licence") or "")]
    if cr.get("home"):
        said.append('<a href="%s">Licences</a>' % esc(cr["home"]))
    h.append('<p class="wd-dim wd-dict-src" data-wd-written-src>%s</p>' % " &middot; ".join(said))
    h.append("</div>")
    return "".join(h)


def look_word(code, gloss, text, closed="", key="", compound="", sentence="", at=None, read=False, mine=""):
    """A WORD OF THE EXERCISE'S SENTENCE, TAPPED (a0.8.1, workstream 5): what the reading help shows of it -- the
    headword, its part of speech, its meanings in the gloss language -- from what THIS install holds: the pair's
    practice pack first (its meanings are the gloss language's, as the door teaches them), then the dictionary
    through the reading help's own lookup (lib/lookup.py look_up: an inflected form found under its headword, a
    word an unspaced script joins to its neighbours, a short common word the pack leaves out).  Nothing is asked of
    another computer, so a device answers with its computer unreachable.

    `closed`: the key of the word the exercise asks, while it is open -- a tap that lands on it (by any of its forms)
    answers {"state": "closed"} and shows nothing, so the cloud never gives the answer away.

    `key`: the card's own word, tapped after the answer on any of its pieces (or a picture card's word) -- the pack's
    entry of that word and nothing else, so a piece of the card's compound opens the compound (دوست داشتن, "to
    love"), not the piece's own word.

    A WORD TAPPED IN A SENTENCE OPENS THE COMPOUND IT STANDS IN, FIRST, AND THEN THE WORD ALONE (a0.8.5;
    docs/words.md "A compound in a sentence"), before the answer as
    after it:
    - `compound`: the key of the compound the pack's `compound` rows put the tapped piece in (the page sends it for a
      piece it marked): its entry first, the word alone under it (`alone`);
    - else `sentence` and `at` (the tapped word's place in it, in characters): the dictionary's entries of several
      words standing there (lib/lookup.py around: تماس گرفتم is a form of تماس گرفتن; `rufe … an` of anrufen) --
      first, the word alone under it; but where the pack looked at this sentence and refused the compound (`read`:
      the sentence is the pack's, and the compound is a word of the pack with no row here, its translation did not
      carry it), the word alone first and the compound under it (`also`, with the other pieces' words);
    - with a sentence, the word alone never lists an entry of several words whose other words are not in it
      (lookup.in_sentence: گرفتم is never اندازه گرفتن in a sentence about a call).
    A compound one of whose pieces is the word asked is never offered before the answer.

    -> {"state": "ok"|"closed"|"none", "word": text, "entries": [{"head", "translit", "pos", "meanings", "from":
       "pack"|"dictionary", "key"?, "in": the meanings' language, "pieces"?: [[at, len]] where it stands}],
       "alone": [entries: the word alone, under the compound], "also": [{"with": "<the other words>", "entry"}],
       "dictionary": bool}"""
    text = (text or "").strip()[:80]
    if not text:
        raise PageError("Which word?")
    sentence = (sentence or "")[:1000]
    try:
        at = int(at) if at is not None and at != "" else None
    except (TypeError, ValueError):
        at = None
    G = languages.get_or_default(gloss)
    keys = set()

    def pack_entry(c, k, into, seen=None):
        w = wordgen._word(c, k)
        seen = keys if seen is None else seen
        if not w or k in seen:
            return None
        seen.add(k)
        # (fixes.md 29: never a meaning the exercises would not show, trans_ok's and gloss_ok's)
        meanings = [t["shown"] for t in wordgen._trans(c, k) if wordgen.trans_ok(t)] or (
            [w["gloss"]] if w.get("gloss") and wordgen.gloss_ok(w) else [])
        e = {"head": w["head"], "translit": "", "pos": w.get("pos") or "", "key": k,
             "meanings": meanings[:LOOK_MEANINGS], "from": "pack", "in": G.code}
        into.append(e)
        return e

    def hit_entry(c, h, into, seen=None):
        """A dictionary hit as an entry: the pack's own where the pack has the word (its meanings, the dictionary's
        sound and part of speech), else the dictionary's."""
        head = h.get("headword") or ""
        k = wordstore._pack_key(c, head, code) if c is not None else ""
        if c is not None and c.execute("SELECT 1 FROM word WHERE key = ?", (k,)).fetchone():
            e = pack_entry(c, k, into, seen)
            if e is not None:
                e["translit"] = e["translit"] or h.get("translit") or ""
                e["pos"] = e["pos"] or h.get("pos") or ""
            return e
        if any(x["head"] == head and x["pos"] == (h.get("pos") or "") for x in into):
            return None
        meanings, said_in = _dictionary_meanings(code, gloss, h)
        e = {"head": head, "translit": h.get("translit") or "", "pos": h.get("pos") or "",
             "meanings": meanings[:LOOK_MEANINGS], "from": "dictionary", "in": said_in}
        into.append(e)
        return e

    c = wordstore._open_pack(code, gloss)
    dictionary = False
    listed = None
    entries, alone, also = [], [], []
    no_own = None
    try:
        if c is not None and key:
            pack_entry(c, key, entries)
            if entries and mine:
                # the card's own word in a sentence of his: the meaning he gave it there, as Here
                _say_here(c, code, text, sentence, at,
                          __import__("wordsentences").filed_by_ref(code, gloss, mine, text), entries)
            if entries:
                return {"state": "ok", "word": text, "entries": entries, "alone": [], "also": [],
                        "dictionary": bool(lookup_available(code))}
        try:
            import lookup
            dictionary = bool(lookup.available(code))
        except Exception:                                     # noqa: BLE001 -- the dictionary is a help, never a fault
            lookup, dictionary = None, False
        # THE WORD ALONE: the pack's entry of it, then the dictionary's (a compound not in the sentence left out)
        if c is not None:
            pack_entry(c, wordstore._pack_key(c, text, code), alone)
        try:
            with __import__("lookupboth").panel():             # a page's answer: the lookup chosen (lib/lookupboth.py)
                res = (lookup.look_up(code, text) or {}) if dictionary else {}
        except Exception:                                     # noqa: BLE001
            res = {}
        for w in res.get("words") or ():
            if w.get("listed") and not listed:
                listed = w["listed"]                          # a list of sounds' (a0.8.5): this computer's lists
            hits = w.get("hits") or ()
            if sentence:
                hits = lookup.in_sentence(code, list(hits), sentence, text)
            for h in hits[:LOOK_ENTRIES]:
                hit_entry(c, h, alone)
        if closed and (closed in keys or wordstore._base(closed) in keys):
            return {"state": "closed", "word": text, "entries": [], "alone": [], "also": [],
                    "dictionary": dictionary}

        def asks_closed(k, words):
            if not closed or c is None:
                return False
            if k and (k == closed or wordstore._base(k) == wordstore._base(closed)):
                return True
            return any(wordstore._pack_key(c, x, code) in (closed, wordstore._base(closed)) for x in words)

        # THE COMPOUND THE PACK MARKED (its `compound` row): its entry first, the word alone under it
        if compound and c is not None and not asks_closed(compound, ()):
            seen = set()                                          # its own name: `mine` is a sentence's ref
            e = pack_entry(c, compound, entries, seen)
            if e is not None:
                if dictionary:
                    try:
                        h = lookup.entry_of(code, e["head"])
                    except Exception:                             # noqa: BLE001
                        h = None
                    if h:
                        e["translit"] = e["translit"] or h.get("translit") or ""
                        e["pos"] = e["pos"] or h.get("pos") or ""
        # WHAT THE PACK FILED HERE (a0.8.5): the pack's sentence
        # row whose form covers the tapped word.  A piece written apart («می دانم», «گربه ای») is filed whole under its
        # word: a tap on either piece opens that word first, both pieces lit, the word alone under it
        here = _filed_here(c, sentence, at) if (c is not None and sentence and at is not None) else None
        if here is None and sentence and at is not None:
            # A SENTENCE OF HIS (a0.8.5, point 6): the word he tied there, with the meaning he chose or typed
            here = __import__("wordsentences").filed_here(code, gloss, sentence, at)
        if here is None and mine:
            # tapped with its sentence's ref (the card's own word, or a word of an earlier sentence): his link by the
            # word as written
            here = __import__("wordsentences").filed_by_ref(code, gloss, mine, text)
        if here and not entries and here["key"] not in keys and _apart(here) \
                and wordstore._pack_key(c, text, code) != here["key"]:
            if asks_closed(here["key"], ()):
                return {"state": "closed", "word": text, "entries": [], "alone": [], "also": [],
                        "dictionary": dictionary}
            pack_entry(c, here["key"], entries, set())
        # ELSE THE DICTIONARY, BY THE NEIGHBOURS (part E): the entries of several words standing here
        if not entries and dictionary and sentence and at is not None:
            try:
                found = lookup.around(code, sentence, at, len(text))
            except Exception:                                     # noqa: BLE001
                found = []
            cents = []
            for f in found:
                if asks_closed("", f["words"]):
                    continue          # a piece of it is the word asked: never before the answer
                e = hit_entry(c, f["hit"], cents, set())
                if e is None:
                    continue
                if any(x["head"] == e["head"] for x in cents[:-1]):
                    cents.pop()
                    continue
                e["pieces"] = f["pieces"]
                e["_with"] = " ".join(x for x in f["words"] if x != text) or " ".join(f["words"])
            cents = cents[:LOOK_ENTRIES]
            if cents and read and any(x["from"] == "pack" for x in cents):
                # the pack looked at this sentence and refused it: the word alone first, the compound under it
                for x in cents:
                    also.append({"with": x.pop("_with"), "entry": x})
            else:
                for x in cents:
                    x.pop("_with", None)
                entries = cents
        # ELSE THE SENTENCE'S UNITS (a0.8.7): where neither the pack nor `around`
        # gave an entry of several words, the units the book's panel shows (lib/lookupunits.py), read once a sentence
        if sentence and at is not None and dictionary and not also \
                and not any(len(x["head"].split()) > 1 for x in entries):
            units = _units_here(code, sentence, at, len(text))
            cents = []
            for u in units:
                pieces = [sentence[a:b] for a, b in u["pieces"]]
                if asks_closed("", pieces) or asks_closed("", u.get("words") or ()):
                    continue          # a piece of it is the word asked: never before the answer
                e = hit_entry(c, u["hit"], cents, set())
                if e is None:
                    continue
                if any(x["head"] == e["head"] for x in cents[:-1]) or any(x["head"] == e["head"] for x in entries):
                    cents.pop()
                    continue
                e["pieces"] = [[a, b - a] for a, b in u["pieces"]]
                e["_with"] = " ".join(x for x in pieces if x != text) or " ".join(pieces)
            cents = cents[:LOOK_ENTRIES]
            if cents and read and any(x["from"] == "pack" for x in cents):
                # the pack read this sentence and refused it, as `around`'s: the word first, the unit under it
                for x in cents:
                    also.append({"with": x.pop("_with"), "entry": x})
            elif cents:
                for x in cents:
                    x.pop("_with", None)
                # the word the pack filed here stays, under the unit (the word alone after it, as for a compound)
                alone = entries + [x for x in alone if x["head"] not in {y["head"] for y in entries}]
                entries = cents
        if entries:
            heads = {x["head"] for x in entries}
            alone = [x for x in alone if x["head"] not in heads]
        if also:
            # AN ENTRY UNDER `also` WITH THE WORD'S OWN HEADWORD («شده» in «بهتر
            # شده است», a verb group of شدن) is the word's own entry: the word alone keeps it, and it leaves `also`
            # (it once took the word alone away and the tap said "none" while it held the entry)
            own = {x["head"] for x in alone}
            also = [x for x in also if x["entry"]["head"] not in own]
            heads = {x["entry"]["head"] for x in also}
            alone = [x for x in alone if x["head"] not in heads]
        if c is not None and sentence and at is not None:
            _say_here(c, code, text, sentence, at, here, entries + alone)
            no_own = _no_translation(c, code, text)
        elif c is not None and here and here.get("shown"):
            _say_here(c, code, text, sentence, at, here, entries + alone)       # his sentence, tapped by its ref
    finally:
        if c is not None:
            c.close()
    if not entries:
        entries, alone = alone, []
    # A LIST OF SOUNDS (a0.8.5, lib/soundlist.py): an entry of the word that no dictionary gives a sound takes the
    # list's, saying whose ("translit_from"); a word with no entry at all says the list's sound alone ("listed"), the
    # page drawing it with the one source mark and "no meaning"
    if listed:
        for e in entries + alone:
            if not e.get("translit") and e.get("head") == text:
                e["translit"], e["translit_from"] = listed["sound"], listed["source"]["name"]
    state = "ok" if entries else "none"
    out = {"state": state, "word": text, "entries": entries[:LOOK_ENTRIES], "alone": alone[:LOOK_ENTRIES],
           "also": also[:LOOK_ENTRIES], "dictionary": dictionary}
    if listed and not entries:
        out["listed"] = {"sound": listed["sound"], "alts": [a["sound"] for a in listed.get("alts") or ()],
                         "from": listed["source"]["name"]}
    if no_own:
        out["no_own"] = no_own
    return out


def look_both(code, gloss, text, which=None, key="", **kw):
    """look_word's answer with BOTH LOOKUPS AT HAND (a0.8.7, the owner's order: from every place that shows a lookup;
    lib/lookupboth.py), before the answer as after it: `both` {"lookups", "words", "also"?} is this same tap as
    lib/lookupboth.js reads it, `which` "other" (or the choice "both") adding what the other lookup finds.  The other
    lookup goes through look_word too, so the word the exercise asks stays closed there (`also` {"closed": true},
    never what it found).  The card's own word is answered by its key, which asks no lookup: there the lookups are
    asked for the word as the sentence writes it."""
    import lookupboth

    def row(e):
        return {"headword": e["head"], "translit": e.get("translit") or "", "pos": e.get("pos") or "",
                "meanings": e.get("meanings") or [],
                "entry": "|".join([e["head"], e.get("pos") or ""] + list(e.get("meanings") or ()))}

    def once():
        a = look_word(code, gloss, text, **kw)
        found = list(a.get("entries") or ()) + list(a.get("alone") or ()) + [x["entry"] for x in a.get("also") or ()]
        return {"got": a, "words": [{"i": 0, "word": a.get("word") or text, "hits": [row(e) for e in found]}]}

    def part(a):
        return {"closed": True, "words": []} if a["got"].get("state") == "closed" else {"words": a["words"]}

    b = lookupboth.answer(code, "other" if which == "other" else None, once, part, within=lookupboth.panel)
    got = look_word(code, gloss, text, key=key, **kw) if key else b["got"]
    st = b["lookups"]
    if got.get("state") != "closed" and b["got"].get("state") != "closed" and st["has"] and st["reads"]:
        got["both"] = {k: b[k] for k in ("lookups", "words", "also") if k in b}
    return got


def _units_here(code, sentence, at, n):
    """The sentence's SURE units of several words that cover the tapped word, as the book's panel reads them
    (lib/lookupunits.py: one reading a sentence, cached there), each with its bilingual dictionary hit:
    [{"hit", "pieces": [(a, b)], "words"}].  Only a unit units is sure of (`sure` not False: the panel's surface
    reading of an unsure Persian unit is not taken here) and with its OWN entry: a unit carrying `passive_of` (X شدن
    read from the X کردن entry: «خاموش شد» is "went out", never خاموش کردن "turn off") is left out, as is a name.
    Nothing where units cannot read (no dictionary): the tap as before."""
    try:
        import lookupunits
        if not lookupunits.ON:
            return []
        units = lookupunits._units(code, unicodedata.normalize("NFC", sentence), None, None) or []
    except Exception:                                         # noqa: BLE001 -- a help, never a fault
        return []
    a, b = at, at + max(1, n)
    out = []
    for u in units:
        if u.get("kind") not in lookupunits.MULTI or len(u.get("pieces") or ()) < 2 or u.get("sure") is False \
                or not u.get("entry") or u.get("passive_of") or not lookupunits._overlaps(u["pieces"], a, b):
            continue
        try:
            hit = lookupunits._hit(code, u["entry"])
        except Exception:                                     # noqa: BLE001
            hit = None
        if hit:
            out.append({"hit": hit, "pieces": [tuple(x) for x in u["pieces"]], "words": list(u.get("words") or ())})
    return out


def _filed_here(c, sentence, at):
    """The pack's row of `sentence` whose form covers the place `at` (the longest: a piece written apart is filed
    whole, «می دانم» under دانستن) -> {"key", "trans", "at", "len", "form"}, or None where the pack keeps no such
    sentence.  (A scan of `sent` by its text: about 10 ms on a full fa-en pack.)"""
    try:
        rows = c.execute("SELECT key, trans, at, len, form FROM sent WHERE src = ?", (sentence,)).fetchall()
    except sqlite3.Error:
        return None
    best = None
    for k, trans, a, n, form in rows:
        if a <= at < a + max(1, n) and (best is None or n > best["len"]):
            best = {"key": k, "trans": trans or "", "at": a, "len": n, "form": form or ""}
    return best


def _apart(here):
    """A ONE-WORD word the sentence writes in pieces (a prefix or an ending apart: «می دانم» دانستن), not a compound
    of several words (تماس گرفتن), whose tap has its own rules (the compound-gloss brief)."""
    return len(here["form"].split()) > 1 and " " not in here["key"].strip()


def _say_here(c, code, text, sentence, at, here, entries):
    """D: the meaning the word has in THIS sentence (the pack filed the sentence under it), first among the entry's
    meanings, as `here`; what the analyzer read the word as here, where the pack keeps that (`role`, a0.8.5: kept only
    where its reading agreed with the pack's filing), in the dictionary's own words, as `role`.  Neither is said
    without the pack's word for it: no claim from a guess.  A piece written apart (C): its word's entry says the
    pieces are one form (`one_form`) and lights them (`pieces`), whichever piece was tapped."""
    if here and _apart(here):
        for e in entries:
            if e.get("from") == "pack" and e.get("key") == here["key"] and not e.get("pieces"):
                e["pieces"] = [[here["at"], here["len"]]]
                e["one_form"] = here["form"]
    if here and here.get("shown"):
        # his own sentence: the meaning he gave this word there, said as the pack's filing is
        for e in entries:
            if e.get("from") == "pack" and e.get("key") == here["key"]:
                e["here"] = here["shown"]
                e["meanings"] = [here["shown"]] + [m for m in e["meanings"] if m != here["shown"]]
                break
        return
    if here and here["trans"]:
        for e in entries:
            if e.get("from") != "pack" or e.get("key") != here["key"]:
                continue
            shown = next((t["shown"] for t in wordgen._trans(c, here["key"])
                          if t["trans"] == here["trans"] and wordgen.trans_ok(t)), None)
            if shown:
                e["here"] = shown
                e["meanings"] = [shown] + [m for m in e["meanings"] if m != shown]
            break
    try:
        rows = c.execute("SELECT at, len, key, pos FROM role WHERE src_h = ?",
                         (wordgen.sentence_hash(sentence),)).fetchall()
    except sqlite3.Error:
        return
    import wordsound                                           # noqa: E402
    for a, n, k, pos in rows:
        if a <= at < a + max(1, n):
            for e in entries:
                if e.get("from") == "pack" and e.get("key") == k and wordsound.pos_said(pos):
                    e["role"] = wordsound.pos_said(pos)
            break


def _no_translation(c, code, text):
    """D: a word the pack does not teach whose sentences give it no translation of its own (را, the object's mark):
    the `role` row the build kept for its spelling, where the analyzer read it as its one dictionary class ->
    {"word", "pos": in the dictionary's own words}, else None."""
    import lookup                                              # noqa: E402
    import wordsound                                           # noqa: E402
    L = languages.get_or_default(code)
    f = lookup._fold(lookup._bare(text, L), L)
    try:
        r = c.execute("SELECT pos FROM role WHERE src_h = 0 AND at = -1 AND key = ?", (f,)).fetchone()
    except sqlite3.Error:
        return None
    return {"word": text, "pos": wordsound.pos_said(r[0])} if r and wordsound.pos_said(r[0]) else None


def lookup_available(code):
    try:
        import lookup
        return lookup.available(code)
    except Exception:                                         # noqa: BLE001 -- the dictionary is a help, never a fault
        return False


def _dictionary_meanings(code, gloss, hit):
    """A dictionary entry's meanings in the gloss language where the dictionary has them: its senses when they are
    written in it (Wiktionary's are English), an English entry's translation table into the gloss language (C10),
    else its senses as they are, with the language they are in said (`in`)."""
    import lookup
    said = lookup.senses_language(code) or "en"
    G = languages.get_or_default(gloss)
    if said.split("-")[0] != G.code.split("-")[0] and hit.get("entry") is not None:
        words = []
        for t in lookup.translations(code, hit["entry"], G.code):
            if t["word"] not in words:
                words.append(t["word"])
        if words:
            return words, G.code
    return list(hit.get("senses") or []), said


def word_href(pair, key):
    """A word's page, relative to the study page (…/<pair>/study): word/<file>."""
    return "word/" + wordstore.file_of(wordstore._base(key))[:-len(".json")]


def _filter_of(q):
    """A study filter from a request: level, levels ("2-3", or the levels ticked: "1,3", a list), topic, added,
    below, only (a book's or a video's topic asked only with its own sentences, a0.8.1 workstream 10)."""
    f = {}
    lv = str(q.get("level") or "").strip()
    if re.fullmatch(r"[1-9]", lv):
        f["level"] = int(lv)
    raw = q.get("levels")
    raw = ",".join(str(x) for x in raw) if isinstance(raw, list) else str(raw or "").strip()
    rng = re.fullmatch(r"([1-9])-([1-9])", raw)
    if rng:
        a, b = sorted((int(rng.group(1)), int(rng.group(2))))
        f.pop("level", None)
        f["levels"] = list(range(a, b + 1))
    elif re.fullmatch(r"[1-9](,[1-9])*", raw):
        # THE LEVELS TICKED, several at once (the owner, 7 December): none ticked is no `levels` at all, every level
        f.pop("level", None)
        f["levels"] = sorted({int(x) for x in raw.split(",")})
    if q.get("only") in (True, "1", 1):
        f["only"] = True
    topic = str(q.get("topic") or "").strip()
    if topic == "added":
        f["added"] = True
    elif topic:
        f["topic"] = topic[:200]
    if q.get("added") in (True, "1", 1):
        f["added"] = True
    if q.get("below") in (True, "1", 1):
        f["below"] = True
    return f


# ---------------------------------------------------------------- copy into a deck (Keep this one before a0.8.0)

def decks_of(code):
    import decks
    L = languages.get(code)
    return {"ok": True, "default": default_deck_name(L.code),
            "decks": [{"folder": d["folder"], "slug": d["slug"], "name": d["name"], "lang": d["lang"]}
                      for d in decks.list_decks(lang=L.code)]}


def default_deck_name(code):
    return "Words · %s" % languages.get(code).name


def _pictures(markdown):
    return sorted(set(int(x) for x in re.findall(r"images/arasaac-([0-9]{1,7})\.png", markdown or "")))


def _pictures_here(markdown, footnotes, search):
    """COPY WHAT EXISTS, CREDIT ONLY WHAT IS COPIED.  -> (markdown, footnotes, [(pid, file)]).

    A picture that is not on this disk is taken out of the exercise where it is a
    hint (an `image:` line); where the exercise IS its pictures (a picture card, a
    picture choice) it cannot be kept, and says why.  The ARASAAC line of the
    footnotes then names the pictures copied, and goes when none was."""
    here, gone = [], []
    for pid in _pictures(markdown):
        found = search.picture(pid) if search else None
        (here if found else gone).append((pid, found))
    for pid, _f in gone:
        hint = re.compile(r"^image: images/arasaac-%d\.png\n" % pid, re.M)
        markdown = hint.sub("", markdown)
        if "images/arasaac-%d.png" % pid in markdown:
            raise PageError("Its pictures are not on this computer: get them first "
                            "(Settings → Pictograms), or keep another exercise.", 409)
    lines = [ln for ln in footnotes.split("\n") if not ln.startswith("[^p]:")]
    if here:
        credit = re.search(r"^\[\^p\]: Pictograms? [0-9, ]+\. (.*)$", footnotes, re.M)
        tail = credit.group(1) if credit else wordgen.CREDIT_SHORT
        lines.append("[^p]: Pictogram%s %s. %s" % ("s" if len(here) > 1 else "",
                                                  ", ".join(str(p) for p, _f in here), tail))
    else:
        markdown = markdown.replace("[^p]", "")
    return markdown, "\n".join(lines), here


def keep(code, gloss, body):
    """Copy a generated exercise into an ordinary deck of the Exercises door, its
    origin in its footnotes (and in the item's origin, which the deck shows as
    its title).  The deck: the one named by folder and slug, or a new one with
    the name given (default "Words · <language>", found again when it exists)."""
    import decks
    L = languages.get(code)
    markdown, footnotes = body.get("markdown"), body.get("footnotes") or ""
    if body.get("unit") and body.get("ref") and not markdown:
        ex = exercise_for_sentence(code, gloss, str(body["unit"]), str(body["ref"]))
        markdown, footnotes = ex["markdown"], ex.get("footnotes") or ""
    if not isinstance(markdown, str) or not markdown.strip() or len(markdown) > 20000 \
            or not isinstance(footnotes, str) or len(footnotes) > 5000:
        raise PageError("which exercise?")
    folder, slug = body.get("folder"), body.get("slug")
    if not (isinstance(folder, str) and isinstance(slug, str) and folder and slug):
        name = str(body.get("name") or default_deck_name(L.code)).strip()[:120] or default_deck_name(L.code)
        found = [d for d in decks.list_decks(lang=L.code) if d["name"] == name]
        deck = found[0] if found else decks.create_deck(name, L.code)
        folder, slug = deck["folder"], deck["slug"]
    try:
        deck = decks.get_deck(folder, slug)
    except decks.NotFound:
        raise PageError("that deck is not here any more", 404)
    if deck["lang"] != L.code:
        raise PageError("that deck is in another language")
    # the pictogram goes into the deck as the deck's own picture, as the exercise form copies one
    try:
        import arasaacsearch
    except ImportError:                                        # pragma: no cover
        arasaacsearch = None
    markdown, footnotes, pictures = _pictures_here(markdown, footnotes, arasaacsearch)
    for pid, found in pictures:
        with open(found, "rb") as fh:
            final = decks.add_image(folder, slug, "arasaac-%d.png" % pid, fh.read())
        if final != "arasaac-%d.png" % pid:
            markdown = markdown.replace("images/arasaac-%d.png" % pid, "images/" + final)
    title = "Words: %s glossed in %s" % (L.name, languages.get(gloss).name)
    try:
        made = decks.add_item(folder, slug, markdown, footnotes, origin={"title": title})
    except decks.Conflict:
        return {"ok": True, "state": "already", "deck": {"folder": folder, "slug": slug, "name": deck["name"]}}
    except decks.DeckError as e:
        raise PageError(str(e))
    return {"ok": True, "state": "kept", "item": made.get("id"), "warnings": made.get("warnings") or [],
            "deck": {"folder": folder, "slug": slug, "name": deck["name"],
                     "url": "/exercises/deck/%s/%s/" % (folder, slug)}}


def exercise_for_sentence(code, gloss, unit, ref):
    """An exercise of `unit` made from the one sentence `ref` (a word's page's Copy into a deck…): every other
    sentence of the word is avoided, so wordgen has that one to use."""
    word = wordstore._base(unit)
    c = wordstore._open_pack(code, gloss)
    if c is None:
        raise PageError("the pair has no practice pack", 409)
    try:
        refs = [r for (r,) in c.execute("SELECT ref FROM sent WHERE key = ?", (word,))]
        if ref not in refs:
            raise PageError("that sentence is not the word's", 404)
        cfg = wordstore.settings(code, gloss)
        d = wordstore.pair_dir(code, gloss)
        sched = wordstore._read_sched(d, unit)
        ex = wordgen.make(c, unit, sched, wordstore.gen_cfg(cfg), set(), seed="keep|%s|%s" % (unit, ref),
                          avoid=set(refs) - {ref})
    finally:
        c.close()
    if ex is None or ex.get("sentence") != ref:
        raise PageError("no exercise can be made of that sentence", 409)
    return ex


# ---------------------------------------------------------------- the pages

def _shell(title, where, body, script=True, attrs="", extra=""):
    # (lib/tasklist.js before lib/words.js: a drawing made before it was here followed no download, and never asked again)
    import mobile
    return """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(title)s &mdash; %(app)s</title>
%(apphead)s
<link rel="stylesheet" href="/lib/parseh.css">
<link rel="stylesheet" href="/lib/langs.css">
<link rel="stylesheet" href="/lib/mobile.css">
<link rel="stylesheet" href="/lib/words.css">
<script src="/lib/parseh.js"></script>
<script>%(sizejs)s</script>
<script src="/lib/tasklist.js" defer></script>
%(script)s
%(extra)s
</head><body class="index wd-page" data-mobile-page%(attrs)s>
<div class="parseh-bar" data-layout="browser">
  <a class="home" href="/"><span class="glyph" lang="fa">&#x67E;</span><span class="word">%(app)s</span></a>
  <span class="where">%(where)s</span>
  <span class="sp"></span>
  %(modes)s
  <button type="button" data-parseh-theme title="theme">&#9680;</button>
</div>
<div class="parseh-bar m-bar" data-layout="mobile">
  <a class="home" href="/"><span class="glyph" lang="fa">&#x67E;</span><span class="word">%(app)s</span></a>
  <span class="m-where">%(mwhere)s</span>
  <span class="sp"></span>
  %(modes)s
  <button type="button" data-parseh-theme title="theme">&#9680;</button>
</div>
<main class="wd-main">
%(body)s
</main>
</body></html>
""" % {"title": esc(title), "app": APP, "apphead": mobile.app_head(), "modes": mobile.mode_switch(),
       "where": esc(where), "mwhere": esc(title), "body": body, "attrs": attrs,
       "script": '<script src="/lib/words.js" defer></script>' if script else "", "sizejs": _size_js(),
       "extra": extra}


def _size_js():
    """The one size function of the reading help (lib/lookuppage.py SIZE_JS), in the Words door's pages too."""
    import lookuppage
    return lookuppage.SIZE_JS


def _last_known(*keys):
    import lastknown
    return lastknown.tag(*keys)


def _keep():
    """The card "Backup and export" (a0.8.11, lib/wordskeep.py): its place and its script."""
    import wordskeep
    return wordskeep


def door_page(why="", want=""):
    """/words/: the door; words.js draws the chooser and the languages, and sends a chosen one to its pair.
    `why`: the address asked for a pair that cannot be (refusal); the door then stays, its chooser first with
    that line above it, starting from `want` (the language the address asked to learn, when it is one)."""
    attrs = ""
    if why:
        attrs = ' data-why="%s" data-want="%s"' % (esc(why), esc(want))
    return _shell("Words", "words", """<h1 class="idx">words</h1>
<p class="wd-line">Vocabulary by level and topic, from sentences people translated.</p>
<div id="wd-root" data-words-page="door"%s><p class="wd-dim">Loading&hellip;</p></div>
%s
<noscript><p class="sub">This page is drawn by a script, and this browser is not running it.</p></noscript>
<script id="langs-json" type="application/json">%s</script>
%s""" % (attrs, _keep().card(), json.dumps(languages.chips(), ensure_ascii=False).replace("<", "\\u003c"),
         _last_known("words-overview")), extra=_keep().TAGS)


def pair_page(code, gloss):
    L, G = languages.get(code), languages.get(gloss)
    title = "Words: %s" % L.name
    # up to the list of every language (?all): /words/ alone sends the hub's chosen language straight back here
    return _shell(title, "words", """<h1 class="idx"><a href="%(base)s/?all" class="wd-up">Words</a> &middot;
<span lang="%(code)s" dir="%(dir)s">%(native)s</span>%(also)s</h1>
<div class="wl-mine" data-wl-mine data-code="%(key)s" data-gloss="%(gloss)s" hidden></div>
<div id="wd-root" data-words-page="pair" data-code="%(key)s" data-gloss="%(gloss)s" data-lang-name="%(name)s"
 data-gloss-name="%(gname)s"><p class="wd-dim">Loading&hellip;</p></div>
<div class="wd-tasks" data-wd-tasks hidden></div>
%(keep)s
<script id="langs-json" type="application/json">%(langs)s</script>
%(lastknown)s""" % {
        "base": BASE, "code": esc(L.code), "dir": esc(L.dir), "native": esc(L.native), "name": esc(L.name),
        # the English name after the language's own, in brackets, only when they differ: "Italiano (Italian)",
        # "English" (a0.8.5, the UI review D6: "ITALIANO ITALIAN" ran the two together)
        "also": "" if (L.native or "").strip().casefold() == (L.name or "").strip().casefold() else " (%s)" % esc(L.name),
        "key": esc(L.key), "gloss": esc(G.code), "gname": esc(G.name), "keep": _keep().TAGS + "\n" + _keep().card(code, gloss),
        # the pair as the last launch knew it, drawn before the fresh state comes (lib/lastknown.py; app mode only)
        "lastknown": _last_known("words-state:" + wordstore.pair_name(code, gloss)),
        "langs": json.dumps(languages.chips(), ensure_ascii=False).replace("<", "\\u003c")},
        extra=_wordlist_tags() + \
        '<script src="/lib/jobs.js" defer></script><script src="/lib/glossreview.js" defer></script>')


def _wordlist_tags():
    import wordlist
    return wordlist.TAGS


def sentences_in_order(code, gloss, key, sents):
    """THE WORD'S SENTENCES IN THE LIST'S ORDER (a0.8.5, the books-first brief B1 and D): his own books and videos
    first, then the others as the draw falls along them (wordgen.sentence_order, with the word's history and the
    words the learner has met).  wordstore.word_page is left as it returns; the order is put here.  A sentence the
    pack does not hold any more keeps its place after the others."""
    if len(sents) < 2:
        return sents
    c = wordstore._open_pack(code, gloss)
    if c is None:
        return sents
    try:
        rows = wordgen._sentences(c, key)
    finally:
        c.close()
    d = wordstore.pair_dir(code, gloss)
    with wordstore._lock(d):
        every = wordstore._schedules(d)
    history = sorted((h for k, x in every.items() if wordstore._base(k) == key
                      for h in x.get("history") or [] if isinstance(h, dict)), key=lambda h: h.get("at") or "")
    place = {r["ref"]: i for i, r in enumerate(wordgen.sentence_order(rows, history, wordstore._studied(every)))}
    return sorted(sents, key=lambda x: place.get(x.get("ref"), len(place)))


def word_page(code, gloss, key, studio_base="/studio", now=None):
    """A word's page, written here: its senses, its schedule, its sentences and where each came from."""
    L, G = languages.get(code), languages.get(gloss)
    # `now`: the request's time (the handler passes it), for Study again's `again_moot`; None reads no clock
    w = wordstore.word_page(code, gloss, key, now=now)
    if w.get("state") == "unknown":
        raise PageError("the door does not know that word", 404)
    tl = 'lang="%s" dir="%s"' % (esc(L.code), esc(L.dir))
    # A WAY BACK (a0.8.5, the UI review F2): "← Italian", or "← Your words" when the word was opened from there
    # (lib/wordlist.js turns it, from the page it came from)
    parts = ['<p class="wd-back-line"><a class="wd-back" href="%s" data-wd-back-pair>&larr; %s</a></p>'
             % (esc(pair_url(code, gloss)), esc(L.name)),
             '<h1 class="idx">%s &middot; <span class="wd-head-word" %s>%s</span></h1>'
             % (esc(L.name), tl, esc(w.get("head") or w["key"]))]
    facts = []
    if w.get("pos"):
        facts.append(esc(w["pos"]))
    if w.get("level"):
        facts.append("level %d" % w["level"])
    if w.get("rank"):
        facts.append("rank %d" % w["rank"])
    if w.get("gloss"):
        facts.append("&ldquo;%s&rdquo;" % esc(w["gloss"]))
    if facts:
        parts.append('<p class="wd-line">%s</p>' % " &middot; ".join(facts))
    if w.get("state") == "no pack":
        parts.append('<p class="wd-warn">This pair has no practice pack now: what the door knows of the word '
                     'comes back when it is built again.</p>')
    senses = w.get("senses") or []
    # "IN THE DICTIONARY" IN PLACE OF THE BARE SENSES (a0.8.5, the meanings brief H): every entry, each taught line
    # with its sentences and "a unit of its own"; a pack built before keeps the list it had
    dv = dictionary_view(code, gloss, w["key"]) if w.get("state") != "no pack" else None
    if dv:
        parts.append(dictionary_html(dv, code, gloss, page=True, studio_base=studio_base))
        senses = []
    if senses:
        parts.append('<h2 class="wd-h2">Senses</h2><ul class="wd-list">')
        for s in senses:
            parts.append('<li><b>%s</b> <span class="wd-dim">&middot; %d sentence%s%s</span></li>'
                         % (esc(s.get("shown") or s.get("trans")), s.get("n") or 0, "" if s.get("n") == 1 else "s",
                            " &middot; a unit of its own" if s.get("unit", "").count("|") else ""))
            if s.get("fixed"):
                parts.append("<li>%s</li>" % fixed_html(dict(s, this=False), w["key"], code, gloss))
        parts.append("</ul>")
    parts += [fixed_html(t, w["key"], code, gloss) for t in w.get("dropped") or ()]
    parts.append('<h2 class="wd-h2">Schedule</h2>')
    units = w.get("units") or []
    if not units:
        rank = wordstore.placement_rank(code, gloss)
        if rank and w.get("rank") and w["rank"] <= rank:
            # COUNTED AS KNOWN by the placement test (a0.8.4, lib/wordlist.py): no schedule to forget; "Study it"
            parts.append('<p class="wd-line" data-wl-known>Counted as known by the placement test: never asked. '
                         '<button type="button" class="wd-btn" data-wl-study="%s">Study it</button></p>'
                         % esc(w["key"]))
        else:
            parts.append('<p class="wd-dim">Not studied yet.</p>')
    else:
        parts.append('<ul class="wd-list">')
        corrected = {s["trans"]: s["shown"] for s in w.get("senses") or () if s.get("fixed")}
        for u in units:
            bits = [esc(u["stage"])]
            if u.get("retired"):
                bits = ["retired (%s)" % esc(u["retired"])]
            if u.get("due") and not u.get("retired"):
                bits.append("due %s" % esc(when_said(u["due"], ahead=True)))
            if u.get("level"):
                bits.append("level %d" % u["level"])
            bits.append("%d answer%s" % (u["answers"], "" if u["answers"] == 1 else "s"))
            if isinstance(u.get("added"), dict):
                bits.append("added by you %s" % esc(on_day(when_said(u["added"].get("at") or ""))))
            name = u["key"].partition("|")[2]
            name = corrected.get(name, name)
            # a sense of its own is forgotten alone from here (a0.8.4); the whole word by the button below
            one = (' <button type="button" class="wd-btn wd-small" data-wl-forget="%s" data-unit="%s">Forget this '
                   'sense</button>' % (esc(w["key"]), esc(u["key"]))) if name and len(units) > 1 else ""
            # the part of speech, where the word is studied as two (a0.8.5, the seven points B: the card says it too)
            pl = pos_label(code, gloss, u["key"]) if not u.get("retired") else ""
            said = ('<b>%s</b>' % esc(name) if name else "") + \
                (' <span class="wd-pos" data-wd-pos="%s">%s</span>' % (esc(pl), esc(pl)) if pl else "")
            parts.append("<li>%s%s%s</li>" % (said + ": " if said else "", " &middot; ".join(bits), one))
        parts.append("</ul>")
    parts.append(again_line(w.get("key") or "", units, moot=bool(w.get("again_moot"))))
    parts.append(form1_line(w.get("key") or "", any(u.get("form1") for u in units if not u.get("retired"))))
    # SETS OF YOUR OWN (a0.8.4): the sets the word is in, "Remove from this set", "Add to a set…" (lib/wordlist.js)
    parts.append('<h2 class="wd-h2">Your sets</h2><div class="wl-word-sets" data-wl-sets data-key="%s" data-head="%s">'
                 '<p class="wd-dim">Loading&hellip;</p></div>' % (esc(w.get("key") or ""), esc(w.get("head") or "")))
    sents = sentences_in_order(code, gloss, w.get("key") or key, w.get("sentences") or [])
    parts.append('<h2 class="wd-h2">Sentences</h2>')
    if not sents:
        parts.append('<p class="wd-dim">The door has no sentence for this word: it is studied as a card.</p>')
    unit = units[0]["key"] if units else w["key"]
    for s in sents:
        o = s.get("origin") or {}
        # a sentence with no translation says so where the translation would be, in the page's own language
        dst = ('<p class="wd-dst" lang="%s" dir="%s">%s</p>' % (esc(G.code), esc(G.dir), esc(s["dst"]))
               if s.get("dst") else '<p class="wd-dst wd-dim" data-no-translation>No translation: the '
               'exercise shows the meaning from the dictionary.</p>')
        parts.append('<div class="wd-sent%s" data-ref="%s"><p %s class="wd-src">%s</p>%s'
                     '<p class="wd-origin">%s</p><p class="wd-acts">%s</p></div>'
                     % (" wd-blocked" if s.get("blocked") or s.get("left_out") else "", esc(s["ref"]), tl,
                        esc(s["src"]), dst, origin_html(o),
                        "Marked as a bad sentence: never used." if s.get("blocked") else
                        # a book or a video switched off on the pair's page (a0.8.3, item 8)
                        '<span data-left-out>Left out with “%s”: never asked while it is off.</span>'
                        % esc(s["left_out"]) if s.get("left_out") else
                        '<button type="button" class="wd-btn" data-keep-ref="%s" data-unit="%s">Copy into a deck…</button>'
                        % (esc(s["ref"]), esc(unit))))
    topics = w.get("topics") or []
    if topics:
        said = w.get("topic_titles") or {}
        parts.append('<h2 class="wd-h2">Topics</h2><p>%s</p>' % ", ".join(
            '<bdi>%s</bdi>' % esc(said.get(t) or topic_name(t)) for t in topics))
    if units:
        # FORGET THIS WORD AT THE FOOT, ALONE (a0.8.5, the UI review E1): not between the schedule and the choices
        parts.append('<p class="wd-line wd-foot-danger"><button type="button" class="wd-btn wl-danger" data-wl-forget="%s">'
                     'Forget this word</button></p>' % esc(w["key"]))
    body = "\n".join(parts)
    return _shell("%s · %s" % (w.get("head") or w["key"], L.name), "words",
                  '<div id="wd-root" data-words-page="word" data-code="%s" data-gloss="%s" data-lang-name="%s" '
                  'data-gloss-name="%s" data-pair-url="%s">%s</div>' % (esc(L.key), esc(G.code), esc(L.name),
                                                                        esc(G.name), esc(pair_url(code, gloss)), body),
                  extra=_wordlist_tags())


_ADDED_ON = re.compile(r"\bAdded by you on (\d{4}-\d{2}-\d{2})(?:[T ][\d:.]+Z?)?")


def _dates_said(ex):
    """An exercise's "Added by you on 2026-12-15" (lib/wordgen.py writes it so, in the origin and in the notes) said
    as every date in Words is (when_said, a0.8.5, the UI review E4): "Added by you 3 days ago", "… on 17 Nov"."""
    def said(m):
        return "Added by you " + on_day(when_said(m.group(1)))

    def walk(v):
        if isinstance(v, str):
            return _ADDED_ON.sub(said, v) if "Added by you on" in v else v
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items()}
        if isinstance(v, list):
            return [walk(x) for x in v]
        return v
    return walk(ex)


MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def when_said(iso, ahead=False, now=None):
    """A date as the learner reads it everywhere in Words (a0.8.5, the UI review E4; lib/wordlist.js dayOf, daysAgo,
    backSaid): "today", "yesterday" or "3 days ago" (`ahead`: "now", "tomorrow", "in 3 days"), else "17 Nov", with the
    year only when it is not this one.  Never 2026-12-14."""
    import datetime as dt
    try:
        d = dt.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return ""
    now = now or dt.datetime.now(d.tzinfo) if d.tzinfo else (now or dt.datetime.now())
    if d.tzinfo:
        d = d.astimezone()
        now = now.astimezone()
    k = (d.date() - now.date()).days
    if ahead:
        if k <= 0:
            return "now" if d <= now else "today"
        if k == 1:
            return "tomorrow"
        if k < 14:
            return "in %d days" % k
    else:
        if k == 0:
            return "today"
        if k == -1:
            return "yesterday"
        if -14 < k < 0:
            return "%d days ago" % -k
    return "%d %s%s" % (d.day, MONTHS[d.month - 1], "" if d.year == now.year else " %d" % d.year)


def on_day(said):
    """when_said's day, "17 Nov", read after a verb: "on 17 Nov"; "3 days ago" and "today" as they are."""
    return "on " + said if re.match(r"\d+ [A-Z][a-z]{2}\b", said or "") else said


def again_line(word, units, moot=False):
    """STUDY AGAIN under the schedule (a0.8.5, docs/words.md "Study again"): on a word studied -- not new, not added and
    waiting -- the button; on one studied again and not answered since, what it is now.  lib/wordlist.js binds it.
    `moot` (a0.8.5's look-and-use review): learning on its first step and due now, where Study again would put it --
    no line, as the schedule above says it already."""
    live = [u for u in units if not u.get("retired")]
    if not any(u.get("answers") and u.get("state") != "new" for u in live):
        return ""
    first = any(u.get("again") for u in live)
    if moot and not first:
        return ""
    return ('<p class="wd-line wd-again" data-wd-again-line data-key="%s"><span class="wd-dim" data-wd-again-said>%s</span>'
            '<button type="button" class="wd-btn" data-wd-again%s>Study again</button></p>'
            % (esc(word), "learning · comes back: now · first in your next session" if first else
               "Back to learning, and first in your next session:", " hidden" if first else ""))


def form1_line(word, on):
    """Choose this word from the bank cloze, or type it again: the line says what is on now, the button the
    change it makes (words.js binds [data-wd-form1] and FORM1_LABEL/FORM1_SAY say the same; the ⓘ sheet of the
    study page has the button too).  "The bank" is the author's word, never the learner's."""
    say = ("You choose this word from four, and never type it."
           if on else "You type this word once you know it a little.")
    label = "Ask me to type this word again" if on else "Let me choose this word, not type it"
    # the button on its own line under the sentence (a0.8.5, the UI review E2)
    return ('<div class="wd-line wd-form1" data-wd-form1-line><p class="wd-form1-say" data-wd-form1-say>%s</p>'
            '<p class="wd-row"><button type="button" class="wd-btn" data-wd-form1="%d" data-word="%s">%s</button></p></div>'
            % (esc(say), 0 if on else 1, esc(word), esc(label)))


def topic_name(t):
    """`noun.animal` (WordNet's class) -> animal; `book:<slug>` -> the book; anything else as it is."""
    if t == "added":
        return "Added by me"
    if re.fullmatch(r"(noun|verb|adj|adv)\.[a-z_]+", t or ""):
        return t.partition(".")[2].replace("_", " ")
    return t


def origin_html(o):
    """The ⓘ sheet's words for one origin, as html (the study page draws the same in words.js)."""
    bits = []
    if o.get("says"):
        bits.append(esc(o["says"]))
    for t in o.get("tatoeba") or ():
        if isinstance(t, dict) and str(t.get("no", "")).isdigit():
            # None: an author the corpus did not keep (a middle sentence fetched before it did);
            # '': one Tatoeba names nobody for
            by = (" by %s" % esc(t["by"]) if t.get("by") else
                  " by an author not known to this copy of the sentences" if t.get("by", "") is None else "")
            bits.append('Tatoeba <a href="https://tatoeba.org/sentences/show/%s" target="_blank" rel="noopener">#%s</a>'
                        '%s%s' % (t["no"], t["no"], by,
                                  " (%s)" % esc(t.get("name") or t["lang"]) if t.get("lang") else ""))
    if o.get("via"):
        bits.append("through %s%s" % (esc(o.get("via_name") or o["via"]),
                                      ": &ldquo;%s&rdquo;" % esc(o["mid"]) if o.get("mid") else ""))
    if o.get("book"):
        # a book's chunk number is not said (a0.8.5's look-and-use review): a learner does not know it; the data keeps it
        place = o.get("place") if o.get("kind") != "book" else ""
        bits.append("from %s%s%s" % ("the %s " % o["kind"] if o.get("kind") in ("book", "video") else "",
                                     esc(o["book"]), ", %s" % esc(place) if place else ""))
    if o.get("entry"):
        bits.append("Wiktionary: %s" % esc(o["entry"]))
    if o.get("source") == "solo" and not o.get("tatoeba"):
        # another collection's sentence with no translation: named and linked as it asks (lane E's)
        bits.append(esc(o.get("credit") or o.get("name") or ""))
        if o.get("link"):
            bits.append('<a href="%s" target="_blank" rel="noopener">%s</a>' % (esc(o["link"]), esc(o["link"])))
        if o.get("cite"):
            bits.append(esc(o["cite"]))
    if o.get("licence"):
        bits.append(esc(o["licence"]))
    return " &middot; ".join(bits)


def study_page(code, gloss, studio_base="/studio"):
    """The study page: the studio's look and its renderer, as a deck's study page; words.js drives it."""
    import deckroutes
    L, G = languages.get(code), languages.get(gloss)
    head = deckroutes.MODE_SCRIPT + "\n" + deckroutes.APP_HEAD
    lang_json = deckroutes.json_for_script(L.as_json())
    langs_json = deckroutes.json_for_script(languages.chips())
    return STUDY % {"head": head, "studio": esc(studio_base), "title": esc("Words: %s" % L.name),
                    "pair": esc(pair_url(code, gloss)), "key": esc(L.key), "gloss": esc(G.code),
                    "code": esc(L.code), "lang_json": lang_json, "langs_json": langs_json,
                    "switch": "" if deckroutes._app() else deckroutes.MODE_SWITCH, "name": esc(L.name),
                    "gname": esc(G.name)}


STUDY = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<script src="/lib/pagezoom.js"></script>
<script src="/lib/appbridge.js"></script>
%(head)s
<title>%(title)s &mdash; Parseh</title>
<link rel="stylesheet" href="%(studio)s/static/app.css">
<link rel="stylesheet" href="%(studio)s/static/langs.css">
<link rel="stylesheet" href="%(studio)s/static/mobile.css">
<link rel="stylesheet" href="/lib/words.css">
<link rel="stylesheet" href="/lib/wordsafter.css">
<script src="/lib/prefs.js"></script>
<script src="/lib/keep.js" defer></script>
</head>
<body data-page="words-study" data-studio="%(studio)s" data-target="%(code)s">
<header class="topbar" data-layout="browser">
  <a class="hublink" href="/" title="Parseh &mdash; the hub"><span class="glyph">&#x67E;</span>Parseh</a>
  <a class="brand" href="/words/">Words</a>
  <div class="topbar-actions">
    <a class="btn ghost dk-back" href="%(pair)s">&larr; %(name)s</a>
    <button type="button" class="btn" data-wd-add aria-label="Add a word">+ Add<span class="wd-bar-more"> a word</span></button>
    <span class="bar-tail">
      <button type="button" class="btn ghost bar-theme" data-parseh-theme title="theme">&#9680;</button>
    </span>
  </div>
</header>
<header class="m-topbar" data-layout="mobile">
  <a class="m-home" href="/" title="Parseh &mdash; the hub"><span class="glyph">&#x67E;</span><span class="word">Parseh</span></a>
  <span class="m-where">Words</span>
  <span class="m-sp"></span>
  %(switch)s
  <button type="button" class="m-theme" data-parseh-theme title="theme">&#9680;</button>
</header>
<main class="container dk-study-page wd-study" id="wd-study" data-words-page="study" data-code="%(key)s" data-gloss="%(gloss)s"
 data-lang-name="%(name)s" data-gloss-name="%(gname)s">
  <div class="dk-studyhead">
    <a class="m-back dk-back" href="%(pair)s" data-layout="mobile" title="the pair" aria-label="back to %(name)s">&lsaquo;</a>
    <h1 class="dk-title" id="study-name">%(title)s</h1>
    <div id="study-counts" class="dk-study-counts" aria-live="polite"></div>
  </div>
  <p id="study-filter" class="wd-study-filter" data-wd-filter hidden></p>
  <p id="study-cram-line" class="wd-study-filter wd-cram-line" data-wd-cram-line hidden>A cram: nothing you answer here changes when a word comes back.</p>
  <article id="study-stage" class="sheet dk-sheet" data-lang="%(code)s">
    <p class="pv-status">Loading the next word&hellip;</p>
  </article>
  <div id="wd-hint" class="wd-hint" hidden></div>
  <div id="study-result" class="dk-result" role="status" hidden></div>
  <section id="study-solution" class="dk-solution" hidden>
    <h2 class="dk-solution-head">The translations people wrote</h2>
    <div class="sheet dk-sheet" data-lang="%(code)s"></div>
  </section>
  <div class="dk-answerbar">
  <div id="study-actions" class="dk-study-actions">
    <button type="button" class="btn primary big" id="btn-check" hidden>Check</button>
    <button type="button" class="btn primary big" id="btn-show" hidden>Show answer</button>
    <button type="button" class="btn primary big" id="btn-next" hidden>Next</button>
    <button type="button" class="btn" id="btn-hint" hidden>Hint</button>
    <button type="button" class="btn" id="btn-override" hidden>I was right</button>
    <span class="dk-grow"></span>
    <button type="button" class="btn" id="btn-origin" title="Where this exercise came from" aria-label="Where this exercise came from">&#9432;</button>
    <button type="button" class="btn" id="btn-skip" title="Leave it for now; it comes back next session">Skip</button>
    <button type="button" class="btn" data-wd-add data-layout="mobile" aria-label="Add a word">+ Add<span class="wd-bar-more"> a word</span></button>
  </div>
  <div id="rating-bar" class="dk-rating" role="group" aria-label="How well did you know it?" hidden>
    <button type="button" class="btn dk-rate" data-rating="again"><span class="dk-key">1</span><span class="dk-word">Again</span><span class="dk-ivl"></span></button>
    <button type="button" class="btn dk-rate" data-rating="hard"><span class="dk-key">2</span><span class="dk-word">Hard</span><span class="dk-ivl"></span></button>
    <button type="button" class="btn dk-rate" data-rating="good"><span class="dk-key">3</span><span class="dk-word">Good</span><span class="dk-ivl"></span></button>
    <button type="button" class="btn dk-rate" data-rating="easy"><span class="dk-key">4</span><span class="dk-word">Easy</span><span class="dk-ivl"></span></button>
  </div>
  </div>
  <div id="study-done" class="dk-done" hidden>
    <h2>Nothing more to study now</h2>
    <p id="study-next-due" class="dk-when"></p>
    <div class="dk-done-actions">
      <button type="button" class="btn" data-wd-add>+ Add a word</button>
      <a class="btn primary" href="%(pair)s">Back to %(name)s</a>
    </div>
  </div>
  <div id="study-cram-done" class="dk-done" data-wd-cram-done hidden>
    <h2>The cram is over</h2>
    <p class="dk-when" data-wd-cram-said></p>
    <div class="dk-done-actions">
      <a class="btn primary" href="" data-wd-cram-again>Cram again</a>
      <a class="btn" href="%(pair)s" data-wd-cram-back>Back</a>
    </div>
  </div>
  <div id="study-nopack" class="dk-done" hidden>
    <h2>This pair has no practice pack yet</h2>
    <p>Build it on the pair&rsquo;s page: it takes the sentences you got and makes what the door studies from.</p>
    <p><a class="btn primary" href="%(pair)s">Go to %(name)s</a></p>
  </div>
</main>
<script id="doc-lang" type="application/json">%(lang_json)s</script>
<script id="langs-json" type="application/json">%(langs_json)s</script>
<div id="modal-root"></div>
<div id="toast" class="toast" hidden></div>
<link rel="stylesheet" href="%(studio)s/static/mathjax.css">
<script src="%(studio)s/static/mathjax.js"></script>
<script src="/lib/activity.js" async></script>
<script src="%(studio)s/static/app.js"></script>
<script src="/lib/mt.js"></script>
<script src="/lib/roundtrip.js"></script>
<script src="/lib/glosspage.js"></script>
<script src="/lib/dictlink.js"></script>
<script src="/lib/lookupboth.js"></script>
<script src="/lib/words.js"></script>
<script src="/lib/wordsafter.js"></script>
</body>
</html>
"""


# ---------------------------------------------------------------- the routes

def _q(h):
    q = getattr(h, "query", None)
    if q is None:
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(h.path).query)
    return {k: v[0] for k, v in q.items() if v}


def route(h, method, path, studio_base="/studio", glossed=None, may_get=None, started=None):
    """Answer one request under /words.  `glossed`: a function -> {code: gloss} (serve.py _glossed_in);
    `may_get`: a function -> (ok, why) for building a pack (the reading help's "reading.get");
    `started`: the studio's start-up, which the study page and Copy into a deck… need (its renderer, its decks)."""
    try:
        return _route(h, method, path, studio_base, glossed or (lambda: {}), may_get, started or (lambda: None))
    except PageError as e:
        if path.startswith(BASE + "/api/"):
            return h.send_json({"ok": False, "error": str(e)}, e.status)
        return h._not_found(str(e)) if e.status == 404 else h.send_json({"ok": False, "error": str(e)}, e.status)
    except wordstore.Conflict as e:
        return h.send_json({"ok": False, "error": str(e), "conflict": e.reason}, 409)
    except wordstore.WordsError as e:
        return h.send_json({"ok": False, "error": str(e)}, 400)


def _route(h, method, path, studio_base, glossed, may_get, started):
    if path == BASE:
        return h._redirect(BASE + "/")
    if path.startswith(BASE + "/api/"):
        return _api(h, method, path[len(BASE) + 5:], studio_base, glossed, may_get, started)
    if method != "GET":
        return h._method_not_allowed()
    import wordlist
    if path in wordlist.STATIC:
        return wordlist.static(h, path)        # Your words' script and style (a0.8.4, lib/wordlist.py)
    if path in (BASE + "/", BASE + "/index.html"):
        return h.send_html(door_page())
    m = PAGE_RE.match(path)
    if not m:
        raise PageError("no such page", 404)
    why = refusal(m.group(1))
    if why:
        # A PAIR THAT CANNOT BE, ON ANY PAGE OF IT: the door's chooser with the line saying why, at the address
        # itself -- nothing is stored, nothing sent elsewhere that could send it back (workstream 8.3).  Still a 404:
        # there is no such pair, and nothing (the offline worker, a cache) keeps the answer as a page of one
        want = m.group(1).rpartition("-")[0]
        return h.send_html(door_page(why, want if want in languages.LANGS else ""), 404)
    code, gloss = parse_pair(m.group(1))
    rest = m.group(2) or ""
    if rest == "":
        return h._redirect(pair_url(code, gloss))
    if rest == "/":
        return h.send_html(pair_page(code, gloss))
    if rest in ("/list", "/list/"):
        return h.send_html(wordlist.page(code, gloss, sys.modules[__name__]))   # Your words (a0.8.4)
    if rest in ("/study", "/study/"):
        started()
        return h.send_html(study_page(code, gloss, studio_base))
    wm = re.fullmatch(r"/word/([^/]+)", rest)
    if wm and FILE_RE.match(wm.group(1)):
        key = wordstore.key_of(wm.group(1) + ".json")
        if key is None:
            raise PageError("no such word", 404)
        return h.send_html(word_page(code, gloss, key, studio_base, now=wordstore._clock()))
    raise PageError("no such page", 404)


GETS = ("state", "overview", "pairs", "word", "decks", "build", "reach", "shelf", "cram-plan", "cram", "entries", "choices")
POSTS = ("cram-next", "cram-answer", "next", "another", "judge", "answer", "add", "add-confirm", "bring-forward", "form1", "block", "keep", "settings",
         "placement", "placement-done", "build", "pack-get", "pack-delete", "machine-make", "cefr-import", "cefr-remove", "look", "read-here", "chose", "types-check", "found", "meaning-back")


def _api(h, method, what, studio_base, glossed, may_get, started):
    import wordlist
    if what in wordlist.DOORS:
        # YOUR WORDS (a0.8.4): the list, forgetting a word, resetting the pair, bringing back -- lib/wordlist.py
        try:
            body = h._json_body() if method == "POST" else {}
        except ValueError as e:
            raise PageError("the request is not JSON: %s" % e)
        return wordlist.api(h, method, what, _q(h), body if isinstance(body, dict) else {}, pair_of)
    if what.startswith("review/"):
        # THE PACK'S LEAST SURE MEANINGS, READ BY AN AI ASSISTANT (a0.8.11; lib/wordreview.py), by the door a book's has
        if method != "POST":
            return h._method_not_allowed()
        try:
            body = h._json_body()
        except ValueError as e:
            raise PageError("the request is not JSON: %s" % e)
        body = body if isinstance(body, dict) else {}
        return h._review("deck", wordstore.pair_name(*pair_of(body)), what[len("review/"):], body)
    import wordsafter
    if what in wordsafter.DOORS:
        # AFTER THE ANSWER (a0.8.3): the readers' dictionary door and a sentence's live reading -- lib/wordsafter.py
        try:
            body = h._json_body() if method == "POST" else {}
        except ValueError as e:
            raise PageError("the request is not JSON: %s" % e)
        return wordsafter.api(h, method, what, _q(h), body if isinstance(body, dict) else {})
    if method == "GET" and what in GETS:
        q = _q(h)
        import lastknown
        if what == "pairs":
            return h.send_json(pair_choices(str(q.get("code") or "").strip()))
        if what == "overview":
            out = overview(glossed())
            lastknown.remember("words-overview", out)      # the next launch's door draws these at once (app mode)
            return h.send_json(out)
        code, gloss = pair_of(q)
        if what == "state":
            out = state(code, gloss)
            lastknown.remember("words-state:" + wordstore.pair_name(code, gloss), out)
            return h.send_json(out)
        if what == "word":
            w = wordstore.word_page(code, gloss, str(q.get("key") or ""))
            return h.send_json(dict(w, ok=w.get("state") != "unknown"), 200 if w.get("state") != "unknown" else 404)
        if what == "decks":
            started()
            return h.send_json(decks_of(code))
        if what == "reach":
            return h.send_json(dict(reach(code, gloss), ok=True))
        if what == "shelf":
            return h.send_json(shelf_view(code, gloss))
        if what == "entries":
            # "IN THE DICTIONARY" AFTER THE ANSWER (a0.8.5, the meanings brief H): the page asks it only once the
            # exercise is answered (words.js afterAnswer), as the readers' doors; `card` the card's meaning
            v = dictionary_view(code, gloss, wordstore._base(str(q.get("key") or "")),
                                str(q.get("card") or "") if q.get("card") or q.get("asked") else None)
            return h.send_json({"ok": True, "html": dictionary_html(v, code, gloss), "has": bool(v)})
        if what == "choices":
            # WHAT TO STUDY (a0.8.5, the seven points, point 5): every topic against every level, each crossing's
            # words, new and due, and the pair's choice -- the chooser's sheet (words.js chooser)
            return h.send_json(dict(wordstore.choices(code, gloss), ok=True))
        if what == "cram-plan":
            # CRAM… (a0.8.5): what each choice would draw, and the choice made last (the pair's setting cram_met)
            plan = wordstore.cram_plan(code, gloss, str(q.get("topic") or ""))
            return h.send_json(dict(plan, ok=True, met_last=wordstore.settings(code, gloss)["cram_met"]))
        if what == "cram":
            return h.send_json(dict(wordstore.cram(code, gloss, str(q.get("topic") or ""), q.get("cram") != "all",
                                                   seed=str(q.get("seed") or "")), ok=True))
        return h.send_json({"ok": True, "build": build_task(code, gloss), "pack": pack_state(code, gloss)})
    if method != "POST" or what not in POSTS:
        if what in GETS or what in POSTS:
            return h._method_not_allowed()
        raise PageError("nothing here", 404)
    try:
        body = h._json_body()
    except ValueError as e:
        raise PageError("the request is not JSON: %s" % e)
    if what == "judge":
        lang = str(body.get("lang") or "")
        try:
            languages.get(lang)
        except KeyError:
            raise PageError("which language?")
        accept, near = body.get("accept"), body.get("near") or []
        typed = body.get("typed")
        # the marker's bound is wordgen's (JUDGE_MAX_*), the one make() keeps every exercise within: an exercise it
        # drew is always marked here (a0.8.3: this door took 50 accepted, and a typed word card holds more)
        if not isinstance(accept, list) or not isinstance(near, list) or not isinstance(typed, str):
            raise PageError("judge needs accept, near and typed")
        if not wordgen.judge_fits(accept, near, typed):
            raise PageError("the answer is too long to be marked" if len(typed) > wordgen.JUDGE_MAX_TYPED else
                            "judge takes at most %d answers, %d KB" % (wordgen.JUDGE_MAX_ANSWERS,
                                                                       wordgen.JUDGE_MAX_BYTES // 1024))
        # {"verdict", "spelling"} (a0.8.3, fixes.md 13 `fold`): `spelling` true is "right, mind the spelling" -- right
        # but for an accent, a hamza's seat, ة, the nukta or Turkish's dotless ı; the page says so with the answer
        d = wordgen.judge_detail(lang, [str(a) for a in accept], [str(n) for n in near], typed)
        # `spoken` (the phase-2 review's A 2): a "near" that is the same word as it is said, not another word
        return h.send_json({"ok": True, "verdict": d["verdict"], "spelling": bool(d.get("spelling")),
                            "spoken": bool(d.get("spoken"))})
    code, gloss = pair_of(body)
    if what == "meaning-back":
        # a corrected meaning taken back (a0.8.11): the pack's own again
        import wordfixes
        d = wordfixes.take_back(code, gloss, str(body.get("key") or ""), str(body.get("trans") or ""))
        return h.send_json({"ok": True, "was": d["was"]})
    if what == "cram-next":
        # A CRAM'S EXERCISE (a0.8.5): made as a session makes it, and nothing written -- its own door, not a flag on next
        started()
        turn = body.get("turn")
        r = wordstore.cram_exercise(code, gloss, str(body.get("unit") or ""), str(body.get("topic") or ""),
                                    turn=turn if isinstance(turn, int) and not isinstance(turn, bool) else 0)
        return h.send_json(exercise_view(code, r, studio_base, gloss) if r.get("state") == "ok" else dict(r, ok=True))
    if what == "cram-answer":
        return h.send_json(dict(wordstore.cram_answer(code, gloss, str(body.get("unit") or ""), body.get("outcome")),
                                ok=True))
    if what == "next":
        started()
        skip = body.get("skip") or []
        if not isinstance(skip, list):
            raise PageError("skip must be a list")
        r = wordstore.next(code, gloss, _filter_of(body.get("filter") or {}), skip=[str(s) for s in skip][:500])
        return h.send_json(exercise_view(code, r, studio_base, gloss))
    if what == "another":
        # ANOTHER SENTENCE (a0.8.5, the seven points, point 7): the card made again on another sentence of its unit,
        # by the generator's own draw; nothing written.  `cram`: the cram's topic, when the card is a cram's
        shown, form, cram = body.get("shown") or [], body.get("form"), body.get("cram")
        if not isinstance(shown, list) or not all(isinstance(x, str) for x in shown):
            raise PageError("shown must be a list of sentences")
        r = wordstore.another(code, gloss, str(body.get("unit") or ""), shown[:200],
                              form if isinstance(form, int) and not isinstance(form, bool) else None,
                              body.get("direction") if body.get("direction") in ("production", "comprehension") else None,
                              filter=_filter_of(body.get("filter") or {}) if cram is None else None,
                              cram=str(cram) if cram is not None else None)
        return h.send_json(exercise_view(code, r, studio_base, gloss) if r.get("state") == "ok" else dict(r, ok=True))
    if what == "answer":
        reps = body.get("reps")
        r = wordstore.answer(code, gloss, str(body.get("unit") or ""), body.get("outcome"),
                             reps=reps if isinstance(reps, int) else None)
        if r.get("state") == "ok":
            s = r["schedule"]
            r = {"state": "ok", "rating": r["rating"], "split": r.get("split"),
                 "due": s["state"].get("due"), "stage": wordgen.stage(s)}
        return h.send_json(dict(r, ok=True))
    if what == "found":
        # recall's one machine judgement (workstream 7): the card's word, in any of its forms, in what was typed
        forms, typed = body.get("forms"), body.get("typed")
        if not isinstance(forms, list) or not all(isinstance(f, str) for f in forms) or not isinstance(typed, str):
            raise PageError("forms must be a list of words and typed a sentence")
        # every form an exercise holds (wordgen.JUDGE_MAX_ANSWERS, the bound make() keeps): it read the first 200, the
        # longest, and a Turkish verb has 941 in a measured pack -- a short form typed was "not in what you wrote"
        return h.send_json({"ok": True, "found": wordgen.found_in(typed[:2000], forms[:wordgen.JUDGE_MAX_ANSWERS], code)})
    if what == "types-check":
        off = body.get("off")
        if not isinstance(off, list) or any(x not in wordgen.TYPE_IDS for x in off):
            raise PageError("off must be a list of the types of exercise")
        return h.send_json(dict(types_left_out(code, gloss, off), ok=True))
    if what == "look":
        closed = str(body.get("closed") or "")
        got = look_both(code, gloss, str(body.get("text") or ""), body.get("lookup"), str(body.get("key") or ""),
                        closed=closed, compound=str(body.get("compound") or ""),
                        sentence=str(body.get("sentence") or ""), at=body.get("at"), read=bool(body.get("read")),
                        mine=str(body.get("mine") or "")[:80])
        # THE TAPPED WORD'S DICTIONARY ENTRIES, AFTER THE ANSWER (a0.8.5, the meanings brief H): under the short entry,
        # for the pack's word the cloud opens first; before the answer (`closed` names the asked word) it opens as
        # before.  `card` {key, trans}: the card's word and meaning, so its line is "this card's meaning"
        if not closed and got.get("state") == "ok":
            first = next((e for e in (got.get("entries") or []) if e.get("from") == "pack" and e.get("key")), None)
            if first is not None:
                card = body.get("card") if isinstance(body.get("card"), dict) else {}
                mine = wordstore._base(str(card.get("key") or "")) == first["key"]
                v = dictionary_view(code, gloss, first["key"], str(card.get("trans") or "") if mine else None)
                dh = dictionary_html(v, code, gloss, shown=1)
                if dh:
                    got["entries_html"] = dh
                    # SAID ONCE (a0.8.5's look-and-use review): the pack's short entry is not drawn above a dictionary
                    # entry that already says every meaning of it -- only where the cloud holds that one word: a
                    # compound opened from a piece, the word alone under it, an "Also" or a second entry keep the
                    # short entries as the compound brief draws them (the compound first, a0.8.5's third pass)
                    # and the word tapped is that entry's headword, one word as the dictionary writes it: a piece of a
                    # compound (دارم of دوست داشتن, rufe of anrufen) opens the compound's short entry first
                    fold = lambda t: re.sub(r"\s+", " ", str(t or "")).strip().casefold()
                    head = fold(first.get("head"))
                    single = len(got.get("entries") or []) == 1 and not got.get("alone") and not got.get("also") \
                        and not first.get("pieces") and " " not in head and "\u200c" not in head \
                        and fold(body.get("text")) == head
                    if single and dict_says_all(v, first.get("meanings")):
                        got["entries_said"] = True
        return h.send_json(dict(got, ok=True))
    if what == "read-here":
        # HOW THE TAPPED WORD IS READ IN THIS SENTENCE (a0.8.11, lib/readhere.py), asked after the cloud is drawn: by the
        # pack's own choices first, so it says what the line of the exercise says
        import readhere
        at, sentence, word = body.get("at"), str(body.get("sentence") or "")[:1000], str(body.get("text") or "")[:80]
        if not isinstance(at, int) or sentence[at:at + len(word)] != word or not word:
            return h.send_json({"ok": True, "read": None})
        pack = wordstore._open_pack(code, gloss)
        try:
            got = readhere.word(code, sentence, at, len(word), pack=pack)
        except Exception:                       # noqa: BLE001  a reading is a help, never a fault
            got = None
        finally:
            if pack is not None:
                pack.close()
        return h.send_json({"ok": True, "read": got})
    if what == "chose":
        # WHAT PARSEH CHOSE FOR THE TAPPED WORD IN THIS SENTENCE (a0.8.7, J1), asked after the cloud is drawn: read here,
        # or on a device by a computer paired with it (glosspage.ask); with none the cloud keeps the pack's answer
        import glosspage
        if body.get("can"):                    # on a device: may the cloud say it is asking?
            return h.send_json({"ok": True, "can": glosspage.can(code, gloss)})
        why = None
        try:
            q = {k: body.get(k) for k in ("text", "sentence", "at", "hidden", "closed", "card", "translation")}
            got, why = glosspage.ask(dict(q, word=True, code=code, gloss=gloss))
            got = (got or {}).get("chose")
            if got:                                # the meaning the cloud gives already is not said again above it
                shown = look_word(code, gloss, q["text"] or "", closed=str(q["closed"] or ""), sentence=str(q["sentence"] or ""),
                                  at=q["at"], compound=str(body.get("compound") or ""), read=bool(body.get("read")))
                if glosspage.said_already(got, shown.get("entries")):
                    got, why = None, "%s chose the meaning below." % got["on"] if got.get("on") else None
        except Exception as e:                                   # noqa: BLE001 -- the cloud keeps the pack's answer
            sys.stderr.write("words chose: %s: %s\n" % (type(e).__name__, e))
            got = None
        return h.send_json(dict({"ok": True, "chose": got}, **({"why": why} if why else {})))
    if what == "add":
        got = wordstore.add_word(code, gloss, str(body.get("text") or ""))
        # "IN THE DICTIONARY" ONE PRESS AWAY (a0.8.5, the meanings brief H): which found words the pack keeps entries
        # for -- the page folds the block under those only (a pack built before a0.8.5 keeps none)
        keys = [f.get("key") for f in got.get("found") or [] if f.get("key") and not f.get("unknown")]
        if keys:
            c = wordstore._open_pack(code, gloss)
            if c is not None:
                try:
                    has = {k for k in keys if wordgen.entries(c, k)["entries"]}
                finally:
                    c.close()
                for f in got["found"]:
                    f["entries"] = f.get("key") in has
        return h.send_json(dict(got, ok=True))
    if what == "add-confirm":
        return h.send_json(dict(wordstore.add_confirm(code, gloss, str(body.get("word") or ""),
                                                      str(body.get("meaning") or ""),
                                                      str(body.get("sentence") or "") or None,
                                                      own=bool(body["own"]) if "own" in body else None), ok=True))
    if what == "bring-forward":
        return h.send_json(dict(wordstore.bring_forward(code, gloss, str(body.get("unit") or "")), ok=True))
    if what == "form1":
        return h.send_json(dict(wordstore.keep_on_form1(code, gloss, str(body.get("word") or ""),
                                                        bool(body.get("on"))), ok=True))
    if what == "block":
        return h.send_json(dict(wordstore.block(code, gloss, body.get("ref"), str(body.get("src") or "")), ok=True))
    if what == "keep":
        started()
        return h.send_json(keep(code, gloss, body))
    if what == "settings":
        cfg = wordstore.set_settings(code, gloss, body.get("changes"))
        return h.send_json({"ok": True, "settings": _public_settings(cfg)})
    if what == "placement":
        return h.send_json(dict(wordstore.placement_items(code, gloss, seed=str(body.get("seed") or "")), ok=True))
    if what == "placement-done":
        return h.send_json(dict(wordstore.placement_done(code, gloss, body.get("answers")), ok=True))
    if what == "pack-get":
        # A DEVICE'S TAP (lib/syncpacks.py, the brief's 6.2): the pack of a paired computer that offered it at its
        # last sync, fetched as a task with its progress on this page; from then on the sync keeps it up to date
        if may_get is not None:
            ok, why = may_get()
            if not ok:
                return h.send_json({"ok": False, "error": why}, 403)
        import syncpacks
        try:
            tid = syncpacks.start_get(code, gloss, str(body.get("from") or ""))
        except ValueError as e:
            raise PageError(str(e), 409)
        return h.send_json({"ok": True, "task": tid, "build": build_task(code, gloss)})
    if what in ("cefr-import", "cefr-remove"):
        # A CEFR LIST (lib/wordlevels.py): the person's own file, read on the page and sent as text; kept per
        # language in corpus/, as the reading help's downloads are, and so under the same setting
        if may_get is not None:
            ok, why = may_get()
            if not ok:
                return h.send_json({"ok": False, "error": why}, 403)
        import wordlevels
        if what == "cefr-remove":
            wordlevels.remove(code)
            return h.send_json({"ok": True, "cefr": wordlevels.about(code)})
        text = body.get("text")
        if not isinstance(text, str):
            raise PageError("the list's text is missing")
        try:
            got = wordlevels.import_list(code, text, str(body.get("name") or ""), gloss)
        except wordlevels.ListError as e:
            raise PageError(str(e))
        return h.send_json(dict(got, ok=True))
    if what == "build":
        if may_get is not None:
            ok, why = may_get()
            if not ok:
                return h.send_json({"ok": False, "error": why}, 403)
        return h.send_json({"ok": True, "task": build_start(code, gloss, everything=body.get("everything") is True)})
    if what == "machine-make":
        # THE PACK'S MACHINE READINGS (a0.8.3, lib/wordmachine.py): made or made again on this computer, as a task of
        # their own (the pair's page draws it with every download's piece: its bar, Stop, Start again).  Under the same
        # gate as a build, which writes the same file
        if may_get is not None:
            ok, why = may_get()
            if not ok:
                return h.send_json({"ok": False, "error": why}, 403)
        import wordmachine
        try:
            tid = wordmachine.start(code, gloss)
        except wordmachine.MachineError as e:
            raise PageError(str(e), e.status)
        return h.send_json({"ok": True, "task": tid, "pack_machine": wordmachine.state(code, gloss)})
    if what == "pack-delete":
        # DELETING THE PACK (a0.8.2, the owner): only the pack goes; progress, settings and sentences stay.  Under
        # the same gate as building one, which writes the same file
        if may_get is not None:
            ok, why = may_get()
            if not ok:
                return h.send_json({"ok": False, "error": why}, 403)
        import wordjobs
        try:
            freed = wordjobs.delete(code, gloss)
        except wordjobs.WordsJobError as e:
            raise PageError(str(e)[:1].upper() + str(e)[1:] + ".", 409)
        return h.send_json({"ok": True, "freed": freed})
    raise PageError("nothing here", 404)                       # pragma: no cover
