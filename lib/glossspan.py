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
_learn_claims, _span_en, _verb_fits, _span_whole, _only_sense_lost, _span_accept (their signatures as they are).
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
                     and words[i].get("marker") is None]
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
        return None                     # a word of the chunk the span does not say
    if any(v not in covered for v in verbs if v in content_units):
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
