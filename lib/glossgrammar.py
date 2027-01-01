# SPDX-License-Identifier: GPL-3.0-or-later
"""THE GRAMMAR WORDS OF EVERY TEXT LANGUAGE, SAID IN ENGLISH BY THEIR USE (a0.8.7, lane grammar).

A grammar word (an article, a pronoun, a preposition, a conjunction, a particle, an auxiliary) has no meaning a vote
over dictionary senses can find: the engine says it from a closed table.  The tables are data, one file per text
language, `lib/lang/<code>.gloss.json`; this module reads them and answers by the word's use in its sentence.

    glossgrammar.reading(code, word, lemma, upos=None, ctx=None)   # -> the row's reading, or None
    glossgrammar.grammar(code, gloss, word, lemma, upos=None, ctx=None)   # what glossphrase.grammar answers
    glossgrammar.context(analysis, span, sentence)                 # -> ctx: the parse around a word
    glossgrammar.claims(code, word, lemma=None)                     # -> the English a translation may say it by
    glossgrammar.checklist(code)                                   # -> {class: rows}, so a gap shows

ONE FILE OR TWO.  `lib/lang/<code>.grammar.json` (units') says WHICH words are grammar words, a list per class, read
by glossunits.grammar_words; this file says WHAT EACH SAYS in English and when.  Two owners, two shapes: the files
stay apart, and tests/test_glossgrammar.py holds the one against the other (coverage).

A ROW (`rows` in the file):
    word      the key (folded: lower case, ’ as ').  `forms`: the other spellings it is met as (dem, den, des)
    class     one of CLASSES (the checklist)
    upos      the parts of speech the row answers for (missing: any); a word read as another part of speech is not
              this row's (sein the verb is not sein "his")
    say       the readings IN ORDER: the first whose `when` holds is said.  A reading:
                en     the English words in order of plainness (en[0] is said; the rest are what it may also be)
                unsaid true where English says nothing (sich with a verb that is always reflexive, a case particle):
                       `note` says what the vocabulary line shows instead.  Never dropped silently: the reading
                       is returned, its `unsaid` set
                label  a label said in place of a word ("(obj.)" for Persian را)
                voc    the vocabulary entry an INFLECTED or specially used word gets: {"base", "label"}; a plain
                       word none.  Rows with `inflects` give it from the parse (base + the case's label)
                when   the conditions, every one must hold (WHEN below); a reading without `when` always holds
                none   true: where `when` holds, the word is not this row's (zu meinen: the verb, not "mine")
    claims    the English words a translation may say the row by (in: in, into, inside, at), so a span can be
              claimed by it.  The claiming is core's; the words are this table's
    inflects  {"base": .., "by": ["Case", ...]}: a form other than the base gets {"base", "label"} from the parse

WHEN (keys of a reading's `when`; a list means any of them):
    upos, native        the word's part of speech, the analyzer's own tag (KOKOM, APPR)
    tag, next_tag       the word's / the next word's own tag starts with one of these (Arabic VP: a past verb)
    proclitic           one of these clitics leads the word's own token (وما: و; فلا: ف)
    feats               {feature: value or [values]}: the word's own features (Case, PronType, Reflex)
    rel, head_rel       the dependency relation of the word, of its head (a prefix: "obl" holds for obl:arg)
    under_prep          true: the word's head has a preposition (der Häuser "of the", but wegen der Häuser "the")
    gov                 the case the word governs: a preposition's noun's case (in + Acc), from the parse
    head_lemma, head_upos   the word's head's lemma (folded) and part of speech; head2_lemma: its head's head's
                        (stolz auf ihn: auf -> ihn -> stolz)
    verb_lemma          the lemma of the clause's verb (the head, or the head's head for an article)
    verb_feats          that verb's features (Number=Plur: sie "they")
    fin, fin_ends       the clause's finite verb as written (its first auxiliary or copula, else the verb): one of
                        these words / ends in one of these (German sie + -en: "they"; the file holds the endings)
    imperative          true: the verb is an imperative (Mood=Imp, or the finite verb opens a sentence with "!")
    reflexive           true: the clause's verb is in the file's `reflexive_verbs` (sich erinnern)
    passive             true: the clause's verb has a passive auxiliary (von "by")
    subj                {feature: value}: the clause's subject's features (sich "himself" / "themselves");
                        subj_lemma, subj_word: its lemma, its form as written (French je is lemmatised il)
    ante_upos           a relative pronoun's antecedent's part of speech (qui after a name or a pronoun: "who")
    next_cap            true: the next word begins with a capital letter (en Tom, la Maria: the article before a name)
    after_punct         true: a clause's punctuation (, ; : 。，：；、) stands right before the word, so `prev` is the last
                        clause's word (zh：她分明…: she, not the object of the verb before the colon)
    ante_person         true: the antecedent is a name, a person pronoun (not an indefinite of a thing: qualcosa che, algo
                        que), or a noun on the table's "persons" list (der Mann, der …: who)
    verb_lemma_ends     the clause verb's lemma ends in one of these (es arrepentirse, ca penedir-se: pronominal)
    subj_upos           the clause subject's part of speech (se venden casas: NOUN, the passive)
    lemma               the analyzer's lemma of the word itself (fr des with lemma un: the partitive, "some")
    prev, next          the word before / after (folded), a list of words; prev_upos, next_upos, next_feats
    first               true: the first word of its sentence (quotes and dashes aside)
    clause_first        true: the first word of its clause: of its sentence, or right after a clause's punctuation (a
                        question word not sentence-first: «Grazie, come posso aiutarti?»)
    cap                 true: written with a capital away from the sentence's start (Sie, Ihnen: formal you)
    question            true: the sentence ends in a question mark
    later, not_later    one of these words comes / none comes in the next eight of the sentence (ne … que)
    prev_any            one of these words is among the five before (plus … que: "than")
    clause_any          one of these words stands before it in its clause, however far back: back to a clause's
                        punctuation or a coordinating conjunction (the licenser of a negative-concord word: «non sono
                        riuscito a rispondere a nessuna», anyone); a context without the clause reads `before`
    tag, prev_tag       (see above) the previous word's own tag starts with one of these
    next_ends           the next word ends with one of these (Japanese に before 叱られた: "by")
    next_pre            the next word starts with one of these (Japanese に before 行きました, 来る: "to")
    phrase_next         the words that follow, joined by one space, start with this (um so, ما لك)
    neg_prefix          {"pre": [...], "not": [...]}: a verb of the clause (the verb, the auxiliaries beside it, the verb it is
                        the complement of) is written negative: it begins with a "pre" and neither its lemma's every stem nor
                        a "not" stem does (fa ن, نمی: negation read from the written verb, not the parse)
    cmp_before          {"words", "degree", "suffix", "not_after"}: a comparative word earlier in the word's phrase (back to a
                        clause's punctuation or a verb): one of words, or where degree a word the parse calls Degree=Cmp or
                        (suffix) an adjective/adverb written otherwise than its lemma and ending so; not right after an article
    cmp_after           the same, later in the phrase (fa از … بزرگتر, hi से … बड़ा)
    phrase_prev         the words right before, joined by one space, end with this (a meno: «fare a meno di» is no comparison)

Without ctx (no parse) only the readings without `when` hold: what the closed list said before, byte-equal for fa,
tr, hi and it on glossphrase.GRAMMAR's keys (tests/test_glossgrammar.py)."""
import json
import os
import threading

LIB = os.path.dirname(os.path.abspath(__file__))
LANG = os.path.join(LIB, "lang")

CLASSES = ("article", "contraction", "personal", "reflexive", "possessive", "demonstrative", "relative",
           "interrogative", "indefinite", "preposition", "postposition", "case", "coordinating", "subordinating",
           "particle", "negation", "auxiliary", "copula", "question", "numeral", "measure", "adverb", "phrase")

_LOCK = threading.Lock()
_TABLES = {}
CASE_LABEL = {"Nom": "nom.", "Acc": "acc.", "Dat": "dat.", "Gen": "gen.", "Ins": "instr.", "Loc": "loc.",
              "Abl": "abl.", "Voc": "voc.", "Ess": "ess.", "Equ": "equ."}


_MARKS = dict.fromkeys(list(range(0x064B, 0x0653)) + [0x0670, 0x0640])     # Arabic short vowels, shadda, tatweel


def fold(word):
    return (word or "").replace("\u2019", "'").replace("\u02bc", "'").strip().casefold().translate(_MARKS)


AR_PROCLITICS = ("و", "ف", "ب", "ل", "ك", "س")          # a token's leading clitics (وما, فلا): the word is the next


def _main(t):
    """A token's first syntax word past its leading Arabic proclitics (وقال -> قال); the first word elsewhere."""
    ws = [w for w in t.parsed() if w.upos or w.native]
    k = 0
    while k < len(ws) - 1 and fold(ws[k].lemma) in AR_PROCLITICS:
        k += 1
    return ws[k] if ws else None


def _path(code):
    return os.path.join(LANG, "%s.gloss.json" % code)


WHOLE = False       # True: the tables as written (every reading, Japanese too): for their tests and the measures, never in use


def table(code):
    """The language's table -> {"rows": [...], "by": {folded form: [row, ...]}, "reflexive_verbs": set, ...}; an
    empty table where the file is not there.  A variety (ar.egy) has its own file's rows first, its language's after
    them, as its other files are joined (chunker.variety_first)."""
    import chunker
    base = code or ""
    with _LOCK:
        if base in _TABLES:
            return _TABLES[base]

    def read(key):
        try:
            with open(_path(key), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}
    data = chunker.variety_first(base, read)
    rows = [r for r in data.get("rows") or [] if isinstance(r, dict) and r.get("word")]
    by = {}
    for r in rows:
        for w in [r["word"]] + list(r.get("forms") or []):
            by.setdefault(fold(w), []).append(r)
    out = {"rows": rows, "by": by, "reflexive_verbs": {fold(v) for v in data.get("reflexive_verbs") or []},
           "data": data}
    with _LOCK:
        _TABLES[base] = out
    return out


def clear():
    with _LOCK:
        _TABLES.clear()
        _COMPOUNDS.clear()


_COMPOUNDS = {}


def compounds(code):
    """The language's compound prepositions and postpositions as its table's rows give them (a row with "compound":
    {"pos": "prep" | "postp", "ezafe": the last piece takes the ezafe before its object (fa), "governs": the case the
    word before must take (tr Dat)}), for units, which reads them as entries of several words where no dictionary
    has the same pieces -> [{"head", "pieces": the words as the text writes them (no placeholder: the object is not
    part of it), "pos", "gloss": the row's entry or first English reading, "ezafe", "governs"}]; [] where there are
    none or no table.  Cached; never raises."""
    base = code or ""
    with _LOCK:
        if base in _COMPOUNDS:
            return list(_COMPOUNDS[base])
    out = []
    try:
        for r in table(base)["rows"]:
            c = r.get("compound")
            if not isinstance(c, dict):
                continue
            pieces = [p for p in r["word"].split() if p and p != "\u2026"]
            say = [x for x in r.get("say") or () if isinstance(x, dict)]
            first = next((x for x in say if not x.get("when")), say[0] if say else {})
            gloss = first.get("entry") or ((first.get("en") or [None])[0])
            out.append({"head": " ".join(pieces), "pieces": pieces, "pos": c.get("pos") or "prep", "gloss": gloss,
                        "ezafe": bool(c.get("ezafe")), "governs": c.get("governs")})
    except Exception:           # noqa: BLE001 -- a broken table is no table: units reads nothing from it
        out = []
    with _LOCK:
        _COMPOUNDS[base] = out
    return list(out)


# ------------------------------------------------------------------ the parse around a word
_QUOTES = set("\"'«»„“”‚‘’‹›-–—([¿¡")


def context(analysis, span, sentence=None, lemma=None):
    """The parse around the word over `span` -> ctx (the keys WHEN reads); {} without a parse.  With `lemma`, the
    syntax word of that lemma inside the span's token (ما in وما), else its first word past leading proclitics."""
    if analysis is None or not getattr(analysis, "tokens", None):
        return {}
    words, order = {}, []
    for t in analysis.tokens:
        for w in t.parsed():
            words[w.id] = (w, t)
            order.append((w, t))
    me = None
    for w, t in order:
        if t.start < span[1] and t.end > span[0] and (w.upos or w.native):   # ja, zh: the tagger's tag alone
            me = (w, t)
            break
    if me is None:
        return {}
    w, t = me
    own = [x for x in t.parsed() if x.upos or x.native]
    pick = next((x for x in own if lemma and fold(x.lemma) == fold(lemma)), None) or _main(t) or w
    if pick is not w and len(own) > 1:
        w = pick
    procl = [fold(x.lemma) for x in own[:own.index(w)] if fold(x.lemma) in AR_PROCLITICS] if w in own else []
    feats = dict(w.feats or {})
    ctx = {"upos": w.upos or "", "native": w.native or "", "feats": feats, "rel": w.relation or "",
           "lemma": fold(w.lemma), "proclitic": procl}
    head = words.get(w.head) if w.head else None
    if head:
        ctx["head_lemma"], ctx["head_upos"] = fold(head[0].lemma), head[0].upos or ""
        ctx["head_feats"] = dict(head[0].feats or {})
        ctx["head_rel"] = head[0].relation or ""
        if (feats.get("PronType") == "Rel" or (w.relation or "").startswith("nsubj")) and \
                (head[0].relation or "").startswith("acl"):
            ante = words.get(head[0].head) if head[0].head else None
            if ante:
                ctx["ante_upos"] = ante[0].upos or ""      # a relative's antecedent (qui: who after a name)
                ctx["ante_lemma"] = fold(ante[0].lemma or ante[0].surface or "")
                ctx["ante_prontype"] = dict(ante[0].feats or {}).get("PronType", "")
        head2 = words.get(head[0].head) if head[0].head else None
        if head2:
            ctx["head2_lemma"] = fold(head2[0].lemma)
        ctx["under_prep"] = any(x.head == head[0].id and (x.relation or "").startswith("case") for x, _ in order)
    # the case a preposition governs: its noun's (or that noun's article's) case
    if head and (w.relation or "").startswith(("case", "mark")):
        hf = dict(head[0].feats or {})
        case = hf.get("Case")
        if not case:
            for x, _ in order:
                if x.head == head[0].id and x.upos in ("DET", "ADJ") and (x.feats or {}).get("Case"):
                    case = x.feats["Case"]
                    break
        if case:
            ctx["gov"] = case
    # the clause's verb: the head where it is a verb, else the head's head (an article, a preposition, a pronoun's
    # noun), up to three steps
    verb, cur = None, me
    for _ in range(3):
        if not cur or not cur[0].head:
            break
        cur = words.get(cur[0].head)
        if cur and (cur[0].upos in ("VERB", "AUX") or
                    any(x.head == cur[0].id and (x.relation or "").startswith("cop") for x, _ in order)):
            verb = cur
            break
    if verb:
        vw = verb[0]
        kids = [x for x, _ in order if x.head == vw.id]
        cop = next((x for x in kids if (x.relation or "").startswith("cop")), None)
        lead = cop if (cop is not None and vw.upos not in ("VERB", "AUX")) else vw
        ctx["verb_lemma"], ctx["verb_feats"] = fold(lead.lemma), dict(lead.feats or {})
        # the clause's finite verb as written: its first auxiliary (or copula), else the verb itself
        aux = [x for x in kids if (x.relation or "").startswith(("aux", "cop"))]
        fin = min(aux + [vw], key=lambda x: (x.start if x.start is not None else 10 ** 9))
        ctx["fin"] = fold(fin.surface or "")
        hv = words.get(vw.head)
        pos = {id(x): n for n, (x, _) in enumerate(order)}
        near = [x for x in aux if abs(pos.get(id(x), -99) - pos.get(id(vw), 99)) <= 2]   # beside its verb: a copula the
        #                                 parse hangs across «اما» (هر کسی … است، اما هیچکس … نیست) is another clause's
        up = [hv[0]] if hv and hv[0].upos in ("VERB", "AUX") and (vw.relation or "").startswith(("xcomp", "ccomp")) else []
        ctx["verbs_written"] = [(fold(x.surface or ""), [fold(y) for y in (x.lemma or "").split("#") if y])
                                for x in near + [vw] + up]
        #                         (each verb of the clause as written, with its lemma's stems: نمی‌توانی ببینی, the verb above)
        first_word = next((x for x, tt in order if any(c.isalnum() for c in (tt.surface or ""))
                           and tt.sentence == t.sentence), None)
        ctx["imperative"] = dict(lead.feats or {}).get("Mood") == "Imp" or (
            first_word is not None and first_word.id == fin.id and "!" in "".join(
                tt.surface for _, tt in order if tt.sentence == t.sentence))
        ctx["passive"] = any((x.relation or "").startswith(("aux:pass", "expl:pass")) for x in kids)
        subj = next((x for x in kids if (x.relation or "").startswith("nsubj") and x.id != w.id), None)
        if subj is not None:
            ctx["subj"] = dict(subj.feats or {})
            ctx["subj_lemma"] = fold(subj.lemma)
            ctx["subj_word"] = fold(subj.surface or "")
            ctx["subj_upos"] = subj.upos or ""
        if not ctx.get("subj") and dict(vw.feats or {}).get("Person"):
            ctx["subj"] = {k: v for k, v in dict(vw.feats).items() if k in ("Person", "Number")}
    # the words around, by the sentence's tokens
    toks = list(analysis.tokens)
    i = next((k for k, x in enumerate(toks) if x is t), None)
    if i is not None:
        prev = [x for x in toks[:i] if x.surface not in _QUOTES and any(c.isalnum() for c in x.surface)]
        nxt = [x for x in toks[i + 1:] if any(c.isalnum() for c in x.surface)]
        ctx["after_punct"] = bool(i and any(c in _CLAUSE_PUNCT for c in toks[i - 1].surface)
                                   and not any(c.isalnum() for c in toks[i - 1].surface))
        if prev:
            ctx["prev"] = fold(prev[-1].surface)
            pw = _main(prev[-1])
            ctx["prev_upos"] = pw.upos if pw else ""
            ctx["prev_feats"] = dict(pw.feats or {}) if pw else {}
            ctx["prev_tag"] = pw.native or "" if pw else ""
        if nxt:
            ctx["next"] = fold(nxt[0].surface)
            nw = _main(nxt[0])
            ctx["next_upos"] = nw.upos if nw else ""
            ctx["next_feats"] = dict(nw.feats or {}) if nw else {}
            ctx["next_tag"] = nw.native or "" if nw else ""
            ctx["after"] = " ".join(fold(x.surface) for x in nxt[:4])
            ctx["next_as_written"] = nxt[0].surface if nxt else ""
            ctx["later"] = [fold(x.surface) for x in nxt[:8] if x.sentence == t.sentence]
        if prev:
            ctx["before"] = [fold(x.surface) for x in prev[-5:] if x.sentence == t.sentence]
        clause = []                     # THE CLAUSE before the word: back to a clause's punctuation or a coordinator
        for x in reversed(toks[:i]):
            if x.sentence != t.sentence:
                break
            if not any(c.isalnum() for c in x.surface):
                if any(c in _CLAUSE_PUNCT for c in x.surface):
                    break
                continue
            m = _main(x)
            if m is not None and m.upos == "CCONJ":
                break
            clause.append(fold(x.surface))
        ctx["clause_before"] = list(reversed(clause))
        # THE PHRASE around the word: its words back (and on) to a clause's punctuation or a finite verb, at most four, each
        # with whether the parse calls it a comparative (Degree=Cmp) -- where a comparative frame looks for its word
        def _phrase(seq):
            out = []
            for x in seq:
                if x.sentence != t.sentence or (not any(c.isalnum() for c in x.surface)
                                                and any(c in _CLAUSE_PUNCT or c in ",;:" for c in x.surface)):
                    break
                if not any(c.isalnum() for c in x.surface):
                    continue
                m = _main(x)
                if m is not None and m.upos in ("VERB", "AUX") and dict(m.feats or {}).get("VerbForm") != "Inf":
                    break                   # a finite verb ends the phrase; an infinitive does not (più facile dire che fare)
                out.append((fold(x.surface), dict(m.feats or {}).get("Degree", "") if m is not None else "",
                            fold(m.lemma or "") if m is not None else "", (m.upos or "") if m is not None else ""))
                if len(out) == 4:
                    break
            return out
        ctx["phrase_before"] = list(reversed(_phrase(reversed(toks[:i]))))
        ctx["phrase_after"] = _phrase(toks[i + 1:])
        # first in its sentence: no word before it in the same sentence
        same = [x for x in toks[:i] if x.sentence == t.sentence and any(c.isalnum() for c in x.surface)]
        ctx["first"] = not same
        ctx["clause_first"] = not same or bool(ctx.get("after_punct"))
        surface = t.surface
        ctx["cap"] = bool(same) and surface[:1].isupper()
        last = [x for x in toks if x.sentence == t.sentence]
        ctx["question"] = bool(last) and "?" in "".join(x.surface for x in last[-3:])
    if sentence is not None and "question" not in ctx:
        ctx["question"] = sentence.rstrip(" \"'»”’)").endswith("?")
    return ctx


# ------------------------------------------------------------------ reading a row
def _any(want, have):
    if isinstance(want, list):
        return have in want
    return have == want


def _feats_hold(want, have):
    for k, v in (want or {}).items():
        if not _any(v, (have or {}).get(k)):
            return False
    return True


def _persons(tab):
    if "_persons" not in tab:
        tab["_persons"] = {fold(x) for x in (tab["data"].get("persons") or ())}
    return tab["_persons"]


# an indefinite pronoun that is a person (qualcuno che: who); the others (qualcosa che, algo que, quelque chose qui,
# etwas, das: that) are things, and a relative after them is never "who"
_PERSON_INDEF = {"qualcuno", "nessuno", "chiunque", "alguien", "nadie", "quienquiera", "quelqu'un", "quelqu’un",
                 "personne", "quiconque", "chacun", "jemand", "niemand", "jeder", "algú", "ningú", "tothom", "cadascú"}
_CLAUSE_PUNCT = set(",;:.!?，；：。！？、")


def _holds(when, ctx, tab):
    if not when:
        return True
    if not ctx:
        return False
    for k, v in when.items():
        if k == "after_punct":
            if bool(ctx.get("after_punct")) != bool(v):
                return False
            continue
        if k == "next_cap":                 # the next word is written with a capital (a name, where the parse says PROPN of anything)
            if (ctx.get("next_as_written") or "")[:1].isupper() != bool(v):
                return False
            continue
        if k == "ante_person":              # the antecedent is a name, a pronoun, or a noun on the table's "persons" list
            p = ctx.get("ante_upos") == "PROPN" or (ctx.get("ante_lemma") or "") in _persons(tab) or \
                (ctx.get("ante_upos") == "PRON" and ((ctx.get("ante_lemma") or "") in _PERSON_INDEF or
                                                    ctx.get("ante_prontype") not in ("Ind", "Neg", "Tot")))
            if p != bool(v):
                return False
            continue
        if k in ("upos", "native", "head_upos", "prev_upos", "next_upos", "ante_upos"):
            if not _any(v, ctx.get(k)):
                return False
        elif k in ("rel", "head_rel"):
            rel = ctx.get(k) or ""
            vs = v if isinstance(v, list) else [v]
            if not any(rel == x or rel.startswith(x + ":") for x in vs):
                return False
        elif k in ("feats", "verb_feats", "next_feats", "prev_feats", "head_feats", "subj"):
            if not ctx.get(k) and k == "subj":
                return False
            if not _feats_hold(v, ctx.get(k)):
                return False
        elif k in ("tag", "next_tag", "prev_tag"):
            have = ctx.get("native" if k == "tag" else k) or ""
            if not any(have.startswith(x) for x in (v if isinstance(v, list) else [v])):
                return False
        elif k == "proclitic":
            if not set(fold(x) for x in (v if isinstance(v, list) else [v])) & set(ctx.get("proclitic") or ()):
                return False
        elif k == "gov":
            if not _any(v, ctx.get("gov")):
                return False
        elif k in ("later", "not_later", "prev_any", "clause_any"):
            vs = {fold(x) for x in (v if isinstance(v, list) else [v])}
            src = {"prev_any": "before", "clause_any": "clause_before" if "clause_before" in ctx else "before"}
            have = set(ctx.get(src.get(k, "later")) or ())
            if bool(vs & have) != (k != "not_later"):
                return False
        elif k == "verb_lemma_ends":        # the clause verb's lemma ends so (arrepentirse, penedir-se: a pronominal verb)
            vl = ctx.get("verb_lemma") or ""
            if not any(vl.endswith(fold(x)) for x in (v if isinstance(v, list) else [v])):
                return False
        elif k in ("subj_upos",):
            if ctx.get(k) not in (v if isinstance(v, list) else [v]):
                return False
        elif k in ("lemma", "head_lemma", "head2_lemma", "verb_lemma", "prev", "next", "subj_lemma", "subj_word"):
            vs = [fold(x) for x in (v if isinstance(v, list) else [v])]
            if ctx.get(k) not in vs:
                return False
        elif k == "reflexive":
            if bool(ctx.get("verb_lemma") in tab["reflexive_verbs"]) != bool(v):
                return False
        elif k == "fin_ends":
            fin = ctx.get("fin") or ""
            vs = v if isinstance(v, list) else [v]
            if not fin or not any(fin.endswith(fold(x)) for x in vs):
                return False
        elif k == "neg_prefix":             # a verb of the clause (the verb, its auxiliaries, the verb above) is WRITTEN
            #                                 negative: it begins with one of these and not every stem of its lemma does
            #                                 (fa ندیدم, نمی‌توانی, نگفت whose lemma the parser gives نگفت#گو, نیامد with
            #                                 none; not نوشتم, نوشت#نویس, nor a verb the value's "not" list begins) -- read in place of the parse's
            #                                 Polarity=Neg, which marks ببینی, شوید Neg and misses ندارد
            pre = v.get("pre") if isinstance(v, dict) else v
            pre = [fold(x) for x in (pre if isinstance(pre, list) else [pre])]
            own = [fold(x) for x in ((v.get("not") or []) if isinstance(v, dict) else [])]   # stems that begin so (نوشت)
            if not any(sw.startswith(x) and not any(sw.startswith(o) for o in own) and
                       not (stems and all(st.startswith(x) for st in stems))
                       for sw, stems in (ctx.get("verbs_written") or ()) for x in pre):
                return False
        elif k == "fin":
            if ctx.get("fin") not in [fold(x) for x in (v if isinstance(v, list) else [v])]:
                return False
        elif k == "clause_first":           # a context made before the clause was kept: its sentence's first, or after punctuation
            if bool(ctx.get("clause_first", ctx.get("first") or ctx.get("after_punct"))) != bool(v):
                return False
        elif k in ("passive", "first", "cap", "question", "under_prep", "imperative"):
            if bool(ctx.get(k)) != bool(v):
                return False
        elif k == "next_ends":
            nx = ctx.get("next") or ""
            if not any(nx.endswith(fold(x)) for x in (v if isinstance(v, list) else [v])):
                return False
        elif k == "next_pre":
            nx = ctx.get("next") or ""
            if not any(nx.startswith(fold(x)) for x in (v if isinstance(v, list) else [v])):
                return False
        elif k == "phrase_prev":            # the words right before, joined by one space, end with this (a meno: a meno di)
            vs = v if isinstance(v, list) else [v]
            before = " ".join(ctx.get("before") or ())
            if not any(before == fold(x) or before.endswith(" " + fold(x)) for x in vs):
                return False
        elif k in ("cmp_before", "cmp_after"):  # THE COMPARATIVE, one shape in every language: a comparative word in the
            #                                 word's phrase, before it (más … que, più bello di, أكثر جمالا من) or after it
            #                                 (fa از او بزرگتر, hi उससे बड़ा): one of "words", or a word the parse calls
            #                                 Degree=Cmp where "degree"; never one right after an article ("not_after":
            #                                 la più bella di tutte, the superlative's "of")
            ph = ctx.get("phrase_before" if k == "cmp_before" else "phrase_after")
            if ph is None:                  # a context made before the phrase was kept (a census, a test): its words
                if k == "cmp_before":
                    ws_ = ctx.get("before") or ([ctx["prev"]] if ctx.get("prev") else [])
                    ph = [(fold(w), "") for w in ws_]
                    if ph and ctx.get("prev") and fold(ctx["prev"]) == ph[-1][0]:
                        ph[-1] = (ph[-1][0], (ctx.get("prev_feats") or {}).get("Degree", ""))
                else:
                    ws_ = ctx.get("later") or ([ctx["next"]] if ctx.get("next") else [])
                    ph = [(fold(w), "") for w in ws_[:4]]
                    if ph and ctx.get("next") and fold(ctx["next"]) == ph[0][0]:
                        ph[0] = (ph[0][0], (ctx.get("next_feats") or {}).get("Degree", ""))
            ws = {fold(x) for x in v.get("words") or ()}
            arts = {fold(x) for x in v.get("not_after") or ()}
            suf = [fold(x) for x in v.get("suffix") or ()]

            def _cmp(e):                    # (surface, Degree, lemma, upos): a context made before keeps two
                w, deg = e[0], e[1]
                lem, up = (e[2], e[3]) if len(e) > 3 else ("", "")
                return w in ws or (v.get("degree") and (deg == "Cmp" or (       # de größer (groß), mehr: the parse
                    suf and up in ("ADJ", "ADV") and lem and w != lem and       # gives no Degree; the form does
                    any(w.endswith(x) for x in suf))))
            if not any(_cmp(e) and not (n and ph[n - 1][0] in arts) for n, e in enumerate(ph)):
                return False
        elif k == "phrase_next":
            vs = v if isinstance(v, list) else [v]
            after = ctx.get("after") or ""
            if not any(after == fold(x) or after.startswith(fold(x) + " ") for x in vs):
                return False
        elif k == "not":
            if _holds(v, ctx, tab):
                return False
        elif k == "none_of":                # none of these frames holds
            if any(_holds(x, ctx, tab) for x in v):
                return False
        else:
            return False                # a condition this loader does not know never holds
    return True


FRAMED = ("personal", "reflexive", "contraction", "preposition", "postposition")


def _governed(tab, word, ctx):
    """True where the table's "governed" list pairs the word with the verb it hangs on: {verb lemma: [prepositions]}."""
    gov = tab["data"].get("governed") or {}
    if not gov or not ctx:
        return False
    w = fold(word)
    for verb in (ctx.get("verb_lemma"), ctx.get("head_lemma")):
        if verb and w in {fold(x) for x in gov.get(verb, ())}:
            return True
    return False


UNINFLECTED = ("preposition", "postposition", "case", "coordinating", "subordinating", "particle", "negation", "adverb",
               "question", "phrase", "measure")


def _rows_for(code, word, lemma, upos, by_lemma=False):
    """The rows a word reaches: by itself (as a row's word or one of its forms), past a leading clitic, and by its lemma
    only where the row's class does not inflect (را reached from colloquial رو).  No table speaks an inflected form by its
    lemma's row: so reached it would speak the lemma's English (vous 'him' by le, es 'he' by ell, bana 'I' by ben); a form
    is said by a row that names it, unless the row says "by_lemma" (a unit's own lemma: hi रहा (progressive), whose forms
    रहा रहे रही are also -ता रहना's).  by_lemma=True only for claims(), which lists a lemma's rows."""
    tab = table(code)
    out = []
    keys = [fold(word)]
    for pre in tab["data"].get("proclitics") or ():      # وفيه, فلا: the word past a leading clitic, if it has no row of its own
        w = keys[-1]
        if w.startswith(pre) and len(w) > len(pre) + 1 and not tab["by"].get(w):
            keys.append(w[len(pre):])
    lem = fold(lemma)
    for k in keys + ([lem] if lem and lem not in keys else []):
        for r in tab["by"].get(k, ()) if k else ():
            if r in out:
                continue
            if k == lem and k not in keys and not by_lemma and r.get("class") not in UNINFLECTED and not r.get("by_lemma"):
                continue                # an inflected form never speaks by its lemma's row
            if upos and r.get("upos") and upos not in r["upos"]:
                continue
            out.append(r)
    return out


def _voc(row, rd, word, ctx):
    if "voc" in rd:
        return rd["voc"]
    inf = row.get("inflects")
    if not inf or fold(word) == fold(inf.get("base") or row["word"]):
        return None
    feats = (ctx or {}).get("feats") or {}
    label = []
    for f in inf.get("by") or ["Case"]:
        v = feats.get(f)
        if f == "Case" and v:
            label.append(CASE_LABEL.get(v, v.lower() + "."))
        elif f == "Number" and v == "Plur":
            label.append("pl.")
        elif f == "Gender" and v:
            label.append({"Masc": "m.", "Fem": "f.", "Neut": "n."}.get(v, ""))
    label = " ".join(x for x in label if x)
    return {"base": inf.get("base") or row["word"], "label": label} if label else \
        {"base": inf.get("base") or row["word"], "label": inf.get("label", "")}


def _entry(row, rd, word):
    """THE ENTRY: what the word's vocabulary line says where that is not what the meaning line says -- a reading rightly
    unsaid in the line still has a job a learner is told (zh 个 "measure word, the general one", 把 "puts the object
    before the verb", 着 "the state goes on": docs/lang/zh.md).  The reading's own `entry`, else the row's, for an unsaid
    or wordless reading; a string, or {form: text, "": the rest} for a row of several forms (个's measure words).  -> ""."""
    e = rd.get("entry")
    if e is None and (rd.get("unsaid") or not (rd.get("en") or [""])[0]):
        e = row.get("entry")
    if isinstance(e, dict):
        f = fold(word)
        e = e.get(f) or e.get(_twin(f)) or e.get("") or ""
    return e or ""


_TS = {}


def _twin(word):
    """A Chinese word's simplified twin (lib/lang/zh.simplified.json, the cutter's own map: 們 们, 個 个); else the word."""
    if "chars" not in _TS:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "lang", "zh.simplified.json"), encoding="utf-8") as f:
                _TS["chars"] = json.load(f).get("chars") or {}
        except (OSError, ValueError):
            _TS["chars"] = {}
    ts = _TS["chars"]
    return "".join(ts.get(c, c) for c in word or "")


def _frame_claims(row, rd, en, unsaid):
    """The English words THIS frame may be said by (the division's vote: which translation words say the unit): the
    reading's own "claims" where written, else its English words; an unsaid frame claims nothing (English says no word
    for it here); a frame with neither (a label) falls back to the row's claims."""
    if rd.get("claims") is not None:
        return list(rd["claims"])
    if unsaid:
        return []
    if en:
        return list(en)
    return list(row.get("claims") or [])


def reading(code, word, lemma=None, upos=None, ctx=None):
    """The reading the table gives the word in its use -> {"say": English or "", "en": [...], "unsaid": bool,
    "label", "note", "voc", "claims" (this frame's: see _frame_claims), "row_claims" (the row's, over all its frames), "row",
    "class", "negates", "frame"}, or None where no row holds it.  The surface's rows first,
    then the lemma's; within a row its readings in order, the first whose `when` holds."""
    return _read(code, word, lemma, upos, ctx)[0]


def _read(code, word, lemma=None, upos=None, ctx=None, default=False):
    """The reading the table gives the word in its use -> {"say": English or "", "en": [...], "unsaid": bool,
    "label", "note", "voc", "claims" (this frame's: see _frame_claims), "row_claims" (the row's, over all its frames), "row",
    "class", "negates", "frame"}, or None where no row holds it.  The surface's rows first,
    then the lemma's; within a row its readings in order, the first whose `when` holds."""
    tab = table(code)
    if not tab["rows"] or (tab["data"].get("off") and not WHOLE):
        return None, "off"              # "off": the table is not used yet (Japanese: its particles' unsaid frames are not written)
    sure = tab["data"].get("sure") and not WHOLE
    if sure and _governed(tab, word, ctx):
        return None, "governed"         # the preposition a verb governs (confiar en, apprendre à, حصل على): the verb's own entry says it
    why = "no frame"
    for row in _rows_for(code, word, lemma, upos or (ctx or {}).get("upos"), ):
        say = row.get("say") or ()
        for k, rd in enumerate(say):
            if sure and not default and k == len(say) - 1 and not rd.get("when") and (k > 0 or row.get("class") in FRAMED):
                break                   # "sure": a row of several readings, or of one in a FRAMED class, speaks only in a frame it names
            if not _holds(rd.get("when"), ctx, tab):
                continue
            if rd.get("none"):
                why = "other word" if rd.get("other") else "none"   # hi की the verb करना: the dictionary's word
                break                   # the row says the word is not this table's here (meinen the verb)
            en = list(rd.get("en") or [])
            unsaid = bool(rd.get("unsaid"))
            say = rd.get("label") if rd.get("label") is not None else ("" if unsaid or not en else en[0])
            neg = rd.get("negates")
            if neg is None and row.get("class") == "negation":
                neg = True
            return ({"say": say, "en": en, "unsaid": unsaid, "label": rd.get("label"), "note": rd.get("note") or "",
                    "entry": _entry(row, rd, word),
                    "voc": _voc(row, rd, word, ctx), "claims": _frame_claims(row, rd, en, unsaid),
                    "row_claims": list(row.get("claims") or en), "row": row["word"],
                    "class": row.get("class") or "", "negates": neg, "frame": rd.get("frame") or ""}, "")
    return None, why


def negates(code, word, lemma=None, upos=None, ctx=None):
    """Whether the word makes its clause negative in this frame, for a guard that checks a gloss kept the negation:
    True (ne … pas, ne … rien, nicht, kein, non … mai: the clause is negative, whichever word English says it on),
    False (ne … que 'only', the expletive ne, n'est-ce pas, nicht nur 'not only', non … che, ما 'what'; the reading's
    `frame` names the construction), None (not a negation word here, or no row).  A row of class negation negates
    unless its reading says `"negates": false`; another row negates only where its reading says `"negates": true`."""
    r = reading(code, word, lemma, upos, ctx)
    return None if r is None else r["negates"]


def grammar(code, gloss, word, lemma, upos=None, ctx=None):
    """What glossphrase.grammar answers for a text language glossed in English, from the tables: '' says nothing,
    None where no row holds it; where a row's `none` reading holds (the word is not the table's here), glossphrase's own
    mark, as the engine had it before the tables.  Another gloss language (and English as the text, the entext lane's) -> None."""
    base = code or ""
    if base == "en" or gloss != "en":
        return None
    r, why = _read(base, word, lemma, upos, ctx)
    if r is None and why == "none" and not WHOLE:
        try:                            # the row says the word is not the table's here: glossphrase's mark, never the
            import glossphrase          # parse's lemma looked up (it «A» lemmatised autostrada: "motorway")
            return glossphrase.grammar(base, gloss, word, lemma, upos=upos)
        except ImportError:
            return None
    return None if r is None else r["say"]


_NEVER = {}


def never_gloss(code):
    """The language's Never gloss list, folded: the words that never get a vocabulary entry.  Read where the engine reads
    it (glossunits._never_gloss_block: docs/lang/<code>.md's "## Never gloss" block), so the list has one source."""
    if code not in _NEVER:
        try:
            import glossunits
            words = glossunits._never_gloss_block(code.split(".")[0])     # (a variety has its language's list)
        except Exception:               # noqa: BLE001 -- no engine on the path: no list, every word keeps its entry
            words = []
        _NEVER[code] = {fold(w) for w in words}
    return _NEVER[code]


_DETACHED = {}


def detached(code):
    """The language's endings and prefixes written apart, as its data names them (glossunits' recipe: `apart`,
    `prefix_apart`; fa های, ترین, می) -> frozenset of folded forms.  Only fa has them today."""
    base = code.split(".")[0]
    if base not in _DETACHED:
        try:
            import glossunits
            r = glossunits.RECIPES.get(base) or {}
            _DETACHED[base] = frozenset(fold(x) for x in tuple(r.get("apart") or ()) + tuple(r.get("prefix_apart") or ()))
        except (ImportError, AttributeError):
            _DETACHED[base] = frozenset()
    return _DETACHED[base]


def _listed_shape(code, word, ng):
    """The word is one of a listed word's suffixed shapes as its row names them: a form of a row whose word is on the
    Never gloss list, spelt as that word plus an ending (ar كلها is كل + ها).  Not in zh or ja, whose rows list synonyms as forms (如何 under 怎么) and whose words take no suffix; not in
    tr, where "No suffix is on this list. A suffix is named inside the word it sits on, every time that word is
    glossed" (docs/lang/tr.md: değilim "not; -im I", and a noun homograph, Müdür "manager", is no mü + -dür); not in hi,
    where the measure gave उसी (उस + ही) no entry and one reader wanted "only that": an emphatic form with no entry
    helps nobody (coordinator, 2026-12-25)."""
    if code.split(".")[0] in ("zh", "ja", "tr", "hi"):
        return False
    f = fold(word)
    for row in _rows_for(code, word, None, None):
        h = fold(row["word"])
        if h in ng and f != h and f.startswith(h) and f in {fold(x) for x in row.get("forms") or ()}:
            return True
    return False


def vocabulary(code, gloss, word, lemma=None, upos=None, ctx=None):
    """THE VOCABULARY RULE (docs/book-method/fields.md; docs/lang/<code>.md "## Never gloss"): a grammar word gets no
    entry if and only if it is on its language's Never gloss list, by its surface or its lemma (j' is je, فيها is في,
    kendini is kendi: the list holds for a listed word's elided and suffixed shapes; tr: "No suffix is on this list", its
    suffixes are named in a word that is glossed).  -> None (no entry), or {"gloss": the table's reading for the entry, or
    None where the table has none here or the gloss language is not English (the dictionary's sense then), "base", "label":
    an inflected form's dictionary form and its label, where the table names them}."""
    ng = never_gloss(code)
    if fold(word) in ng or (lemma and fold(lemma) in ng):
        return None
    if code.split(".")[0] == "zh" and (_twin(fold(word)) in ng or (lemma and _twin(fold(lemma)) in ng)):
        return None                     # a listed word written in traditional characters (們 是 们)
    if fold(word) in detached(code):
        return None                     # an ending written apart (fa های): the word it belongs to names it
    if _listed_shape(code, word, ng):
        return None                     # a listed word's suffixed shape the analyzer left as its own lemma (tr miyim)
    out = {"gloss": None, "base": None, "label": ""}
    if gloss != "en":
        return out
    rd = _read(code, word, lemma, upos, ctx, default=True)[0]   # a row's default reading speaks for the entry: "sure"
    if rd is None:                                          # keeps it from the LINE only (the dictionary's sense the exception)
        return out
    if rd.get("entry"):
        out["gloss"] = rd["entry"]      # the reading's own entry (an unsaid word's job: 个 measure word)
    elif not rd["unsaid"] and rd["say"] and not rd["say"].startswith("("):
        out["gloss"] = rd["say"]
    v = rd.get("voc")
    if isinstance(v, dict):
        out["base"], out["label"] = v.get("base"), v.get("label") or ""
    return out


def claims(code, word, lemma=None):
    """The English words a translation may say the word by, over all its rows -> set (lower case)."""
    out = set()
    for row in _rows_for(code, word, lemma, None, by_lemma=True):
        for w in row.get("claims") or ():
            out.add(fold(w))
        for rd in row.get("say") or ():
            for w in rd.get("en") or ():
                out.add(fold(w))
    out.discard("")
    return out


def says(code, word):
    """The English its rows give the word, over all their readings -> set (lower case); `claims` is what they allow."""
    return {fold(w) for row in _rows_for(code, word, None, None, by_lemma=True) for rd in row.get("say") or ()
            for w in rd.get("en") or ()} - {""}


def checklist(code):
    """{class: number of rows} for every class of CLASSES (0 shows a gap)."""
    out = {c: 0 for c in CLASSES}
    for row in table(code)["rows"]:
        out[row.get("class") or ""] = out.get(row.get("class") or "", 0) + 1
    return out
