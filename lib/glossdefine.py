#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT THE LANGUAGE'S OWN DICTIONARY SAYS, BROUGHT INTO THE LEARNER'S LANGUAGE (docs/glossing.md "The definition").

    d = glossdefine.define(code, gloss, [lemma, ...])            # {lemma: Defined}, each text translated once and kept
    c = glossdefine.candidates(code, gloss, lemma, d[lemma], translations, have)   # the chooser's candidates

A word the bilingual dictionary lacks, or whose meaning here it lacks, is often explained in the language's own
dictionary, in the language itself.  The definition serves twice:

    THE MEANING   its short pieces ("به آرامی و آهستگی", "برکناری") translated are the word's meanings; the word
                  translated alone is one where the definition, or a second translator, bears it out (a word alone is
                  translated badly: عزل "the Departure of Iran")
    THE MATCH     a word of the sentence's translation that the translated definition names, or that the word
                  translated alone says, is this word's: "Behind the scenes before the taping" holds پشت‌صحنه

Every text goes through the translators installed on this computer (lib/glosstranslate.py keeps each answer beside the
lexicon, so a word is translated once); with none, this says nothing and the glossing goes on as before.  A source
whose licence forbids derivatives is never read here: owndict.entries leaves it out by itself.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import languages                                                # noqa: E402

ON = True
SENSES_MOST = 4         # the senses of a word read, in the dictionary's order
SHORT_MOST = 3          # the short pieces translated for one word
SHORT_WORDS = 4         # a piece of a definition this short is a meaning, a longer one an explanation
HEAD_WORDS = 2          # the naming words at a definition's start that may be the word itself (its genus)
WHOLE_MOST = 160        # characters of a definition translated whole
SAID_WORDS = 4          # a meaning in the learner's language is no longer than this
TRUST = 7               # below every source that gives the learner's word itself (glosslexicon.TRUST)
_UNSPACED = {"zh": 8, "ja": 10}     # languages without spaces: the same bound in characters
# a definition that numbers its own senses in one line: "1. ... 2. ...", "۱- ... ۲- ..."
_NUMBER = re.compile(r"(?:(?<=\s)|^)[\(\[]?[0-9۰-۹٠-٩]{1,2}\s*[.)\-–:،](?=\s|[^\W\d_])")
_SEPARATORS = re.compile(r"[.;:,،؛;。；、，।|]+|\s[–—-]\s")
_ARTICLE = {"en": r"(?:the|an?)\s+", "it": r"(?:il|lo|la|i|gli|le|un|uno|una)\s+|l['’]", "fr": r"(?:le|la|les|une?|des)\s+|l['’]",
            "es": r"(?:el|la|los|las|una?|unos|unas)\s+", "de": r"(?:der|die|das|ein|eine)\s+",
            "ca": r"(?:el|la|els|les|una?|uns|unes)\s+|l['’]"}
# what a translator writes for a bare word when it makes a sentence of it: no meaning of the word
_SENTENCE = {"en": re.compile(r"^(?:i|he|she|it|we|you|they|there|this|that|let|don['’]t|do not|get|what|who)\b"
                              r"|['’](?:s|re|m|ve|ll|d)\b(?=\s)|\b(?:is|are|was|were|has|have|had)\b", re.I)}
# the words of a definition that name nothing of it ("something that is ...", "a kind of ...", "a word for")
_GENERAL = {"en": frozenset(
    "something someone somebody anything thing things person people kind type sort form way manner part piece one ones "
    "make makes made making do does done doing get gets got go goes going take takes taken give gives given put use "
    "used using word words term name named called means meaning said say says example etc other others another each "
    "every certain various especially usually often very more most less also such like same place time state act "
    "action condition related belonging according order set group several two first second".split())}


def definitions(code, text):
    """The word's definitions in its own language, the dictionary's order, a numbered line cut into its senses ->
    [(entry, n, definition)]."""
    import owndict
    L = languages.get_or_default(code)
    try:
        if not owndict.available(L.code):
            return []
        got = owndict.entries(L.code, text, via_forms=False)
    except Exception:                   # noqa: BLE001  a dictionary that does not open says nothing
        return []
    out = []
    for e in got:
        for s in e.get("senses") or ():
            whole = (s.get("definition") or "").strip()
            parts = [p.strip() for p in _NUMBER.split(whole)] if len(_NUMBER.findall(whole)) > 1 else [whole]
            for p in parts:
                if p and len(re.findall(r"[^\W\d_]", p)) > 1:
                    out.append((e, s.get("n", 0), p))
                if len(out) >= SENSES_MOST:
                    return out
    return out


def _short(code, definition):
    """The short pieces of a definition, each a meaning of its own."""
    import glossline
    base = code.split(".")[0]
    out = []
    for p in _SEPARATORS.split(glossline._strip_notes(definition)):
        p = p.strip(" \t\"'“”«»()[]!?؟").strip()
        if not p or any(ch.isdigit() for ch in p):
            continue
        if (len(p) <= _UNSPACED[base]) if base in _UNSPACED else (len(p.split()) <= SHORT_WORDS):
            out.append(p)
    return out


def _plain(gloss, text):
    """A translator's answer for a word or a short piece, as a meaning: no stop, no article, no capital of a
    sentence's first word; '' where it is a sentence or too long."""
    t = re.sub(r"\s+", " ", (text or "").strip()).strip(" .!?;:,…\"'“”«»()[]").strip()
    sentence = _SENTENCE.get(gloss)
    if not t or (sentence is not None and sentence.search(t)):
        return ""
    art = _ARTICLE.get(gloss)
    if art:
        t = re.sub(r"^(?:%s)" % art, "", t, flags=re.I).strip()
    words = t.split()
    if not words or len(words) > SAID_WORDS or not any(ch.isalpha() for ch in t):
        return ""
    if gloss != "de" and not words[0].isupper():
        t = t[:1].lower() + t[1:]
        if gloss == "en" and len(words) > 1 and all(w[:1].isupper() for w in words[1:] if len(w) > 3):
            t = t.lower()               # "Behind the Scenes": a title's capitals
    return t


def define(code, gloss, lemmas, have=(), shown=None):
    """-> {lemma: {"alone": {provider: meaning}, "short": [{"text", "of", "entry", "n", "by"}], "whole": [{"text",
    "of", "entry", "n", "by"}]}}, a lemma with nothing left out.

    In two steps, as a translation takes its time: every word alone; then the definitions of the words no source gave
    a meaning (`lemmas` not in `have`), and, of those that have one, only where the sentence's translation shows the
    word alone (`shown(text)`) and its definition must bear it out (candidates)."""
    import glosstranslate
    if not ON:
        return {}
    here = [p["id"] for p in glosstranslate.server_providers(code, gloss) if p["have"]]
    lemmas = [x for x in dict.fromkeys(lemmas) if x and any(ch.isalpha() for ch in x)]
    if not here or not lemmas:
        return {}
    said = {pid: {} for pid in here}

    def ask(texts):
        texts = [t for t in dict.fromkeys(texts) if t not in said[here[0]]]
        for pid in here if texts else ():
            try:
                said[pid].update(zip(texts, glosstranslate.translate(code, gloss, texts, provider=pid)))
            except Exception:           # noqa: BLE001  a translator that fails says nothing
                said[pid].update(dict.fromkeys(texts, ""))
    ask(lemmas)
    out, plans, more = {}, {}, []
    for w in lemmas:
        d = out[w] = {"alone": {}, "short": [], "whole": []}
        for pid in here:
            t = _plain(gloss, said[pid].get(w))
            if t:
                d["alone"][pid] = t
        known = w in have
        if known and not (shown and any(shown(t) for t in d["alone"].values())):
            continue
        ds, short, seen = definitions(code, w), [], {w}
        for e, n, x in ds if not known else ():
            for p in _short(code, x):
                if p not in seen and len(short) < SHORT_MOST:
                    seen.add(p)
                    short.append((e, n, p))
        # a definition that is one short piece is translated once, as the piece
        whole = [(e, n, x[:WHOLE_MOST]) for e, n, x in ds[:1 if known or short else 2]]
        plans[w] = (short, whole)
        more += [p for _e, _n, p in short] + [x for _e, _n, x in whole]
    ask(more)
    for w, (short, whole) in plans.items():
        d = out[w]
        for pid in here:
            for e, n, p in short:
                t = _plain(gloss, said[pid].get(p))
                if t:
                    d["short"].append({"text": t, "of": p, "entry": e, "n": n, "by": pid})
            for e, n, p in whole:
                t = (said[pid].get(p) or "").strip()
                if t:
                    d["whole"].append({"text": t, "of": p, "entry": e, "n": n, "by": pid})
    return {w: d for w, d in out.items() if d["alone"] or d["short"] or d["whole"]}


def explanation(defined):
    """The first definition in the learner's language, for the word's own line on the page, or ''."""
    return ((defined or {}).get("whole") or [{}])[0].get("text") or ""


def _named(gloss, text):
    """A definition's words that name something, folded."""
    import glossing
    return [x for x in glossing._content(gloss, text) if x not in _GENERAL.get(gloss, ()) and len(x) > 2]


def _base_verb(gloss, word, said=False):
    """The verb `word` is, in its base form (combined -> combine), or '' where it is another word first of all (word,
    quiet); `said`: the translator marked it a verb itself ("to quiet")."""
    import glossagree
    import lookup
    try:
        pos = [p for p, _n in lookup.pos_weights(gloss, word)]
        if gloss == "en" and word.endswith(("ed", "ing")):
            for b in glossagree._en_lemmas(word):
                if b != word and "verb" in lookup.pos_of(gloss, b):
                    return b
    except Exception:                   # noqa: BLE001  no dictionary of the learner's: only what the translator marked
        return word if said else ""
    return word if (said and "verb" in pos) or pos[:1] == ["verb"] or (said and not pos) else ""


def as_verb(gloss, text):
    """A verb's meaning in its dictionary form ("to combine"), '' where the text is no verb ("presentation")."""
    import glossverbphrase
    r = glossverbphrase.rule(gloss) or {}
    marks = r.get("mark") or ()
    if marks:
        mark = next((m for m in marks if text.casefold().startswith(m + " ")), "")
        first, *rest = text[len(mark):].split() or [""]
        base = _base_verb(gloss, first, bool(mark))
        return " ".join([mark or marks[0], base] + rest) if base else ""
    if r.get("ends"):
        ws = text.split()
        return text if re.search(r["ends"], ws[-1 if r.get("verb") == "last" else 0]) else ""
    return text


def candidates(code, gloss, lemma, defined, translations, have, taken=(), verb=None, several=False):
    """The meanings the definition gives the word here, best first -> [{"text", "why", "ref", "entry", "n"}].

    `translations`: the sentence's translations as lists of folded words; `have`: the meanings the other sources gave;
    `taken`: the translation's words other units of the sentence say (folded); `verb`: whether the word is a verb here
    (None: not known); `several`: it is written as several words, each with a meaning of its own, so a definition alone
    does not put them aside (yemek vermek, "inviting guests to dinner", for "gave a warm meal").  With meanings of its own the word takes only what a translation shows and its definition or a
    second translator bears out (a translator that misreads a word misreads it in the sentence too: کرگدن, rhinoceros,
    "raven"); with none, what a translation shows first, then what two translators
    say alike, then a definition's short piece, then the word alone where its definition names it."""
    import glossing
    if not defined:
        return []
    words = lambda t: glossing._content(gloss, t)               # noqa: E731
    same = lambda a, b: glossing._same(gloss, a, b)             # noqa: E731
    have_words = [x for h in have for x in words(h)]

    def known(t):
        ws = words(t)
        return bool(ws) and all(any(same(a, b) for b in have_words) for a in ws)

    def shown(t):
        # the very phrase, its small words too: "in a way" is not in "a one way street"
        ws = re.findall(r"[^\W_]+(?:['’][^\W_]+)?", re.sub(r"^to ", "", t.casefold()) if gloss == "en" else t.casefold())
        return bool(words(t)) and any(all(a == b or same(a, b) for a, b in zip(ws, tw[k:k + len(ws)]))
                                      for tw in translations for k in range(len(tw) - len(ws) + 1))
    entry = lambda x: ((x.get("entry") or {}).get("id") or "", x.get("n", 0))      # noqa: E731
    told = [x for w in defined["whole"] for x in _named(gloss, w["text"])] + \
           [x for s in defined["short"] for x in _named(gloss, s["text"])]
    first = (defined["whole"] or defined["short"] or [{}])[0]
    rows = []                           # (rank, text, why, ref, entry)
    for pid, t in defined["alone"].items():
        ws = words(t)
        if not ws:
            continue
        others = [words(o) for p, o in defined["alone"].items() if p != pid]
        agree = any(len(o) == len(ws) and all(any(same(a, b) for b in o) for a in ws) for o in others)
        borne = any(same(a, b) for a in ws for b in told)
        rank = 0 if shown(t) and (agree or borne or not have) else 2 if agree and borne else 3 if agree else 5 if borne else None
        if rank is not None:
            rows.append((rank, t, {0: "translation", 5: "definition"}.get(rank, "translators"), "alone:%s" % pid,
                         entry(first)))
    for s in defined["short"]:
        if not words(s["text"]):
            continue
        twice = any(o is not s and o["by"] != s["by"] and o["of"] == s["of"] and words(o["text"]) == words(s["text"])
                    for o in defined["short"])
        rows.append((1 if shown(s["text"]) else 3 if twice else 4, s["text"],
                     "definition", "own:%s:%s" % entry(s), entry(s)))
    # a word of the translation that the definition's HEAD names (کرانه "land beside the sea or a river": land, never
    # river, which it goes on to explain with), and no other word of the sentence says
    head = [x for w in defined["whole"] for x in _named(gloss, re.split(r"[,;:.(]", w["text"])[0])[:HEAD_WORDS]]
    if not have and not any(r[0] <= 3 for r in rows):
        for tw in translations:
            for x in dict.fromkeys(tw):
                if x in taken or x in glossing._stop(gloss) or x in _GENERAL.get(gloss, ()) or len(x) < 4:
                    continue
                if any(same(x, b) for b in head):
                    rows.append((1, x, "definition", "named:%s:%s" % entry(first), entry(first)))
    out, seen = [], set()
    for rank, t, why, ref, e in sorted(rows, key=lambda r: r[0]):
        if verb:
            t = as_verb(gloss, t)
        elif verb is False and gloss == "en" and t.startswith("to "):
            t = ""
        if not t:
            continue
        k = t.casefold()
        if k in seen or known(t) or (have and rank > 1) or (several and rank > 3):
            continue
        seen.add(k)
        out.append({"text": t, "why": why, "ref": ref, "entry": e[0], "n": e[1], "rank": rank})
    return out[:4]
