# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SPAN RULES of glossing.py (docs/glossing.md "A span of the translation"): when the translation's own words are a
chunk's gloss, how a span grows and is completed, which translation words a word claims, and the guards that accept or
refuse a span.  Moved out of glossing.py by a pure move (2026-12-24) so that a second lane can grow them.

THE SEAM.  This file is not imported as a module of its own: glossing.py runs it inside its own namespace, at the
place these rules stood (`exec` of this file into glossing's globals), so every name here IS glossing's name --
glossing._span_accept, glossing.SAME_CLAUSE, glossing.WHY_NO_SPAN -- and a test or a drive that patches
`glossing.<SWITCH>` still reaches them.  Every helper of glossing.py is reachable by its bare name, as before.
What a lane changes here changes glossing's reading; what it must not change is the names glossing.py calls:
_grow_span, _complete_span, _own_said, _own_person, _span_end_trim, _has_verb, _claims, _second_agrees,
_mark_clause_ends, _own_words, _no_lead_conj, _same_clause, _verb_claimed, _says_negation, _mark_negations,
_learn_claims, _span_en, _verb_fits, _span_whole, _only_sense_lost, _span_accept, and since the second move
_written_guards, _compose_parts, _claimed_all, _borrow, _keeps_said, _joinable, _sentence_claims, _settled, _divide
(their signatures as they are); the switches read from glossing.py's own loop: WRITE_GUARDS, EDGE_WORDS, VERB_FITS,
PERSON_AGREES, SPAN_END, WHOLE_MEANING, WHOLE_MOSTLY, COMPLETE_OWN_MEANINGS, BORROW (set and restored there),
BORROW_ORDER, JOIN_PARTS, DIVIDE_MODE.
"""
# ruff: noqa: F821  -- the names below are glossing's (re, collections, languages, _same, _content, ...)
# --- from glossing.py: a span grown and completed ---
EDGE_GROW = True    # A1: a span grows to the adjacent translation words attribute gives its chunk (accepted)
COMPLETE = True     # A2: a span completed by the chunk's small words the composed gloss says (accepted)
_PRON = [{"i", "me", "my", "mine", "myself", "i'm", "i've", "i'd", "i'll"},
         {"you", "your", "yours", "yourself", "you're", "you've", "yourselves"},
         {"he", "him", "his", "himself", "he's", "he/she", "he'd"}, {"she", "her", "hers", "herself", "she's", "he/she"},
         {"it", "its", "itself", "it's"}, {"we", "us", "our", "ours", "ourselves", "we're", "we've"},
         {"they", "them", "their", "theirs", "themselves", "they're", "they've"}]
_POSSESSIVE = {"my", "your", "his", "her", "its", "our", "their"}
_SMALL_PREP = {"en": {"to", "with", "for", "of", "at", "from", "by", "about", "without", "like"},
               "it": {"a", "di", "da", "con", "per", "in", "su", "tra", "fra"}}


_CLOSED = {"the", "a", "an", "of", "to", "in", "on", "at", "for", "with", "from", "by", "about", "into", "onto",
           "who", "whom", "whose", "which", "that", "what", "is", "are", "was", "were", "be", "been", "being", "am",
           "have", "has", "had", "do", "does", "did", "will", "would", "shall", "should", "can", "could", "may",
           "might", "must", "not", "and", "or", "but"} | set().union(*_PRON)


def _own_said(words, mine):
    """The English words the chunk's own units may say: their equivalents, their other meanings and a grammar word's
    marker (که "that") -> {folded word}."""
    out = set()
    for i in mine:
        w = words[i]
        for x in [w.get("equivalent") or "", w.get("marker") or ""] + [a.get("equivalent") or "" for a in
                                                                        w.get("alts") or ()]:
            out |= {y.casefold() for y in re.findall(r"[^\W\d_]+", x)}
        if (w.get("marker") or "").casefold() == "that":
            out |= {"who", "which", "whom", "that"}     # 109 «هری، که»: که as the relative "who"
    return out


def _span_end_trim(en, own):
    """(7) A span ending on a word that starts the next clause (in, and, that: SPAN_END_WORDS) none of the chunk's
    own words says -> the span without it ("a meaningful song in" -> "a meaningful song"), or None if unchanged."""
    toks = en.split()
    said = {y.casefold() for x in own for y in re.findall(r"[^\W\d_]+", x)}
    cut = False
    while len(toks) > 1 and re.sub(r"[^\w']", "", toks[-1]).casefold() in SPAN_END_WORDS and \
            re.sub(r"[^\w']", "", toks[-1]).casefold() not in said:
        toks.pop()
        cut = True
    return " ".join(toks) if cut else None


def _grow_span(translation, tspans, tw, j, en, settled, mine, memo, meant=None, neighbour_persons=(), names=False,
               own=(), verb=True):
    """A1: the span `en` grown at its edges to the adjacent translation words attribute (memo["got"]) gives chunk j
    and no neighbour's unit claims (`settled` {word: units}, `mine` this chunk's units) -> the grown span, or None."""
    import glossscore
    got = memo.get("got")
    if not got or len(got.get("strength") or ()) != len(tspans):
        return None
    ew = [x.casefold() for x in re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", en or "")]
    S = next((list(range(st, st + len(ew))) for st in range(len(tw)) if ew and tw[st:st + len(ew)] == ew), None)
    if not S:
        return None

    def mine_k(k):
        row = got["strength"][k]
        if tw[k] in own and not (settled.get(k) and not settled[k] & mine):
            return True                 # the chunk's own person: its خود, its possessive ending
        if not (j < len(row) and row[j] >= glossscore.ATTRIBUTE_STRONG and row[j] == max(row)
                and not (settled.get(k) and not settled[k] & mine)):
            return False
        w = tw[k]
        if not verb and (w in _BE or w in _AUX_EN):
            return False                # a copula or an auxiliary where the chunk has no verb
        if w in neighbour_persons:
            return False                # the person a neighbour's verb ending names is the neighbour's
        if meant is not None and w not in meant and w not in _CLOSED and not (
                names and translation[tspans[k][0]:tspans[k][0] + 1].isupper()):
            return False                # an interjection, a vocative: no unit of the chunk means it (a name's
            #                             capitalised words are the name unit's own where `names`)
        return True
    def nobodys(k):                     # a small word attribute gives no chunk
        row = got["strength"][k]
        return tw[k] in _CLOSED and max(row or [0.0]) < glossscore.ATTRIBUTE_STRONG

    lo, hi = S[0], S[-1]
    while lo - 1 >= 0 and (mine_k(lo - 1) or lo - 2 >= 0 and nobodys(lo - 1) and mine_k(lo - 2)):
        lo -= 1 if mine_k(lo - 1) else 2
    while hi + 1 < len(tspans) and (mine_k(hi + 1) or hi + 2 < len(tspans) and nobodys(hi + 1) and mine_k(hi + 2)):
        hi += 1 if mine_k(hi + 1) else 2
    if (lo, hi) == (S[0], S[-1]):
        return None
    _span_from_note(translation[tspans[lo][0]:tspans[hi][1]], translation, tspans[lo][0], tspans[hi][1])
    return translation[tspans[lo][0]:tspans[hi][1]]


_OWN_POSSESSIVE = {"my": {"my"}, "your": {"your"}, "his": {"his", "her", "its"}, "our": {"our"}, "your-pl": {"your"},
                   "their": {"their"}}
_OWN_REFLEXIVE = {"my": {"myself"}, "your": {"yourself"}, "his": {"himself", "herself", "itself"}, "our": {"ourselves"},
                  "your-pl": {"yourselves"}, "their": {"themselves"},
                  "i": {"myself"}, "you": {"yourself", "yourselves"}, "he": {"himself", "herself", "itself"},
                  "he/she": {"himself", "herself", "itself"}, "we": {"ourselves"}, "they": {"themselves"}}
_SELF = {"خود", "خویش", "خویشتن", "kendi"}


def _own_person(words, mine):
    """A1, the chunk's own person: the possessives its possessive endings name, and the reflexives of its خود (by
    خود's own ending, else by the person its verb's ending names) -> a set of English words."""
    out, selfs, person = set(), [], None
    for i in mine:
        w = words[i]
        keys = [e.get("key") for e in w.get("endings") or ()]
        if w.get("lemma") in _SELF:
            selfs.append(next((k for k in keys if k in _OWN_POSSESSIVE), None))
            continue
        for k in keys:
            out |= _OWN_POSSESSIVE.get(k, set())
        for e in w.get("endings") or ():
            head = (e.get("name") or "").split(",")[0].strip().casefold()
            if head in _OWN_REFLEXIVE and head not in _OWN_POSSESSIVE:
                person = person or head
    for k in selfs:
        out |= _OWN_REFLEXIVE.get(k or person or "", set())
    return out


_AUX_EN = {"do", "does", "did", "have", "has", "had", "will", "would", "shall", "should", "can", "could", "may",
           "might", "must"}
_TENSE = re.compile(r"\b(past|present|future|perfect|pluperfect|subjunctive|imperative|progressive|continuous|"
                    r"conditional|optative|aorist|infinitive)\b")


def _has_verb(words, mine):
    """Whether the chunk holds a verb: the analyzer's VERB or AUX, a form an ending names, or a meaning "to …"."""
    for i in mine:
        w = words[i]
        if w.get("upos") in ("VERB", "AUX") or str(w.get("equivalent") or "").startswith("to "):
            return True
        if any(_TENSE.search(e.get("name") or "") for e in w.get("endings") or ()):
            return True
    return False


_SAME_SMALL = [{"that", "which", "who", "whom", "whose"}, {"this", "that", "these", "those", "it"}]
_BE = {"is", "are", "was", "were", "be", "been", "being", "am", "'s", "'re", "'m"}


# Span lane, the it-en oracle (diag-a, 13 of Italian's 35 wrong chunks: "the had created it.", "the his her
# forehead", "you but he looks just like!"): A2 adds a chunk's small word only where the translation says it there.
# The completed span must stand in the translation as it is: an added word is taken from just before or just after
# the span where the translation has it, and dropped where it has it nowhere beside the span.
COMPLETE_AS_TRANSLATED = False
SPAN_FROM = collections.OrderedDict()   # a span's text -> (the translation, its start, its end) where it was taken


def _span_from_note(text, translation, a, b):
    """Notes where the span `text` stands in `translation` (chars a..b), for COMPLETE_AS_TRANSLATED."""
    if not text or not translation:
        return
    SPAN_FROM[text] = (translation, a, b)
    SPAN_FROM.move_to_end(text)
    while len(SPAN_FROM) > 256:
        SPAN_FROM.popitem(last=False)


def _span_source(en):
    """(translation, start, end) of the span `en` as noted, or of the noted span `en` is the end of (a leading
    conjunction taken off) -> or None."""
    got = SPAN_FROM.get(en)
    if got:
        return got
    for text, (t, a, b) in reversed(SPAN_FROM.items()):
        if text.endswith(en) and len(en) < len(text) and t[b - len(en):b] == en:
            return t, b - len(en), b
    return None


def _as_translated(en, out):
    """COMPLETE_AS_TRANSLATED: the span `en` completed to `out` -> `out` where the translation holds it as it stands,
    else `en` grown by the added words the translation has just before or just after it (in its order), the others
    dropped; None where the span's source is unknown (A2 as before)."""
    import glosstranslate
    src = _span_source(en)
    if not src:
        return None
    t, a, b = src
    fold = lambda x: re.sub(r"[^\w'’]", "", x.casefold()).replace("’", "'")
    ts = glosstranslate.words(t)
    T = [fold(t[x:y]) for x, y in ts]
    O = [fold(x) for x in out.split() if fold(x)]
    if any(T[k:k + len(O)] == O for k in range(len(T) - len(O) + 1)):
        return out
    E = collections.Counter(fold(x) for x in en.split() if fold(x))
    added = collections.Counter(O) - E
    inside = [k for k, (x, y) in enumerate(ts) if x >= a and y <= b]
    if not inside:
        return en
    lo, hi = inside[0], inside[-1]
    na, nb = a, b
    while lo > 0 and added.get(T[lo - 1]):
        added[T[lo - 1]] -= 1
        lo -= 1
        na = ts[lo][0]
    while hi + 1 < len(T) and added.get(T[hi + 1]) and not t[ts[hi][1]:ts[hi + 1][0]].strip(" ") in (".", "!", "?"):
        added[T[hi + 1]] -= 1
        hi += 1
        nb = ts[hi][1]
    if (na, nb) == (a, b):
        WHY_NO_SPAN["(A2: nothing added, not in the translation there)"] += 1
        return en
    WHY_NO_SPAN["(A2: added as the translation has it)"] += 1
    got = t[na:nb]
    if na == a and got[:1] != en[:1] and got[:1].casefold() == en[:1].casefold():
        got = en[:1] + got[1:]          # the span's own case at its start (a sentence's capital taken off)
    tail = re.search(r"[.,!?;:…”»\"]+$", en)
    if nb == b or not tail or got.endswith(tail.group(0)):
        return got
    after = t[nb:nb + len(tail.group(0))]
    return got + (after if after == tail.group(0) else "")


COMPLETE_ORDER = True   # A2 in English's order: no article added, an object pronoun after its verb, a preposition
#                         never doubled, nothing before a span that opens a sentence (tr-en, it-en evaluation)
_ARTICLES = {"the", "a", "an"}
_OBJECT_PRON = {"me", "him", "her", "us", "them", "you", "it"}
_POSTPOSED = {"ago"}         # "a week ago": no trailing "before" beside it


def _complete_span(gloss, en, units):
    """A2: the span `en` with the chunk's small words it does not say, from the composed gloss.  `units` the chunk's
    units in the source's order, each {"unit": {"kind"}, "phrase": what the composed gloss says for it}.  A unit
    counts as said where a word of its phrase, a form of the same person, or a word of the same small kind (that /
    which / who; this / that / it) is in the span.  Only a unit whose phrase is the learner's small words is added,
    never a copula (the verb's form says it) and never a content unit: before the span where it stands before the
    first said unit, after it where after the last; a preposition before the word its object reads as, only where no
    preposition stands before that word, never before a verb or a pronoun, and a trailing one only where the span
    has none; "self" (himself/herself) is "own" after a possessive, nothing where a reflexive is there."""
    prep = PREPOSITIONS.get(gloss, set()) | _SMALL_PREP.get(gloss, set())
    small = _stop(gloss) | prep | {"self", "now", "then", "also", "even", "too", "someone", "something"} | \
        set().union(*_PRON) | set().union(*_SAME_SMALL)
    toks = en.split()
    fold = lambda t: re.sub(r"[^\w'’/]", "", t.casefold()).replace("’", "'")
    folded = lambda: [fold(t) for t in toks]
    reflexive = lambda: any(f.endswith(("self", "selves")) for f in folded())

    def is_self(phrase):
        return all(x.endswith(("self", "selves")) for x in re.split(r"[/\s]+", phrase.casefold()) if x)

    def says(phrase):
        if is_self(phrase):
            return reflexive()
        fs = folded()
        for x in re.findall(r"[\w'’/]+", phrase.casefold()):
            x = x.replace("’", "'")
            groups = [g for g in _PRON + _SAME_SMALL if x in g or any(y in g for y in x.split("/"))]
            for f in fs:
                if f == x or any(f in g or f.split("'")[0] in g for g in groups):
                    return True
        return False

    def addable(u):
        ph = (u.get("phrase") or "").strip().casefold()
        ws = re.findall(r"[\w'/]+", ph)
        if not ws or ph.startswith("("):
            return False
        if any(w in _BE or any(y in _BE for y in w.split("/")) for w in ws):
            return False                # a copula: the verb's form says it
        if COMPLETE_OWN_MEANINGS and any(w in _AUX_EN for w in ws) and \
                any(v.get("verb") and v is not u for v in units):
            return False                # de 131.0 "overreacted had": the main verb's form says its auxiliary
        return is_self(ph) or all(w in small or all(y in small for y in w.split("/")) for w in ws)
    said = [says(u.get("phrase") or "") for u in units]
    if COMPLETE_OWN_MEANINGS:           # de 118.5 «hörten sie» "they heard she": sie's "they" is in the span
        for p, u in enumerate(units):
            w = u.get("word") or {}
            if not said[p] and (w.get("upos") in ("PRON", "DET") or w.get("unit", {}).get("kind") == "grammar"):
                alts = [a.get("equivalent") or "" for a in w.get("alts") or ()]
                said[p] = any(a and says(a) for a in alts if " " not in a.strip())
    if not any(said):
        return en
    first, last = said.index(True), len(said) - 1 - said[::-1].index(True)
    pre, post = [], []
    capital_start = bool(toks) and toks[0][:1].isupper() and fold(toks[0]) in small and fold(toks[0]) != "i"
    for p, u in enumerate(units):
        ph = (u.get("phrase") or "").strip()
        if said[p] or not addable(u):
            continue
        if COMPLETE_ORDER:              # the evaluation's A2 faults (tr 7, it 13 of the wrong chunks)
            ws = [w for w in re.findall(r"[\w'/]+", ph.casefold()) if w not in _ARTICLES]
            if not ws:
                continue                # an article is never added: "the his forehead", "a an urge"
            if all(w in _POSSESSIVE for w in ws) and any(f in _POSSESSIVE for f in folded()):
                continue                # "his her forehead": the span has its possessive
            if any(w in prep for w in ws):
                ph = " ".join(ws)       # "from the" -> "from": a preposition, placed as one
                if p < first and any(f in prep for f in folded()[:2]):
                    continue            # "from the to my lawful wife": the span opens on its own preposition
            elif len(ws) == 1 and ws[0] in _OBJECT_PRON and any(
                    v.get("verb") for v in units[p + 1:]) or (len(ws) == 1 and ws[0] in _OBJECT_PRON and
                                                               p + 1 < len(units) and said[p + 1]):
                # its verb after it in the chunk (fa 30 «فیلچ آن‌ها را» has none: "Filch them", as before)
                nxt = next((q for q in range(p + 1, len(units)) if units[q].get("verb")), None)
                if nxt is None:
                    nxt = p + 1         # no flags given: the unit right after it
                ow = [x for x in re.findall(r"[\w']+", (units[nxt]["phrase"] if said[nxt] else "").casefold())
                      if x not in small]
                at = max((k for k, f in enumerate(folded()) if f in ow), default=None)
                if at is None:
                    continue            # "me She said she was old": no verb of its own in the span to follow
                if at + 1 < len(toks) and fold(toks[at + 1]) in prep and at + 2 == len(toks):
                    at += 1             # "turned to" + me
                tail = re.search(r"[.,!?;:…”»\"]+$", toks[at])
                if tail:
                    toks[at] = toks[at][:tail.start()]
                    toks.insert(at + 1, ws[0] + tail.group(0))
                else:
                    toks.insert(at + 1, ws[0])
                continue                # "you he forgives." -> "he forgives you."
            else:
                ph = " ".join(ws) if len(ws) < len(re.findall(r"[\w'/]+", ph)) else ph
            if p < first and capital_start:
                continue                # "that What does he want?", "as The way things": the span opens a sentence
        if is_self(ph):
            if reflexive():
                continue
            at = next((k for k, f in enumerate(folded()) if f in _POSSESSIVE), None)
            if at is not None and not (at + 1 < len(toks) and fold(toks[at + 1]) == "own"):
                toks.insert(at + 1, "own")
            continue
        is_prep = ph.casefold() in prep
        if is_prep:
            nxt = next((q for q in range(p + 1, len(units)) if said[q]), None)
            if nxt is None:             # trailing: only where the span has no preposition at all
                if p > last and not any(f in prep or (COMPLETE_ORDER and f in _POSTPOSED) for f in folded()):
                    post.append(ph)
                continue
            nu = units[nxt]
            if nu["unit"].get("kind") != "word" or any(w in set().union(*_PRON)
                                                       for w in re.findall(r"[\w']+", nu["phrase"].casefold())):
                continue                # never before a verb's or a pronoun's word
            ow = [x for x in re.findall(r"[\w']+", nu["phrase"].casefold()) if x not in small]
            at = next((k for k, f in enumerate(folded()) if f in ow), None)
            if at is None or any(f in prep for f in folded()[:at]):
                continue                # a preposition already stands before its object
            while at > 0 and fold(toks[at - 1]) in {"the", "a", "an"} | _POSSESSIVE | {"these", "this", "that", "those"}:
                at -= 1
            toks.insert(at, ph)
            continue
        if ph.casefold() in {"this", "that", "these", "those"} and p > last:
            continue                    # a demonstrative needs its noun after it: never added at the end (a relative
            #                             that opens its clause stands before it)
        if p < first:
            pre.append(ph)
        elif p > last:
            post.append(ph)
    if COMPLETE_ORDER and post and toks:       # a trailing word goes before the span's closing punctuation
        tail = re.search(r"[.,!?;:…”»\"]+$", toks[-1])
        if tail:
            toks[-1] = toks[-1][:tail.start()]
            post[-1] = post[-1] + tail.group(0)
    pre, toks, post = glossorder.around_span(units[0].get("code") if units else None, gloss, pre, toks, post, units)
    out = pre + toks + post
    for k in range(len(out) - 1, 0, -1):       # never a doubled word
        if fold(out[k]) == fold(out[k - 1]):
            del out[k]
    if COMPLETE_AS_TRANSLATED and " ".join(out) != en:
        got = _as_translated(en, " ".join(out))
        if got is not None:
            return got
    return " ".join(out)




# --- the gloss language's elision, seen through by the claims (ELIDED_CLAIMS, off) ---
ELIDED_CLAIMS = False           # en-fr 14 «l'autre», 28 «l'a», 4 «j’aime»: the claim is made on the word after the
                                # elision, by the gloss language's own table (glossunits' recipe), never a list here


def _unelided(gloss, tw):
    """The folded translation words with an elided word cut off the front (l'autre -> autre), the places kept."""
    try:
        import glossunits
        eli = (glossunits.recipe(gloss) or {}).get("elisions") or {}
    except Exception:          # noqa: BLE001  no table: nothing cut
        eli = {}
    if not eli:
        return tw
    pres = sorted(eli, key=len, reverse=True)
    out = []
    for t in tw:
        f = t.replace("’", "'")
        cut = next((p for p in pres if f.startswith(p) and len(f) > len(p)), None)
        out.append(f[len(cut):] if cut else t)
    return out


# --- from glossing.py: the words a word claims ---
def _claims(gloss, w, tw, tcase):
    """The translation's words a chosen word stands for: its chosen equivalent where the links or the translation
    show it, else an alternative the links show; a name, the capitalised word that sounds like it."""
    if ELIDED_CLAIMS:
        tw = _unelided(gloss, tw)
    linked = w["unit"].get("_links") or set()
    if w["evidence"]["chose"] == "name" or (not w["equivalent"] and w["unit"]["kind"] != "grammar"):
        said = w.get("said") or ""
        surface = " ".join(w["unit"].get("words") or ())
        got = {k for k, t in enumerate(tcase) if t[:1].isupper() and (
            t.casefold() == surface.casefold() or _name_like(said or surface, t))}
        close = {k for k in got if tcase[k].casefold() == surface.casefold() or
                 _name_like(said or surface, tcase[k], strict=True)}
        return close or got             # several like it: the ones spelt alike (mašang: Ming, not Many)
    if w["equivalent"]:
        if linked:
            hit = _found(gloss, w["equivalent"], tw, linked)
            if hit:
                return set(hit)
        hit = _found(gloss, w["equivalent"], tw)
        if hit and (not linked or set(hit) & linked):
            return set(hit)
    for a in w.get("alts") or ():
        if linked and a["equivalent"]:
            hit = _found(gloss, a["equivalent"], tw, linked)
            if hit:
                return set(hit)
    if w["equivalent"]:
        got = set(_found(gloss, w["equivalent"], tw))
        if got:
            return got
    if w["unit"]["kind"] in IDIOM_KINDS and linked and max(linked) - min(linked) <= 3:
        # an idiom no entry's words name (خوابم برد): the stretch of the translation the sentence model links its
        # words to is its meaning here
        w["idiom_span"] = True
        return set(range(min(linked), max(linked) + 1))
    return set()




# --- from glossing.py: a span accepted or refused ---
SECOND = True           # (c) the chunk translated alone, a second witness for a span


def _second_agrees(gloss, second, text, covered, content_units):
    """The chunk translated alone says what the span says (the same content words, every one), and the lexicon
    agrees with half the chunk's content units at least: the two translations agree, the span counts as agreed."""
    if not SECOND or second is None or not content_units or len(covered) * 2 < len(content_units):
        return False
    alone = second()
    if not alone:
        return False
    a, b = _content(gloss, alone), _content(gloss, text)
    if not a or not b:
        return False
    ok = all(any(_same(gloss, x, y) for y in b) for x in a) and all(any(_same(gloss, y, x) for x in a) for y in b)
    if ok:
        WHY_NO_SPAN["(kept: the chunk alone agrees)"] += 1
    return ok


WHY_NO_SPAN = collections.Counter()     # why a span was refused, by reason: read by the drives, never by a page


_NEGATION_PLAIN = re.compile(r"(?i)\b(not|no|never|cannot|non|mai|nessun[oa]?)\b|n't\b")
_NEGATION_CURLY = re.compile(r"(?i)\b(not|no|never|cannot|non|mai|nessun[oa]?)\b|n['’]t\b")
# S-guard-fold-apostrophe (span lane, item 3): a translation or a writer spells «doesn’t» with the curly apostrophe;
# NEGATION reads it as the negation it is, so «a negation dropped» no longer throws a written «doesn’t»
NEG_CURLY = False


class _Negation:
    """NEGATION.search(text): the negation words of English and Italian, and n't; n’t too where NEG_CURLY.  A
    pattern in two forms behind a switch, read by the span's guards here and by the writer's guard in glossing."""

    def search(self, text):
        return (_NEGATION_CURLY if NEG_CURLY else _NEGATION_PLAIN).search(text)


NEGATION = _Negation()


# Design 1, switch 4 (en-tr 50 «artık genç» for "no longer young", 84; en-de 133, 55): a chunk that negates takes a
# span only where the span says a negation in the gloss's language; the translation's negation right after the span
# is taken into it ("artık genç" + "değildi").  A gloss language that may negate inside its verb (tr -mA-, fa نـ)
# passes where its translation shows no negation word at all.
NEG_KEPT = True
NEG_WORDS = {     # {language: (its negation words, the beginnings of its negating words)}
    "en": ({"not", "no", "never", "nothing", "nobody", "none", "nowhere", "neither", "nor", "cannot", "without"},
           ()),
    "de": ({"nicht", "nie", "niemals", "nichts", "niemand", "nirgends", "nirgendwo", "weder", "ohne"}, ("kein",)),
    "tr": ({"hiç", "asla", "hiçbir", "hiçbiri"}, ("değil", "yok")),
    "it": ({"non", "mai", "niente", "nulla", "né", "senza"}, ("nessun",)),
    "fr": ({"ne", "n'", "n’", "pas", "jamais", "rien", "personne", "ni", "sans"}, ("aucun",)),
    "es": ({"no", "nunca", "nada", "nadie", "ni", "jamás", "tampoco", "sin"}, ("ningun", "ningún")),
    "ca": ({"no", "mai", "res", "ningú", "cap", "sense"}, ()),
    "fa": ({"نه", "هیچ", "هرگز", "بدون", "بی"}, ("نیست", "هیچ")),
    "hi": ({"नहीं", "न", "मत", "बिना"}, ()),
    "ar": ({"لا", "لم", "لن", "ما", "غير", "بدون", "بلا"}, ("ليس", "لست", "لسن")),
}
NEG_IN_VERB = {"tr", "fa", "ja", "ko", "hi"}    # a gloss language that may say its negation inside the verb

# Design 1, switch 3 (en-de 20 «sie überrascht aus.» without «rief», 108 «Haken wieder» without «ködern», it 133
# "round with the glasses"): the chunk's verb is in the span only where a word of the span claims it that is more
# than a piece of it (a separable prefix, a particle), and a confirmed word never stands for a verb by its place.
VERB_CLAIMED = True
VERB_PIECES = {"de": {"ab", "an", "auf", "aus", "bei", "durch", "ein", "fest", "fort", "her", "hin", "los", "mit",
                      "nach", "vor", "weg", "weiter", "wieder", "zu", "zurück", "zusammen", "um", "heraus",
                      "herein", "hinaus", "hinein", "herum", "vorbei", "entgegen"},
               "en": {"round", "around", "over", "about", "along", "through", "on", "in", "off", "out", "up", "down",
                      "away", "back", "by", "to", "for", "from", "of", "at", "with"},
               "it": {"su", "giù", "via", "fuori", "dentro", "indietro", "avanti", "sopra", "sotto"}}


# Design 1, switch 1 (de 82.0 "knew" from the translation's next sentence, de 47.6 the next clause's "and"): a span
# stays in the chunk's clause: it crosses no more of the translation's sentence ends (. ! ? ;) than the chunk's own
# words do, and it opens on no conjunction the chunk does not say.
SAME_CLAUSE = True
CLAUSE_END = re.compile(r"[.!?;…]")
ABBREVIATIONS = {"mr", "mrs", "ms", "dr", "st", "prof", "sr", "jr", "vs", "etc", "e.g", "i.e", "hr", "fr", "frau",
                 "herr", "nr", "z.b", "sig", "dott", "sra", "av"}
LEAD_CONJ = {"en": {"and", "but", "or", "so", "yet"}, "de": {"und", "aber", "oder", "doch", "denn"},
             "it": {"e", "ma", "o", "però"}, "tr": {"ve", "ama", "fakat", "veya", "ya"},
             "fr": {"et", "mais", "ou"}, "es": {"y", "pero", "o"}}


def _mark_clause_ends(sentence, words):
    """Each word after which the source sentence ends a sentence or a clause (. ! ? ; …) carries "clause_end"."""
    order = sorted((w for w in words if w.get("span")), key=lambda w: w["span"][0])
    for w, nxt in zip(order, order[1:] + [None]):
        a = w["span"][1]
        b = nxt["span"][0] if nxt is not None else len(sentence)
        if a <= b and CLAUSE_END.search(sentence[a:b]):
            w["clause_end"] = True


def _own_words(words, mine):
    """The chunk's own words and their equivalents, folded: what a conjunction must be to be the chunk's."""
    own = {words[i]["unit"].get("words")[0].casefold() for i in mine if words[i]["unit"].get("words")}
    own |= {(words[i].get("equivalent") or "").casefold() for i in mine}
    return own | {x.casefold() for x in _own_said(words, mine)}       # ve: its marker "and" is the chunk's


def _no_lead_conj(gloss, en, words, mine):
    """The gloss without a leading conjunction the chunk does not say ("and he was freezing": "he was freezing")."""
    toks = en.split()
    if len(toks) > 1 and toks[0].casefold() in LEAD_CONJ.get(gloss, set()) and \
            toks[0].casefold() not in _own_words(words, mine):
        return " ".join(toks[1:])
    return en


def _same_clause(gloss, words, mine, lo, hi, translation, tspans, tw):
    """Does the span lo..hi stay in the chunk's clause (SAME_CLAUSE)?"""
    own = _own_words(words, mine)
    if tw[lo].casefold() in LEAD_CONJ.get(gloss, set()) and tw[lo].casefold() not in own and lo < hi:
        return False                    # "and he was freezing": the next clause's "and"
    t_end = lambda k: bool(CLAUSE_END.search(translation[tspans[k][1]:tspans[k + 1][0]])) and \
        tw[k].casefold() not in ABBREVIATIONS     # Mrs. Hooch: an abbreviation's dot ends no sentence
    ends = sum(1 for k in range(lo, hi) if t_end(k))
    at = lambda w: (w.get("span") or [0])[0]
    mine_sorted = sorted(mine, key=lambda i: at(words[i]))
    own_ends = sum(1 for i in mine_sorted[:-1] if words[i].get("clause_end"))
    if ends > own_ends:
        return False                    # the span runs over a sentence's end the chunk does not
    src = sorted((w for w in words if w.get("span")), key=at)
    src_ends = sum(1 for w in src[:-1] if w.get("clause_end"))
    tr_ends = sum(1 for k in range(len(tw) - 1) if t_end(k))
    if src_ends and src_ends == tr_ends and mine_sorted:     # as many sentences on each side: the same one
        first = at(words[mine_sorted[0]])
        mine_at = sum(1 for w in src if at(w) < first and w.get("clause_end"))
        span_at = sum(1 for k in range(lo) if t_end(k))
        return mine_at == span_at       # 82.0 «Wir konnten»: never "knew" from the translation's next sentence
    return True


def _verb_claimed(gloss, words, v, lo, hi, claimed, tw):
    """Does a word of the span lo..hi claim the verb v as more than a piece of it (VERB_PIECES)?"""
    pieces = VERB_PIECES.get(gloss, set())
    return any(v in claimed.get(k, ()) and tw[k].casefold() not in pieces for k in range(lo, hi + 1))


def _says_negation(code, text):
    """Does `text` hold a negation word of the language `code` (NEG_WORDS; English n't)?  None: no list for it."""
    got = NEG_WORDS.get(languages.get_or_default(code).code.split(".")[0])
    if not got:
        return None
    exact, starts = got
    for t in re.findall(r"[^\s.,!?;:«»\"“”()]+", text or ""):
        f = t.casefold()
        if f in exact or (starts and f.startswith(starts)) or f.endswith(("n't", "n’t")) or \
                f.split("'")[0] + "'" in exact or f.split("’")[0] + "’" in exact:
            return True
    return False


def _mark_negations(code, words):
    """Each word that negates in the source (its endings' "negative", the parse's Polarity=Neg, a negation word of
    the source's own) carries "neg": True, read by the span's rule (NEG_KEPT)."""
    for w in words:
        f = w.get("feats") or {}
        surface = " ".join(w["unit"].get("words") or ()) or w.get("lemma") or ""
        if any(e.get("key") == "negative" for e in w.get("endings") or ()) or f.get("polarity") == "Neg" or \
                f.get("Polarity") == "Neg" or (w["unit"].get("kind") != "name" and _says_negation(code, surface)):
            w["neg"] = True


LEARN = True            # two witnesses: the translation's linked word that the chunk translated alone says too


def _learn_claims(gloss, words, mine, claimed, tw, tcase, stop, second):
    """A content unit of the chunk the lexicon gives no word of the translation: the translation's word the sentence
    model links it to, where the chunk translated alone says that word too, is claimed by it (two witnesses agree,
    عصبانیت "angrily", همه چیز "everything" shared by its two units); never a name (a capital inside the sentence),
    never a grammar word; marked on the word as learned, the lowest rung of trust."""
    mine_set = set(mine)
    alone = None
    for i in mine:
        w = words[i]
        if w["unit"]["kind"] == "grammar" or w.get("absorbed") is not None or w.get("marker") is not None:
            continue
        if any(i in who for who in claimed.values()) or w["evidence"].get("chose") == "name":
            continue
        free = [k for k in sorted(w["unit"].get("_links") or ()) if k < len(tw) and tw[k] not in stop
                and not (claimed.get(k, set()) - mine_set) and not (k > 0 and tcase[k][:1].isupper())
                and re.search(r"[^\W\d_]", tw[k]) and tw[k] not in VERB_LEADS.get(gloss, ())
                and not NEGATION.search(tw[k])]
        if not free:
            continue
        if alone is None:
            alone = [x.casefold() for x in re.findall(r"[^\W_]+(?:['’][^\W_]+)?", second() or "")]
        got = [k for k in free if any(_same(gloss, tw[k], a) or _same(gloss, a, tw[k]) for a in alone)]
        if got:
            for k in got:
                claimed.setdefault(k, set()).add(i)
            w.setdefault("learned", []).extend(tcase[k] for k in got)


def _span_en(gloss, words, mine, spans, j, translation, tspans, tw, composed="", second=None, taken=None,
             claimed_in=None, confirm=None):
    """The part of the sentence's translation that answers chunk j, where its content words agree with what the
    lexicon holds for the chunk's units -> the text, or None (`composed` stands).  `claimed_in`: the claims as the
    whole sentence's division settled them (DIVIDE_MODE "window"), instead of each word's own first find."""
    stop = _stop(gloss)
    tcase = [translation[a:b] for a, b in tspans]
    mine_set = set(mine)
    if claimed_in is not None:
        claimed = {k: set(v) for k, v in claimed_in.items()}
    else:
        claimed = {}
        for i, w in enumerate(words):
            if w["unit"]["kind"] == "grammar" or w.get("marker") is not None:
                continue
            for k in _claims(gloss, w, tw, tcase):
                claimed.setdefault(k, set()).add(i)
        if LEARN and second is not None:
            _learn_claims(gloss, words, mine, claimed, tw, tcase, stop, second)
    ks = sorted(k for k, who in claimed.items() if who & mine_set)
    if not ks:
        WHY_NO_SPAN["nothing of the chunk found"] += 1
        return None
    lo, hi = ks[0], ks[-1]
    # the articles and possessives just before the span go with it, where no other chunk claims them
    def joined(k):                      # nothing but a space between the translation's words k and k + 1
        return not translation[tspans[k][1]:tspans[k + 1][0]].strip()
    while lo > 0 and tw[lo - 1] in LEADS.get(gloss, ()) and lo - 1 not in claimed and joined(lo - 1) and \
            hi - lo < 12:
        lo -= 1
    # a grammar word of the chunk (در "in") pulls its own word in, where it stands just before the span
    for i in mine:
        w = words[i]
        said = w.get("marker") if w.get("marker") is not None else (w["equivalent"] if w["unit"]["kind"] == "grammar"
                                                                    else "")
        if not said or said.startswith("("):
            continue
        first = clean(said).casefold().split()[:1]
        for k in range(lo - 1, max(-1, lo - 4), -1):
            if first and tw[k] == first[0] and all(joined(x) for x in range(k, lo)):
                lo = k
                break
    # a small word beside the span the chunk's own words carry (a case, a clitic, a subordinator, که) goes with it,
    # where no neighbouring chunk carries it too and no word claims it: "while Dadaruh was asleep", "saw it"
    if EDGE_WORDS:
        own = _carries(gloss, words, mine)
        near = set()
        for jj in (j - 1, j + 1):
            if spans and 0 <= jj < len(spans):
                near |= _carries(gloss, words, [i for i, w in enumerate(words) if i not in mine_set and
                                                spans[jj][0] <= w["span"][0] < spans[jj][1]])
        own -= near
        n = 0
        while own and lo > 0 and n < 2 and tw[lo - 1] in own and lo - 1 not in claimed and joined(lo - 1) and \
                not (taken and lo - 1 in taken):
            lo, n = lo - 1, n + 1
        n = 0
        while own and hi + 1 < len(tw) and n < 2 and tw[hi + 1] in own and hi + 1 not in claimed and joined(hi) \
                and not (taken and hi + 1 in taken):
            hi, n = hi + 1, n + 1
    # a verb's pronoun and auxiliary just before the span go with it ("they learn", "I was talking")
    verbs = [i for i in mine if _verbish(words[i])]
    if verbs:
        while lo > 0 and tw[lo - 1] in VERB_LEADS.get(gloss, ()) and lo - 1 not in claimed and joined(lo - 1) \
                and hi - lo < 12:
            lo -= 1
    return _span_accept(gloss, words, mine, j, lo, hi, claimed, translation, tspans, tw, composed, second, taken,
                        confirm)


SPAN_END_WORDS = {"in", "on", "at", "of", "to", "from", "with", "by", "and", "or", "but", "the", "a", "an", "that",
                  "which", "who", "for", "into"}
_SUBJ = {"i": (1, "sg"), "we": (1, "pl"), "you": (2, None), "he": (3, "sg"), "she": (3, "sg"), "it": (3, "sg"),
         "they": (3, "pl")}
_BE_PART = {"be", "been", "being", "was", "were", "is", "are", "am"}


def _verb_fits(gloss, words, mine, span, person_only=False):
    """(7) the verb guard: a span says the chunk's finite verb as its endings name it -- its person and number (25
    «انداخته اند» "have we been thrown?": they; 121 «دوست دارن» "loves": they), its voice (an active verb is no "been
    thrown"), and a present without the perfect is no "has started" (49).  A span with no subject of its own, or a
    chunk with no finite verb, fits.  `person_only`: the person and number alone (PERSON_AGREES)."""
    import glossphrase
    toks = [t.casefold() for t in span]
    for i in mine:
        w = words[i]
        if not _verbish(w) or w.get("absorbed") is not None or not w.get("endings"):
            continue
        f = glossphrase.features(w["endings"])
        p, num = f.get("p"), f.get("num")
        if not p:
            continue                    # an infinitive, a participle: no person to keep
        subj = next((t for t in toks if t in _SUBJ), None)
        if subj:
            sp, sn = _SUBJ[subj]
            if sp != p or (sn and num and sn != num):
                return False
        if num == "pl" and any(t in ("is", "was", "has", "does") for t in toks):
            return False
        if num == "pl" or p in (1, 2):
            if any(len(t) > 3 and t.endswith("s") and _tense_read(gloss, t) == "present" and
                   not t.endswith("ss") for t in toks):
                return False            # "loves" said of them
        if person_only:
            continue                    # PERSON_AGREES: the person and number alone, never the voice or the tense
        names = " ".join((e.get("name") or "") for e in w["endings"]).casefold()
        if "passive" not in names and not str(f.get("voice") or "").startswith("pass"):
            if any(a in _BE_PART and k + 1 < len(toks) and re.search(r"(ed|en|wn|ght)$", toks[k + 1])
                   and toks[k + 1] not in ("been", "seen", "then", "when", "even", "often")
                   for k, a in enumerate(toks)):
                if not any(t in ("by",) for t in toks):
                    return False        # "have we been thrown": no passive in the verb's endings
        if f.get("tense") == "present" and not f.get("aspect") and any(
                a in ("has", "have") and k + 1 < len(toks) and re.search(r"(ed|en|wn|ght|un)$", toks[k + 1])
                for k, a in enumerate(toks)):
            return False                # 49 "has started" for a present
    return True


def _span_whole(gloss, words, mine, lo, hi, tw):
    """Rule 3 (29: «الان باید» glossed "right"): a span holding part of a unit's meaning of several words ("right" of
    "right now") holds one of its meanings whole, or one of a single word; and a modal of the chunk (باید must) the
    translation says stands inside the span."""
    inside = tw[lo:hi + 1]
    small = ("a", "an", "the", "to", "one's", "oneself", "someone", "something")
    for i in mine:
        w = words[i]
        if w.get("marker") is not None or w["evidence"].get("chose") == "name":
            continue
        if w.get("aux") and w["equivalent"]:            # a modal of the chunk: wanted inside where the translation
            said = [x for x in clean(w["equivalent"]).casefold().split() if x != "to"]   # says it
            if said and said[-1] in tw and said[-1] not in inside:
                return False
            continue
        if w.get("absorbed") is not None:
            continue
        meanings = [m for m in [w.get("equivalent") or ""] + [a.get("equivalent") or "" for a in w.get("alts") or ()]
                    if m]
        sets = [[x for x in re.findall(r"[^\W\d_]+", clean(m).casefold()) if x not in small] for m in meanings]
        has = [[any(_same(gloss, x, t) for t in inside) for x in ws] for ws in sets if ws]
        if any(len(h) > 1 and any(h) for h in has) and not any(all(h) for h in has):
            if not WHOLE_MOSTLY:
                return False
            content = [t for t in inside if t not in small and t not in _stop(gloss)] or inside
            piece = {t for ws, h in zip([ws for ws in sets if ws], has) if len(h) > 1 and not all(h)
                     for x, hit in zip(ws, h) if hit for t in content if _same(gloss, x, t)}
            if 2 * len(piece) >= len(content):   # 29: the span IS the piece ("right" of "right now"); de 23.2 «alle»
                return False                     # "all and sundry" in "to follow you in all your ways" is not
    return True


ONLY_SENSE_FORMS = True         # ... said in any of its forms (electric: electrically)
ONLY_SENSE_NOT_VERBS = True     # ... for a thing's name only: a verb's one sense has its synonyms (follow)
ONLY_SENSE = True   # (5) tr-en 139 kaşağı "currycomb", its one meaning: the translator's "spoon" is no span of it


def _only_sense_lost(words, mine, lo, hi, claimed, tw, gloss="en"):
    """(5) A content unit of the chunk whose lexicon has ONE sense, claimed in the span only by words none of that
    sense's equivalents say (the translator's "spoon" for kaşağı "currycomb") -> True."""
    for i in mine:
        w = words[i]
        chose = (w.get("evidence") or {}).get("chose") or ""
        if w["unit"]["kind"] == "grammar" or not chose.startswith("sense:") or not w.get("equivalent"):
            continue
        if ONLY_SENSE_NOT_VERBS and (w.get("upos") in ("VERB", "AUX") or str(w["equivalent"]).startswith("to ")):
            continue                    # de 23.2 nachlaufen "to run after": a verb's one sense, said as "follow"
        one = lambda x: re.sub(r"[\W_]+", "", clean(x)).casefold()
        if any(one(a.get("equivalent") or "") != one(w["equivalent"]) for a in w.get("alts") or ()):
            continue                    # more than one meaning (currycomb, curry comb: one): the translation may choose
        ks = [k for k in range(lo, hi + 1) if i in claimed.get(k, set())]
        if not ks:
            continue
        mean = {y.casefold() for x in [w["equivalent"]] + [a.get("equivalent") or "" for a in w.get("alts") or ()]
                for y in re.findall(r"[^\W\d_]+", x)}
        if not any(tw[k] in mean or tw[k].rstrip("s") in mean or
                   (ONLY_SENSE_FORMS and any(_same(gloss, m, tw[k]) or (len(m) >= 5 and tw[k].startswith(m))
                                              for m in mean)) for k in ks):
            return True                 # (de 105.1 «elektrisch» "electric": the translation's "electrically" says it)
    return False


CLOSED_CLASS = False            # es-en 18 «Yo seré su madre»: ser and su, units of kind "word" nothing claims, never
                                # make a span lose a unit (diag-a's es-en trace: ser in 12 refused pieces, tener in 5,
                                # the determiners in 9); the class is data: the parse's DET / AUX, the source
                                # language's own auxiliaries (glossunits' recipe), a unit meaning only an auxiliary
                                # of the gloss language (tener "to have")


def _closed_class(gloss, w):
    """Is the word a unit of a closed grammatical class, whose meaning a span need not claim?"""
    if w.get("upos") in ("DET", "AUX"):
        return True
    try:
        import glossunits
        own = (glossunits.recipe(w.get("code")) or {}).get("auxiliaries") or () if w.get("code") else ()
        theirs = (glossunits.recipe(gloss) or {}).get("auxiliaries") or ()
    except Exception:          # noqa: BLE001  no recipe: only the parse says
        return False
    if w.get("lemma") in own:
        return True
    eq = re.sub(r"^to ", "", (w.get("equivalent") or "").strip().casefold())
    return bool(eq) and eq in theirs


GRAMMAR_EXPLAINS = False        # en-fr 28 «elle l'a remplie», 4 «Et j’aime les…»: the gloss language's small words
                                # in a span are explained by the chunk's own words that give them (their candidates,
                                # w["senses_any"], set-aside grammar ones included); an elided form by its two parts


def _chunk_gives(gloss, words, mine, token, stop):
    """Does a word of the chunk give the translation's word `token` (folded) -- every piece of it, an elided form
    cut by the gloss language's own table, being a stop word or a candidate of the chunk's words?"""
    pieces = [token.replace("’", "'")]
    try:
        import glossunits
        eli = (glossunits.recipe(gloss) or {}).get("elisions") or {}
    except Exception:          # noqa: BLE001
        eli = {}
    pre = next((p for p in sorted(eli, key=len, reverse=True) if pieces[0].startswith(p) and len(pieces[0]) > len(p)),
               None)
    if pre:
        pieces = [pre, eli[pre], pieces[0][len(pre):]]
    gives = set()
    for i in mine:
        w = words[i]
        texts = [w.get("equivalent") or ""] + [a.get("equivalent") or "" for a in w.get("alts") or ()] + \
            [x.get("text") or "" for x in w.get("senses_any") or ()]
        for t in texts:
            ws = t.casefold().replace("’", "'").split()
            if len(ws) == 1:
                gives.add(ws[0])
    def ok(x):
        return x in stop or x in gives
    if pre:                             # l'a: «l'» (or its full le) given, and «a» given or a stop word
        return (ok(pieces[0]) or ok(pieces[1])) and ok(pieces[2])
    return ok(pieces[0])


def _span_accept(gloss, words, mine, j, lo, hi, claimed, translation, tspans, tw, composed="", second=None,
                 taken=None, confirm=None):
    """The translation's words lo..hi as chunk j's gloss, under the span's rule: every content unit of the chunk in
    it, its verb, its negation, no word another chunk claims, no content word nothing of the chunk explains (unless
    the chunk translated alone agrees) -> the text, or None (`composed` stands)."""
    stop = _stop(gloss)
    mine_set = set(mine)
    if WHOLE_MEANING and not _span_whole(gloss, words, mine, lo, hi, tw):
        WHY_NO_SPAN["a meaning in part, or the chunk's modal outside"] += 1
        return None
    if SPAN_END and gloss == "en":      # (7) 126 "a meaningful song in": the span ends on the chunk's own words, never
        said_here = _own_said(words, mine)      # 57 «معتقد بود که»: که's "that" is the chunk's own
        while hi > lo and tw[hi] in SPAN_END_WORDS and not (claimed.get(hi, set()) & set(mine)) and \
                tw[hi] not in said_here:                                                # on a word that
            hi -= 1                                                                     # opens the next clause
    if (VERB_FITS or PERSON_AGREES) and gloss == "en" and \
            not _verb_fits(gloss, words, mine, tw[lo:hi + 1], person_only=not VERB_FITS):
        WHY_NO_SPAN["the span contradicts the verb's endings"] += 1
        return None
    if SAME_CLAUSE and not _same_clause(gloss, words, mine, lo, hi, translation, tspans, tw):
        WHY_NO_SPAN["the span leaves the chunk's clause"] += 1
        return None
    if ONLY_SENSE and _only_sense_lost(words, mine, lo, hi, claimed, tw, gloss):
        WHY_NO_SPAN["a word of one meaning said otherwise"] += 1
        return None
    verbs = [i for i in mine if _verbish(words[i])]
    content_units = [i for i in mine if words[i]["unit"]["kind"] != "grammar" and words[i].get("absorbed") is None
                     and words[i].get("marker") is None and not (CLOSED_CLASS and _closed_class(gloss, words[i]))]
    covered = {i for k in range(lo, hi + 1) for i in claimed.get(k, ()) if i in mine_set}
    confirmed = {}
    CONFIRMED.clear()
    for k in range(lo, hi + 1):
        who = claimed.get(k)
        if (who and not who & mine_set) or (taken and k in taken):
            # a word of another chunk's inside this span, or one an earlier chunk's span already says ("hand" in
            # يدها and in يد): the cut does not match
            WHY_NO_SPAN["another chunk's word inside"] += 1
            return None                 # a word of another chunk's inside this span: the cut does not match
        if not who and tw[k] not in stop:
            if GRAMMAR_EXPLAINS and _chunk_gives(gloss, words, mine, tw[k], stop):
                continue                # «elle», «l'a»: the chunk's she and it give them
            if confirm is not None and (len(confirm(k)) >= 2 or "same" in confirm(k)):
                confirmed[k] = sorted(confirm(k))
                continue                # two confirmations of different kinds: the word is the chunk's
            if _second_agrees(gloss, second, translation[tspans[lo][0]:tspans[hi][1]], covered, content_units):
                break
            WHY_NO_SPAN["a word nothing explains"] += 1
            return None                 # a content word nothing of this chunk explains
    if confirmed:                       # a confirmed word stands for a unit of the chunk no listed equivalent says
        left = [i for i in content_units if i not in covered and not (VERB_CLAIMED and i in verbs and
                                                                      _content(gloss, words[i]["equivalent"] or ""))]
        # (sein "to be": no content word to claim "was" with, so the confirmed word still stands for it: de 120.0)
        covered |= set(left[:len(confirmed)])
    if set(content_units) - covered and not _second_agrees(gloss, second, translation[tspans[lo][0]:tspans[hi][1]],
                                                           covered, content_units):
        WHY_NO_SPAN["a unit not in the span"] += 1
        for i in set(content_units) - covered:
            words[i]["span_blamed"] = True      # core's NO_SPAN_RECORD names it
        return None                     # a word of the chunk the span does not say
    if any(v not in covered for v in verbs if v in content_units):
        for v in verbs:
            if v in content_units and v not in covered:
                words[v]["span_blamed"] = True
        WHY_NO_SPAN["the verb not in the span"] += 1
        return None                     # Doktor geldi.: never "The doctor's" (a span never loses the chunk's verb)
    if VERB_CLAIMED and any(not _verb_claimed(gloss, words, v, lo, hi, claimed, tw) for v in verbs
                            if v in content_units and _content(gloss, words[v]["equivalent"] or "")):
        WHY_NO_SPAN["the verb claimed only by a piece of it"] += 1
        return None                     # «sie überrascht aus»: ausrufen's aus without its rief
    text = translation[tspans[lo][0]:tspans[hi][1]]
    if NEG_KEPT and any(words[i].get("neg") for i in mine) and _says_negation(gloss, text) is False:
        nxt = translation[tspans[hi + 1][0]:tspans[hi + 1][1]] if hi + 1 < len(tw) else ""
        if nxt and _says_negation(gloss, nxt) and not (claimed.get(hi + 1, set()) - mine_set) and \
                not (taken and hi + 1 in taken):
            hi += 1                     # artık genç + değildi: the translation's negation right after the span
            text = translation[tspans[lo][0]:tspans[hi][1]]
        elif not (gloss in NEG_IN_VERB and _says_negation(gloss, translation) is False):
            WHY_NO_SPAN["the chunk's negation not in the span"] += 1
            return None                 # «viel Zweifel» for "There wasn't much doubt": never the meaning reversed
    if composed and NEGATION.search(composed) and not NEGATION.search(text):
        WHY_NO_SPAN["a negation not in the span"] += 1
        return None                     # Non penso: never "think"
    sub = next((x for x in SUB_WORDS.get(gloss, ()) if composed.casefold().startswith(x + " ")), None) \
        if composed else None
    if sub:                             # Kapıyı açarken: never "you open the door" (a clause translated alone)
        say = CARRY_KEYS.get(gloss, {}).get(sub, {sub}) | {sub}
        if not any(" ".join(t.casefold() for t in tw[k:min(k + len(x.split()), hi + 1)]) == x
                   for x in say for k in range(lo, hi + 1)):
            WHY_NO_SPAN["a subordinator not in the span"] += 1
            return None                 # "When" outside it: the clause alone chose its own subject
    if composed and len(text.split()) * 2 < len(composed.split()):
        WHY_NO_SPAN["much shorter"] += 1
        return None                     # the span says much less than the chunk's words
    # a span that starts at its verb says the verb's subject where the chunk's phrase does ("they learn")
    first = composed.split()[0] if composed else ""
    if verbs and first in ("I", "you", "he/she", "we", "they") and tw[lo] not in VERB_LEADS.get(gloss, ()) and \
            any(lo in claimed and v in claimed[lo] for v in verbs):
        if tw[lo] in PREPOSITIONS.get(gloss, ()) or tw[lo] in PARTICLES.get(gloss, ()):
            WHY_NO_SPAN["the verb not in the span"] += 1
            return None                 # خارج شدند: "they out of the school", the verb's own word left behind
        text = first + " " + text
    if j > 0 and text[:1].isupper() and text.split()[0].casefold() in stop and text.split()[0] != "I":
        text = text[:1].lower() + text[1:]
    if taken is not None:
        taken.update(range(lo, hi + 1))
    if text.casefold() == translation[tspans[lo][0]:tspans[hi][1]].casefold():
        _span_from_note(text, translation, tspans[lo][0], tspans[hi][1])
    for k in range(lo, hi + 1):         # a word glossagree made the chunk's claim says how
        if (translation, k) in AGREED and claimed.get(k, set()) & mine_set and k not in confirmed:
            confirmed[k] = AGREED[(translation, k)]
    CONFIRMED.update({tw[k]: v for k, v in confirmed.items()})
    return text


# --- judge(): what makes a SHARE of the translation (lane A's division, glossdistribute) stand alone as the chunk's
# --- gloss.  One mechanism for every language; what differs is data (the gloss language's subjects, determiners).
# --- The dictionary votes, it never vetoes: a share word no unit explains stays unless a neighbour's unit claims it
# --- and the division holds it weakly for this chunk.
# --- Every rule OFF until it passes ALONE (coordinator, 2026-12-24): read on the development 150 of it tr fr de es,
# --- 62 changes, two blind readers: (d) JUDGE_CHOOSE 53 changes, wrong 16->6 / 15->6, falling in every pair, but 10
# --- worse for both readers; (a) edge in 1, (b) edge out 1 (with d), (c) subject 5, article 2: wrong 0->0 (flat).
# --- With every switch off judge() is lane A's proposal as given (the stronger share), two stretches as two pieces.
JUDGE_EDGES = False      # (12b) an edge word comes in where it answers a unit the share leaves unanswered; an edge
#                         word answering none of the chunk's units and held more strongly by its runner-up goes out
JUDGE_SUBJECT = False    # the subject the chunk's verb's person says, standing just before the share (it 29, 67)
JUDGE_ARTICLE = False    # the gloss language's determiner just before the share, for the chunk's own article (it 136)
JUDGE_CHOOSE = False     # between the translators' shares: the one answering more of the chunk's units
JUDGE_PARTICLES = {"en": {"out", "up", "down", "off", "on", "in", "away", "back", "over", "around", "through",
                           "about", "along"}}   # a verb's particle may close a share (pull out); no other small word
JUDGE_SENSE = False     # (A) a sure unit (one sense, read exact or by the parse) the share leaves unsaid, where one
#                         content word of the share is explained by nothing: that word becomes the dictionary's
#                         meaning (tr 139 "spoon" -> "currycomb"); never from an own dictionary's definition words.
#                         Measured (development 150 of it tr fr de es, 2026-12-24, my reading against the readers'
#                         copies): fires 23, right about 6 (currycomb, breath, hatefully, hall, disgust): the
#                         dictionary lacks the share's synonym (shore: bank, pleased: way, servants: employed): OFF
JUDGE_SENSE_SOURCES = ("bilingual", "en")
JUDGE_PERSON = False    # (H) the share's subject pronoun against the verb's parsed person: the pronoun the verb says
#                         (tr "diye sordum" "he asked" -> "I asked"), its auxiliary agreeing (JUDGE_AGREE).
#                         Measured as above: fires once, wrong (de 46.2 "we move" -> "they move"): OFF
JUDGE_PRONOUN = {"en": {("1", "sing"): "I", ("1", "plur"): "we", ("2", "sing"): "you", ("2", "plur"): "you",
                        ("3", "plur"): "they"}}
JUDGE_AGREE = {"en": {("is", "I"): "am", ("is", "we"): "are", ("is", "you"): "are", ("is", "they"): "are",
                      ("am", "we"): "are", ("am", "you"): "are", ("am", "they"): "are",
                      ("are", "I"): "am", ("was", "we"): "were", ("was", "you"): "were", ("was", "they"): "were",
                      ("were", "I"): "was", ("has", "I"): "have", ("has", "we"): "have", ("has", "you"): "have",
                      ("has", "they"): "have", ("does", "I"): "do", ("does", "we"): "do", ("does", "you"): "do",
                      ("does", "they"): "do", ("doesn't", "I"): "don't", ("doesn't", "we"): "don't",
                      ("doesn't", "you"): "don't", ("doesn't", "they"): "don't", ("isn't", "we"): "aren't",
                      ("isn't", "you"): "aren't", ("isn't", "they"): "aren't", ("wasn't", "we"): "weren't",
                      ("wasn't", "you"): "weren't", ("wasn't", "they"): "weren't"}}
JUDGE_AUX = {"en": {"could", "would", "can", "will", "shall", "should", "may", "might", "must", "do", "does", "did",
                    "was", "were", "is", "are", "am", "has", "have", "had", "used"}}
JUDGE_ARTICLES = {"en": {"the", "a", "an", "my", "your", "his", "her", "its", "our", "their"}}
JUDGE_CHOOSE_SCORE = False      # (d') the choice's count less the share's words no unit names, a word said twice,
#                                 a name said as a common word (traced from the ten worse chunks, 2026-12-24)
JUDGE_CHOOSE_NEAR = 0.0         # (d') the other translator chosen only within this much of the stronger's strength
#                                 (hi 60, 73, 85: 0.83 against 0.38, 0.48, 0.33); 0 = no bound
JUDGE_SUBJECTS = {"en": {"i": ("1", "sing"), "we": ("1", "plur"), "you": ("2", None), "he": ("3", "sing"),
                         "she": ("3", "sing"), "it": ("3", "sing"), "they": ("3", "plur")}}


def _jfeats(w):
    f = {str(k).casefold(): str(v).casefold() for k, v in (w.get("feats") or {}).items()}
    return f.get("person"), (f.get("number") or "")[:4] or None


def _unit_texts(w):
    out = [w.get("equivalent") or ""]
    out += [a.get("equivalent") or "" for a in w.get("alts") or ()]
    out += [x.get("text") or "" for x in w.get("senses_any") or ()]
    return [t for t in dict.fromkeys(out) if t.strip()]


def _answers(gloss, w, tw, tcase=None):
    """The translation's word places a unit of the chunk names: a content word of any of its meanings (the
    dictionary's, uncapped), a small word for a grammar unit whose meaning is that word, a name's own spelling."""
    got = set()
    if w.get("name") or (w.get("unit") or {}).get("kind") == "name" or (w.get("evidence") or {}).get("chose") == "name":
        surface = " ".join((w.get("unit") or {}).get("words") or w.get("words") or ())
        for k, t in enumerate(tcase or tw):
            if t[:1].isupper() and (t.casefold() == surface.casefold() or _name_like(surface, t)):
                got.add(k)
    for text in _unit_texts(w):
        want = _content(gloss, text)
        if not want:                # «il» "the", «di» "of": the small word itself
            want = [x for x in re.findall(r"[^\W_]+(?:['’][^\W_]+)?", clean(text).casefold())][:1]
            got |= {k for k, b in enumerate(tw) if want and b == want[0]}
            continue
        for a in want:
            got |= {k for k, b in enumerate(tw) if _same(gloss, a, b)}
    return got


def _share_places(sh):
    out = []
    for lo, hi in sh.get("stretches") or ():
        out += list(range(lo, hi + 1))
    return out


JUDGE_NEIGHBOUR_EDGES = False    # lane A's division seldom leaves a word to nobody: a word just outside the share that
#                                 a neighbour holds may come in too, only by the rules below (a unit names it, the
#                                 verb's subject, the article's determiner)


def _judge_inputs(translations, shares):
    """glossdistribute's real form -> the form judge() reads.  translations {provider: text} -> [{"by", "text",
    "spans", "tw"}]; a share with "per_word" (stretches in character offsets, nobody_at_edges) -> stretches as word
    places, "words" [{"k", "strength", "runner_up": [chunk, strength]}], "edges" the word places touching it."""
    if isinstance(translations, dict):
        translations = [{"by": by, "text": t, "spans": [tuple(x) for x in _tspans(t)]}
                        for by, t in translations.items() if t]
    for t in translations:
        t.setdefault("tw", [t["text"][a:b].casefold() for a, b in t["spans"]])
    out = {}
    for by, sh in (shares or {}).items():
        if "per_word" not in sh:
            out[by] = sh
            continue
        ks = sorted(x["k"] for x in sh.get("per_word") or ())
        runs = []
        for k in ks:
            if runs and k == runs[-1][1] + 1:
                runs[-1][1] = k
            else:
                runs.append([k, k])
        t = next((x for x in translations if x["by"] == by), None)
        n = len(t["spans"]) if t else 0
        edges = {x["k"] for x in sh.get("nobody_at_edges") or ()}
        if JUDGE_NEIGHBOUR_EDGES:
            edges |= {k for a, b in runs for k in (a - 1, b + 1) if 0 <= k < n and k not in ks}
        out[by] = {"stretches": runs, "text": sh.get("text") or "", "strength": sh.get("strength"),
                   "unexpressed": sh.get("unexpressed"), "edges": sorted(edges),
                   "nobody": sorted(x["k"] for x in sh.get("nobody_at_edges") or ()),
                   "words": [{"k": x["k"], "strength": x.get("s"), "runner_up": [x.get("runner_up"),
                                                                                 x.get("runner_up_s")]}
                             for x in sh.get("per_word") or ()]}
    return translations, out


JUDGE_SMALL_POS = ("PUNCT", "DET", "AUX", "ADP", "CCONJ", "SCONJ", "PART")
JUDGE_UNNAMED_MEANINGS = 6


def _unnamed(w):
    """A content unit of the chunk no word of the share names, for the doubt record (the dictionary's silence doubles
    a share's wrong rate, lane A: 21 % against 8 %) -> {"lemma", "upos", "certainty", "meanings": [{"text",
    "source"}]}: its dictionary meanings, the bilingual and gloss-language ones first, an own dictionary's
    definitions last (never a sure fact), at most JUDGE_UNNAMED_MEANINGS."""
    order = {"bilingual": 0, "en": 1, "corpus": 2, "own": 3}
    ms = sorted((x for x in w.get("senses_any") or () if x.get("text") and not x.get("filtered")),
                key=lambda x: order.get(x.get("source"), 2))
    seen, out = set(), []
    for x in ms:
        t = clean(x["text"])
        if t and t.casefold() not in seen:
            seen.add(t.casefold())
            out.append({"text": t, "source": x.get("source") or ""})
        if len(out) >= JUDGE_UNNAMED_MEANINGS:
            break
    return {"lemma": w.get("lemma"), "upos": w.get("upos"), "certainty": (w.get("unit") or {}).get("certainty")
            or w.get("certainty"), "meanings": out}


def judge(code, gloss, chunk, words, shares, translations):
    """A share of the translation made to stand alone as the chunk's gloss.  chunk: the chunk's text; words: the
    chunk's words (glossing's WordChoice: unit, lemma, upos, equivalent, alts, senses_any, feats); shares: {by:
    {"j", "stretches": [[lo, hi]] word places, "text", "strength", "unexpressed", "units": {i: [places]} (else
    found here), "edges": [unowned places touching the share], "words": [{"k", "strength", "runner_up": [chunk,
    strength] | None}]}}; translations: [{"by", "text", "spans", "tw"}] -> {"line", "outcome" ("stand", "repair",
    "refuse"), "by", "share", "strength", "why": [...], "repairs": [{"fact", "at", "word"}], "blamed": [lemmas]}."""
    translations, shares = _judge_inputs(translations, shares)
    trs = {t["by"]: t for t in translations}
    cands = []
    for by, sh in shares.items():
        t = trs.get(by) or (translations[0] if len(translations) == 1 else None)
        places = _share_places(sh)
        if sh.get("unexpressed") or not places or t is None:
            continue
        tw = t.get("tw") or [t["text"][a:b].casefold() for a, b in t["spans"]]
        tcase = [t["text"][a:b] for a, b in t["spans"]]
        given = sh.get("units")
        ans = {i: (set(given.get(i) or given.get(str(i)) or ()) if given is not None else _answers(gloss, w, tw, tcase))
               for i, w in enumerate(words)}
        have = set(places)
        repairs, why = [], []
        strength = {x["k"]: x for x in sh.get("words") or ()}
        edges = set(sh.get("edges") or ())
        nobody = set(sh["nobody"]) if "nobody" in sh else edges     # a small word comes in from nobody only
        if JUDGE_EDGES:
            for _ in range(3):      # trim: an edge word no unit of mine names, held more strongly elsewhere
                changed = False
                for k in (min(have), max(have)):
                    if len(have) < 2 or k not in have or any(k in a for a in ans.values()) or \
                            tw[k] in _stop(gloss) or tw[k] in JUDGE_SUBJECTS.get(gloss, ()):
                        continue    # a small word, a subject: the chunk's grammar may say it
                    x = strength.get(k) or {}
                    ru = x.get("runner_up")
                    if ru and ru[1] is not None and x.get("strength") is not None and ru[1] > x["strength"]:
                        have.discard(k)
                        repairs.append({"fact": "edge out", "at": k, "word": tcase[k]})
                        changed = True
                if not changed:
                    break
            for i, w in enumerate(words):   # extend: an unanswered unit named by the word just outside
                if ans[i] & have:
                    continue
                for k in (min(have) - 1, max(have) + 1):
                    a, b = sorted((k, min(have) if k < min(have) else max(have)))
                    if k in ans[i] and 0 <= k < len(tw) and k in edges and \
                            not re.search(r"[,;:.!?…—]", t["text"][t["spans"][a][1]:t["spans"][b][0]]):
                        if tw[k] in _stop(gloss) and k not in nobody:
                            continue
                        if tw[k] in _stop(gloss) and k > max(have) and (tw[k] not in JUDGE_PARTICLES.get(gloss, ()) or not any(
                                max(have) in ans[v] for v, x in enumerate(words) if x.get("upos") in ("VERB", "AUX"))):
                            continue    # a trailing small word only as a verb's particle (pull out), never after
                        have.add(k)     # an adjective (de 19.6 "incomprehensible to")
                        repairs.append({"fact": "edge in", "at": k, "word": tcase[k]})
                        break
        lo = min(have)
        if JUDGE_SUBJECT and lo - 1 in edges and gloss in JUDGE_SUBJECTS:
            subj = JUDGE_SUBJECTS[gloss].get(tw[lo - 1])
            for i, w in enumerate(words):
                person, number = _jfeats(w)
                if not person or w.get("upos") not in ("VERB", "AUX") or not (ans[i] & have):
                    continue
                if any(tw[k] in JUDGE_SUBJECTS[gloss] for k in have) or \
                        (min(ans[i] & have) != lo and tw[lo] not in JUDGE_AUX.get(gloss, ())):
                    break           # the share has a subject, or does not open on the verb
                if subj and subj[0] == person and (subj[1] is None or number is None or subj[1] == number):
                    have.add(lo - 1)
                    repairs.append({"fact": "subject", "at": lo - 1, "word": tcase[lo - 1]})
                break
        lo = min(have)
        dets = DETERMINERS.get(gloss) or set()
        if JUDGE_ARTICLE and lo - 1 in edges and tw[lo - 1] in JUDGE_ARTICLES.get(gloss, ()) and tw[lo] not in dets:
            if any(w.get("upos") == "DET" and not (ans[i] & have) for i, w in enumerate(words)) and any(
                    lo in ans[i] for i, w in enumerate(words) if w.get("upos") in ("NOUN", "PROPN", "ADJ")):
                have.add(lo - 1)
                repairs.append({"fact": "article", "at": lo - 1, "word": tcase[lo - 1]})
        swap = {}                   # word place -> the word said instead
        if JUDGE_SENSE:
            sure = [i for i, w in enumerate(words) if w.get("upos") in ("NOUN", "ADJ", "ADV") and not ans[i] & have
                    and w.get("senses_one") and w.get("certainty") in ("exact", "parse")]
            loose = [k for k in have if tw[k] not in _stop(gloss) and not any(k in a for a in ans.values())
                     and re.match(r"[^\W\d_]", tw[k])]
            if len(sure) == 1 and len(loose) == 1:
                w = words[sure[0]]
                mean = next((x["text"] for x in w.get("senses_any") or () if x.get("source") in JUDGE_SENSE_SOURCES
                             and not x.get("filtered")), None)
                mean = clean(mean) if mean else None
                if mean and len(mean.split()) <= 2:
                    if (dict((str(a).casefold(), str(b).casefold()) for a, b in (w.get("feats") or {}).items())
                            .get("number", "")[:4] == "plur") and gloss == "en":
                        mean = _form(gloss, mean, "noun", {"plural"}) or mean + "s"
                    k = loose[0]
                    swap[k] = mean
                    repairs.append({"fact": "sense", "at": k, "word": "%s -> %s" % (tcase[k], mean)})
        if JUDGE_PERSON and gloss in JUDGE_PRONOUN:
            for i, w in enumerate(words):
                person, number = _jfeats(w)
                if not person or w.get("upos") not in ("VERB", "AUX") or w.get("certainty") not in ("exact", "parse") \
                        or not (ans[i] & have):
                    continue
                v = min(ans[i] & have)
                k = next((q for q in sorted(have) if q < v and tw[q] in JUDGE_SUBJECTS[gloss]), None)
                if k is None or not all(q in have for q in range(k, v)):
                    break
                said = JUDGE_SUBJECTS[gloss][tw[k]]
                if said[0] == person and (said[1] is None or number is None or said[1] == number):
                    break
                want = JUDGE_PRONOUN[gloss].get((person, number))
                if not want:
                    break
                swap[k] = want if k > min(have) or not tcase[k][:1].isupper() or want == "I" else want[:1].upper() + want[1:]
                if k + 1 in have:
                    agree = JUDGE_AGREE.get(gloss, {}).get((tw[k + 1], want))
                    if agree:
                        swap[k + 1] = agree
                repairs.append({"fact": "person", "at": k, "word": "%s -> %s" % (tcase[k], want)})
                break
        ks, runs = sorted(have), []
        for k in ks:                # a share in two stretches is said as two pieces, never with the words between
            if runs and k == runs[-1][1] + 1:
                runs[-1][1] = k
            else:
                runs.append([k, k])
        def piece(a, b):
            if not any(a <= k <= b for k in swap):
                return t["text"][t["spans"][a][0]:t["spans"][b][1]]
            out, at = [], t["spans"][a][0]
            for k in range(a, b + 1):
                x, y = t["spans"][k]
                out.append(t["text"][at:x] + (swap.get(k, t["text"][x:y])))
                at = y
            return "".join(out)
        line = " ".join(piece(a, b) for a, b in runs)
        content = [i for i, w in enumerate(words) if w.get("upos") not in JUDGE_SMALL_POS]
        said = sum(1 for i in content if ans[i] & have)
        if JUDGE_CHOOSE_SCORE:      # a literal or padded share must not win by counting: words no unit names and a
            named = set().union(*[a for a in ans.values()]) if ans else set()   # content word said twice cost
            cw = [tw[k] for k in have if tw[k] not in _stop(gloss) and re.match(r"[^\W\d_]", tw[k])]
            said -= sum(1 for k in have if tw[k] not in _stop(gloss) and re.match(r"[^\W\d_]", tw[k])
                        and k not in named) + (len(cw) - len(set(cw)))
            said -= sum(1 for i in content if words[i].get("upos") == "PROPN" and ans[i] & have and not any(
                tcase[k][:1].isupper() for k in ans[i] & have))     # a name said as a common word (Sona: gold)
        if not said and content:
            why.append("no unit of the chunk named")
        cands.append({"by": by, "line": line, "said": said, "strength": sh.get("strength") or 0.0,
                      "repairs": repairs, "why": why, "share": sh.get("text") or "",
                      "blamed": [words[i].get("lemma") for i in content if not ans[i] & have],
                      "unnamed": [_unnamed(words[i]) for i in content if not ans[i] & have],
                      "silent": bool(content) and not said})
    if not cands:
        return {"line": None, "outcome": "refuse", "by": None, "share": None, "strength": None,
                "why": ["no translator says the chunk"], "repairs": [], "blamed": [],
                "unnamed": [_unnamed(w) for w in words if w.get("upos") not in JUDGE_SMALL_POS], "silent": True}
    top = max(cands, key=lambda c: c["strength"])
    key = (lambda c: (c["said"], c["strength"])) if JUDGE_CHOOSE else (lambda c: c["strength"])
    near = [c for c in cands if not JUDGE_CHOOSE_NEAR or top["strength"] - c["strength"] <= JUDGE_CHOOSE_NEAR]
    best = max(near, key=key)
    out = "repair" if best["repairs"] else "stand"
    why = best["why"] + (["%s names more of the chunk than %s" % (best["by"], top["by"])] if best is not top else [])
    return {"line": best["line"], "outcome": out, "by": best["by"], "share": best["share"],
            "strength": best["strength"], "why": why, "repairs": best["repairs"], "blamed": best["blamed"],
            "unnamed": best["unnamed"], "silent": best["silent"]}


# --- from glossing.py, the second move (2026-12-24): the writer's guards, the span switches' defaults, the part
# --- gloss (_compose_parts and its borrowing), the division of the translation (_divide, DIVIDE_MODE, the claims it settles)
WRITE_GUARDS = {"negation": True, "other": True, "units": False, "shorter": False, "names": True, "vulgar": True}
# step 4c, measured on step 4's readers (the written glosses each would refuse): the negation 3 wrong of 3, another
# chunk's word 1.5 wrong of 2; a unit not said refused 26 right and 25 usable against 29 wrong, much shorter 3 good of
# 3: those two are off
EXPLETIVE_NEG = re.compile(r"(?i)\b(?:finch[éè]|prima che|a meno che) non\b|\bnon vedo l['’]ora\b")
# a negation the source writes that negates nothing (finché non sono andato "until I went"): no negation to keep


def _written_guards(gloss, written, composed, units, others, agree, chunk="", translation=None):
    """Step 4c: why a written gloss is not this chunk's, or None.  `units`: the chunk's units ({"kind", "meanings"}),
    `others`: the folded translation words the division gives to other chunks and to none of this one, `agree(unit,
    word)`: glossagree's kinds by which word agrees with that unit's meanings, or None.  The span's own guards: the
    chunk's negation kept, every content unit said (a word that is a form of one of its meanings, or agrees with one
    by `same` or two kinds), not much shorter than the composed gloss; and no content word that is another chunk's
    and no unit's of this one."""
    stop = _stop(gloss)
    ws = [x.casefold() for x in re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", str(written))]
    content = [x for x in ws if x not in stop]

    def small(u):                       # a unit whose meanings are only small words ("all", "these"): said word for word
        return [m for t in u.get("meanings") or () for m in re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", t.casefold())
                if m != "to"]

    def says(u, x):
        if any(_same(gloss, m, x) or _same(gloss, x, m) for t in u.get("meanings") or () for m in _content(gloss, t)):
            return True
        if not any(_content(gloss, t) for t in u.get("meanings") or ()) and x in small(u):
            return True
        if agree is not None:
            k = set(agree(u, x) or ())
            return "same" in k or len(k) >= 2
        return False
    if WRITE_GUARDS.get("vulgar"):
        x = _unmeant_vulgar(gloss, written, units)
        if x:
            return "a vulgar word no unit means: %s" % x
    if WRITE_GUARDS.get("names") and translation is not None:
        x = _misspelt_name(written, translation, composed, gloss)
        if x:
            return "a name not as the translation writes it: %s" % x
    if WRITE_GUARDS.get("negation") and composed and NEGATION.search(composed) and \
            not NEGATION.search(str(written)) and not EXPLETIVE_NEG.search(chunk or ""):
        return "a negation dropped"
    if WRITE_GUARDS.get("units"):
        for u in units or ():
            if u.get("kind") == "grammar" or not small(u):
                continue                # a grammar word, a name: said by the form, not by a word
            if not any(says(u, x) for x in ws):
                return "a unit not said: %s" % (u.get("meanings") or [""])[0]
    if WRITE_GUARDS.get("shorter"):
        if composed and len(ws) * 2 < len(composed.split()):
            return "much shorter"
    if WRITE_GUARDS.get("other"):
        for x in content:
            if any(_same(gloss, x, o) or _same(gloss, o, x) for o in others or ()) and \
                    not any(says(u, x) for u in units or ()):
                return "another chunk's word: %s" % x
    return None

EDGE_WORDS = True
VERB_FITS = False         # (7) a span contradicting the chunk's verb's endings is not taken: composed instead
PERSON_AGREES = True      # Design 1, switch 2 (tr 130 "I never left" for -k, de 118.5): VERB_FITS's refusal of a span
#                           whose subject the verb's endings deny, alone: the next span or a part gloss stands, never
#                           VERB_FITS's composed retry without the borrowed words (it lost fa 25)
SPAN_END = True          # (7) a span ends on the chunk's own words, not on the next clause's first (in, and, that)
WHOLE_MEANING = True     # rule 3 (29): a meaning of several words matches whole; the chunk's modal inside the span
WHOLE_MOSTLY = True      # ... and refuses only a span mostly made of that meaning's piece (de 23.2, 117.1, 120.0)
COMPLETE_OWN_MEANINGS = True    # A2 adds no pronoun whose other meaning the span already says (they / she)
IDIOM_KINDS = ("idiom", "compound-verb", "split-verb", "phrase", "proverb")
BORROW = True           # (b) a word the translation says, in the translation's words
BORROW_ORDER = True     # the borrowed words in the translation's order
JOIN_PARTS = True       # (a) neighbouring borrowed words joined into one part of the translation


BORROWED_LEAD = False           # es-en 2.17 "in about her bosom", 35.9 "achieved about her wish": a closed-class
                                # unit's composed part is not said beside a borrowed part that opens with the gloss
                                # language's own determiner for it (DETERMINERS), which no unit claims


def _compose_parts(code, gloss, mine, words, order, said, translation, tspans, tw, claimed_all):
    """The chunk's phrase in parts: each word as said, a word the translation says in the translation's words (b),
    neighbouring ones joined (a), nothing said twice -> (parts, changed): changed, a borrowed part changed words."""
    parts, lent = [], []
    part_unit = []                      # the unit each part says (a joined part: its last unit)
    borrowed = {}
    said_before = dict(said)
    if translation and BORROW:      # a word the translation says takes the translation's own words for it
        for i in order:
            if not said.get(i) or words[i].get("shaped"):
                continue                # said by the learner's rules (the table of Slytherin; the stone of the
                                        # trough, its owner inside it): never taken apart by a borrowing
            got_b = _borrow(gloss, words, i, translation, tspans, tw, claimed_all, said.get(i) or "")
            if got_b:
                said[i], borrowed[i] = got_b[0], got_b[1]
                sub = next((x for x in SUB_WORDS.get(gloss, ()) if (said_before.get(i) or "").startswith(x + " ")),
                           None)
                if sub and not said[i].casefold().startswith(sub):
                    said[i] = sub + " " + said[i]       # uyurken: "while" + the translation's "was sleeping"
    seq = [i for i in glossorder.order(code, gloss, order, words, said, borrowed=set(borrowed)) if said.get(i)]
    import glossphrase
    if borrowed and BORROW_ORDER and (len(borrowed) == len(seq) or
                                      languages.get_or_default(code).code.split(".")[0] not in glossphrase.VERB_FINAL):
        # the borrowed words in the translation's order, in the slots they hold; a verb-final chunk with words
        # still composed keeps its composed order (never "a week my mother before")
        slots = [n for n, i in enumerate(seq) if i in borrowed]
        for n, i in zip(slots, sorted((i for i in seq if i in borrowed), key=lambda i: borrowed[i][0])):
            seq[n] = i
    idx = []
    for n, i in enumerate(seq):
        prev = seq[n - 1] if n else None
        if JOIN_PARTS and prev in borrowed and i in borrowed and parts and \
                _joinable(gloss, borrowed[prev], borrowed[i], translation, tspans, tw, claimed_all, set(mine)):
            joined_text = translation[tspans[borrowed[prev][0]][0]:tspans[borrowed[i][1]][1]]
            sub = next((x for x in SUB_WORDS.get(gloss, ()) if (parts[-1] + " " + said[i]).casefold().startswith(x + " ")
                        or said[i].casefold().startswith(x + " ")), None)
            if sub and not joined_text.casefold().startswith(sub):
                joined_text = sub + " " + joined_text           # açarken: "while" + "opening the door"
            parts[-1] = joined_text
            borrowed[i] = (borrowed[prev][0], borrowed[i][1])
            lent[-1] = True
            continue
        parts.append(said[i])
        lent.append(i in borrowed)
        idx.append(i)
        part_unit.append(i)
    if len(idx) == len(parts) and len(parts) > 1:   # the subordinator before its converb's subject, where the
        sub = next((x for x in SUB_WORDS.get(gloss, ()) if parts[-1].startswith(x + " ")), None)   # chunk is that
        if sub and all(not _verbish(words[i]) and (_is_subject(words[i]) or words[i]["unit"]["kind"] == "name")
                       for i in idx[:-1]):                                      # clause: while Dadaruh was asleep
            parts[0] = sub + " " + parts[0]
            parts[-1] = parts[-1][len(sub) + 1:]
    if borrowed:                    # a word a borrowed part already says is not said again beside it
        words_of = [re.findall(r"\w+", x.casefold()) for x in parts]
        keep = []
        for n, x in enumerate(parts):
            mine_w = words_of[n]
            if mine_w and any(m != n and lent[m] and len(words_of[m]) > len(mine_w) and
                              all(t in words_of[m] for t in mine_w) for m in range(len(parts))):
                continue                # (never a borrowed "his aunt" beside a composed "his husband of … aunt")
            content = [t for t in mine_w if t not in _stop(gloss) and len(t) >= 3]
            if not lent[n] and content and all(any(u.startswith(t) or t.startswith(u) and len(u) >= 3
                                                   for m in range(len(parts)) if lent[m] for u in words_of[m])
                                               for t in content):
                continue                # "he has eaten" beside a borrowed "worm-eaten teeth" (کرم‌خورده, split
                                        # by the units): what the translation's words say once
            dets = DETERMINERS.get(gloss, set())
            if not lent[n] and len(mine_w) == 1 and mine_w[0] in dets and n + 1 < len(parts) and lent[n + 1] and \
                    words_of[n + 1][:1] and words_of[n + 1][0] in dets:
                continue                # "this" beside a borrowed "these shiny": the translation's own article
            if BORROWED_LEAD and not lent[n] and n < len(part_unit) and \
                    _closed_class(gloss, words[part_unit[n]]) and n + 1 < len(parts) and lent[n + 1] and \
                    words_of[n + 1][:1] and words_of[n + 1][0] in dets and \
                    words_of[n + 1][0] not in words_of[n]:
                continue                # su "about" beside a borrowed "her bosom": the translation's "her" says su
            keep.append(x)
        parts = keep
    changed = any(said_before.get(i, "").casefold() != said.get(i, "").casefold() for i in borrowed)
    return parts, changed



def _claimed_all(gloss, words, translation, tspans, tw):
    """{translation word index: {word indexes that claim it}} for the whole sentence."""
    tcase = [translation[a:b] for a, b in tspans]
    claimed = {}
    for i, w in enumerate(words):
        if w["unit"]["kind"] == "grammar" or w.get("marker") is not None or w.get("absorbed") is not None:
            continue
        for k in _claims(gloss, w, tw, tcase):
            claimed.setdefault(k, set()).add(i)
    return claimed



def _borrow(gloss, words, i, translation, tspans, tw, claimed, said):
    """The translation's own words for word i (its tense, number, article: "walked away", "the letters"), where the
    word claims them alone, they stand together, and the lexicon's sense is what they say -> (text, (lo, hi)) or
    None.  The auxiliaries and the article just before go with them; a pronoun only where the word says its
    subject."""
    w = words[i]
    if w["unit"]["kind"] == "grammar" or w.get("marker") is not None or w.get("absorbed") is not None or \
            not w["equivalent"]:
        return None
    ks = sorted(k for k, who in claimed.items() if i in who)
    if not ks or ks[-1] - ks[0] > 2 or any(claimed[k] != {i} for k in ks):
        return None
    if any(k not in ks and claimed.get(k) for k in range(ks[0], ks[-1] + 1)):
        return None
    lo, hi = ks[0], ks[-1]

    def joined(k):
        return not translation[tspans[k][1]:tspans[k + 1][0]].strip()
    verb = _verbish(w)
    pron = {"i", "you", "he", "she", "it", "we", "they", "io", "tu", "lui", "lei", "noi", "voi", "loro"}
    says_subject = said.split()[:1] and said.split()[0] in ("I", "you", "he/she", "we", "they", "io", "tu", "lui/lei",
                                                           "noi", "voi", "loro")
    leads = VERB_LEADS.get(gloss, set()) if verb else LEADS.get(gloss, set())
    while lo > 0 and lo - 1 not in claimed and joined(lo - 1) and tw[lo - 1] in leads and hi - lo < 5 and \
            (tw[lo - 1] not in pron or says_subject):
        lo -= 1
    text = translation[tspans[lo][0]:tspans[hi][1]]
    if all(t.casefold() in pron or t.casefold() in leads for t in re.findall(r"\w+", text)):
        return None                     # "they" for خارج شدند: the verb would be lost, only its person said
    small = _stop(gloss) | PREPOSITIONS.get(gloss, set()) | leads | SMALL_WORDS.get(gloss, set())
    if all(t.casefold() in small for t in re.findall(r"\w+", text)) and \
            any(t.casefold() not in small for t in re.findall(r"\w+", said or "")):
        return None                     # "like" for saat gibi (like clockwork), "to" for tımar etmek: the
                                        # translation's small words never stand for a word that has a meaning
    if not _keeps_said(said, text):
        return None                     # the translation's words drop what the endings said (his, was, not)
    if re.search(r"['’]s$", text) and not re.search(r"['’]s\b|\bof\b", said or ""):
        return None                     # "The doctor's" (doctor is): a genitive the word's endings do not say
    if lo == 0 and text.split()[0].casefold() in _stop(gloss) and text.split()[0] != "I":
        text = text[:1].lower() + text[1:]      # the sentence's capital, not the word's
    return text, (lo, hi)

# The grammar words a composed phrase says that borrowed words must say too: a person's possessive (his and her
# are one: the Persian -aš is either), a tense's auxiliary, a negation.
KEEP = {"en": {"my": "my", "your": "your", "his": "3", "her": "3", "its": "3", "his/her": "3", "our": "our",
               "their": "their", "not": "not", "no": "not", "n't": "not", "was": "past", "were": "past",
               "had": "had", "will": "will", "would": "would", "could": "could", "i": "I", "we": "we",
               "they": "they", "he/she": "3s", "he": "3s", "she": "3s"},
        "it": {"mio": "mio", "mia": "mio", "tuo": "tuo", "tua": "tuo", "suo": "3", "sua": "3", "nostro": "nostro",
               "loro": "loro", "non": "non"}}


def _keeps_said(said, text):
    want = {KEEP["en"].get(x) or KEEP["it"].get(x) for x in said.casefold().replace("n't", " not").split()} - {None}
    have = {KEEP["en"].get(x) or KEEP["it"].get(x) for x in text.casefold().replace("n't", " not").split()} - {None}
    return want <= have



def _joinable(gloss, a, b, translation, tspans, tw, claimed, mine):
    """Two borrowed parts of one chunk that the translation says together, with only grammar words of this chunk
    or nothing between them."""
    if b[0] <= a[1]:
        return False
    stop = _stop(gloss)
    for k in range(a[1] + 1, b[0]):
        who = claimed.get(k)
        if who and not who <= mine or not who and tw[k] not in stop:
            return False
    return not re.search(r"[.,;:!?]", translation[tspans[a[1]][1]:tspans[b[0]][0]]) and b[0] - a[1] <= 3

DIVIDE_MODE = "window"  # "window": the division settles whose claims are whose, each chunk's span then found as
                        # before (its leads, edge words, the grammar word's pull); "piece": the division's piece itself


def _sentence_claims(gloss, words, chunk_of, translation, tspans, tw, second_of):
    """{translation word index: {word indexes}} for the whole sentence: what the lexicon's equivalents and the
    sentence model's links say (`_claims`), and, where a chunk's unit has none, the word its links give that the chunk
    translated alone says too (`_learn_claims`, the second witness)."""
    stop = _stop(gloss)
    tcase = [translation[a:b] for a, b in tspans]
    claimed = {}
    for i, w in enumerate(words):
        if w["unit"]["kind"] == "grammar" or w.get("marker") is not None:
            continue
        for k in _claims(gloss, w, tw, tcase):
            claimed.setdefault(k, set()).add(i)
    if LEARN and second_of is not None:
        for j in sorted(set(chunk_of.values())):
            mine = [i for i, c in chunk_of.items() if c == j]
            _learn_claims(gloss, words, mine, claimed, tw, tcase, stop, second_of(j))
    if CONFIRM:
        _agreed_claims(gloss, words, claimed, translation, tw)
    first = {k: set(v) for k, v in claimed.items()}
    for k, who in first.items():        # the same word said again elsewhere ("came … came"): the division chooses
        if tw[k] in stop:
            continue
        for k2 in range(len(tw)):
            if k2 != k and k2 not in first and _same(gloss, tw[k], tw[k2]):
                claimed.setdefault(k2, set()).update(who)
                claimed.setdefault("again", set()).add(k2)
    return claimed



def _settled(claimed, plan, chunk_of, tw=None):
    """The claims as the division settled them: a word inside a chunk's piece claimed only by that chunk's units; a
    word left over that was a word said again claimed by nobody."""
    again = claimed.get("again", set())
    out = {}
    owner = {k: j for j, (a, b) in plan.items() for k in range(a, b + 1)}
    def elsewhere(k, who):              # a word said again (video … video, 58): a unit whose same word stands in its
        if not (REPEAT_NEAR and tw is not None):    # own chunk's piece leaves the one outside it
            return set(who)
        return {i for i in who if not any(k2 != k and k2 != "again" and i in w2 and tw[k2] == tw[k] and
                                          owner.get(k2) == chunk_of.get(i) for k2, w2 in claimed.items())}

    for k, who in claimed.items():
        if k == "again":
            continue
        if k in owner:
            mine = {i for i in who if chunk_of.get(i) == owner[k]}
            keep = mine or elsewhere(k, who)
        elif k not in again:
            keep = elsewhere(k, who)
        else:
            continue
        if keep:
            out[k] = keep
    return out



def _divide(gloss, words, chunks_mine, translation, tspans, tw, claimed, aligned=None):
    """The translation cut into pieces, each piece one chunk's or left over, every word in exactly one: the division
    the claims support best for the sentence as a whole (a search over divisions; the pieces in any order against the
    chunks) -> {chunk: (lo, hi)}.  A piece holds no word another chunk alone claims and at least one of its own; a
    small word nothing claims goes where it belongs (a lead before its word, a verb's pronoun or auxiliary before
    the verb, a word the chunk's endings carry), else it is left over."""
    n, T = len(chunks_mine), len(tw)
    if not T or not n or n > DIVIDE_MAX:
        return {}
    stop = _stop(gloss)
    leads, vleads = LEADS.get(gloss, ()), VERB_LEADS.get(gloss, ())
    sets = [set(m) for m in chunks_mine]
    carries = [_carries(gloss, words, m) for m in chunks_mine]
    has_verb = [any(_verbish(words[i]) for i in m) for m in chunks_mine]
    contents = [{i for i in m if words[i]["unit"]["kind"] != "grammar" and words[i].get("absorbed") is None
                 and words[i].get("marker") is None} for m in chunks_mine]

    def joined(k):
        return not translation[tspans[k][1]:tspans[k + 1][0]].strip()

    plug = {}                           # {k: {chunk: strength}} from the plug-in aligners, their strongest chunk
    for al in (aligned or {}).values():
        for k, row in enumerate(al["strength"]):
            top = max(range(len(row)), key=lambda x: row[x]) if row else None
            if top is not None and row[top] >= ALIGN_STRONG and top not in (al.get("unexpressed") or ()):
                plug.setdefault(k, {})
                plug[k][top] = max(plug[k].get(top, 0.0), row[top])

    def seg(j, a, b):                   # the piece a..b (inclusive) as chunk j's, scored; None where it cannot be
        own = [k for k in range(a, b + 1) if claimed.get(k, set()) & sets[j] or j in plug.get(k, {})]
        if not own:
            return None
        if any(claimed.get(k) and not claimed[k] & sets[j] for k in range(a, b + 1)):
            return None                 # a word another chunk alone claims
        first, last = own[0], own[-1]
        sc = 0.0
        for k in range(a, b + 1):
            who = claimed.get(k)
            pk = plug.get(k, {})
            sc += 2.0 * pk.get(j, 0.0) - 2.0 * max([v for c, v in pk.items() if c != j] or [0.0])
            if who:
                sc += (3.0 if who <= sets[j] else 1.5) - (0.5 if k in again else 0.0)
            elif pk:
                continue                # a word only a plug-in aligner places: its strength said it
            elif first < k < last:
                sc += 0.1 if tw[k] in stop else -1.0
            elif tw[k] not in stop:
                return None             # a content word nothing claims at the piece's edge: left over instead
            elif k < first and all(joined(x) for x in range(k, first)) and (
                    tw[k] in leads or (has_verb[j] and tw[k] in vleads) or tw[k] in carries[j]):
                sc += 0.5
            elif k > last and all(joined(x) for x in range(last, k)) and tw[k] in carries[j]:
                sc += 0.5
            else:
                return None             # a small word that does not belong to this piece
        covered = {i for k in own for i in claimed.get(k, set()) & sets[j]}
        if contents[j] and contents[j] <= covered:
            sc += 4.0                   # the piece says every content unit of its chunk: it can be taken whole
        # where the claims leave a choice, the piece nearer its chunk's own place in the sentence (orders change,
        # but seldom from one end of a sentence to the other)
        sc -= 1.0 * abs((a + b) / 2.0 / max(1, T - 1) - (j + 0.5) / n)
        return sc

    again = claimed.pop("again", set())     # the claims of a word said again: one of them is left over

    def left(k):                        # word k left over
        who = claimed.get(k)
        return (-0.5 if k in again else -3.0) if who else 0.0
    from functools import lru_cache
    import sys as _sys
    _sys.setrecursionlimit(max(_sys.getrecursionlimit(), 4 * T + 100))
    scores = {}
    for j in range(n):
        for a in range(T):
            for b in range(a, min(T, a + 24)):
                v = seg(j, a, b)
                if v is not None:
                    scores.setdefault(a, []).append((b, j, v))

    @lru_cache(maxsize=None)
    def best(pos, used):
        if pos >= T:
            return 0.0, ()
        sc, rest = best(pos + 1, used)
        top = (sc + left(pos), rest)
        for b, j, v in scores.get(pos, ()):
            if used >> j & 1:
                continue
            sc, rest = best(b + 1, used | 1 << j)
            if sc + v > top[0]:
                top = (sc + v, ((j, pos, b),) + rest)
        return top
    _sc, plan = best(0, 0)
    return {j: (a, b) for j, a, b in plan}


# --- from glossing.py's chunk loop (2026-12-24): the part gloss as one function, the borrowing retried without the
# --- borrowed words where they go against the verb's endings; the loop sets en_from "part" where `changed`
def _part_gloss(code, gloss, mine, words, order, said, translation, tspans, tw, claimed_all):
    said_own = dict(said)           # _compose_parts writes the borrowed words into said
    parts, changed = _compose_parts(code, gloss, mine, words, order, said, translation, tspans, tw,
                                    claimed_all)
    if (VERB_FITS or PERSON_AGREES) and changed and gloss == "en" and \
            not _verb_fits(gloss, words, mine, " ".join(parts).split(), person_only=not VERB_FITS):
        global BORROW               # (7) 25 "been thrown", 121 "loves": borrowed words against the verb's endings:
        keep_b, BORROW = BORROW, False    # composed from the chunk's own words, as said before any borrowing
        try:
            said.clear()
            said.update(said_own)
            parts, changed = _compose_parts(code, gloss, mine, words, order, said, translation, tspans, tw,
                                            claimed_all)
        finally:
            BORROW = keep_b
    return parts, changed
