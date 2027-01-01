#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The reading help: what this computer has fetched to help you read a book
nobody has glossed, at /settings/reading-help/ (TO-DO §11.10).

It used to be its own page, /lookup/, five sections by kind -- dictionaries,
character components, translated sentences, translation models, synonyms --
each a table of rows.  It is a page of Settings now, beside Network, because
it is the same kind of thing as the port and the doors: what this machine
has, set once, from a page.  /lookup/ answers with a redirect to it for good
(serve.py), since every reader built before the move carries that address.

LANGUAGE FIRST.  Nobody wants "a dictionary"; they want to read their
Persian book.  So the page is a card per language -- the ones on your shelf
first, the others one line each until opened -- saying what the language has
and what it could have, with one *get everything* and what that costs.  What
is shared by every language (the translation engine, the English synonyms,
the fallback component pack) has a card of its own.

SHOWN RATHER THAN TOLD.  A row not yet installed carries a small example of
what it adds, drawn the way the reader draws it, in the card's own language:
a dictionary entry, a sentence somebody translated, a machine's reading, a
character taken apart.  The examples are each language's own, in its row of
the registry (`examples`); a language added without them is shown without one,
never with another language's words.

SIZES BEFORE ANYTHING IS FETCHED.  Turkish's extract is 431 MB.  Where a size
has been measured, each downloader ships it (its MEASURED table, read through
its plan(..., probe=False), which sends nothing anywhere) and the row says it
on sight; where it has not, the row says "Parseh says how big before it
starts", and pressing *get it* asks the source for the size, says it, and
asks.  Nothing starts that the disk has no room for (serve.py).

SIX STATES, each a glyph, a word and a colour -- never the colour alone:
installed, built by an older Parseh (a dictionary without the index a newer
one writes, §11.6), downloading or building (a bar that moves, and the time
left), not yet, stopped (with the reason, in words), not available (with
why).  And each row's licence on the row, from the downloaders' own
constants through lib/notices.py, so the row and the Licences page cannot
disagree.

The long explanations this page used to carry -- why a dictionary cannot say
which sense a sentence means, why the model reads the whole sentence -- are
in the guide now ("How the reading help works"), linked from the foot.

Nothing here is required: Parseh gains no dependency and sends nothing
anywhere but the downloads themselves, and a language with nothing installed
is read exactly as it always was.

SPEECH TO TEXT IS NOT HERE (the owner, 2026-09-28): it has a door of its own,
/settings/speech/ (lib/speechpage.py), and this page carries one line pointing
at it.  It is drawn with this page's rows -- ROW_JS and STYLE below -- because
a row is a row, and its downloads run through the same runner, so the status
this page reads (/lookup/api/status) also carries its `speech`, its sizes and
its jobs; nothing on this page draws them.
"""
import io
import json
import os
import sqlite3
import sys

LIB = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(LIB)
sys.path.insert(0, LIB)
import languages                                               # noqa: E402
import decomposition                                           # noqa: E402
import corpus                                                  # noqa: E402
import glosstranslate   # noqa: E402  which of them the glossing of a pair asks for
import translators      # noqa: E402  every translation model, whoever provides it (lib/translators.py)
import getstt                                                  # noqa: E402
import getsyn                                                  # noqa: E402
import lookup                                                  # noqa: E402


# ---------------------------------------------------------------- the data
def older(code):
    """Was this language's dictionary built by an older Parseh (TO-DO §11.6; a0.8.5, the new-collections brief C)?
    -> the reason, "" where it was not (so `older` stays true or false for every page that reads it):

    "index": the index on form(entry_id) that a verb entry's whole table is read through (lib/lookup.py,
    form_entry_ix) is missing: a dictionary built before it reads correctly, only slower, and cannot be given
    one because it is opened read-only.  A rebuild adds it.
    "rules": built by rules lower than getdict.rules_for(code) (DICT_RULES or the language's own raise; meta `rules`, none written counting as 1): a change
    that could not be applied when it is read.  A rebuild has this version's dictionary."""
    path = lookup.path_for(code)
    if not os.path.isfile(path):
        return ""
    try:
        con = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
        try:
            names = {r[1] for r in con.execute("PRAGMA index_list(form)")}
            try:
                got = con.execute("SELECT value FROM meta WHERE key = 'rules'").fetchone()
                made = con.execute("SELECT value FROM meta WHERE key = 'made_of'").fetchone()
            except sqlite3.Error:
                got = made = None
        finally:
            con.close()
    except sqlite3.Error:
        return ""
    if "form_entry_ix" not in names:
        return "index"
    import getdict
    try:
        rules = int(got[0]) if got and got[0] not in (None, "") else 1
    except (TypeError, ValueError):
        rules = 1
    if rules < getdict.rules_for(code):
        return "rules"
    import madeof
    # (made before this Parseh's sounds or spelling rules of the language: lib/madeof.py, by what their files say)
    return "rules" if made and madeof.changed(made[0], madeof.dictionary(languages.get_or_default(code).key)) else ""


def dictionaries():
    """Every language the toolbox teaches, and what it has to read it with."""
    out = []
    for L in languages.LANGS.values():
        m = lookup.about(L.code) or {}
        row = {"code": L.code, "name": L.name, "native": L.native,
               "have": bool(m), "entries": m.get("entries", ""),
               "source": m.get("source", ""), "licence": m.get("licence", ""),
               "built": m.get("built", ""), "size": 0, "older": False, "older_why": ""}
        if m:
            try:
                row["size"] = os.path.getsize(lookup.path_for(L.code))
            except OSError:
                row["size"] = 0
            row["older_why"] = older(L.code)
            row["older"] = bool(row["older_why"])
        # THE DICTIONARIES OF ITS VARIETIES (Arabic's dialects: lib/languages.py), each a download of its own,
        # read before the language's for a book or a video written in that variety
        row["varieties"] = []
        for v in L.varieties:
            key = "%s.%s" % (L.code, v["key"])
            vm = lookup.about(key) or {}
            vr = {"key": key, "name": v.get("name") or v["key"], "have": bool(vm), "entries": vm.get("entries", ""),
                  "built": vm.get("built", ""), "size": 0, "older": False, "older_why": ""}
            if vm:
                try:
                    vr["size"] = os.path.getsize(lookup.path_for(key))
                except OSError:
                    pass
                vr["older_why"] = older(key)
                vr["older"] = bool(vr["older_why"])
            row["varieties"].append(vr)
        out.append(row)
    return out


def corpora():
    """Every language, and which of its parallel corpora are installed.

    One row per language, carrying the pairs it already has -- Persian
    glossed in English and Persian glossed in Italian are two files, because
    a corpus is a pair of languages and not one.
    """
    out = []
    have = {}
    for a, b in corpus.installed():
        have.setdefault(a, []).append(b)
    for L in languages.LANGS.values():
        rows = []
        for g in sorted(have.get(L.code, [])):
            m = corpus.about(L.code, g) or {}
            size = 0
            try:
                size = os.path.getsize(corpus.path_for(L.code, g))
            except OSError:
                pass
            G = languages.get_or_default(g)
            rows.append(dict({"gloss": g, "gloss_name": G.name,
                              "pairs": m.get("pairs", ""), "source": m.get("source", ""),
                              "licence": m.get("licence", ""), "built": m.get("built", ""),
                              "size": size}, **held_sentences(L.code, g, m)))
        # A LANGUAGE WITH NO WORD SEPARATOR CANNOT BE INDEXED UNTIL ITS
        # DICTIONARY IS HERE.  The corpus index is per word, and finding the
        # words of 我喜欢喝茶 means cutting it, which only the dictionary's
        # own word list can do.  Offering the button first builds a corpus
        # that reports itself built and can never match anything.
        out.append({"code": L.code, "name": L.name, "native": L.native,
                    "have": rows,
                    "needs_dict": bool(not L.spaced
                                       and not lookup.available(L.code)),
                    "varieties": variety_corpora(L, have)})
    return out


def held_sentences(code, gloss, meta):
    """WHAT AN INSTALLED PAIR'S SENTENCES HOLD, AND WHAT IS NEW OR OLDER (a0.8.5, the new-collections brief A3, B3
    and E1), for its row in Settings -> Reading help: {"parts": [{key, name, n, kind}] -- Tatoeba's pairs (meta
    `pairs` counts Tatoeba's direct pairs alone), then each collection taken, its pairs or its sentences with no
    translation --, "total": the translated pairs of them all, "new": getcorpus.newly_offered, "older":
    getcorpus.fetched_older}."""
    import getcorpus
    try:
        state = json.loads(meta.get("outside") or "{}")
    except ValueError:
        state = {}
    state = state if isinstance(state, dict) else {}

    def number(x):
        try:
            return int(x or 0)
        except (TypeError, ValueError):
            return 0
    try:
        held = {d["key"]: d for d in corpus.collections(code, gloss)}
    except Exception:                                           # noqa: BLE001 -- an older corpus: no `coll`
        held = {}
    parts = [{"key": "tatoeba", "name": "Tatoeba", "n": number(meta.get("pairs")), "kind": "pairs"}]
    import notices
    order = {c["key"]: i for i, c in enumerate(notices.collection_credits())}      # the drawing order
    for key, rec in sorted(state.items(), key=lambda kv: (order.get(kv[0], len(order)), kv[0])):
        if not isinstance(rec, dict) or rec.get("state") != "taken":
            continue
        d = held.get(key, {})
        parts.append({"key": key, "name": rec.get("name") or d.get("name") or key,
                      "n": number(d.get("sentences", rec.get("sentences"))), "kind": d.get("kind") or "pairs"})
    try:
        news = getcorpus.outside_news(code, gloss)
    except SystemExit:
        news = {"new": [], "older": []}
    return {"parts": parts, "total": sum(x["n"] for x in parts if x["kind"] == "pairs"),
            "new": news["new"], "older": news["older"], "cut_older": corpus.cut_older(code, gloss)}


def corpus_credits(keys):
    """{"<code>-<gloss>": notices.sentence_credits} for each sentences row the page can draw (`keys`, sizes()'s
    "corpus:" ones): whose sentences each holds or will hold, read from the one function the licences page reads."""
    import notices
    out = {}
    for key in keys:
        code, _, gloss = key.partition("-")
        try:
            out[key] = notices.sentence_credits(code, gloss)
        except (SystemExit, KeyError, ValueError):
            pass
    return out


def variety_corpora(L, have):
    """The translated sentences of each variety of L (Arabic's dialects): a
    corpus of its own (corpus/ar.egy-en.db), read first for a book or a video
    written in it.  Per variety: the pairs installed (as corpora() gives a
    language's), and, per gloss Tatoeba was counted in, how many it has and
    whether that is worth a download (getcorpus.offered)."""
    import getcorpus
    out = []
    for v in L.varieties:
        key = "%s.%s" % (L.code, v["key"])
        rows = []
        for g in sorted(have.get(key, [])):
            m = corpus.about(key, g) or {}
            try:
                size = os.path.getsize(corpus.path_for(key, g))
            except OSError:
                size = 0
            rows.append(dict({"gloss": g, "pairs": m.get("pairs", ""), "built": m.get("built", ""), "size": size},
                             **held_sentences(key, g, m)))
        counted = {g: {"pairs": n, "offered": n >= getcorpus.VARIETY_FLOOR}
                   for (k, g), n in getcorpus.VARIETY_PAIRS.items() if k == key}
        out.append({"key": key, "name": v.get("name") or v["key"], "have": rows, "counted": counted})
    return out


def _folder_size(d):
    try:
        return sum(os.path.getsize(os.path.join(d, n)) for n in os.listdir(d))
    except OSError:
        return 0


def models():
    """Every language, and which translation models are installed for it -- by any translator of the registry
    (lib/translators.py), each row naming whose it is."""
    out = []
    have = translators.models()
    for L in languages.LANGS.values():
        rows = []
        for m in sorted(have.get(L.code, []), key=lambda m: m["gloss"]):
            G = languages.get_or_default(m["gloss"])
            rows.append(dict(m, gloss_name=G.name))
        # only the glosses a model could exist for, each with the translator a get fetches from: a choice that can
        # only fail is worse than no choice, so a gloss no translator has is said so, in its words (why)
        can, by, why = [], {}, {}
        # EVERY TRANSLATOR OF THIS MACHINE, PAIR BY PAIR (a0.8.3, more translators): the rows the Reading help draws
        # for the pair picked -- one per translator, installed or not, or why it has no model -- and the pairs
        # beside it that keep a translator's download of their own (a shared one, one download for every pair, is
        # shown under the pair picked only: it is not a download of the others')
        per, more, heads = {}, [], {}
        for g in languages.LANGS.values():
            p = translators.offering(L.code, g.code)
            if p is not None:
                can.append(g.code)
                by[g.code] = p.PROVIDER["id"]
            elif g.code != L.code:
                why[g.code] = translators.why_none(L.code, g.code)
            if g.code == L.code:
                continue
            full = translators.rows(L.code, g.code)
            asked = glosstranslate.asked_for(L.code, g.code)
            said = translators_together(L, g, full, asked)
            per[g.code] = said["rows"]
            if said["head"]:
                heads[g.code] = said["head"]
            if any(r["installed"] and not r["shared"] for r in full):
                more.append(g.code)
        out.append({"code": L.code, "name": L.name, "native": L.native,
                    "have": rows, "can": can, "by": by, "why": why, "translators": per, "more": more, "together": heads})
    return out


def translators_together(L, g, rows, asked):
    """THE TRANSLATORS OF A PAIR ARE NOT A CHOICE (a0.8.10, the owner: "one would think one can choose the one he
    prefers from the reading help"): every one installed that runs on the computer is read by the glossing, each
    checking the other; the choice is only whose translation a reader is shown.  Said once here, for the computer's
    page and the device's -> {"rows": what each page is told of each (ROW_KEYS, `wanted`: the pair's glossing asks for
    it, `glossing`: what the glossing does with it), "head": {"text", "missing"} where it asks for two, or None}."""
    arrow = "%s → %s" % (L.name, g.name)
    out, want = [], []
    for r in rows:
        ids = r["provider"] in asked["ids"]
        say = "" if not r["can"] else "Glossing does not use it." if r.get("runs") != "server" else \
            "Glossing uses it." if r["installed"] else "Glossing %s asks for it." % arrow if ids else ""
        out.append(dict({k: r[k] for k in ROW_KEYS}, wanted=ids, glossing=say))
        if ids:
            want.append(r)
    head = None
    if len(want) > 1:
        names = [r["name"] for r in want]
        gone = [r["name"] for r in want if not r["installed"]]
        head = {"missing": len(gone), "of": len(want), "text": " ".join((
            "Not a choice between them: for %s, Parseh’s glossing reads each sentence with both %s, and each checks the "
            "other." % (arrow, " and ".join(names)),
            "Both are installed." if not gone else "Neither is installed yet: get both." if len(gone) == len(want) else
            "%s is not installed yet: with one of the two Parseh still glosses, but less surely." % " and ".join(gone),
            "What can be chosen below is only whose translation is shown under a sentence."))}
    return {"rows": out, "head": head}


# what a page is told of each translator for a pair (lib/translators.py rows) -- what changes from pair to pair;
# what does not is said once per translator (translator_facts).  No reliability lines: the Reading help does not
# draw them (it compares nothing)
ROW_KEYS = ("provider", "can", "why_none", "installed", "size", "in_use", "chosen", "keeps_for", "free", "asks")
FACT_KEYS = ("provider", "name", "source", "licence", "runs", "needs", "shared", "memory", "noncommercial")


def translator_facts():
    """{provider id: what the Reading help says of it whatever the pair}: its name, whose models, the licence (and
    whether it allows non-commercial use only), where it runs, what the page must have, a shared download, the
    memory it needs."""
    out = {}
    for r in translators.rows("", ""):
        out[r["provider"]] = {k: r[k] for k in FACT_KEYS}
    return out


def synonym_table():
    """Is the aligner's synonym table here, and what it is.

    ONE ROW, not one per language: unlike a dictionary or a corpus this is
    not about any one language, it is English words the machine's reading
    is already in, so there is exactly one file and exactly one thing to
    say about it.
    """
    if not getsyn.installed():
        return {"have": False}
    meta, size = {}, 0
    try:
        meta = json.load(io.open(getsyn.OUT, encoding="utf-8"))
    except (OSError, ValueError):
        pass
    try:
        size = os.path.getsize(getsyn.OUT)
    except OSError:
        pass
    # WordNet's coarse classes (a0.8.0): the second file the same download makes, which the Words door
    # offers as topics -- shown on this row, beside the synonyms, because it comes and goes with them
    classes = 0
    if getsyn.lexnames_installed():
        try:
            classes = os.path.getsize(getsyn.lex_out())
        except OSError:
            classes = 0
    return {"have": True, "size": size + classes,
            "entries": len(meta.get("synonyms") or {}),
            "source": meta.get("source", ""), "licence": meta.get("licence", ""),
            "built": meta.get("built", ""), "classes": classes}


def engines():
    """The translation engines the models run in, one per translator that has files of its own: here or not, its
    version, how big (lib/translators.py engines)."""
    return translators.engines()


def disk_free(folder):
    """Bytes free on the disk `folder` is (or would be) on: the nearest
    folder of it that exists is asked -- dict/ is not there until the first
    dictionary is."""
    import shutil
    at = os.path.abspath(folder)
    while not os.path.isdir(at) and os.path.dirname(at) != at:
        at = os.path.dirname(at)
    return shutil.disk_usage(at).free


def glosses():
    """What a corpus can be glossed in: every language the toolbox teaches."""
    return [{"code": L.code, "name": L.name} for L in languages.LANGS.values()]


# ------------------------------------------------------ the downloaders
# WHICH DOWNLOADER EACH KIND IS, and how the page's key for one becomes that
# downloader's arguments -- the same for its build() and its plan()
# (lib/download.py's interface).  serve.py starts them through these.
MODULES = {"dict": "getdict", "components": "getdecomposition", "corpus": "getcorpus",
           "model": "translators", "synonyms": "getsyn", "speech": "getstt", "words": "getwords",
           "freq": "getfreq", "sounds": "soundlist", "own": "owndict", "cut": "recut"}


def module_for(kind):
    import importlib
    return importlib.import_module(MODULES[kind])


def args_for(kind, key):
    if kind == "model":
        return tuple(key.partition("~")[0].split("-", 1))
    if kind in ("corpus", "cut"):
        return tuple(key.split("-", 1))
    return () if kind == "synonyms" else (key,)


def kwargs_for(kind, key=""):
    """The keyword arguments beside them: the page's *get it* on the synonym
    table always fetches (getsyn.get(force=True)), and its plan must say
    what that costs, not "nothing to do" because a table is already there.
    A model's key may name its translator ("it-en~quickmt", a0.8.3: more
    than one translator may have a direction): the get, its plan and its
    removal are that translator's."""
    if kind == "synonyms":
        return {"force": True}
    if kind == "model" and "~" in (key or ""):
        return {"provider_id": key.partition("~")[2]}
    return {}


def known_plan(kind, key):
    """What getting (kind, key) costs as far as it is KNOWN without asking
    anybody: the downloader's plan(..., probe=False), which reads its shipped
    table of measured sizes and sends nothing anywhere.  A page that is only
    being looked at must not knock at kaikki.org."""
    try:
        return module_for(kind).plan(*args_for(kind, key), probe=False, **kwargs_for(kind, key))
    except Exception as e:                    # a size is a courtesy, not a page
        return {"download": None, "measured": False, "disk_peak": None, "kept": None,
                "have": 0, "error": "%s: %s" % (type(e).__name__, e)}


def sizes():
    """Every plan the page can show without asking anybody: "<kind>:<key>"
    -> plan, for each language's dictionary and pack, every pair a corpus
    could be, every pair a model exists for, and the synonym table."""
    out = {}
    codes = list(languages.LANGS)
    for code in codes:
        out["dict:" + code] = known_plan("dict", code)
        for v in languages.LANGS[code].varieties:
            out["dict:%s.%s" % (code, v["key"])] = known_plan("dict", "%s.%s" % (code, v["key"]))
            # a variety's translated sentences: only English is counted (getcorpus.VARIETY_PAIRS)
            out["corpus:%s.%s-en" % (code, v["key"])] = known_plan("corpus", "%s.%s-en" % (code, v["key"]))
        for gloss in codes:
            if gloss == code:
                continue
            out["corpus:%s-%s" % (code, gloss)] = known_plan("corpus", "%s-%s" % (code, gloss))
            if translators.can(code, gloss):
                out["model:%s-%s" % (code, gloss)] = known_plan("model", "%s-%s" % (code, gloss))
                # each translator's own, for its row (a0.8.3): "model:it-en~<provider id>"
                for p in translators.providers():
                    if translators._safe(p.can, code, gloss):
                        k = "%s-%s~%s" % (code, gloss, translators.pid(p))
                        out["model:" + k] = known_plan("model", k)
    for pack in decomposition.PACKS:
        out["components:" + pack] = known_plan("components", pack)
    for code in __import__("getwords").languages():
        out["words:" + code] = known_plan("words", code)
    for code in __import__("getfreq").languages_with():
        out["freq:" + code] = known_plan("freq", code)
    import soundlist
    for code in soundlist.languages_with():
        for x in soundlist.lists(code):
            out["sounds:%s.%s" % (code, x["key"])] = known_plan("sounds", "%s.%s" % (code, x["key"]))
    import owndict
    for code in owndict.languages_with():
        for x in owndict.fetched(code):
            out["own:%s.%s" % (code, x["key"])] = known_plan("own", "%s.%s" % (code, x["key"]))
    out["synonyms:"] = known_plan("synonyms", "")
    # speech to text's three parts: the plan says what a model costs WITH the program
    # when it is not there (its page, /settings/speech/, draws them)
    for part in getstt.PARTS:
        out["speech:" + part] = known_plan("speech", part)
    return out


# ---------------------------------------------------------- what it adds
# ONE EXAMPLE PER KIND IN EACH LANGUAGE, drawn on a row not yet installed so
# that a person sees what pressing *get it* would add to the reader.  They are
# the registry's (`examples` in a row of lib/languages.json): words a learner
# meets early, and where the language allows it one that shows why a
# dictionary alone is not enough (a word with two unrelated senses).
#   dict:   [headword, how it is said or "", part of speech, [senses]]
#   corpus: [a sentence, its translation] -- <m>…</m> marks the shared word
#   model:  [a sentence, a machine's reading of it]
# a character taken apart, per pack: (the character, [its parts], a part
# taken apart in turn, or "")
PARTS = {"kanjivg": ("語", ["言", "吾"], "五 + 口"),
         "makemeahanzi": ("好", ["女", "子"], ""),
         "cjkvi": ("森", ["木", "林"], "木 + 木")}
# the synonym table's: what the machine wrote, and why it still matches
SYNONYM = ("They will <m>begin</m> at noon.",
           "the dictionary said <i>start</i>; a synonym is weaker evidence than the word itself")


def sound_lists(code):
    """The lists of sounds `code` can have (lib/soundlist.py), for their rows: what each is, its state, an example of
    what it adds, and whose work it is."""
    import soundlist
    out = []
    for x in soundlist.lists(code):
        key = "%s.%s" % (code, x["key"])
        a = soundlist.about(key)
        cr = x.get("credit") or {}
        out.append(dict(a, key=key, name=x.get("name") or x["key"], what=x.get("what") or "",
                        example=list(x.get("example") or []), by=cr.get("by", ""), licence=cr.get("licence", ""),
                        home=cr.get("home", "")))
    return out


def own_dicts(code):
    """The dictionaries in its own language `code` can have (lib/owndict.py, a0.8.7), for their rows: what each is,
    its state, how much it holds, an example of what it adds, and whose work it is."""
    import owndict
    out = []
    for x in owndict.fetched(code):
        key = "%s.%s" % (code, x["key"])
        a = owndict.about(key)
        cr = x.get("credit") or {}
        out.append(dict(a, key=key, name=x.get("name") or x["key"], what=x.get("what") or "",
                        example=list(x.get("example") or []), by=cr.get("by", ""), licence=cr.get("licence", ""),
                        home=cr.get("home", "")))
    return out


def examples():
    """The registry's examples for every language the page lists; a language
    added without them (null) is shown without a vignette rather than with
    another language's words."""
    out = {}
    for L in languages.LANGS.values():
        ex = {k: L.examples[k] for k in ("dict", "corpus", "model") if L.examples.get(k)}
        out[L.code] = ex or None
    return out


# ------------------------------------------------------------ the view
def word_models():
    """{code: {have, analyzer, models}} for each language whose word analyzer
    downloads models of its own (lib/getwords.py): Chinese's pkuseg."""
    import getwords
    import segmenter
    out = {}
    for code in getwords.languages():
        ms = segmenter.models(code)
        out[code] = {"have": all(m["have"] for m in ms), "analyzer": segmenter.installed(code),
                     "packages": segmenter.about(code).get("packages", ""),
                     "size": sum(m["size_mb"] for m in ms) * 1_000_000,
                     "models": [{"what": m["what"], "size_mb": m["size_mb"], "have": m["have"]}
                                for m in ms]}
    return out


def pack_uses():
    """{"corpus:fa-en" | "dict:en": [the practice packs here built with it]} (lib/wordbridge.py uses); {} where it
    cannot be read: the page removes as before."""
    try:
        import wordbridge
        return wordbridge.uses()
    except Exception:                                          # noqa: BLE001
        return {}


def view(state=None, jobs=None, queues=None):
    """Everything the page draws, in one answer: the page is drawn from it
    when it opens and redrawn from it every time it asks how things stand
    (/lookup/api/status).  `state` is what serve.py knows and this module
    must not find out for itself -- what is on the shelf in each language,
    what it is glossed in, who is asking and what they may change; `jobs`
    and `queues` are the downloads running, waiting or just finished."""
    import notices
    state = state or {}
    shelf = state.get("shelf") or {}
    glossed = state.get("glossed") or {}
    dicts = {d["code"]: d for d in dictionaries()}
    corp = {c["code"]: c for c in corpora()}
    mods = {m["code"]: m for m in models()}
    packs = {p["source"]: p for p in decomposition.packs()}
    syn = synonym_table()
    engs = engines()
    wm = word_models()
    langs = []
    for L in languages.LANGS.values():
        s = shelf.get(L.code) or {}
        gloss = glossed.get(L.code) or "en"
        if gloss not in languages.LANGS:
            gloss = "en"
        langs.append({
            "code": L.code, "name": L.name, "native": L.native,
            "rtl": L.dir == "rtl",
            "books": int(s.get("books") or 0), "videos": int(s.get("videos") or 0),
            "gloss": gloss, "spaced": bool(L.spaced),
            "dict": dicts[L.code], "corpora": corp[L.code]["have"],
            "corpus_varieties": corp[L.code]["varieties"],
            "needs_dict": corp[L.code]["needs_dict"],
            "models": mods[L.code]["have"], "can_model": mods[L.code]["can"],
            "model_by": mods[L.code]["by"], "model_why": mods[L.code]["why"],
            "translators": mods[L.code]["translators"], "model_more": mods[L.code]["more"],
            "together": mods[L.code]["together"],
            "pack": decomposition.PREFERRED.get(L.code),
            "word_models": wm.get(L.code),
            # the Words door's ranks (a0.8.0): a frequency list, where its source has one for the language
            "freq": __import__("getfreq").about(L.code),
            # a0.8.5: the lists of sounds it can have (lib/soundlist.py), each with what it is and an example
            "sounds": sound_lists(L.code),
            # a0.8.7: the dictionaries in its own language (lib/owndict.py), each with what it holds and an example
            "own": own_dicts(L.code),
            # a0.8.7: which dictionary lookup the language's own dictionaries are read by -- the person's choice
            # (prefs dict_lookup:<code>), else the language's default (docs/lookup-by-language.md)
            "lookup": "new" if __import__("resolve").new_lookup(L.code) else "established",
            # the choice kept, of three ("established", "new", "both"); "" none: the row's default
            "lookup_choice": __import__("prefs").lookup_choice(L.code),
            # the default of a word's meaning in a book's or a video's panel (resolve.panel_default)
            "lookup_panel": __import__("resolve").panel_default(L.code),
            # the language's default by its row ("on", "off", "with analyzer": on only where its analyzer is
            # installed) and what that default is here, now
            "lookup_rule": {"rule": __import__("resolve").default_rule(L.code),
                            "default": __import__("resolve").default_lookup(L.code)}})
    kept = sum(d["size"] + sum(v["size"] for v in d.get("varieties") or []) for d in dicts.values())
    kept += sum(r["size"] for c in corp.values() for r in c["have"])
    kept += sum(r["size"] for c in corp.values() for v in c["varieties"] for r in v["have"])
    kept += translators.kept()          # every translator's downloads, a shared one counted once
    kept += sum(p.get("size") or 0 for p in packs.values())
    kept += (syn.get("size") or 0) + sum(e.get("size") or 0 for e in engs)
    kept += sum((L["freq"] or {}).get("size") or 0 for L in langs)
    kept += sum(x.get("size") or 0 for L in langs for x in L["sounds"])
    kept += sum(x.get("size") or 0 for L in langs for x in L["own"])
    try:
        free = disk_free(lookup.DICT_DIR)
    except OSError:
        free = None
    who = notices.credits()
    plans = sizes()
    return {"languages": langs, "packs": packs, "syn": syn, "engines": engs, "translators": translator_facts(),
            "speech": getstt.status(),
            # THE SENTENCE MODEL (a0.8.5): installed or not, for one line under "Shared by every language" that points
            # to its own door in Settings; it is a computer's (the app has no such door)
            "sentmodel": {"have": __import__("getsentmodel").installed(), "page": "/settings/sentence-model/"},
            "glosses": glosses(), "examples": examples(),
            "parts": PARTS, "synonym": SYNONYM,
            "variety_floor": __import__("getcorpus").VARIETY_FLOOR,
            "credits": {k: {"who": v[0], "licence": v[1]} for k, v in who.items()},
            "sizes": plans, "jobs": jobs or {},
            # WHOSE SENTENCES EACH PAIR'S ROW HOLDS OR WILL HOLD (a0.8.5, the new-collections brief E1), Tatoeba first
            "corpus_credits": corpus_credits(k.partition(":")[2] for k in plans if k.startswith("corpus:")), "queues": queues or {},
            "kept": kept, "free": free,
            # A0.8.4 (the Words alignment brief's A5): which practice packs here are built with each corpus or
            # dictionary (English's material of a pair without English); a Remove says so.  None on a device,
            # which builds nothing
            "pack_uses": {} if state.get("device") else pack_uses(),
            "where": state.get("where") or "", "device": state.get("device") or "",
            "may": state.get("may") or {}}


def page(state=None, jobs=None, queues=None):
    """/settings/reading-help/, the whole page: the view, and the script that
    draws it."""
    import settingspage
    v = view(state, jobs, queues)
    # the bar of Settings' doors first and the page's own name under it, as on
    # every page of Settings (the owner, 2026-09-25)
    main = ('<main class="settings rh rh-holding">\n%s\n<h1 class="idx">reading help</h1>\n'
            '<div id="rh-band" class="band"></div>\n'
            # a0.7.5 (P4.6): downloads that went on after a restart, wait for Wi-Fi, or stopped (lib/tasklist.js)
            '<div id="rh-left" data-tasks-left hidden></div>\n'
            # a0.8.7 (part C): Glossing by Parseh, one ladder per pair read (lib/glossladder.js), and the online
            # dictionaries' switch (the Dictionary door's; drawn only where its route answers)
            '<div id="rh-gloss" data-gloss-ladder></div>\n'
            '<div id="rh-online" class="gl-online-box" hidden></div>\n'
            '<div id="rh"><p class="rh-wait">Reading what is here&hellip;</p></div>\n'
            '<p class="foot pointer">Turning a video\'s sound into a transcript is not here: '
            '<a href="/settings/speech/">speech to text</a> has a page of its own.</p>\n'
            '<p class="foot">What is fetched here lives in the %s folder &mdash; '
            '<code>dict/</code>, <code>corpus/</code>, <code>mt/</code>, '
            '<code>components/</code> &mdash; and nothing else of %s depends on it: a '
            'language with nothing here is read exactly as it always was. Every licence is '
            'also on the <a href="/licences/">licences</a> page. '
            '<a href="%s" data-guide>How the reading help works</a>, in the guide.</p>\n'
            '</main>'
            % (settingspage.settings_doors("/settings/reading-help/"),
               settingspage.NAME, settingspage.NAME, GUIDE + "#how-the-reading-help-works"))
    script = ('<script src="/lib/mt.js"></script>\n'
              '<script id="rh-state" type="application/json">%s</script>\n<script>%s</script>\n'
              '<script src="/lib/tasklist.js"></script>\n'
              # a0.8.7: how common each meaning is, a row at the foot of each card (lib/glosscount.js, lane pages)
              '<script src="/lib/glosscount.js"></script>\n'
              # a0.8.7: "Get it from <computer>" under each own-language dictionary's row (lib/owncopy.js, lane dictdoor)
              '<script src="/lib/owncopy.js" defer></script>\n'
              '<script>ParsehTasks.mount(document.getElementById("rh-left"), ["reading", "reading-queue"]);</script>\n'
              '<script src="/lib/glossladder.js"></script>\n'
              '<script>(function () {\n'
              '  var S = JSON.parse(document.getElementById("rh-state").textContent);\n'
              '  var mine = S.languages.filter(function (L) { return L.books + L.videos > 0; })\n'
              '    .sort(function (a, b) { return (b.books + b.videos) - (a.books + a.videos); });\n'
              # the cards under them shown once both are in place: nothing under a finger moves when they fill
              '  Promise.all([ParsehGlossLadder.mount(document.getElementById("rh-gloss"),\n'
              '    {pairs: mine.map(function (L) { return L.code + "-" + L.gloss; }),\n'
              '     all: S.languages.map(function (L) { return {key: L.code + "-" + L.gloss, name: L.name}; })}).ready,\n'
              '    ParsehOnlineDicts.mount(document.getElementById("rh-online"), {lang: (mine[0] || {}).code || "fa"}).ready])\n'
              '    .then(function () { document.querySelector("main.rh").classList.remove("rh-holding");\n'
              # a link that lands on a row (#translators-fa-en): to it again, now that what is above it is in place
              '      var h = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));\n'
              '      if (h) h.scrollIntoView({block: "start"}); });\n'
              '})();</script>'
              % (json.dumps(v, ensure_ascii=False).replace("</", "<\\/"), SCRIPT))
    return settingspage.frame(
        "Reading help &mdash; %s settings" % settingspage.NAME,
        '<a href="/settings/">settings</a> &middot; reading help', "Reading help",
        GUIDE, main, style=STYLE, script=script)


GUIDE = "/guide/site/lookup-and-languages/reading-help.html"

STYLE = r"""
body.index main.settings.rh{max-width:60rem;padding:22px 16px 60px}
.rh .band{display:grid;grid-template-columns:auto auto 1fr;gap:6px 22px;align-items:center;
  background:var(--card);border:1px solid var(--rule);border-radius:12px;padding:12px 16px;margin:0 0 22px}
.rh .band:empty{display:none}
.rh .band .n{font-size:22px;font-weight:600;font-variant-numeric:tabular-nums;line-height:1.1}
.rh .band .l{font-size:12.5px;color:var(--dim)}
.rh .band .who{font-size:13px;color:var(--dim);border-inline-start:1px solid var(--rule);padding-inline-start:18px}
.rh .band .who b{color:var(--ink)}
@media (max-width:720px){
  .rh .band{grid-template-columns:1fr 1fr}
  .rh .band .who{grid-column:1/-1;border:0;border-top:1px solid var(--rule);padding:8px 0 0}
}
.rh h2.part{font:400 13px/1.3 inherit;letter-spacing:.14em;text-transform:uppercase;color:var(--dim);
  margin:26px 0 10px;display:flex;align-items:baseline;gap:10px;flex-wrap:wrap;border:0;padding:0}
.rh h2.part .aside{letter-spacing:0;text-transform:none;font-size:12.5px}
.rh section.lang,.rh section.shared{background:var(--card);border:1px solid var(--rule);border-radius:14px;
  margin:0 0 16px;overflow:hidden;padding:0}
.rh .lh{display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px;padding:14px 16px 12px;
  border-bottom:1px solid var(--rule)}
.rh .lname{display:flex;align-items:baseline;gap:10px;min-width:0}
.rh .lname .native{font-size:24px;line-height:1.3;color:var(--link,var(--accent))}
.rh .lname .en{font-size:17px;font-weight:600}
.rh .lshelf{color:var(--dim);font-size:13px}
.rh select{font:inherit;font-size:13px;padding:2px 6px;border-radius:6px;border:1px solid var(--rule);
  background:var(--bg);color:var(--ink)}
.rh .lh .sp{flex:1}
.rh .ltot{display:flex;align-items:center;gap:10px;flex-wrap:wrap;font-size:13px;color:var(--dim)}
.rh .ltot .cost{font-size:12.5px}
.rh .ask{flex-basis:100%;display:flex;gap:8px 12px;align-items:center;flex-wrap:wrap;font-size:13px;
  background:var(--boxbg);border:1px solid var(--rule);border-radius:8px;padding:8px 10px}
.rh .ask .said{flex:1 1 16rem}
.rh .ask.bad{border-color:var(--danger)}
.rh .it{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:10px 16px;align-items:center;
  padding:12px 16px;border-top:1px solid var(--rule)}
.rh .lh + .it{border-top:0}
.rh .it-head{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.rh .it-name{font-weight:600;font-size:15px}
.rh .it-for{color:var(--dim);font-size:13px;margin-top:1px}
.rh .it-facts{font-size:13px;margin-top:4px;font-variant-numeric:tabular-nums}
.rh .it-facts .q{color:var(--dim)}
.rh .it-lic{font-size:12px;color:var(--dim);margin-top:2px}
.rh .it-lic a{color:var(--dim);white-space:nowrap}
.rh .nw{white-space:nowrap}
.rh .it-pair{padding:14px 16px 6px;border-top:1px solid var(--rule);background:var(--hl);--link:var(--on-hl);--faint:var(--dim)}
.rh .it-pair .it-name{font-size:14px}
.rh .it-pair .it-name .st{margin-inline-start:.5em}
.rh .it-act{display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end}
.rh .it.busy{background:var(--hl);--link:var(--on-hl);--faint:var(--dim)}
.rh .it .note{font-size:12.5px;color:var(--dim);margin-top:4px}
.rh .it .note.bad{color:var(--danger)}
.rh .it .ask{margin-top:8px}
/* the choice of collections, in the row that gets the sentences (a0.8.5, the new-collections brief E2) */
.rh .rh-colls{display:flex;flex-direction:column;gap:6px;min-width:0}
.rh .rh-colls p{margin:0}
.rh .rh-colls fieldset{border:0;margin:0;padding:0;display:flex;flex-direction:column;gap:6px;min-width:0}
.rh .rh-colls legend{padding:0;margin-bottom:2px;font-weight:600}
.rh .rh-coll{display:block;overflow-wrap:anywhere}
.rh .rh-coll .q{color:var(--dim)}
.rh .rh-coll .tag{font-size:12px;font-weight:600;color:var(--link,var(--accent))}
.rh .rh-coll .warn{color:var(--dim);font-size:13px}
.rh .it-lic .cite{font-style:italic}
.rh button.big{padding:8px 16px;font-weight:600}
/* status: a glyph and a word, and a colour on top -- never the colour alone */
.rh .st{display:inline-flex;align-items:center;gap:5px;font-size:12px;line-height:1.2;
  padding:2px 9px 2px 7px;border-radius:20px;border:1px solid currentColor;white-space:nowrap;
  background:color-mix(in srgb,currentColor 6%,transparent)}
.rh .st i{font-style:normal;font-weight:700}
.rh .st.ok{color:var(--ok)}
.rh .st.old{color:var(--warn-ink,var(--warn))}
.rh .st.run{color:var(--link,var(--accent))}
.rh .st.bad{color:var(--danger)}
.rh .st.not{color:var(--dim);border-style:dashed;background:none}
.rh .st.part{color:var(--dim)}
.rh .it-pair .st{color:var(--ink)}   /* on the heading's tinted ground, in sepia, the grey is 4.4 : 1 and the green 4.3 */
.rh .st.na{color:var(--dim);border-style:dotted;background:none}
.rh .bar{height:6px;background:var(--rule);border-radius:3px;overflow:hidden;margin-top:7px;max-width:28rem}
.rh .bar i{display:block;height:100%;background:var(--accent);border-radius:3px;transition:width .6s}
.rh .bar.loose i{width:30%;animation:rh-slide 1.4s ease-in-out infinite}
@keyframes rh-slide{0%{margin-inline-start:-30%}100%{margin-inline-start:100%}}
/* what it adds, shown: a small cloud in the reader's own manner */
.rh .vig{margin:0;width:15.5rem;max-width:100%;background:var(--boxbg);border:1px solid var(--rule);
  border-radius:10px;padding:8px 10px 9px;font-size:12.5px;line-height:1.45;align-self:start}
.rh .vig .lab{font-size:10.5px;letter-spacing:.12em;text-transform:uppercase;color:var(--dim);margin-bottom:3px}
.rh .vig .t{font-size:17px;color:var(--ink)}
.rh .vig .rd{color:var(--dim);font-size:12px;margin-inline-start:6px}
.rh .vig ol{margin:2px 0 0;padding-inline-start:1.2em;color:var(--dim)}
.rh .vig .tr{color:var(--dim)}
.rh .vig mark{background:var(--hl);color:var(--ink);border-radius:3px;padding:0 2px;
  box-shadow:inset 0 -2px 0 var(--accentlt)}
.rh .vig .mach{font-style:italic;color:var(--dim);font-size:11px}
.rh .vig .tree{display:flex;align-items:center;gap:6px;flex-wrap:wrap;font-size:18px}
.rh .vig .tree .op{color:var(--faint);font-size:13px}
.rh .vig .tree .sub{font-size:14px;color:var(--dim)}
/* the other languages, one line each until opened */
.rh .others{background:var(--card);border:1px solid var(--rule);border-radius:14px;overflow:hidden;margin:0 0 16px}
.rh .orow{display:grid;grid-template-columns:11rem minmax(0,1fr) auto;gap:6px 14px;align-items:center;
  padding:9px 16px;border-top:1px solid var(--rule);font-size:13.5px}
.rh .orow:first-child{border-top:0}
.rh .orow .on1{font-weight:600;display:flex;gap:8px;align-items:baseline;flex-wrap:wrap}
.rh .orow .on1 .nat{font-weight:400;color:var(--dim)}
.rh .orow .sum{color:var(--dim);font-size:12.5px}
.rh .foot{color:var(--dim);font-size:12.5px;line-height:1.7;margin-top:22px}
.rh .foot a{color:var(--dim)}
.rh .foot code{font-family:ui-monospace,Menlo,monospace;font-size:12px}
.rh .rh-wait{color:var(--dim)}
.rh-holding #rh,.rh-holding .foot{visibility:hidden}
.rh [lang=ja],.rh [lang=zh]{font-family:'Hiragino Sans','Noto Sans CJK JP','IPAexGothic','Droid Sans Fallback',sans-serif}
/* narrow: one column everywhere, buttons under the words, empty cells take no room */
@media (max-width:620px){
  .rh .it{grid-template-columns:minmax(0,1fr)}
  .rh .it-act{justify-content:flex-start}
  .rh .vig{width:100%}
  .rh .orow{grid-template-columns:minmax(0,1fr) auto}
  .rh .orow .sum{grid-column:1/-1;grid-row:2}
  .rh .lname .native{font-size:21px}
  .rh .it > span:empty,.rh .it-act:empty{display:none}
}
"""

# ONE SIZE FOR A DOWNLOAD, WHEREVER IT IS NAMED (a0.8.0 UI review, finding 15): the Words door's pair page and
# this page said the same translation model as "26 MB" and "27 MB" (one counted 2^20 bytes, the other 10^6).  Both
# now draw every size with this one function, in decimal units as lib/download.py size_text does (a plain space before the unit,
# as the other pages' tests read it): the rows below (ROW_JS, which Settings -> Speech to text and Pictograms share)
# and lib/wordspage.py, which puts it in the Words door's pages.
SIZE_JS = r"""
  window.ParsehSize = function (n) {
    if (n == null || n === '') return '';
    n = +n || 0;
    if (n <= 0) return '0 MB';
    if (n >= 1e9) return (n / 1e9).toFixed(1) + ' GB';
    if (n >= 1e6) return Math.round(n / 1e6) + ' MB';
    return Math.max(1, Math.round(n / 1e3)) + ' KB';
  };
"""

# THE ROW HELPERS both pages' scripts share: the time left (worked out from how fast the
# bytes have been coming), a state's pill, sizes, escaping.  A row is drawn on this page
# (the dictionaries, the corpora, the models) and on Settings -> Speech to text
# (lib/speechpage.py) the same way, and a person reads one as the other.
ROW_JS = r"""
  var samples = {};        // how far each job was, and when: the time left is worked out from these
  var esc = function (s) { return String(s == null ? '' : s).replace(/[<>&"]/g, function (c) {
    return {'<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;'}[c]; }); };
/*SIZE_JS*/
  function MB(n) { return n == null ? '' : window.ParsehSize(n); }
  /* ---- the time left: from how fast the bytes have been coming, smoothed,
     rounded so it does not jitter, and not said until there is a rate */
  function sample(id, j) {
    var now = Date.now() / 1000, s = samples[id];
    if (!s || s.phase !== j.phase || j.done < s.done) {
      samples[id] = {phase: j.phase, done: j.done, at: now, rate: null};
      return;
    }
    if (now - s.at >= 2 && j.done > s.done) {
      var r = (j.done - s.done) / (now - s.at);
      s.rate = s.rate == null ? r : s.rate * 0.7 + r * 0.3;
      s.done = j.done; s.at = now;
    }
  }
  function left(id, j) {
    var s = samples[id];
    if (!j.total || !s || !s.rate) return '';
    var t = Math.max(0, (j.total - j.done) / s.rate);
    if (t < 50) return 'about ' + Math.max(10, Math.round(t / 10) * 10) + ' seconds left';
    if (t < 90) return 'about a minute left';
    if (t < 3600) return 'about ' + Math.round(t / 60) + ' minutes left';
    return 'about ' + (t / 3600).toFixed(1).replace(/\.0$/, '') + ' hours left';
  }

  function pill(cls, glyph, word) {
    return '<span class="st ' + cls + '"><i>' + glyph + '</i> ' + esc(word) + '</span>';
  }
""".replace("/*SIZE_JS*/", SIZE_JS)


SCRIPT = r"""
(function () {
  'use strict';
  var S = JSON.parse(document.getElementById('rh-state').textContent);
  var root = document.getElementById('rh');
  var band = document.getElementById('rh-band');
  var gloss = {};          // the pair each card shows, as its picker says
  var opened = {};         // the other languages opened from their one line
  var asking = {};         // a row's or a card's question: {kind: 'get'|'remove'|'all', ...}
  var polling = null;
  /*ROW_JS*/

  function num(n) { return Number(n || 0).toLocaleString('en'); }
  function built(s) {
    if (!s) return '';
    var d = new Date(String(s).slice(0, 10) + 'T12:00:00');
    return 'built ' + (isNaN(d) ? esc(s) : d.toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric'}));
  }
  // an example's <m>word</m> is the word it shares; everything else is text
  function marked(s) { return esc(s).replace(/&lt;m&gt;/g, '<mark>').replace(/&lt;\/m&gt;/g, '</mark>')
                                    .replace(/&lt;i&gt;/g, '<i>').replace(/&lt;\/i&gt;/g, '</i>'); }
  function langOf(code) { return S.languages.filter(function (l) { return l.code === code; })[0]; }
  function nameOf(code) {
    var l = langOf(code);
    if (l) return l.name;
    // a variety's dictionary (ar.egy): its own name
    var base = langOf(String(code).split('.')[0]), v = base && (base.dict.varieties || []).filter(function (x) { return x.key === code; })[0];
    return v ? v.name : code;
  }
  function dirOf(code) { var l = langOf(code); return l && l.rtl ? ' dir="rtl"' : ''; }
  function job(kind, key) { return ((S.jobs || {})[kind] || {})[key] || null; }
  function size(kind, key) { return (S.sizes || {})[kind + ':' + key] || {}; }
  function may(setting) { return !S.may || S.may[setting] !== false; }

  /* ---- a row's state: a glyph, a word and a colour, never the colour alone */
  function stateOf(r) {
    var j = r.job;
    if (j && j.running) {
      var pc = j.total ? Math.min(99, Math.floor(100 * j.done / j.total)) : null;
      return {cls: 'run', glyph: j.phase === 'build' ? '↻' : '↓',
              word: (j.phase === 'build' ? 'Building' : 'Downloading') + (pc != null ? ' · ' + pc + '%' : '')};
    }
    if (j && j.waiting) return {cls: 'run', glyph: '…', word: 'Waiting its turn'};
    if (r.na) return {cls: 'na', glyph: '–', word: r.naWord || 'Not available'};
    if (j && (j.error || j.stopped) && !r.have) return {cls: 'bad', glyph: '!', word: 'Stopped'};
    if (r.have && r.older) return {cls: 'old', glyph: '↻', word: 'Built by an older Parseh'};
    if (r.have) return {cls: 'ok', glyph: '✓', word: 'Installed'};
    return {cls: 'not', glyph: '○', word: 'Not yet'};
  }

  /* ---- WHAT A PAIR'S SENTENCES HOLD (a0.8.5, the new-collections brief E1): the translated pairs and their parts --
     Tatoeba's, then each collection's -- and the sentences with no translation a collection gave, apart */
  function heldSaid(c) {
    var parts = c.parts || [], pairs = parts.filter(function (x) { return x.kind !== 'solo'; });
    var solo = parts.filter(function (x) { return x.kind === 'solo'; });
    var said = pairs.length > 1 ? num(c.total) + ' sentence pairs: ' + pairs.map(function (x) {
      return esc(x.name) + ' ' + num(x.n); }).join(', ') : num(c.pairs) + ' sentence pairs';
    if (solo.length) said += '; with no translation, ' + solo.map(function (x) { return esc(x.name) + ' ' + num(x.n); }).join(', ');
    return '<span data-held>' + said + '</span>';
  }
  function names(xs) {
    var n = xs.map(function (x) { return esc(x.name); });
    return n.length < 3 ? n.join(' and ') : n.slice(0, -1).join(', ') + ' and ' + n[n.length - 1];
  }
  /* ---- the rows of a language, for the pair its picker names */
  function rowsOf(L) {
    var g = gloss[L.code] || L.gloss, rows = [], lic = S.credits;
    var d = L.dict;
    rows.push({kind: 'dict', key: L.code, name: 'Dictionary', lang: L.code,
               'for': 'What the words of a chunk nobody has glossed mean.',
               have: d.have, older: d.older, olderWhy: d.older_why, credit: lic.dict,
               facts: d.have ? num(d.entries) + ' entries · ' + MB(d.size) + ' · ' + built(d.built) : '',
               kept: d.size, get: 'getdict', drop: 'dropdict', body: {code: L.code}, ex: 'dict'});
    // the dictionaries of its varieties (Arabic's dialects), each read first for a book or a video written in it
    (d.varieties || []).forEach(function (v) {
      rows.push({kind: 'dict', key: v.key, name: 'Dictionary · ' + v.name, lang: L.code,
                 'for': 'The words of ' + v.name + ' that ' + L.name + '’s dictionary has not, looked for first in a ' +
                        'book or a video written in it (its dictionary panel says which).',
                 have: v.have, older: v.older, olderWhy: v.older_why, credit: lic.dict,
                 facts: v.have ? num(v.entries) + ' entries · ' + MB(v.size) + ' · ' + built(v.built) : '',
                 kept: v.size, get: 'getdict', drop: 'dropdict', body: {code: v.key}});
    });
    // THE DICTIONARY IN ITS OWN LANGUAGE (a0.8.7, lib/owndict.py): the language's words explained in the language,
    // the senses, idioms and compound verbs Parseh chooses a meaning from.  A row each; a language may have two
    (L.own || []).forEach(function (x) {
      var eg = x.example && x.example.length > 1 ? ' For example \u2068' + x.example[0] + '\u2069: \u2068' + x.example[1] + '\u2069' : '';
      rows.push({kind: 'own', key: x.key, name: x.what + ' · ' + x.name, lang: L.code, norebuild: !x.older,
                 'for': 'The senses, idioms, compound verbs and proverbs of ' + L.name + ' words, explained in ' + L.name +
                        ', with their examples and synonyms: what Parseh chooses a word\u2019s meaning from, beside the dictionary above.' + eg,
                 have: x.have, older: x.older, olderWhy: x.older ? 'Built by an older Parseh, which read its source differently: Rebuild to have this version’s. The download is taken again; the old one stays until the new one is whole.' : '',
                 credit: lic['own:' + x.key],
                 facts: x.have ? num(x.entries) + ' entries · ' + num(x.senses) + ' senses · ' + num(x.idioms) + ' idioms and proverbs · ' +
                                 MB(x.size) + ' · ' + built(x.built) : '',
                 kept: x.size, get: 'getown', drop: 'dropown', body: {code: L.code, key: x.key}});
    });
    if (L.pack) {
      var p = S.packs[L.pack] || {};
      rows.push({kind: 'components', key: L.pack, name: 'Character components · ' + p.name,
                 lang: L.code, anchor: true,
                 'for': L.code === 'ja' ? 'A kanji taken apart into the pieces it is written with.'
                                        : 'A hanzi taken apart into the pieces it is written with.',
                 have: p.have, credit: lic['components:' + L.pack],
                 facts: p.have ? num(p.entries) + ' characters · ' + MB(p.size) + ' · ' + built(p.built) : '',
                 kept: p.size, get: 'getdecomposition', drop: 'dropdecomposition', body: {source: L.pack},
                 ex: 'parts'});
    }
    // THE WORD ANALYZER'S OWN MODELS (Chinese: pkuseg's word and part-of-speech
    // models), fetched here rather than by the first chunk that needs them
    if (L.word_models) {
      var wm = L.word_models;
      var wr = {kind: 'words', key: L.code, name: 'Word models', lang: L.code, noremove: true, norebuild: true,
                'for': 'What cuts ' + L.name + ' into words and names each word\u2019s part of speech, in the ' +
                       'chunk editor and the word strip.',
                have: wm.have,
                facts: wm.have ? wm.models.map(function (m) { return m.what; }).join(' and ') + ' · ' + MB(wm.size) : '',
                kept: wm.size, get: 'getwords', body: {code: L.code}};
      if (!wm.have && !wm.analyzer) {
        wr.na = true; wr.naWord = 'Analyzer missing';
        wr.why = 'The analyzer itself (' + wm.packages + ') is not installed: Settings \u2192 Updating Parseh adds it.';
        wr.door = '/settings/update/#packages';
      }
      rows.push(wr);
    }
    // LISTS OF SOUNDS (a0.8.5, lib/soundlist.py): how words are said, for a word the dictionary gives no sound;
    // no meanings.  A row each, counted in "Partly", "Get everything" and "Get the rest" as the others are
    (L.sounds || []).forEach(function (x) {
      // plain text: the row draws `for` as text (esc), so no markup here
      var eg = x.example && x.example.length > 1 ? ' For example \u2068' + x.example[0] + '\u2069 is said ' + x.example[1] + '.' : '';
      rows.push({kind: 'sounds', key: x.key, name: x.what + ' · ' + x.name, lang: L.code, norebuild: !x.older,
                 'for': 'How ' + L.name + ' words are said, for the words its dictionary gives no sound: in a book\u2019s and a video\u2019s dictionary panel, the Vocabulary list and the Words door\u2019s line. Sounds only, no meanings; each is said to be ' + x.name + '\u2019s.' + eg,
                 have: x.have, older: x.older, olderWhy: x.older ? 'A newer copy of ' + x.name + ' comes with this Parseh: Rebuild gets it.' : '',
                 credit: lic['sounds:' + x.key],
                 facts: x.have ? num(x.words) + ' words · ' + MB(x.size) + ' · ' + built(x.built) : '',
                 kept: x.size, get: 'getsounds', drop: 'dropsounds', body: {code: L.code, key: x.key}});
    });
    // A FREQUENCY LIST (a0.8.0, lib/getfreq.py): how often each word is said, which the Words door ranks words
    // by instead of by Tatoeba's sentences.  A language its source has no list for is said so, with nothing offered
    if (L.freq) {
      var fq = L.freq;
      var fr = {kind: 'freq', key: L.code, name: 'Frequency list', lang: L.code, norebuild: true,
                'for': 'How often each word is said, counted in film and television subtitles: the Words door ranks ' +
                       L.name + '\u2019s words by it rather than by Tatoeba\u2019s sentences, which over-count their favourites (the name Tom).',
                have: fq.have, credit: lic.freq,
                facts: fq.have ? num(fq.words) + ' words · ' + MB(fq.size) + ' · ' + built(fq.built) : '',
                kept: fq.size, get: 'getfreq', drop: 'dropfreq', body: {code: L.code}};
      if (!fq.have && !fq.available) {
        fr.na = true; fr.naWord = 'None to get';
        fr.why = 'There is no frequency list for ' + L.name + ': the Words door ranks its words by the sentences that hold them.';
      }
      rows.push(fr);
    }
    var pairs = [g];
    L.corpora.forEach(function (c) { if (pairs.indexOf(c.gloss) < 0) pairs.push(c.gloss); });
    pairs.forEach(function (gl) {
      var c = L.corpora.filter(function (x) { return x.gloss === gl; })[0];
      var pair = nameOf(L.code) + '–' + nameOf(gl);
      // two pairs, two rows: each named by its pair, as the app names them (a0.8.5's look-and-use review)
      var r = {kind: 'corpus', key: L.code + '-' + gl, name: 'Sentences people translated' + (pairs.length > 1 ? ' · ' + pair : ''), lang: L.code,
               'for': 'A real sentence and a person’s translation, sharing the chunk’s rare words.',
               have: !!c, credits: (S.corpus_credits || {})[L.code + '-' + gl], credit: lic.corpus, pair: pair,
               facts: c ? pair + ' · ' + heldSaid(c) + ' · ' + MB(c.size) + ' · ' + built(c.built) : '',
               newColls: c ? c['new'] || [] : [], olderColls: c ? c.older || [] : [], cutOlder: c ? c.cut_older || '' : '',
               kept: c ? c.size : 0, get: 'getcorpus', drop: 'dropcorpus', body: {code: L.code, gloss: gl},
               gloss: gl, ex: 'corpus', anchorId: 'sentences-' + L.code + '-' + gl};
      if (!c && gl === L.code) { r.na = true; r.naWord = 'Not available';
        r.why = 'A language glossed in itself has nothing to translate: pick what its glosses are written in above.'; }
      else if (!c && L.needs_dict) { r.after = true;
        r.why = L.name + ' is written without spaces between its words, so its dictionary comes first: the sentences are cut into words with it.'; }
      rows.push(r);
    });
    // the translated sentences of its varieties (Arabic's dialects), each read first for a book or a video written
    // in it; a variety Tatoeba has too few of is shown as such, and its panel says so
    (L.corpus_varieties || []).forEach(function (cv) {
      var c = cv.have.filter(function (x) { return x.gloss === g; })[0], n = (cv.counted || {})[g];
      var pair = cv.name + '–' + nameOf(g);
      var r = {kind: 'corpus', key: cv.key + '-' + g, name: 'Sentences people translated · ' + cv.name, lang: L.code,
               'for': 'Sentences written in ' + cv.name + ' and a person’s translation, shown before ' + L.name +
                      '’s own in a book or a video written in it (each says which it is).',
               have: !!c, credits: (S.corpus_credits || {})[cv.key + '-' + g], credit: lic.corpus, pair: pair,
               facts: c ? pair + ' · ' + heldSaid(c) + ' · ' + MB(c.size) + ' · ' + built(c.built) : '',
               newColls: c ? c['new'] || [] : [], olderColls: c ? c.older || [] : [], cutOlder: c ? c.cut_older || '' : '',
               kept: c ? c.size : 0, get: 'getcorpus', drop: 'dropcorpus', body: {code: cv.key, gloss: g},
               anchorId: 'sentences-' + cv.key + '-' + g};
      if (!c && !(n && n.offered)) {
        r.na = true; r.naWord = n ? 'Too few yet' : 'None yet';
        r.why = n
          ? 'Tatoeba has only ' + num(n.pairs) + ' sentences in ' + cv.name + ' translated into ' + nameOf(g) +
            ', too few to be worth the download (Parseh offers ' + num(S.variety_floor) + ' or more). A book or a ' +
            'video written in it says so in its dictionary panel, and shows ' + L.name + '’s sentences.'
          : 'Parseh offers ' + cv.name + '’s sentences translated into English: Tatoeba has few or none into ' +
            nameOf(g) + '.';
      }
      rows.push(r);
    });
    // THE TRANSLATORS (a0.8.3, more translators): for the pair picked -- and every pair beside it that keeps a
    // translator's download of its own, to remove -- one row per translator this machine has, in the registry's
    // order (lib/translators.py rows): what it is, whose models, where it runs, its size before anything is
    // fetched and the memory it needs, its licence; Get and Remove through the same doors, naming the translator
    // ("it-en~<id>").  One that cannot have the pair says why, with no button.  Where two or more are here for a
    // direction, the one in use says so and each other one offers "Show this one".  Nothing compares them.
    var mpairs = [g];
    (L.model_more || []).forEach(function (gl) { if (mpairs.indexOf(gl) < 0) mpairs.push(gl); });
    mpairs.forEach(function (gl) {
      var arrow = nameOf(L.code) + ' → ' + nameOf(gl);
      if (gl === L.code) {
        rows.push({kind: 'model', key: L.code + '-' + gl, name: 'Translation model', lang: L.code, pair: arrow,
                   'for': 'The whole sentence read by a machine.', na: true, naWord: 'No model',
                   why: 'A translation is between two languages.'});
        return;
      }
      // a pair beside the one picked is there for what it keeps: its installed translators alone, to remove --
      // under a heading that names the pair (the review's fault 5: the same translator twice in one card, the second set
      // unnamed), never a shared one (one download for every pair: it is a row of the pair picked already) and never
      // counted in the card's "N of M" (it is not what the pair picked can have)
      var ts = translatorRows(L, gl, arrow);
      // THE PAIR'S TRANSLATORS AS A PLACE A LINK LANDS (a0.8.4): a reader whose translator refused for memory links
      // here, /settings/reading-help/#translators-fa-en (lib/mt.js failure)
      var tg = gl === g ? (L.together || {})[gl] : null;     // said by the server (translators_together)
      if (tg) rows.push({kind: 'head', key: L.code + '-' + gl, pair: arrow, name: 'Translators for ' + arrow,
                         'for': tg.text, together: true, missing: tg.missing,
                         anchorTr: 'translators-' + L.code + '-' + gl});
      else if (gl === g && ts.length) ts[0].anchorTr = 'translators-' + L.code + '-' + gl;
      if (gl !== g) {
        ts = ts.filter(function (r) { return r.have && !r.shared; });
        if (!ts.length) return;
        rows.push({kind: 'head', key: L.code + '-' + gl, pair: arrow,
                   name: 'Kept for ' + arrow,
                   'for': 'Translators this computer keeps for ' + arrow + ', another pair of ' + L.name +
                          ': there to read it, or to remove.'});
        ts.forEach(function (r) { r.beside = true; });
      }
      ts.forEach(function (r) { rows.push(r); });
    });
    rows.forEach(function (r) { r.job = r.kind === 'head' ? null : r.kind === 'model' && r.provider ? modelJob(r) : job(r.kind, r.key);
      // the sentences here being cut into words again (lib/recut.py) is this row's work too, with its own Stop
      var cut = r.kind === 'corpus' ? job('cut', r.key) : null;
      r.stopKind = cut && (cut.running || cut.waiting || !(r.job && (r.job.running || (r.job.finished || 0) > (cut.finished || 0)))) ? 'cut' : r.kind;
      if (r.stopKind === 'cut') r.job = cut; });
    return rows;
  }

  /* ---- the translators of a pair, one row each (shared by the device's page: lib/appsettings.js draws the same
     rows from the same answer, tests/app_reading_pairs.mjs compares the two) */
  function runnable(t) {
    if (t.needs === 'app') {
      var app = window.ParsehBridge && ParsehBridge.app ? ParsehBridge.app() : window.ParsehApp;
      return !!(app && app.translator);
    }
    return !t.needs;
  }
  // a translator's row for a pair: what it is (said once per translator) and how it stands for the pair
  function translatorsOf(L, gl) {
    return (((L.translators || {})[gl]) || []).map(function (x) {
      var t = {}, f = (S.translators || {})[x.provider] || {}, k;
      for (k in f) t[k] = f[k];
      for (k in x) t[k] = x[k];
      return t;
    }).filter(runnable);
  }
  function translatorRows(L, gl, arrow) {
    var lic = S.credits, by = (L.model_by || {})[gl] || '';
    var ts = translatorsOf(L, gl);
    var here = ts.filter(function (t) { return t.can && t.installed; });
    if (!ts.length) {
      return [{kind: 'model', key: L.code + '-' + gl, name: 'Translation model', lang: L.code, pair: arrow,
               'for': 'The whole sentence read by a machine.', na: true, naWord: 'No model',
               why: (L.model_why || {})[gl] || 'No translator Parseh knows has a model for ' + arrow + '.'}];
    }
    var wantsSome = ts.some(function (t) { return t.wanted; });
    return ts.map(function (t) {
      var where = t.needs === 'app' ? 'Runs in the Parseh app, on this device: nothing leaves it.'
        : t.runs === 'server' ? 'Runs on the computer Parseh runs on: nothing leaves it.'
        : 'Runs inside the reader itself: nothing leaves the machine.';
      var r = {kind: 'model', key: L.code + '-' + gl + '~' + t.provider, name: t.name, lang: L.code, pair: arrow,
               provider: t.provider, code: L.code, gloss: gl, shared: !!t.shared, nc: !!t.noncommercial,
               'for': 'The whole sentence read by a machine. ' + where + (t.glossing ? ' ' + t.glossing : ''),
               have: !!(t.can && t.installed), credit: lic['model:' + t.provider] || null, norebuild: true,
               kept: t.installed ? t.size : 0, get: 'getmodel', drop: 'dropmodel',
               body: {code: L.code, gloss: gl, provider: t.provider}, ex: 'model',
               // not one a "get everything" fetches for the pair: counted apart from the card's own (counts)
               alt: wantsSome ? !t.wanted : t.provider !== by, wanted: !!t.wanted,
               // THE ONE IN USE SAYS SO, ALONE OR AMONG OTHERS (the review's fault 2: with one installed the page
               // never said that it makes the pair's reading); "Show this one" only where there is a choice
               inUse: !!(t.can && t.installed && t.in_use), chosen: here.length > 1 && !!t.chosen,
               choose: here.length > 1 && t.installed && !t.in_use};
      var bits = [];
      if (t.shared) bits.push('one download for every pair it translates');
      // the memory it needs, and beside it what this computer has free now (a0.8.4): the choice made before the press
      // (and the figure its refusal names: what it asks to find free before it starts, its need and a margin)
      if (t.memory) bits.push('needs about ' + MB(t.memory) + ' of memory while it works' +
                              (t.asks ? ', and asks for ' + MB(t.asks) + ' free before it starts' : '') +
                              (t.free != null ? ' (this computer has ' + MB(t.free) + ' of memory free now)' : ''));
      r.extra = bits.join(' · ');
      if (r.have) r.facts = esc(arrow) + ' · ' + MB(t.size) + (r.extra ? ' · ' + r.extra : '') +
        ' · a fixed version: nothing to rebuild';
      if (!t.can) {
        r.na = true; r.naWord = 'No model';
        r.why = t.why_none || t.name + ' has no model for ' + arrow + '.';
      }
      return r;
    });
  }
  // a row's job: its own key, or -- for the translator a "get everything" or the Words door fetches, which name
  // none -- the pair's; a shared translator's, wherever it was started
  function modelJob(r) {
    var js = (S.jobs || {}).model || {}, k = r.key;
    if (!js[k] && !r.alt && js[r.code + '-' + r.gloss]) k = r.code + '-' + r.gloss;
    if (!js[k] && r.shared) {
      k = Object.keys(js).filter(function (x) {
        return x.slice(-(r.provider.length + 1)) === '~' + r.provider && (js[x].running || js[x].waiting);
      })[0] || r.key;
    }
    r.jobKey = k;               // what Stop names: the job as it was started
    return js[k] || null;
  }

  /* ---- what a row not yet installed would add, drawn the reader's way */
  function vignette(r) {
    var X = S.examples[r.lang] || {}, dir = dirOf(r.lang);
    if ((r.ex === 'dict' || r.ex === 'corpus' || r.ex === 'model') && !X[r.ex]) return '';
    // THE EXAMPLE IN THE PAIR'S OWN LANGUAGE, OR NONE (the review's fault 4): the registry's examples of a sentence
    // translated and of a machine's reading are in English; a pair glossed in another language is shown none
    // rather than an English line under an Italian pair
    if ((r.ex === 'corpus' || r.ex === 'model') && r.gloss && r.gloss !== 'en') return '';
    if (r.ex === 'dict') {
      var e = X.dict;
      return '<figure class="vig" aria-label="what it adds"><div class="lab">dictionary</div>' +
        '<div><span class="t" lang="' + r.lang + '"' + dir + '>' + esc(e[0]) + '</span>' +
        (e[1] ? '<span class="rd">' + esc(e[1]) + '</span>' : '') + '<span class="rd">' + esc(e[2]) + '</span></div>' +
        '<ol>' + e[3].map(function (s) { return '<li>' + esc(s) + '</li>'; }).join('') + '</ol></figure>';
    }
    if (r.ex === 'corpus') {
      return '<figure class="vig" aria-label="what it adds"><div class="lab">a sentence somebody translated</div>' +
        '<div class="t" lang="' + r.lang + '"' + dir + '>' + marked(X.corpus[0]) + '</div>' +
        '<div class="tr">' + marked(X.corpus[1]) + '</div></figure>';
    }
    if (r.ex === 'model') {
      return '<figure class="vig" aria-label="what it adds"><div class="lab">a machine’s reading</div>' +
        '<div class="t" lang="' + r.lang + '"' + dir + '>' + esc(X.model[0]) + '</div>' +
        '<div class="tr">' + esc(X.model[1]) + ' <span class="mach">— a guess, never a gloss</span></div></figure>';
    }
    if (r.ex === 'parts') {
      var t = S.parts[r.key] || S.parts.kanjivg;
      return '<figure class="vig" aria-label="what it adds"><div class="lab">a character taken apart</div>' +
        '<div class="tree" lang="' + (r.key === 'makemeahanzi' ? 'zh' : 'ja') + '"><span>' + esc(t[0]) +
        '</span><span class="op">=</span>' + t[1].map(function (c) { return '<span>' + esc(c) + '</span>'; })
          .join('<span class="op">+</span>') + (t[2] ? ' <span class="sub">(' + esc(t[2]) + ')</span>' : '') +
        '</div></figure>';
    }
    if (r.ex === 'synonyms') {
      return '<figure class="vig" aria-label="what it adds"><div class="lab">a machine’s reading, matched</div>' +
        '<div class="tr">' + marked(S.synonym[0]) + '</div><div class="mach">' + marked(S.synonym[1]) + '</div></figure>';
    }
    return '';
  }

  /* ---- the size line of a row not installed: measured, or said before it starts */
  function sizeLine(r) {
    var p = size(r.kind, r.key), bits = [];
    if (r.pair) bits.push(esc(r.pair));
    if (p.download != null && p.measured) {
      var dl = '<b>' + MB(p.download) + '</b> to download';
      if (p.kept != null) dl += ', ' + (r.kind === 'model' || r.kind === 'synonyms' ? 'kept as' : 'built into') +
                              ' about <b>' + MB(p.kept) + '</b>';
      bits.push(dl);
      // THE PROGRAM THAT RUNS IT, SAID APART (the review's fault 6: "1.5 GB to download, kept as about 1.8 GB" before,
      // "1.4 GB" once here): a CTranslate2 translator's first download carries the program (ct2translate.plan
      // `program`), got once for every translator that needs it and for speech, and not removed with the model
      if (r.kind === 'model' && p.program) bits.push('of it ' + (p.program_kept && p.program_kept !== p.program
        ? MB(p.program) + ' (kept as ' + MB(p.program_kept) + ')' : MB(p.program)) +
        ' the program that runs it, got with the first model that needs it');
      // the sentences nobody translated (getcorpus.plan's `solo`), which only the Words door reads: said apart
      if (r.kind === 'corpus' && p.solo) bits.push((p.solo_measured ? '' : 'about ') + MB(p.solo) +
        ' of it sentences with no translation, for the Words door');
      // the collections from outside Tatoeba (getcorpus.plan's `collections`, 6.8), which only the Words door reads:
      // named and sized apart; the Words pair's page is where one is left out
      var xc = (r.kind === 'corpus' && p.collections || []).filter(function (x) { return x.ticked; });
      if (xc.length) bits.push(MB(p.outside || 0) + ' of the download from ' + xc.map(function (x) {
        return esc(x.name) + ' (' + esc(x.licence) + ')'; }).join(', ') + ', for the Words door');
      // one slow to fetch says so here too (CoVoST); the Words pair's page is where it can be left out
      xc.forEach(function (x) { if (x.slow) bits.push('<span class="q" data-coll-slow>' + esc(x.name) + ': ' +
        esc(x.slow) + ' It can be left out on the Words pair’s page.</span>'); });
      if (p.disk_peak != null && p.disk_peak > (p.download || 0) * 1.1)
        bits.push('needs about ' + MB(p.disk_peak) + ' free while it builds');
    } else {
      bits.push('<span class="q">size not measured: Parseh says how big before it starts</span>');
    }
    if (p.have) bits.push(MB(p.have) + ' of it already here, from a download that was stopped');
    if (r.extra) bits.push(r.extra);
    return bits.join(' · ');
  }

  // a pair "Persian → Italian" kept on one line: never an arrow starting a line (the review's fault 21)
  function nw(s) { return esc(s).replace(/(\S+ → \S+)/g, '<span class="nw">$1</span>'); }
  /* ---- one row */
  function row(r) {
    // a pair beside the one picked: its heading, over the translators it keeps
    if (r.kind === 'head') return '<div class="it-pair" ' + (r.anchorTr ? 'id="' + esc(r.anchorTr) + '" ' : '') +
      (r.together ? 'data-together="' : 'data-beside="') + esc(r.key) + '"><div class="it-name">' + esc(r.name) +
      (r.together ? ' ' : '') + (r.together ? r.missing ? pill('part', '◐', r.missing > 1 ? 'Both wanted' : 'One is missing') : pill('ok', '✓', 'All here') : '') +
      '</div><div class="it-for">' + esc(r['for']) + '</div></div>';
    var st = stateOf(r), j = r.job || {}, id = r.kind + ':' + r.key, facts, note = '', act = '';
    var q = asking[id];
    if (j.running) {
      sample(id, j);
      var bits = [];
      if (r.pair) bits.push(esc(r.pair));
      if (j.phase === 'build') bits.push(j.total ? 'building' : 'building: ' + esc(j.say || ''));
      else bits.push(j.total ? MB(j.done) + ' of ' + MB(j.total) : MB(j.done || 0) + ' so far');
      var lt = left(id, j);
      if (lt) bits.push('<b>' + lt + '</b>');
      else if (j.total) bits.push('<span class="q">working out the time left</span>');
      facts = bits.join(' · ');
      var pc = j.total ? Math.min(100, 100 * j.done / j.total) : null;
      note = '<div class="bar' + (pc == null ? ' loose' : '') + '" role="progressbar" aria-label="' + esc(r.name) + '"' +
        (pc != null ? ' aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + Math.round(pc) + '"><i style="width:' + pc.toFixed(1) + '%"></i>' : '><i></i>') + '</div>' +
        // what the downloader last said, where the bar and the bytes do not
        // already say it: the build's steps, or a download of no known size
        (j.say && (j.phase === 'build' || !j.total) ? '<div class="note">' + esc(j.say) + '</div>' : '');
      act = may('reading.stop') ? '<button class="plain" type="button" data-stop="' + esc(id) + '">Stop</button>' : '';
    } else if (j.waiting) {
      facts = r.have ? esc(r.facts) : sizeLine(r);
      note = '<div class="note">Waiting for the downloads before it, one at a time.</div>';
      act = may('reading.stop') ? '<button class="plain" type="button" data-stop="' + esc(id) + '">Leave it out</button>' : '';
    } else if (r.have) {
      facts = r.facts;
      if (r.older && (r.kind === 'sounds' || r.kind === 'own')) note = '<div class="note" data-sounds-older>' + esc(r.olderWhy) + '</div>';
      else if (r.older && r.olderWhy === 'rules') note = '<div class="note" data-dict-rules>Built by an older Parseh, which ' +
        'read Wiktionary differently: Rebuild to have this version’s dictionary. The download is taken again; the old ' +
        'one stays until the new one is whole.</div>';
      else if (r.older) note = '<div class="note" data-dict-index>It reads correctly, only more slowly: a rebuild adds the index a newer ' +
        'Parseh writes. The download is taken again; the old one stays until the new one is whole.</div>';
      // A COLLECTION NEW SINCE THESE SENTENCES WERE BUILT, OR ONE FETCHED BY AN OLDER PARSEH (a0.8.5, the
      // new-collections brief A3 and B3): one line each, and Rebuild -- which opens the choice, the collection ticked --
      // is the one step
      var nc = r.newColls || [], oc = r.olderColls || [];
      if (nc.length) note += '<div class="note" data-coll-new>' + names(nc) + (nc.length > 1 ? ' are' : ' is') +
        ' new since these were built: Rebuild adds ' + (nc.length > 1 ? 'them' : 'it') + '.</div>';
      if (oc.length) note += '<div class="note" data-coll-older>' + names(oc) + (oc.length > 1 ? ' were' : ' was') +
        ' fetched by an older Parseh, which got ' + (oc.length > 1 ? 'them' : 'it') + ' differently: Rebuild to have ' +
        (oc.length > 1 ? 'them' : 'it') + ' as this one does.</div>';
      // AN INDEX CUT BY AN OLDER PARSEH (lib/corpus.py cut_older): its sentences still read, cut as it cut them; they are
      // cut again where they are, with nothing to download (lib/recut.py)
      if (r.cutOlder) {
        note += '<div class="note" data-corpus-cut>' + esc(r.cutOlder) + '</div>';
        act += '<button class="go" type="button" data-cut="' + esc(id) + '">Cut them again</button>';
      }
      if (r.stopKind === 'cut' && (j.error || j.stopped)) note += '<div class="note' + (j.error ? ' bad' : '') + '">' + (j.error ? 'The cutting stopped: ' + esc(j.error) :
        'You stopped it: Cut them again goes on from there.') + ' The words here still work.</div>';
      else if (j.error) note += '<div class="note bad">The last rebuild stopped: ' + esc(j.error) + ' The one here still works.</div>';
      else if (j.stopped) note += '<div class="note">You stopped the rebuild; the one here still works.</div>';
      if (!r.norebuild) act += '<button class="' + (r.older || (r.newColls || []).length || (r.olderColls || []).length ? 'go' : 'plain') +
        '" type="button" data-get="' + esc(id) + '">Rebuild</button>';
      if (!r.noremove) act += '<button class="plain" type="button" data-remove="' + esc(id) + '">Remove…</button>';
    } else if (r.na) {
      facts = r.pair ? esc(r.pair) : '';
      note = '<div class="note">' + nw(r.why) +
        (r.door ? ' <a href="' + esc(r.door) + '">Open it</a>' : '') + '</div>';
    } else {
      facts = sizeLine(r);
      if (r.after) {
        note = '<div class="note">' + esc(r.why) + '</div>';
      } else if (j.stopped) {
        note = '<div class="note bad">You stopped it' + (j.done ? ' at ' + MB(j.done) : '') +
          '. Start again goes on from there, where the source allows it.</div>';
        // one name for one action on every download (a0.8.3 phase 2, review-settings 13; lib/tasksay.py)
        act = '<button class="go" type="button" data-get="' + esc(id) + '">Start again</button>';
      } else if (j.error) {
        note = '<div class="note bad">' + esc(j.error) + '</div>';
        act = '<button class="go" type="button" data-get="' + esc(id) + '">Start again</button>';
      } else {
        act = '<button class="go" type="button" data-get="' + esc(id) + '">Get it</button>';
      }
      if (!may('reading.get')) act = '';
    }
    // THE TRANSLATOR IN USE, AND THE CHOICE (a0.8.3): only where two or more are here for the direction
    if (r.inUse) note += '<div class="note" data-in-use>Its translation is the one shown for ' + esc(r.pair) + (r.chosen ? ', as you chose.' : '.') + '</div>';
    if (r.choose && !j.running && !j.waiting) {
      note += '<div class="note" data-not-in-use>Installed: its translation is not the one shown for ' + esc(r.pair) + '.</div>';
      if (may('reading.get')) act = '<button class="go" type="button" data-prefer="' + esc(id) + '">Show this one</button>' + act;
    }
    if (r.nc) note += '<div class="note" data-nc>Its licence allows non-commercial use only.</div>';
    if (q) note += ask(q, id, r);
    var fig = (!r.have && !r.na && !j.running && !j.waiting) ? vignette(r) : '';
    // EVERY SOURCE OF A PAIR'S SENTENCES (a0.8.5, the new-collections brief E1): what it holds, or what its kept
    // choice will fetch, each with its licence and the citation one asks for, read from the function the licences
    // page reads (notices.sentence_credits)
    var credit = r.credits ? '<div class="it-lic" data-credits>' + r.credits.map(function (c) {
        return '<span data-credit="' + esc(c.key) + '">' + esc(c.name) + ' · ' + c.licence_html +
          (c.cite ? ' · <span class="cite">cite: ' + esc(c.cite) + '</span>' : '') + '</span>';
      }).join('; ') + ' · <a href="/licences/#outside">every notice</a></div>'
      : r.credit ? '<div class="it-lic">' + r.credit.who + ' · ' + r.credit.licence + '</div>' : '';
    return '<div class="it' + (j.running ? ' busy' : '') + '" data-row="' + esc(id) + '"' +
      (r.anchor && r.lang && r.key !== 'cjkvi' ? ' id="character-components-' + r.lang + '"'
       : r.anchorTr ? ' id="' + esc(r.anchorTr) + '"' : r.anchorId ? ' id="' + esc(r.anchorId) + '"' : '') + '>' +
      (anchorRow === id ? '<span id="character-components"></span>' : '') +
      '<div class="it-main"><div class="it-head"><span class="it-name">' + esc(r.name) + '</span>' +
      pill(st.cls, st.glyph, st.word) + (r.inUse ? pill('run', '●', 'Shown') : '') + '</div>' +
      '<div class="it-for">' + esc(r['for']) + '</div>' +
      (facts ? '<div class="it-facts">' + facts + '</div>' : '') + note + credit + '</div>' +
      (fig || '<span></span>') + '<div class="it-act">' + (q ? '' : act) + '</div></div>';
  }

  /* ---- a question asked in the row or the card, never in a dialog box */
  function ask(q, id, r) {
    if (q.kind === 'corpus') return corpusAsk(q, id, r);
    if (q.kind === 'wait') return '<div class="ask"><span class="said">' + esc(q.said) + '</span></div>';
    if (q.kind === 'bad') return '<div class="ask bad"><span class="said">' + esc(q.said) + '</span>' +
      '<button class="plain" type="button" data-cancel="' + esc(id) + '">All right</button></div>';
    var yes = q.kind === 'remove' ? 'Remove' : q.kind === 'all' ? 'Get everything' : 'Get it';
    var no = q.kind === 'remove' ? 'Keep it' : 'Not now';
    return '<div class="ask' + (q.room ? ' bad' : '') + '"><span class="said">' + q.said + '</span>' +
      (q.room ? '' : '<button class="go" type="button" data-yes="' + esc(id) + '">' + yes + '</button>') +
      '<button class="plain" type="button" data-cancel="' + esc(id) + '">' + no + '</button></div>';
  }

  /* ---- GET AND REBUILD OF A PAIR'S SENTENCES ALWAYS SHOW THE CHOICE (a0.8.5, the new-collections brief E2): the same
     choice as the Words pair page's sheet (getcorpus's plan `collections`, kept in <pair>.leave.json by the server
     when the get posts `leave`), drawn in the row: Tatoeba always taken, each collection with its tick, licence, size,
     sentences and where it comes from, read by the Words door only; one new or fetched by an older Parseh marked;
     the download said follows the ticks.  A device is offered none (the plan's `collections_note` says why). */
  function leaveOf(q) {
    return (q.plan.collections || []).filter(function (x) { return q.leave[x.key] || x.why; }).map(function (x) { return x.key; });
  }
  function corpusDl(q) {
    var p = q.plan, minus = 0;
    if (p.download == null) return null;
    (p.collections || []).forEach(function (x) {
      var on = !q.leave[x.key] && !x.why;
      if (x.ticked && !on) minus += x.download || 0;
      if (!x.ticked && on) minus -= x.download || 0;
    });
    return Math.max(0, p.download - minus - (p.have || 0));
  }
  function corpusAsk(q, id, r) {
    var p = q.plan, r = r || ROWS[id] || {}, colls = p.collections || [], mark = {};
    (r.newColls || []).forEach(function (x) { mark[x.key] = 'new since these sentences were fetched'; });
    (r.olderColls || []).forEach(function (x) { mark[x.key] = 'fetched by an older Parseh: got again as this one does'; });
    var dl = corpusDl(q);
    var h = '<div class="said rh-colls" data-rh-collections><p>' + (dl != null
      ? 'It is a <b data-rh-dl>' + MB(dl) + '</b> download' + (p.have ? ' still to come (' + MB(p.have) + ' is here already)' : '')
      : 'The source does not say how big it is') + '; ' + MB(p.free) + ' free on this computer.' +
      (r.have ? ' The sentences here stay until the new ones are whole, and a practice pack of the pair, if one is here, ' +
                'is built again from them.' : '') + '</p>' +
      '<p data-rh-tatoeba>Tatoeba’s own sentences are always taken.</p>';
    if (p.collections_note) h += '<p data-rh-device>' + esc(p.collections_note) + '</p>';
    if (colls.length) {
      h += '<fieldset><legend>Sentences from other collections, fetched with Tatoeba’s. Each can be left out.</legend>';
      colls.forEach(function (x) {
        h += '<label class="rh-coll"><input type="checkbox" data-rh-coll="' + esc(x.key) + '"' +
          (!q.leave[x.key] && !x.why ? ' checked' : '') + (x.why ? ' disabled' : '') + '> <b>' + esc(x.name) + '</b> (' +
          esc(x.licence) + ') — ' + (x.download ? MB(x.download) : 'size not known') +
          (x.sentences ? ', about ' + num(x.sentences).replace(/,/g, ' ') + ' ' +
            (x.kind === 'solo' ? 'sentences with no translation' : 'translated sentences') : '') +
          (mark[x.key] ? ' <span class="tag" data-rh-mark="' + esc(x.key) + '">· ' + esc(mark[x.key]) + '</span>' : '') +
          '<span class="q"> · ' + esc(x.where) + ' · read by the Words door only</span>' +
          (x.why ? '<span class="warn" data-rh-why> ' + esc(x.why) + '</span>' : '') +
          (x.slow && !x.why ? '<span class="warn" data-coll-slow> ' + esc(x.slow) + '</span>' : '') + '</label>';
      });
      h += '</fieldset>';
    }
    if (p.room) h += '<p class="warn" data-refused>' + esc(p.room) + '</p>';
    h += '</div>';
    return '<div class="ask' + (p.room ? ' bad' : '') + '">' + h +
      (p.room ? '' : '<button class="go" type="button" data-yes="' + esc(id) + '">' + (r.have ? 'Rebuild' : 'Get it') +
        (dl ? ' · <span data-rh-go>' + MB(dl) + '</span>' : '') + '</button>') +
      '<button class="plain" type="button" data-cancel="' + esc(id) + '">Not now</button></div>';
  }

  /* ---- a language's card */
  function counts(rows) {
    // a translator other than the one the pair's "get everything" fetches is an alternative: not counted
    var can = rows.filter(function (r) { return !r.na && !r.alt && !r.beside && r.kind !== 'head'; });
    var have = can.filter(function (r) { return r.have; }).length;
    var busy = can.filter(function (r) { return r.job && (r.job.running || r.job.waiting); }).length;
    return {all: can.length, have: have, busy: busy,
            missing: can.filter(function (r) { return !r.have && !(r.job && (r.job.running || r.job.waiting)); })};
  }
  function cost(missing, L) {
    var dl = 0, kept = 0, unknown = false;
    missing.forEach(function (r) {
        var p = size(r.kind, r.key);
        if (p.download != null && p.measured) { dl += p.download - (p.have || 0); kept += p.kept || 0; }
        else unknown = true;
      });
    if (!dl) return unknown ? 'Parseh says how big before it starts' : '';
    return (unknown ? 'at least ' : '') + '<b>' + MB(dl) + '</b> to download' + (kept ? ' · about ' + MB(kept) + ' kept' : '');
  }
  // what a card's rows keep, each download once: a shared translator's under two pairs is one download
  function keptOf(rows) {
    var seen = {};
    return rows.reduce(function (t, r) {
      if (!r.have) return t;
      if (r.shared) { if (seen[r.provider]) return t; seen[r.provider] = true; }
      return t + (r.kept || 0);
    }, 0);
  }
  function card(L, closable) {
    var rows = rowsOf(L), c = counts(rows), g = gloss[L.code] || L.gloss;
    var kept = keptOf(rows);
    var qq = (S.queues || {})[L.code], queued = qq && qq.running;
    var st = c.have === c.all ? pill('ok', '✓', 'Everything ' + L.name + ' can have')
      : c.have || c.busy ? pill('part', '◐', 'Partly: ' + c.have + ' of ' + c.all + (c.busy ? ', ' + c.busy + ' on its way' : ''))
      : pill('not', '○', 'Nothing yet');
    var shelf = [];
    if (L.books) shelf.push(L.books + (L.books === 1 ? ' book' : ' books'));
    if (L.videos) shelf.push(L.videos + (L.videos === 1 ? ' video' : ' videos'));
    var opts = S.glosses.map(function (x) {
      return '<option value="' + x.code + '"' + (x.code === g ? ' selected' : '') + '>' + esc(x.name) + '</option>';
    }).join('');
    var btn = '', said = '';
    if (queued) {
      said = '<span class="cost">' + esc((qq.done || 0) + 1 > (qq.steps || 1) ? 'finishing' :
             ((qq.done || 0) + 1) + ' of ' + (qq.steps || 1) + ': ' + (qq.now || '')) + '</span>';
      btn = may('reading.stop') ? '<button class="plain" type="button" data-stopall="' + L.code + '">Stop getting everything</button>' : '';
    } else if (c.missing.length && may('reading.get')) {
      said = '<span class="cost">' + cost(c.missing, L) + '</span>';
      btn = '<button class="go' + (c.have ? '' : ' big') + '" type="button" data-all="' + L.code + '">' +
        (c.have ? 'Get the rest' : 'Get everything for ' + esc(L.name)) + '</button>';
    }
    var q = asking['all:' + L.code];
    return '<section class="lang" id="lang-' + L.code + '" data-lang-card="' + L.code + '">' +
      '<div class="lh"><div class="lname"><span class="native" lang="' + L.code + '"' + dirOf(L.code) + '>' +
      esc(L.native) + '</span><span class="en">' + esc(L.name) + '</span></div>' +
      '<div class="lshelf">' + (shelf.length ? shelf.join(' · ') + ' · ' : '') +
      'glossed in <select aria-label="glossed in" data-gloss="' + L.code + '">' + opts + '</select></div>' +
      '<span class="sp"></span><div class="ltot">' + st + (kept ? '<span>' + MB(kept) + ' kept</span>' : '') +
      (q ? '' : said + btn) + (closable ? '<button class="plain" type="button" data-close="' + L.code + '">Close</button>' : '') +
      '</div>' + (q ? ask(q, 'all:' + L.code) : '') + '</div>' +
      lookupLine(L) + rows.map(row).join('') + '</section>';
  }
  // THE DICTIONARY LOOKUP, a person's choice per language (a0.8.7): where the language has dictionaries of its own
  function lookupLine(L) {
    if (!L.own || !L.own.length) return '';
    // THREE STATES (the owner, 12-26): the one kept, else the default here, is the one selected
    var now = L.lookup_choice || L.lookup;
    var o = function (v, t) { return '<option value="' + v + '"' + (now === v ? ' selected' : '') + '>' + t + '</option>'; };
    return '<div class="note" data-lookup-line="' + L.code + '"><label>Dictionary lookup for ' + esc(L.name) + ': ' +
      '<select data-lookup="' + L.code + '">' + o('established', 'the established one') +
      o('new', 'the new one (still being improved: finds more inflected and variant forms, and sometimes the wrong entry)') +
      o('both', 'both') + '</select></label>' + stateSaid(L, now) + ruleSaid(L) + '</div>';
  }
  // ONE PLAIN SENTENCE PER STATE, and whether the language's new lookup is finished (its row on by default)
  function stateSaid(L, now) {
    var r = L.lookup_rule || {}, dflt = r['default'] === 'new' ? 'the new one' : 'the established one';
    var s = now === 'both'
      ? 'Wherever a word is looked up and shown, both answers are given where they differ, the default one first. A gloss ' +
        'Parseh writes, a practice pack and a link take one: the default.'
      : 'Words are looked up by ' + (now === 'new' ? 'the new one' : 'the established one') + '.';
    s += ' The choice acts in the Dictionary, in a word\u2019s meaning in a book\u2019s or a video\u2019s panel, and in ' +
         'Parseh\u2019s own glossing.' + (now === 'both' ? '' : ' Under an answer, \u201cWhat the other lookup finds\u201d shows what the other one would have found.');
    if (r.rule === 'on' || r.rule === 'with analyzer')
      s += ' The new lookup for ' + esc(L.name) + ' is complete' + (r.rule === 'on' ? ': it is the default (' + dflt + ' here)' : '') +
           (L.lookup_panel === 'established' ? '; for a word you tap in a book or a video, the established one answers unless you choose \u201cnew\u201d or \u201cboth\u201d here, whatever its default elsewhere.' : '.');
    else s += ' The new lookup for ' + esc(L.name) + ' is not finished yet: the established one is the default.';
    return '<p class="note" style="margin:4px 0 0" data-lookup-said="' + L.code + '">' + s + '</p>';
  }
  // A ROW "WITH ANALYZER" (a0.8.7): the language's default is the new lookup only where its word analyzer is
  // installed; one line says so, whether it is on this computer, and the way to it where it is not.  The person's
  // own choice above still wins either way.  Any language with that rule, its name from the registry.
  function ruleSaid(L) {
    var r = L.lookup_rule || {};
    if (r.rule !== 'with analyzer') return '';
    return '<p class="note" style="margin:4px 0 0" data-lookup-rule="' + L.code + '">By default ' + esc(L.name) + ' uses the new lookup where ' +
      'its word analyzer is installed. ' + (r['default'] === 'new'
        ? 'It is installed on this computer.'
        : 'It is not installed on this computer: <a style="color:var(--link,var(--accent))" href="/settings/analysis/">Settings → Linguistic analysis</a> installs it.') +
      ' The choice above, once made, wins either way.</p>';
  }
  function sizeLabel(r) {
    // a translator's size names it (the review's fault 22: "translation model 60 MB · translation model 539 MB")
    if (r.kind === 'model' && r.provider) return r.name + (r.shared ? ', one download for every pair' : '');
    if (r.kind === 'sounds' || r.kind === 'own') return (r.name || '').split(' \u00b7 ').pop();             // its list's name (KaamelDict)
    var what = {dict: 'dictionary', components: 'character components', corpus: 'sentences', model: 'translation model',
                words: 'word models', freq: 'frequency list'}[r.kind] || String(r.name || r.kind).toLowerCase();
    // a variety's row is named "… · Egyptian Arabic": its size says whose it is
    var v = / · (.+)$/.exec(r.name || '');
    return v && (r.kind === 'dict' || r.kind === 'corpus') ? what + ', ' + v[1] : what;
  }
  function oneLine(L) {
    var rows = rowsOf(L), c = counts(rows), bits = [];
    var running = rows.filter(function (r) { return r.job && r.job.running; })[0];
    var failed = rows.filter(function (r) { return r.job && r.job.error && !r.have; })[0];
    var st = running ? pill('run', '↓', 'Downloading') : failed ? pill('bad', '!', 'Stopped')
      : c.have === c.all ? pill('ok', '✓', 'Everything') : c.have ? pill('part', '◐', 'Partly: ' + c.have + ' of ' + c.all)
      : pill('not', '○', 'Nothing yet');
    if (failed) bits.push(esc(failed.name.toLowerCase()) + ': ' + esc(failed.job.error));
    else rows.forEach(function (r) {
      // EVERY SIZE SAYS WHAT IT IS (finding 15): the frequency list's and the word models' were bare numbers, and
      // two dialects' sentences read "sentences 36 MB · sentences 36 MB": each is named by its variety
      var p = size(r.kind, r.key);
      if (!r.have && !r.na && !r.beside && r.kind !== 'head' && p.measured && p.download != null)
        bits.push('<span class="nw">' + esc(sizeLabel(r)) + ' ' + MB(p.download) + '</span>');
    });
    return '<div class="orow" data-other="' + L.code + '"><div class="on1">' + esc(L.name) +
      '<span class="nat" lang="' + L.code + '"' + dirOf(L.code) + '>' + esc(L.native) + '</span></div>' +
      '<div class="sum">' + st + (bits.length ? ' &nbsp;' + bits.join(' · ') : '') + '</div>' +
      '<button class="plain" type="button" data-open="' + L.code + '">Open</button></div>';
  }

  /* ---- what every language shares */
  function shared() {
    var s = S.syn, cj = S.packs.cjkvi || {}, lic = S.credits;
    // one row per translator whose engine has files of its own (lib/translators.py engines)
    var engRow = (S.engines || []).map(function (e) {
      var c = lic['engine:' + e.provider] || {who: esc(e.source || ''), licence: esc(e.licence || '')};
      return '<div class="it" data-engine="' + esc(e.provider) + '"><div class="it-main"><div class="it-head"><span class="it-name">' +
        'The translation engine' + ((S.engines || []).length > 1 ? ' · ' + esc(e.name) : '') + '</span>' +
        (e.have ? pill('ok', '✓', 'Installed') : pill('not', '○', 'Comes with the first model')) +
        '</div><div class="it-for">What runs its translation models, inside the reader. Fetched with the first model.</div>' +
        '<div class="it-facts">version ' + esc(e.version) + (e.have ? ' · ' + MB(e.size) : ' · about 5\u00a0MB') + '</div>' +
        '<div class="it-lic">' + c.who + ' · ' + c.licence + '</div></div><span></span><div class="it-act"></div></div>';
    }).join('');
    var syn = {kind: 'synonyms', key: '', name: 'English synonyms', lang: 'en', have: s.have,
               'for': 'Lets a machine’s reading be matched to the chunk even where it chose another word.',
               facts: s.have ? num(s.entries) + ' words · ' + MB(s.size) + ' · ' + built(s.built) +
                 (s.classes ? ' · with WordNet’s classes of words, the topics of Words' :
                  ' · without WordNet’s classes of words, which Words offers as topics: Rebuild adds them') : '',
               kept: s.size, credit: lic.synonyms, get: 'getsyn', drop: 'dropsyn', body: {}, ex: 'synonyms'};
    syn.job = job('synonyms', '');
    var ids = {kind: 'components', key: 'cjkvi', name: 'Character components · ' + (cj.name || 'CJKVI-IDS'),
               lang: 'ja', have: cj.have, anchor: true,
               'for': 'For Japanese and Chinese, where the preferred pack has no entry for a character.',
               facts: cj.have ? num(cj.entries) + ' characters · ' + MB(cj.size) + ' · ' + built(cj.built) : '',
               kept: cj.size, credit: lic['components:cjkvi'], get: 'getdecomposition', drop: 'dropdecomposition',
               body: {source: 'cjkvi'}, ex: 'parts'};
    ids.job = job('components', 'cjkvi');
    // THE SENTENCE MODEL (a0.8.5): its own door in Settings gets and removes it; here, one line that points there
    var sm = S.sentmodel || {}, smc = lic.sentmodel || {who: '', licence: ''};
    var smRow = sm.page ? '<div class="it" data-sentmodel><div class="it-main"><div class="it-head"><span class="it-name">' +
      'The sentence model · LaBSE</span>' +
      (sm.have ? pill('ok', '✓', 'Installed') : pill('not', '○', 'Not yet')) +
      '</div><div class="it-for">Checks that the two sides of a pair of Words sentences say the same thing. ' +
      'On a computer only: gotten and removed under Settings → Sentence model.</div>' +
      '<div class="it-lic">' + smc.who + ' · ' + smc.licence + '</div></div><span></span>' +
      '<div class="it-act"><a class="plain" href="' + esc(sm.page) + '">Open</a></div></div>' : '';
    return '<h2 class="part">Shared by every language</h2><section class="shared">' + engRow + row(syn) + row(ids) + smRow + '</section>';
  }

  /* ---- the whole page */
  var ROWS = {};            // "kind:key" -> the row as last drawn, for the buttons
  var anchorRow = null;     // which row #character-components names
  function mine(L) { return L.books + L.videos > 0; }
  var draw = Parseh.unpressed(root, function () {
    if (document.activeElement && document.activeElement.tagName === 'SELECT' && root.contains(document.activeElement)) {
      setTimeout(draw, 700);    // a picker being chosen from is not redrawn under the hand
      return;
    }
    ROWS = {};
    var yours = S.languages.filter(mine).sort(function (a, b) { return (b.books + b.videos) - (a.books + a.videos); });
    var others = S.languages.filter(function (L) { return !mine(L); });
    var out = '';
    if (yours.length) {
      out += '<h2 class="part">Your languages <span class="aside">— the ones on your shelf, first</span></h2>';
      out += yours.map(function (L) { return card(L, false); }).join('');
    }
    out += '<h2 class="part">' + (yours.length ? 'Other languages <span class="aside">— nothing on your shelf yet</span>'
                                             : 'Every language <span class="aside">— nothing on your shelf yet</span>') + '</h2>';
    var list = others.filter(function (L) { return !opened[L.code]; });
    if (list.length) out += '<div class="others">' + list.map(oneLine).join('') + '</div>';
    out += others.filter(function (L) { return opened[L.code]; }).map(function (L) { return card(L, true); }).join('');
    out += shared();
    // the keyboard stays on its control (its first data-… attribute names it) while the page draws itself again
    var at = root.contains(document.activeElement) && document.activeElement;
    var tag = at && Array.prototype.filter.call(at.attributes, function (x) { return x.name.indexOf('data-') === 0; })[0];
    root.innerHTML = out;
    var back = tag && root.querySelector('[' + tag.name + '="' + CSS.escape(tag.value) + '"]');
    if (back) back.focus({preventScroll: true});
    S.languages.forEach(function (L) { rowsOf(L).forEach(function (r) { ROWS[r.kind + ':' + r.key] = r; }); });
    ROWS['synonyms:'] = {kind: 'synonyms', key: '', name: 'the synonym table', get: 'getsyn', drop: 'dropsyn', body: {},
                         kept: S.syn.size, have: S.syn.have};
    ROWS['components:cjkvi'] = {kind: 'components', key: 'cjkvi', name: 'the CJKVI-IDS component pack',
                                get: 'getdecomposition', drop: 'dropdecomposition', body: {source: 'cjkvi'},
                                kept: (S.packs.cjkvi || {}).size, have: (S.packs.cjkvi || {}).have};
    drawBand();
  });
  function drawBand() {
    var who;
    if (S.where === 'self') who = 'You are on <b>the computer Parseh runs on</b>. Another device that has been let in may get ' +
      'and remove these too; it may not change the Network settings.';
    else who = 'You are on <b>' + esc(S.device || 'another device') + '</b>, ' +
      (S.where === 'vpn' ? 'on a VPN' : 'let in over the Wi-Fi') + '. ' +
      (may('reading.get') && may('reading.remove') ? 'You may get and remove anything on this page: none of it changes ' +
        'who may reach Parseh, what it exposes, or what it runs.' : 'This page is changed on the computer Parseh runs on.');
    band.innerHTML = '<div><div class="n">' + (MB(S.kept) || '0 MB') + '</div><div class="l">kept for reading help</div></div>' +
      (S.free != null ? '<div><div class="n">' + MB(S.free) + '</div><div class="l">free on this computer</div></div>' : '<div></div>') +
      '<div class="who">' + who + '</div>';
  }

  /* ---- asking the server */
  function post(what, body) {
    return fetch('/lookup/api/' + what, {method: 'POST', headers: {'Content-Type': 'application/json'},
                                         body: JSON.stringify(body || {})})
      .then(function (r) { return r.json().then(function (j) { j.status = r.status; return j; }); });
  }
  function busy() {
    var any = false;
    Object.keys(S.jobs || {}).forEach(function (k) {
      Object.keys(S.jobs[k]).forEach(function (key) { var j = S.jobs[k][key]; if (j.running || j.waiting) any = true; });
    });
    Object.keys(S.queues || {}).forEach(function (k) { if (S.queues[k].running) any = true; });
    return any;
  }
  function refresh() {
    return post('status', {}).then(function (j) {
      if (!j || !j.ok) return;
      var was = busy();
      S = j;
      // a download ended (a translator got, perhaps): every page asks again who translates
      if (was && !busy()) forget(null);
      draw();
      if (busy() || was) schedule(busy() ? 1000 : 0);
      if (was && !busy() && window.ParsehActivity) ParsehActivity.poke(200);
    }).catch(function () {});
  }
  function schedule(ms) {
    clearTimeout(polling);
    if (ms) polling = setTimeout(refresh, ms);
  }
  function kick() {
    if (window.ParsehActivity) ParsehActivity.poke(200);
    refresh().then(function () { schedule(1000); });
  }

  /* ---- the buttons */
  function start(r) {
    delete asking[r.kind + ':' + r.key];
    return post(r.get, r.body).then(function (j) {
      if (!j.ok) { asking[r.kind + ':' + r.key] = {kind: 'bad', said: j.error || 'That was refused.'}; draw(); return; }
      kick();
    });
  }
  function getRow(id) {
    var r = ROWS[id];
    if (!r) return;
    var p = size(r.kind, r.key);
    if (r.kind === 'corpus') {
      asking[id] = {kind: 'wait', said: 'Asking how big it is…'};
      draw();
      return post('plan', {kind: r.kind, key: r.key}).then(function (j) {
        if (!j.ok) { asking[id] = {kind: 'bad', said: j.error || 'Parseh could not find out.'}; draw(); return; }
        var leave = {};
        (j.collections || []).forEach(function (x) { if (!x.ticked) leave[x.key] = true; });
        asking[id] = {kind: 'corpus', plan: j, leave: leave};
        draw();
      }).catch(function () { asking[id] = {kind: 'bad', said: 'The server did not answer.'}; draw(); });
    }
    if (p.measured && p.download != null) {
      // the size was on the row already: pressing is the answer.  The
      // server still checks the room and refuses in words
      return start(r);
    }
    asking[id] = {kind: 'wait', said: 'Asking how big it is…'};
    draw();
    post('plan', {kind: r.kind, key: r.key}).then(function (j) {
      if (!j.ok) { asking[id] = {kind: 'bad', said: j.error || 'Parseh could not find out.'}; draw(); return; }
      var said;
      if (j.download != null) {
        said = 'It is a <b>' + MB(Math.max(0, j.download - (j.have || 0))) + '</b> download' +
          (j.have ? ' still to come (' + MB(j.have) + ' is here already)' : '') +
          (j.kept != null ? ', kept as about ' + MB(j.kept) : '') + '; ' + MB(j.free) + ' free on this computer. Get it?';
      } else {
        said = 'The source does not say how big it is. ' + MB(j.free) + ' free on this computer. Get it anyway?';
      }
      asking[id] = j.room ? {kind: 'get', room: true, said: esc(j.room)} : {kind: 'get', said: said};
      draw();
    }).catch(function () { asking[id] = {kind: 'bad', said: 'The server did not answer.'}; draw(); });
  }
  function packsUsing(id) {
    var used = ((S && S.pack_uses) || {})[id] || [];
    if (!used.length) return '';
    var names = used.length < 3 ? used.join(' and ') : used.slice(0, -1).join(', ') + ' and ' + used[used.length - 1];
    return ' The practice pack' + (used.length > 1 ? 's' : '') + ' of ' + esc(names) + (used.length > 1 ? ' are' : ' is') +
      ' built with it; ' + (used.length > 1 ? 'their' : 'its') + ' next build gets it again.';
  }
  function removeRow(id) {
    var r = ROWS[id];
    if (!r) return;
    var p = size(r.kind, r.key), what = r.kind === 'dict' ? 'the ' + nameOf(r.key) + ' dictionary'
      : r.kind === 'corpus' ? 'the ' + r.pair + ' sentences'
      : r.kind === 'model' && r.shared ? r.name
      : r.kind === 'model' && r.provider ? 'the ' + r.pair + ' model of ' + r.name
      : r.kind === 'model' ? 'the ' + r.pair + ' model' : r.name;
    // the program that runs a translator stays when its model goes: getting it back is the model alone
    var again = p.download != null ? p.download - (r.kind === 'model' ? p.program || 0 : 0) : null;
    var back = again != null && p.measured ? 'getting it back is a ' + MB(again) + ' download'
      : 'getting it back means downloading it again';
    // THE TRANSLATOR IN USE: who reads the pair after it, or that nothing does (the review's fault 27)
    var next = '';
    if (r.kind === 'model' && r.provider && r.inUse) {
      var L = langOf(r.code), other = (L ? translatorRows(L, r.gloss, r.pair) : []).filter(function (x) {
        return x.have && x.provider !== r.provider; })[0];
      next = other ? ' ' + esc(other.name) + ' reads ' + esc(r.pair) + ' after it.'
        : ' After it ' + esc(r.pair) + ' has no machine’s reading until a translator is got again.';
    }
    // A SHARED TRANSLATOR is one download for every pair: said before it is removed, since it goes for them all
    var all = r.kind === 'model' && r.shared ? ' It is one download for every pair it translates: removing it here removes it for every pair.' : '';
    // WHICH PRACTICE PACKS ARE BUILT WITH IT (a0.8.4, the Words alignment brief's A5): English's material of a pair
    // without English; their next build gets it again
    var packs = (r.kind === 'corpus' || r.kind === 'dict') ? packsUsing(r.kind + ':' + r.key) : '';
    asking[id] = {kind: 'remove', said: 'Remove ' + esc(what) + '?' + all + next + ' It frees ' + (MB(r.kept) || 'a little room') + '; ' + back + '.' + packs};
    draw();
  }
  /* ---- the choice of a translator for a direction (POST /mt/api/prefer), and every page told to ask again who
     translates it (lib/mt.js ParsehMT.forget: this page's answer, and every other page's open in this browser) */
  function forget(r) {
    if (!window.ParsehMT) return;
    if (r && r.code && !r.shared) ParsehMT.forget(r.code, r.gloss); else ParsehMT.forget();
  }
  function prefer(id) {
    var r = ROWS[id];
    if (!r) return;
    fetch('/mt/api/prefer', {method: 'POST', headers: {'Content-Type': 'application/json'},
                             body: JSON.stringify({from: r.code, to: r.gloss, provider: r.provider})})
      .then(function (x) { return x.json(); })
      .then(function (j) {
        if (!j.ok) { asking[id] = {kind: 'bad', said: j.error || 'That was refused.'}; draw(); return; }
        forget(r);
        refresh();
      }, function () { asking[id] = {kind: 'bad', said: 'The server did not answer.'}; draw(); });
  }
  function getAll(code) {
    var L = langOf(code), g = gloss[code] || L.gloss, id = 'all:' + code;
    asking[id] = {kind: 'wait', said: 'Working out what it costs…'};
    draw();
    post('plan', {all: code, gloss: g}).then(function (j) {
      if (!j.ok) { asking[id] = {kind: 'bad', said: j.error || 'Parseh could not find out.'}; draw(); return; }
      var names = j.steps.map(function (s) { return s.named; });
      var said = 'Getting everything for ' + esc(L.name) + ': ' + esc(names.join(', ')) + ', one after another. ' +
        (j.download ? (j.at_least ? 'At least ' : '') + '<b>' + MB(j.download) + '</b> to download' +
          (j.kept ? ', about ' + MB(j.kept) + ' kept' : '') : 'Parseh says each one’s size as it starts') +
        '; ' + MB(j.free) + ' free on this computer.';
      asking[id] = j.room ? {kind: 'all', room: true, said: esc(j.room)} : {kind: 'all', said: said, gloss: g};
      draw();
    }).catch(function () { asking[id] = {kind: 'bad', said: 'The server did not answer.'}; draw(); });
  }
  root.addEventListener('change', function (e) {
    var tick = e.target.closest('[data-rh-coll]');
    if (tick) {
      var row = tick.closest('[data-row]'), rid = row && row.getAttribute('data-row'), q = rid && asking[rid];
      if (!q || q.kind !== 'corpus') return;
      q.leave[tick.getAttribute('data-rh-coll')] = !tick.checked;
      var dl = corpusDl(q);
      row.querySelectorAll('[data-rh-dl], [data-rh-go]').forEach(function (x) { x.textContent = MB(dl); });
      return;
    }
    var lk = e.target.closest('[data-lookup]');
    if (lk) {
      var ch = {};
      ch['dict_lookup:' + lk.getAttribute('data-lookup')] = {v: lk.value, at: Date.now() / 1000};
      fetch('/__prefs', {method: 'POST', headers: {'Content-Type': 'application/json'},
                         body: JSON.stringify({settings: ch, by: 'settings'})})
        .then(function () { return refresh(); }).catch(function () {});
      return;
    }
    var sel = e.target.closest('[data-gloss]');
    if (!sel) return;
    gloss[sel.getAttribute('data-gloss')] = sel.value;
    sel.blur();
    draw();
  });
  root.addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b || b.disabled) return;
    var id;
    if ((id = b.getAttribute('data-open'))) { opened[id] = true; draw(); return; }
    if ((id = b.getAttribute('data-close'))) { delete opened[id]; draw(); return; }
    if ((id = b.getAttribute('data-get'))) { b.disabled = true; getRow(id); return; }
    if ((id = b.getAttribute('data-cut'))) {
      b.disabled = true;
      start({kind: 'corpus', key: ROWS[id].key, get: 'getcut', body: ROWS[id].body});
      return;
    }
    if ((id = b.getAttribute('data-remove'))) { removeRow(id); return; }
    if ((id = b.getAttribute('data-prefer'))) { b.disabled = true; prefer(id); return; }
    if ((id = b.getAttribute('data-all'))) { getAll(id); return; }
    if ((id = b.getAttribute('data-cancel'))) { delete asking[id]; draw(); return; }
    if ((id = b.getAttribute('data-stop'))) {
      var r = ROWS[id] || {kind: id.split(':')[0], key: id.split(':').slice(1).join(':')};
      b.disabled = true;
      post('stop', {kind: r.stopKind || r.kind, key: r.jobKey || r.key}).then(kick);
      return;
    }
    if ((id = b.getAttribute('data-stopall'))) { b.disabled = true; post('stop', {all: id}).then(kick); return; }
    if ((id = b.getAttribute('data-yes'))) {
      var q = asking[id];
      b.disabled = true;
      if (id.indexOf('all:') === 0) {
        var code = id.slice(4);
        delete asking[id];
        post('getall', {code: code, gloss: q.gloss}).then(function (j) {
          if (!j.ok) { asking[id] = {kind: 'bad', said: j.error || 'That was refused.'}; draw(); return; }
          kick();
        });
        return;
      }
      var r2 = ROWS[id];
      if (q && q.kind === 'corpus') {
        delete asking[id];
        post(r2.get, Object.assign({}, r2.body, {leave: leaveOf(q)})).then(function (j) {
          if (!j.ok) { asking[id] = {kind: 'bad', said: j.error || 'That was refused.'}; draw(); return; }
          kick();
        });
        return;
      }
      if (q && q.kind === 'remove') {
        delete asking[id];
        post(r2.drop, r2.body).then(function (j) {
          if (!j.ok) { asking[id] = {kind: 'bad', said: j.error || 'That was refused.'}; draw(); return; }
          if (r2.kind === 'model') forget(r2);
          refresh();
        });
        return;
      }
      start(r2);
    }
  });
  document.addEventListener('visibilitychange', function () { if (!document.hidden) refresh(); });

  /* THE CHARACTER COMPONENTS, FROM THE KANJI AND HANZI DIALOG.  Its setup
     links name the language (#character-components-ja, -zh).  The old
     address's fragment, /lookup/#character-components -- baked into readers
     built before the move, and kept by serve.py's redirect -- names none:
     it lands on whichever of Japanese and Chinese is on the shelf, or on
     Japanese.  Either way that card is opened if it is one line, and the
     row scrolled to. */
  var asked = /^#character-components(?:-(ja|zh))?$/.exec(location.hash);
  if (asked) {
    var ja = langOf('ja') || {}, zh = langOf('zh') || {};
    var L = asked[1] ? langOf(asked[1]) || ja : (ja.books + ja.videos) ? ja : (zh.books + zh.videos) ? zh : ja;
    if (L.code) { anchorRow = 'components:' + L.pack; if (!mine(L)) opened[L.code] = true; }
  }
  /* THE PAIR'S TRANSLATORS, FROM A READER (a0.8.4): #translators-<language>-<gloss> -- the link a machine's reading
     that refused for memory draws (lib/mt.js failure).  That language's card opened if it is one line, glossed in
     that language, and its translators scrolled to. */
  var trAsked = /^#translators-([a-z]{2,3}(?:\.[a-z0-9_]{1,16})?)-([a-z]{2,3})$/.exec(location.hash);
  if (trAsked && langOf(trAsked[1])) {
    var TL = langOf(trAsked[1]);
    gloss[TL.code] = trAsked[2];
    if (!mine(TL)) opened[TL.code] = true;
  }
  /* A PAIR'S SENTENCES, FROM SETTINGS -> MODELS (a0.8.7): #sentences-<language>-<gloss> -- the link a pair's
     "not tested: no sentences people translated are here" draws.  That language's card opened if it is one line,
     glossed in that language (the pair's row is drawn for the gloss picked), and the row scrolled to; a variety's
     key (ar.egy) opens its language's card. */
  var seAsked = /^#sentences-([a-z]{2,3})(\.[a-z0-9_]{1,16})?-([a-z]{2,3})$/.exec(location.hash);
  if (seAsked && langOf(seAsked[1])) {
    var SL = langOf(seAsked[1]);
    gloss[SL.code] = seAsked[3];
    if (!mine(SL)) opened[SL.code] = true;
  }
  // A LANGUAGE'S CARD (#lang-fa, the Dictionary door's links): opened if it is one line
  var laAsked = /^#lang-([a-z]{2,3})$/.exec(location.hash);
  if (laAsked && langOf(laAsked[1]) && !mine(langOf(laAsked[1]))) opened[laAsked[1]] = true;
  draw();
  if (location.hash) {
    var at = anchorRow ? root.querySelector('[data-row="' + anchorRow + '"]')
                       : document.getElementById(location.hash.slice(1));
    if (at) at.scrollIntoView();
  }
  if (busy()) schedule(1000);
})();
""".replace("/*ROW_JS*/", ROW_JS)
