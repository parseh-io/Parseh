#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE DICTIONARY DOOR (a0.8.7, docs/dictionary.md): the dictionaries written IN the language being read, searched
and opened -- lib/owndict.py's files, dict/<code>.own.<key>.db, and for English its own dictionary dict/en.db.

The door reads them and nothing else; it never changes what a file holds.  An entry's page adds three things, each
its own button: the translation of its definitions and examples (the page's seam, lib/mt.js; on a device without a
translator for the pair, a paired computer's through the jobs of lib/syncjobs.py), Parseh's own gloss of them
(lib/glossing.py, on a computer; sent from a device), and the review of that gloss by an AI assistant where Parseh was
unsure of some of it (lib/glossreview.py's surface "entry"; POST review/<state|prepare|open|take|remove|back>).

KEPT.  A translation and a gloss, once made, are kept by entry and by a hash of the sentence: one JSON file an entry
under STORE/<code>/, named by the entry's content and never by its row (_file), {"id", "headword", "translation": {"<to>": {hash: {...}}}, "gloss": {"<to>": {hash: {...}}}}.
A revisit draws them at once and costs nothing.  (The pages lane's Texts shelf keeps a pasted text's glosses by
sentence hash too: the two are to be one store, docs/dictionary.md "Glossing"; until then this is the door's own.)

FINDING A WORD, in this order (docs/dictionary.md "Finding a word"): the word itself (as written, folded, through a
redirect, through the form table: owndict.entries); where that finds nothing, the lemmas an analyzer gives where one
is installed, then the lemmas the bilingual dictionary's look-up gives where it is installed, then the language's own
endings taken off (lib/lang/<code>.lookup.json, the readers' rules: no file but the dictionary needed, so it works on
a device with only the own-language file); then the longer entries the word belongs to (owndict.units); then the
headwords that begin with what was typed.  Where nothing is found the answer says which ways were tried and what
would find more (`missing`), so a page never says "nothing found" without saying why.

The doors, under /dictionary/api/:
    GET  langs                         -> {"langs": [{code, name, native, dir, sources: [...], installed}], "to"}
    GET  search  ?lang&q               -> {"entries", "units", "starting", "sources", "tried", "missing"}
    GET  entry   ?lang&id&to           -> the Entry + "units", "sentences", "kept", "source"
    POST keep    {lang, id, to, kind: "translation", items: [{hash, text, by}]}
    POST gloss   {lang, id, to, keys?} -> {"task", "gloss": {hash: {...}}, "translation", "left": n}; on a device
                                          the gloss job (409 with jobs.send, then 202 with the job: lib/jobs.js)
    GET  glossed ?lang&id&to&task      -> {"state", "line", "done", "total", "left_say", "gloss", "translation"}
    GET  gloss-estimate ?lang&id&to&keys&again -> {"sentences", "seconds", "ask", "say"}: the time, before a press
    POST gloss-stop {lang, id, task}   -> {"state"}: Stop, the sentences glossed kept
    GET  where   ?lang&to              -> the paired computers and whether each can (as the Words door's)
    POST send    {lang, id, to, kind: "translate", computer, keys?} -> {"jobs": [{hash, job}]}
    GET  follow  ?jobs=<id,...>&lang&id&to -> {"jobs": [{job, hash, state, say, reason}], "kept"}
    POST cancel  {jobs}
"""
import contextlib
import hashlib
import html
import json
import os
import re
import sys
import time
import unicodedata

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import languages                                               # noqa: E402
import onewriter                                               # noqa: E402

BASE = "/dictionary"
STORE = None            # where the kept translations and glosses are: <the server's root>/dictionary, unless set
_AT = {"root": ROOT}    # the server's root, as serve.py hands it on each request (a harness moves serve.ROOT)
GLOSS_MAX = 40          # texts sent a press to a paired computer (a job has a deadline); the page offers the rest
# A PRESS OF GLOSS WITH PARSEH ON A COMPUTER IS ON THE MEASURED PACE (the coordinator, 12-26: the two translators' line
# takes ~5.5 s a sentence here, Dehkhoda's ساختن 921 sentences): no cap of texts, but the time said before it starts
# (gloss_estimate, from the reader's own kept pace, glossjob.pace_kept), the sentences counted as they are done with
# the time left, and Stop keeping what is done -- the reader's "gloss a stretch" in the door.  A press asks first where
# it would take longer than ASK_ABOVE seconds, or where the time is not known yet; the result card's one sense is
# the cheap first press, and times the pair where nothing has.
ASK_ABOVE = 120
STARTING_MAX = 20       # suggestions: headwords that begin with what was typed
UNITS_MAX = 600         # the longer entries a word belongs to: the page shows the first few, then all on a press
SENTENCE_MAX = 600      # a word's sentence, in code points, trimmed around the word (the contract with the pages)
# one writer at a time of what is kept with the entries, of this process and of any other Parseh on the folder
_LOCK = onewriter.At(lambda: os.path.join(os.path.dirname(_kept_dir("x")), ".dictionary.lock"))


class DoorError(Exception):
    def __init__(self, msg, status=400):
        Exception.__init__(self, msg)
        self.status = status


def esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


# ---------------------------------------------------------------- the languages and their sources

def _owndict():
    import owndict
    return owndict


def base_code(code):
    """A variety ("ar-eg", ar.egy) reads its base language's dictionaries."""
    L = languages.get(code)
    if L is None:
        raise DoorError("No such language: %s" % code, 404)
    return L.code.split("-")[0]


# THE LANGUAGE'S BILINGUAL DICTIONARY IS ONE OF ITS DICTIONARIES HERE (the owner, 2026-12-26: "Yes, show it"): every
# owndict call of the door asks for it as a source of its own ("<code>.bilingual", "English Wiktionary: Persian"),
# its section after the own-language ones, wherever it has the word; found by the same resolver.  Only the door asks:
# glossing, packs and units read the own-language dictionaries alone, as before.
# THE WRITTEN DATABASE TOO (the owner, 2026-12-26: "it's additional dictionary entries no?"): data/written's entries,
# "Written entries (AI model)", as one more source after the bilingual one, where the language has a file
# (lib/writtensource.py, owndict's written=True); a language with none shows no section at all.
DOOR_SOURCES = {"bilingual": True, "written": True}


def sources(code):
    """The language's own dictionaries as the door names them: [{"id", "name", "what", "licence", "url", "by",
    "installed", "entries", "download", "size", "older"}], in the order declared."""
    od = _owndict()
    out = []
    for x in od.sources(code, **DOOR_SOURCES):
        a = od.about(x["id"]) if x.get("format") != "bilingual" else {}
        inst = od.installed(x["id"]) and (x.get("format") != "bilingual" or bool(od._conn(od.path_for(x["id"]))))
        size = a.get("size") or 0
        if not size and inst:
            with contextlib.suppress(OSError):
                size = os.path.getsize(od.path_for(x["id"]))
        out.append({"id": x["id"], "name": x.get("name") or x["key"], "what": x.get("what") or "",
                    "licence": x.get("licence") or "", "url": x.get("url") or "", "format": x.get("format") or "",
                    # the credit in the source's own wording, shown whole wherever the source is named (a licence may
                    # ask for it: zh.moe's CC BY-ND 3.0 TW, the Ministry's sentence with its version)
                    "by": (x.get("credit") or {}).get("by") or "",
                    "installed": bool(inst), "entries": int(x.get("entries") or 0),
                    "download": int(x.get("size") or 0), "size": int(size), "older": bool(a.get("older")),
                    "bilingual": x.get("format") == "bilingual"})
    return out


def langs(glossed=None):
    """Every language of the registry: those with a dictionary here first, each with its sources."""
    import onlinedict
    on = onlinedict.switched_on()
    rows = []
    for L in languages.LANGS.values():
        if "-" in L.code:
            continue
        ss = sources(L.code)
        rows.append({"code": L.code, "name": L.name, "native": L.native, "dir": L.dir, "sources": ss,
                     "installed": any(s["installed"] for s in ss), "to": default_to(L.code, glossed),
                     "online": [{k: r[k] for k in ("key", "name", "by")} for r in onlinedict.rows(L.code)] if on else []})
    rows.sort(key=lambda r: not r["installed"])
    return rows


def default_to(code, glossed=None):
    """The language an entry of `code` is translated and glossed into, unless the page says: what that language's
    books and videos are glossed in, else English (else, for English itself, Persian's or Italian's gloss)."""
    g = (glossed or {}).get(code)
    if g and g != code:
        return g
    if code != "en":
        return "en"
    for c in ("it", "fa"):
        if c in languages.LANGS:
            return c
    return next(c for c in languages.LANGS if c != "en")


# ---------------------------------------------------------------- finding a word

def _hash(text):
    return hashlib.sha256(unicodedata.normalize("NFC", (text or "").strip()).encode("utf-8")).hexdigest()[:16]


def _brief(e):
    first = ""
    for s in e.get("senses") or ():
        if s.get("definition"):
            first = s["definition"]
            break
    return {"id": e["id"], "headword": e.get("headword") or "", "pos": e.get("pos") or "", "kind": e.get("kind") or "",
            "via": e.get("via") or "", "of": e.get("of") or "", "tags": e.get("tags") or [],
            "how": e.get("how") or "", "source": e.get("source") or "", "pron": e.get("pron") or "",
            "first": first[:300], "senses": len(e.get("senses") or ()), "explained_in": explained_in(e),
            "first_langs": _first_langs(e)}


def _first_langs(e):
    """The languages the texts of the entry's first sense (its result card's) are written in: where every one is the
    reader's, the card offers neither Translate nor Gloss (the coordinator, 12-26, shot w4)."""
    ss = e.get("senses") or ()
    if not ss:
        return []
    code = _src_of(e).split(".")[0]
    out = []
    if ss[0].get("definition"):
        out.append(explained_in(e) or code)
    if any(x.get("text") for x in ss[0].get("cited") or ()) and code not in out:
        out.append(code)
    return out


def explained_in(e):
    """The language an entry's senses are written in, which the page gives them as lang and dir: what the entry, or
    else its source, says (the written database's "en", data/written/source.json); English for a bilingual
    dictionary's (lib/getdict.py glosses in English), the language itself for its own dictionaries'."""
    if e.get("explained_in") in languages.LANGS:
        return e["explained_in"]
    src = _src_of(e)
    with contextlib.suppress(Exception):
        x = _owndict().declared(src)[1] or {}
        if x.get("explained_in") in languages.LANGS:
            return x["explained_in"]
        if x.get("format") == "bilingual":
            return "en"
    c = src.split(".")[0]
    return c if c in languages.LANGS else ""          # "": the page's own language (an online dictionary's entry)


def _analyzer_lemmas(code, word):
    """The lemmas an installed analyzer gives the word ([] where none is installed, or it says nothing)."""
    with contextlib.suppress(Exception):
        import analyzer
        if not analyzer.available(code):
            return []
        r = analyzer.analyze(code, word)
        if not r.ok:
            return []
        out = []
        for t in r.tokens:
            for lem in t.lemmas():
                if lem and lem != word and lem not in out:
                    out.append(lem)
        return out
    return []


def _dictionary_lemmas(code, word):
    """The lemmas the bilingual dictionary's look-up reaches (its affix rules and form table, no model): [] where
    the dictionary is not installed."""
    with contextlib.suppress(Exception):
        import lookup
        if not lookup.available(code):
            return []
        r = lookup.look_up(code, word)
        out = []
        for w in (r or {}).get("words") or ():
            for h in w.get("hits") or ():
                lem = h.get("headword") or h.get("lemma") or ""
                if lem and lem != word and lem not in out:
                    out.append(lem)
        return out
    return []


def _ending_routes(code, word):
    """[(form, how)]: the word with the language's endings and prefixes taken off, by the readers' own rules
    (lib/lang/<code>.lookup.json) -- the device's own means, needing nothing but the dictionary itself."""
    with contextlib.suppress(Exception):
        import lookup
        L = languages.get_or_default(code)
        if not (lookup.rules(L).get("affixes")):
            return []
        depths = []
        rs = lookup._routes(word, L, depths)
        return [(r.form, r.how, d) for r, d in zip(rs, depths) if r.kind == "affix" and r.form != word]
    return []


def _variants(code, word):
    """The other spellings of the same letters, each with its why (core's letters.variants, as resolve.find reads
    them): a simplified 书 is the traditional 書 the Ministry's dictionary stores.  [] where letters says none."""
    try:
        import letters
        return [(v, why) for v, why in letters.variants(code, word) if v != word]
    except Exception:                   # noqa: BLE001  no lib/letters.py, or nothing for this language
        return []


TRADITIONAL = "script: the traditional spelling"


def _traditional(code, word):
    with contextlib.suppress(Exception):
        import lookup
        return lookup.traditional(code, word)
    return (), False


def _has_rules(code):
    with contextlib.suppress(Exception):
        import lookup
        return bool(lookup.rules(languages.get_or_default(code)).get("affixes"))
    return False


def _inflects(code):
    """False where the language's lookup rules declare it has no endings at all: "affixes": [] in
    lib/lang/<code>.lookup.json, as Chinese's ("it does not inflect").  No rules file says nothing: True."""
    with contextlib.suppress(Exception):
        import lookup
        with open(os.path.join(lookup.LANG_DIR, "%s.lookup.json" % code), encoding="utf-8") as f:
            d = json.load(f)
        return not (d.get("affixes") == [] and not d.get("nominal_endings"))
    return True


def _has_analyzer(code):
    with contextlib.suppress(Exception):
        import analyzer
        return bool(analyzer.available(code))
    return False


def _has_bilingual(code):
    with contextlib.suppress(Exception):
        import lookup
        return bool(lookup.available(code))
    return False


def starting(code, text, limit=STARTING_MAX):
    """Headwords that begin with `text`, folded, shortest first (owndict.starting once the dict lane has it)."""
    od = _owndict()
    if hasattr(od, "starting"):
        return list(od.starting(code, text, limit=limit, **DOOR_SOURCES))
    f = od.fold(text, code)
    if not f:
        return []
    out, seen = [], set()
    for x, c in od._open(code, **DOOR_SOURCES):    # TEMPORARY, until owndict.starting: the entry_folded index, a range
        if x.get("format") == "bilingual":
            rows = c.execute("SELECT id, headword, pos FROM entry WHERE headword >= ? AND headword < ? "
                             "ORDER BY length(headword), headword LIMIT ?", (text, text + "\uffff", limit * 3))
            got = [(i, w, p, od._bi_kind(w, p)) for i, w, p in rows]
        else:
            got = c.execute("SELECT id, word, pos, kind FROM entry WHERE folded >= ? AND folded < ? "
                            "ORDER BY length(folded), folded LIMIT ?", (f, f + "\uffff", limit * 3)).fetchall()
        for i, w, p, k in got:
            if (x["key"], w) in seen:           # once in each dictionary: every dictionary in its own right
                continue
            seen.add((x["key"], w))
            out.append({"id": od._id(code, x, i), "headword": w, "pos": p or "", "kind": k or "",
                        "source": "%s.%s" % (code, x["key"])})
    out.sort(key=lambda r: (len(r["headword"]), r["headword"]))
    return out[:limit]


def _one_each(us):
    """The longer entries once by headword in each dictionary (the Persian file has دست خوش as four pages'
    entries): the first.  Two dictionaries' entries of one headword are both kept, each in its own right."""
    seen, out = set(), []
    for u in us:
        if (u.get("source"), u["headword"]) not in seen:
            seen.add((u.get("source"), u["headword"]))
            out.append(u)
    return out


def SEARCH_PART(a):
    """What a lookup decides in the door's answer (lib/lookupboth.answer): compared, and carried as `also`."""
    return {k: a.get(k) for k in ("groups", "entries", "units", "starting", "sentence")} if a.get("q") else None


def _resolved(code):
    """Does the door's look-up go through the one resolver (lib/resolve.py, the language's "new_lookup")?"""
    with contextlib.suppress(Exception):
        import resolve
        return bool(resolve.new_lookup(code))
    return False


def _src_of(e):
    src = e.get("source")
    if isinstance(src, dict):          # an entry as entry() gives it: its source drawn for the page
        src = src.get("id")
    return src or str(e.get("id") or "").split(":")[0]


def sentence(q, s, at):
    """The word's sentence as the door keeps it, {"text", "at", "len"} in code points, or None: `s` must hold `q` at
    `at`; where it does not, the first place `q` stands in it; where it is nowhere, the sentence is dropped without a
    word.  A sentence longer than SENTENCE_MAX is trimmed around the word."""
    if not s or not q:
        return None
    s = unicodedata.normalize("NFC", str(s))
    try:
        at = int(at)
    except (TypeError, ValueError):
        at = -1
    given = at
    if not (0 <= at and s[at:at + len(q)] == q):
        at = s.find(q)
    if at < 0:
        # the word as it stands in its sentence, whatever its case: "Yüz kişi geldi." holds yüz (driven 12-26),
        # compared letter by letter so the places stay the sentence's own
        low = q.lower()
        same = [i for i in range(len(s) - len(q) + 1) if s[i:i + len(q)].lower() == low]
        at = given if given in same else (same[0] if same else -1)
        if at < 0:
            return None
    if len(s) > SENTENCE_MAX:
        a = max(0, min(at - (SENTENCE_MAX - len(q)) // 2, len(s) - SENTENCE_MAX))
        s, at = s[a:a + SENTENCE_MAX], at - a
    return {"text": s, "at": at, "len": len(q)}


PIECES_MAX = 8          # a compound's pieces in its sentence (the coordinator's contract, 12-26)


def given_pieces(s, pieces):
    """A COMPOUND THE PAGE ALREADY RESOLVED (هیچ جایِ -> هیچ‌جا, rufe ... an -> anrufen): the sentence with the
    places of its pieces, "<at>:<len>,..." in code points of `s` as sent -- 1 to PIECES_MAX, in order, not
    overlapping, each inside s -- as {"text", "pieces", "as_given"}, or None where the list is malformed (the
    sentence dropped silently).  q is then taken as given: never looked for in s, never read by the analyzer."""
    if not s:
        return None
    s = str(s)
    got = []
    try:
        for part in str(pieces).split(","):
            a, n = part.split(":")
            got.append([int(a), int(n)])
    except ValueError:
        return None
    if not 1 <= len(got) <= PIECES_MAX:
        return None
    end = 0
    for a, n in got:
        if a < end or n < 1 or a + n > len(s):
            return None
        end = a + n
    if len(s) > SENTENCE_MAX:                   # trimmed around the pieces, where they fit
        first, last = got[0][0], got[-1][0] + got[-1][1]
        if last - first > SENTENCE_MAX:
            return None
        cut = max(0, min(first - (SENTENCE_MAX - (last - first)) // 2, len(s) - SENTENCE_MAX))
        s, got = s[cut:cut + SENTENCE_MAX], [[a - cut, n] for a, n in got]
    return {"text": s, "pieces": got, "as_given": True}


def read_in(code, sent):
    """The word read in its sentence (read_here), by a paired computer's analyzer where none for the language is
    installed here (syncjobs.read_word: a device has none): the same three, the reading naming that computer ("by")."""
    got = read_here(code, sent)
    if got[1] and got[1]["what"] == "analyzer":
        with contextlib.suppress(Exception):
            import appmode
            import syncjobs
            lent = syncjobs.read_word(base_code(code), sent)
            # a computer that could install its own says that, unless another one read the word
            if lent and (lent[0] or appmode.on()):
                return lent
    return got


def read_here(code, sent):
    """The word read in its sentence by the computer's analyzer: ({"lemma", "upos"}, None, token) for the token over
    the word -- the first whose span meets the word's, as the reader's panel takes it (glossunits._attach) -- or
    (None, {"what", "why"}, None) saying in words why the sentence was not used."""
    import analyzer
    code = base_code(code)                      # a variety is read by its language's analyzer
    name = languages.get_or_default(code).name
    if not (languages.get_or_default(code).analysis or {}).get("morphology"):
        return None, {"what": "none", "why": "The sentence was not used: Parseh has no linguistic analyzer for %s, "
                      "so the word is answered as typed alone." % name}, None
    if not analyzer.available(code):
        return None, {"what": "analyzer", "why": "The sentence was not used: no linguistic analyzer for %s is "
                      "installed, so the word is answered as typed alone." % name}, None
    with contextlib.suppress(Exception):
        r = analyzer.analyze(code, sent["text"])
        t = next((t for t in r.tokens or () if t.start < sent["at"] + sent["len"] and t.end > sent["at"]), None)
        if t is not None:
            w = t.words[0] if t.words else None
            lemma = (t.selection.lemma if t.selection and t.selection.lemma else None) or (w.lemma if w else None)
            if lemma:
                # the token as the analyzer's plain record (resolve.in_sentence takes it so), which copies cleanly
                plain = analyzer.to_plain(r)["tokens"][list(r.tokens).index(t)]
                return {"lemma": lemma, "upos": (w.upos if w else None) or ""}, None, plain
            # READINGS AND NO CHOICE (a morphological analyzer without a tagger: Starlang's Turkish gave "Yüz kişi
            # geldi." yüz as an adjective, a noun, a number and yüzmek as a verb, 12-26): said as it is
            got = {}
            for c in getattr(t, "candidates", None) or ():
                if getattr(c, "lemma", None):
                    got.setdefault(c.lemma, [])
                    u = UPOS_WORDS.get(getattr(c, "upos", "") or "")
                    if u and u not in got[c.lemma]:
                        got[c.lemma].append(u)
            if got:
                said = ", ".join("%s (%s)" % (k, ", ".join(v)) if v else k for k, v in list(got.items())[:4])
                return None, {"what": "unchosen", "why": "The sentence was not used: the analyzer gives readings of "
                              "this word here, %s, and chooses none, so it is answered as typed alone." % said}, None
    return None, {"what": "unread", "why": "The sentence was not used: the analyzer did not read this word in it, "
                  "so it is answered as typed alone."}, None


# a part of speech in words (the page's UPOS_WORD, lib/dictdoor.js)
UPOS_WORDS = {"NOUN": "a noun", "PROPN": "a name", "VERB": "a verb", "AUX": "a verb", "ADJ": "an adjective",
              "ADV": "an adverb", "PRON": "a pronoun", "ADP": "a preposition", "NUM": "a number", "DET": "a determiner",
              "CCONJ": "a conjunction", "SCONJ": "a conjunction", "PART": "a particle", "INTJ": "an interjection"}


def _of_variety(src, variety):
    """Is this dictionary the variety's own: one that declares it, or a variety's bilingual ("bilingual-egy")."""
    return src.get("variety") == variety or str(src.get("key") or "").endswith("-" + variety)


def search(code, q, s=None, at=None, variety=None, pieces=None):
    """What the door finds for `q` in the language's own dictionaries (docs/dictionary.md "Finding a word").

    EVERY DICTIONARY IN ITS OWN RIGHT (the owner, 2026-12-25): each installed dictionary is searched for itself,
    in the registry's order, and its hits are given under its own name in `groups` -- none merged, none hidden, and
    none left out because another dictionary has the word as written: a dictionary with no exact hit is still read
    by form, through the analyzer and the endings, and its longer entries and its headwords that begin with `q` are
    its own.  `entries`, `units` and `starting` are the groups' rows one after the other, each naming its source."""
    od = _owndict()
    code = base_code(code)
    q = unicodedata.normalize("NFC", (q or "").strip())[:120]
    ss = sources(code)
    out = {"ok": True, "lang": code, "q": q, "to": default_to(code), "entries": [], "units": [], "starting": [], "sources": ss,
           "tried": [], "missing": [], "groups": [], "notice": notice(code)}
    if not q:
        return out
    sent = sentence(q, s, at) if pieces is None else given_pieces(s, pieces)
    reading, why, token = None, None, None
    # THE TEXT'S VARIETY (variety=<key>, lib/languages.json): among the sections that answer, its own come first;
    # nothing hidden, no choice to make, an unknown key ignored
    keys = [v["key"] for v in languages.get_or_default(code).varieties or ()]
    variety = variety if variety in keys else None
    if variety:
        out["variety"] = variety
    have = [x for x in ss if x["installed"]]
    if sent is not None:
        reading, why, token = (None, {"what": "given", "why": ""}, None) if sent.get("as_given") else \
            read_in(code, sent) if have else (None, {"what": "dictionary", "why": ""}, None)
        out["sentence"] = dict(sent, used=reading is not None, **(reading or {}), **(why or {}))
    if not have:
        out["missing"].append({"what": "dictionary", "why": "No dictionary in %s is here yet."
                               % languages.get_or_default(code).name})
        return out
    names = {x["id"]: x["name"] for x in ss}
    as_written = None

    def form_rows():                             # another dictionary's own "form of" row, the device's means too
        out_ = []
        for e in as_written or ():
            if e.get("via") == "form" and e.get("of"):
                r = (e["of"], "%s lists %s as a form of %s" % (names.get(_src_of(e), _src_of(e)), q, e["of"]))
                if r not in out_:
                    out_.append(r)
        return out_
    ways = (("variant", True, lambda: _variants(code, q)),
            ("forms", True, form_rows),
            ("analyzer", _has_analyzer(code), lambda: [(w, "the analyzer reads it as %s" % w)
                                                       for w in _analyzer_lemmas(code, q)]),
            ("bilingual", _has_bilingual(code), lambda: [(w, "the dictionary's look-up reads it as %s" % w)
                                                         for w in _dictionary_lemmas(code, q)]),
            ("endings", _has_rules(code), lambda: _ending_routes(code, q)))
    # TEMPORARY, these ways, for a language still on the established lookup: under the new lookup ("new_lookup",
    # lib/resolve.py) each is a step of the one resolver, under its guards, and the door runs none of its own
    routes = {}                                  # each way's readings, asked once for every dictionary

    def routes_of(name, get):
        if name not in routes:
            routes[name] = [g if len(g) == 3 else tuple(g) + (0,) for g in get()]
        return routes[name]

    twins, twins_first = _traditional(code, q)
    found = {}                                   # entries by form, asked once, shared out to the dictionaries

    def entries_of(form):
        if form not in found:
            # shown whole, credited; the word itself read as its sentence reads it where it came with one (the
            # resolver's own in_sentence, under the new lookup: the token changes nothing under the established)
            found[form] = od.entries(code, form, usual_first=False, quoted=True, token=token if form == q else None,
                                     **DOOR_SOURCES)
        return found[form]

    as_written = entries_of(q)
    # the words a dictionary holds as written: the endings are guessed in another only where they land on one of them
    known = {od.fold(e["headword"], code) for e in as_written if e.get("via") == ""}
    out["tried"].append("as written")
    resolved = _resolved(code)
    all_units = od.units(code, q, **DOOR_SOURCES)
    said = None                                  # what the installed readings say of the word, asked once
    all_starting = starting(code, q, limit=STARTING_MAX * max(1, len(have)))
    for src in have:
        sid = src["id"]
        g = {"source": sid, "name": src["name"], "licence": src["licence"], "url": src["url"], "by": src["by"],
             "entries": [], "units": [], "starting": [], "tried": ["as written"]}
        seen = set()

        def add(es, via=None, how=""):
            for e in es:
                if _src_of(e) != sid or e["id"] in seen:
                    continue
                seen.add(e["id"])
                b = _brief(e)
                b["source"] = sid
                if via:
                    b["via"], b["how"] = via, how or b["how"]
                g["entries"].append(b)

        # A SIMPLIFIED CHINESE WORD'S TRADITIONAL PAGES ARE ITS OWN (lookup.RULE_ZH_TWINS: 后 is 後 "after" too, 仅 is 僅
        # "only"): before its own page where the common word is there, and before a page only a form row leads to
        pages = [dict(e, via="lemma") for w in twins for e in entries_of(w)
                 if _src_of(e) == sid and not e.get("via") and e["headword"] == w]
        own_page = any(_src_of(e) == sid and not e.get("via") for e in as_written)
        if twins_first or not own_page:
            add(pages, via="lemma", how=TRADITIONAL)
        add(as_written)
        add(pages, via="lemma", how=TRADITIONAL)
        if not g["entries"] and resolved:
            # under the new lookup each of these ways is a step of the one resolver, under its guards (variants,
            # form rows and the bilingual dictionary's, the analyzer's lemma, the endings, the spoken pass): the
            # entries above are what it found by them, and the door looks up nothing of its own (round three)
            for name, ok, _get in ways:
                if ok:
                    g["tried"].append(name)
                    if name not in out["tried"]:
                        out["tried"].append(name)
        elif not g["entries"]:
            for name, ok, get in ways:
                if not ok:
                    continue
                g["tried"].append(name)
                if name not in out["tried"]:
                    out["tried"].append(name)
                found_at = None
                for form, how, depth in routes_of(name, get):
                    if name == "endings" and known and od.fold(form, code) not in known:
                        continue        # a guess off a word another dictionary holds as written (the resolver's M40)
                    if found_at is not None and depth > found_at:
                        break           # the fewest endings taken off that find anything, as the readers' look-up
                    n = len(g["entries"])
                    add(entries_of(form), via="lemma", how=how)
                    if len(g["entries"]) > n and found_at is None:
                        found_at = depth
                if g["entries"]:
                    break
        # several lemmas for the one written word: the commoner first, by what is installed (می‌روم: رفتن, to go,
        # before رُفتن, to sweep); the page's order alone, what the engine reads is as it was
        if len({e["headword"] for e in g["entries"]}) > 1 and not pages:
            import resolve
            said = said or resolve.witnesses(code, q)
            g["entries"] = resolve.commoner_first(code, q, g["entries"], said)
        us = [u for u in all_units if u["source"] == sid]
        if not us and g["entries"]:
            us = [u for u in od.units(code, g["entries"][0]["headword"], **DOOR_SOURCES) if u["source"] == sid]
        us = _one_each(us)
        g["units"] = [{"id": u["id"], "headword": u["headword"], "kind": u["kind"], "pos": u.get("pos") or "",
                       "source": u["source"]} for u in us[:UNITS_MAX]]
        g["units_more"] = max(0, len(us) - UNITS_MAX)
        # once a headword (a dictionary with four entries evç has one page of them): the entry's page names the others
        g["starting"] = _one_each([x for x in all_starting if _src_of(x) == sid and x["id"] not in seen
                                   and x["headword"] != q])[:STARTING_MAX]
        out["groups"].append(g)
        out["entries"] += g["entries"]
        out["units"] += g["units"]
        out["starting"] += g["starting"]
    # THE SECTIONS THAT ANSWER COME FIRST (the coordinator, 12-26): those with an entry for the word, in their order,
    # then those without, in theirs -- a person who types ساختن reads "to make" before thirty longer entries of a
    # dictionary that has no entry for it.  The page's top line names them in this order too
    if reading:
        _by_the_sentence(code, q, reading, out, entries_of)
        # how many entries carry the analyzer's reading: none (a reading no entry has, as UDPipe's "parte, a verb"
        # for tu parti) and the page says so, every entry standing where the word alone puts it
        out["sentence"]["marked"] = sum(1 for g in out["groups"] for e in g["entries"] if e.get("in_sentence"))
    mine = {x["id"] for x in ss if variety and _of_variety(dict(x, key=x["id"].split(".", 1)[-1]), variety)}
    out["groups"].sort(key=lambda g: (not g["entries"], not (g["entries"] and g["source"] in mine)))
    out["units_more"] = sum(g["units_more"] for g in out["groups"])
    if not out["entries"]:
        out["nowhere"] = forms_nowhere(code, q)
        out["missing"] = missing(code)
    return out


def _by_the_sentence(code, q, reading, out, entries_of):
    """A WORD READ IN ITS SENTENCE ORDERS AND MARKS, AND REMOVES NOTHING: in each dictionary's section the entries
    whose headword and part of speech are the sentence's reading come first, marked `in_sentence`; a lemma the word
    alone did not reach is asked of every dictionary as written and shown first, marked.  The others stay, in order.
    Under the new lookup the resolver already reads the word as that lemma (owndict.entries' token), so the second ask
    is made only where nothing reached it: the established lookup, which reads no token."""
    import glossing
    od = _owndict()
    lf, want = od.fold(reading["lemma"], code), glossing.UPOS.get(reading.get("upos") or "", ())
    same = lambda e: od.fold(e["headword"], code) == lf
    fits = lambda e: same(e) and (not want or not e.get("pos") or e["pos"].lower() in want)
    if reading["lemma"] != q and not any(same(e) for g in out["groups"] for e in g["entries"]):
        for e in entries_of(reading["lemma"]):
            g = next((g for g in out["groups"] if g["source"] == _src_of(e)), None)
            if g is not None and e.get("via") == "" and e["id"] not in {x["id"] for x in g["entries"]}:
                b = _brief(e)
                b.update(source=g["source"], via="lemma", how="the analyzer reads it in your sentence as %s" % reading["lemma"])
                g["entries"].append(b)
    for g in out["groups"]:
        first = [e for e in g["entries"] if fits(e)]
        for e in first:
            e["in_sentence"] = True
        g["entries"] = first + [e for e in g["entries"] if not fits(e)]
    out["entries"] = [e for g in out["groups"] for e in g["entries"]]
    if out["entries"]:
        out.pop("nowhere", None)
        out["missing"] = []


def forms_nowhere(code, q):
    """The lemmas a form row names for `q` that the file has no entry for: [{"lemma", "source"}].  The form is
    known, its entry is not (Italian case -> casa, 12-25): the page says so instead of "nothing found".  TEMPORARY
    reading of owndict's open files, until owndict answers it."""
    od = _owndict()
    f, out = od.fold(q, code), []
    for x, c in od._open(code):
        if x.get("format") == "bilingual":
            continue
        with contextlib.suppress(Exception):
            for (lemma,) in c.execute("SELECT DISTINCT lemma FROM form WHERE folded = ? LIMIT 5", (f,)):
                out.append({"lemma": lemma, "source": "%s.%s" % (code, x["key"])})
    return out


# Where a language's own dictionaries are reached through its analyzer, measured (the forms lane, 2026-12-25, on the
# dict lane's 2,000 Arabic running words): ar.own.wiktionary leaves 12.9 % unfound without the analyzer, 7.1 % with
# it; ar.own.wikidata 22.7 % and 16.9 %.  No further rule reduction for Arabic (a blind reader held 55 % of the broader
# rules' answers wrong), so the page says it on every search of the language, found or not.
NEEDS_ANALYZER = {"ar": "Many %s words are found only through the linguistic analyzer: without it about 13 running "
                        "words in 100 are not found in the Arabic Wiktionary, with it about 7."}


def notice(code):
    """What a search of the language says above its results where its analyzer is missing: {"what", "why"} or None."""
    code = base_code(code)
    if code not in NEEDS_ANALYZER or _has_analyzer(code):
        return None
    return {"what": "analyzer", "why": NEEDS_ANALYZER[code] % languages.get_or_default(code).name}


def missing(code):
    """What would find more where nothing was found: [{"what", "why"}], each in words for the page."""
    name, inflects = languages.get_or_default(code).name, _inflects(code)
    out = []
    if not _has_analyzer(code):
        out.append({"what": "analyzer", "why": "A linguistic analyzer for %s would read %s (Settings → Linguistic "
                    "analysis, on a computer)." % (name, "an inflected form as its dictionary word" if inflects
                                                   else "a longer run as the dictionary words it is made of")})
    if not _has_bilingual(code):
        out.append({"what": "bilingual", "why": "The %s dictionary of Reading help knows more %s (Settings → "
                    "Reading help)." % (name, "inflected forms" if inflects else "words")})
    if inflects and not _has_rules(code):
        out.append({"what": "endings", "why": "Parseh has no rules for the endings of %s words: only a word "
                    "written as the dictionary writes it, or a form it lists, is found." % name})
    return out


# ---------------------------------------------------------------- an entry

def _sentences(e, code=None):
    """Every text of the entry that can be translated or glossed, in the page's order, each with the language it is
    written in (`lang`): a definition in the one its dictionary explains in (explained_in: English for a bilingual
    dictionary's), an example in the headword's.  Translate, Gloss with Parseh and the review act
    only on those in the headword's (_work); the word links on each in its own."""
    code = base_code(code or e.get("lang") or _src_of(e).split(".")[0])
    defs = explained_in(e) or code
    out = []
    for s in e.get("senses") or ():
        if s.get("definition"):
            out.append({"key": "s%d" % s["n"], "text": s["definition"], "lang": defs})
        if s.get("citations"):          # a sense's citations after its opening run: given on request (`cite`)
            out.append({"key": "s%d.c" % s["n"], "text": s["citations"], "lang": defs, "cite": True})
        for m, x in enumerate(s.get("cited") or ()):
            if x.get("text"):
                out.append({"key": "s%d.e%d" % (s["n"], m), "text": x["text"], "lang": code})
    for x in out:
        x["hash"] = _hash(x["text"])
    return out


def _work(e, code, to, keys=None, cites=False):
    """The texts a Translate or a Gloss with Parseh acts on: those written in the headword's language, never another's
    (a bilingual dictionary's English definitions; the owner, 2026-12-30), only `keys` where given; a sense's
    citations after its opening run only on request (`cites`, or named in `keys`)."""
    return [x for x in _sentences(e, code) if x["lang"] == base_code(code) != to and (not keys or x["key"] in keys)
            and (not x.get("cite") or cites or (keys and x["key"] in keys))]


def entry(code, eid, to=""):
    od = _owndict()
    code = base_code(code)
    e = any_entry(code, eid)           # the senses in the page's order: the entry as the dictionary has it
    if e is None:
        raise DoorError("No such entry here: %s" % eid, 404)
    e = dict(e)
    e["ok"] = True
    e["lang"] = code
    e["to"] = to or default_to(code)
    e["explained_in"] = explained_in(e)
    sid = e.get("source") or _src_of(e)
    # WHO TRANSLATED AN EXAMPLE: a dictionary's own, or (the written database) a person's, in the collection its
    # ref names ("CoVoST 2, covost:xpair:49063"): the page says which
    e["trans_by"] = "person" if (od.declared(sid)[1] or {}).get("format") == "written" else "dictionary"
    e["units"] = [{"id": u["id"], "headword": u["headword"], "kind": u["kind"], "source": u["source"]}
                  for u in _one_each(od.units(code, e["headword"], **DOOR_SOURCES)) if u["id"] != eid and u["source"] == sid][:UNITS_MAX]
    e["sentences"] = _sentences(e, code)
    ss = sources(code)
    if e.get("online"):                # an online dictionary's entry: its source, its link and the day it was asked
        o = e["online"]
        e["source"] = {"id": sid, "name": "%s (online)" % o["name"], "licence": "", "url": o["link"],
                       "credit": o["credit"], "online": True, "day": o["day"],
                       "via": o.get("via") or "", "more": o.get("more") or 0, "others": o.get("others") or 0}
    else:
        e["source"] = next((s for s in ss if s["id"] == sid), {"id": sid})
    e["elsewhere"] = elsewhere(code, e["headword"], eid, ss)
    gl, tr = store_gloss(code, e["to"], e)
    e["kept"] = {"translation": _with_mine(code, eid, e["to"], tr), "gloss": gl}
    e["review"] = review_state(code, e["to"], eid)
    return e


def any_entry(code, eid):
    """An entry by id: an installed dictionary's (owndict), or one fetched from an online dictionary and kept on this
    install ("online.<key>:<word>", lib/onlinedict.py) -- None where there is none."""
    import onlinedict
    p = onlinedict.parse_id(eid)
    if p is None:
        return _owndict().entry(code, eid)
    key, word, path, k = p
    d = onlinedict.kept(code, key, word, path)
    if not d or d.get("state") != "entry" or not 0 <= k < len(d.get("entries") or ()):
        return None
    return onlinedict.as_entry(code, key, d, k)


def elsewhere(code, headword, eid, ss=None):
    """The headword's other entries, in every installed dictionary of the language, the entry's own included (its
    other pages), in the registry's order: [{"source", "name", "licence", "entries": [brief]}] -- each dictionary in
    its own right, none merged; each entry opened on its own page, where its Translate and Gloss are its own."""
    od = _owndict()
    hits = [x for x in od.entries(code, headword, usual_first=False, quoted=True, **DOOR_SOURCES) if x.get("via") == "" and x["id"] != eid]
    out = []
    for src in (ss if ss is not None else sources(code)):
        if not src["installed"]:
            continue
        es = [_brief(x) for x in hits if _src_of(x) == src["id"]]
        if es:
            out.append({"source": src["id"], "name": src["name"], "licence": src["licence"], "by": src["by"],
                        "entries": es})
    # an online dictionary's answer for the headword, where one was fetched before (nothing is asked here)
    import onlinedict
    if onlinedict.switched_on():
        for r in onlinedict.rows(code):
            d = onlinedict.kept(code, r["key"], headword)
            if d and d.get("state") == "entry":
                xs = [onlinedict.as_entry(code, r["key"], d, k) for k in range(len(d.get("entries") or ()))]
                xs = [_brief(x) for x in xs if x["id"] != eid]
                if xs:
                    out.append({"source": "online.%s" % r["key"], "name": "%s (online)" % r["name"], "licence": "",
                                "entries": xs})
    return out


# ---------------------------------------------------------------- what is kept

def _kept_dir(code):
    return os.path.join(STORE or os.path.join(_AT["root"], "dictionary"), code)


def _file(code, eid):
    """BY THE ENTRY'S CONTENT, NEVER BY ITS ROW (a0.8.8): a rebuilt dictionary numbers its rows anew, and what was kept
    for casa vanished from its page (a0.8.7 named the file by the id)."""
    safe = re.sub(r"[^A-Za-z0-9._-]", "-", eid)
    if eid.startswith("online."):       # an online entry's id holds the word: two words never share a file
        safe = "%s-%s" % (safe[:60], hashlib.sha256(eid.encode("utf-8")).hexdigest()[:16])
    else:
        e = any_entry(code, eid)
        if e is not None:
            said = json.dumps([e["headword"]] + [x["hash"] for x in _sentences(e, code)])
            safe = "%s-%s" % (re.sub(r"[^A-Za-z0-9._-]", "-", eid.rpartition(":")[0]),
                              hashlib.sha256(said.encode("utf-8")).hexdigest()[:16])
    return os.path.join(_kept_dir(code), safe + ".json")


def _load_kept(p):
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


_MISSED = {}            # a kept file looked for and not found -> its folder's time then: not looked for again until it changes


def _read(code, eid):
    p = _file(code, eid)
    d = _load_kept(p)
    if d is None and not eid.startswith("online."):
        with _LOCK:
            d = _found_again(code, eid, p)
    return d or {}


def _found_again(code, eid, p):
    """What was kept for this entry under another name (its row's, a0.8.7; or its content's before one of its lines
    changed): the file of the same dictionary and headword that holds most of its texts, by their hashes -> the kept
    record under the entry's own name, or None.  A file all of whose texts are this entry's is moved; of one that holds
    others too, this entry's are copied and the file stays.  A text the entry has not is never given."""
    folder = os.path.dirname(p)
    try:
        at = os.stat(folder).st_mtime_ns
    except OSError:
        return None
    if _MISSED.get(p) == at:
        return None
    e = any_entry(code, eid)
    src, best = eid.rpartition(":")[0], None
    here = {x["hash"] for x in _sentences(e, code)} if e else set()
    for n in sorted(os.listdir(folder)) if here else ():
        old = _load_kept(os.path.join(folder, n)) if n.endswith(".json") else None
        if not old or str(old.get("id") or "").rpartition(":")[0] != src or old.get("headword") != e["headword"]:
            continue
        mine, others = {}, 0
        for kind in ("translation", "gloss"):
            for to, box in (old.get(kind) or {}).items():
                got = {h: v for h, v in box.items() if h in here}
                others += len(box) - len(got)
                if got:
                    mine.setdefault(kind, {})[to] = got
        many = sum(len(b) for k in mine.values() for b in k.values())
        if many and (best is None or many > best[0]):
            best = (many, others, n, dict(mine, id=eid, headword=e["headword"], lang=code))
    if best is None:
        _MISSED[p] = at
        return None
    _write(code, eid, best[3])
    if not best[1]:
        os.remove(os.path.join(folder, best[2]))
    return best[3]


def _write(code, eid, d):
    p = _file(code, eid)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(tmp, p)


def keep(code, eid, to, kind, items):
    """Keep translations or glosses of an entry's sentences: {hash: value}, merged into what is kept."""
    if kind not in ("translation", "gloss"):
        raise DoorError("Keep a translation or a gloss.")
    code = base_code(code)
    e = any_entry(code, eid)
    if e is None:
        raise DoorError("No such entry here: %s" % eid, 404)
    hashes = {x["hash"] for x in _sentences(e, code)}
    with _LOCK:
        d = _read(code, eid)
        d.update(id=eid, headword=e["headword"], lang=code)
        box = d.setdefault(kind, {}).setdefault(to, {})
        n = 0
        for h, v in (items or {}).items():
            if h in hashes and isinstance(v, dict):
                box[h] = dict(v, at=int(time.time()))
                n += 1
        _write(code, eid, d)
    return n


# ---------------------------------------------------------------- glossing (a computer)

def on_device():
    with contextlib.suppress(Exception):
        import appmode
        return bool(appmode.on())
    return False


# ---------------------------------------------------------------- glossing: the pages lane's sentence store
# (lib/texts.py, docs/texts.md).  The door cuts nothing and keeps no gloss of its own: each text of an entry is split
# into sentences by texts.split, handed to texts.gloss_sentences under the source "dictionary:<entry id>" (the store
# cuts them, by texts.chunks, glosses them one a call and stamps each record with what made it), and read back by
# texts.sentence.

def _parts(text, lang):
    """A text of an entry as the store's sentences, by the abbreviations of the language it is written in (_sentences'
    `lang`: a bilingual dictionary's definition is English)."""
    import texts
    got = [x for para in texts.split(text, lang) for x in para]
    return got or [re.sub(r"\s+", " ", text or "").strip()]


def _shown(text, lang, to, again=False):
    """A text of an entry as the store's sentences it is shown by (texts.shown: a gloss kept by a0.8.10's split is still
    the text's); `again`, those Gloss again glosses."""
    import texts
    got = [x for para in texts.to_gloss(text, texts.code_of(lang), to, again) for x in para]
    return got or _parts(text, lang)


def _source(eid):
    return "dictionary:%s" % eid


def store_gloss(code, to, e):
    """The entry's texts as the sentence store holds them -> ({hash: {"chunks", "made", "alone", "measured",
    "better"}}, {hash: {"text", "by"}}): a text counts as glossed when every one of its sentences has chunks.

    WHICH WAY A GLOSS WAS MADE (the coordinator, 12-26, on the look server's 697 records): `alone`, no translator
    at all; `measured`, every sentence made by the two translators' line (glossing.line_for joint), which writes each
    chunk's doubt record (texts._record_of) -- "translator" among the levels does not say it: the old word-by-word
    line has it too.  A gloss not `measured` is never shown as the full gloss, and Gloss again is offered where this
    install now runs the line."""
    import jobplace
    import texts
    gl, tr = {}, {}
    names = {}
    now = {}
    joint = {}
    for s in _sentences(e, code):       # each in the store of its own language: one kept before a0.8.8 is still shown
        lang = s["lang"]
        if lang == to:
            continue
        c = texts.code_of(lang)
        recs = [texts.sentence(c, to, x) for x in _shown(s["text"], lang, to)]
        if recs and all(r and r.get("chunks") for r in recs):
            made = [r.get("made") for r in recs]
            alone = any(not m or "translator" not in (m.get("levels") or ()) for m in made)
            # (a review that wrote every chunk of a sentence leaves no doubt in it: that is no lesser gloss)
            measured = all(r.get("by") == "person" or texts._reviewed_any(r) or any("doubt" in ch for ch in r["chunks"])
                           for r in recs)
            if lang not in now:
                now[lang] = texts.here(lang, to)    # asked once per language for the entry's records
            better = []
            for r in recs if lang == base_code(code) else ():       # another language's is not glossed again (_work)
                for why in texts.better(lang, to, r, None, now[lang]):
                    if why not in better:
                        better.append(why)
            if lang == base_code(code) and now[lang][2] and not on_device() and \
                    texts.shown(s["text"], c, to)[1] == "before":
                better.append(texts.RECUT)
            if lang == base_code(code) and not measured and now[lang][2] and not on_device():
                if lang not in joint:
                    joint[lang] = _joint(lang, to)
                if joint[lang]:
                    better.append("it reads the whole sentence now, not word by word")
            gl[s["hash"]] = {"chunks": [ch for r in recs for ch in r["chunks"]], "by": recs[0].get("by") or "parseh",
                             "made": made[0], "on": jobplace.on_said([m.get("on") for m in made if isinstance(m, dict)]),
                             "alone": alone, "measured": measured, "better": better}
        if recs and all(r and (r.get("translation") or {}).get("text") for r in recs):
            pid = recs[0]["translation"].get("by") or ""
            if pid not in names:
                names[pid] = _translator_name(pid) if pid else ""
            tr[s["hash"]] = {"text": " ".join(r["translation"]["text"] for r in recs),
                             "by": {"id": pid, "name": names[pid]}}
    # WHICH CHUNKS PARSEH WAS NOT SURE OF, by the reader's own decision (lib/glossdoubt.py): a doubt record is kept for
    # a sure chunk too, and the page marked every one that had it.  Copies: the store's chunks are not touched
    import glossdoubt
    for g, marked in zip(gl.values(), glossdoubt.unsure([g["chunks"] for g in gl.values()])):
        g["chunks"] = marked
    return gl, tr


def _joint(lang, to):
    """Does this install read the pair by the two translators' line now (glossing.line_for)?"""
    with contextlib.suppress(Exception):
        import glossing
        return bool(glossing.line_for(texts_code(lang), to).get("joint"))
    return False


def texts_code(lang):
    return languages.get_or_default(lang).code.split(".")[0]


def _translator_name(pid):
    try:
        import translators
        p = translators.get(pid)
        return (p.PROVIDER.get("name") if p is not None else None) or pid
    except Exception:                                          # noqa: BLE001
        return pid


def _word_of(code, eid):
    """The entry's word, as a job of its is called ("Gloss 2 sentences of “casa”"); its id where it is not here."""
    e = any_entry(base_code(code), eid)
    return (e or {}).get("headword") or eid


def gloss(code, eid, to, keys=None, h=None, body=None, again=False, cites=False):
    """Gloss with Parseh the entry's texts not glossed yet, through the sentence store: on a computer the store's
    task (followed at GET glossed); on a device, where the store raises ValueError, the gloss job to a paired
    computer (the pages lane's surface "sentences"), whose records come back by sync."""
    import texts
    code = base_code(code)
    e = any_entry(code, eid)
    if e is None:
        raise DoorError("No such entry here: %s" % eid, 404)
    out = {"ok": True, "left": 0, "task": None}
    running = None if on_device() else _running(e, code, eid, to)
    if running:                 # ONE PRESS AT A TIME for an entry: a second press follows the one that runs
        got, tr = store_gloss(code, to, e)
        return dict(out, task=running, gloss=got, translation=_with_mine(code, eid, to, tr))
    lang, sentences, left = _gloss_todo(e, code, to, keys, again, cap=GLOSS_MAX if on_device() else None, cites=cites)
    out["left"] = max(0, left)
    lend = {"surface": "sentences", "code": lang, "gloss": to, "variety": None, "sentences": sentences,
            "source": _source(eid)}
    if again:
        lend["again"] = True
    if sentences and on_device():
        # a device never runs Parseh's engine, whatever it holds: the gloss job to a paired computer
        if h is None:
            raise DoorError("Parseh glosses on a computer: send it to a paired computer.", 409)
        return ("lend", lend, "Parseh glosses on a computer: send these sentences to a paired computer.")
    if sentences and h is not None:
        # WHERE IT RUNS IS THE PERSON'S (a0.8.8, lib/jobplace.py): here, or a paired computer, never decided here
        import jobplace
        what, why = jobplace.decide("gloss", lend, body if isinstance(body, dict) else {})
        if what == "refused":
            raise DoorError(why, 409)
        if what != "here":
            return ("lend", lend, why)
    if sentences:
        try:
            out["task"] = texts.gloss_sentences(lang, to, sentences, _source(eid), None, again=bool(again))
            if out["task"]:
                _press_kept(out["task"], _words(_fresh(lang, to, sentences)[0]))
        except ValueError as x:
            if h is None:
                raise DoorError(str(x), 409)
            return ("lend", lend, str(x))
    got, tr = store_gloss(code, to, e)
    out.update(gloss=got, translation=_with_mine(code, eid, to, tr))
    return out


def _gloss_todo(e, code, to, keys=None, again=False, cap=None, cites=False):
    """What a press of Gloss with Parseh glosses -> (lang, sentences, texts left for the next press).  One
    task of the store, followed by the page; `cap` texts at most."""
    have, _ = store_gloss(code, to, e)
    if again:                   # Gloss again: the texts this install could now gloss better (texts.better)
        todo = [s for s in _work(e, code, to, keys, cites) if (have.get(s["hash"]) or {}).get("better")]
    else:
        todo = [s for s in _work(e, code, to, keys, cites) if s["hash"] not in have]
    first = todo[:cap] if cap else todo
    return code, [x for s in first for x in _shown(s["text"], s["lang"], to, again)], len(todo) - len(first)


def _already(e, code, to, keys, again, cites, lang):
    """The sentences of a press's scope (its language's texts) glossed already and not glossed again by it: a press
    counts and times only those still to gloss, and says how many it leaves (the coordinator, 12-26)."""
    have, _ = store_gloss(code, to, e)
    n = 0
    for s_ in _work(e, code, to, keys, cites):
        g = have.get(s_["hash"])
        if s_["lang"] == lang and g and not (again and g.get("better")):
            n += len(_shown(s_["text"], s_["lang"], to))
    return n


QUICK_S = 0.25             # a sentence glossed again with the same translators (driven 12-26: 263 in 54 s)


def _fresh(lang, to, sentences):
    """-> (the sentences a press glosses for the first time with what is installed, how many it glosses AGAIN with the
    same translators).  Those last are quick (the engine has them at hand: 263 in 54 s, against 4.4 s a fresh one on
    the look server, 12-26): they are neither timed as fresh nor counted in a pace."""
    import texts
    c, sig = texts_code(lang), _sig(lang, to)
    fresh, same = [], 0
    for x in sentences:
        made = (texts.sentence(c, to, x) or {}).get("made") or {}
        if isinstance(made, dict) and made.get("line") == sig:
            same += 1
        else:
            fresh.append(x)
    return fresh, same


def _presses_file():
    return os.path.join(STORE or os.path.join(_AT["root"], "dictionary"), "presses.json")


def _presses():
    try:
        with open(_presses_file(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _press_kept(task, fresh_words):
    """A press's fresh words, kept by its task's id, for the pace it leaves (the newest 50)."""
    with contextlib.suppress(OSError):
        d = _presses()
        d[task] = {"fresh_words": int(fresh_words), "at": time.time()}
        d = dict(sorted(d.items(), key=lambda kv: -float(kv[1].get("at") or 0))[:50])
        p = _presses_file()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, sort_keys=True)
        os.replace(p + ".tmp", p)


def _words(sentences):
    return sum(len(x.split()) for x in sentences)        # as glossjob._words counts a chunk's


def _sig(lang, to):
    import glossjob
    return glossjob._signature(languages.get_or_default(lang).code, to, None)


def _needs(lang, to):
    """What a person is told BEFORE a gloss where this install lacks the translators the pair's quality was measured
    with (glossladder.wanted, the install card's own answer): the gloss would be word by word (none is here), or read by one alone (a0.8.10).  "" where nothing is short."""
    with contextlib.suppress(Exception):
        import glossladder
        p = glossladder.ladder(texts_code(lang), to)
        if p["runs"] == "old" and any(g["level"] == "translator" for g in p["get"]):
            return ("The translators for %s into %s are not all installed, so Parseh would gloss word by word from the "
                    "dictionaries, which may be hard to follow." % (languages.get_or_default(lang).name,
                                                                   languages.get_or_default(to).name))
        if p["runs"] == "joint" and p["readers"] < p["want"] and any(g["level"] == "translator" for g in p["get"]):
            return ("One translator reads %s into %s here. Parseh glosses best with two, each checking the other."
                    % (languages.get_or_default(lang).name, languages.get_or_default(to).name))
    return ""


def gloss_estimate(code, eid, to, keys=None, again=False, cites=False):
    """How long a press would take here, said before it starts -> {"sentences", "words", "seconds" (None: not timed
    yet), "basis": "earlier" | "none", "ask": whether the page asks before starting, "say"}.  Nothing is glossed."""
    import glossjob
    code = base_code(code)
    e = any_entry(code, eid)
    if e is None:
        raise DoorError("No such entry here: %s" % eid, 404)
    lang, sentences, left = _gloss_todo(e, code, to, keys, again, cites=cites)
    fresh, same = _fresh(lang, to, sentences)
    n, words = len(sentences), _words(fresh)
    already = _already(e, code, to, keys, again, cites, lang)
    out = {"ok": True, "sentences": n, "words": words, "left": left, "already": already, "same": same, "lang": lang,
           "needs": _needs(lang, to) if n else ""}
    if not n:
        return dict(out, seconds=0, basis="none", ask=False, say="Nothing here needs glossing.")
    noun = "sentence" if n == 1 else "sentences"
    # TWO LINES (the coordinator, 12-26): what a person needs first -- the time, the sentences, what is left out --
    # then, quieter (`say_more`), how it was reckoned
    also = (" %d %s already glossed and not counted." % (already, "is" if already == 1 else "are")) if already else ""
    quick = ("%d of them %s glossed again with the same translators, which is quick. " % (
        same, "is" if same == 1 else "are")) if same else ""
    _pace_from_presses(lang, to)
    kept = glossjob.pace_kept(_sig(lang, to))
    if not fresh:                       # all glossed again with the same translators: quick, whatever the pace
        seconds = QUICK_S * same
        return dict(out, seconds=round(seconds, 1), basis="same", ask=seconds > ASK_ABOVE, say=(
            "%s for %d %s on this computer.%s" % (glossjob.duration(seconds).capitalize(), n, noun, also)),
            say_more="They are glossed again with the same translators, which is quick.")
    if not kept:
        return dict(out, seconds=None, basis="none", ask=True, say=(
            "Parseh has not timed glossing %s into %s on this computer yet: %d %s.%s" % (
                languages.get_or_default(lang).name, languages.get_or_default(to).name, n, noun, also)),
            say_more=quick + "The time left is said once the first are glossed.")
    seconds = kept["s_per_word"] * words
    per = glossjob.write_cost(languages.get_or_default(lang).code, to)
    if per:
        seconds = max(seconds, per * len(fresh))   # a writing model's own seconds, at least once a sentence
    seconds += QUICK_S * same
    return dict(out, seconds=round(seconds, 1), basis="earlier", ask=seconds > ASK_ABOVE, say=(
        "%s for %d %s on this computer.%s" % (glossjob.duration(seconds).capitalize(), n, noun, also)),
        say_more=quick + "Reckoned from the last gloss, with what is installed.")


_PACED = set()
_SEEN = {}                  # task -> [(when, sentences done)], as the page asked: this press's own pace, lately
OWN_LEAST_S = 90            # this press's own pace only once it has timed this long ...
OWN_LEAST_N = 8             # ... and this many sentences; the pair's kept pace before
WINDOW_S = 240              # ... over its last minutes, never its average since the start


def _seconds_left(task, done, total, ss, sig, began=None):
    """THE TIME LEFT OF A PRESS (the coordinator, 12-26: "6, 10, 13, 15, 17 minutes left" reads as broken): the pair's
    kept pace (glossjob's, a word's seconds), and once this press has timed enough of itself its own pace over its
    last minutes where that is SLOWER -- a fast start never makes a promise the rest breaks; by the words still to
    gloss (the press's sentences' mean).  With neither, the press's average since it began; None before that."""
    import glossjob
    now = time.time()
    seen = _SEEN.setdefault(task, [])
    if not seen or seen[-1][1] != done:
        seen.append((now, done))
    while len(seen) > 2 and now - seen[1][0] > WINDOW_S:
        seen.pop(0)
    left = total - done
    own = kept_ = None
    if len(seen) >= 2:
        (t0, d0), (t1, d1) = seen[0], seen[-1]
        if t1 - t0 >= OWN_LEAST_S and d1 - d0 >= OWN_LEAST_N:
            own = (t1 - t0) / float(d1 - d0)
    kept = glossjob.pace_kept(sig)
    if kept and ss:
        kept_ = kept["s_per_word"] * _words(ss) / float(len(ss))
    per_sentence = max(x for x in (own, kept_) if x) if (own or kept_) else None
    if per_sentence is None and began and done:
        per_sentence = (now - began) / float(done)
    return per_sentence * left if per_sentence else None


def _pace_from_presses(lang, to):
    """THE PACE FROM THE PRESSES THEMSELVES (driven 12-26: a press of 277 sentences ended with no page watching, and
    the next estimate said "not timed yet"): the newest press of sentences into this pair that ended, whole or
    stopped with some done, newer than the pace kept, is kept -- from its task record, whoever watched it."""
    import glossjob
    import tasks
    sig = _sig(lang, to)
    kept = glossjob.pace_kept(sig) or {}
    best = None
    with contextlib.suppress(Exception):
        for t in tasks.find(code=lang, gloss=to):
            r = t.get("resume") or {}
            ss, done, total = r.get("sentences") or (), int(t.get("done") or 0), int(t.get("total") or 0)
            if r.get("kind") != "textgloss" or t.get("state") not in ("done", "stopped") or not t.get("ended") \
                    or not ss or done <= 0 or not total or t["ended"] <= float(kept.get("at") or 0):
                continue
            kept_w = (_presses().get(t["id"]) or {}).get("fresh_words")
            if kept_w is None and r.get("again"):
                continue                # Gloss again with its fresh words unknown: maybe quick, never a pace
            words = (_words(ss) if kept_w is None else kept_w) * min(1.0, done / float(total))
            if words > 0 and (best is None or t["ended"] > best[0]):
                best = (t["ended"], (t["ended"] - t["at"]) / words)
    if best and best[1] > 0:
        glossjob._pace_keep(sig, {"s_per_word": best[1], "at": best[0]})


def glossed(code, eid, to, task=None):
    """A gloss followed: its task's state, the sentences done of how many with the time left, and what the store
    holds now.  A press that ended whole keeps its pace (glossjob's, as a reader's stretch keeps it)."""
    import glossjob
    code = base_code(code)
    e = any_entry(code, eid)
    if e is None:
        raise DoorError("No such entry here: %s" % eid, 404)
    state, line, done, total, left_say = "done", "", 0, 0, ""
    if task:
        import tasks
        t = tasks.get(task)
        if t:
            state, line = t.get("state") or "", t.get("line") or ""
            done, total = int(t.get("done") or 0), int(t.get("total") or 0)
            began = t.get("at") or 0
            ss = (t.get("resume") or {}).get("sentences") or ()
            if state in ("running", "queued", "starting") and total > done:
                a = t.get("resume") or {}
                s_left = _seconds_left(task, done, total, ss, _sig(a.get("code") or code, a.get("gloss") or to), began)
                if s_left is not None:
                    left_say = glossjob.duration(s_left)
            if state in ("done", "stopped") and task not in _PACED and t.get("ended") and ss:
                _PACED.add(task)            # one way for every press: by its fresh words (_pace_from_presses)
                with contextlib.suppress(Exception):
                    a = t.get("resume") or {}
                    _pace_from_presses(a.get("code") or code, a.get("gloss") or to)
    got, tr = store_gloss(code, to, e)
    out = {"ok": True, "state": state, "line": line, "done": done, "total": total, "left_say": left_say,
           "gloss": got, "translation": _with_mine(code, eid, to, tr)}
    if state not in ("running", "queued", "starting"):
        # ended: what of it is worth a review now (the page offered it only after a reload, though it marked the chunks)
        out["review"] = review_state(code, to, eid)
    return out


def _entrys(t, e, code, eid):
    """Whether a task of the sentence store glosses THIS entry.  An entry's id ends in its row of the dictionary's file,
    and a file built anew numbers its rows anew: a job another install sent names the row it has THERE (a0.8.8: row 1
    was casa on the device and informatica here, whose press followed casa's task and whose Stop would have stopped
    it).  So never by the number: the task is of this dictionary and every sentence it glosses is this entry's; and
    where it names another row, the entry that has that row here does not hold them all too (two entries with the same
    text: the task is the one's it names)."""
    a = t.get("resume") or {}
    named = str(a.get("source") or "")
    ss = {_flat(x) for x in a.get("sentences") or () if isinstance(x, str)}
    if not ss or named.rpartition(":")[0] != _source(eid).rpartition(":")[0]:
        return False
    if not ss <= _sentences_of(e, code):
        return False
    if named == _source(eid):
        return True
    other = any_entry(code, named.partition(":")[2])
    return other is None or not ss <= _sentences_of(other, code)


def _flat(x):
    return re.sub(r"\s+", " ", x).strip()          # as texts.gloss_sentences keeps a sentence


def _sentences_of(e, code):
    """An entry's sentences by today's split and by a0.8.10's: a task may have been handed either."""
    import texts
    return {_flat(x) for s_ in _sentences(e, code)
            for x in _parts(s_["text"], s_["lang"]) + [y for para in texts.split_before(s_["text"]) for y in para]}


def _running(e, code, eid, to):
    """The id of a press of Gloss with Parseh of this entry's, into this language, that runs now, or None."""
    with contextlib.suppress(Exception):
        import tasks
        for t in tasks.live():
            if (t.get("resume") or {}).get("gloss") == to and _entrys(t, e, code, eid):
                return t["id"]
    return None


def gloss_stop(code, eid, task):
    """Stop a press of Gloss with Parseh -> its state; the sentences glossed are kept (tasks.stop).  Only a task of
    this entry's (_entrys)."""
    import tasks
    t = tasks.get(task) if task else None
    e = any_entry(base_code(code), eid) if t else None
    if e is None or not _entrys(t, e, base_code(code), eid):
        raise DoorError("No such gloss of this entry is running.", 404)
    got = tasks.stop(task)
    return {"ok": True, "state": (got or t).get("state") or ""}


def _with_mine(code, eid, to, tr):
    """The entry's translations: those Translate kept here first, the store's where none is."""
    mine = (_read(code, eid).get("translation") or {}).get(to, {})
    return dict(tr, **mine)


# ---------------------------------------------------------------- the review by an AI assistant (lib/glossreview.py)

def review_where(code, to, eid):
    """The entry as glossreview's surface "entry": "<code>/<gloss>/<entry id>"."""
    return "%s/%s/%s" % (base_code(code), to, eid)


def review_state(code, to, eid):
    """{"chunks": how many doubtful chunks of the entry's gloss glossreview.select finds, "changes": the review's changes
    not taken back} -- 0 where none is, or where
    the dictionary is never derived from ("derive": false).  On a device the button is drawn as on a computer, from
    the records sync brought, and its dialog has a paired computer prepare the review (serve.py _review_sent), as a
    book's and a video's do."""
    import glossreview
    w = review_where(code, to, eid)
    try:
        n = len(glossreview.select("entry", w)["chunks"])
        # the changes made, while one can still be taken back: the dialog that lists them stays reachable
        back = sum(1 for x in glossreview.state("entry", w)["applied"] if not x.get("undone"))
        return {"chunks": n, "changes": back}
    except Exception:                                   # noqa: BLE001 -- nothing to review is no fault of the page
        return {"chunks": 0}


# ---------------------------------------------------------------- sending (a device)

def where(code, to):
    import wordsafter
    return wordsafter.where({"code": base_code(code), "gloss": to})


def send(code, eid, to, kind, computer, keys=None):
    """Each sentence not yet translated becomes a `translate` job offered to `computer` (the Words door's way)."""
    if kind != "translate":       # a gloss goes to a computer as the gloss job (POST gloss lends it), not from here
        raise DoorError("Only translating is sent from here: Gloss with Parseh sends its own job.", 409)
    import wordsafter
    code = base_code(code)
    e = any_entry(code, eid)
    if e is None:
        raise DoorError("No such entry here: %s" % eid, 404)
    have = (_read(code, eid).get("translation") or {}).get(to, {})
    todo = [s for s in _work(e, code, to, keys) if s["hash"] not in have][:GLOSS_MAX]
    jobs = []
    if todo:
        import jobplace
        jobplace.keep("translate", str(computer), next((p["name"] for p in wordsafter.where({"code": code, "gloss": to})
                                                        ["computers"] if p["id"] == computer), ""))
    for s in todo:
        try:
            got = wordsafter.ask({"code": s["lang"], "gloss": to, "text": s["text"][:2000], "to": computer})
        except wordsafter.DoorError as x:
            raise DoorError(str(x), x.status)
        jobs.append({"hash": s["hash"], "job": got["job"], "name": got.get("name") or ""})
    return {"ok": True, "jobs": jobs, "left": max(0, len([s for s in _work(e, code, to) if s["hash"] not in have]) - len(jobs))}


def follow(code, eid, to, jobs):
    """The jobs as the page follows them; a finished one's translation is kept at once."""
    import wordsafter
    out, got = [], {}
    for j in jobs:
        try:
            v = wordsafter.follow({"id": j["job"]})
        except wordsafter.DoorError:
            v = {"state": "failed", "reason": "the job is gone"}
        row = {"job": j["job"], "hash": j["hash"], "state": v.get("state"), "say": v.get("say") or "",
               "reason": v.get("reason") or "", "name": v.get("name") or ""}
        if v.get("state") == "done" and (v.get("result") or {}).get("text"):
            got[j["hash"]] = {"text": v["result"]["text"], "by": v["result"].get("by") or {}}
        out.append(row)
    if got:
        keep(code, eid, to, "translation", got)
    kept = (_read(base_code(code), eid).get("translation") or {}).get(to, {})
    return {"ok": True, "jobs": out, "kept": kept}


def cancel(jobs):
    import wordsafter
    for j in jobs or ():
        with contextlib.suppress(Exception):
            wordsafter.cancel({"id": str(j)})
    return {"ok": True}


# ---------------------------------------------------------------- the pages

def _shell(title, body, attrs=""):
    import mobile
    import lookuppage
    return """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(title)s &mdash; Parseh</title>
%(apphead)s
<link rel="stylesheet" href="/lib/parseh.css">
<link rel="stylesheet" href="/lib/langs.css">
<link rel="stylesheet" href="/lib/mobile.css">
<link rel="stylesheet" href="/lib/dictdoor.css">
<script src="/lib/parseh.js"></script>
<script>%(sizejs)s</script>
<script>/* SHOWN IN A SHEET of the app (the pages lane's sheet over a text, under its own bar "<- Back to the text"): the
   sheet says so by the address, frame=sheet, never guessed; the door then draws no app bar of its own, so there is
   one way back (lib/dictdoor.css html[data-dd-framed]), and its own links keep the word (lib/dictdoor.js FRAME) */
if (new URLSearchParams(location.search).get('frame') === 'sheet') document.documentElement.setAttribute('data-dd-framed', '');</script>
<script src="/lib/mt.js" defer></script>
<script src="/lib/jobs.js" defer></script>
<script src="/lib/vocline.js" defer></script>
<script src="/lib/glossreview.js" defer></script>
<script src="/lib/dictdoor.js" defer></script>
</head><body class="index dd-page" data-mobile-page%(attrs)s>
<div class="parseh-bar" data-layout="browser">
  <a class="home" href="/"><span class="glyph" lang="fa">&#x67E;</span><span class="word">Parseh</span></a>
  <a class="where" href="/dictionary/">Dictionary</a>
  <span class="sp"></span>
  %(modes)s
  <button type="button" data-parseh-theme title="theme">&#9680;</button>
</div>
<div class="parseh-bar m-bar" data-layout="mobile">
  <a class="home" href="/"><span class="glyph" lang="fa">&#x67E;</span><span class="word">Parseh</span></a>
  <span class="m-where">Dictionary</span>
  <span class="sp"></span>
  %(modes)s
  <button type="button" data-parseh-theme title="theme">&#9680;</button>
</div>
<main class="dd-main">
%(body)s
</main>
<script src="/lib/tasklist.js" defer></script>
</body></html>
""" % {"title": esc(title), "apphead": mobile.app_head(), "modes": mobile.mode_switch(), "sizejs": lookuppage.SIZE_JS,
       "body": body, "attrs": attrs}


def door_page():
    return _shell("Dictionary", """<h1 class="idx">dictionary</h1>
<p class="dd-line">Each language's words explained in that language, as its own dictionaries give them.</p>
<div id="dd-root" data-dd-page="door"><p class="dd-dim">Loading&hellip;</p></div>
<noscript><p class="sub">This page is drawn by a script, and this browser is not running it.</p></noscript>""")


def search_page(code, q=""):
    L = languages.get(code)
    return _shell("Dictionary: %s" % L.name, """<h1 class="idx"><a class="dd-up" href="%(base)s/">Dictionary</a> &middot;
<span lang="%(code)s" dir="%(dir)s">%(native)s</span></h1>
<form class="dd-search" id="dd-form" role="search" action="%(base)s/%(code)s/" method="get">
  <input type="search" name="q" id="dd-q" value="%(q)s" lang="%(code)s" dir="%(dir)s" autocomplete="off"
   placeholder="A word in %(name)s" aria-label="A word in %(name)s">
  <button type="submit" class="btn">Find</button>
</form>
<div id="dd-root" data-dd-page="search" data-code="%(code)s" data-dir="%(dir)s" data-name="%(name)s"
 data-lang="%(lang)s"></div>""" % {
        "base": BASE, "code": esc(L.code), "dir": esc(L.dir), "native": esc(L.native), "name": esc(L.name),
        "q": esc(q),
        # a result card draws a gloss as the entry's page does: its vocabulary line by lib/vocline.js and this record
        "lang": esc(json.dumps(L.as_json(), ensure_ascii=False))})


def entry_page(code, eid):
    L = languages.get(code)
    return _shell("Dictionary: %s" % L.name, """<h1 class="idx"><a class="dd-up" href="%(base)s/">Dictionary</a> &middot;
<a class="dd-up" href="%(base)s/%(code)s/" lang="%(code)s" dir="%(dir)s">%(native)s</a></h1>
<form class="dd-search" id="dd-form" role="search" action="%(base)s/%(code)s/" method="get">
  <input type="search" name="q" id="dd-q" lang="%(code)s" dir="%(dir)s" autocomplete="off"
   placeholder="A word in %(name)s" aria-label="A word in %(name)s">
  <button type="submit" class="btn">Find</button>
</form>
<div id="dd-root" data-dd-page="entry" data-code="%(code)s" data-dir="%(dir)s" data-name="%(name)s"
 data-id="%(id)s" data-device="%(device)s" data-lang="%(lang)s"><p class="dd-dim">Loading&hellip;</p></div>""" % {
        "base": BASE, "code": esc(L.code), "dir": esc(L.dir), "native": esc(L.native), "name": esc(L.name),
        "id": esc(eid), "device": "1" if on_device() else "",
        # the registry record lib/vocline.js draws a gloss's vocabulary line by (a \vb's labels, the words' direction)
        "lang": esc(json.dumps(L.as_json(), ensure_ascii=False))})


STATIC = {"/lib/dictdoor.js": ("dictdoor.js", "application/javascript; charset=utf-8"),
          "/lib/dictdoor.css": ("dictdoor.css", "text/css; charset=utf-8")}
PAGE_RE = re.compile(r"^%s/([a-z]{2,3}(?:-[a-z]+)?)(/.*)?$" % BASE)


def route(h, method, path, glossed=None, root=None):
    """One request under /dictionary.  `glossed`: a function -> {code: gloss} (serve.py _glossed_in); `root` the
    server's root, under which dictionary/ keeps what was made (serve.py's ROOT, a harness's tree)."""
    glossed = glossed or (lambda: {})
    if root:
        _AT["root"] = root
        import onlinedict
        onlinedict._AT["root"] = root
    try:
        if path == BASE:
            return h._redirect(BASE + "/")
        if path.startswith(BASE + "/api/"):
            return _api(h, method, path[len(BASE) + 5:], glossed)        # the books' glossing languages
        if method != "GET":
            return h._method_not_allowed()
        if path in (BASE + "/", BASE + "/index.html"):
            return h.send_html(door_page())
        m = PAGE_RE.match(path)
        if not m or m.group(1) not in languages.LANGS:
            return h._not_found("no such page")
        code, rest = m.group(1), m.group(2) or ""
        if rest == "":
            return h._redirect("%s/%s/" % (BASE, code))
        if rest == "/":
            return h.send_html(search_page(code, _q(h).get("q", "")))
        em = re.fullmatch(r"/e/([^/]+)", rest)
        if em:
            from urllib.parse import unquote
            return h.send_html(entry_page(code, unquote(em.group(1))))
        return h._not_found("no such page")
    except DoorError as e:
        if path.startswith(BASE + "/api/"):
            return h.send_json({"ok": False, "error": str(e)}, e.status)
        return h._not_found(str(e))


def _q(h):
    from urllib.parse import parse_qs, urlsplit
    return {k: v[0] for k, v in parse_qs(urlsplit(h.path).query).items()}


GETS = ("langs", "search", "entry", "where", "follow", "copies", "copying", "online", "glossed", "gloss-estimate")
POSTS = ("keep", "gloss", "send", "cancel", "copy", "stop", "ask", "online-switch", "captured", "gloss-stop")


def _api(h, method, what, glossed_in):
    # `glossed_in` (serve.py _glossed_in: {code: gloss}) is never named `glossed`, the door's own function below
    if what.startswith("review/") and method == "POST":     # the review by an AI assistant, as a text's
        try:
            body = h._json_body()
        except ValueError:
            body = {}
        body = body if isinstance(body, dict) else {}
        lang, eid = str(body.get("lang") or ""), str(body.get("id") or "")
        if lang not in languages.LANGS or any_entry(base_code(lang), eid) is None:
            return h.send_json({"ok": False, "error": "no such entry"}, 404)
        to = str(body.get("to") or "") or default_to(lang, glossed_in())
        return h._review("entry", review_where(lang, to, eid), what[len("review/"):], body)
    if what not in GETS + POSTS:
        return h.send_json({"ok": False, "error": "no such door"}, 404)
    if (method == "GET") != (what in GETS):
        return h._method_not_allowed()
    q = _q(h)
    body = {}
    if method == "POST":
        try:
            body = h._json_body()
        except ValueError as e:
            return h.send_json({"ok": False, "error": "the request is not JSON: %s" % e}, 400)
        if not isinstance(body, dict):
            body = {}
    a = body if method == "POST" else q
    lang = str(a.get("lang") or "")
    to = str(a.get("to") or "") or (default_to(lang, glossed_in()) if lang in languages.LANGS else "en")
    if what == "langs":
        return h.send_json({"ok": True, "langs": langs(glossed_in()), "device": on_device()})
    # online dictionaries (lib/onlinedict.py, docs/dictionary.md "Online dictionaries"): asked on a press only
    if what == "online-switch":
        import onlinedict
        return h.send_json({"ok": True, "on": onlinedict.set_switch(body.get("on") is not False)})
    if what == "captured":
        # a page the person opened in their own browser, read by the extension or the app (docs/dictionary.md,
        # "Dehkhoda: the seam"): checked, read, kept; never fetched by the server
        import onlinedict
        if lang not in languages.LANGS:
            return h.send_json({"ok": False, "error": "Which language?"}, 400)
        code, key = base_code(lang), str(body.get("key") or "")
        d = onlinedict.captured(code, key, body.get("capture"), str(body.get("by") or ""))
        if d.get("state") == "entry":
            d["ids"] = [onlinedict.entry_id(code, key, d.get("word") or "", None, k)
                        for k in range(len(d.get("entries") or ()))]
            d["id"] = d["ids"][0] if d["ids"] else ""
        return h.send_json(dict(d, ok=True))
    if what in ("online", "ask"):
        import onlinedict
        if what == "online":
            code = base_code(lang) if lang in languages.LANGS else ""
            word = q.get("q", "")
            rows = onlinedict.rows(code) if code else []
            out = []
            for r in rows:
                kd = onlinedict.kept(code, r["key"], word) if word else None
                if kd and kd.get("state") == "entry":
                    kd["ids"] = [onlinedict.entry_id(code, r["key"], word, None, k)
                                 for k in range(len(kd.get("entries") or ()))]
                    kd["id"] = kd["ids"][0] if kd["ids"] else ""
                out.append(dict(r, kept=kd))
            try:
                import linkext
                xpi = linkext.offer()
            except Exception:           # noqa: BLE001  no signed extension here: none offered
                xpi = None
            return h.send_json({"ok": True, "on": onlinedict.switched_on(), "rows": out, "link_xpi": xpi})
        if lang not in languages.LANGS:
            return h.send_json({"ok": False, "error": "Which language?"}, 400)
        d = onlinedict.ask(base_code(lang), str(body.get("key") or ""), str(body.get("word") or ""),
                           str(body.get("path") or "") or None, body.get("again") is True)
        if d.get("state") == "entry":
            d["ids"] = [onlinedict.entry_id(base_code(lang), str(body.get("key") or ""), d.get("word") or "",
                                            d.get("path") or None, k) for k in range(len(d.get("entries") or ()))]
            d["id"] = d["ids"][0] if d["ids"] else ""
        return h.send_json(dict(d, ok=True))
    # a copy from a paired computer (lib/owncopy.py, docs/dictionary.md "A copy from a paired computer")
    if what in ("copying", "copy", "stop"):
        import owncopy
        if what == "copy":
            try:
                owncopy.start(str(body.get("key") or ""), str(body.get("computer") or ""))
            except owncopy.Refused as e:
                return h.send_json({"ok": False, "error": str(e), "said": str(e)}, 409)
        elif what == "stop":
            owncopy.stop(str(body.get("key") or ""))
        return h.send_json({"ok": True, "copying": owncopy.states()})
    if lang not in languages.LANGS:
        return h.send_json({"ok": False, "error": "Which language?"}, 400)
    if to not in languages.LANGS:
        return h.send_json({"ok": False, "error": "Into which language?"}, 400)
    if what == "copies":
        import owncopy
        import lookuppage
        try:
            room = lookuppage.disk_free(owncopy._home())
        except OSError:
            room = None
        return h.send_json({"ok": True, "keys": owncopy.copies(base_code(lang)), "copying": owncopy.states(),
                            "free": room})
    if what == "search":
        # by one lookup, the other or both (lib/lookupboth.py): ?lookup=other, or the choice "both", adds `also`
        import lookupboth
        return h.send_json(lookupboth.answer(lang, q.get("lookup"), lambda: search(
            lang, q.get("q", ""), q.get("s"), q.get("at"), q.get("variety"), q.get("pieces")), SEARCH_PART,
            lookupboth.entries_found))
    eid = str(a.get("id") or "")
    if what == "entry":
        e = entry(lang, eid, to)
        e["device"] = on_device()
        return h.send_json(e)
    if what == "keep":
        items = {str(x.get("hash")): {"text": str(x.get("text") or ""), "by": x.get("by") or {}}
                 for x in body.get("items") or () if isinstance(x, dict) and x.get("text")}
        return h.send_json({"ok": True, "kept": keep(lang, eid, to, str(body.get("kind") or ""), items)})
    if what == "gloss":
        got = gloss(lang, eid, to, body.get("keys"), h, body, body.get("again") is True, body.get("cites") is True)
        if isinstance(got, tuple):                 # a device: the gloss job to a paired computer (lib/jobs.js)
            _, args, why = got
            return h._lend("gloss", args, why, "Gloss %d sentence%s of %s" % (
                len(args["sentences"]), "" if len(args["sentences"]) == 1 else "s", "\u201c%s\u201d" % _word_of(lang, eid)), None, body)
        return h.send_json(got)
    if what == "glossed":
        return h.send_json(glossed(lang, eid, to, str(q.get("task") or "") or None))
    if what == "gloss-estimate":
        keys = [k for k in str(q.get("keys") or "").split(",") if k] or None
        return h.send_json(gloss_estimate(lang, eid, to, keys, q.get("again") == "1", q.get("cites") == "1"))
    if what == "gloss-stop":
        return h.send_json(gloss_stop(lang, eid, str(body.get("task") or "")))
    if what == "where":
        return h.send_json(where(lang, to))
    if what == "send":
        return h.send_json(send(lang, eid, to, str(body.get("kind") or ""), str(body.get("computer") or ""),
                                body.get("keys")))
    if what == "follow":
        jobs = [{"job": j.partition(":")[0], "hash": j.partition(":")[2]}
                for j in (q.get("jobs") or "").split(",") if ":" in j]
        return h.send_json(follow(lang, eid, to, jobs))
    return h.send_json(cancel(body.get("jobs")))
