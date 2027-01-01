# SPDX-License-Identifier: GPL-3.0-or-later
"""A VERB PHRASE IN ITS CITATION FORM (a0.8.7; the owner, 2026-12-26: "The Dictionary's two-word verb phrases are
still wrong after integration and can we fix that?").

A text given to the glosser as a whole sentence that is only a verb in its citation form with its words (a
dictionary's item: شکایت کردن, teveccüh etmek, aimer la vie, to lay a foundation) is often answered by a translator
with a sentence it invents ("They complained."), or with half of it.  It is glossed as ONE verb phrase where a source
knows it, and marked as doubtful where none does:

    gloss_item(code, gloss, text, word_of, ask) -> (line, {"verb", "way", "by"}) or None
  1. "entry": the phrase is itself a verb headword of the installed dictionary or of the pair's written file: its
     first meaning;
  2. "translators": two translators, each asked for the phrase inside its language's carrier («برای {}», for), both
     answer with a citation-form verb phrase of the GLOSS language (the same test, the gloss language's data) that
     names one of the item's words, and agree: the same verb, half of their content words or more shared;
     None: the line stays as it was made (putting it together from its words' meanings was measured, and was worse).

    unknown(code, gloss, text, word_of, translations) -> {"verb"} or None
  the same phrase where no entry has it and the sentence's own translations do not agree either: the chunk's doubt
  keeps it (doubt["phrase"]), the page marks it (lib/glossdoubt.py) and the review by an AI assistant reads it first
  (lib/glossreview.py).  A finite sentence with a subject is itself the sign of an invented one: it never counts.

ONE mechanism; the languages differ by data only, the row's "verb_phrase" in lib/languages.json:
  {"verb": "last" | "first", "mark": ["to"] (words that open the citation form: English), "same_as_finite": true
   (the infinitive is also a finite form, German spielen: only an analyzer's VerbForm=Inf lets it stand),
   "ends": a pattern the citation form's spelling ends in (Persian -دن / -تن: a headword نبود or باید is no
   infinitive), "carrier": the words around the item, "{}" its place, in which the language's infinitive is natural
   (the translators then answer "to build a mansion", not "They built a mansion"), "lead": a gloss language's words before its mark that an answer may begin with ("in order" to)}
A language without the key is unchanged and never marked.

VERB_PHRASE ships "on"; PARSEH_VERB_PHRASE=off turns the glossing off for a run (the mark stays).  docs/glossing.md,
"A verb phrase in its citation form"."""
import os
import re

import followfile

VERB_PHRASE = "on"
MAX_WORDS = 5           # an item of a dictionary entry: a verb and a few words around it, never a clause
_END = re.compile(r"[\s.!?؟。…]+$")
_INSIDE = re.compile(r"[,;:!?؟،؛()\[\]«»\"“”]")      # a clause mark inside: no item of one verb
_DIALOGUE = re.compile(r"^[-–—―]")      # a line of dialogue is somebody's sentence
_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)
_RULES = {}
_SMALL = {"to", "a", "an", "the", "of", "in", "on", "at", "for", "with", "by", "from", "up", "out", "off", "into",
          "one", "one's", "someone", "something", "oneself", "be", "do"}


_DANGLE = _SMALL - {"up", "out", "off", "in", "on", "one", "someone", "something", "oneself", "be", "do"}   # to give up is whole


def on():
    return (os.environ.get("PARSEH_VERB_PHRASE") or VERB_PHRASE) == "on"


def rule(code):
    """The row's "verb_phrase" data, or None (a language without it is unchanged)."""
    base = (code or "").split(".")[0]
    if base not in _RULES:
        try:
            import languages
            rows = languages.read_rows()[0]
            r = (rows.get(base) or {}).get("verb_phrase")
        except Exception:   # noqa: BLE001
            r = None
        _RULES[base] = r if isinstance(r, dict) and r.get("verb") in ("first", "last") else None
    return _RULES[base]


def carried(code, item):
    """The item inside its language's carrier, or the item itself where the language has none."""
    c = (rule(code) or {}).get("carrier")
    return c.replace("{}", item) if c and "{}" in c else item


def as_gloss(gloss, text):
    """A translator's answer as a gloss: its closing mark, a lead word before the mark ("in order" to) and a function
    word left dangling at its end ("To lay down the": a translator stopped short) taken off."""
    a = bare(text)
    r = rule(gloss) or {}
    for lead in r.get("lead") or ():
        if a.casefold().startswith(lead.casefold() + " "):
            a = a[len(lead) + 1:]
    toks = a.split()
    while len(toks) > 2 and toks[-1].casefold() in _DANGLE:
        toks.pop()
    return " ".join(toks)


def _lemma_of(gloss, word, form=False):
    """The verb of the gloss language a word is a form of (took: take), or "": the word itself where it is one, unless
    `form` (after a subject: they fell, fall) or a participle (going: go); else the one with the most meanings (came:
    come)."""
    try:
        import lookup
        if not lookup.available(gloss):
            return "be" if word == "be" else _base_by_form(gloss, word, form)
        got = [h["headword"] for h in lookup.headwords(gloss, word) if (h.get("pos") or "") == "verb"]
        of = [r[0] for r in lookup._conn(gloss).execute(
            "SELECT DISTINCT e.headword FROM form f JOIN entry e ON e.id = f.entry_id WHERE f.form = ? AND e.pos = 'verb' "
            "AND e.headword <> ?", (word, word))]
    except Exception:       # noqa: BLE001  no dictionary of the gloss language
        return ""
    form = form or word.endswith("ing") and bool(of)
    got = [h for h in dict.fromkeys(of + ([] if word.endswith("ing") and of else got) if form else got) if " " not in h]
    if word in got and not form:
        return word
    return max(got, key=lambda h: len((_verb_entry(gloss, h) or {}).get("senses") or ()), default="")


def subjectless(gloss, text):
    """A translator's sentence for an item that has no subject, without the one it made up: "He took a breath." and
    "I'm going to take a breath." are "to take a breath"; so are "Take a breath." and "Taking a breath.".  A made-up owner
    is "one's", a made-up person "someone".  -> (the phrase or "", did it make a subject up?, is the phrase sure by its
    form?).  A phrase in its citation form already is given back as it is; "" where no verb can be read there ("It's a
    great way to ...") or the gloss language's row names no "subjects"."""
    r = rule(gloss) or {}
    a = as_gloss(gloss, text).replace("\u2019", "'")
    toks = [x for t in a.split() for x in (re.match(r"(\w+)('\w+)$", t).groups() if re.match(
        r"(\w+)('(?:m|re|s|ll|ve))$", t) and t.split("'")[0].casefold() in (r.get("subjects") or ()) else (t,))]
    made = bool(toks) and toks[0].casefold() in (r.get("subjects") or ())
    if not toks or not r.get("subjects") or not r.get("mark"):
        return ("", False, False)
    be, low = r.get("be") or ("",), [t.casefold() for t in toks]
    if any(x in (r.get("not") or ()) for x in low[:4]):
        return ("", made, False)        # the item denies nothing
    c = citation(gloss, a)
    if c:
        k = c["verb"]                   # ("to going in": a translator's, no form of ours)
        toks[k] = _lemma_of(gloss, toks[k].casefold()) or toks[k]
        return (_people(r, _joined(r, gloss, toks, False)), False, True)
    if _INSIDE.search(a) or len(toks) > MAX_WORDS + 5:
        return ("", made, False)
    k, sure = (1 if made else 0), True
    while k < len(low) and low[k] in (r.get("ahead") or ()):
        k += 1
    if made and low[k:k + 2] == ["have", "to"]:
        k += 2                          # we have to have: to have
    if k < len(low) and low[k] in be and k + 1 < len(low):
        if low[k + 1:k + 3] == ["going", "to"]:
            k += 3
        elif low[k + 1].endswith("ing") and _lemma_of(gloss, low[k + 1]):
            k += 1                      # he was taking: to take
        else:
            if low[0] in (r.get("empty") or ()) and low[k + 1] in _SMALL | {"about"}:
                return ("", made, False)        # it is a way to, it is about: nobody's act
            sure = False                # they are crazy, it is a way to: what the item is, maybe, and no act
    if k >= len(low):
        return ("", made, False)
    v = be[0] if low[k] in be else _lemma_of(gloss, low[k], made)
    if not v or not made and low[k] != v and not low[k].endswith("ing") or \
            low[k] in (r.get("modals") or ()) or low[k] in _SMALL - {"be", "do"} or \
            k + 1 == len(low) and v in (r.get("light") or ()):
        return ("", made, False)        # no verb first ("Tears."), or one that says nothing alone ("They did.")
    if not made and v != be[0] and low[k + 1:k + 2] == ["of"]:
        return ("", made, False)        # "Work of imagination.": a noun
    return (_people(r, _joined(r, gloss, [r["mark"][0], v] + toks[k + 1:], made)), made, sure)


def _joined(r, gloss, toks, made):
    """A second verb after "and", "or" as the first one: they came and went, to come and go; to toss and turn."""
    for i in range(3, len(toks)):
        w = toks[i].casefold()
        if toks[i - 1].casefold() in (r.get("joins") or ()) and (made and not w.endswith("s") or w.endswith("ing")):
            toks[i] = _lemma_of(gloss, w, True) or toks[i]
    return toks


def _people(r, toks):
    """The phrase with no person in it that the item does not name: your eyes, one's eyes; to insult me, someone."""
    return re.sub(r" ('s)\b", r"\1", " ".join(
        toks[:2] + [r["own"] if t.casefold() in (r.get("possessives") or ()) else
                    r["someone"] if t.casefold() in (r.get("persons") or ()) and not (
                        toks[n + 1:] and toks[n + 1].casefold() in (r.get("modals") or ())) else t      # (what you can)
                    for n, t in enumerate(toks) if n > 1]))


def bare(text):
    """The item without its closing sentence mark(s) and spaces (what the translators are asked again)."""
    return _END.sub("", (text or "").strip()).strip()


def _verb_entry(code, word):
    try:
        import lookup
        h = lookup.entry_of(code, word)
        if h is None and not lookup.available(code) and word.casefold() in _named_verbs(code):
            return {"headword": word.casefold(), "pos": "verb", "senses": []}
    except Exception:       # noqa: BLE001
        return None
    return h if h and (h.get("pos") or "").lower().startswith("verb") else None


_NAMED = followfile.Following()


def _named_verbs(gloss):
    """The gloss language's verbs as the installed dictionaries name them in their verbs' senses ("to write"), for a
    computer where the gloss language's own dictionary is not installed (the English one, 436 MB, is an extra)."""
    import languages
    import lookup
    mark = ((rule(gloss) or {}).get("mark") or ("",))[0]
    have = [c for c in languages.CODES if lookup.available(c) and lookup.senses_language(c) == gloss]
    _NAMED.fresh(*[lookup.path_for(c) for c in have])
    key = gloss, tuple(have)
    if mark and key not in _NAMED:
        find = re.compile(r"(?:^|[;,\n]\s*)%s ([a-z]+)(?=$|[\s;,.])" % re.escape(mark), re.M)
        _NAMED[key] = {w for c in have for (s,) in lookup._conn(c).execute("SELECT sense FROM entry WHERE pos = 'verb'")
                       for w in find.findall(s or "")} - (_SMALL - {"be", "do"})
    return _NAMED.get(key) or set()


def _base_by_form(gloss, word, form):
    """_lemma_of without the gloss language's dictionary: the irregular forms' table and the regular endings (English),
    a base only where an installed dictionary names it as a verb."""
    import getsyn
    if gloss != "en":
        return ""
    known = _named_verbs(gloss)
    if word in known and not form and not word.endswith("ing"):
        return word
    out = [getsyn.IRREGULAR.get(word, "")]
    for end, puts in (("ies", ("y",)), ("ied", ("y",)), ("ing", ("", "e")), ("ed", ("", "e")), ("es", ("", "e")), ("s", ("",))):
        if word.endswith(end):
            s = word[:-len(end)]
            out += [s + p for p in puts] + ([s[:-1]] if end in ("ing", "ed") and s[-2:-1] == s[-1:] else [])
    return next((w for w in out + [word] if w in known), "")


def item_citation(code, toks):
    """An item of a dictionary's text in a language whose dictionary form is a finite one or has no mark of its own
    (the row's "item": Arabic, Japanese, Chinese): a verb phrase where its verb stands first or last as the row says,
    is written as its headword, and no word of the row's "subject" list stands in it.  Only the caller can say the text
    is an item and no sentence.  -> as citation()."""
    r = rule(code)
    if not r or not r.get("item") or not 2 <= len(toks) <= MAX_WORDS + 3 or _INSIDE.search(" ".join(toks)):
        return None
    v = 0 if r["verb"] == "first" else len(toks) - 1
    if set(toks) & set(r.get("subject") or ()):
        return None
    h = _verb_entry(code, toks[v])
    return {"tokens": list(toks), "verb": v, "mark": [], "entry": h} if h else None


def citation(code, text, feats_of=None):
    """Is `text` (a whole item) a citation-form verb phrase of `code`?  -> {"tokens", "verb" (its index), "mark"
    (indexes of the mark words), "entry" (the verb's dictionary hit)} or None.  `feats_of(i)`: the analyzer's
    features of token i where known (None: not known)."""
    r = rule(code)
    if not r or r.get("item"):
        return None
    b = bare(text)
    if not b or _INSIDE.search(b) or _DIALOGUE.match(b):
        return None
    toks = b.split()
    marks = [m.casefold() for m in (r.get("mark") or ())]
    if not 1 <= len(toks) <= MAX_WORDS:
        return None
    mk = []
    if r["verb"] == "first":
        v = 0
        if marks:
            if toks[0].casefold() not in marks or len(toks) < 2:
                return None
            mk, v = [0], 1
    else:
        v = len(toks) - 1
    if len(toks) - len(mk) < 2 and not mk:
        return None             # one word alone is a word, the engine's ordinary unit
    for i in range(len(toks)):  # an analyzer that reads any of its words as a finite verb: a sentence ("To err is
        f = (feats_of(i) if callable(feats_of) else None) or {}     # human.", "Sie spielen.")
        if str(f.get("VerbForm") or "") == "Fin" or (i == v and f.get("Person")):
            return None
    feats = (feats_of(v) if callable(feats_of) else None) or {}
    if r.get("same_as_finite") and str(feats.get("VerbForm") or "") != "Inf":
        return None             # the infinitive is also a finite form here: only a reading as Inf lets it stand
    if r.get("ends") and not re.search(r["ends"], toks[v]):
        return None             # a verb headword that is not the citation form (Persian نبود, باید: no infinitive)
    h = _verb_entry(code, toks[v])
    if not h:
        return None
    return {"tokens": toks, "verb": v, "mark": mk, "entry": h}


def _first_meaning(text):
    """A sense line's first meaning: up to its first comma or semicolon, its parentheses dropped."""
    t = re.sub(r"\([^)]*\)", "", text or "")
    t = re.split(r"[;,\n]", t)[0]
    return re.sub(r"\s+", " ", t).strip(" .")


def _entry_meaning(code, gloss, phrase):
    """Way 1: the phrase as one verb headword: of the installed dictionary (its meanings are English: only for an
    English gloss), else of the pair's written file.  -> (meaning, by) or None."""
    if gloss == "en":
        h = _verb_entry(code, phrase)
        if h and h.get("senses"):
            m = _first_meaning(h["senses"][0])
            if m:
                return m, "dictionary"
    try:
        import owndict
        for e in owndict.entries(code, phrase, written=gloss, via_forms=False):
            if not str(e.get("source") or "").startswith("%s.written" % code.split(".")[0]):
                continue
            if e.get("headword") != phrase or not str(e.get("pos") or "").upper().startswith("VERB"):
                continue
            for s in e.get("senses") or ():
                m = _first_meaning((s or {}).get("definition") or "")
                if m:
                    return m, "written"
    except Exception:       # noqa: BLE001
        pass
    return None


def _stems(text):
    return {w.casefold() for w in _WORD.findall(text or "") if len(w) >= 3}


def _names(a, b):
    """Does a word of `a` name a word of `b`?  The same word, or (both of four letters or more) a shared start of
    five letters, or the whole of the shorter (found / foundation, play / playing)."""
    for x in a:
        for y in b:
            if x == y:
                return True
            if len(x) >= 4 and len(y) >= 4:
                k = min(len(x), len(y), 5)
                if x[:k] == y[:k]:
                    return True
    return False


def _senses_of(code, word, w=None):
    """Every meaning the engine and the dictionary hold for one word: the chosen equivalent, its alternatives, the
    dictionary entry's senses."""
    out = []
    if w:
        out += [w.get("equivalent") or ""] + [a.get("equivalent") or "" for a in w.get("alts") or ()]
    try:
        import lookup
        h = lookup.entry_of(code, word)
        if h:
            out += list(h.get("senses") or ())
    except Exception:       # noqa: BLE001
        pass
    return [x for x in out if x and x.strip()]


def accepted(code, gloss, found, answer, senses):
    """Way 2's test: the answer is a citation-form verb phrase of the gloss language and names the item's content.
    `senses`: {token index: [meanings]} of the item's complement words."""
    a = as_gloss(gloss, answer)
    if not a or not (citation(gloss, a) or len(a.split()) > MAX_WORDS and
                     a.split()[0].casefold() in ((rule(gloss) or {}).get("mark") or ()) and
                     (rule(gloss) or {}).get("subjects") and     # a longer one: its first word a verb as it stands
                     _lemma_of(gloss, a.split()[1].casefold()) == a.split()[1].casefold()):
        return False
    said = _stems(a) - _SMALL
    if gloss == "en":                   # and their English lemmas (feet: foot, built: build)
        try:
            import glosslexicon
            said |= {x.casefold() for x in (glosslexicon._corpus_lemma("en", t, ("verb", "noun", "adj"))
                                            for t in list(said)) if x}
        except Exception:   # noqa: BLE001
            pass
    comp = [i for i in senses if senses[i]]
    if comp:
        return any(_names(said, _stems(" ".join(senses[i])) - _SMALL) for i in comp)
    return _names(said, _stems(" ".join(found["entry"].get("senses") or ())) - _SMALL)


def agree(gloss, a, b):
    """Do two translators' answers say the same?  The same verb (or its first five letters) and at least half of all
    their content words shared."""
    v, w = citation(gloss, as_gloss(gloss, a)), citation(gloss, as_gloss(gloss, b))
    if (rule(gloss) or {}).get("subjects"):     # (both are subjectless()'s: the mark, the verb, the rest)
        x, y = (as_gloss(gloss, z).split() + ["", ""] for z in (a, b))
        x, y = x[1], y[1]
    elif not v or not w:
        return False
    else:
        x, y = v["tokens"][v["verb"]], w["tokens"][w["verb"]]
    if not _names({x.casefold()}, {y.casefold()}):
        return False
    p, q = _stems(as_gloss(gloss, a)) - _SMALL, _stems(as_gloss(gloss, b)) - _SMALL
    if not p or not q:
        return False
    return 2 * len(p & q) >= len(p | q)


def _bare_verb(gloss, meaning):
    """A verb's meaning without the gloss language's mark ("to throw" -> "throw")."""
    m = _first_meaning(meaning)
    for mark in (rule(gloss) or {}).get("mark") or ():
        if m.casefold().startswith(mark.casefold() + " "):
            return m[len(mark) + 1:].strip()
    return m


def shaped(gloss, verb, complement=""):
    """The gloss language's infinitive phrase: its mark, the verb and the complement in its order."""
    r = rule(gloss) or {"verb": "first"}
    verb = _bare_verb(gloss, verb)
    if not verb:
        return ""
    if r["verb"] == "last":
        core = (complement + " " + verb).strip()
    else:
        core = (verb + " " + complement).strip()
    marks = r.get("mark") or ()
    return (marks[0] + " " + core) if marks else core


def _lower_mark(gloss, a):
    for mark in (rule(gloss) or {}).get("mark") or ():
        if a[:len(mark)].casefold() == mark.casefold() and a[:len(mark)] != mark:
            return mark + a[len(mark):]
    return a


def gloss_item(code, gloss, text, word_of, ask=None, own=(), line="", toks=None, item=False):
    """The line of a citation-form verb phrase, or None where `text` is not one, or the line may stay as it was made.
    -> (line, record).  `word_of`: token index -> the engine's word record or None.  `own`: the sentence's translations,
    made already.  `ask(text)`: the translators' answers to one text, each an answer or a function that gives it, or
    None; a translator is asked only while no two answers agree.  `line`: the line as it was made.  `toks`: the item's
    words, in a language whose row says "item".  `item`: the caller says the text is a dictionary's item, no sentence:
    a line that makes a subject up, and that nothing here can mend, is then no line at all."""
    if not on():
        return None
    found = item_citation(code, toks) if toks else citation(code, text, lambda i: (word_of(i) or {}).get("feats"))
    if not found or not rule(gloss):
        return None
    joint = "" if toks and " " not in bare(text) else " "
    toks, v = found["tokens"], found["verb"]
    rest = [i for i in range(len(toks)) if i != v and i not in found["mark"]]
    phrase = joint.join(toks[i] for i in range(len(toks)) if i not in found["mark"])
    rec = {"verb": toks[v]}
    got = _entry_meaning(code, gloss, phrase)
    if got:
        rec.update(way="entry", by=got[1])
        m = got[0]
        out = m if (rule(gloss) or {}).get("mark") and m.casefold().startswith(
            ((rule(gloss) or {}).get("mark") or [""])[0].casefold() + " ") else shaped(gloss, m)
        return out, rec
    senses = {i: _senses_of(code, toks[i], word_of(i)) for i in rest}
    try:
        asked = list(ask(carried(code, bare(text))) or ()) if ask is not None else []
    except Exception:       # noqa: BLE001
        asked = []
    if line and citation(gloss, as_gloss(gloss, line)):
        return None             # said as the item is already
    own = ([line] if line else []) + list(own)
    good, said, unsure = [], "", ""
    for n, one in enumerate(own + asked):
        try:
            t = one() if callable(one) else one
            if (rule(gloss) or {}).get("subjects"):
                t, made, sure = subjectless(gloss, t)
            else:
                t, made, sure = as_gloss(gloss, t), False, False
        except Exception:   # noqa: BLE001  a translator that fails answers nothing
            continue
        if not t:
            continue
        if not accepted(code, gloss, found, t, senses):
            if n < len(own) and made and sure and not said:
                said = t                # its words are the translation's own; only the subject goes
            continue
        if not sure and (rule(gloss) or {}).get("subjects"):
            unsure = unsure or t        # "it is about getting thin": only where nothing says it better
            continue
        if n == 1 and len(own) > 1 and as_gloss(gloss, line) == as_gloss(gloss, own[1]):
            continue                    # the line is that translation whole: one answer, not two
        first = next((o for o in good if agree(gloss, o, t)), None)
        if first is not None:
            rec.update(way="translators", by="agreed")
            return _lower_mark(gloss, as_gloss(gloss, first)), rec
        good.append(t)
    for t, way in ((good[0] if good and (rule(gloss) or {}).get("subjects") else "", "translator"), (said, "translation"), (unsure, "translator")):
        if t:
            rec.update(way=way, by="one")
            return _lower_mark(gloss, as_gloss(gloss, t)), rec
    if item and subjectless(gloss, line)[1]:
        rec.update(way="none", by="")
        return "", rec      # nothing here knows the phrase, and the line says somebody did it: no line
    return None


def unknown(code, gloss, text, word_of, translations=()):
    """Is `text` a citation-form verb phrase that neither an entry nor two agreeing translations know?  -> {"verb"}
    or None.  `word_of`: token index -> the engine's word record or None."""
    if not rule(code) or not rule(gloss):
        return None
    found = citation(code, text, lambda i: (word_of(i) or {}).get("feats"))
    if not found:
        return None
    toks, v = found["tokens"], found["verb"]
    if _entry_meaning(code, gloss, " ".join(t for i, t in enumerate(toks) if i not in found["mark"])):
        return None
    senses = {i: _senses_of(code, toks[i], word_of(i)) for i in range(len(toks))
              if i != v and i not in found["mark"]}
    good = [t for t in translations if t and accepted(code, gloss, found, t, senses)]
    if any(agree(gloss, a, b) for n, a in enumerate(good) for b in good[n + 1:]):
        return None
    return {"verb": toks[v]}
